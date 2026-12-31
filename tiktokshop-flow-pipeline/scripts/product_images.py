"""Local-only product photos. Template images and character references stay read-only."""
from __future__ import annotations

from functools import lru_cache
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from uuid import uuid4

from flow_plan import classify_asset, load_json, product_tasks, require, sha256_file, sources

MAX_BYTES = 12 * 1024**2
MAX_PIXELS = 24_000_000
FILE_KEY = re.compile(r"[SP]\d+-[0-9a-f]{16}\.(?:jpg|png)")


def clean_photo(raw):
    """Decode pixels, correct camera orientation and drop EXIF, GPS and other metadata."""
    from PIL import Image, ImageOps
    require(0 < len(raw) <= MAX_BYTES, "Mỗi ảnh cần có dữ liệu và không quá 12 MB.")
    try:
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as image:
            require(image.width * image.height <= MAX_PIXELS and max(image.size) <= 12000,
                    "Ảnh quá lớn. Chọn ảnh tối đa 24 megapixel và 12.000 px mỗi cạnh.")
            require(not getattr(image, "is_animated", False), "Chọn ảnh tĩnh thay cho ảnh động.")
            alpha = "A" in image.getbands() or "transparency" in image.info
            pixels = ImageOps.exif_transpose(image).convert("RGBA" if alpha else "RGB")
            pixels.info.clear()
            buf = BytesIO()
            ext = "png" if alpha or image.format == "PNG" else "jpg"
            if ext == "png":
                pixels.save(buf, "PNG")
            else:
                pixels.save(buf, "JPEG", quality=95, subsampling=0)
    except (OSError, SyntaxError, EOFError, Image.DecompressionBombError) as err:
        raise ValueError("Không đọc được ảnh. Chọn tệp JPG, PNG hoặc WebP hợp lệ.") from err
    require(buf.tell() <= MAX_BYTES, "Ảnh sau xử lý vượt 12 MB. Hãy giảm kích thước ảnh.")
    return buf.getvalue(), ext, pixels.size


@lru_cache(maxsize=16)
def originals(code):
    tasks, _ = product_tasks(code, "ALL", "360p")
    return {Path(ref["path"]).name: Path(ref["path"]) for t in tasks for ref in t["inputs"]}


@lru_cache(maxsize=96)
def thumbnail(path, modified):
    from PIL import Image, ImageOps
    with Image.open(path) as source:
        source.thumbnail((560, 560))
        image = ImageOps.exif_transpose(source).convert("RGBA")
        white = Image.new("RGB", image.size, "white")
        white.paste(image, mask=image.getchannel("A"))
        out = BytesIO()
        white.save(out, "JPEG", quality=88)
        return out.getvalue()


def model(name):
    return name.upper().startswith("MODEL_")


