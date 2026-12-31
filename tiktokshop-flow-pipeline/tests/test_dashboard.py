"""Offline integration tests for plans, scheduling, media and manual sync."""
from __future__ import annotations

from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import MagicMock
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
import flow_direct
from flow_finish import ffmpeg
from studio_data import MODES, STORIES, Store, calendar_bytes, package, picture, script
from studio_drive import Desktop, Google, sync

EVENT = dict(title="Áo khoác, thử; xanh", at="2026-04-16T00:15", status="planned", code="S05",
             mode="photo", variant="D", actual=10, note="Ghi chú\n" + "Áo xanh " * 15)


def apply_sync(store, remote, videos=False):
    view = sync(store, remote, videos)
    return sync(store, remote, videos, preview=False, revision=view["revision"])


class DashboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.store = Store(self.base / "studio")
        self.remote = Desktop(self.base)
        self.other = Store(self.base / "other")

    def test_every_story_cost_and_direction(self):
        for code in STORIES:
            self.assertTrue(picture(code).is_file())
            for method, price in MODES.items():
                data = script(code, "ALL", method)
                self.assertEqual(data["estimated_credits"], price * 5)
                self.assertIsNone(data["budget"])
                if method in ("full", "hd"):
                    continue
                originals = [t for t in data["tasks"] if t["mode"] != "Extend"]
                self.assertEqual(len({t["title"] for t in originals}), 5)
                self.assertEqual(data["credit_comparison"]["saved_vs_360p"], (20-price)*5)
                self.assertEqual(data["credit_comparison"]["saved_vs_720p"], (60-price)*5)
                for t in originals:
                    self.assertEqual(t["duration"], 10)
                    self.assertNotIn("15 seconds", t["prompt"])
                    self.assertIn("[4–10s]", t["prompt"])
                    self.assertEqual([(s["start"], s["end"]) for s in t["scenes_vi"]], [(0,4),(4,10),(10,15)])
                    if t["id"].endswith("D"):
                        self.assertFalse(any(s["voiceover_vi"] for s in t["scenes_vi"]))
                    if method == "photo":
                        ref = t["inputs"][t["outro"]["image_index"]]
                        self.assertNotIn("MODEL_", Path(ref["path"]).name)
                    else:
                        ext = data["tasks"][data["tasks"].index(t)+1]
                        self.assertEqual((ext["source_id"], ext["output_duration"]), (t["id"], 15))

    def test_draft_package_with_no_local_paths(self):
        archive = self.base / "pack.zip"
        package(script("S09", "B", "photo"), archive)
        with ZipFile(archive) as z:
            self.assertNotIn(str(BASE.parent).encode(), z.read("plan.json"))
            self.assertTrue(all(not Path(i).is_absolute() for i in z.namelist()))
            z.extractall(self.base / "unpacked")
        view = flow_direct.status(self.base / "unpacked")
        self.assertEqual((view["state"],len(view["current"]["inputs"])), ("draft",5))
        with self.assertRaises(ValueError):
            flow_direct.approve(self.base / "unpacked", 9)

    def test_calendar_utc_fold_and_edit(self):
        r = self.store.event(EVENT)
        with self.assertRaisesRegex(ValueError, "Trùng lịch"):
            self.store.event(EVENT)
        draft = self.store.event(dict(EVENT, status="draft"))
        ics = calendar_bytes(self.store.read().values())
        self.assertEqual(ics.count(b"BEGIN:VEVENT"), 1)
        self.assertTrue(all(len(b)<=75 for b in ics.split(b"\r\n")))
        self.assertIn(b"DTSTART:20260415T171500Z", ics)
        self.assertIn(r"Áo khoác\, thử\; xanh", ics.decode())
        self.store.event(dict(r, status="posted", actual=12, link="https://www.tiktok.com/@test/video/123"))
        with self.assertRaisesRegex(ValueError, "thay đổi"):
            self.store.event(r)
        self.store.event(dict(draft, deleted=True))
        self.assertNotIn(b"BEGIN:VEVENT", calendar_bytes(self.store.read().values()))
        self.assertEqual(Store(self.store.root).state()["records"][0]["actual"], 12)

    def test_reject_bad_fields(self):
        for change in [dict(title="A\r\nB"),dict(video="old-1"),dict(link="https://example.com"),
                       dict(actual=True),dict(actual=-2),dict(at=""),dict(code="S11"),dict(at="2026-01-42T18:23")]:
            with self.assertRaises(ValueError):
                self.store.event({**EVENT, **change})
        self.assertEqual(self.store.read(), {})

    def test_snapshot_and_deletion(self):
        saved = self.store.save_script("S05","C","extend")
        self.assertEqual(saved["tasks"][0]["inputs"][0], "MODEL_NAM.png")
        r = self.store.event(EVENT)
        before = sync(self.store,self.remote,False)
        self.assertFalse(self.remote.folder.exists())
        self.store.event(dict(r,title="Chỉnh sửa"))
        with self.assertRaisesRegex(ValueError, "thay đổi"):
            sync(self.store,self.remote,False,preview=False,revision=before["revision"])
        apply_sync(self.store,self.remote)
        self.assertEqual(sync(self.other,self.remote,False)["local_changes"], 2)
        self.assertEqual(self.other.read(), {})
        apply_sync(self.other,self.remote)
        self.assertEqual(self.store.read(), self.other.read())
        self.other.event(dict(self.other.read()[r["id"]],deleted=True))
        apply_sync(self.other,self.remote)
        apply_sync(self.store,self.remote)
        self.assertEqual(self.store.state()["records"], [saved])
        self.assertFalse(sync(self.store,self.remote,False)["snapshot"])

    def test_sync_collision_and_checksum(self):
        self.store.event(EVENT)
        self.other.event(EVENT)
        apply_sync(self.store,self.remote)
        with self.assertRaisesRegex(ValueError, "Trùng lịch"):
            apply_sync(self.other,self.remote)
        file = next(self.remote.folder.glob("state-*.json"))
        file.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "không khớp"):
            sync(self.store,self.remote,False)
        self.assertEqual(len(self.other.read()), 1)

    def test_google_listing_is_scoped_and_paginated(self):
        service = MagicMock()
        files = service.files.return_value
        name = "state-"+"a"*64+".json"
        files.list.return_value.execute.side_effect = [
            {"files":[{"id":"test"}]}, {"files":[{"id":"1","name":"other.mov"}],"nextPageToken":"p"},
            {"files":[{"id":"2","name":name}]}]
        google = Google(service)
        self.assertEqual(google.listing(), {name:"2"})
        self.assertIn("'test' in parents", files.list.call_args.kwargs["q"])
        self.assertEqual(files.list.call_args.kwargs["pageToken"],"p")

    def test_local_routes_and_preview(self):
        server = StudioServer(self.store.root)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def request(route, data=None, trusted=True):
            conn = HTTPConnection(server.host, timeout=10)
            headers = {"X-Flow":"studio"} if trusted else {}
            conn.request("GET" if data is None else "POST", route,
                         None if data is None else json.dumps(data), headers)
            res = conn.getresponse()
            payload = res.read()
            conn.close()
            return res.status, payload

        data = json.loads(request("/api/state")[1])
        self.assertGreaterEqual(len(data["catalog"]),35)
        self.assertEqual(request("/api/event", EVENT, False)[0],403)
        self.assertEqual(request("/api/event",EVENT)[0],200)
        self.assertEqual(request("/api/event",EVENT)[0],400)
        self.assertEqual(request("/api/calendar.ics")[1].count(b"BEGIN:VEVENT"),1)
        plan = request("/api/plan?mode=photo&code=S05&variant=D")[1]
        self.assertEqual(json.loads(plan)["estimated_credits"],10)
        self.assertEqual(request("/api/video/bad-id")[0],400)
        options = dict(backend="desktop",path=str(self.base),videos=False,preview=False)
        self.assertEqual(request("/api/sync",options)[0],400)
        view = json.loads(request("/api/sync",dict(options,preview=True))[1])
        confirm = dict(options,revision=view["revision"])
        self.assertEqual(request("/api/sync",dict(confirm,videos=True))[0],400)
        self.assertEqual(request("/api/sync",confirm)[0],200)
        self.assertEqual(request("/api/sync",confirm)[0],400)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_real_mp4_local_join_extend_download_and_sync(self):
        clip = self.base / "input.mp4"
        ffmpeg("-f","lavfi","-i","color=green:s=360x640:r=24:d=10",
               "-f","lavfi","-i","anullsrc=r=44100:cl=mono","-t","10","-c:v","libx264","-c:a","aac",clip)
        r = self.store.add_video(clip,"S05","Test","D")
        self.assertIn("Ít chuyển động hoặc hình bị đứng",r["warnings"])
        self.assertEqual((r["width"],r["height"],round(r["duration_sec"])),(1080,1920,15))
        result = self.store.media / (r["id"]+".mp4")
        self.assertEqual(self.store.add_video(result,"S05","Duplicate"),r)
        folder = self.base / "run"
        view = flow_direct.stage(folder, script("S05","D","extend"))
        key = view["current"]["id"]
        flow_direct.approve(folder,15)
        flow_direct.reserve(folder,key,10)
        view = flow_direct.finish(folder,key,clip)
        ext = view["current"]
        self.assertTrue(Path(ext["source_clip"]).is_file())
        flow_direct.reserve(folder,ext["id"],5)
        with self.assertRaisesRegex(ValueError, "thời lượng"):
            flow_direct.finish(folder,ext["id"],clip)
        self.assertEqual(flow_direct.finish(folder,ext["id"],result)["state"],"complete")
        self.assertEqual(apply_sync(self.store,self.remote)["upload"],0)
        self.assertEqual(apply_sync(self.store,self.remote,True)["upload"],1)
        apply_sync(self.other,self.remote)
        self.assertFalse(self.other.state()["records"][0]["available"])
        self.assertEqual(apply_sync(self.other,self.remote,True)["download"],1)
        self.assertEqual((self.other.media / result.name).read_bytes(), result.read_bytes())
        self.assertEqual(apply_sync(self.other,self.remote,True)["upload"],0)
