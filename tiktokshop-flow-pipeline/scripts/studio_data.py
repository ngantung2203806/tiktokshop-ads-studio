"""Local dashboard state. Public catalog and runtime data are deliberately kept separate."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from uuid import uuid4
from zipfile import ZipFile

from flow_plan import CONFIG_DIR, get_product, load_json, omni_price, plan, product_files, require, sha256_file
from flow_direct import stage
from flow_finish import inspect
from flow_savings import join, STORIES
from product_images import ProductImages
from scriptwriter import ScriptWriter
from product_vision import available as vision_available
from product_scripts import LOCAL_CODE, generate, product_name, stories
from analytics48 import VN, insights, revision, validate_links, validate_result, validate_test

PRODUCTS = [p for p in load_json(CONFIG_DIR / "products_registry.json")["products"]
            if not p["name"].startswith("[Mẫu]")]
CODES = {p["code"] for p in PRODUCTS}
MODES = {"photo": omni_price(10, "360p"), "extend": omni_price(10, "360p") + omni_price(5, "360p"),
         "full": omni_price(15, "360p"), "hd": omni_price(15, "720p")}
VARIANTS = list("ABCDE")
ID = re.compile("[0-9a-f]{32}")
VIDEO = re.compile("[0-9a-f]{64}")


def now(previous=None):
    return revision(datetime.now(timezone.utc), previous)


def script(code, variant, mode):
    require(code in STORIES and variant in VARIANTS + ["ALL"] and mode in MODES, "Chọn bộ kịch bản hợp lệ.")
    return plan(argparse.Namespace(code=code, variant=variant, campaign=None, hook=None, reference=[],
                                   resolution="720p" if mode == "hd" else "360p",
                                   optimize_360p=mode != "hd", budget=None,
                                   economy=mode if mode in ("photo", "extend") else None))


def rows_of(plan_data):
    return [{**task, "inputs": [Path(p["path"]).name for p in task["inputs"]]}
            for task in plan_data["tasks"]]


def package(data, target):
    """Stage a portable, unapproved run. No session data leaves the computer."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "draft"
        stage(folder, data)
        with ZipFile(target, "w") as zipfile:
            for file in folder.rglob("*"):
                zipfile.write(file, file.relative_to(folder).as_posix())


def picture(code):
    require(code in STORIES, "Chưa có bộ ảnh.")
    assets = product_files(get_product(code)).assets
    name = {"S05": "S05-SP01-Chinh-dien.png", "S09": "S09-SP02-Nau.png", "S10": "TK10.png"}
    return assets / name[code]


def legacy():
    source = CONFIG_DIR.parent / "tong_hop_video_tiktokshop_checklist.csv"
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))[1:]
    return [dict(id="old-"+r[0], code=r[1], title=r[4], source=r[3], info=r[5], note=r[9],
                 url=r[8] if r[8].startswith("https://drive.google.com/") else "",
                 status=r[10]) for r in rows if len(r) >= 11]


