"""One review worker, private reports and human decisions, independent of Drive and Flow credits."""
from __future__ import annotations

import json
from pathlib import Path
import re
from threading import Thread
from uuid import uuid4

from flow_plan import require, sha256_file, sources
from product_images import atomic_write, model
from scriptwriter import digest
from studio_data import VIDEO, VARIANTS, now
import video_checks as checks


class Reviews:
    """Public calls run under the studio lock. Decoding and inference run outside it."""
    def __init__(self, store, lock):
        self.store, self.lock = store, lock
        self.root = store.root / "quality"
        self.auto = (self.root / "auto").is_file()
        self.jobs, self.errors = {}, {}
        self.worker = None
        self.closed = False
        self.paused = False

    def close(self):
        with self.lock:
            self.closed = True
            worker = self.worker
        if worker:
            worker.join()

    def media(self, key):
        require(isinstance(key, str) and VIDEO.fullmatch(key), "Chọn MP4 trong thư viện.")
        row = self.store.read().get(key)
        path = self.store.media / (key + ".mp4")
        require(row and row["kind"] == "video" and not row.get("deleted") and
                path.is_file() and not path.is_symlink(), "Cần tải video về thư viện trên máy.")
        return row, path

    def context(self, key, variant, ending):
        row, path = self.media(key)
        require(isinstance(variant, str) and variant in VARIANTS and type(ending) is bool,
                "Chọn kịch bản và tuỳ chọn ảnh kết.")
        require(not ending or abs(row["duration_sec"] - 15) <= .5, "Chỉ bỏ ảnh kết ở video 15 giây.")
        code = row["code"]
        task = self.store.image_template(code, variant)
        refs, disabled, expected = [], [], False
        if task:
            catalog = self.store.images.read(code)
            if code in self.store.custom:
                task["inputs"] = sources([self.store.images.path(code, k, catalog) for k in catalog["originals"]])
                disabled = catalog.get("visionDisabled", [])
            self.store.images.apply(code, [task], catalog)
            for ref in task["inputs"]:
                if model(Path(ref["path"]).name):
                    expected = True
                else:
                    refs.append(ref)
        stat = path.stat()
        revision = digest([checks.VERSION, key, code, variant, ending, stat.st_size, stat.st_mtime_ns,
                           [r["sha256"] for r in refs], disabled, expected, checks.capability()])
        return path, refs, expected, disabled, revision

    def load(self, key):
        path = self.root / (key + ".json")
        if path.is_file() and not path.is_symlink():
            return json.loads(path.read_bytes())
        return None

    def save(self, key, report):
        self.root.mkdir(parents=True, exist_ok=True)
        atomic_write(self.root / (key + ".json"), json.dumps(report, ensure_ascii=False).encode("utf8"))

    def sheet(self, key, token):
        self.media(key)
        report = self.load(key)
        path = self.root / (key + ".jpg")
        require(token and report and report.get("token") == token and path.is_file() and not path.is_symlink(),
                "Ảnh xem trước đã thay đổi. Mở lại báo cáo.")
        return path

    def options(self):
        return dict(auto=self.auto, models=checks.capability(), paused=self.paused)

    def view(self, key, variant=None, ending=None):
        row, _ = self.media(key)
        saved = self.load(key)
        job = self.jobs.get(key)
        previous = job or saved or {}
        if variant is None:
            match = re.match(r"^[SP]\d+-([A-E])\b", row["title"])
            variant = (previous.get("variant") or row.get("flowVariant") or row.get("voiceVariant")
                       or (match[1] if match else "A"))
        if ending is None:
            ending = previous.get("ending", row.get("photoEnding", False))
        _, refs, _, _, revision = self.context(key, variant, ending)
        valid = saved and saved.get("revision") == revision
        return dict(video=key, variant=variant, ending=ending, **self.options(),
                    photos=[Path(ref["path"]).name for ref in refs], revision=revision,
                    previous=(saved or {}).get("token", ""),
                    stage=job["stage"] if job else "", error=self.errors.get(key, ""),
                    stale=bool(saved and not valid and not job), report=saved if valid and not job else None)

    def command(self, data):
        op = data["op"]
        if op == "auto":
            require(type(data["enabled"]) is bool, "Kiểm tra tuỳ chọn kiểm tra tự động.")
            self.root.mkdir(parents=True, exist_ok=True)
            if data["enabled"]:
                atomic_write(self.root / "auto", b"1")
            else:
                (self.root / "auto").unlink(missing_ok=True)
            self.auto = data["enabled"]
            return {"auto": self.auto}
        key, variant, ending = data["video"], data["variant"], data["ending"]
        require(variant in VARIANTS and type(ending) is bool, "Chọn kịch bản và tuỳ chọn ảnh kết.")
        view = self.view(key, variant, ending)
        require(view["revision"] == data["revision"], "Ảnh hoặc video đã đổi. Hãy mở lại mục kiểm tra.")
        require(not view["stage"], "Video này đang được kiểm tra.")
        if op == "scan":
            require(not self.closed and not self.paused, "Hãy tiếp tục sản xuất trong mục Ngân sách.")
            require(view["previous"] == data.get("previous", ""), "Báo cáo đã thay đổi. Mở lại trước khi quét.")
            # Never resurrect an old approval after an interrupted replacement.
            if view["previous"]:
                self.save(key, dict(variant=variant, ending=ending))
            self.enqueue(key, variant, ending, view["revision"])
        elif op == "decide":
            prior = view["report"]
            require(prior and data["token"] == prior["token"], "Báo cáo đã thay đổi. Hãy xem lại trước khi duyệt.")
            decision, note = data["decision"], data["note"]
            require(decision in ("approved", "fix", "") and isinstance(note, str) and len(note) <= 500,
                    "Chọn kết quả và ghi chú tối đa 500 ký tự.")
            _, path = self.media(key)
            require(sha256_file(path) == key, "Video đã bị thay đổi trên máy.")
            self.save(key, {**prior, "decision": decision, "note": note.strip(), "reviewed": now(),
                            "token": uuid4().hex})
        else:
            raise ValueError("Thao tác kiểm tra không hợp lệ.")
        return self.view(key, variant, ending)

    def exported(self, key, variant, ending):
        # Export already succeeded. A review failure must not trigger a second render.
        if self.auto and not self.closed:
            try:
                if not (self.root / (key + ".json")).exists():
                    self.enqueue(key, variant, ending)
            except (OSError, RuntimeError):
                self.errors[key] = "Chưa thể tự kiểm tra. Hãy quét lại trên máy."

    def enqueue(self, key, variant, ending, revision=None):
        if key in self.jobs:
            return
        self.jobs[key] = dict(variant=variant, ending=ending, stage="waiting", revision=revision)
        self.errors.pop(key, None)
        self.wake()

    def wake(self):
        if self.jobs and not self.worker and not self.closed and not self.paused:
            self.worker = Thread(target=self.run, name="video-review", daemon=True)
            try:
                self.worker.start()
            except RuntimeError:
                self.worker = None
                self.jobs.clear()
                raise

    def run(self):
        while True:
            with self.lock:
                if not self.jobs or self.closed or self.paused:
                    self.worker = None
                    return
                key = next(iter(self.jobs))
                job = self.jobs[key]
                variant, ending = job["variant"], job["ending"]

            def progress(stage):
                with self.lock:
                    job["stage"] = stage

            try:
                with self.lock:
                    path, refs, expected, disabled, revision = self.context(key, variant, ending)
                    require(job["revision"] in (None, revision), "Bộ ảnh hoặc video đã đổi trong lúc chờ.")
                require(sha256_file(path) == key, "Video đã thay đổi. Nhập lại MP4 gốc.")
                result, sheet = checks.screen(path, refs, ending, expected, disabled, progress)
                require(sha256_file(path) == key, "Video đã đổi trong lúc kiểm tra.")
                with self.lock:
                    require(self.context(key, variant, ending)[-1] == revision,
                            "Bộ ảnh hoặc cấu hình đã thay đổi. Hãy kiểm tra lại.")
                    report = dict(**result, variant=variant, ending=ending, revision=revision,
                                  token=uuid4().hex, created=now(), decision="", note="")
                    self.root.mkdir(parents=True, exist_ok=True)
                    atomic_write(self.root / (key + ".jpg"), sheet)
                    self.save(key, report)
            except Exception as exc:
                # Do not return paths, FFmpeg command lines or model tracebacks to the client.
                error = "Chưa kiểm tra được. Kiểm tra MP4, FFmpeg, dung lượng và bộ AI."
                if isinstance(exc, ValueError) and str(exc).startswith(("Video đã", "Bộ ảnh", "Chọn MP4", "Không giải mã")):
                    error = str(exc)[:160]
                with self.lock:
                    self.errors[key] = error
            finally:
                with self.lock:
                    del self.jobs[key]
