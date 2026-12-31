"""Install the official Windows x64 NCNN runtime locally, on explicit request only."""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

URL = ("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
       "realesrgan-ncnn-vulkan-20220424-windows.zip")
SHA256 = "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d"
FILES = ["realesrgan-ncnn-vulkan.exe", "vcomp140.dll", "vcomp140d.dll", "README_windows.md",
         "models/realesrgan-x4plus.bin", "models/realesrgan-x4plus.param"]


def install(target, archive=None):
    if target.exists():
        raise FileExistsError(f"Đã có {target}. Không ghi đè.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        tmp = Path(tmp)
        if not archive:
            archive = tmp / "release.zip"
            with urlopen(URL, timeout=120) as response, archive.open("xb") as dest:
                shutil.copyfileobj(response, dest)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
            raise ValueError("Tệp tải về không khớp SHA-256 của bản Windows đã kiểm thử.")
        with ZipFile(archive) as package:
            for file in FILES:
                out = tmp / "package" / file
                out.parent.mkdir(parents=True, exist_ok=True)
                with package.open(file) as source, out.open("xb") as dest:
                    shutil.copyfileobj(source, dest)
        # A Windows temp directory may have a private ACL. Create the installed files
        # under the project itself so they inherit the same access as the editor.
        target.mkdir()
        shutil.copytree(tmp / "package", target, dirs_exist_ok=True, copy_function=shutil.copyfile)
    print(f"Đã cài Real-ESRGAN tại {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cài Real-ESRGAN NCNN Vulkan, Windows x64.")
    parser.add_argument("--zip", type=Path, help="Dùng ZIP cục bộ thay cho tải về")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Dùng bản NCNN đúng hệ điều hành và đặt REALESRGAN_EXE theo FLOW_STUDIO.md.")
    install(Path(__file__).resolve().parents[1] / "tools" / "realesrgan", args.zip)
