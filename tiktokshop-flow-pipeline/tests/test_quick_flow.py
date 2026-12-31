"""Offline tests for Phase 4. No Google session or downloaded media required."""
import base64
from io import BytesIO
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
import tempfile
from threading import Lock, Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from flow_sparkle import estimate, restore_frame, FRAME, H, W
from quick_flow import QuickFlow, TTL
from studio_data import Store

CHOICE = dict(code="S05", variant="A", mode="photo", auto=True, repair=True, ending=True)


class QuickTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = Store(self.base / "library")
        self.time = 0
        self.q = QuickFlow(self.store, Lock(), self.base, clock=lambda: self.time)

    def start(self, **kwargs):
        self.job = self.q.start(dict(CHOICE, **kwargs), background=False)["id"]

    def poll(self, advance=0):
        self.time += advance
        self.q.poll(self.job)

    def test_only_one_local_draft(self):
        for changes in [dict(mode="hd"), dict(variant="ALL"), dict(auto="yes")]:
            with self.assertRaises(ValueError):
                self.start(**changes)
        self.start()
        with self.assertRaises(ValueError):
            self.start()
        self.q.cancel(self.job)
        self.start()
        self.assertEqual(self.q.view()["state"], "waiting")

    def test_bridge_scoped_and_one_shot(self):
        self.start()
        def call(op, **data):
            return self.q.bridge(dict(id=self.job, op=op, **data))
        summary = call("read")
        self.assertEqual(len(summary["names"]), 3)
        self.assertNotIn("path", json.dumps(summary))
        with self.assertRaises(ValueError):
            call("image", index=0)
        self.assertIn("10 seconds", call("claim")["prompt"])
        for index in [-1, 3, True, "../bad"]:
            with self.assertRaises(ValueError):
                call("image", index=index)
        image = call("image", index=1)
        self.assertEqual(image["name"], summary["names"][1])
        self.assertTrue(base64.b64decode(image["content"]).startswith(b"\x89PNG"))
        for op, args in [("claim", {}), ("filled", {"quote":11}), ("filled", {"quote":True})]:
            with self.assertRaises(ValueError):
                call(op, **args)
        call("filled", quote=10)
        self.assertEqual(self.q.view()["quote"], 10)
        with self.assertRaises(ValueError):
            call("image", index=0)
        self.q.cancel(self.job)
        with self.assertRaises(ValueError):
            call("read")

    def test_stale_tab_and_timeout(self):
        self.start()
        key = self.job
        self.q.cancel(key)
        self.start()
        with self.assertRaises(ValueError):
            self.q.bridge(dict(id=key, op="claim"))
        with self.assertRaises(ValueError):
            self.poll(TTL)
        self.assertEqual(self.q.view()["state"], "expired")

    def test_missing_downloads_allows_manual_handoff(self):
        self.q.folder = self.base / "missing"
        self.start()
        self.poll(10)
        self.assertFalse(self.q.view()["watching"])
        self.assertFalse(self.q.auto)
        self.assertEqual(self.q.view()["state"], "waiting")

    def test_skip_old_growing_and_partial(self):
        old = self.base / "old_abcdef12.mp4"
        old.write_bytes(b"test")
        self.start()
        old.write_bytes(b"new")
        clip = self.base / "clip_00000000.mp4"
        partial = self.base / (clip.name+".crdownload")
        partial.touch()
        clip.write_bytes(b"data")
        self.poll()
        self.poll(4)
        self.assertFalse(self.q.candidates)
        partial.unlink()
        clip.write_bytes(b"data-more")
        self.poll(2)
        self.assertFalse(self.q.candidates)
        with patch.object(self.q, "launch") as launch:
            self.poll(3)
            launch.assert_called_once()
            self.assertEqual(launch.call_args.args[0], clip)

    def test_unrelated_multiple_and_changed(self):
        self.start()
        a = self.base / "a.mp4"
        a.write_bytes(b"1")
        self.poll()
        self.poll(4)
        self.assertTrue(self.q.candidates)
        (self.base / "b_1a2b3c4d.mp4").write_bytes(b"2")
        self.poll()
        self.poll(4)
        self.assertEqual(len(self.q.candidates), 2)
        self.assertFalse(self.q.auto)
        key = next(k for k, (p, _) in self.q.candidates.items() if p == a)
        a.write_bytes(b"changed")
        for candidate in [key, str(a)]:
            with self.assertRaises(ValueError):
                self.q.select(self.job, candidate)

    def test_bad_download_kept_out_of_library(self):
        self.start(auto=False)
        file = self.base / "wrong.mp4"
        file.write_bytes(b"unrelated")
        self.poll()
        self.poll(4)
        self.q.select(self.job, next(iter(self.q.candidates)))
        self.q.worker.join(5)
        self.assertEqual(self.q.view()["state"], "error")
        self.assertEqual(file.read_bytes(), b"unrelated")
        self.assertEqual(self.store.read(), {})

    def test_local_bridge_requires_trusted_request(self):
        server = StudioServer(self.store.root, downloads=self.base)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def request(route, body=None, **headers):
            conn = HTTPConnection(server.host, timeout=8)
            conn.request("GET" if body is None else "POST", "/api/quick"+route,
                         None if body is None else json.dumps(body), headers)
            res = conn.getresponse()
            data = res.read()
            conn.close()
            return res.status, data
        header = {"X-Flow":"studio"}
        self.assertEqual(request("/start", CHOICE)[0], 403)
        self.assertEqual(request("/start", CHOICE, Origin="https://flow.google.com", **header)[0], 403)
        status, data = request("/start", CHOICE, **header)
        self.assertEqual(status, 200)
        job = json.loads(data)
        self.assertEqual(request("/bridge", dict(id=job["id"], op="read"), **header)[0], 200)
        self.assertEqual(request("/cancel", dict(id=job["id"]), **header)[0], 200)
        with ZipFile(BytesIO(request("/extension.zip")[1])) as bundle:
            manifest = json.loads(bundle.read("manifest.json"))
            self.assertEqual(manifest["manifest_version"], 3)
            self.assertEqual(manifest["permissions"], ["activeTab", "scripting"])
            self.assertEqual(set(bundle.namelist()), {p.name for p in (BASE / "extension").iterdir()
                                                     if p.suffix in {".json",".html",".js"}})


