"""Offline credit accounting and recovery. The bridge never submits a Flow generation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from credit_control import DuplicateVideo, flow_key
from dashboard import StudioServer
from test_production_queue import render_stub


class CreditTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.now = datetime(2026, 12, 31, 16, 59, tzinfo=timezone.utc)
        self.restart()

    def restart(self):
        if hasattr(self, "server"):
            self.server.server_close()
        self.server = StudioServer(self.root / "data", downloads=self.root)
        self.addCleanup(self.server.server_close)
        self.q = self.server.queue
        self.quick = self.server.quick
        self.book = self.q.book
        self.book.clock = lambda: self.now
        with self.server.lock:
            self.q.open()

    def edit(self, op, **kwargs):
        with self.server.lock:
            return self.q.budget(dict(op=op, version=self.book.data["version"], **kwargs))

    def settle(self, job, actual):
        return self.edit("settle", id=job, actual=actual, day=self.book.today())

    def start(self, variant="A", **kwargs):
        with self.server.lock:
            self.q.before_quick()
            return self.quick.start(dict(code="S05", variant=variant, mode="photo", auto=False, repair=False,
                                         ending=True, **kwargs), background=False)["id"]

    def queue(self, op, **kwargs):
        with self.server.lock:
            return self.q.command(dict(op=op, **kwargs))

    def add(self, variants="A", speaker=None):
        return self.queue("add", codes=["S05"], variants=list(variants), speaker=speaker, repair=False, auto=False)["rows"]

    def attach(self, row):
        with tempfile.TemporaryDirectory(dir=self.server.store.root) as tmp:
            clip = Path(tmp) / "clip.mp4"
            clip.write_bytes(b"0000ftypisom" + row["id"].encode())
            self.q.receive(row["id"], clip)

    def drain(self):
        self.queue("run")
        self.q.worker.join(6)
        self.assertFalse(self.q.worker.is_alive())
        return self.q.view()["rows"]

    def test_day_month_limits_holds_and_real_quote_are_separate(self):
        self.edit("limits", daily=15, monthly=17)
        self.edit("manual", day=self.book.today(), actual=2)
        job = self.start()
        self.quick.bridge(dict(op="claim", id=job))
        self.quick.bridge(dict(op="filled", id=job, quote=7))
        report = self.q.budget()
        self.assertEqual(report["daily"], dict(held=10, left=3, limit=15, spent=2, alert="near"))
        self.assertEqual(report["monthly"]["alert"], "")
        self.assertEqual(report["entries"][0]["quote"], 7)
        with self.assertRaises(ValueError):
            self.settle(job, 0)
        self.quick.cancel(job)
        with self.assertRaisesRegex(ValueError, "ngày"):
            self.start("B")
        self.assertEqual(self.settle(job, 8)["daily"]["left"], 5)
        self.assertEqual(self.settle(job, 7)["daily"]["spent"], 9)
        self.edit("limits", daily=None, monthly=17)
        with self.assertRaisesRegex(ValueError, "tháng"):
            self.start("B")
        # An overrun must be recordable even if new jobs are blocked.
        self.assertEqual(self.settle(job, 40)["monthly"]["left"], 0)
        self.assertEqual(len(self.book.entries), 2)

    def test_vietnam_rollover_and_outstanding_holds(self):
        self.edit("limits", daily=20, monthly=30)
        self.edit("manual", day="2026-12-31", actual=5)
        job = self.start()
        self.now = datetime(2026, 12, 31, 17, 0, tzinfo=timezone.utc)
        self.restart()
        after = self.q.budget()
        self.assertEqual(after["today"], "2027-01-01")
        self.assertEqual((after["daily"]["left"], after["monthly"]["left"]), (10, 20))
        with self.assertRaisesRegex(ValueError, "đối soát"):
            self.start(repeat=job)
        self.edit("settle", id=job, actual=5, day="2026-12-31")
        self.assertEqual(self.book.totals()["daily"]["left"], 20)
        self.edit("manual", day="2027-01-01", actual=5)
        self.now = datetime(2027, 1, 2, tzinfo=timezone.utc)
        self.assertEqual(self.book.totals()["monthly"]["spent"], 5)
        self.assertEqual(self.book.totals()["daily"]["spent"], 0)

    def test_strict_amounts_revision_conflict_and_atomic_save(self):
        for bad in (True, -1, 1.25, 10**9, "10"):
            with self.assertRaises(ValueError):
                self.edit("limits", daily=bad, monthly=None)
            with self.assertRaises(ValueError):
                self.edit("manual", actual=bad, day=self.book.today())
        with self.assertRaises(ValueError):
            self.edit("manual", day="2030-01-01", actual=2)
        old = self.book.data["version"]
        self.edit("limits", daily=0, monthly=None)
        with self.assertRaises(ValueError):
            self.q.budget(dict(op="manual", version=old, day=self.book.today(), actual=8))
        with patch("credit_control.atomic_write", side_effect=OSError):
            with self.assertRaises(OSError):
                self.edit("limits", daily=None, monthly=None)
        self.assertEqual(self.book.totals()["daily"]["limit"], 0)
        with self.assertRaisesRegex(ValueError, "ngày"):
            self.start()
        self.assertEqual(self.quick.view()["state"], "idle")
        self.assertFalse(self.book.entries)

    def test_duplicate_protection_crosses_queue_removal_and_ignores_post_edits(self):
        row = self.add()[0]
        self.attach(row)
        with patch("production_queue.process", side_effect=render_stub):
            self.drain()
        self.queue("remove", id=row["id"])
        draft = self.server.store.writing("S05", "A")
        self.server.store.writer.save(draft, draft["revision"], ["Thử chiếc áo này nhé.", *draft["lines"][1:]])
        self.restart()
        with self.assertRaises(DuplicateVideo) as error:
            self.start()
        self.assertEqual(error.exception.prior, row["id"])
        with self.assertRaises(DuplicateVideo):
            self.start(repeat="0"*32)
        job = self.start(repeat=row["id"])
        self.quick.cancel(job)
        self.settle(job, 0)
        self.assertEqual(self.book.totals()["monthly"]["spent"], 0)
        self.assertIsNone(self.q.budget()["average"])
        self.assertNotIn("prompt", self.book.path.read_text(encoding="utf8"))
        self.assertNotIn(str(self.root), self.book.path.read_text(encoding="utf8"))

    def test_detect_an_existing_pre_ledger_export_without_assuming_what_it_cost(self):
        store = self.server.store
        clip = self.root / "old.mp4"
        clip.write_bytes(b"legacy")
        rows = store.read()
        info = dict(width=360, height=640, duration_sec=10)
        old = store.register_video(rows, clip, "S05", "S05-A · Gốc 360p", [], info)
        store.write(rows)
        with self.assertRaises(DuplicateVideo) as found:
            self.start()
        self.assertEqual(found.exception.prior, old["id"])
        self.assertFalse(self.book.entries)
        self.start(repeat=old["id"])
        self.assertEqual(self.book.totals()["daily"]["held"], 10)

    def test_reordered_sources_and_new_prompt_have_different_keys(self):
        task = self.server.store.plan("S05", "A", "photo")["tasks"][0]
        prior = flow_key("S05", "A", task)
        self.assertNotEqual(prior, flow_key("S05", "A", {**task, "inputs":task["inputs"][::-1]}))
        self.assertNotEqual(prior, flow_key("S05", "A", {**task, "prompt":"another prompt"}))
        self.assertEqual(prior, flow_key("S05", "A", {**task, "outro":{}, "scenes_vi":[]}))

    def test_paid_repeats_and_prior_video_are_not_bypassed_by_queue(self):
        job = self.start()
        self.quick.cancel(job)
        self.settle(job, 10)
        row = self.add()[0]
        with self.assertRaises(DuplicateVideo):
            self.queue("start", id=row["id"])
        self.assertEqual(self.q.view()["rows"][0]["state"], "ready")
        self.queue("start", id=row["id"], repeat=job)
        self.assertEqual(self.q.budget()["pending"], 1)

    def test_tightening_limits_blocks_extension_and_pause_survives_restart(self):
        row = self.add()[0]
        self.queue("start", id=row["id"])
        job = self.quick.job
        self.edit("limits", daily=0, monthly=None)
        with self.assertRaisesRegex(ValueError, "ngày"):
            self.quick.bridge(dict(op="claim", id=job))
        self.edit("pause")
        self.assertTrue(self.quick.stop.is_set())
        self.assertEqual(self.quick.view()["state"], "cancelled")
        self.restart()
        self.assertEqual(self.q.view()["rows"][0]["state"], "review")
        self.assertTrue(self.book.paused)
        self.assertEqual(self.book.totals()["pending"], 1)
        self.attach(row)
        with self.assertRaisesRegex(ValueError, "tạm dừng"):
            self.queue("run")
        with self.assertRaisesRegex(ValueError, "tạm dừng"):
            self.start("B")
        self.edit("resume")
        with patch("production_queue.process", side_effect=render_stub):
            result = self.drain()[0]
        self.assertEqual(result["state"], "done")
        ledger = self.settle(job, 7)
        self.assertEqual((ledger["completed"], ledger["average"]), (1, 7))
        self.assertEqual(ledger["entries"][0]["video"], result["outputs"]["ending"])

    def test_local_retry_once_and_no_retry_for_validation_errors(self):
        for row in self.add("ABC"):
            self.attach(row)
        attempts = []
        def simulate(*args):
            key = args[1]["id"][-1]
            attempts.append(key)
            if key == "A" and attempts.count(key) == 2:
                return render_stub(*args)
            if key == "B":
                raise ValueError("Sai độ dài.")
            raise OSError("locked")
        with patch("production_queue.process", side_effect=simulate):
            rows = self.drain()
        self.assertEqual(attempts, list("AABCC"))
        self.assertEqual([r["state"] for r in rows], ["done","failed","failed"])
        self.assertEqual(self.book.totals()["pending"], 0)
        self.assertEqual(self.quick.view()["state"], "idle")

    @patch("voice_vi.available", return_value=True)
    def test_retry_voice_only(self, _):
        self.attach(self.add(speaker=1)[0])
        with patch("production_queue.process", side_effect=render_stub) as render, \
                patch.object(self.server.voice,"run", side_effect=[OSError(), {"video":"f"*64}]) as voice:
            result = self.drain()[0]
        self.assertEqual((render.call_count, voice.call_count), (1, 2))
        self.assertEqual(result["outputs"]["voice"], "f"*64)

    def test_recover_an_interrupted_encoder_but_never_restart_flow(self):
        one, two = self.add("AB")
        self.attach(one)
        self.attach(two)
        self.q.get(one["id"]).update(state="processing", stage="render")
        self.q.get(two["id"]).update(state="processing", stage="render", retries=1)
        self.q.save()
        with patch("production_queue.process", side_effect=render_stub) as render:
            self.restart()
            self.q.worker.join(6)
            self.assertEqual(render.call_count, 1)
        self.assertEqual([r["state"] for r in self.q.view()["rows"]], ["done","review"])
        self.assertEqual(self.quick.view()["state"], "idle")
        self.assertEqual(self.book.totals()["daily"]["held"], 0)

    def test_pause_finishes_current_file_then_stops(self):
        entered, resume = Event(), Event()
        def block(*args):
            entered.set()
            resume.wait(6)
            return render_stub(*args)
        for row in self.add("AB"):
            self.attach(row)
        with patch("production_queue.process", side_effect=block):
            self.queue("run")
            try:
                self.assertTrue(entered.wait(5))
                self.edit("pause")
            finally:
                resume.set()
            self.q.worker.join(6)
        self.assertEqual([r["state"] for r in self.q.view()["rows"]], ["done","attached"])
        self.assertTrue(self.book.paused)

    def test_http_origin_and_concurrent_starts(self):
        Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.shutdown)
        def post(route, data, origin=None):
            client = HTTPConnection(self.server.host,timeout=8)
            headers = {"X-Flow":"studio"}
            if origin:
                headers["Origin"] = origin
            client.request("POST", "/api/"+route, json.dumps(data), headers)
            response = client.getresponse()
            response.read()
            client.close()
            return response.status
        self.assertEqual(post("budget", dict(op="pause"), "https://flow.google.com"), 403)
        self.edit("limits", daily=10, monthly=10)
        args = dict(code="S05", variant="A", mode="photo", auto=False, repair=False, ending=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(lambda _:post("quick/start", args), range(2)))
        self.assertEqual(sorted(result), [200,400])
        self.assertEqual(self.q.budget()["daily"]["held"], 10)
        self.assertEqual(post("budget", dict(op="pause")), 200)
        self.assertEqual(post("quick/bridge",dict(op="claim",id=self.quick.job)),400)
        self.assertEqual(post("voice/render",{}),400)
