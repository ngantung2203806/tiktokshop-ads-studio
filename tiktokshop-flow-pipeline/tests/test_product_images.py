"""Exercise the private photo catalog through the same paths as Studio and the extension."""
import base64
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
from threading import Lock, Thread
import unittest
from zipfile import ZipFile

from PIL import Image

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from dashboard import StudioServer
from product_images import clean_photo, MAX_BYTES
from quick_flow import QuickFlow
from studio_data import Store, package, rows_of, script
from studio_drive import Desktop, sync


def fixture(fmt="JPEG", color="purple"):
    image = Image.new("RGB", (320, 480), color)
    stream = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    exif[315] = "private"
    image.save(stream, fmt, exif=exif)
    return stream.getvalue()


class ImageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = Store(self.base / "studio")
        self.photos = self.store.images
        self.code = "S05"
        self.files = self.store.image_set("S05", "A")["slots"]
        self.model, self.hero, self.worn = [s["base"] for s in self.files]
        self.first = self.photos.add("S05", "../my private photo.jpg", fixture())["key"]
        self.second = self.photos.add("S05", "another.png", fixture("PNG", "yellow"))["key"]
        self.pair = {self.hero:self.first, self.worn:self.second}

    def test_formats_exif_limits_and_deduplication(self):
        for fmt in ("JPEG", "PNG", "WEBP"):
            content, ext, size = clean_photo(fixture(fmt))
            self.assertEqual(size, (480, 320))
            self.assertNotIn(b"private", content)
            with Image.open(BytesIO(content)) as result:
                self.assertFalse(result.getexif())
                self.assertEqual(result.size, size)
        self.assertTrue(self.photos.add("S05", "renamed.jpg", fixture())["duplicate"])
        self.assertEqual(len(self.photos.read("S05")["photos"]), 2)
        self.assertEqual(self.photos.read("S05")["photos"][self.first]["label"], "my private photo.jpg")
        for raw in (b"", b"not an image", b"x"*(MAX_BYTES+1), fixture()[:300], fixture("GIF")):
            with self.assertRaises(ValueError):
                clean_photo(raw)
        with self.assertRaises(ValueError):
            self.photos.add("../S05", "test.png", fixture())
        with self.assertRaisesRegex(ValueError, "QC"):
            self.photos.add("S05", "S05-QC01.png", fixture("PNG"))
        with self.assertRaises(ValueError):
            self.photos.preview("S05", "../studio.json", True)

    def test_assignment_scopes_and_reset(self):
        self.assertTrue(self.files[0]["model"])
        self.assertTrue(self.files[1]["ending"])
        self.store.assign_images("S05", "A", self.pair, {})
        other = Store(self.store.root)
        self.assertEqual(other.image_set("S05", "A")["slots"][1]["selected"], self.first)
        for mode in ("photo", "extend", "full", "hd"):
            tasks = rows_of(other.plan("S05", "ALL", mode))
            self.assertEqual(tasks[0]["inputs"], [self.model, self.first, self.second])
            self.assertIn(self.hero, next(t for t in tasks if t["id"].endswith("-B"))["inputs"])
            if mode == "extend":
                self.assertEqual(tasks[1]["inputs"], [])
        with self.assertRaisesRegex(ValueError, "thay đổi"):
            other.assign_images("S05", "A", {}, {})
        with self.assertRaisesRegex(ValueError, "đang dùng"):
            self.photos.remove("S05", self.first)
        other.assign_images("S05", "A", {}, self.pair)
        self.photos.remove("S05", self.first)
        self.assertFalse((self.photos.folder("S05") / self.first).exists())
        self.assertEqual(other.plan("S05", "A", "photo"), script("S05", "A", "photo"))

    def test_bad_bindings_are_atomic(self):
        cross = self.photos.add("S09", "other.jpg", fixture())["key"]
        for mapping in ({self.model:self.first}, {self.hero:self.first, self.worn:self.first},
                        {self.hero:cross}, {self.hero:"../catalog.json"}, {self.worn:"bad.jpg"}):
            with self.assertRaises(ValueError):
                self.store.assign_images("S05", "A", mapping, {})
        self.assertFalse(self.photos.read("S05")["sets"])
        self.store.assign_images("S05", "D", {self.hero:self.first}, {})
        file = self.photos.folder("S05") / self.first
        file.write_bytes(fixture("PNG"))
        with self.assertRaisesRegex(ValueError, "thay đổi"):
            self.store.plan("S05", "D", "photo")
        self.photos.add("S05", "repair.jpg", fixture())
        self.assertEqual(rows_of(self.store.plan("S05", "D", "photo"))[0]["inputs"], [self.first])
        self.photos.add("S03", "photo.jpg", fixture())
        self.assertFalse(self.store.image_set("S03", "A")["slots"])
        with self.assertRaises(ValueError):
            self.store.assign_images("S03", "A", {}, {})

    def test_package_bridge_and_drive(self):
        q = QuickFlow(self.store, Lock(), self.base)
        payload = dict(code="S05", variant="A", mode="photo", auto=False, repair=False, ending=True)
        before = rows_of(self.store.plan("S05", "A", "photo"))[0]["inputs"]
        self.store.assign_images("S05", "A", self.pair, {})
        with self.assertRaisesRegex(ValueError, "thay đổi"):
            q.start(dict(payload, inputs=before), background=False)
        job = q.start(payload, background=False)
        q.bridge(dict(id=job["id"], op="claim"))
        ref = q.bridge(dict(id=job["id"], op="image", index=1))
        self.assertEqual(ref["mime"], "image/jpeg")
        source = (self.photos.folder("S05") / self.first).read_bytes()
        self.assertEqual(base64.b64decode(ref["content"]), source)
        self.assertEqual(Path(q.task["inputs"][q.task["outro"]["image_index"]]["path"]).name, self.first)
        saved = self.store.save_script("S05", "A", "photo")
        self.assertEqual(saved["tasks"][0]["inputs"], [self.model, self.first, self.second])
        target = self.base / "draft.zip"
        package(self.store.plan("S05", "A", "photo"), target)
        with ZipFile(target) as z:
            plan = z.read("plan.json")
            self.assertNotIn(b"private", plan)
            self.assertNotIn(b"product-images", plan)
            self.assertEqual(z.read("inputs/02-"+self.first), source)
        remote = Desktop(self.base)
        revision = sync(self.store, remote, True)["revision"]
        sync(self.store, remote, True, preview=False, revision=revision)
        for file in remote.folder.rglob("*"):
            if file.is_file():
                self.assertEqual(file.suffix, ".json")
                self.assertNotIn(b"private", file.read_bytes())

    def test_http_protection_and_active_job(self):
        server = StudioServer(self.base / "http", downloads=self.base)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def request(route, body=None, headers=None):
            if isinstance(body, dict):
                body = json.dumps(body).encode()
            conn = HTTPConnection(server.host, timeout=15)
            try:
                conn.request("GET" if body is None else "POST", "/api/"+route, body,
                             {"X-Flow":"studio"} if headers is None else headers)
                response = conn.getresponse()
                raw = response.read()
                return response.status, raw if response.getheader("Content-Type") == "image/jpeg" else json.loads(raw)
            finally:
                conn.close()

        route = "images/upload?code=S05&name=photo.jpg"
        self.assertEqual(request(route, fixture(), {})[0], 403)
        self.assertEqual(request(route, fixture(), {"X-Flow":"studio","Origin":"https://other.test"})[0], 403)
        self.assertEqual(request(route, b"<svg/>")[0], 400)
        key = request(route, fixture())[1]["key"]
        status, raw = request("images/preview?code=S05&name="+key)
        self.assertEqual(status, 200)
        self.assertTrue(raw.startswith(b"\xff\xd8"))
        self.assertEqual(request("images/preview?code=S09&name="+key)[0], 400)
        item = dict(code="S05", variant="A", choices={self.hero:key}, previous={})
        self.assertEqual(request("images/assign", item)[0], 200)
        job = request("quick/start", dict(code="S05", variant="A", mode="photo",
                                         auto=False, repair=False, ending=True))[1]
        back = dict(item, choices={}, previous=item["choices"])
        self.assertEqual(request("images/assign", back)[0], 400)
        self.assertEqual(request("quick/cancel", {"id":job["id"]})[0], 200)
        self.assertEqual(request("images/assign", back)[0], 200)
        self.assertEqual(request("images/remove", dict(code="S05", key=key))[0], 200)
        self.assertEqual(request("images?code=S05&variant=A")[1]["photos"], [])


if __name__ == "__main__":
    unittest.main()
