"""Install pinned Cake Vietnamese Piper weights locally. No runtime model downloads."""
from pathlib import Path
import tempfile

from setup_product_vision import verified
from setup_scriptwriter import download

ROOT = Path(__file__).resolve().parents[1] / "tools" / "voice-vi"
MODEL = "vi_VN-csa-voice-piper-v3-medium.onnx"
REVISION = "8ea50134bea762f6a1faac671e1a33c41871289c"
URL = f"https://huggingface.co/CakeByVPBank/piper-pgl-v4-vi_VN-version39_epoch39/resolve/{REVISION}/"
FILES = {
    MODEL: "99424831c88afec929eba3aef83a1b3d92f261b0bdc771bc2458f7f1ba63b6d2",
    MODEL + ".json": "919c6f45f16e6549e5f72ae4961bf191abbb661830574e7786ab13da496a408e",
}


def install(root=ROOT):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        for name, expected in FILES.items():
            if not verified(root / name, expected):
                print(f"Đang tải {name}…", flush=True)
                download(URL + name, expected, Path(temp) / name)
        for file in Path(temp).iterdir():
            file.replace(root / file.name)
    print("Đã kiểm tra bộ 5 giọng đọc tiếng Việt.")


if __name__ == "__main__":
    install()
