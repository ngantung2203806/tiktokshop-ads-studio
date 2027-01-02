"""Install the pinned OpenCV Zoo YuNet detector. No download during analysis."""
from pathlib import Path
import shutil
from urllib.request import urlopen
from uuid import uuid4

from setup_product_vision import verified

ROOT = Path(__file__).resolve().parents[1] / "tools" / "video-quality"
REVISION = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
MODEL = "face_detection_yunet_2023mar.onnx"
SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
URL = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{REVISION}/models/face_detection_yunet/{MODEL}"


def install(root=ROOT):
    root.mkdir(parents=True, exist_ok=True)
    target = root / MODEL
    if not verified(target, SHA256):
        part = root / (uuid4().hex + ".partial")
        try:
            with urlopen(URL, timeout=90) as response, part.open("xb") as out:
                shutil.copyfileobj(response, out)
            if not verified(part, SHA256):
                raise ValueError("Tệp YuNet tải về không đúng phiên bản.")
            part.replace(target)
        finally:
            part.unlink(missing_ok=True)
    print("Đã kiểm tra mô hình YuNet.")


if __name__ == "__main__":
    install()
