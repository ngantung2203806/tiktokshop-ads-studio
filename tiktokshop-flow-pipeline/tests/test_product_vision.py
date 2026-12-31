"""Offline inference boundaries, binding, operator review and optional CPU integration."""
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
from threading import Lock
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
import product_vision as vision
from quick_flow import QuickFlow
from studio_data import Store, picture, rows_of
from setup_product_vision import FILES, install


def prediction(group="garment", view="flat", color="black", detail="buttons"):
    return dict(group=group, view=view, color=color, detail=detail)


class TestProductVision(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = Store(self.root)
        self.files = [(f"mẫu {sku}.png", picture(sku).read_bytes()) for sku in ("S05","S09")]
        vision._CACHE.clear()
        self.addCleanup(vision._CACHE.clear)

    def test_reject_ambiguous_or_mismatched_evidence(self):
        self.assertFalse(vision.confident(dict(a=.26,b=.259),.23,.01))
        self.assertFalse(vision.confident(dict(a=.21,b=.18),.23,.01))
        inconsistent = vision.summarize([prediction()], "footwear", "Giày", [])
        self.assertEqual(inconsistent["status"], "uncertain")
        self.assertFalse(inconsistent["detail"] or inconsistent["color"])
        named = vision.summarize([prediction()], "garment", "Áo đỏ", [])
        self.assertFalse(named["color"])
        others = vision.summarize([prediction(detail=""), prediction(color="brown",detail="zipper"),
                                    prediction(view="poster")], "item", "Mẫu", [])
        self.assertEqual([p["used"] for p in others["photos"]], [True,False,False])
        self.assertFalse(others["detail"])
        conflict = vision.summarize([prediction(),prediction(detail="zipper")],"garment","Áo",[])
        self.assertFalse(conflict["detail"])

    def test_missing_and_broken_models_use_safe_templates(self):
        with patch("product_vision.available",return_value=False):
            self.store.create_product("Áo khoác", self.files[:1])
            batch = self.store.plan("P001","ALL","photo")
            self.assertEqual({t["vision"]["status"] for t in batch["tasks"]}, {"missing"})
        with patch("product_vision.available",return_value=True), \
             patch("product_vision.detect",side_effect=RuntimeError("private path")):
            batch = self.store.plan("P001","ALL","photo")
            self.assertEqual({t["vision"]["status"] for t in batch["tasks"]}, {"error"})
            self.assertNotIn("private path",str(batch))
            self.assertIsNone(batch["budget"])
            self.assertEqual(len(batch["tasks"]),5)

    @patch("product_vision.available",return_value=True)
    def test_cache_follows_content_and_variant_order(self, _):
        with patch("product_vision.classify", side_effect=[prediction(), prediction(color="brown",detail="zipper")]) as run:
            self.store.create_product("Mẫu mới",self.files)
            a,b = [s["base"] for s in self.store.image_set("P001","D")["slots"]]
            self.store.assign_images("P001","D",{a:b,b:a},{})
            batch = self.store.plan("P001","ALL","photo")
            self.assertEqual(run.call_count,2)
            for t in batch["tasks"]:
                d = t["id"].endswith("D")
                self.assertEqual(t["vision"]["color"],"brown" if d else "black")
                self.assertIn("zipper" if d else "row of buttons", t["prompt"])
                self.assertIn("Ignore the second image",t["prompt"])
                self.assertIn("No dialogue",t["prompt"])
                if d:
                    self.assertIn("khóa kéo", t["scenes_vi"][0]["text"])
                    self.assertTrue(all(not s["voiceover_vi"] for s in t["scenes_vi"]))
            self.assertEqual(batch["estimated_credits"],50)

    @patch("product_vision.available",return_value=True)
    def test_review_changes_live_prompt_not_snapshot(self,_):
        with patch("product_vision.detect",return_value=prediction()):
            self.store.create_product("Áo khoác",self.files[:1])
            saved = self.store.state()["records"][0]["tasks"]
            self.assertIn("row of buttons",saved[0]["prompt"])
            self.store.set_vision("P001",["detail"],[])
            updated = Store(self.root).plan("P001","ALL","photo")
            for t in updated["tasks"]:
                self.assertNotIn("row of buttons",t["prompt"])
                self.assertIn("black",t["prompt"])
            self.assertEqual(self.store.state()["records"][0]["tasks"],saved)
            with self.assertRaises(ValueError):
                self.store.set_vision("P001",["all"],[])
            with self.assertRaises(ValueError):
                self.store.set_vision("S05",["all"],[])
            with self.assertRaises(ValueError):
                self.store.set_vision("P001",["bad"],["detail"])
            self.store.set_vision("P001",["all"],["detail"])
            for mode in ("photo","extend","full","hd"):
                self.assertEqual(self.store.plan("P001","A",mode)["tasks"][0]["vision"]["status"],"off")
            q=QuickFlow(self.store,Lock(),self.root)
            with self.assertRaisesRegex(ValueError, "thay đổi"):
                q.start(dict(code="P001",variant="A",mode="photo",prompt=saved[0]["prompt"],
                             auto=False,repair=False,ending=True),background=False)

    @patch("product_vision.available",return_value=True)
    def test_secondary_detail_is_tied_to_its_reference(self,_):
        results=[prediction(detail=""),prediction(view="detail", color="",detail="zipper")]
        with patch("product_vision.detect",side_effect=results):
            self.store.create_product("Áo khoác",self.files)
        saved=self.store.state()["records"][0]["tasks"]
        self.assertTrue(all("zipper visible in the second image" in t["prompt"] for t in saved))
        self.assertTrue(all(t["vision"]["source"]==1 for t in saved))

    def test_bad_download_keeps_existing_model(self):
        from io import BytesIO
        target = self.root/next(iter(FILES))
        target.write_bytes(b"original")
        with patch("setup_product_vision.urlopen",return_value=BytesIO(b"wrong data")):
            with self.assertRaises(ValueError):
                install(self.root)
        self.assertEqual(target.read_bytes(),b"original")
        self.assertFalse(list(self.root.glob("*.partial")))

    @unittest.skipUnless(os.getenv("FLOW_TEST_VISION")=="1","Install the CLIP weights to run offline inference")
    def test_real_model_distinguishes_three_garments_with_same_name(self):
        self.assertTrue(vision.available())
        prompts = []
        criteria = [("S05","black","flecks"),("S09","brown","zipper"),("S10","red","collar")]
        for sku, color, detail in criteria:
            store = Store(self.root/sku)
            store.create_product("Mẫu thử", [("image.png",picture(sku).read_bytes())])
            tasks = store.plan("P001","ALL","photo")["tasks"]
            self.assertEqual(len(tasks),5)
            self.assertEqual(rows_of({"tasks":tasks}),store.state()["records"][0]["tasks"])
            for t in tasks:
                v=t["vision"]
                self.assertEqual(v["status"],"ready")
                self.assertEqual(v["group"],"garment")
                self.assertEqual(v["color"],color)
                self.assertEqual(v["detail"],detail)
                self.assertIn(vision.DETAILS[detail][1],t["prompt"])
                self.assertIn(color,t["prompt"])
                self.assertNotIn("leather",t["prompt"])
            prompts.append([t["prompt"] for t in tasks])
        for variants in zip(*prompts):
            self.assertEqual(len(set(variants)),3)


if __name__ == "__main__":
    unittest.main()
