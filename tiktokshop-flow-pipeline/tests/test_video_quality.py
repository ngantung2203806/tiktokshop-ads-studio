"""Phase 9. Synthetic measurements, local review lifecycle and optional real S05 inference."""
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from quick_flow import publish
from setup_video_quality import install
from studio_data import Store, script
from studio_quality import Reviews
from test_product_images import fixture
import video_checks as checks


class SignalTests(unittest.TestCase):
    def test_freeze_and_flash_but_not_normal_cut(self):
        rng = np.random.default_rng(8)
        base = rng.integers(45, 160, size=(48, 45, 3), dtype=np.uint8)
        still = np.repeat(base[None, ...], 16, axis=0)
        motion, image = checks.motion_and_image(still, 8)
        self.assertEqual(motion["issues"][0]["at"], 0)
        self.assertEqual(image["state"], "ok")
        still[4] = 255
        motion, image = checks.motion_and_image(still, 8)
        self.assertTrue(any(x["at"] == .5 for x in motion["issues"]))
        self.assertEqual(image["issues"][0]["at"], .5)
        still[4:] = 255 - base
        self.assertEqual(checks.motion_and_image(still[:9], 8)[0]["state"], "ok")
        self.assertEqual(checks.motion_and_image(np.zeros_like(still), 8)[1]["state"], "review")

    def test_geometry_and_transient_face_distortion(self):
        face = [60, 80, 100, 110, 90, 110, 130, 110, 110, 129, 95, 149, 125, 149]
        good = checks.face_geometry(face)
        self.assertIsNotNone(good)
        self.assertIsNone(checks.face_geometry([0] + face[1:]))
        self.assertIsNone(checks.face_geometry(face[:8] + [150] + face[9:]))
        bad = checks.face_geometry(face[:11] + [185, 125, 185])
        samples = [(i/4, [good]) for i in range(5)]
        self.assertEqual(checks.face_check(samples, True)["state"], "ok")
        samples[2] = (.5, [bad])
        self.assertEqual(checks.face_check(samples, True)["issues"][0]["at"], .5)
        samples[3] = (.75, [bad])
        self.assertEqual(checks.face_check(samples, True)["issues"][0]["until"], .75)
        self.assertEqual(checks.face_check([(0, [])], True)["state"], "partial")
        self.assertEqual(checks.face_check([], False)["state"], "na")

    def test_color_and_product_evidence(self):
        times = [0, 1, 2, 3]
        self.assertEqual(checks.color_check(["blue"], ["navy blue"]*4, times)["state"], "ok")
        colors = ["blue", "black", "black", "blue"]
        self.assertEqual(checks.color_check(["blue", "black"], colors, times)["issues"], [])
        self.assertEqual(checks.color_check(["blue"], colors, times)["issues"][0]["at"], 1)
        self.assertEqual(checks.color_check(["pink"], ["red"]*4, times)["state"], "review")
        self.assertEqual(checks.color_check([""], colors, times)["state"], "partial")
        self.assertEqual(checks.product_check([.7, .3, .4, .6], [False]*4, times)["issues"][0]["until"], 2)
        self.assertEqual(checks.product_check([.7]*4, [False, True, True, False], times)["state"], "review")
        with self.assertRaises(ValueError):
            checks.product_check([float("nan")]*4, [False]*4, times)

    def test_missing_models_disabled_inference_and_silent_clip(self):
        frames = np.zeros((8, 48, 54, 3), dtype=np.uint8)
        info = dict(width=360, height=640, fps=24, duration_sec=1, has_audio=False)
        refs = script("S05", "A", "photo")["tasks"][0]["inputs"][1:2]
        with (patch.object(checks, "inspect", return_value=info),
              patch.object(checks, "decode", return_value=(frames, 8, 1)),
              patch.object(checks, "detector", side_effect=ImportError),
              patch.object(checks, "embeddings", side_effect=ImportError) as engine):
            result, sheet = checks.screen(Path("dummy"), refs, False, True, [], lambda stage: None)
            engine.assert_called_once()
            values = {c["kind"]: c["state"] for c in result["checks"]}
            self.assertEqual(values["face"], "partial")
            self.assertEqual(values["product"], "partial")
            self.assertEqual(values["format"], "review")
            self.assertEqual(Image.open(BytesIO(sheet)).size, (8*90, 160))
            self.assertTrue(all(c["state"] == "partial" for c in checks.compare_product(refs, [], [], ["all"])))
            self.assertTrue(all(c["state"] == "partial" for c in checks.compare_product([], [], [], [])))
            engine.assert_called_once()

    def test_decoder_limits_and_corrupt_download(self):
        info = dict(width=360, height=640, fps=30, duration_sec=10)
        with patch.object(checks, "ffmpeg", return_value=b"invalid") as proc:
            for changes in (dict(duration_sec=121), dict(fps=130), dict(height=4097)):
                with self.assertRaises(ValueError):
                    checks.decode(Path("file"), {**info, **changes}, False)
            with self.assertRaises(ValueError):
                checks.decode(Path("file"), info, True)
            proc.assert_not_called()
            with self.assertRaisesRegex(ValueError, "Không giải mã"):
                checks.decode(Path("file"), {**info, "duration_sec": 120}, False)
            args = proc.call_args.args
            self.assertEqual(args[args.index("-frames:v")+1], 240)
        with TemporaryDirectory() as temp, patch("setup_video_quality.urlopen", return_value=BytesIO(b"bad")):
            with self.assertRaises(ValueError):
                install(Path(temp))
            self.assertFalse(list(Path(temp).iterdir()))

    @unittest.skipUnless(os.environ.get("TEST_QUALITY_MP4"), "Requires S05-A video and both installed models")
    def test_local_s05_vs_swapped_references(self):
        path = Path(os.environ["TEST_QUALITY_MP4"])
        for code in ("S05", "S10"):
            refs = script(code, "A", "photo")["tasks"][0]["inputs"]
            refs = [ref for ref in refs if not Path(ref["path"]).name.startswith("MODEL_")]
            report, _ = checks.screen(path, refs, True, True, [], lambda stage: None)
            self.assertEqual((report["samples"], report["seconds"]), (80, 10))
            results = {c["kind"]: c for c in report["checks"]}
            self.assertEqual(results["product"]["state"], "ok" if code == "S05" else "review")
            if code == "S05":
                self.assertEqual(results["face"]["state"], "ok")
                self.assertIn("đen", results["color"]["summary"])


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.server = StudioServer(self.base / "studio", downloads=self.base)
        self.addCleanup(self.server.server_close)
        self.store, self.reviews, self.lock = self.server.store, self.server.quality, self.server.lock
        self.path = self.base / "video.mp4"
        self.path.write_bytes(b"mock MP4")
        self.info = dict(duration_sec=15, width=1080, height=1920)
        self.key = self.add("S05")
        self.mock_result = dict(checks=[], verdict="ok", flags=0, times=[0], samples=80, duration=15, seconds=10)

    def add(self, code):
        rows = self.store.read()
        row = self.store.register_video(rows, self.path, code, code+"-A", [], self.info)
        self.store.write(rows)
        return row["id"]

    def command(self, op, view, **kwargs):
        args = {k: view[k] for k in ("video", "variant", "ending", "previous", "revision")}
        with self.lock:
            return self.reviews.command(dict(op=op, **args, **kwargs))

    def wait_for_review(self):
        with self.lock:
            worker = self.reviews.worker
        if worker:
            worker.join(timeout=10)
            self.assertFalse(worker.is_alive())

    def scan(self):
        view = self.reviews.view(self.key, "A", True)
        with patch.object(checks, "screen", return_value=(self.mock_result, b"sheet")):
            self.command("scan", view)
            self.wait_for_review()
        return self.reviews.view(self.key)

    def replace_image(self):
        slot = self.store.image_set("S05", "A")["slots"][1]["base"]
        photo = self.store.images.add("S05", "photo.png", fixture("PNG"))["key"]
        self.store.assign_images("S05", "A", {slot: photo}, {})
        return photo

    def test_private_decisions_persist_and_reject_stale_references(self):
        before = self.reviews.view(self.key)
        scanned = self.scan()
        self.assertEqual(len(scanned["photos"]), 2)
        self.assertFalse(any(name.startswith("MODEL_") for name in scanned["photos"]))
        self.assertEqual(self.reviews.sheet(self.key, scanned["previous"]).read_bytes(), b"sheet")
        decided = self.command("decide", scanned, decision="approved", token=scanned["previous"], note="riêng tư")
        self.assertNotIn("riêng tư", self.store.path.read_text(encoding="utf8"))
        self.assertEqual(Reviews(Store(self.store.root), self.lock).view(self.key)["report"]["note"], "riêng tư")
        with self.assertRaisesRegex(ValueError, "Báo cáo"):
            self.command("decide", scanned, decision="fix", token=scanned["previous"], note="")
        with self.assertRaises(ValueError):
            self.reviews.sheet(self.key, scanned["previous"])
        with self.assertRaisesRegex(ValueError, "Báo cáo"):
            self.command("scan", before)
        self.assertIsNone(self.reviews.view(self.key, "B")["report"])
        self.assertIsNone(self.reviews.view(self.key, "A", False)["report"])
        with self.lock:
            new = self.replace_image()
        view = self.reviews.view(self.key)
        self.assertIn(new, view["photos"])
        self.assertTrue(view["stale"])
        self.assertIsNone(view["report"])
        with self.assertRaisesRegex(ValueError, "đã đổi"):
            self.command("decide", decided, decision="fix", token=decided["previous"], note="")

    def test_duplicate_scan_and_change_mid_scan(self):
        start, finish = Event(), Event()

        def analyze(*args):
            start.set()
            finish.wait(8)
            return self.mock_result, b"sheet"

        view = self.reviews.view(self.key)
        with patch.object(checks, "screen", side_effect=analyze):
            self.command("scan", view)
            try:
                self.assertTrue(start.wait(4))
                with self.assertRaisesRegex(ValueError, "đang được"):
                    self.command("scan", view)
                with self.lock:
                    self.replace_image()
            finally:
                finish.set()
            self.wait_for_review()
        result = self.reviews.view(self.key)
        self.assertIsNone(result["report"])
        self.assertIn("thay đổi", result["error"])

    def test_failed_rescan_does_not_restore_approval_or_expose_paths(self):
        q = self.scan()
        approved = self.command("decide", q, decision="approved", token=q["previous"], note="")
        with patch.object(checks, "screen", side_effect=OSError("private-path")):
            self.command("scan", approved)
            self.wait_for_review()
        view = self.reviews.view(self.key)
        self.assertTrue(view["error"])
        self.assertNotIn("private-path", json.dumps(view))
        self.assertIsNone(Reviews(self.store, self.lock).view(self.key)["report"])

    def test_pause_and_opt_in_export_only_final_file(self):
        self.assertFalse(self.reviews.auto)
        self.reviews.exported(self.key, "A", True)
        self.assertFalse(self.reviews.jobs)
        self.reviews.command(dict(op="auto", enabled=True))
        self.assertTrue(Reviews(self.store, self.lock).auto)
        self.reviews.paused = True
        with self.assertRaisesRegex(ValueError, "Ngân sách"):
            self.command("scan", self.reviews.view(self.key))
        other = self.base / "source.mp4"
        other.write_bytes(b"mock original")
        files = [("original", other, {**self.info, "duration_sec":10}, "Gốc"),
                 ("ending", self.path, self.info, "Bản ghép")]
        before = self.store.read()[self.key]["modified"]
        publish(self.store, self.lock, "S05", "C", {"title":"Tựa"}, files, [])
        after = self.store.read()[self.key]
        self.assertGreater(after["modified"], before)
        publish(self.store, self.lock, "S05", "D", {"title":"Trùng"}, files, [])
        self.assertEqual(self.store.read()[self.key], after)
        self.assertEqual(list(self.reviews.jobs), [self.key])
        self.assertIsNone(self.reviews.worker)
        with patch.object(checks, "screen", return_value=(self.mock_result, b"sheet")) as process:
            with self.lock:
                self.reviews.paused = False
                self.reviews.wake()
            self.wait_for_review()
            self.reviews.exported(self.key, "C", True)
            process.assert_called_once()
        view = self.reviews.view(self.key)
        self.assertEqual((view["variant"],view["ending"]), ("C", True))
        self.assertEqual(view["report"]["decision"], "")
        self.assertFalse(self.server.queue.book.entries)

    def test_custom_product_opt_out_and_invalid_file(self):
        with patch("product_vision.available", return_value=False):
            self.store.create_product("Khăn", [("khăn.png", fixture("PNG"))])
        self.path.write_bytes(b"other video")
        key = self.add("P001")
        self.store.set_vision("P001", ["all"], [])
        _, refs, expected, disabled, _ = self.reviews.context(key, "B", False)
        self.assertEqual(disabled, ["all"])
        self.assertFalse(expected)
        self.assertEqual(len(refs), 1)
        self.assertIn("P001", refs[0]["path"])
        with self.assertRaises(ValueError):
            self.reviews.view("../studio")
        with self.assertRaises(ValueError):
            self.reviews.view(key, "ALL")
        with self.assertRaises(ValueError):
            self.reviews.view(key, "A", 1)
        with self.assertRaises(ValueError):
            self.reviews.sheet(key, "")
        view = self.scan()
        (self.store.media / (self.key+".mp4")).write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            self.command("decide", view, decision="approved", token=view["previous"], note="")


if __name__ == "__main__":
    unittest.main()