def calendar_bytes(rows):
    def escape(value):
        return value.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Flow Studio//Lich dang//VI", "CALSCALE:GREGORIAN"]
    fmt = "%Y%m%dT%H%M%SZ"
    for r in rows:
        if r.get("status") != "planned" or r.get("deleted"):
            continue
        dt = datetime.fromisoformat(r["at"]).replace(tzinfo=VN).astimezone(timezone.utc)
        lines += ["BEGIN:VEVENT", "UID:"+r["id"]+"@flow-studio.local",
                  "DTSTAMP:"+datetime.now(timezone.utc).strftime(fmt),
                  "DTSTART:"+dt.strftime(fmt), "DTEND:"+(dt+timedelta(minutes=15)).strftime(fmt),
                  "SUMMARY:"+escape(r["code"]+" · "+r["title"]),
                  "DESCRIPTION:"+escape(r["note"]), "END:VEVENT"]
    lines.append("END:VCALENDAR")
    result = bytearray()
    for line in lines:
        length = 0
        for char in line:
            part = char.encode()
            if length + len(part) > 75:
                result.extend(b"\r\n ")
                length = 1
            result.extend(part)
            length += len(part)
        result.extend(b"\r\n")
    return bytes(result)


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.media = self.root / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "studio.json"
        self.codes = CODES.copy()
        self.images = ProductImages(self.root, self.codes)
        self.writer = ScriptWriter(self.root)
        self.on_export = None
        self.custom = {}
        for folder in sorted(self.images.root.glob("P*")):
            if not LOCAL_CODE.fullmatch(folder.name) or folder.is_symlink() or not (folder / "catalog.json").is_file():
                continue
            self.codes.add(folder.name)
            data = self.images.read(folder.name)
            self.custom[folder.name] = {"code": folder.name, "name": product_name(data["name"]), "ready": True}

    def name(self, code):
        return self.custom[code]["name"] if code in self.custom else get_product(code)["name"]

    def create_product(self, name, files):
        """Publish a complete album and one saved batch, or discard the temporary upload."""
        name = product_name(name)
        require(all(row["name"].casefold() != name.casefold() for row in [*PRODUCTS, *self.custom.values()]),
                "Tên sản phẩm đã có trong danh mục. Hãy thêm màu hoặc mã để phân biệt.")
        number = 1 + max((int(code[1:]) for code in self.custom), default=0)
        code = f"P{number:03d}"
        product = dict(code=code, name=name, ready=True)
        self.images.root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.images.root) as tmp:
            staged = ProductImages(tmp, {code})
            keys = []
            for filename, raw in files:
                require(len(keys) < 6, "Chọn tối đa 6 ảnh.")
                added = staged.add(code, filename, raw)
                require(not added["duplicate"], "Ảnh trùng nội dung. Hãy bỏ ảnh trùng rồi thử lại.")
                keys.append(added["key"])
            require(keys, "Cần ít nhất một ảnh sản phẩm.")
            catalog = staged.read(code)
            catalog.update(name=name, originals=keys)
            staged.write(code, catalog)
            batch = generate(code, product, staged, "ALL", "photo")
            dest = self.images.root / code
            staged.folder(code).rename(dest)
            self.codes.add(code)
            self.custom[code] = product
            try:
                self.save_script(code, "ALL", "photo", batch=batch)
            except Exception:
                del self.custom[code]
                self.codes.remove(code)
                dest.rename(staged.folder(code))
                raise
        return product

    def plan(self, code, variant, mode):
        batch = self.base_plan(code, variant, mode)
        self.writer.apply(code, self.name(code), batch)
        return batch

    def writing(self, code, variant):
        require(variant in VARIANTS, "Chọn một kịch bản A–E.")
        task = self.base_plan(code, variant, "photo")["tasks"][0]
        return self.writer.draft(code, self.name(code), task)

    def base_plan(self, code, variant, mode):
        if code in self.custom:
            require(variant in VARIANTS + ["ALL"] and mode in MODES, "Chọn bộ kịch bản hợp lệ.")
            return generate(code, self.custom[code], self.images, variant, mode)
        batch = script(code, variant, mode)
        self.images.apply(code, batch["tasks"])
        return batch

    def image_template(self, code, variant):
        require(variant in VARIANTS, "Chọn một kịch bản A–E.")
        if code in self.custom:
            keys = self.images.read(code)["originals"]
            return dict(id=f"{code}-{variant}", mode="Ingredients", outro={"image_index": 0},
                        inputs=[{"path": key} for key in keys])
        return script(code, variant, "photo")["tasks"][0] if code in STORIES else None

    def image_set(self, code, variant):
        return self.images.view(code, variant, self.image_template(code, variant))

    def assign_images(self, code, variant, choices, previous):
        task = self.image_template(code, variant)
        require(task, "Sản phẩm chưa có kịch bản.")
        return self.images.assign(code, variant, task, choices, previous)

    def set_vision(self, code, disabled, previous):
        require(code in self.custom and isinstance(disabled, list) and
                all(x in ("all", "color", "detail") for x in disabled), "Tùy chọn AI không hợp lệ.")
        data = self.images.read(code)
        require(previous == data.get("visionDisabled", []), "Thiết lập AI đã thay đổi. Hãy tải lại trang.")
        data["visionDisabled"] = sorted(set(disabled))
        self.images.write(code, data)
        return {"ok": True}

    def read(self):
        return load_json(self.path) if self.path.is_file() else {}

    def write(self, rows):
        self.validate_calendar(rows)
        tmp = self.root / (uuid4().hex + ".partial")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def validate(self, key, row):
        require(isinstance(row, dict) and key == row.get("id") and row.get("code") in self.codes,
                "Mã không hợp lệ.")
        require(row["kind"] in ("video", "event", "script", "ab") and
                (VIDEO if row["kind"] == "video" else ID).fullmatch(key), "Sai mã dữ liệu.")
        modified = datetime.fromisoformat(row["modified"])
        require(modified.tzinfo == timezone.utc and modified.isoformat(timespec="microseconds") == row["modified"],
                "Sai mốc cập nhật.")
        require(isinstance(row["title"], str) and 0 < len(row["title"]) <= 180 and
                not re.search(r"[\r\n]", row["title"]), "Tên cần 1–180 ký tự trên một dòng.")
        if row["kind"] == "event":
            require(row["status"] in ("draft", "planned", "posted"), "Trạng thái không hợp lệ.")
            require(row["mode"] in MODES and row["variant"] in VARIANTS, "Sai phương án.")
            require(row["at"] or row["status"] == "draft", "Cần thời gian đăng.")
            if row["at"]:
                require(datetime.strptime(row["at"], "%Y-%m-%dT%H:%M").isoformat(timespec="minutes") == row["at"],
                        "Thời gian không hợp lệ.")
            require(type(row["deleted"]) is bool and type(row["actual"]) in (int, type(None)) and
                    (row["actual"] is None or 0 <= row["actual"] <= 100000), "Credit thực tế không hợp lệ.")
            require(isinstance(row["note"], str) and len(row["note"]) <= 1000 and "\r" not in row["note"],
                    "Ghi chú tối đa 1.000 ký tự.")
            require(not row["link"] or re.fullmatch(r"https://(?:[a-z0-9-]+\.)*tiktok\.com/[^ \r\n]+", row["link"]),
                    "Kiểm tra liên kết TikTok.")
            require(not row["video"] or re.fullmatch(r"(?:old-\d+|[a-f0-9]{64})", row["video"]), "Sai mã video.")
            validate_result(row)
        if row["kind"] == "ab":
            require(row["variant"] in VARIANTS and row["mode"] in MODES, "Sai chiến dịch thử nghiệm.")
            validate_test(row)
        if row["kind"] == "script":
            require((row["code"] in STORIES or row["code"] in self.custom) and
                    row["mode"] in MODES and row["variant"] in VARIANTS + ["ALL"],
                    "Kịch bản không hợp lệ.")
            require(isinstance(row["tasks"], list) and 1 <= len(row["tasks"]) <= 10 and
                    all(isinstance(t.get("prompt"), str) and isinstance(t.get("inputs"), list)
                        for t in row["tasks"]), "Thiếu nội dung kịch bản.")
        if row["kind"] == "video":
            require(row.get("flowVariant", "A") in VARIANTS and type(row.get("photoEnding", False)) is bool,
                    "Kiểm tra kịch bản và ảnh kết của video.")
            require(isinstance(row.get("warnings", []), list) and
                    all(isinstance(w, str) for w in row.get("warnings", [])), "Sai định dạng cảnh báo.")
            require(all(isinstance(row[k], (int, float)) and row[k] > 0
                        for k in ("width", "height", "duration_sec")), "Thiếu thông tin video.")

    def validate_calendar(self, rows):
        slots = set()
        for key, r in rows.items():
            self.validate(key, r)
            if r["kind"] == "event" and not r["deleted"] and r["status"] != "draft":
                require(r["at"] not in slots, f"Trùng lịch lúc {r['at'].replace('T', ' ')}. Hãy chọn giờ khác.")
                slots.add(r["at"])
        validate_links(rows)

    def state(self):
        data = []
        rows = self.read()
        for r in rows.values():
            if r.get("deleted"):
                continue
            if r["kind"] == "video":
                r["available"] = (self.media / (r["id"] + ".mp4")).is_file()
                track = r.get("voiceTrack")
                if isinstance(track, str) and VIDEO.fullmatch(track):
                    r["voiceAvailable"] = (self.root / "voice" / track / "voice.wav").is_file()
            data.append(r)
        custom = list(reversed(self.custom.values()))
        return dict(records=sorted(data, key=lambda r: r["modified"], reverse=True), catalog=legacy(),
                    products=custom + [dict(code=r["code"], name=r["name"], ready=r["code"] in STORIES)
                                       for r in PRODUCTS], prices=MODES,
                    stories={**STORIES, **{p["code"]: stories(p["name"]) for p in custom}},
                    vision=vision_available(),
                    today=datetime.now(VN).date().isoformat(), insights=insights(rows))

    def event(self, values):
        data = self.read()
        key = values.get("id") or uuid4().hex
        old = data.get(key)
        if values.get("id"):
            require(old and old["kind"] == "event" and old["modified"] == values.get("modified")
                    and not old["deleted"], "Lịch đã thay đổi. Hãy tải lại trang.")
        if values.get("deleted"):
            require(old, "Không có lịch này.")
            row = {**old, "modified": now(old["modified"]), "deleted": True}
        else:
            row = {k: values.get(k, "") for k in ("title", "at", "code", "mode", "variant", "video",
                                                  "status", "note", "link")}
            row.update(id=key, kind="event", deleted=False, actual=values.get("actual"),
                       modified=now(old and old["modified"]), title=row["title"].strip())
            if old and "result48" in old:
                require(all(row[k] == old[k] for k in ("code","variant","mode","video","status","at")),
                        "Xóa số liệu 48 giờ trước khi thay đổi bài gốc, thời gian hoặc kịch bản.")
                row["result48"] = old["result48"]
            binding = old if old else values
            if binding.get("experiment"):
                row.update(experiment=binding["experiment"], arm=binding["arm"])
                test = data.get(row["experiment"])
                require(test and test["kind"] == "ab" and row["arm"] in ("A","B"),
                        "Không tìm thấy bản thử.")
                expected = test["outputs"].get(row["arm"])
                require(not expected or row["video"] == expected, "Chọn đúng MP4 của bản thử.")
            if row["video"]:
                options = {r["id"]: r["code"] for r in legacy()}
                options.update({k: v["code"] for k, v in data.items() if v["kind"] == "video"})
                require(row["video"] in options and options[row["video"]] in (row["code"], "Chưa phân loại"),
                        "Video không khớp mã sản phẩm.")
        data[key] = row
        self.write(data)
        return row

    def save_script(self, code, variant, mode, *, batch=None):
        detail = rows_of(batch if batch is not None else self.plan(code, variant, mode))
        rows = self.read()
        key = uuid4().hex
        rows[key] = dict(id=key, kind="script", code=code, variant=variant, mode=mode, modified=now(),
                         title=self.name(code) + " · " + ("A–E" if variant == "ALL" else variant), tasks=detail)
        self.write(rows)
        return rows[key]

    def add_video(self, path, code, title, ending=""):
        require(code in self.codes, "Chọn mã sản phẩm.")
        with path.open("rb") as fp:
            require(fp.read(12)[4:8] == b"ftyp", "Chọn video MP4.")
        warnings = []
        if ending:
            from flow_quality import measure, sample
            require(ending in VARIANTS, "Chọn một kịch bản A–E để ghép ảnh.")
            task = self.plan(code, ending, "photo")["tasks"][0]
            photo = Path(task["inputs"][task["outro"]["image_index"]]["path"])
            target = path.with_name("finished.mp4")
            info = join(path, photo, code, target, name=task["outro"].get("name"),
                        caption=task["outro"]["caption"])
            warnings = measure(sample(path, inspect(path)))["warnings"]
            if not info["has_audio"]:
                warnings.append("Clip nguồn không có âm thanh")
            path = target
        else:
            info = inspect(path)
        rows = self.read()
        video = self.register_video(rows, path, code, title, warnings, info, variant=ending, photo_ending=bool(ending))
        self.write(rows)
        if ending and self.on_export:
            self.on_export(video["id"], ending, True)
        return video

    def register_video(self, rows, path, code, title, warnings, info, *, variant="", photo_ending=False,
                       voice_track=None):
        key = sha256_file(path)
        record = dict(id=key, kind="video", code=code, modified=now(), title=title.strip() or code, warnings=warnings,
                      **{k: info[k] for k in ("width", "height", "duration_sec")})
        metadata = {}
        if variant:
            metadata.update(flowVariant=variant, photoEnding=photo_ending)
        if voice_track:
            metadata.update(voiceTrack=voice_track, voiceVariant=variant)
        record.update(metadata)
        self.validate(key, record)
        if key in rows:
            require(rows[key]["code"] == code, "Video này đã thuộc mã hàng khác.")
        dest = self.media / (key+".mp4")
        if not dest.exists():
            tmp = self.media / (uuid4().hex + ".partial")
            try:
                shutil.copyfile(path, tmp)
                tmp.rename(dest)
            finally:
                tmp.unlink(missing_ok=True)
        else:
            require(sha256_file(dest) == key, "Tệp đã bị thay đổi trên máy.")
        saved = rows.setdefault(key, record)
        # Keep the first export's variant on duplicate MP4s. Backfill legacy records with a new Drive revision.
        missing = {k: v for k, v in metadata.items() if k not in saved}
        if missing:
            saved.update(missing, modified=now(saved["modified"]))
        return saved

    def render_test(self, values):
        from render_ab import render_pair
        from flow_quality import measure, sample
        rows = self.read()
        test = rows.get(values["id"])
        require(test and test["kind"] == "ab" and test["modified"] == values["modified"]
                and not test["outputs"], "Bản thử đã thay đổi. Tải lại để xem.")
        require(not any(r.get("experiment") == test["id"] and not r["deleted"] for r in rows.values()),
                "Đã lên lịch bản dựng thủ công. Tạo thử nghiệm mới để xuất MP4.")
        video = rows.get(values["video"])
        require(video and video["kind"] == "video" and video["code"] == test["code"],
                "Cần video dọc 15 giây cùng mã sản phẩm.")
        source = self.media / (video["id"]+".mp4")
        require(source.is_file() and sha256_file(source) == video["id"], "Hãy tải lại đúng tệp video gốc.")
        with tempfile.TemporaryDirectory() as tmp:
            pair = render_pair(source, test["hooks"], Path(tmp))
            info = inspect(source)
            warnings = measure(sample(source, info))["warnings"]
            if not info["has_audio"]:
                warnings.append("Clip nguồn không có âm thanh")
            warnings = list(dict.fromkeys(video.get("warnings", []) + warnings))
            for side, (path, meta) in pair.items():
                title = f"{test['code']} · Mở {side} · {test['hooks'][side]}"
                record = self.register_video(rows, path, test["code"], title, warnings, meta)
                test["outputs"][side] = record["id"]
        test.update(modified=now(test["modified"]), video=video["id"])
        self.write(rows)
        return test
