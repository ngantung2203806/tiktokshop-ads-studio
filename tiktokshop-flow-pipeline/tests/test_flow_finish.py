"""Offline checks for local finishing. No Flow credentials or source footage needed."""
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import flow_finish as finish

BOX = (280, 590, 64, 30)


class FilterTests(unittest.TestCase):
    def test_order_and_presets(self):
        info = dict(width=360, height=640)
        chain = finish.filters(info, 1080, 1920, "balanced", BOX)
        self.assertEqual([s.split("=")[0] for s in chain],
                         ["delogo", "hqdn3d", "scale", "setsar", "unsharp", "format"])
        fabric = ",".join(finish.filters(info, 720, 1280, "fabric"))
        self.assertNotIn("delogo", fabric)
        self.assertNotIn("crop", fabric)
        self.assertNotIn("hqdn3d", fabric)

    def test_reject_bad_parameters(self):
        info = dict(width=360, height=640)
        for box in ([], "1:2:3:4", [1, 2, 3], [False, 10, 40, 20], [3.5, 10, 10, 10],
                    [-4, 5, 5, 5], [5, 5, 0, 4], [350, 510, 15, 10], [20, 610, 30, 30]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                finish.filters(info, 1080, 1920, "soft", box)
        for preset in ("lanczos", {}, True):
            with self.assertRaises(ValueError):
                finish.filters(info, 1080, 1920, preset)
        with self.assertRaises(ValueError):
            finish.filters(info, 1920, 1080, "balanced")

    def test_drag_both_directions(self):
        try:
            from flow_editor import region
        except ImportError:
            self.skipTest("Optional Tk interface not installed")
        info = dict(width=360, height=640)
        for start, end in (((140, 295), (172, 310)), ((172, 310), (140, 295))):
            self.assertEqual(region(start, end, 180, info), BOX)
        self.assertIsNone(region((5, 5), (5, 6), 180, info))
        self.assertEqual(region((-1, -5), (12, 14), 180, info), (2, 2, 22, 26))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Needs FFmpeg and FFprobe")
class MediaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.src = self.folder / "Áo thử 360p.mp4"
        self.out = self.folder / "Kết quả.mp4"

    def make_video(self, audio=True):
        args = ["-f", "lavfi", "-i", "color=c=0x242424:s=360x640:d=1:r=12"]
        if audio:
            args.extend(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-c:a", "aac"])
        finish.ffmpeg(*args, "-vf", "drawbox=x=285:y=596:w=54:h=18:color=white:t=fill",
                      "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", self.src)

    def test_preview_and_audio_export(self):
        self.make_video()
        original = self.src.read_bytes()
        info = finish.inspect(self.src)
        png = finish.preview(self.src, info, "balanced", 1080, BOX, .25)
        self.assertEqual(struct.unpack(">II", png[16:24]), (720, 640))
        finish.render(self.src, self.out, "balanced", 1080, BOX)
        result = finish.inspect(self.out)
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        for key in ("frames", "fps", "audio_codec", "has_audio"):
            self.assertEqual(info[key], result[key])
        self.assertAlmostEqual(result["duration_sec"], info["duration_sec"], delta=.05)

        def audio_packets(path):
            return finish.ffmpeg("-i", path, "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-")

        self.assertTrue(audio_packets(self.src))
        self.assertEqual(audio_packets(self.src), audio_packets(self.out))

        def luma(path, factor):
            crop = f"crop={32*factor}:{10*factor}:{296*factor}:{600*factor},format=gray"
            data = finish.ffmpeg("-i", path, "-vf", crop, "-an", "-f", "rawvideo", "-")
            self.assertTrue(data)
            return sum(data) / len(data)

        self.assertGreater(luma(self.src, 1), 235)
        self.assertLess(luma(self.out, 3), 55)
        self.assertEqual(original, self.src.read_bytes())

    def test_silent_and_no_overwrite(self):
        self.make_video(audio=False)
        finish.render(self.src, self.out, "fabric", 720)
        info = finish.inspect(self.out)
        self.assertEqual((info["width"], info["height"], info["has_audio"]), (720, 1280, False))
        for dest in (self.src, self.out):
            before = dest.read_bytes()
            with self.assertRaises(FileExistsError):
                finish.render(self.src, dest, "soft", 720, BOX)
            self.assertEqual(before, dest.read_bytes())
        with self.assertRaises(ValueError):
            finish.preview(self.src, info, "soft", 720, BOX, 90)

    def test_failed_export_leaves_no_partial(self):
        self.make_video()
        with patch.object(finish, "ffmpeg", side_effect=ValueError("encode failed")):
            with self.assertRaises(ValueError):
                finish.render(self.src, self.out)
        self.assertEqual(list(self.folder.iterdir()), [self.src])

    def test_assemble_single_pass(self):
        self.make_video(audio=False)
        plan = self.folder / "plan.json"
        plan.write_text(json.dumps({
            "width": 720, "height": 1280, "output": str(self.out),
            "clips": [{"path": str(self.src), "duration": 1,
                       "local_finish": {"preset": "soft", "logo": BOX}}]
        }), encoding="utf-8")
        cmd = [sys.executable, str(SCRIPTS / "assemble_tiktok_video.py"), "--plan", str(plan)]
        preview = subprocess.check_output([*cmd, "--dry-run"]).decode("utf-8")
        self.assertIn("delogo=x=280:y=590:w=64:h=30", preview)
        self.assertEqual(preview.count("scale="), 1)
        res = subprocess.run(cmd, capture_output=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        result = finish.inspect(self.out)
        self.assertEqual((result["width"], result["fps"], result["frames"]), (720, 30, "30"))
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
