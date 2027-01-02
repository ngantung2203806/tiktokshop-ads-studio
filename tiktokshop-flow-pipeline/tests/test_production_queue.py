"""Phase 7 offline tests. No Chrome, paid Flow runs or private project data."""
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch

from PIL import Image

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from studio_data import MODES


def render_stub(source, task, folder, repair, ending, step):
    info = dict(width=360, height=640, duration_sec=10)
    files = [("original", source, info, "Gốc")]
    step("inspect")
    for kind in (["full", "ending"] if ending else ["full"]):
        path = folder / (kind + ".mp4")
        path.write_bytes(source.read_bytes() + kind.encode())
        files.append((kind, path, dict(width=1080, height=1920, duration_sec=15 if kind == "ending" else 10), kind))
    return files, ["Cần xem lại"], False


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.restart()

    def restart(self):
        if hasattr(self, "server"):
            self.server.server_close()
        self.server = StudioServer(self.base / "studio", downloads=self.base)
        self.addCleanup(self.server.server_close)
        self.q = self.server.queue
        self.store = self.server.store

    def command(self, op, **kwargs):
        with self.server.lock:
            return self.q.command(dict(op=op, **kwargs))

    def add(self, variants="ABCDE", codes=("S05",), **kwargs):
        return self.command("add", codes=list(codes), variants=list(variants), auto=False, repair=True, **kwargs)

    def attach(self, row, contents=b"example"):
        file = self.base / "clip.mp4"
        file.write_bytes(b"0000ftypisom"+contents)
        with tempfile.TemporaryDirectory(dir=self.store.root) as tmp:
            staged = Path(tmp) / "copy.mp4"
            staged.write_bytes(file.read_bytes())
            self.q.receive(row["id"], staged)
        return file

    def drain(self):
        self.command("run")
        self.q.worker.join(8)
        self.assertFalse(self.q.worker.is_alive())
        return self.q.view()["rows"]

    @patch("product_vision.available", return_value=False)
    def test_fifty_plans_saved_deduplicated_and_ordered(self, _):
        image = BytesIO()
        Image.new("RGB", (360, 480), "blue").save(image, "PNG")
        codes = [self.store.create_product(f"Áo mẫu {n}", [("main.png", image.getvalue())])["code"]
                 for n in range(10)]
        data = self.add(codes=codes)
        self.assertEqual((data["added"], data["estimated"]), (50, 50*MODES["photo"]))
        self.assertEqual(len({(r["code"], r["variant"]) for r in data["rows"]}), 50)
        self.assertNotIn("prompt", self.q.path.read_text(encoding="utf8"))
        self.assertNotIn(str(self.base), self.q.path.read_text(encoding="utf8"))
        last = data["rows"][-1]["id"]
        self.command("first", id=last)
        self.restart()
        other = self.add("AAB", codes+codes)
        self.assertEqual((other["added"], other["skipped"], other["rows"][0]["id"]), (0, 20, last))
        self.assertEqual(self.server.quick.view()["state"], "idle")
        self.assertNotIn(last, self.store.path.read_text(encoding="utf8"))

    def test_invalid_batch_is_atomic(self):
        for changes in [dict(codes=["S05", "S01"]), dict(codes=[]), dict(variants=["F"]),
                        dict(speaker=True), dict(auto=1), dict(repair="false")]:
            with self.assertRaises(ValueError):
                self.q.command(dict(dict(op="add", codes=["S05"], variants=["A"], auto=False, repair=True), **changes))
        self.assertEqual(self.q.view()["rows"], [])
        with self.assertRaises(ValueError):
            self.command("start", id="../clip")
        with self.assertRaises(ValueError):
            self.command("run")

    def test_one_owner_and_interrupted_handoff(self):
        first, second = self.add("AB")["rows"]
        with StudioServer(self.store.root) as other:
            with self.assertRaisesRegex(ValueError, "cửa sổ"):
                other.queue.view()
        self.command("start", id=first["id"])
        self.assertEqual(self.server.quick.view()["queueId"], first["id"])
        for op, row in [("start", second), ("remove", first), ("refresh", first)]:
            with self.assertRaises(ValueError):
                self.command(op, id=row["id"])
        self.restart()
        self.assertEqual(self.server.quick.view()["state"], "idle")
        self.assertEqual(self.q.view()["rows"][0]["state"], "review")
        with self.assertRaises(ValueError):
            self.command("start", id=first["id"])
        self.command("refresh", id=first["id"])
        with self.assertRaisesRegex(ValueError, "tạm giữ"):
            self.command("start", id=first["id"])
        ledger = self.q.budget()
        self.q.budget(dict(op="settle", version=ledger["version"], id=ledger["entries"][0]["id"],
                           actual=0, day=ledger["today"]))
        self.command("start", id=first["id"])
        self.server.quick.cancel(self.server.quick.job)
        self.assertEqual(self.q.view()["rows"][0]["state"], "review")

    def test_changed_script_requires_review_before_handoff_or_local_render(self):
        first, second = self.add("AB")["rows"]
        self.attach(second)
        for variant in "AB":
            draft = self.store.writing("S05", variant)
            self.store.writer.save(draft, draft["revision"], ["Cùng xem áo này nhé.", *draft["lines"][1:]])
        with self.assertRaisesRegex(ValueError, "đã đổi"):
            self.command("start", id=first["id"])
        self.assertEqual(self.server.quick.view()["state"], "idle")
        with patch("production_queue.process") as render:
            self.assertEqual([r["state"] for r in self.drain()], ["review", "review"])
            render.assert_not_called()
        self.command("refresh", id=second["id"])
        with patch("production_queue.process", side_effect=render_stub):
            self.assertEqual(self.drain()[1]["state"], "done")

    def test_offline_batch_continues_past_bad_file_and_retains_originals(self):
        one, two, three = self.add("ABC")["rows"]
        file = self.attach(one)
        with self.assertRaisesRegex(ValueError, "đã được gắn"):
            self.attach(two)
        self.assertTrue(file.exists())
        self.attach(two, b"two")
        last = self.attach(three, b"three")
        self.restart()
        self.assertEqual(self.q.view()["estimated"], 0)
        self.q.source(one).write_bytes(b"changed")
        with patch("production_queue.process", side_effect=render_stub) as render:
            rows = self.drain()
        self.assertEqual([r["state"] for r in rows], ["failed", "done", "done"])
        self.assertEqual(render.call_count, 2)
        self.assertEqual(self.server.quick.view()["state"], "idle")
        self.assertTrue(last.is_file())
        self.assertTrue(self.q.source(one).is_file())
        self.assertFalse(self.q.source(two).exists())
        self.command("detach", id=one["id"])
        self.command("remove", id=two["id"])
        self.assertEqual(len(self.store.read()), 6)
        self.assertEqual(self.q.view()["estimated"], MODES["photo"])
        self.assertFalse(self.q.source(one).exists())

    @patch("voice_vi.available", return_value=True)
    def test_narration_retry_preserves_full_and_skips_asmr(self, _):
        one, two = self.add("AD", speaker=0)["rows"]
        self.assertIsNone(two["speaker"])
        self.attach(one, b"one")
        self.attach(two, b"two")
        with patch("production_queue.process", side_effect=render_stub), \
                patch.object(self.server.voice, "run", side_effect=ValueError("Thử giọng khác")) as voice:
            failed, done = self.drain()
        voice.assert_called_once()
        self.assertEqual(failed["state"], "failed")
        self.assertIn("ending", done["outputs"])
        self.assertIn("full", failed["outputs"])
        self.restart()
        self.command("refresh", id=one["id"])
        with patch("production_queue.process") as render, \
                patch.object(self.server.voice, "run", return_value={"video": "a"*64}) as voice:
            row = self.drain()[0]
        self.assertEqual(voice.call_args.args[0]["video"], failed["outputs"]["full"])
        self.assertEqual(row["outputs"]["voice"], "a"*64)
        render.assert_not_called()
        self.assertEqual(self.q.view()["estimated"], 0)

    def test_pause_serializes_jobs_and_prevents_edits_during_render(self):
        entered, resume = Event(), Event()
        def block(*args):
            entered.set()
            resume.wait(5)
            return render_stub(*args)
        one, two = self.add("AB")["rows"]
        self.attach(one, b"one")
        self.attach(two, b"two")
        with patch("production_queue.process", side_effect=block):
            self.command("run")
            self.assertTrue(entered.wait(5))
            try:
                for action in [lambda: self.command("run"), lambda: self.command("remove", id=one["id"]),
                               self.q.before_quick, lambda: self.q.before_edit("S05")]:
                    with self.assertRaises(ValueError):
                        action()
                self.assertTrue(self.command("pause")["pausing"])
            finally:
                resume.set()
            self.q.worker.join(5)
        self.assertEqual([r["state"] for r in self.q.view()["rows"]], ["done", "attached"])

    def test_replaced_input_waits_for_another_run(self):
        entered, resume = Event(), Event()
        def block(*args):
            entered.set()
            resume.wait(5)
            return render_stub(*args)
        one, two = self.add("AB")["rows"]
        self.attach(one, b"one")
        self.attach(two, b"two")
        with patch("production_queue.process", side_effect=block):
            self.command("run")
            self.assertTrue(entered.wait(5))
            try:
                self.command("detach", id=two["id"])
                self.attach(two, b"replacement")
            finally:
                resume.set()
            self.q.worker.join(5)
        self.assertEqual([r["state"] for r in self.q.view()["rows"]], ["done", "attached"])

    def test_live_duplicate_cannot_overwrite_a_different_script(self):
        one, two = self.add("AB")["rows"]
        path = self.attach(one)
        self.command("start", id=two["id"])
        quick = self.server.quick
        with patch("quick_flow.process") as render:
            quick.upload(quick.job, path)
            quick.worker.join(5)
            render.assert_not_called()
        self.assertEqual(quick.view()["state"], "error")
        self.assertEqual([r["state"] for r in self.q.view()["rows"]], ["attached", "review"])
        self.assertTrue(path.exists())

    def test_quick_upload_writes_queue_before_next_browser_request(self):
        row = self.add("A")["rows"][0]
        self.command("start", id=row["id"])
        quick = self.server.quick
        path = self.base / "download.mp4"
        path.write_bytes(b"0000ftypisom")
        with patch("quick_flow.process", side_effect=render_stub):
            with self.server.lock:
                quick.upload(quick.job, path)
            quick.worker.join(5)
        persisted = json.loads(self.q.path.read_bytes())[0]
        self.assertEqual(persisted["state"], "done")
        self.assertEqual(persisted["outputs"], quick.view()["outputs"])
        self.assertEqual(persisted["warnings"], ["Cần xem lại"])
        self.restart()
        self.assertEqual(self.q.view()["estimated"], 0)
        self.assertEqual(self.add("A")["skipped"], 1)

    def test_http_rejects_untrusted_posts_and_missing_ids(self):
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        def post(path, headers):
            con = HTTPConnection(self.server.host, timeout=5)
            con.request("POST", path, b'{"op":"start","id":"missing"}', headers)
            response = con.getresponse()
            response.read()
            con.close()
            return response.status
        for url in ["/api/queue", "/api/upload?queue=missing"]:
            self.assertEqual(post(url, {}), 403)
            self.assertEqual(post(url, {"X-Flow":"studio", "Origin":"https://flow.google.com"}), 403)
            self.assertEqual(post(url, {"X-Flow":"studio"}), 400)
