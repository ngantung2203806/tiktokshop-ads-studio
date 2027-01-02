"""Prepare a local handoff from the exact video approved in the quality screen."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from threading import BoundedSemaphore
import unicodedata
from uuid import uuid4
from zipfile import ZipFile, ZIP_STORED

from flow_finish import ffmpeg
from flow_plan import require
from product_images import atomic_write
from product_scripts import category
from scriptwriter import check_content
from studio_data import STORIES, VIDEO, calendar_bytes, now

TAGS = {"garment": "PhoiDo", "footwear": "GiayDep", "bag or wallet": "TuiVi",
        "accessory": "PhuKien", "beauty product": "LamDep", "kitchen item": "GocBep",
        "device": "DoCongNghe"}
CHANGED = "Video hoặc kết quả duyệt đã đổi. Hãy mở lại Bộ đăng TikTok."
UPDATED = "Bản nháp đã thay đổi ở cửa sổ khác. Hãy tải lại trước khi lưu."
MOVED = "Lịch đăng đã thay đổi. Hãy mở lại bộ đăng để chọn đúng lịch."


def text_fields(caption, tags):
    require(isinstance(caption, str) and isinstance(tags, str), "Nhập caption và hashtag dạng chữ.")
    caption = unicodedata.normalize("NFC", caption.replace("\r\n", "\n").strip())
    require(0 < len(caption) <= 1200 and any(c.isalnum() for c in caption)
            and not any(c != "\n" and unicodedata.category(c) in ("Cc", "Cs") for c in caption),
            "Caption cần có nội dung và tối đa 1.200 ký tự.")
    tags = unicodedata.normalize("NFC", tags).split()
    require(len(tags) <= 12, "Chọn tối đa 12 hashtag cho bộ đăng.")
    cleaned, seen = [], set()
    for raw in tags:
        word = raw.removeprefix("#")
        require(re.fullmatch(r"\w{1,48}", word) and any(c.isalpha() for c in word),
                "Mỗi hashtag dùng chữ, số và gạch dưới, tối đa 48 ký tự.")
        if word.casefold() not in seen:
            cleaned.append("#" + word)
            seen.add(word.casefold())
    tags = " ".join(cleaned)
    # Check flattened text as well, so a line break cannot hide a restricted phrase.
    flat = " ".join(c for c in (caption, tags) if c)
    flat = "".join(c for c in unicodedata.normalize("NFKC", flat) if unicodedata.category(c) != "Cf")
    check_content([" ".join(flat.split())])
    require(not re.search(r"(?<!\d)(?:0|\+84)[35789](?:[ .\-]*\d){8}(?!\d)", flat),
            "Bỏ số điện thoại khỏi nội dung bài đăng.")
    return dict(caption=caption, tags=tags, text=caption+("\n\n"+tags if tags else ""))


def suggestions(store, code, variant):
    name = store.name(code)
    hook, detail, cta = "Bạn chú ý chi tiết nào đầu tiên?", "", "Chạm giỏ hàng để xem thêm chi tiết."
    if code in STORIES or code in store.custom:
        hook, detail, cta = store.writing(code, variant)["lines"]
        if variant == "D":
            # Silent ASMR scripts can contain production directions in the second scene.
            detail = ""
    if cta[-1:] not in (".", "!", "?"):
        cta += "."
    def sentence(line):
        return line if not line or line.endswith((".", "?", "!", "…")) else line+"."
    subject = "" if name.casefold() in (hook+" "+detail).casefold() else name+" · "
    ideas = [
        ("Theo kịch bản", "\n".join(filter(None, (sentence(hook), sentence(detail))))+"\n\n"+subject+cta),
        ("Ngắn gọn", sentence(name)+"\n"+cta),
        ("Gợi tương tác", f"{sentence(name)} Bạn muốn xem kỹ hơn ở góc nào?\n{cta}"),
    ]
    # Never introduce a claim or a new attribute when a source line needs editing.
    result = []
    for label, body in ideas:
        try:
            result.append(dict(label=label, caption=text_fields(body, "")["caption"]))
        except ValueError:
            continue
    if not result:
        result = [dict(label="Gợi ý", caption="Cùng xem kỹ từng góc nhé. Chạm giỏ hàng để xem thêm chi tiết.")]
    ascii_name = unicodedata.normalize("NFD", name.lower().replace("đ", "d")).encode("ascii", "ignore").decode()
    words = re.findall("[a-z0-9]+", ascii_name)
    short = "".join(w.capitalize() for w in words)
    if len(short) > 24:
        short = "".join(w.capitalize() for w in words[:3])[:48]
    tags = ["TikTokShop", TAGS.get(category(name)[0], "GocMuaSam")]
    if short.isalnum() and any(c.isalpha() for c in short):
        tags.append(short)
    if variant == "D":
        tags.append("ASMR")
    try:
        hashtags = text_fields("Mẫu", " ".join(tags))["tags"]
    except ValueError:
        hashtags = "#TikTokShop"
    return result, hashtags


def extract_cover(path, at):
    """Return one source frame with no overlays, resizing or edits to the MP4."""
    try:
        image = ffmpeg("-threads", 2, "-ss", f"{at/1000:.3f}", "-i", path.resolve(),
                       "-map", "0:v:0", "-frames:v", 1, "-threads", 1, "-c:v", "mjpeg", "-q:v", 2,
                       "-f", "image2pipe", "pipe:1", timeout=40)
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        raise ValueError("Chưa đọc được ảnh bìa. Kiểm tra MP4 và FFmpeg.") from exc
    require(image.startswith(b"\xff\xd8") and image.endswith(b"\xff\xd9"),
            "Chưa đọc được khung hình. Hãy chọn mốc sớm hơn.")
    return image


def cover_limit(video):
    return max(0, int(video["duration_sec"] * 1000) - 100)


def cover_time(video, value):
    require(type(value) is int and 0 <= value <= cover_limit(video), "Chọn ảnh bìa trong thời lượng video.")
    return value


def schedules(store, key, variant):
    return sorted((dict(id=r["id"], at=r["at"], title=r["title"], modified=r["modified"])
                   for r in store.read().values() if r["kind"] == "event" and not r["deleted"]
                   and r["status"] == "planned" and r["video"] == key and r["variant"] == variant),
                  key=lambda row: row["at"])


def selected_event(store, key, variant, draft):
    event = draft["event"]
    if not event:
        return None
    match = next((e for e in schedules(store, key, variant) if e["id"] == event), None)
    require(match and match["modified"] == draft["eventVersion"], MOVED)
    return match


class PostKits:
    """Views and saves run under StudioServer.lock. Encoding and file copies do not."""
    def __init__(self, store, reviews, lock):
        self.store, self.reviews, self.lock = store, reviews, lock
        self.root = store.root / "post-kits"
        self.encoder = BoundedSemaphore(1)
        self.exporter = BoundedSemaphore(1)

    def load(self, key):
        path = self.root / (key + ".json")
        require(not path.is_symlink(), "Kiểm tra tệp bộ đăng.")
        return json.loads(path.read_bytes()) if path.is_file() else {}

    def preferred(self):
        # Just a navigation hint. The live revision is always checked by view() before use.
        rows = sorted(self.store.read().values(), key=lambda r: r["modified"], reverse=True)
        for row in rows:
            if row["kind"] != "video" or row.get("deleted") or not VIDEO.fullmatch(row["id"]):
                continue
            key = row["id"]
            if (self.store.media / (key+".mp4")).is_file() and (self.reviews.load(key) or {}).get("decision") == "approved":
                return key
        return ""

    def view(self, key):
        video, _ = self.reviews.media(key)
        quality = self.reviews.view(key)
        report = quality["report"]
        common = dict(video=key, code=video["code"], name=self.store.name(video["code"]),
                      variant=quality["variant"], ending=quality["ending"])
        if not report or report["decision"] != "approved":
            reason = ("Video đang được kiểm tra." if quality["stage"] else
                      "Bộ ảnh hoặc video đã thay đổi. Quét lại trước khi duyệt." if quality["stale"] else
                      "Video đang được đánh dấu Cần sửa." if report and report["decision"] == "fix" else
                      "Hãy xem video và duyệt trong mục Kiểm tra AI trước khi chuẩn bị bài đăng.")
            return dict(**common, ready=False, reason=reason)
        ideas, tags = suggestions(self.store, video["code"], report["variant"])
        draft = self.load(key)
        events = schedules(self.store, key, report["variant"])
        # Prefer a later product view, avoiding flagged times and the static photo ending.
        frames = [min(cover_limit(video), round(t*1000)) for t in report["times"]]
        flags = [issue for check in report["checks"] for issue in check["issues"]]
        def rank(t):
            hits = sum(i["at"]-.25 <= t/1000 <= (i["until"] or i["at"])+.25 for i in flags)
            return hits, abs(t - report["seconds"]*650)
        default = min(frames, key=rank)
        current = bool(draft and draft["token"] == report["token"])
        selected = None
        if current:
            selected = next((e for e in events if e["id"] == draft["event"]), None)
            current = not draft["event"] or bool(selected and selected["modified"] == draft["eventVersion"])
        elif not draft and len(events) == 1:
            selected = events[0]
        same = draft if draft.get("variant") == report["variant"] else {}
        return dict(**common, ready=True, token=report["token"], version=draft.get("version", ""),
                    saved=current, stale=bool(draft and not current), flags=report["flags"],
                    ideas=ideas, suggestedTags=tags, times=frames, maxMs=cover_limit(video),
                    coverMs=same.get("coverMs", default), caption=same.get("caption", ideas[0]["caption"]),
                    tags=same.get("tags", tags), events=events, event=selected["id"] if selected else "")

    def approved(self, key, token):
        report = self.reviews.view(key)["report"]
        require(report and report["decision"] == "approved" and report["token"] == token, CHANGED)
        return report

    def command(self, data):
        key = data["video"]
        video, _ = self.reviews.media(key)
        report = self.approved(key, data["token"])
        require(self.load(key).get("version", "") == data["version"], UPDATED)
        body = text_fields(data["caption"], data["tags"])
        if data["op"] == "copy":
            return body
        require(data["op"] == "save", "Thao tác bộ đăng không hợp lệ.")
        require(isinstance(data["event"], str), "Chọn lịch đăng hợp lệ.")
        event = selected_event(self.store, key, report["variant"], data)
        draft = dict(variant=report["variant"], token=report["token"], version=uuid4().hex,
                     coverMs=cover_time(video, data["coverMs"]), caption=body["caption"], tags=body["tags"],
                     event=event["id"] if event else "", eventVersion=event["modified"] if event else "",
                     modified=now())
        self.root.mkdir(parents=True, exist_ok=True)
        atomic_write(self.root / (key+".json"), json.dumps(draft, ensure_ascii=False).encode("utf8"))
        return dict(**body, version=draft["version"])

    def cover(self, key, token, at):
        with self.lock:
            video, path = self.reviews.media(key)
            self.approved(key, token)
            cover_time(video, at)
        with self.encoder:
            image = extract_cover(path, at)
        with self.lock:
            self.approved(key, token)
        return image

    def snapshot(self, key, version):
        video, path = self.reviews.media(key)
        require(video["code"] in self.store.codes and re.fullmatch(r"[SP]\d+", video["code"]),
                "Mã sản phẩm không hợp lệ.")
        draft = self.load(key)
        require(draft and draft["version"] == version, UPDATED)
        report = self.approved(key, draft["token"])
        require(draft["variant"] == report["variant"], CHANGED)
        event = selected_event(self.store, key, report["variant"], draft)
        return video, path, draft, event

    def export(self, key, version, output):
        require(self.exporter.acquire(blocking=False), "Đang đóng gói video khác. Hãy thử lại sau.")
        try:
            with self.lock:
                snapshot = self.snapshot(key, version)
            video, path, draft, event = snapshot
            text = text_fields(draft["caption"], draft["tags"])["text"]
            at = cover_time(video, draft["coverMs"])
            stem = f"{video['code']}-{draft['variant']}"
            guide = [f"Bộ đăng TikTok · {stem}", f"Ảnh bìa lấy ở giây {at/1000:.2f}.",
                     "1. Xem lại MP4 và nội dung trong caption.txt.",
                     "2. Chọn ảnh bìa và gắn đúng sản phẩm trong giỏ hàng.",
                     "3. Bật “Nội dung do AI tạo” khi đăng video AI.",
                     "4. Sau khi tự đăng, cập nhật liên kết trong Lịch đăng để theo dõi hiệu quả 48 giờ."]
            with self.encoder:
                image = extract_cover(path, at)
            with ZipFile(output, "w", compression=ZIP_STORED) as bundle:
                # Hash exactly the bytes being handed off, without buffering the MP4 in memory.
                fingerprint = hashlib.sha256()
                with path.open("rb") as source, bundle.open(stem+".mp4", "w") as dest:
                    while chunk := source.read(1024*1024):
                        fingerprint.update(chunk)
                        dest.write(chunk)
                require(fingerprint.hexdigest() == key, "Tệp video đã bị thay đổi trên máy.")
                bundle.writestr("anh-bia.jpg", image)
                bundle.writestr("caption.txt", (text+"\n").encode("utf8"))
                if event:
                    # Deliberately omit internal notes, titles, financial data and individual review details.
                    entry = dict(status="planned", title="Bài TikTok "+draft["variant"], note="",
                                 id=event["id"], code=video["code"], at=event["at"])
                    bundle.writestr("lich-dang.ics", calendar_bytes([entry]))
                    guide.append("Giờ Việt Nam đã chọn · " + event["at"].replace("T", " "))
                bundle.writestr("huong-dan.txt", ("\n".join(guide)+"\n").encode("utf8"))
            with self.lock:
                require(snapshot == self.snapshot(key, version), CHANGED)
            return f"{stem}-Bo-dang.zip"
        finally:
            self.exporter.release()