class SparkleTests(unittest.TestCase):
    def setUp(self):
        y, x = np.abs(np.indices((40,40)) - 19.5)
        self.logo = (np.hypot(14-x,14-y) >= 14) & (np.maximum(x,y) < 12)
        self.frames = np.full((48,40,40), 25, dtype=np.uint8)
        self.frames[:,self.logo] = 88

    def test_subtract_only_sparkle(self):
        alpha = estimate(self.frames)
        self.assertIsNotNone(alpha)
        frame = np.full(FRAME, 128, dtype=np.uint8)
        plane = frame[:H*W].reshape(H,W)
        plane[:,:] = 25
        plane[560:600,280:320] = self.frames[0]
        plane[580,295] = 110  # A brighter piece of fabric under the overlay.
        restore_frame(frame, alpha, alpha.reshape(20,2,20,2).mean(axis=(1,3)))
        self.assertLessEqual(abs(int(plane[580,300])-25), 1)
        self.assertGreater(plane[580,295], 50)
        self.assertTrue((plane[:560] == 25).all())
        self.assertTrue((frame[H*W:] == 128).all())

    def test_do_not_erase_ambiguous_shapes(self):
        for negative in [self.frames[:10], np.zeros_like(self.frames), self.frames + 95,
                         np.roll(self.frames, 5, axis=2)]:
            self.assertIsNone(estimate(negative))
        self.frames[:,12:28,12:28] = 88
        self.assertIsNone(estimate(self.frames))

    def test_missing_frame_blocks_restoration(self):
        self.frames[22] = 23
        self.assertIsNone(estimate(self.frames))
