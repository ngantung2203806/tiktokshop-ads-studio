"""Offline checks. No Flow requests, API tokens or user account are needed."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
import flow_direct as runner
import flow_plan as planner
from check_policy import extract_text_entries

BATCH = planner.product_files(planner.get_product("S05"))
PHOTO = BATCH.assets / "S05-SP01-Chinh-dien.png"
SAMPLE = BASE / "02_scripts" / "sample_campaign.json"


def plan(**kwargs):
    opts = dict(campaign=None, code="S05", variant="D", resolution=None, budget=None, reference=[], hook=None)
    return planner.plan(argparse.Namespace(**{**opts, **kwargs}))


class TestDirect(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.run_dir = self.tmp / "queue"

    def test_all_three_skus(self):
        expected_counts = {"S05": [3, 4, 3, 1, 3], "S09": [5, 5, 4, 5, 4], "S10": [5, 5, 4, 6, 5]}
        for code, counts in expected_counts.items():
            batch = plan(code=code, variant="ALL")
            self.assertEqual(batch["estimated_credits"], 100)
            self.assertEqual([len(t["inputs"]) for t in batch["tasks"]], counts)
            self.assertEqual([t["id"][-1] for t in batch["tasks"]], list("ABCDE"))
            for job in batch["tasks"]:
                self.assertEqual((job["duration"], job["resolution"], job["mode"]), (15, "360p", "Ingredients"))
        self.assertEqual(len(extract_text_entries(BATCH.jobs)), 5)

    def test_optimize_360p(self):
        for code in ("S05", "S09", "S10"):
            baseline = plan(code=code, variant="ALL")
            batch = plan(code=code, variant="ALL", optimize_360p=True, budget=100)
            self.assertEqual(batch["estimated_credits"], 100)
            self.assertNotIn("credit_comparison", baseline)
            compare = batch["credit_comparison"]
            self.assertEqual(compare["native_720p"], 300)
            self.assertEqual(compare["saved_vs_720p"], 200)
            self.assertEqual(compare["optional_flow_upscale_1080p"], 25)
            self.assertEqual(compare["manual_10s_plus_extend_5s"], 75)
            for original, task in zip(baseline["tasks"], batch["tasks"], strict=True):
                self.assertEqual(task, {**original, "prompt": original["prompt"] + "\n" + planner.LOW_RES_DIRECTION})
        for args in (dict(resolution="720p"), dict(campaign=SAMPLE), dict(budget=19)):
            with self.assertRaises(ValueError):
                plan(optimize_360p=True, **args)
        view = runner.stage(self.run_dir, plan(optimize_360p=True))
        self.assertEqual(view["state"], "draft")
        self.assertEqual(view["credit_comparison"]["saved_vs_720p"], 40)
        self.assertEqual(view["reserved_credits"], 0)

    def test_reference_order(self):
        card = runner.stage(self.run_dir, plan(code="S09", variant="B"))
        names = [Path(p).name[3:] for p in card["current"]["inputs"]]
        self.assertEqual(names, ["MODEL_NAM.png", "MODEL_NU.png", "S09-SP01-Den.png",
                                 "S09-SP03-Be.png", "S09-SP02-Nau.png"])
        self.assertEqual(card["current"]["source_resolution"], "1080p")

    def test_invalid_inputs(self):
        for edit in ({"image": ["../../../../.env"]}, {"image": ["../01_images/none.png"]},
                     {"image": ["../01_images/S05-SP01-Chinh-dien.png"] * 7},
                     {"image": ["../01_images/S05-SP01-Chinh-dien.png"] * 2},
                     {"duration": 16}, {"aspect_ratio": "16:9"}, {"resolution": "4k"},
                     {"prompt": "Nhắn Zalo để mua"}, {"caption_vi": "cam kết 100%"},
                     {"first_frame": "anything"}, {"prompt": "<IMAGE_REF_1>"}):
            job = {**runner.read(BATCH.jobs)[0], **edit}
            with self.subTest(edit=edit), patch.object(planner, "load_json", return_value=[job]):
                with self.assertRaises(ValueError):
                    plan(variant="A")
        with self.assertRaises(ValueError):
            plan(code="S11")
        with self.assertRaises(ValueError):
            planner.sources([PHOTO.with_name("QC01.png")])

    def test_credits(self):
        for sec, expected in ((3, 3), (10, 10), (11, 12), (15, 20)):
            self.assertEqual(planner.omni_price(sec, "360p"), expected)
            self.assertEqual(planner.omni_price(sec, "720p"), 3 * expected)
        with self.assertRaises(ValueError):
            plan(variant="ALL", budget=99)
        self.assertEqual(plan(resolution="720p", budget=60)["estimated_credits"], 60)

    def test_draft_and_resume(self):
        draft = runner.stage(self.run_dir, plan())
        key = draft["current"]["id"]
        with self.assertRaises(ValueError):
            runner.reserve(self.run_dir, key, 20)
        with self.assertRaises(ValueError):
            runner.approve(self.run_dir, 19)
        self.assertEqual(runner.approve(self.run_dir, 20)["state"], "ready")
        with self.assertRaises(ValueError):
            runner.approve(self.run_dir, 40)
        for name, quote in ((key, -1), ("S09-KB1-A", 20), (key, 21)):
            with self.assertRaises(ValueError):
                runner.reserve(self.run_dir, name, quote)
        runner.reserve(self.run_dir, key, 20)
        self.assertEqual(runner.status(self.run_dir)["state"], "pending")
        with self.assertRaises(ValueError):
            runner.reserve(self.run_dir, key, 20)
        with self.assertRaises(FileExistsError):
            runner.stage(self.run_dir, plan())
        with self.assertRaises(ValueError):
            runner.finish(self.run_dir, key, PHOTO)
        self.assertEqual(runner.status(self.run_dir)["reserved_credits"], 20)

    def test_changed_asset(self):
        view = runner.stage(self.run_dir, plan(budget=20))
        Path(view["current"]["inputs"][0]).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            runner.reserve(self.run_dir, view["current"]["id"], 20)

    def test_existing_campaign_and_keyframe_order(self):
        batch = plan(code=None, variant=None, campaign=SAMPLE, reference=[PHOTO], hook="hook_b", budget=50)
        self.assertEqual(len(batch["tasks"]), 10)
        self.assertEqual(batch["tasks"][5]["id"], "video-hook_b")
        self.assertEqual(batch["tasks"][6]["duration"], 6)
        self.assertEqual(batch["tasks"][6]["trim_to"], 5)
        self.assertEqual(batch["estimated_credits"], 50)
        card = runner.stage(self.run_dir, batch)
        self.assertEqual(len(list((self.run_dir / "inputs").iterdir())), 1)
        self.assertEqual(card["current"]["id"], "image-hook_b")
        with self.assertRaises(ValueError):
            runner.reserve(self.run_dir, "video-hook_b", 10)
        with self.assertRaises(ValueError):
            plan(code=None, variant=None, campaign=SAMPLE, reference=[])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Install FFmpeg to test downloads")
    def test_keyframe_to_verified_download_and_render_plan(self):
        data = runner.read(SAMPLE)
        data.update(body_scenes=[], recommended_flow_model="gemini-omni-1.2-flash")
        campaign = self.tmp / "demo.json"
        campaign.write_text(json.dumps(data), encoding="utf-8")
        batch = plan(code=None, variant=None, campaign=campaign, reference=[PHOTO], budget=4)
        runner.stage(self.run_dir, batch)
        runner.reserve(self.run_dir, "image-hook_a", 0)
        view = runner.finish(self.run_dir, "image-hook_a", PHOTO)
        self.assertEqual(view["current"]["inputs"], [str(self.run_dir / "results/hook_a.png")])
        runner.reserve(self.run_dir, "video-hook_a", 4)
        for size in ("640x360", "360x640"):
            clip = self.tmp / f"{size}.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"color=blue:s={size}:d=4:r=5", "-c:v", "mpeg4", str(clip)], check=True)
            if size == "640x360":
                with self.assertRaises(ValueError):
                    runner.finish(self.run_dir, "video-hook_a", clip)
            else:
                self.assertEqual(runner.finish(self.run_dir, "video-hook_a", clip)["state"], "complete")
        render = runner.read(self.run_dir / "render_plan.json")
        self.assertEqual(render["clips"][0]["duration"], 4)
        self.assertTrue(Path(render["clips"][0]["path"]).is_file())


if __name__ == "__main__":
    unittest.main()