def atomic_write(path, data):
    temp = path.with_name(uuid4().hex + ".partial")
    try:
        temp.write_bytes(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


class ProductImages:
    """One private catalog per SKU. The dashboard serializes changes under its store lock."""
    def __init__(self, root, codes):
        self.root = Path(root) / "product-images"
        self.codes = codes

    def folder(self, code):
        require(code in self.codes, "Chọn mã sản phẩm trong danh mục.")
        return self.root / code

    def read(self, code):
        path = self.folder(code) / "catalog.json"
        return load_json(path) if path.is_file() else {"photos": {}, "sets": {}}

    def write(self, code, data):
        folder = self.folder(code)
        folder.mkdir(parents=True, exist_ok=True)
        atomic_write(folder / "catalog.json", json.dumps(data, ensure_ascii=False).encode())

    def add(self, code, filename, raw):
        folder = self.folder(code)
        label = re.split(r"[/\\]", filename)[-1]
        require(classify_asset(label) != "QC", "Hãy chọn ảnh sản phẩm sạch thay cho poster QC.")
        label = re.sub(r"[\x00-\x1f\u202a-\u202e\u2066-\u2069]", "", label).strip()[:120]
        content, ext, (width, height) = clean_photo(raw)
        digest = hashlib.sha256(content).hexdigest()
        key = f"{code}-{digest[:16]}.{ext}"
        data = self.read(code)
        photos = data["photos"]
        duplicate = key in photos
        if duplicate:
            require(photos[key]["digest"] == digest, "Trùng mã tệp.")
        folder.mkdir(parents=True, exist_ok=True)
        atomic_write(folder / key, content)
        if not duplicate:
            photos[key] = dict(label=label or key, width=width, height=height, digest=digest)
            self.write(code, data)
        return {"key": key, "duplicate": duplicate}

    def path(self, code, key, data):
        require(isinstance(key, str) and FILE_KEY.fullmatch(key) and key in data["photos"],
                "Ảnh không thuộc sản phẩm này. Hãy tải lại trang.")
        file = self.folder(code) / key
        require(file.is_file() and not file.is_symlink() and sha256_file(file) == data["photos"][key]["digest"],
                "Ảnh đã thay đổi trên máy. Hãy thêm lại ảnh hoặc dùng ảnh gốc.")
        return file

    def preview(self, code, name, ready):
        data = self.read(code)
        if name in data["photos"]:
            path = self.path(code, name, data)
        else:
            require(ready and name in originals(code), "Không tìm thấy ảnh tham chiếu.")
            path = originals(code)[name]
        return thumbnail(path, path.stat().st_mtime_ns)

    def remove(self, code, key):
        data = self.read(code)
        require(isinstance(key, str) and FILE_KEY.fullmatch(key) and key in data["photos"],
                "Không tìm thấy ảnh trong kho.")
        require(key not in data.get("originals", []), "Ảnh gốc được giữ để khôi phục bộ ảnh ban đầu.")
        require(all(key not in group.values() for group in data["sets"].values()),
                "Ảnh đang dùng trong kịch bản. Hãy bỏ chọn ảnh và lưu trước khi xóa.")
        del data["photos"][key]
        self.write(code, data)
        (self.folder(code) / key).unlink(missing_ok=True)
        thumbnail.cache_clear()
        return {"ok": True}

    def view(self, code, variant, task):
        data = self.read(code)
        group = data["sets"].get(variant, {})
        slots = []
        if task:
            for i, ref in enumerate(task["inputs"]):
                base = Path(ref["path"]).name
                slots.append(dict(base=base, model=model(base), selected=group.get(base, ""),
                                  ending=i == task["outro"]["image_index"]))
        photos = [dict(key=key, label=item["label"], width=item["width"], height=item["height"],
                       original=key in data.get("originals", []),
                       used=sorted(v for v, group in data["sets"].items() if key in group.values()))
                  for key, item in reversed(data["photos"].items())]
        return dict(code=code, variant=variant, slots=slots, photos=photos, custom="originals" in data)

    def assign(self, code, variant, task, choices, previous):
        data = self.read(code)
        bases = [Path(r["path"]).name for r in task["inputs"] if not model(Path(r["path"]).name)]
        require(isinstance(choices, dict) and set(choices) <= set(bases), "Chỉ thay ảnh sản phẩm đúng vị trí.")
        require(previous == data["sets"].get(variant, {}), "Bộ ảnh đã thay đổi. Hãy tải lại trang.")
        if choices:
            data["sets"][variant] = choices
        else:
            data["sets"].pop(variant, None)
        self.apply(code, [task], data)
        self.write(code, data)
        return {"ok": True}

    def apply(self, code, tasks, data=None):
        if data is None:
            data = self.read(code)
        for task in tasks:
            if task["mode"] != "Ingredients":
                continue
            group = data["sets"].get(task["id"][-1])
            if not group:
                continue
            paths = [Path(r["path"]) for r in task["inputs"]]
            require(set(group) <= {p.name for p in paths if not model(p.name)},
                    "Mẫu đã thay đổi. Chọn lại ảnh sản phẩm.")
            task["inputs"] = sources([self.path(code, group.get(p.name, p.name), data)
                                      if p.name in group or "originals" in data else p for p in paths])
