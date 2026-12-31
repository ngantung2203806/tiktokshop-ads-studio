"""Install pinned CLIP ONNX files. The dashboard itself never contacts the model host."""
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4
import hashlib
import shutil

ROOT = Path(__file__).resolve().parents[1] / "tools" / "product-vision"
REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
URL = f"https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/{REVISION}/"
FILES = {
    "tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    "onnx/vision_model_quantized.onnx": "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    "onnx/text_model_quantized.onnx": "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
}


def verified(path, expected):
    if not path.is_file() or path.is_symlink():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def install(root=ROOT):
    root.mkdir(parents=True, exist_ok=True)
    for key, digest in FILES.items():
        target = root / Path(key).name
        if verified(target, digest):
            continue
        part = root / (uuid4().hex + ".partial")
        print(f"Đang tải {key}…", flush=True)
        try:
            with urlopen(URL + key, timeout=120) as response, part.open("xb") as out:
                shutil.copyfileobj(response, out, 1024**2)
            if not verified(part, digest):
                raise ValueError(f"Tệp tải về không khớp bản đã kiểm thử: {key}")
            part.replace(target)
        finally:
            part.unlink(missing_ok=True)
    print("Đã kiểm tra bộ mô hình CLIP ViT-B/32.")


if __name__ == "__main__":
    install()
