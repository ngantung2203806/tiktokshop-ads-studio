"""Offline narration and UI API tests. The real model is opt-in for CI."""
from http.client import HTTPConnection
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Lock, Thread
import unittest
from unittest.mock import patch
import wave

import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from flow_finish import ffmpeg, inspect
from flow_plan import sha256_file
from render_narration import caption
from setup_voice_vi import install, MODEL
from studio_data import Store, picture
from studio_voice import Narration
import voice_vi as speech


def sample(seconds=.8):
    return np.full(round(speech.RATE*seconds), 700, dtype="<i2")


class VoiceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.store = Store(self.folder / "studio")
        self.voice = Narration(self.store, Lock())
        self.draft = self.store.writing("S05", "A")
        self.data = dict(code="S05", variant="A", previous=self.draft["revision"],
                         speaker=0, speed="normal", bed=12, captions=True)

    def test_installer_verifies_download_before_replacing_model(self):
        existing = self.folder / MODEL
        existing.write_bytes(b"old")
        with patch("setup_scriptwriter.urlopen", return_value=BytesIO(b"bad")), self.assertRaises(ValueError):
            install(self.folder)
        self.assertEqual(existing.read_bytes(), b"old")

    def test_measure_phrase_timing_and_preserve_approved_spelling(self):
        with patch("voice_vi.speak", return_value=sample()):
            track, cues = speech.timeline(self.draft["lines"], 2, "normal")
        self.assertEqual(len(track), speech.RATE * 15)
        self.assertEqual(cues[1]["text"], "Nhìn kỹ phần viền bện")
        self.assertFalse(track[:int(.1*speech.RATE)].any())
        for n, (start, end) in enumerate(speech.TIMES):
            group = [c for c in cues if c["scene"] == n]
            self.assertEqual(" ".join(c["text"] for c in group), self.draft["lines"][n])
            self.assertAlmostEqual(group[0]["start"], start+.12, places=3)
            self.assertLess(group[-1]["end"], end)
        for c in cues:
            self.assertAlmostEqual(c["end"]-c["start"], .8, places=3)
        speech.save_track(self.folder, track, cues)
        with wave.open(str(self.folder / "voice.wav"), "rb") as file:
            self.assertEqual(file.getnframes(), file.getframerate()*15)
        txt = (self.folder / "voice.srt").read_text(encoding="utf-8")
        self.assertIn("00:00:00,120 --> 00:00:00,920", txt)
        self.assertIn("bảng size", txt)

    def test_refuse_out_of_range_or_unsafe_copy_before_inference(self):
        with patch("voice_vi.speak") as fake:
            for speaker, speed in ((True, "normal"), (5,"normal"), (-1,"normal"), (0,"unsafe")):
                with self.assertRaises(ValueError):
                    speech.timeline(self.draft["lines"], speaker, speed)
            for text in ("[bad]", "Xem giá 99k", "Liên hệ qua Zalo", "x"*26, "mẫu --> chữ"):
                with self.assertRaises(ValueError):
                    speech.timeline([text,*self.draft["lines"][1:]], 0, "normal")
            with self.assertRaisesRegex(ValueError, "ASMR"):
                self.voice.run(dict(self.data,variant="D"),False)
            fake.assert_not_called()

    def test_audio_that_cannot_fit_is_never_cut(self):
        with patch("voice_vi.speak", return_value=sample(6)), self.assertRaisesRegex(ValueError, "0–4s"):
            self.voice.run(self.data,False)
        self.assertFalse(list(self.voice.folder.rglob("*.wav")))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_slight_overrun_retimes_the_synthesized_audio(self):
        with patch("voice_vi.speak", side_effect=[sample(4.2),sample(),sample(),sample()]):
            _, cues = speech.timeline(self.draft["lines"],0,"normal")
        self.assertGreater(cues[0]["end"],3.6)
        self.assertLess(cues[0]["end"],4)
        self.assertEqual(cues[1]["start"],4.12)

    def test_preview_reuse_and_reject_modified_audio(self):
        with patch("voice_vi.speak",return_value=sample()) as fake:
            first = self.voice.run(self.data,False)
            fake.reset_mock()
            self.assertEqual(first, self.voice.run(self.data,False))
            fake.assert_not_called()
            with self.assertRaisesRegex(ValueError, "nghe thử lại"):
                self.voice.run(dict(self.data,speaker=2,take=first["key"]),False)
            self.voice.asset(first["key"],"wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "thay đổi"):
                self.voice.run(self.data,False)

    @patch("product_vision.available", return_value=False)
    def test_product_and_review_change_during_preview(self, _):
        self.store.create_product("Áo mới", [("mẫu.png",picture("S05").read_bytes())])
        draft = self.store.writing("P001","C")
        data = dict(self.data, code="P001", variant="C", previous=draft["revision"])
        def change(*args):
            if not self.store.writer.read("P001","C"):
                self.assertFalse(self.voice.store_lock.locked())
                self.store.writer.save(draft,draft["revision"],["Thử góc này nhé?",*draft["lines"][1:]])
            return sample()
        with patch("voice_vi.speak",side_effect=change),self.assertRaisesRegex(ValueError,"đã đổi"):
            self.voice.run(data, False)
        updated = self.store.writing("P001","C")
        with patch("voice_vi.speak",return_value=sample()):
            take = self.voice.run(dict(data,previous=updated["revision"]),False)
        self.assertEqual(take["cues"][0]["text"],"Thử góc này nhé?")
        self.assertFalse(any(r["kind"]=="video" for r in self.store.read().values()))

    def test_restrict_media_and_concurrency(self):
        with self.voice.worker, self.assertRaisesRegex(ValueError, "Đang tạo"):
            self.voice.run(self.data,False)
        for key, ext in (("../../studio","wav"), ("f"*64, "../../studio.json")):
            with self.assertRaises(ValueError):
                self.voice.asset(key,ext)
        with self.assertRaises(ValueError):
            self.voice.run(dict(self.data,video="../../source"),True)
        with self.assertRaises(ValueError):
            self.voice.run(dict(self.data,video="0"*64),True)

    def test_byte_ranges_and_request_origin(self):
        server = StudioServer(self.store.root)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        def request(method,path,headers=None):
            conn = HTTPConnection(server.host,timeout=8)
            try:
                conn.request(method,path,json.dumps(self.data) if method=="POST" else None,headers or {})
                res=conn.getresponse()
                return res.status,res.headers,res.read()
            finally:
                conn.close()
        self.assertEqual(request("POST","/api/voice/preview")[0],403)
        with patch("voice_vi.speak", return_value=sample()):
            status,_,body=request("POST","/api/voice/preview",{"X-Flow":"studio"})
        self.assertEqual(status,200)
        path="/api/voice/file?ext=wav&play=1&key="+json.loads(body)["key"]
        status,headers,part=request("GET",path,{"Range":"bytes=0-3"})
        self.assertEqual((status,part),(206,b"RIFF"))
        self.assertIn("bytes 0-3/",headers["Content-Range"])
        self.assertNotIn("Content-Disposition",headers)
        self.assertEqual(request("GET",path,{"Range":"bytes=9999999-"})[0],416)
        self.assertEqual(len(request("GET",path,{"Range":"bytes=-16"})[2]),16)
        self.assertEqual(request("GET",path,{"Origin":"https://example.org"})[0],403)

    def test_subtitle_safe_zone(self):
        from PIL import Image
        for closing in (False,True):
            path = self.folder / "label.png"
            caption("Bạn thích dáng áo này ở góc nào?", path, closing)
            with Image.open(path) as img:
                x,y = (95,1405) if closing else (490-img.width//2,1500-img.height)
                self.assertGreaterEqual(x,60)
                self.assertLessEqual(x+img.width,1080-160)
                self.assertLessEqual(y+img.height,1920-320)
                self.assertLessEqual(img.height,180)

    @unittest.skipUnless(os.getenv("FLOW_TEST_VOICE"), "optional Vietnamese ONNX weights")
    def test_real_five_speakers(self):
        self.assertTrue(speech.available())
        for speaker in range(5):
            audio=speech.speak(self.draft["lines"][0],speaker,"normal")
            self.assertGreater(len(audio),.5*speech.RATE)
            self.assertGreater(np.max(np.abs(audio)),2000)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_silent_full_video_and_preservation(self):
        clip=self.folder / "source.mp4"
        ffmpeg("-f","lavfi","-i","color=c=navy:s=180x320:r=15:d=15","-an","-c:v","libx264",clip)
        original=self.store.add_video(clip,"S05","Clip 15s")
        source=self.store.media / (original["id"]+".mp4")
        data=dict(self.data, video=original["id"],captions=False)
        with patch("voice_vi.speak", return_value=sample()):
            take=self.voice.run(self.data,False)
        with patch("voice_vi.speak",side_effect=AssertionError("Take was regenerated")):
            saved=self.voice.run(dict(data,take=take["key"]),True)
        self.assertEqual(sha256_file(source),original["id"])
        self.assertNotEqual(saved["video"],original["id"])
        final=inspect(self.store.media/(saved["video"]+".mp4"))
        self.assertEqual((final["width"],final["height"],int(final["frames"])),(1080,1920,450))
        self.assertTrue(final["has_audio"])
        self.assertTrue(next(v for v in self.store.state()["records"] if v["id"]==saved["video"])["voiceAvailable"])
        with self.assertRaises(ValueError):
            self.voice.run(dict(data,video=saved["video"]),True)
        with self.assertRaises(ValueError):
            self.voice.run(dict(data,code="S09",previous=self.store.writing("S09","A")["revision"]),True)
