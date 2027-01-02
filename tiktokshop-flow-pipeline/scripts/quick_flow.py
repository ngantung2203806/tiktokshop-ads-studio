"""One explicitly armed, local Flow handoff. Never submits a Google generation."""
from __future__ import annotations

import base64
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
from threading import Event, RLock, Thread
from time import monotonic
from uuid import uuid4

from flow_finish import inspect, render
from flow_plan import image_extension, require, sha256_file
from studio_data import VARIANTS

FLOW_NAME = re.compile(r"[\w -]+_[a-f0-9]{8}(?: \(\d+\))?\.mp4", re.I)
MAX_BYTES = 500 * 1024**2
TTL = 30 * 60


def fingerprint(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def scan(folder):
    result = {}
    for file in folder.iterdir():
        if file.suffix.lower() != ".mp4" or file.name.startswith("."):
            continue
        try:
            mark = fingerprint(file)
            if mark:
                result[file] = mark
        except OSError:
            continue
    return result


def verified_image(ref):
    path = Path(ref["path"])
    require(image_extension(path) and sha256_file(path) == ref["sha256"], "Ảnh nguồn đã thay đổi.")
    return path


def process(source, task, folder, repair, ending, step):
    """Produce new files in a private workspace. Publish only verified results."""
    from flow_quality import measure, sample
    from flow_savings import join
    from flow_sparkle import restore

    with source.open("rb") as fp:
        require(fp.read(12)[4:8] == b"ftyp", "Tệp chưa hoàn chỉnh hoặc không phải MP4.")
    info = inspect(source)
    require((info["width"], info["height"]) == (360, 640) and abs(info["duration_sec"] - 10) <= .5,
            "Cần đúng MP4 gốc 360 × 640, dài 10 giây.")
    require(1 <= info["fps"] <= 60 and 1 <= int(info["frames"] or 0) <= 630, "Kiểm tra tốc độ khung hình.")
    warnings = measure(sample(source, info))["warnings"]
    if not info["has_audio"]:
        warnings.append("Không có âm thanh")
    step("inspect")
    restored = folder / "restored.mkv"
    matched = repair and restore(source, info, restored)
    if repair and not matched:
        warnings.append("Chưa xác định chắc dấu sao. Đã giữ nguyên vùng góc.")
    step("restore")
    full = folder / "fabric.mp4"
    render(restored if matched else source, full, preset="fabric", size=1080)
    output = inspect(full)
    require(abs(output["duration_sec"] - info["duration_sec"]) < .11 and
            output["has_audio"] == info["has_audio"] and int(output["frames"]) == int(info["frames"]),
            "Kiểm tra lại đồng bộ hình và tiếng.")
    step("render")
    files = [("original", source, info, "Gốc 360p"), ("full", full, output, "1080p · 10 giây")]
    if ending:
        card = task["outro"]
        image = verified_image(task["inputs"][card["image_index"]])
        final = folder / "ending.mp4"
        meta = join(full, image, card["product"], final, name=card.get("name"), caption=card["caption"])
        files.append(("ending", final, meta, "1080p · 15 giây"))
        step("ending")
    return files, warnings, matched


def publish(store, store_lock, code, variant, task, files, warnings):
    """Commit all verified versions to the library in one update."""
    result = {}
    with store_lock:
        rows = store.read()
        for kind, video, info, label in files:
            title = f"{code}-{variant} · {task['title']} · {label}"
            saved = store.register_video(rows, video, code, title, warnings, info,
                                         variant=variant, photo_ending=kind == "ending")
            result[kind] = saved["id"]
        store.write(rows)
        if "ending" in result and store.on_export:
            store.on_export(result["ending"], variant, True)
    return result


def transient(exc):
    """Only retry local I/O and encoder failures. Validation errors require review."""
    return isinstance(exc, (OSError, subprocess.SubprocessError)) or isinstance(
        exc.__cause__, (OSError, subprocess.SubprocessError))


class QuickFlow:
    """Transient state is not part of Drive sync. No global download history."""
    def __init__(self, store, store_lock, downloads, clock=monotonic):
        self.store, self.store_lock = store, store_lock
        self.folder, self.clock = Path(downloads).absolute(), clock
        self.lock = RLock()
        self.stop = Event()
        self.state = "idle"
        self.worker = None
        self.book = None

    def start(self, data, *, background=True, task=None, queue_id=None, queue=None):
        with self.lock:
            require(self.state in ("idle", "done", "cancelled", "expired", "error"),
                    "Đang có một lượt chạy. Hãy dừng hoặc đợi hoàn tất.")
            code, variant = data["code"], data["variant"]
            require(variant in VARIANTS and data["mode"] == "photo", "Chọn một kịch bản 10 giây + ảnh.")
            require(all(type(data[k]) is bool for k in ("auto", "repair", "ending")), "Kiểm tra tuỳ chọn.")
            start = self.clock()
            task = task or self.store.plan(code, variant, "photo")["tasks"][0]
            if "prompt" in data:
                require(data["prompt"] == task["prompt"],
                        "Kịch bản đã thay đổi. Tải lại trang để xem prompt trước khi tiếp tục.")
            if "inputs" in data:
                require(data["inputs"] == [Path(r["path"]).name for r in task["inputs"]],
                        "Bộ ảnh đã thay đổi. Tải lại trang và kiểm tra thứ tự ảnh.")
            require(task["duration"] == 10 and task["resolution"] == "360p" and task["mode"] == "Ingredients"
                    and task["estimated_credits"] <= 10, "Sai cấu hình lượt tạo.")
            self.watching = self.folder.is_dir()
            self.baseline = scan(self.folder) if self.watching else {}
            job = uuid4().hex
            if self.book:
                self.book.reserve(job, code, variant, task, data.get("repeat"))
            self.stop.set()
            self.stop = Event()
            self.job, self.code, self.variant, self.task = job, code, variant, task
            self.queue_id, self.queue = queue_id, queue
            self.auto, self.repair, self.ending = data["auto"] and self.watching, data["repair"], data["ending"]
            self.first, self.last, self.times = start, start, {}
            self.candidates, self.observed = {}, {}
            self.state, self.stage, self.bridge_state = "waiting", "wait", "ready"
            self.quote, self.error, self.outputs, self.warnings, self.matched = None, "", {}, [], False
            self.mark("plan")
            if background:
                self.worker = Thread(target=self.watch, args=(self.job, self.stop), daemon=True)
                self.worker.start()
            return self.view()

    def mark(self, key):
        with self.lock:
            now = self.clock()
            self.times[key] = round(now - self.last, 3)
            self.last = now

    def view(self):
        with self.lock:
            if self.state == "idle":
                return {"state": self.state}
            return dict(id=self.job, code=self.code, variant=self.variant, state=self.state, stage=self.stage,
                        bridge=self.bridge_state, auto=self.auto, repair=self.repair, ending=self.ending,
                        quote=self.quote, estimated=self.task["estimated_credits"], title=self.task["title"],
                        names=self.names(), times=self.times.copy(), error=self.error, queueId=self.queue_id,
                        matched=self.matched, warnings=self.warnings, outputs=self.outputs,
                        watching=self.watching, folder=self.folder.name, suggested=f"Flow-{self.job[:12]}.mp4",
                        candidates=[dict(key=k, name=p.name) for k, (p, _) in self.candidates.items()]
                        if self.state == "waiting" else [])

    def names(self):
        return [f"{i:02d}-" + Path(r["path"]).name for i, r in enumerate(self.task["inputs"], 1)]

    def waiting(self, job):
        require(self.state == "waiting" and self.job == job, "Lượt đã đóng hoặc đã thay đổi.")
        if self.clock() - self.first >= TTL:
            self.state = "expired"
            self.stop.set()
            raise ValueError("Đã hết 30 phút theo dõi.")

    def bridge(self, data):
        """Only the open Studio page calls this same-origin, fixed-operation endpoint."""
        with self.lock:
            self.waiting(data["id"])
            op = data["op"]
            if self.book and op in ("claim", "image", "filled"):
                self.book.check()
            if op == "read":
                return dict(id=self.job, code=self.code, variant=self.variant, names=self.names(),
                            title=self.task["title"], estimated=self.task["estimated_credits"],
                            state=self.bridge_state)
            if op == "claim":
                require(self.bridge_state == "ready", "Lượt này đã được lấy. Kiểm tra ô nhập trên Flow.")
                self.bridge_state = "filling"
                self.mark("open")
                return {"prompt": self.task["prompt"]}
            require(self.bridge_state == "filling", "Chưa bắt đầu điền.")
            if op == "image":
                index = data["index"]
                require(type(index) is int and 0 <= index < len(self.task["inputs"]), "Sai thứ tự ảnh.")
                ref = self.task["inputs"][index]
                path = verified_image(ref)
                mime = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}[image_extension(path)]
                return dict(name=self.names()[index], mime=mime,
                            content=base64.b64encode(path.read_bytes()).decode("ascii"))
            require(op in ("filled", "failed"), "Thao tác tiện ích không hợp lệ.")
            if op == "filled":
                quote = data["quote"]
                require(type(quote) is int and 0 <= quote <= self.task["estimated_credits"], "Giá không khớp.")
                if self.book:
                    self.book.quote(self.job, quote)
                self.quote = quote
            self.bridge_state = op
            self.mark("fill")
            return {"ok": True}

    def cancel(self, job):
        with self.lock:
            self.waiting(job)
            self.state = "cancelled"
            self.stop.set()
            return self.view()

    def watch(self, job, event):
        while not event.wait(1):
            try:
                with self.lock:
                    if self.state != "waiting" or job != self.job:
                        return
                    self.poll(job)
            except (ValueError, OSError) as exc:
                with self.lock:
                    if job == self.job and self.state == "waiting":
                        self.fail(exc)
                return

    def poll(self, job):
        with self.lock:
            self.waiting(job)
            if not self.watching:
                return
            now = self.clock()
            fresh = {p: sig for p, sig in scan(self.folder).items() if p not in self.baseline
                     and 0 < sig[2] <= MAX_BYTES}
            # Never ingest a growing file, symlink, pre-existing name, or a partial download.
            old = self.observed
            self.observed, self.candidates = {}, {}
            for p, sig in fresh.items():
                prior = old.get(p)
                mark = prior if prior and prior[0] == sig else (sig, now, uuid4().hex)
                self.observed[p] = mark
                if now - mark[1] >= 3 and not p.with_name(p.name + ".crdownload").exists():
                    self.candidates[mark[2]] = (p, sig)
            if len(fresh) > 1:
                self.auto = False
            if self.auto and len(self.candidates) == 1 and self.bridge_state != "filling":
                key, (file, _) = next(iter(self.candidates.items()))
                if FLOW_NAME.fullmatch(file.name) or file.name == f"Flow-{job[:12]}.mp4":
                    self.select(job, key)

    def select(self, job, key):
        with self.lock:
            self.waiting(job)
            require(key in self.candidates, "Chọn tệp mới đã tải xong.")
            path, mark = self.candidates[key]
            require(fingerprint(path) == mark, "Tệp đã thay đổi. Đợi tải xong.")
            return self.launch(path, mark)

    def upload(self, job, source):
        with self.lock:
            self.waiting(job)
            # HTTP upload files are deleted when the request completes.
            folder = tempfile.TemporaryDirectory(dir=self.store.root)
            local = Path(folder.name) / "upload.mp4"
            shutil.copyfile(source, local)
            return self.launch(local, fingerprint(local), folder)

    def launch(self, path, mark, upload=None):
        self.stop.set()
        self.mark("wait")
        self.state, self.stage = "processing", "inspect"
        self.worker = Thread(target=self.run, args=(path, mark, upload), daemon=False)
        self.worker.start()
        return self.view()

    def fail(self, exc):
        self.state = "error"
        self.error = str(exc)[:280] if isinstance(exc, ValueError) else "Kiểm tra tệp, FFmpeg và dung lượng đĩa."

    def run(self, path, mark, upload):
        def step(key):
            with self.lock:
                self.mark(key)
                self.stage = dict(inspect="restore", restore="render", render="ending" if self.ending else "save",
                                  ending="save")[key]
        try:
            with tempfile.TemporaryDirectory(dir=self.store.root) as tmp:
                folder = Path(tmp)
                source = folder / "original.mp4"
                with path.open("rb") as reader, source.open("xb") as writer:
                    require(fingerprint(path) == mark, "Tệp đã thay đổi.")
                    shutil.copyfileobj(reader, writer, 1024**2)
                require(fingerprint(path) == mark and source.stat().st_size == mark[2], "Tệp chưa tải xong.")
                if self.queue:
                    source = self.queue.receive(self.queue_id, source, live=True)
                for attempt in range(2):
                    try:
                        work = folder / str(attempt)
                        work.mkdir()
                        files, warnings, matched = process(source, self.task, work, self.repair, self.ending, step)
                        result = publish(self.store, self.store_lock, self.code, self.variant, self.task, files, warnings)
                        break
                    except Exception as exc:
                        if attempt or not transient(exc) or (self.book and self.book.paused):
                            raise
                        with self.lock:
                            self.stage = "retry"
            # Narration takes the store lock internally. Never call it under either lock.
            if self.queue:
                with self.lock:
                    self.stage = "voice" if not self.ending else "save"
                result = self.queue.finish(self.queue_id, result, warnings)
            elif self.book:
                with self.store_lock:
                    self.book.complete(self.job, result)
            with self.lock:
                self.mark("save")
                self.outputs, self.warnings, self.matched = result, warnings, matched
                self.stage = self.state = "done"
        except Exception as exc:
            with self.lock:
                self.fail(exc)
        finally:
            if upload is not None:
                upload.cleanup()
