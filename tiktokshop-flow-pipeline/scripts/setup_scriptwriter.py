"""Install the pinned Windows build of llama.cpp and a local Vietnamese copywriting model."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "tools" / "scriptwriter"
MODEL = "Qwen3-1.7B-Q4_K_M.gguf"
WEIGHTS = ("https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/"
           "d7f544eead698dbd1f15126ef60b45a1e1933222/" + MODEL)
MODEL_DIGEST = "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"
ARCHIVE = "https://github.com/ggml-org/llama.cpp/releases/download/b8500/llama-b8500-bin-win-vulkan-x64.zip"
ARCHIVE_DIGEST = "7504827944922c8cb417e7413e8b9dc83780956e002b995632148e2467645229"
EXE = "llama-completion.exe"


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def download(url, expected, path):
    h = hashlib.sha256()
    next_report = 50 * 1024**2
    with urlopen(url, timeout=150) as stream, path.open("xb") as dest:
        while block := stream.read(1024 * 1024):
            h.update(block)
            dest.write(block)
            if dest.tell() >= next_report:
                print(f"Đã tải {dest.tell() // 1024**2} MiB…", flush=True)
                next_report += 50 * 1024**2
    if h.hexdigest() != expected:
        raise ValueError("Tệp tải về không đúng bản đã kiểm tra. Đã hủy cài đặt.")


def install(root=ROOT):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as folder:
        tmp = Path(folder)
        if (root / MODEL).is_symlink() or not (root / MODEL).is_file() or digest(root / MODEL) != MODEL_DIGEST:
            print("Đang tải Qwen3 1.7B…", flush=True)
            download(WEIGHTS, MODEL_DIGEST, tmp / MODEL)
            (tmp / MODEL).replace(root / MODEL)
        print("Đang cài llama.cpp cho Windows x64…", flush=True)
        download(ARCHIVE, ARCHIVE_DIGEST, tmp / "runtime.zip")
        with ZipFile(tmp / "runtime.zip") as bundle:
            for member in bundle.namelist():
                name = Path(member).name
                if name == EXE or name.endswith(".dll") or name.startswith("LICENSE"):
                    with bundle.open(member) as source, (tmp / name).open("xb") as dest:
                        shutil.copyfileobj(source, dest)
                    (tmp / name).replace(root / name)
        if not (root / EXE).is_file():
            raise ValueError("Thiếu llama-completion.exe.")
    print("Đã cài bộ viết kịch bản trên máy.")


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Bộ cài này dành cho Windows x64.")
    install()
