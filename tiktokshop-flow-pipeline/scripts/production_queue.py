"""Local, persistent worklist. Only an explicit handoff can ever arm QuickFlow."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from threading import Thread
from uuid import uuid4

from flow_plan import require, sha256_file
from product_images import atomic_write
from quick_flow import MAX_BYTES, process, publish
from scriptwriter import digest
from studio_data import ID, VARIANTS, VIDEO
import voice_vi

INTERRUPTED = "Lượt bị gián đoạn. Kiểm tra Flow và tệp đã tải trước khi tiếp tục."
CHANGED = "Ảnh, lời hoặc cấu hình đã đổi. Xem lại kịch bản rồi cập nhật lượt này."
ACTIVE = ("waiting", "processing")
STATES = (*ACTIVE, "ready", "attached", "failed", "review", "done")


def snapshot(task):
    """Track effective content, including image order, without storing user paths."""
    fields = ("id", "model", "mode", "resolution", "duration", "prompt", "scenes_vi", "outro", "estimated_credits")
    key = digest([[task[k] for k in fields], [r["sha256"] for r in task["inputs"]]])
    return dict(revision=key, title=task["title"], estimate=task["estimated_credits"])


def claim(path):
    """Keep two dashboard processes from consuming the same local worklist."""
    handle = path.open("a+b")
    try:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        raise ValueError("Hàng đợi đang mở ở cửa sổ Studio khác. Hãy dùng cửa sổ đó.") from exc
    return handle


class ProductionQueue:
    """HTTP mutations are serialized by StudioServer.lock. Encoding never holds that lock."""

    def __init__(self, store, lock, quick, voice):
        self.store, self.lock, self.quick, self.voice = store, lock, quick, voice
        self.path = store.root / "queue.json"
        self.rows = {}
        self.owner = self.worker = None
        self.running = self.pause = False

    def close(self):
        self.pause = True
        if self.worker:
            self.worker.join()
        if self.quick.view()["state"] == "processing":
            self.quick.worker.join()
        if self.owner:
            self.owner.close()
            self.owner = None

    def open(self):
        if self.owner:
            return
        owner = claim(self.path.with_suffix(".lock"))
        try:
            rows = json.loads(self.path.read_bytes()) if self.path.exists() else []
            require(isinstance(rows, list) and all(
                isinstance(r, dict) and ID.fullmatch(r["id"]) and r["code"] in self.store.codes
                and r["variant"] in VARIANTS and r["state"] in STATES
                and all(VIDEO.fullmatch(v) for v in r["outputs"].values()) for r in rows),
                    "Kiểm tra tệp queue.json.")
            self.rows = {r["id"]: r for r in rows}
            # A restart cannot prove whether Generate was clicked. Never rearm a watcher.
            active = [r for r in rows if r["state"] in ACTIVE]
            for row in active:
                row.update(state="review", error=INTERRUPTED)
            if active:
                self.save()
            self.owner = owner
        except Exception:
            owner.close()
            raise

    def save(self):
        payload = json.dumps(list(self.rows.values()), ensure_ascii=False).encode("utf-8")
        atomic_write(self.path, payload)

    def source(self, row):
        return self.store.root / ("queue-" + row["id"] + ".mp4")

    def reconcile(self):
        """Fold watcher cancellation, expiry and decode errors into the durable state."""
        job = self.quick.view()
        row = self.rows.get(job.get("queueId"))
        if row and row["state"] == "waiting" and job["state"] not in ACTIVE:
            row.update(state="review", error=job["error"] or INTERRUPTED)
            self.save()
        return job

    def before_quick(self):
        require(not self.running, "Đang hậu kỳ hàng loạt. Dừng sau video hiện tại để mở Tạo nhanh.")
        job = self.reconcile()
        require(job["state"] not in ACTIVE, "Hãy hoàn tất hoặc dừng lượt Tạo nhanh trước.")

    def before_edit(self, code, variant=None):
        require(not any(r["state"] == "processing" and r["code"] == code
                        and (variant is None or r["variant"] == variant) for r in self.rows.values()),
                "Đang hậu kỳ trong hàng đợi. Hãy chờ video hoàn tất trước khi sửa.")

    def view(self):
        self.open()
        job = self.reconcile()
        rows = []
        for row in self.rows.values():
            item = {k: v for k, v in row.items() if k not in ("revision", "source")}
            item["attached"] = bool(row.get("source"))
            if item["state"] == "waiting" and job.get("queueId") == item["id"]:
                item.update(state=job["state"], stage=job["stage"], quote=job["quote"])
            rows.append(item)
        return dict(rows=rows, running=self.running, pausing=self.pause and self.running,
                    quick=job["state"] in ACTIVE,
                    estimated=sum(r["estimate"] for r in rows if not r["attached"] and not r["outputs"]
                                  and r["state"] not in ("done", "processing")))

    def add(self, data):
        codes, variants, speaker = data["codes"], data["variants"], data.get("speaker")
        require(isinstance(codes, list) and codes and all(isinstance(c, str) and c in self.store.codes for c in codes),
                "Chọn sản phẩm có kịch bản.")
        require(isinstance(variants, list) and variants and all(v in VARIANTS for v in variants),
                "Chọn ít nhất một kịch bản A–E.")
        require(all(type(data[k]) is bool for k in ("auto", "repair")), "Kiểm tra tuỳ chọn hậu kỳ.")
        if speaker is not None:
            require(type(speaker) is int and 0 <= speaker < len(voice_vi.SPEAKERS) and voice_vi.available(),
                    "Chọn giọng hợp lệ và cài SetupVoiceVI.cmd.")
        existing = {(r["code"], r["variant"]) for r in self.rows.values()}
        additions = {}
        for code in dict.fromkeys(codes):
            letters = [v for v in VARIANTS if v in variants and (code, v) not in existing]
            if not letters:
                continue
            batch = self.store.plan(code, "ALL" if len(letters) > 1 else letters[0], "photo")
            for task in batch["tasks"]:
                variant = task["id"][-1]
                if variant not in letters:
                    continue
                key = uuid4().hex
                additions[key] = dict(id=key, code=code, variant=variant, state="ready", outputs={},
                                      warnings=[], error="", auto=data["auto"], repair=data["repair"],
                                      speaker=None if variant == "D" else speaker, **snapshot(task))
        # Build every selected plan successfully before making any of them visible.
        self.rows.update(additions)
        if additions:
            self.save()
        return dict(added=len(additions), skipped=len(set(codes))*len(set(variants))-len(additions))

    def get(self, key):
        require(key in self.rows, "Không tìm thấy lượt này. Hãy tải lại hàng đợi.")
        return self.rows[key]

    def plan(self, row):
        task = self.store.plan(row["code"], row["variant"], "photo")["tasks"][0]
        if snapshot(task)["revision"] != row["revision"]:
            row.update(state="review", error=CHANGED)
            self.save()
            raise ValueError(CHANGED)
        return task

    def start(self, row):
        self.before_quick()
        require(row["state"] == "ready", "Chọn một lượt đang chờ tạo.")
        task = self.plan(row)
        data = dict(code=row["code"], variant=row["variant"], mode="photo", auto=row["auto"],
                    repair=row["repair"], ending=row["speaker"] is None)
        row.update(state="waiting", error="")
        self.save()
        try:
            self.quick.start(data, task=task, queue_id=row["id"], queue=self)
        except Exception:
            row.update(state="ready")
            self.save()
            raise

    def receive(self, key, file, *, live=False):
        """Adopt a private, same-volume temporary upload or watcher copy. Never move a user's file."""
        require(file.resolve().parent.parent == self.store.root.resolve() and not file.is_symlink(),
                "Cần bản sao tạm của Studio.")
        require(12 <= file.stat().st_size <= MAX_BYTES, "Chọn MP4 tối đa 500 MB.")
        with file.open("rb") as stream:
            require(stream.read(12)[4:8] == b"ftyp", "Chọn tệp MP4 gốc.")
        key_hash = sha256_file(file)
        with self.lock:
            self.open()
            job = self.reconcile()
            row = self.get(key)
            if live:
                require(job.get("queueId") == key and job["state"] == "processing" and row["state"] == "waiting",
                        "Lượt Tạo nhanh đã thay đổi.")
            else:
                require(row["state"] in ("ready", "review", "failed") and not row.get("source") and not row["outputs"],
                        "Lượt này đã có video hoặc đang chạy.")
                self.plan(row)
            require(not any(key_hash in (r.get("source"), r["outputs"].get("original")) for r in self.rows.values()),
                    "MP4 đã được gắn với một lượt khác.")
            target = self.source(row)
            file.replace(target)
            row.update(source=key_hash, state="waiting" if live else "attached", error="")
            self.save()
            return target

    def command(self, data):
        self.open()
        self.reconcile()
        op, result = data["op"], {}
        if op == "add":
            result = self.add(data)
        elif op == "run":
            self.before_quick()
            ids = [(key, r.get("source")) for key, r in self.rows.items() if r["state"] == "attached"]
            require(ids, "Gắn MP4 cho ít nhất một lượt trước khi chạy.")
            self.running, self.pause = True, False
            self.worker = Thread(target=self.batch, args=(ids,), daemon=False)
            self.worker.start()
        elif op == "pause":
            self.pause = True
        else:
            row = self.get(data["id"])
            require(row["state"] not in ACTIVE, "Đang chạy. Hãy đợi hoặc dừng tại Tạo nhanh.")
            if op == "start":
                self.start(row)
            elif op == "first":
                require(not self.running, "Chờ hết đợt hậu kỳ trước khi đổi thứ tự.")
                self.rows = {row["id"]: row, **self.rows}
                self.save()
            elif op == "refresh":
                require(row["state"] in ("failed", "review"), "Lượt này chưa cần cập nhật.")
                task = self.store.plan(row["code"], row["variant"], "photo")["tasks"][0]
                state = "attached" if row.get("source") or row["outputs"] else "ready"
                row.update(**snapshot(task), state=state, error="")
                self.save()
            elif op in ("remove", "detach"):
                if op == "remove":
                    del self.rows[row["id"]]
                else:
                    require(row.get("source") and not row["outputs"], "Không có tệp chờ.")
                    row.update(source=None, state="ready", error="")
                self.save()
                self.source(row).unlink(missing_ok=True)
            else:
                raise ValueError("Thao tác hàng đợi không hợp lệ.")
        return {**self.view(), **result}

    def fail(self, row, exc):
        if row["state"] == "processing":
            message = str(exc)[:280] if isinstance(exc, ValueError) else "Kiểm tra MP4, FFmpeg và dung lượng đĩa."
            row.update(state="failed", error=message)
            self.save()

    def finish(self, key, outputs, warnings):
        """Called outside the store lock by both the watcher and the local worker."""
        with self.lock:
            row = self.get(key)
            row.update(state="processing", outputs=outputs, warnings=warnings, stage="voice")
            # A failed narration can resume from the saved 1080p clip.
            self.save()
        try:
            if row["speaker"] is not None:
                with self.lock:
                    self.plan(row)
                    draft = self.store.writing(row["code"], row["variant"])
                take = self.voice.run(dict(code=row["code"], variant=row["variant"], speaker=row["speaker"],
                                           speed="normal", previous=draft["revision"], video=outputs["full"],
                                           bed=12, captions=True), export=True)
                outputs = {**outputs, "voice": take["video"]}
            with self.lock:
                row.update(state="done", outputs=outputs, source=None, error="")
                self.save()
                self.source(row).unlink(missing_ok=True)
            return outputs
        except Exception as exc:
            with self.lock:
                self.fail(row, exc)
            raise

    def batch(self, ids):
        """Drain just the attached files present when Run was pressed. No Flow calls."""
        try:
            for key, original in ids:
                with self.lock:
                    if self.pause:
                        break
                    row = self.rows.get(key)
                    if not row or row["state"] != "attached" or row.get("source") != original:
                        continue
                    row.update(state="processing", stage="inspect")
                    self.save()
                try:
                    with self.lock:
                        task = self.plan(row)
                    outputs, warnings = row["outputs"], row["warnings"]
                    if not outputs:
                        source = self.source(row)
                        require(source.is_file() and not source.is_symlink() and sha256_file(source) == row["source"],
                                "MP4 chờ bị thiếu hoặc đã thay đổi. Gỡ tệp rồi gắn lại.")
                        def step(stage):
                            with self.lock:
                                row["stage"] = {"inspect": "restore", "restore": "render",
                                                "render": "ending", "ending": "save"}[stage]
                        with tempfile.TemporaryDirectory(dir=self.store.root) as temp:
                            files, warnings, _ = process(source, task, Path(temp), row["repair"],
                                                         row["speaker"] is None, step)
                            outputs = publish(self.store, self.lock, row["code"], row["variant"], task, files, warnings)
                    self.finish(key, outputs, warnings)
                except Exception as exc:
                    with self.lock:
                        self.fail(row, exc)
        finally:
            with self.lock:
                self.running = self.pause = False
