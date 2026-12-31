"""Local product intake, generation, export and isolation tests. No Google services."""
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
from threading import Lock, Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from flow_savings import card
from product_scripts import CTA, ORDINALS
from quick_flow import QuickFlow
from studio_data import Store, MODES, package, rows_of
from studio_drive import Desktop, sync


def photo(color):
    buf = BytesIO()
    Image.new("RGB", (360, 480), color).save(buf, "PNG")
    return ("riêng tư.png", buf.getvalue())


class NewProductTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = Store(self.base / "shop")
        self.files = [photo(c) for c in ("red", "yellow", "purple", "white", "blue", "green")]

    def test_five_saved_and_all_modes(self):
        p = self.store.create_product("  Túi   đeo vai  ", self.files)
        self.assertEqual(p, {"code":"P001", "name":"Túi đeo vai", "ready":True})
        reopened = Store(self.store.root)
        state = reopened.state()
        self.assertEqual(len(state["stories"]["P001"]), 5)
        self.assertEqual(state["products"][0], p)
        self.assertEqual(state["records"][0]["tasks"], rows_of(reopened.plan("P001","ALL","photo")))
        self.assertNotIn(str(self.store.root), json.dumps(state, ensure_ascii=False))
        for mode, price in MODES.items():
            batch = reopened.plan("P001", "ALL", mode)
            self.assertEqual(batch["estimated_credits"], price*5)
            self.assertIsNone(batch["budget"])
            tasks = [t for t in batch["tasks"] if t["mode"] == "Ingredients"]
            self.assertEqual(len(set(t["prompt"] for t in tasks)), 5)
            self.assertEqual(len(set(t["title"] for t in tasks)), 5)
            for variant, task in zip("ABCDE", tasks):
                self.assertTrue(task["id"].endswith(variant))
                self.assertEqual(len(task["inputs"]), 6)
                self.assertEqual(task["resolution"], "720p" if mode=="hd" else "360p")
                self.assertEqual(task["duration"], 10 if mode in ("photo", "extend") else 15)
                self.assertEqual("[10–15s]" in task["prompt"], mode in ("full","hd"))
                self.assertNotIn(p["name"], task["prompt"])
                self.assertIn("No dialogue", task["prompt"])
                self.assertEqual([task["prompt"].index(word+" image") for word in ORDINALS],
                                 sorted(task["prompt"].index(word+" image") for word in ORDINALS))
                self.assertEqual(task["scenes_vi"][0]["voiceover_vi"] == "", variant == "D")
                if mode == "photo":
                    self.assertEqual(task["outro"]["name"], p["name"])
                    self.assertEqual(task["outro"]["caption"], CTA)
            if mode == "extend":
                self.assertEqual(len(batch["tasks"]), 10)
                for task, ext in zip(tasks, batch["tasks"][1::2]):
                    self.assertEqual((task["id"], []), (ext["source_id"], ext["inputs"]))
        self.assertEqual(reopened.create_product("Bình nước", self.files[:1])["code"], "P002")
        self.assertEqual(len(self.store.plan("S05","ALL","photo")["tasks"]), 5)
        self.assertEqual(len(Store(self.base / "other").state()["products"]), 10)

    def test_one_photo_quick_and_zip(self):
        self.store.create_product("Loa nhỏ", self.files[:1])
        q = QuickFlow(self.store, Lock(), self.base)
        choice = dict(code="P001", mode="photo", variant="E", auto=False, repair=False, ending=True)
        job = q.start(choice, background=False)
        self.assertEqual(len(job["names"]), 1)
        raw = q.bridge(dict(id=job["id"], op="claim"))["prompt"]
        self.assertIn("first image", raw)
        self.assertNotIn("second image", raw)
        self.assertIn("device", raw)
        self.assertEqual(q.task["outro"]["image_index"], 0)
        path = Path(q.task["inputs"][0]["path"])
        card(path, "Áo " + "m"*76, "P001", self.base/"card.png", CTA)
        target = self.base/"album.zip"
        package(self.store.plan("P001", "ALL", "photo"), target)
        with ZipFile(target) as bundle:
            self.assertEqual(len([n for n in bundle.namelist() if n.endswith(".png")]), 1)
            draft = bundle.read("plan.json").decode()
            self.assertNotIn("product-images", draft)
            self.assertNotIn("riêng tư", draft)
            self.assertEqual(len(json.loads(draft)["tasks"]), 5)

    def test_bad_batch_does_not_publish(self):
        for name, files in [("",self.files), ("Mẫu",[]), ("Mẫu",self.files*2),
                            ("Mẫu",self.files[:1]*2), ("Mẫu",[self.files[0],("fake.jpg",b"bad")]),
                            ("Chữa khỏi",self.files), ("Áo 250.000đ",self.files), ("X"*81,self.files)]:
            with self.assertRaises(ValueError):
                self.store.create_product(name, files)
        with patch.object(self.store,"write",side_effect=OSError):
            with self.assertRaises(OSError):
                self.store.create_product("Thử lỗi", self.files[:1])
        self.assertEqual(self.store.read(), {})
        self.assertFalse(list(self.store.images.root.iterdir()))
        self.assertFalse(self.store.custom)
        self.store.create_product("Đèn bàn", self.files[:1])
        with self.assertRaises(ValueError):
            self.store.create_product(" ĐÈN  BÀN ", self.files[:1])

    def test_reorder_and_protect_originals(self):
        self.store.create_product("Giày thể thao", self.files[:2])
        view = self.store.image_set("P001","B")
        a,b = [s["base"] for s in view["slots"]]
        self.assertTrue(all(p["original"] for p in view["photos"]))
        for invalid in ({a:b}, {a:"../file"}, {a:"unknown.png"}):
            with self.assertRaises(ValueError):
                self.store.assign_images("P001","B",invalid,{})
        self.store.assign_images("P001","B",{a:b,b:a},{})
        self.assertEqual(rows_of(self.store.plan("P001","B","photo"))[0]["inputs"],[b,a])
        self.assertEqual(rows_of(self.store.plan("P001","A","photo"))[0]["inputs"],[a,b])
        with self.assertRaises(ValueError):
            self.store.images.remove("P001",a)
        self.store.assign_images("P001","B",{},{a:b,b:a})
        self.assertEqual(rows_of(self.store.plan("P001","B","photo"))[0]["inputs"],[a,b])

    def test_local_records_survive_drive_merge(self):
        self.store.create_product("Son màu hồng",self.files[:1])
        self.store.event(dict(code="P001",variant="C",mode="photo",status="draft",title="Thử màu",at=""))
        remote = Desktop(self.base)
        self.assertFalse(sync(self.store,remote,True)["snapshot"])
        second = Store(self.base/"other")
        second.save_script("S05","A","photo")
        rev = sync(second,remote,False)["revision"]
        sync(second,remote,False,preview=False,revision=rev)
        rev = sync(self.store,remote,True)["revision"]
        sync(self.store,remote,True,preview=False,revision=rev)
        self.assertEqual(len(self.store.read()),3)
        for f in remote.folder.glob("*.json"):
            self.assertNotIn(b"P001",f.read_bytes())

    def test_http_upload_and_preview(self):
        server = StudioServer(self.store.root, downloads=self.base)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def request(body, auth=True):
            conn=HTTPConnection(server.host, timeout=10)
            try:
                conn.request("POST","/api/products/create",body,{"X-Flow":"studio"} if auth else {})
                r=conn.getresponse()
                return r.status, json.loads(r.read())
            finally:
                conn.close()
        meta = dict(name="Balo xanh",files=[dict(name=n,size=len(raw)) for n,raw in self.files[:2]])
        body=json.dumps(meta).encode()+b"\n"+b"".join(raw for _,raw in self.files[:2])
        self.assertEqual(request(body,False)[0],403)
        self.assertEqual(request(body[:-1])[0],400)
        self.assertEqual(request(body+b"extra")[0],400)
        status,record=request(body)
        self.assertEqual((status,record["code"]),(201,"P001"))
        self.assertEqual(request(body)[0],400)
        conn=HTTPConnection(server.host, timeout=10)
        conn.request("GET","/api/photo/P001")
        r=conn.getresponse()
        self.assertEqual((r.status,r.getheader("Content-Type")),(200,"image/jpeg"))
        self.assertTrue(r.read().startswith(b"\xff\xd8"))
        conn.close()


if __name__ == "__main__":
    unittest.main()
