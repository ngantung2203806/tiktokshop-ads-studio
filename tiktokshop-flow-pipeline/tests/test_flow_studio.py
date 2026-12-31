"""No network, provider credentials or preexisting footage. Real Vulkan test is opt-in."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import flow_ai
import flow_batch
import flow_quality as qa
from flow_finish import ffmpeg, inspect, preview, render


def test_pattern():
    frames = np.full((9, 640, 360), 70, np.uint8)
    for x in range(300, 343, 7):
        frames[:, 594:610, x:x+3] = 194
    return frames


class Diagnostics(unittest.TestCase):
    def test_detection_and_scaling(self):
        frames = test_pattern()
        info = {"width": 360, "height": 640}
        region = qa.suggest(frames, info)
        self.assertEqual(region, [296, 590, 53, 24])
        self.assertEqual(qa.suggest(frames, dict(width=1080, height=1920)), [3*n for n in region])
        self.assertEqual(qa.suggest(255-frames, info), region)
        self.assertIsNone(qa.suggest(frames[:2], info))
        frames[3:] = 70
        self.assertIsNone(qa.suggest(frames, info))
        self.assertIsNone(qa.suggest(np.roll(test_pattern(), -250, axis=1), info))

    def test_flat_noise_and_changes(self):
        blank = np.zeros((4, 640, 360), dtype="uint8")
        m = qa.measure(blank)
        self.assertEqual(m["flat_samples"], 4)
        self.assertEqual(m["similar_pairs"], 3)
        self.assertEqual(m["detail"], 0)
        noisy = np.random.default_rng(21).integers(80, 162, size=blank.shape, dtype="uint8")
        self.assertGreater(qa.measure(noisy)["noise"], 5)
        prev = dict(m, width=360, height=640, suggested_logo=None)
        curr = blank.copy()
        curr[:, 500:530, 300:330] = 255
        comparison = qa.compare(prev, prev, blank, curr, (300, 500, 30, 30))
        self.assertEqual(comparison["mean_absolute_luma_change"], 0)
        self.assertTrue(qa.compare(prev, prev, blank, noisy, None)["warnings"])

    def test_batch_input_safety(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "new"
            for paths, boxes in (([], {}), ([Path("aa.mp4")], {"bb.mp4": []}),
                                 ([Path("S04.mp4"), Path("sub/s04.mp4")], {})):
                with self.assertRaises(ValueError):
                    flow_batch.run(paths, folder, boxes=boxes)
                self.assertFalse(folder.exists())
            with self.assertRaises(FileExistsError):
                flow_batch.run([Path("a.mp4")], Path(root))

    def test_bad_timing_is_not_silently_retimed(self):
        timestamps = subprocess.CompletedProcess([], 0, stdout=b"0.0\n0.040\n0.15\n")
        info = dict(fps_ratio="25/1", video_start=0, has_audio=False)
        with patch.object(flow_ai.subprocess, "run", return_value=timestamps):
            with self.assertRaisesRegex(ValueError, "FPS"):
                flow_ai.check_rate(Path("timing.mp4"), info)

    def test_no_model_no_substitution(self):
        with patch.dict(os.environ, REALESRGAN_EXE="missing-folder/no-such-tool.exe"):
            with self.assertRaisesRegex(ValueError, "Real-ESRGAN"):
                flow_ai.executable()


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Needs FFmpeg")
class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.src = self.tmp / "Áo & len.mp4"
        strokes = ",".join(f"drawbox=x={x}:y=594:w=3:h=16:color=white:t=fill"
                           for x in range(300, 343, 7))
        ffmpeg("-f", "lavfi", "-i", "color=c=0x464646:s=360x640:r=24000/1001:d=0.34",
               "-f", "lavfi", "-i", "anullsrc=cl=stereo:r=44100", "-vf", strokes,
               "-t", "0.34", "-c:v", "libx264", "-qp", "0", "-c:a", "aac", self.src)

    def test_scan_never_approves_and_reports_partial_batch(self):
        path = self.tmp / "review"
        original = self.src.read_bytes()
        bad = self.tmp / "bad.mp4"
        bad.write_bytes(b"not MP4")
        report = flow_batch.run([bad, self.src], path, scan=True, progress=lambda _: None)
        self.assertIn("error", report["items"][0])
        ok = report["items"][1]
        self.assertTrue(ok["before"]["suggested_logo"])
        self.assertIsNone(ok["logo"])
        self.assertNotIn("output", ok)
        self.assertFalse(list(path.glob("*.mp4")))
        self.assertIn("Áo &amp; len", (path / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((path / "report.json").read_text(encoding="utf-8")), report)
        self.assertEqual(original, self.src.read_bytes())

    def test_two_files_only_one_approval(self):
        other = self.tmp / "clip2.mp4"
        shutil.copyfile(self.src, other)
        dest = self.tmp / "out"
        data = flow_batch.run([self.src, other], dest, size=720,
                              boxes={self.src.name: [296, 590, 53, 24]}, progress=lambda _: None)
        edited, kept = data["items"]
        self.assertIsNone(edited["after"]["suggested_logo"])
        self.assertTrue(kept["after"]["suggested_logo"])
        self.assertIsNone(kept["logo"])
        for row in data["items"]:
            self.assertNotIn("error", row)
            self.assertTrue((dest / row["output"]).is_file())
            self.assertTrue((dest / row["poster"]).is_file())
            self.assertTrue(row["after"]["has_audio"])
            self.assertIn("comparison", row)

    def test_cancellation_preserves_input(self):
        stop = threading.Event()
        stop.set()
        result = flow_batch.run([self.src], self.tmp / "out", cancel=stop)
        self.assertTrue(result["cancelled"])
        self.assertFalse(result["items"])
        self.assertTrue(self.src.exists())

    def test_missing_ai_frame_is_rejected(self):
        with patch.object(flow_ai, "executable", return_value=Path("mock")), \
                patch.object(flow_ai, "upscale", return_value=None):
            target = self.tmp / "out.mp4"
            with self.assertRaises(OSError):
                render(self.src, target, engine="ai")
            self.assertFalse(target.exists())
            self.assertFalse(list(self.tmp.glob(".flow-*")))

    @unittest.skipUnless(os.getenv("FLOW_TEST_AI") == "1", "Enable the real Vulkan run with FLOW_TEST_AI=1")
    def test_real_ai_and_audio(self):
        target = self.tmp / "ai.mp4"
        info = inspect(self.src)
        image = preview(self.src, info, "fabric", 720, None, .1, engine="ai")
        self.assertTrue(image.startswith(b"\x89PNG"))
        render(self.src, target, "fabric", 1080, [296, 590, 53, 24], engine="ai")
        actual = inspect(target)
        for key in ("frames", "fps_ratio", "audio_codec", "has_audio"):
            self.assertEqual(info[key], actual[key])
        self.assertEqual((actual["width"], actual["height"]), (1080, 1920))
        def packets(path):
            return ffmpeg("-i", path, "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-")
        self.assertEqual(packets(self.src), packets(target))


if __name__ == "__main__":
    unittest.main()
