#!/usr/bin/env python3
"""Local finishing for vertical Flow downloads. Run without arguments to open the editor."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ingest_raw_assets import probe_video

# Spatial and temporal luma/chroma denoising, then luma-only sharpening after resize.
# Fabric skips the denoiser to preserve weave. Never sharpen the color channels.
PRESETS = {
    "balanced": ("1.0:0.8:1.4:1.1", 0.38),
    "fabric": (None, 0.46),
    "soft": ("2.0:1.6:2.5:2.0", 0.18),
}
SIZES = {720: (720, 1280), 1080: (1080, 1920)}


def inspect(path: Path) -> dict:
    if not path.is_file():
        raise ValueError(f"Không tìm thấy {path}")
    info = probe_video(path.resolve())
    if "error" in info:
        raise ValueError(info["error"])
    if int(info["rotation"]) % 360 or info["sar"] not in ("1:1", "N/A", "0:1"):
        raise ValueError("Cần video không xoay, điểm ảnh vuông.")
    if (info["height"] <= 0 or abs(info["width"] / info["height"] - 9/16) > .01
            or info["duration_sec"] <= 0 or info["fps"] <= 0):
        raise ValueError("Cần video dọc 9:16 có thời lượng và tốc độ khung hình hợp lệ.")
    return info


def source_filters(info: dict, preset: str, logo=None) -> list[str]:
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError("Chọn balanced, fabric hoặc soft.")
    chain = []
    if logo is not None:
        if (not isinstance(logo, (tuple, list)) or len(logo) != 4
                or any(type(n) is not int for n in logo)):
            raise ValueError("Vùng logo cần 4 số nguyên x y rộng cao.")
        x, y, w, h = logo
        # FFmpeg delogo samples a border outside the selected area, before any resize.
        if min(x, y, info["width"] - x - w, info["height"] - y - h) < 2 or min(w, h) < 4:
            raise ValueError("Vùng logo cần tối thiểu 4×4 px và cách mép khung gốc ít nhất 2 px.")
        chain.append(f"delogo=x={x}:y={y}:w={w}:h={h}")
    denoise, _ = PRESETS[preset]
    if denoise:
        chain.append(f"hqdn3d={denoise}")
    return chain


def filters(info: dict, width: int, height: int, preset: str, logo=None) -> list[str]:
    if (width, height) not in SIZES.values():
        raise ValueError("Chọn đầu ra 720×1280 hoặc 1080×1920.")
    chain = source_filters(info, preset, logo)
    amount = PRESETS[preset][1]
    chain.extend([f"scale={width}:{height}:flags=lanczos+accurate_rnd", "setsar=1",
                  f"unsharp=5:5:{amount}:5:5:0", "format=yuv420p"])
    return chain


def ffmpeg(*args, timeout=None) -> bytes:
    proc = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror",
                           *map(str, args)], capture_output=True, timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf-8", errors="replace")[-1400:] or "Lỗi FFmpeg.")
    return proc.stdout


def preview(src, info, preset, size, logo, at, view_width=360, *, engine="ffmpeg") -> bytes:
    """Return the same frame, original on the left, filtered on the right, as a PNG."""
    if not 0 <= at < info["duration_sec"]:
        raise ValueError("Thời điểm xem trước nằm ngoài clip.")
    if engine == "ai":
        from flow_ai import ai_preview
        return ai_preview(src, info, source_filters(info, preset, logo), SIZES[size],
                          PRESETS[preset][1], at, view_width)
    if engine != "ffmpeg":
        raise ValueError("Chọn ai hoặc ffmpeg.")
    view_height = view_width * 16 // 9
    screen = f"scale={view_width}:{view_height}:flags=bicubic,setsar=1"
    effects = ",".join(filters(info, *SIZES[size], preset, logo))
    graph = (f"[0:v:0]split[a][b];[a]{screen}[left];"
             f"[b]{effects},{screen}[right];[left][right]hstack")
    data = ffmpeg("-ss", f"{at:.4f}", "-i", src.resolve(), "-filter_complex", graph,
                  "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "pipe:1", timeout=30)
    if not data.startswith(b"\x89PNG"):
        raise ValueError("Không đọc được khung hình. Hãy chọn thời điểm sớm hơn.")
    return data


def render(src: Path, dest: Path, preset="balanced", size=1080, logo=None, *,
           engine="ffmpeg", progress=None, cancel=None):
    """Encode once and publish only a verified, complete file. Never replace a user's file."""
    src = src.resolve()
    info = inspect(src)
    if dest.suffix.lower() != ".mp4":
        raise ValueError("Tệp xuất cần có đuôi .mp4.")
    if dest.is_symlink() or dest.exists() or dest.resolve() == src:
        raise FileExistsError(f"Hãy chọn tên mới. Đã có tệp {dest.name}.")
    dest = dest.resolve()
    w, h = SIZES[size]
    chain = ",".join(filters(info, w, h, preset, logo))
    audio = ["-c:a", "copy"] if info["audio_codec"] == "aac" else ["-c:a", "aac", "-b:a", "192k"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".flow-") as folder:
        temp = Path(folder) / "out.mp4"
        encoding = ["-c:v", "libx264", "-crf", "17", "-preset", "medium", "-vsync", "0",
                    *audio, "-movflags", "+faststart", temp]
        if engine == "ai":
            from flow_ai import encode
            encode(src, info, source_filters(info, preset, logo), (w, h),
                   PRESETS[preset][1], encoding, progress, cancel)
        elif engine == "ffmpeg":
            ffmpeg("-n", "-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", chain, *encoding)
        else:
            raise ValueError("Chọn ai hoặc ffmpeg.")
        if cancel and cancel.is_set():
            raise InterruptedError("Đã dừng trước khi lưu.")
        result = inspect(temp)
        if ((result["width"], result["height"]) != (w, h)
                or result["has_audio"] != info["has_audio"]
                or abs(info["duration_sec"] - result["duration_sec"]) > max(.1, 1/info["fps"])
                or abs(info["fps"] - result["fps"]) > .1
                or (info["frames"] and result["frames"] and info["frames"] != result["frames"])):
            raise ValueError("Kết quả sai kích thước, thời lượng, số khung hình hoặc âm thanh.")
        if os.name == "nt":
            # Moving out of a private temporary directory on Windows preserves its
            # restricted ACL. Stage a new file next to the destination to inherit
            # the export folder's permissions. Windows rename refuses overwrites.
            stage = dest.parent / (temp.parent.name + ".partial")
            writer = stage.open("xb")
            try:
                with writer, temp.open("rb") as reader:
                    shutil.copyfileobj(reader, writer)
                stage.rename(dest)
            except BaseException:
                stage.unlink(missing_ok=True)
                raise
        else:
            try:
                os.link(temp, dest)
            except FileExistsError:
                raise
            except OSError:  # e.g. an external FAT volume without hard links
                with temp.open("rb") as reader, dest.open("xb") as writer:
                    try:
                        shutil.copyfileobj(reader, writer)
                        writer.flush()
                    except OSError:
                        dest.unlink()
                        raise
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Hậu kỳ video Flow trên máy. Bỏ trống để mở giao diện.")
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("--gui", action="store_true", help="Chọn vùng logo bằng chuột.")
    parser.add_argument("--preset", choices=PRESETS, default="balanced")
    parser.add_argument("--size", type=int, choices=SIZES, default=1080)
    parser.add_argument("--engine", choices=("ffmpeg", "ai"), default="ffmpeg")
    parser.add_argument("--logo", type=int, nargs=4, metavar=("X", "Y", "W", "H"))
    parser.add_argument("--preview", type=float, metavar="SECONDS", help="Chỉ lưu ảnh so sánh PNG.")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    src = args.source
    try:
        for binary in ("ffprobe", "ffmpeg"):
            if not shutil.which(binary):
                raise ValueError(f"Không tìm thấy {binary} trong PATH.")
        if args.gui or src is None:
            if args.out or args.logo or args.preview is not None:
                parser.error("Cần tệp nguồn và chế độ dòng lệnh cho --out, --logo hoặc --preview.")
            if args.engine == "ai":
                from flow_studio import start
                start(src, args.preset, args.size, "ai")
            else:
                from flow_editor import start
                start(src, args.preset, args.size)
            return 0
        if args.preview is not None:
            dest = args.out or src.with_suffix(".compare.png")
            if dest.suffix.lower() != ".png":
                raise ValueError("Ảnh so sánh cần đuôi .png.")
            data = preview(src, inspect(src), args.preset, args.size, args.logo, args.preview, engine=args.engine)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write(data)
        else:
            tag = ".ai" if args.engine == "ai" else ""
            dest = args.out or src.with_suffix(f"{tag}.{args.preset}.{args.size}p.mp4")
            render(src, dest, args.preset, args.size, args.logo, engine=args.engine, progress=print)
        print(f"Đã lưu {dest.resolve()}")
        print("Khi đăng, nhớ khai báo nội dung do AI tạo.")
        return 0
    except (ValueError, OSError, ImportError, subprocess.SubprocessError) as error:
        print(f"[Flow] {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
