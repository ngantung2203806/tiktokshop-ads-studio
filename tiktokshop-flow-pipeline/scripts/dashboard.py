"""Flow Studio dashboard. All catalog, video and planning operations run on loopback."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qsl, urlsplit

from flow_plan import PIPELINE, require
from studio_data import Store, STORIES, VIDEO, calendar_bytes, package, picture, rows_of, script
from product_images import MAX_BYTES as PHOTO_LIMIT
from studio_drive import Desktop, Google, sync
from analytics48 import csv_export, csv_import, save_test, script_notes, update_results
from quick_flow import QuickFlow
from production_queue import ProductionQueue
from credit_control import DuplicateVideo
from scriptwriter import notes
from local_writer import suggest
from studio_voice import Narration, options as voice_options
from studio_quality import Reviews
from post_kit import PostKits

STATIC = PIPELINE / "dashboard"
ASSETS = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
          "/new-product.js": ("new-product.js", "text/javascript"),
          "/vision.js": ("vision.js", "text/javascript"),
          "/writer.js": ("writer.js", "text/javascript"),
          "/writer.css": ("writer.css", "text/css"),
          "/voice.css": ("voice.css", "text/css"),
          "/voice.js": ("voice.js", "text/javascript"),
          "/new-product.css": ("new-product.css", "text/css"),
          "/analytics.js": ("analytics.js", "text/javascript"),
          "/analytics.css": ("analytics.css", "text/css"),
          "/quick.js": ("quick.js", "text/javascript"),
          "/quick.css": ("quick.css", "text/css"),
          "/queue.js": ("queue.js", "text/javascript"),
          "/queue.css": ("queue.css", "text/css"),
          "/budget.css": ("budget.css", "text/css"),
          "/budget.js": ("budget.js", "text/javascript"),
          "/quality.js": ("quality.js", "text/javascript"),
          "/quality.css": ("quality.css", "text/css"),
          "/post-kit.js": ("post-kit.js", "text/javascript"),
          "/post-kit.css": ("post-kit.css", "text/css"),
          "/images.css": ("images.css", "text/css"),
          "/images.js": ("images.js", "text/javascript"),
          "/app.js": ("app.js", "text/javascript")}


def selection(query):
    return query["code"], query["variant"], query["mode"]


class StudioServer(ThreadingHTTPServer):
    # A full A–E page can request six previews for each of five storyboards.
    request_queue_size = 32

    def __init__(self, root, port=0, downloads=None):
        self.store = Store(root)
        self.lock = Lock()
        self.writer_lock = Lock()
        self.voice = Narration(self.store, self.lock)
        self.quick = QuickFlow(self.store, self.lock, downloads or Path.home() / "Downloads")
        self.queue = ProductionQueue(self.store, self.lock, self.quick, self.voice)
        self.quality = Reviews(self.store, self.lock)
        self.kits = PostKits(self.store, self.quality, self.lock)
        self.store.on_export = self.quality.exported
        self.google = None
        self.preview = None
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = "http://" + self.host

    def server_close(self):
        self.quick.stop.set()
        self.queue.close()
        self.quality.close()
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    timeout = 120

    def log_message(self, *args):
        pass  # Avoid recording file names, paths and private queries.

    def headers_for(self, mime, size, name=None, status=200, byte_range=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        if mime in ("video/mp4", "audio/wav"):
            self.send_header("Accept-Ranges", "bytes")
        if byte_range:
            self.send_header("Content-Range", byte_range)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if name:
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()

    def send(self, data, mime="application/json", name=None, status=200):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.headers_for(mime, len(data), name, status)
        self.wfile.write(data)

    def stream(self, file, mime, name=None):
        with file.open("rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            requested = self.headers.get("Range")
            if not requested or mime not in ("video/mp4", "audio/wav"):
                self.headers_for(mime, size, name)
                return shutil.copyfileobj(stream, self.wfile)
            match = re.fullmatch(r"bytes=(\d{0,15})-(\d{0,15})", requested)
            start, end = match.groups() if match else ("", "")
            first = int(start) if start else max(0, size-int(end or 0))
            last = min(size-1, int(end)) if start and end else size-1
            if first > last:
                return self.headers_for(mime, 0, status=416, byte_range=f"bytes */{size}")
            left = last-first+1
            self.headers_for(mime, left, name, 206, f"bytes {first}-{last}/{size}")
            stream.seek(first)
            while left:
                chunk = stream.read(min(left, 256*1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_GET(self):
        server = self.server
        if (self.headers.get("Host") != server.host or
                self.headers.get("Origin", server.url) != server.url or
                self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin") or
                (self.command == "POST" and self.headers.get("X-Flow") != "studio")):
            return self.send({"error": "Chỉ truy cập từ Flow Studio."}, status=403)
        try:
            parts = urlsplit(self.path)
            query = dict(parse_qsl(parts.query))
            if self.command == "GET":
                return self.get_route(parts.path, query)
            size = int(self.headers.get("Content-Length", "0"))
            if parts.path == "/api/products/create":
                return self.create_product(size)
            if parts.path == "/api/upload":
                return self.upload(query, size)
            if parts.path == "/api/images/upload":
                require(0 < size <= PHOTO_LIMIT, "Chọn ảnh tối đa 12 MB.")
                raw = self.rfile.read(size)
                require(len(raw) == size, "Ảnh tải lên chưa đầy đủ.")
                with server.lock:
                    result = server.store.images.add(query["code"], query["name"], raw)
                return self.send(result)
            limit = 2*1024**2 if parts.path == "/api/metrics/csv" else 32000
            require(0 < size <= limit, "Dữ liệu vượt giới hạn.")
            data = json.loads(self.rfile.read(size))
            require(isinstance(data, dict), "Thiếu dữ liệu.")
            if parts.path in ("/api/voice/preview", "/api/voice/render"):
                with server.lock:
                    server.queue.open()
                    server.queue.book.running()
                return self.send(server.voice.run(data, parts.path.endswith("/render")))
            if parts.path == "/api/writer/suggest":
                require(server.writer_lock.acquire(blocking=False), "AI đang viết một bản khác. Hãy thử lại sau.")
                try:
                    with server.lock:
                        draft = server.store.writing(data["code"], data["variant"])
                        require(draft["revision"] == data["previous"], "Hãy mở lại trình viết lời.")
                    # Generation can take several seconds. Keep the dashboard and download watcher responsive.
                    return self.send(suggest(draft, data["tone"]))
                finally:
                    server.writer_lock.release()
            with server.lock:
                result = self.post_route(parts.path, data)
            self.send(result)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            return
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
            self.send({"error": "Kiểm tra lại thông tin hoặc dữ liệu đồng bộ."}, status=400)
        except DuplicateVideo as err:
            self.send({"error": str(err), "duplicate": err.prior}, status=409)
        except ValueError as err:
            message = "Kiểm tra cấu hình OAuth Desktop." if self.path == "/api/login" else str(err)
            self.send({"error": message}, status=400)
        except ImportError:
            self.send({"error": "Cài các thư viện trong requirements-dashboard.txt."}, status=400)
        except OSError:
            self.send({"error": "Kiểm tra quyền truy cập thư mục, dung lượng và bộ FFmpeg."}, status=400)
        except Exception:
            self.send({"error": "Thao tác chưa hoàn tất. Kiểm tra kết nối và quyền Google Drive."}, status=500)

    do_POST = do_GET

    def get_route(self, path, query):
        store = self.server.store
        if path in ASSETS:
            file, mime = ASSETS[path]
            return self.stream(STATIC / file, mime + "; charset=utf-8")
        if path == "/favicon.ico":
            return self.send(b"", "image/x-icon", status=204)
        if path == "/api/state":
            return self.send({**store.state(), "voice": voice_options(), "google": self.server.google is not None})
        if path == "/api/quick":
            return self.send(self.server.quick.view())
        if path == "/api/post-kit":
            with self.server.lock:
                kits = self.server.kits
                key = query["video"] if "video" in query else kits.preferred()
                result = kits.view(key) if key else {}
            return self.send(result)
        if path == "/api/post-kit/cover":
            require(re.fullmatch(r"[0-9]{1,6}", query["at"]), "Chọn thời điểm lấy ảnh bìa.")
            frame = self.server.kits.cover(query["video"], query["token"], int(query["at"]))
            return self.send(frame, "image/jpeg")
        if path == "/api/post-kit.zip":
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "post.zip"
                name = self.server.kits.export(query["video"], query["version"], output)
                return self.stream(output, "application/zip", name)
        if path == "/api/quality":
            with self.server.lock:
                reviews = self.server.quality
                if self.server.queue.owner:
                    reviews.paused = self.server.queue.book.paused
                if "video" in query:
                    flag = query.get("ending")
                    require(flag in (None, "0", "1"), "Kiểm tra tuỳ chọn ảnh kết.")
                    result = reviews.view(query["video"], query.get("variant"), None if flag is None else flag == "1")
                else:
                    result = reviews.options()
            return self.send(result)
        if path == "/api/quality/strip":
            with self.server.lock:
                image = self.server.quality.sheet(query["video"], query["token"])
            return self.stream(image, "image/jpeg")
        if path == "/api/budget":
            with self.server.lock:
                queue = self.server.queue
                queue.open()
                result = queue.book.totals() if query.get("summary") == "1" else queue.budget()
            return self.send(result)
        if path == "/api/queue":
            with self.server.lock:
                result = self.server.queue.view()
            return self.send(result)
        if path == "/api/quick/extension.zip":
            from zipfile import ZipFile, ZIP_DEFLATED
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "Flow-Studio.zip"
                with ZipFile(dest, "w", compression=ZIP_DEFLATED) as bundle:
                    for name in ("manifest.json", "popup.html", "popup.js", "bridge.js", "composer.js"):
                        bundle.write(PIPELINE / "extension" / name, name)
                return self.stream(dest, "application/zip", dest.name)
        if path == "/api/calendar.ics":
            return self.send(calendar_bytes(store.read().values()), "text/calendar; charset=utf-8", "flow.ics")
        if path == "/api/experiment.txt":
            test = store.read().get(query["id"])
            require(test and test["kind"] == "ab", "Không tìm thấy thử nghiệm.")
            return self.send(script_notes(test), "text/plain; charset=utf-8", f"{test['code']}-AB.txt")
        if path == "/api/metrics.csv":
            template = query.get("template") == "1"
            return self.send(csv_export(store.read(), query.get("code"), template), "text/csv; charset=utf-8",
                             "mau-48h.csv" if template else "ket-qua-48h.csv")
        if path.startswith("/api/photo/"):
            code = path.removeprefix("/api/photo/")
            if code in store.custom:
                key = store.images.read(code)["originals"][0]
                return self.send(store.images.preview(code, key, False), "image/jpeg")
            return self.stream(picture(code), "image/png")
        if path == "/api/images":
            return self.send(store.image_set(query["code"], query["variant"]))
        if path == "/api/images/preview":
            code = query["code"]
            return self.send(store.images.preview(code, query["name"], code in STORIES), "image/jpeg")
        if path == "/api/voice/file":
            key, ext = query["key"], query["ext"]
            file = self.server.voice.asset(key, ext)
            inline = ext == "wav" and query.get("play") == "1"
            mime = "audio/wav" if ext == "wav" else "application/x-subrip; charset=utf-8"
            return self.stream(file, mime, None if inline else f"Flow-{key[:10]}.{ext}")
        if path.startswith("/api/video/"):
            key = path.removeprefix("/api/video/")
            require(VIDEO.fullmatch(key) and key in store.read(), "Video không có trong thư viện.")
            name = None if query.get("play") == "1" else f"Flow-{key[:10]}.mp4"
            return self.stream(store.media / (key + ".mp4"), "video/mp4", name)
        if path == "/api/writer":
            with self.server.lock:
                draft = store.writing(query["code"], query["variant"])
            return self.send(draft)
        if path in ("/api/plan", "/api/package", "/api/writer.txt"):
            args = selection(query)
            plan = store.plan(*args)
            if path == "/api/writer.txt":
                code, variant, _ = args
                return self.send(notes(code, store.name(code), plan), "text/plain; charset=utf-8",
                                 f"{code}-{variant}-loi-viet.txt")
            if path == "/api/plan":
                return self.send({**plan, "tasks": rows_of(plan)})
            with tempfile.TemporaryDirectory() as tmp:
                archive = Path(tmp) / "flow.zip"
                package(plan, archive)
                return self.stream(archive, "application/zip", "Flow-" + "-".join(args) + ".zip")
        self.send({"error": "Không tìm thấy."}, status=404)

    def create_product(self, size):
        """One JSON line followed by raw files in order, without a base64 copy of the album."""
        require(0 < size <= 6 * PHOTO_LIMIT + 16384, "Kiểm tra số lượng và kích thước ảnh.")
        header = self.rfile.readline(min(size, 16384))
        require(header.endswith(b"\n"), "Thiếu thông tin sản phẩm.")
        meta = json.loads(header)
        files = meta["files"]
        require(isinstance(files, list) and 1 <= len(files) <= 6, "Chọn từ 1 đến 6 ảnh.")
        for item in files:
            require(isinstance(item["name"], str) and type(item["size"]) is int and
                    0 < item["size"] <= PHOTO_LIMIT, "Chọn ảnh có dữ liệu, tối đa 12 MB mỗi ảnh.")
        require(len(header) + sum(f["size"] for f in files) == size, "Dữ liệu ảnh không đầy đủ.")
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for i, item in enumerate(files):
                file = Path(tmp) / str(i)
                require(file.write_bytes(self.rfile.read(item["size"])) == item["size"], "Ảnh chưa tải xong.")
                paths.append((item["name"], file))
            with self.server.lock:
                product = self.server.store.create_product(meta["name"], ((name, p.read_bytes()) for name, p in paths))
        return self.send(product, status=201)

    def upload(self, query, size):
        require(0 < size <= 500 * 1024**2, "Chọn tệp MP4 tối đa 500 MB.")
        # Stage queue uploads on the same volume for an atomic rename, even for large batches.
        with tempfile.TemporaryDirectory(dir=self.server.store.root if "queue" in query else None) as tmp:
            file = Path(tmp) / "clip.mp4"
            with file.open("wb") as out:
                while size > 0:
                    buf = self.rfile.read(min(1024**2, size))
                    require(buf, "Tệp tải lên chưa đầy đủ.")
                    out.write(buf)
                    size -= len(buf)
            if "queue" in query:
                self.server.queue.receive(query["queue"], file)
                return self.send({"ok": True})
            with self.server.lock:
                if "quick" in query:
                    return self.send(self.server.quick.upload(query["quick"], file))
                if query.get("ending"):
                    self.server.queue.open()
                    self.server.queue.book.running()
                row = self.server.store.add_video(file, query["code"], query.get("title", ""),
                                                  query.get("ending", ""))
            return self.send(row)

    def post_route(self, path, data):
        server, store = self.server, self.server.store
        if path == "/api/queue":
            return server.queue.command(data)
        if path == "/api/post-kit":
            if data["op"] == "save":
                server.queue.open()
            return server.kits.command(data)
        if path == "/api/budget":
            result = server.queue.budget(data)
            server.quality.paused = server.queue.book.paused
            server.quality.wake()
            return result
        if path == "/api/quality":
            server.queue.open()
            server.quality.paused = server.queue.book.paused
            if data["op"] == "scan":
                server.queue.book.running()
            return server.quality.command(data)
        if path == "/api/writer/apply":
            code, variant = data["code"], data["variant"]
            server.queue.before_edit(code, variant)
            job = server.quick.view()
            require(job["state"] not in ("waiting", "processing") or
                    (job["code"], job["variant"]) != (code, variant),
                    "Hãy chờ hoặc dừng lượt Tạo nhanh trước khi đổi lời.")
            return store.writer.save(store.writing(code, variant), data["previous"], data["lines"])
        if path == "/api/products/vision":
            server.queue.before_edit(data["code"])
            job = server.quick.view()
            require(job["state"] not in ("waiting", "processing") or job["code"] != data["code"],
                    "Hãy hoàn tất hoặc dừng lượt Tạo nhanh trước khi đổi phân tích.")
            return store.set_vision(data["code"], data["disabled"], data["previous"])
        if path == "/api/images/assign":
            server.queue.before_edit(data["code"], data["variant"])
            job = server.quick.view()
            require(job["state"] not in ("waiting", "processing") or
                    (job["code"], job["variant"]) != (data["code"], data["variant"]),
                    "Đang Tạo nhanh với bộ ảnh này. Hãy dừng hoặc chờ hoàn tất trước khi đổi ảnh.")
            return store.assign_images(data["code"], data["variant"], data["choices"], data["previous"])
        if path == "/api/images/remove":
            return store.images.remove(data["code"], data["key"])
        if path == "/api/quick/start":
            server.queue.before_quick()
            return server.quick.start(data)
        if path == "/api/quick/bridge":
            return server.quick.bridge(data)
        if path == "/api/quick/cancel":
            job = server.quick.cancel(data["id"])
            server.queue.reconcile()
            return job
        if path == "/api/quick/select":
            return server.quick.select(data["id"], data["key"])
        if path == "/api/event":
            return store.event(data)
        if path == "/api/metrics":
            return update_results(store, [data])
        if path == "/api/metrics/csv":
            return csv_import(store, data["csv"], data["preview"])
        if path == "/api/test":
            return save_test(store, data)
        if path == "/api/test/render":
            server.queue.open()
            server.queue.book.running()
            return store.render_test(data)
        if path == "/api/save":
            return store.save_script(*selection(data))
        if path == "/api/editor":
            subprocess.Popen([sys.executable, str(PIPELINE / "scripts" / "flow_studio.py")],
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return {"ok": True}
        if path == "/api/login":
            server.preview = None
            server.google = Google.login(store.root)
            return {"google": True}
        if path == "/api/sync":
            require(data["backend"] in ("desktop", "google") and type(data["videos"]) is bool and
                    type(data["preview"]) is bool, "Kiểm tra lựa chọn Drive.")
            remote = server.google if data["backend"] == "google" else Desktop(data["path"])
            require(remote is not None, "Hãy kết nối tài khoản Google trước.")
            options = data["backend"], data.get("path"), data["videos"]
            revision = data.get("revision")
            if not data["preview"]:
                require(revision and server.preview == (options, revision), "Hãy xem trước đồng bộ.")
            server.preview = None
            result = sync(store, remote, data["videos"], preview=data["preview"], revision=revision)
            if data["preview"]:
                server.preview = (options, result["revision"])
            return result
        raise ValueError("Thao tác không hợp lệ.")


def main():
    cli = argparse.ArgumentParser(description="Bảng điều khiển TikTok Shop trên máy")
    cli.add_argument("--data", type=Path, default=Path(os.getenv("FLOW_STUDIO_DATA") or PIPELINE / ".flow-dashboard"))
    cli.add_argument("--port", type=int, default=0)
    cli.add_argument("--downloads", type=Path, help="Thư mục tải MP4 của Chrome")
    cli.add_argument("--no-open", action="store_true")
    cli.add_argument("--quick", action="store_true", help="Mở thẳng mục Tạo nhanh")
    cli.add_argument("--images", action="store_true", help="Mở thẳng mục Ảnh sản phẩm")
    cli.add_argument("--new-product", action="store_true", help="Mở thẳng mục Tạo sản phẩm mới")
    cli.add_argument("--writer", action="store_true", help="Mở mục Kịch bản để viết lời bán hàng")
    cli.add_argument("--voice", action="store_true", help="Mở mục Giọng và phụ đề")
    cli.add_argument("--queue", action="store_true", help="Mở hàng đợi sản xuất")
    cli.add_argument("--budget", action="store_true", help="Mở ngân sách credit")
    cli.add_argument("--quality", action="store_true", help="Kiểm tra chất lượng video trên máy")
    cli.add_argument("--post-kit", action="store_true", help="Mở bộ đăng TikTok trên máy")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    if args.check:
        import PIL
        print("Pillow", PIL.__version__, "·", script("S05", "A", "photo")["estimated_credits"], "credit")
        require(all((STATIC / f).is_file() for f, _ in ASSETS.values()), "Thiếu giao diện.")
        require(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Cần FFmpeg và FFprobe.")
        return
    with StudioServer(args.data, args.port, args.downloads) as server:
        page = ("post" if args.post_kit else "quality" if args.quality else
                "budget" if args.budget else "queue" if args.queue else
                "voice" if args.voice else
                "script" if args.writer else "new" if args.new_product else
                "images" if args.images else "quick" if args.quick else "")
        start_url = server.url + ("/#" + page if page else "")
        print(start_url, flush=True)
        print("Giữ cửa sổ này khi dùng Flow Studio. Nhấn Ctrl+C để dừng.")
        if not args.no_open:
            webbrowser.open(start_url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
