"""Local TikTok post kits. All decisions and calendar rows below are test fixtures."""
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from post_kit import PostKits, extract_cover, suggestions, text_fields
from studio_data import STORIES
from test_product_images import fixture


class PostKitTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.server = StudioServer(self.root / "data", downloads=self.root)
        self.addCleanup(self.server.server_close)
        self.store = self.server.store
        self.reviews = self.server.quality
        self.kits = self.server.kits
        self.source = self.root / "mock.mp4"
        self.source.write_bytes(b"local sample video")
        self.out = self.root / "result.zip"
        self.key = self.video("S05")
        self.approve()

    def video(self, code):
        rows = self.store.read()
        info = dict(width=1080, height=1920, duration_sec=15)
        video = self.store.register_video(rows, self.source, code, f"{code} internal", [], info)
        self.store.write(rows)
        return video["id"]

    def approve(self, token="test-token", variant="A", decision="approved"):
        view = self.reviews.view(self.key, variant, True)
        self.reviews.save(self.key, dict(variant=variant, revision=view["revision"], token=token,
                          ending=True, note="secret reviewer", flags=1, decision=decision, seconds=10,
                          times=[0, 1.25, 6.5, 8], checks=[dict(issues=[dict(at=6, until=7)])]))

    def event(self, **changes):
        row = dict(code="S05", variant="A", mode="photo", video=self.key, title="secret title",
                   status="planned", note="secret note", at="2030-02-01T20:30", actual=111)
        row.update(changes)
        return self.store.event(row)

    def request(self, q=None, **changes):
        q = q or self.kits.view(self.key)
        data = dict(op="save", video=q["video"], version=q["version"], token=q["token"],
                    coverMs=q["coverMs"], caption=q["caption"], tags=q["tags"], event=q["event"],
                    eventVersion=next((e["modified"] for e in q["events"] if e["id"] == q["event"]), ""))
        return {**data, **changes}

    def test_copy_and_validation(self):
        self.assertEqual(text_fields("Áo đen\r\nGóc nghiêng", "ÁoĐen #áođen #ThờiTrang")["text"],
                         "Áo đen\nGóc nghiêng\n\n#ÁoĐen #ThờiTrang")
        for line in ("", " ", "b"*1201, "chữa\nkhỏi", "mời qua Zalo", "250.000đ",
                     "www.shop.vn", "gọi 090 123 4567", "100%", "da thật", "Cam\u200b kết"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                text_fields(line, "")
        for tags in ("##tag", "#abc!", "#123", "#Facebook", "#test "*13, "a"*49):
            with self.subTest(tags=tags), self.assertRaises(ValueError):
                text_fields("Xem góc khác", tags)
        result = self.kits.command(self.request(op="copy", tags="AoDen #aoden"))
        self.assertIn("\n\n#AoDen", result["text"])
        self.assertFalse(self.kits.root.exists())

    def test_suggestions_cover_all_scripts_and_custom_products(self):
        for code in STORIES:
            for variant in "ABCDE":
                ideas, tags = suggestions(self.store, code, variant)
                self.assertEqual(len({i["caption"] for i in ideas}), 3)
                self.assertIn("#TikTokShop", tags)
                for item in ideas:
                    text_fields(item["caption"], tags)
        with patch("product_vision.available", return_value=False):
            self.store.create_product("Túi đeo vai", [("product.png", fixture("PNG"))])
            self.source.write_bytes(b"new video")
            self.key = self.video("P001")
            self.approve(variant="D")
            q = self.kits.view(self.key)
            self.assertIn("#TuiVi", q["tags"])
            self.assertIn("#ASMR", q["tags"])
            self.assertIn("Túi đeo vai", q["caption"])
            self.assertNotIn("Giữ máy", q["caption"])

    def test_applied_copy_and_saved_draft_survive_restart(self):
        edit = self.store.writing("S05", "A")
        lines = ["Ánh kim trên tay áo trông thế nào?", *edit["lines"][1:]]
        self.store.writer.save(edit, edit["revision"], lines)
        view = self.kits.view(self.key)
        self.assertTrue(view["caption"].startswith(lines[0]))
        self.assertEqual(view["coverMs"], 8000)
        old = self.request(view, caption="Bản nháp riêng", coverMs=3650)
        self.kits.command(old)
        with self.assertRaisesRegex(ValueError, "cửa sổ khác"):
            self.kits.command(old)
        reopened = PostKits(self.store, self.reviews, self.server.lock)
        current = reopened.view(self.key)
        self.assertTrue(current["saved"])
        self.assertEqual(current["coverMs"], 3650)
        self.assertEqual(current["caption"], "Bản nháp riêng")
        self.assertNotIn("Bản nháp riêng", self.store.path.read_text(encoding="utf8"))

    def test_archive_contains_only_selected_assets_and_calendar_in_utc(self):
        self.event(variant="B", at="2030-02-03T13:00")
        self.event(status="draft", at="")
        event = self.event()
        draft = self.request()
        self.assertEqual(draft["event"], event["id"])
        before = self.store.path.read_bytes()
        version = self.kits.command(draft)["version"]
        with patch("post_kit.extract_cover", return_value=b"cover") as frame:
            name = self.kits.export(self.key, version, self.out)
            self.assertEqual(frame.call_args.args[1], draft["coverMs"])
        self.assertEqual(name, "S05-A-Bo-dang.zip")
        with ZipFile(self.out) as bundle:
            self.assertEqual(sorted(bundle.namelist()),
                             ["S05-A.mp4", "anh-bia.jpg", "caption.txt", "huong-dan.txt", "lich-dang.ics"])
            self.assertEqual(bundle.read("S05-A.mp4"), self.source.read_bytes())
            self.assertEqual(bundle.read("anh-bia.jpg"), b"cover")
            caption = bundle.read("caption.txt").decode("utf8")
            self.assertIn(draft["caption"]+"\n\n"+draft["tags"], caption)
            ics = bundle.read("lich-dang.ics")
            self.assertIn(b"DTSTART:20300201T133000Z", ics)
            self.assertEqual(ics.count(b"BEGIN:VEVENT"), 1)
            self.assertIn("Nội dung do AI tạo", bundle.read("huong-dan.txt").decode("utf8"))
        self.assertNotIn(b"secret", self.out.read_bytes())
        self.assertNotIn(str(self.root).encode(), self.out.read_bytes())
        self.assertEqual(before, self.store.path.read_bytes())
        self.assertFalse(self.server.queue.book.entries)

    def test_optional_schedule_and_changed_calendar(self):
        row = self.event()
        self.event(at="2030-03-15T09:00")
        view = self.kits.view(self.key)
        self.assertEqual(view["event"], "")
        no_event = self.kits.command(self.request(view))
        with patch("post_kit.extract_cover", return_value=b"cover"):
            self.kits.export(self.key, no_event["version"], self.out)
        with ZipFile(self.out) as archive:
            self.assertNotIn("lich-dang.ics", archive.namelist())
        selected = self.request(event=row["id"], eventVersion=row["modified"])
        version = self.kits.command(selected)["version"]
        self.store.event({**row, "at":"2030-04-21T12:15"})
        self.assertTrue(self.kits.view(self.key)["stale"])
        with self.assertRaisesRegex(ValueError, "Lịch đăng"):
            self.kits.export(self.key, version, self.out)
        with self.assertRaisesRegex(ValueError, "Lịch đăng"):
            self.kits.command({**selected, "version":version})

    def test_changed_approval_and_invalid_inputs(self):
        previous = self.request()
        version = self.kits.command(previous)["version"]
        self.approve("rejected", decision="fix")
        self.assertFalse(self.kits.view(self.key)["ready"])
        with self.assertRaises(ValueError):
            self.kits.export(self.key, version, self.out)
        with self.assertRaises(ValueError):
            self.kits.command(previous)
        with self.assertRaises(ValueError):
            self.kits.cover(self.key, previous["token"], 1)
        self.approve("new", variant="B")
        self.assertTrue(self.kits.view(self.key)["stale"])
        for ms in (True, -1, 15000, 4.5, "0"):
            with self.assertRaises(ValueError):
                self.kits.command(self.request(coverMs=ms))
        with self.assertRaises(ValueError):
            self.kits.view("../none")
        with self.assertRaises(ValueError):
            self.kits.export(self.key, version, self.out)

    def test_mutations_during_export_cancel_delivery_and_release_lock(self):
        version = self.kits.command(self.request())["version"]
        def change(*args):
            self.approve("revoked", decision="fix")
            return b"cover"
        with patch("post_kit.extract_cover", side_effect=change), self.assertRaises(ValueError):
            self.kits.export(self.key, version, self.out)
        self.approve("approved-again")
        version = self.kits.command(self.request())["version"]
        def tamper(path, at):
            path.write_bytes(b"modified media")
            return b"cover"
        with patch("post_kit.extract_cover", side_effect=tamper), self.assertRaisesRegex(ValueError, "Tệp video"):
            self.kits.export(self.key, version, self.out)
        self.assertFalse(self.kits.view(self.key)["ready"])

    @unittest.skipUnless(os.getenv("TEST_QUALITY_MP4"), "Needs an approved test fixture MP4")
    def test_real_cover_frame(self):
        clip = Path(os.environ["TEST_QUALITY_MP4"])
        image = Image.open(BytesIO(extract_cover(clip, 7800)))
        self.assertEqual(image.format, "JPEG")
        self.assertEqual(image.size, (1080, 1920))


if __name__ == "__main__":
    unittest.main()
