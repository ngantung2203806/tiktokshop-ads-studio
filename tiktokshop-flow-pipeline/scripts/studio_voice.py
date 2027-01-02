"""Review and render approved voiceovers without mutating the input video or the active script."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path
from threading import Lock

from flow_plan import require, sha256_file
from render_narration import render
from scriptwriter import digest, validate
import voice_vi as speech

KEY = re.compile(r"[0-9a-f]{64}")


def options():
    return dict(available=speech.available(), speakers=[label for label, _ in speech.SPEAKERS])


class Narration:
    def __init__(self, store, store_lock):
        self.store = store
        self.store_lock = store_lock
        self.worker = Lock()
        self.folder = store.root / "voice"

    def asset(self, key, ext):
        require(KEY.fullmatch(key) and ext in ("wav", "srt"), "Chọn tệp WAV hoặc SRT.")
        folder = self.folder / key
        path = folder / ("voice." + ext)
        require(path.is_file() and not path.is_symlink() and not folder.is_symlink(),
                "Tệp giọng đọc không có trên máy này.")
        return path

    def prepare(self, draft, speaker, speed, previous_take):
        lines = validate(draft["lines"])
        require(type(speaker) is int and 0 <= speaker < len(speech.SPEAKERS) and
                speed in speech.SPEEDS, "Chọn giọng và tốc độ.")
        key = digest([1, draft["revision"], lines, speaker, speed])
        require(previous_take is None or previous_take == key, "Lựa chọn đã thay đổi. Hãy nghe thử lại.")
        target = self.folder / key
        if not target.exists():
            require(not previous_take, "Bản nghe thử không còn trên máy. Hãy tạo lại giọng đọc.")
            self.folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.folder) as temp:
                folder = Path(temp) / "take"
                folder.mkdir()
                try:
                    track, cues = speech.timeline(lines, speaker, speed)
                except ValueError:
                    raise
                except Exception as err:
                    raise ValueError("Không tạo được giọng đọc. Kiểm tra SetupVoiceVI.cmd và FFmpeg.") from err
                speech.save_track(folder, track, cues)
                manifest = dict(cues=cues, wav=sha256_file(folder / "voice.wav"),
                                srt=sha256_file(folder / "voice.srt"))
                (folder / "timing.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
                folder.rename(target)
        manifest = json.loads((target / "timing.json").read_bytes())
        for ext in ("wav", "srt"):
            require(sha256_file(self.asset(key, ext)) == manifest[ext], "Tệp nghe thử đã bị thay đổi.")
        return dict(key=key, cues=manifest["cues"])

    def draft(self, data):
        require(data["variant"] != "D", "Bản D giữ ASMR. Không đọc hoặc chèn ghi chú dựng vào video.")
        current = self.store.writing(data["code"], data["variant"])
        require(current["revision"] == data["previous"], "Kịch bản hoặc ảnh đã đổi. Tải lại để nghe thử.")
        return current

    def source(self, data):
        key = data["video"]
        require(KEY.fullmatch(key), "Chọn video trong thư viện.")
        row = self.store.read().get(key)
        require(row and row["kind"] == "video" and row["code"] == data["code"] and not row.get("voiceTrack"),
                "Chọn video gốc cùng mã sản phẩm, chưa lồng tiếng.")
        source = self.store.media / (key + ".mp4")
        require(source.is_file() and not source.is_symlink(), "Cần tải video về thư viện trên máy.")
        return source, row

    def run(self, data, export):
        require(self.worker.acquire(blocking=False), "Đang tạo giọng hoặc xuất video. Hãy thử lại sau.")
        try:
            with self.store_lock:
                draft = self.draft(data)
                if export:
                    source, row = self.source(data)
                    task = self.store.plan(draft["code"], draft["variant"], "photo")["tasks"][0]
                    task["outro"]["name"] = draft["name"]
            # No studio-wide lock during inference, verification or encoding.
            result = self.prepare(draft, data["speaker"], data["speed"], data.get("take"))
            if not export:
                with self.store_lock:
                    self.draft(data)
                return result
            require(sha256_file(source) == row["id"], "Video gốc đã thay đổi. Hãy nhập lại video.")
            with tempfile.TemporaryDirectory(dir=self.store.root) as temp:
                try:
                    file, info = render(source, task, self.asset(result["key"], "wav"), result["cues"],
                                        Path(temp), data["bed"], data["captions"])
                except (OSError, subprocess.SubprocessError) as err:
                    raise ValueError("Chưa xuất được MP4. Kiểm tra FFmpeg và dung lượng đĩa.") from err
                require(sha256_file(source) == row["id"], "Video đã thay đổi trong lúc dựng.")
                with self.store_lock:
                    self.draft(data)
                    self.source(data)
                    records = self.store.read()
                    name = speech.SPEAKERS[data["speaker"]][0].split(" · ")[0]
                    title = f"{draft['code']}-{draft['variant']} · {draft['name']} · {name}"
                    if data["captions"]:
                        title += " · Phụ đề"
                    ending = bool(row.get("photoEnding") or abs(row["duration_sec"] - 10) <= .5)
                    saved = self.store.register_video(records, file, draft["code"], title,
                                                      row.get("warnings", []), info, variant=draft["variant"],
                                                      photo_ending=ending, voice_track=result["key"])
                    self.store.write(records)
                    if self.store.on_export:
                        self.store.on_export(saved["id"], draft["variant"], ending)
                return dict(**result, video=saved["id"], title=saved["title"])
        finally:
            self.worker.release()
