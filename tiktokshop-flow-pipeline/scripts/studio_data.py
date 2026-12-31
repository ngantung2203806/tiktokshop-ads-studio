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

VN = timezone(timedelta(hours=7))
PRODUCTS = [p for p in load_json(CONFIG_DIR / "products_registry.json")["products"]
            if not p["name"].startswith("[Mẫu]")]
CODES = {p["code"] for p in PRODUCTS}
MODES = {"photo": omni_price(10, "360p"), "extend": omni_price(10, "360p") + omni_price(5, "360p"),
         "full": omni_price(15, "360p"), "hd": omni_price(15, "720p")}
VARIANTS = list("ABCDE")
ID = re.compile("[0-9a-f]{32}")
VIDEO = re.compile("[0-9a-f]{64}")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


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

    def read(self):
        return load_json(self.path) if self.path.is_file() else {}

    def write(self, rows):
        self.validate_calendar(rows)
        tmp = self.root / (uuid4().hex + ".partial")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def validate(self, key, row):
        require(isinstance(row, dict) and key == row.get("id") and row.get("code") in CODES,
                "Mã không hợp lệ.")
        require(row["kind"] in ("video", "event", "script") and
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
        if row["kind"] == "script":
            require(row["code"] in STORIES and row["mode"] in MODES and row["variant"] in VARIANTS + ["ALL"],
                    "Kịch bản không hợp lệ.")
            require(isinstance(row["tasks"], list) and 1 <= len(row["tasks"]) <= 10 and
                    all(isinstance(t.get("prompt"), str) and isinstance(t.get("inputs"), list)
                        for t in row["tasks"]), "Thiếu nội dung kịch bản.")
        if row["kind"] == "video":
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

    def state(self):
        data = []
        for r in self.read().values():
            if r.get("deleted"):
                continue
            if r["kind"] == "video":
                r["available"] = (self.media / (r["id"] + ".mp4")).is_file()
            data.append(r)
        return dict(records=sorted(data, key=lambda r: r["modified"], reverse=True), catalog=legacy(),
                    products=[dict(code=r["code"], name=r["name"], ready=r["code"] in STORIES)
                              for r in PRODUCTS], prices=MODES, stories=STORIES,
                    today=datetime.now(VN).date().isoformat())

    def event(self, values):
        data = self.read()
        key = values.get("id") or uuid4().hex
        old = data.get(key)
        if values.get("id"):
            require(old and old["kind"] == "event" and old["modified"] == values.get("modified")
                    and not old["deleted"], "Lịch đã thay đổi. Hãy tải lại trang.")
        if values.get("deleted"):
            require(old, "Không có lịch này.")
            row = {**old, "modified": now(), "deleted": True}
        else:
            row = {k: values.get(k, "") for k in ("title", "at", "code", "mode", "variant", "video",
                                                  "status", "note", "link")}
            row.update(id=key, kind="event", deleted=False, actual=values.get("actual"),
                       modified=now(), title=row["title"].strip())
            if row["video"]:
                options = {r["id"]: r["code"] for r in legacy()}
                options.update({k: v["code"] for k, v in data.items() if v["kind"] == "video"})
                require(row["video"] in options and options[row["video"]] in (row["code"], "Chưa phân loại"),
                        "Video không khớp mã sản phẩm.")
        data[key] = row
        self.write(data)
        return row

    def save_script(self, code, variant, mode):
        detail = rows_of(script(code, variant, mode))
        rows = self.read()
        key = uuid4().hex
        rows[key] = dict(id=key, kind="script", code=code, variant=variant, mode=mode, modified=now(),
                         title=get_product(code)["name"] + " · " + variant, tasks=detail)
        self.write(rows)
        return rows[key]

    def add_video(self, path, code, title, ending=""):
        require(code in CODES, "Chọn mã sản phẩm.")
        with path.open("rb") as fp:
            require(fp.read(12)[4:8] == b"ftyp", "Chọn video MP4.")
        warnings = []
        if ending:
            from flow_quality import measure, sample
            require(ending in VARIANTS, "Chọn một kịch bản A–E để ghép ảnh.")
            task = script(code, ending, "photo")["tasks"][0]
            photo = Path(task["inputs"][task["outro"]["image_index"]]["path"])
            target = path.with_name("finished.mp4")
            info = join(path, photo, code, target)
            warnings = measure(sample(path, inspect(path)))["warnings"]
            if not info["has_audio"]:
                warnings.append("Clip nguồn không có âm thanh")
            path = target
        else:
            info = inspect(path)
        key = sha256_file(path)
        rows = self.read()
        record = dict(id=key, kind="video", code=code, modified=now(), title=title.strip() or code, warnings=warnings,
                      **{k: info[k] for k in ("width", "height", "duration_sec")})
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
        rows.setdefault(key, record)
        self.write(rows)
        return rows[key]
