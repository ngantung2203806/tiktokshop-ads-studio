"""Scene review, offline boundaries, saved drafts and HTTP guards."""
from http.client import HTTPConnection
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from local_writer import prompt, suggest
from scriptwriter import notes, validate
from setup_scriptwriter import install, MODEL
from studio_data import MODES, Store, package, picture, script

LINES = ["Bạn nhìn thấy gì khi áo bắt sáng?", "Để ý viền bện trên vai áo nhé.", "Ghé giỏ hàng xem mẫu này nhé."]


class WriterTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = Store(self.root)
        self.draft = self.store.writing("S05", "A")

    def test_modes_variants_history_and_reset(self):
        self.store.writer.save(self.draft, self.draft["revision"], LINES)
        fresh = Store(self.root)
        for mode in MODES:
            original, result = script("S05", "ALL", mode), fresh.plan("S05", "ALL", mode)
            self.assertEqual(original["estimated_credits"], result["estimated_credits"])
            self.assertEqual(original["tasks"][1:], result["tasks"][1:])
            row = result["tasks"][0]
            self.assertEqual([s["voiceover_vi"] for s in row["scenes_vi"]], LINES)
            self.assertEqual([(s["start"], s["end"]) for s in row["scenes_vi"]], [(0,4),(4,10),(10,15)])
            for key in ("prompt", "inputs", "outro"):
                self.assertEqual(row.get(key), original["tasks"][0].get(key))
        self.assertIn(LINES[0], notes("S05", fresh.name("S05"), result).decode("utf-8-sig"))
        saved = fresh.save_script("S05", "A", "photo")
        archive = self.root / "draft.zip"
        package(fresh.plan("S05", "A", "photo"), archive)
        with ZipFile(archive) as bundle:
            task = json.loads(bundle.read("plan.json"))["tasks"][0]
            self.assertEqual(task["scenes_vi"][1]["text"], LINES[1])
            self.assertFalse(any("writer" in key for key in bundle.namelist()))
        with self.assertRaises(ValueError):
            current = fresh.writing("S05","A")
            fresh.writer.save(current, self.draft["revision"], None)
        fresh.writer.save(current, current["revision"], None)
        self.assertEqual(fresh.plan("S05","A","photo"), script("S05","A","photo"))
        self.assertEqual(fresh.read()[saved["id"]]["tasks"][0]["scenes_vi"][0]["text"], LINES[0])

    def test_no_spoken_copy_for_asmr(self):
        d = self.store.writing("S10","D")
        self.store.writer.save(d, d["revision"], LINES)
        for mode in MODES:
            scene = self.store.plan("S10","D",mode)["tasks"][0]["scenes_vi"]
            self.assertFalse(any(s["voiceover_vi"] for s in scene))
        with self.assertRaises(ValueError):
            suggest(d, "friendly")

    def test_invalid_download_never_replaces_existing_model(self):
        existing = self.root / MODEL
        existing.write_bytes(b"old")
        with patch("setup_scriptwriter.urlopen", return_value=BytesIO(b"incomplete")):
            with self.assertRaisesRegex(ValueError, "không đúng"):
                install(self.root)
        self.assertEqual(existing.read_bytes(), b"old")

    def test_ready_to_use_hooks_for_each_catalog_script(self):
        for code in ("S05", "S09", "S10"):
            for variant in "ABCDE":
                draft = self.store.writing(code, variant)
                self.assertEqual(len(set(draft["hooks"])), 3)
                for hook in draft["hooks"]:
                    validate([hook, *draft["original"][1:]])

    @patch("product_vision.available", return_value=True)
    @patch("product_vision.detect", return_value=dict(group="garment", view="flat", color="black", detail="buttons"))
    def test_selected_facts_and_stale_copy(self, *_):
        self.store.create_product("Áo kiểu", [("ảnh.png", picture("S05").read_bytes())])
        before = self.store.writing("P001","A")
        self.assertIn("hàng nút", prompt(before, "friendly"))
        self.assertIn("đen", prompt(before, "short"))
        self.store.writer.save(before, before["revision"], LINES)
        self.store.set_vision("P001", ["detail","color"], [])
        after = self.store.writing("P001","A")
        self.assertTrue(after["stale"])
        self.assertNotIn("hàng nút", prompt(after, "friendly"))
        self.assertNotIn("đen", prompt(after, "friendly"))
        self.assertNotEqual(after["lines"], LINES)
        self.assertNotIn("edited_vi", self.store.plan("P001","A","photo")["tasks"][0])
        with self.assertRaises(ValueError):
            self.store.writer.save(after, before["revision"], LINES)

    def test_photo_change_invalidates_copy(self):
        self.store.writer.save(self.draft, self.draft["revision"], LINES)
        slots = self.store.image_set("S05","A")["slots"]
        key = self.store.images.add("S05", "ảnh.png", picture("S09").read_bytes())["key"]
        self.store.assign_images("S05","A",{slots[1]["base"]:key},{})
        self.assertTrue(self.store.writing("S05","A")["stale"])
        batch = self.store.plan("S05","ALL","photo")
        self.assertTrue(batch["warnings"])
        self.assertNotIn("edited_vi",batch["tasks"][0])

    def test_limits_path_and_claims(self):
        for text in ("", "x\nx", "đặt qua zalo", "đảm bảo đúng", "Chỉ 99k", "123.000đ", "hàng da thật",
                     "mở https://test.vn", "giảm 20%", "thử " * 15, "a"*181, 42, "chữa khỏi"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate([text, *LINES[1:]])
        for code, variant in (("../S05","A"), ("S05","ALL"), ("S09","../A")):
            with self.assertRaises(ValueError):
                self.store.writing(code,variant)

    @patch("local_writer.complete")
    def test_generated_copy_checked_before_review(self, infer):
        ready = dict(self.draft, available=True)
        with self.assertRaises(ValueError):
            suggest(dict(ready,available=False), "short")
        infer.assert_not_called()
        for response in ("Sai", "Bạn muốn mua không?\nGiá 50k."):
            infer.return_value = response
            with self.assertRaises(ValueError):
                suggest(ready, "curious")
        infer.return_value = "Mẫu này màu đỏ?\nNhìn vai áo nhé."
        safe = suggest(ready, "short")
        self.assertNotIn("đỏ", str(safe))
        self.assertEqual(safe["fallback"], [0])
        infer.return_value = "Điều gì đó sáng trong bóng đêm?\nMình và bạn nói chuyện như bạn bè."
        self.assertEqual(suggest(ready, "friendly")["fallback"], [0,1])
        infer.return_value = "Bạn thích kiểu dáng nào?\nChúng ta cùng khám phá hôm nay."
        self.assertEqual(suggest(ready, "short")["fallback"], [0,1])
        infer.return_value = "\n".join(LINES[:2])
        self.assertEqual(suggest(ready, "short")["lines"][:2], LINES[:2])
        self.assertEqual(self.store.writing("S05","A")["lines"], self.draft["lines"])

    @unittest.skipUnless(os.getenv("FLOW_TEST_WRITER"), "Optional local Qwen3 model")
    def test_real_local_inference(self):
        result = suggest(self.draft,"friendly")
        self.assertEqual(validate(result["lines"]), result["lines"])
        self.assertNotIn("<|", str(result))

    def test_http_locks_and_origin(self):
        server = StudioServer(self.root)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        data = dict(code="S05", variant="A", previous=self.draft["revision"], tone="short", lines=LINES)

        def call(route, headers=None):
            conn = HTTPConnection(server.host, timeout=10)
            try:
                conn.request("POST", "/api/writer/"+route, json.dumps(data), headers or {"X-Flow":"studio"})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()

        self.assertEqual(call("apply", {"Origin":"https://example.org","X-Flow":"studio"})[0],403)
        with server.writer_lock:
            self.assertEqual(call("suggest")[0],400)
        def fake_ai(draft, tone):
            return dict(locked=server.lock.locked())
        with patch("dashboard.suggest", side_effect=fake_ai):
            self.assertEqual(call("suggest"),(200,{"locked":False}))
        with patch.object(server.quick, "view", return_value=dict(code="S05",variant="A",state="waiting")):
            self.assertEqual(call("apply")[0],400)
        self.assertEqual(call("apply")[0],200)
        self.assertEqual(call("apply")[0],400)
