"""Real-ESRGAN NCNN Vulkan for short, constant-frame-rate Flow videos."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
from fractions import Fraction

from flow_finish import ffmpeg

MODEL = "realesrgan-x4plus"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def executable():
    name = "realesrgan-ncnn-vulkan" + (".exe" if os.name == "nt" else "")
    bundled = Path(__file__).resolve().parents[1] / "tools" / "realesrgan" / name
    path = Path(os.environ.get("REALESRGAN_EXE") or
                (bundled if bundled.is_file() else shutil.which(name) or bundled)).resolve()
    if not path.is_file() or not all((path.parent / "models" / (MODEL + ext)).is_file()
                                     for ext in (".param", ".bin")):
        raise ValueError("Thiếu Real-ESRGAN hoặc models/realesrgan-x4plus. "
                         "Xem FLOW_STUDIO.md hoặc chọn FFmpeg.")
    return path


def check_rate(src, info):
    """A PNG sequence carries no timestamps. Refuse variable cadence instead of drifting."""
    fps = float(Fraction(info["fps_ratio"]))
    if fps <= 0 or abs(info["video_start"]) > .01 or (info["has_audio"] and abs(info["audio_start"]) > .04):
        raise ValueError("Clip có mốc thời gian lệch. Hãy chọn FFmpeg để giữ đồng bộ.")
    data = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(src)],
                          capture_output=True, check=True, creationflags=HIDDEN, timeout=120)
    stamps = [float(line.split(b",")[0]) for line in data.stdout.splitlines()
              if line and line[:1] in b"0123456789-"]
    if not stamps or any(abs(pts - i/fps) > max(.002, .05/fps) for i, pts in enumerate(stamps)):
        raise ValueError("Chế độ AI cần FPS cố định. Hãy chọn FFmpeg cho video có FPS thay đổi.")
    return len(stamps)


def stopped(cancel):
    if cancel and cancel.is_set():
        raise InterruptedError("Đã dừng phiên AI.")


def upscale(folder, inputs, outputs, count, progress, cancel):
    tool = executable()
    cmd = [str(tool), "-i", str(inputs), "-o", str(outputs), "-n", MODEL,
           "-s", "4", "-t", "192", "-j", "1:1:1", "-f", "png"]
    # A local log avoids blocking on a full stderr pipe during long batches.
    with (folder / "inference.log").open("w+b") as log:
        with subprocess.Popen(cmd, cwd=tool.parent, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=HIDDEN) as proc:
            previous, last_update = -1, time.monotonic()
            try:
                while proc.poll() is None:
                    stopped(cancel)
                    done = sum(1 for _ in outputs.glob("*.png"))
                    if done != previous:
                        previous, last_update = done, time.monotonic()
                        if progress:
                            progress(f"Real-ESRGAN  ·  {done}/{count} khung hình khác nhau")
                    if time.monotonic() - last_update > 180:
                        raise ValueError("GPU không trả khung hình mới trong 3 phút.")
                    time.sleep(.25)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            if proc.returncode or len(list(outputs.glob("*.png"))) != count:
                log.seek(max(0, log.tell() - 500))
                raise ValueError("Real-ESRGAN không tạo đủ ảnh. Kiểm tra Vulkan và bộ nhớ GPU.\n"
                                 + log.read().decode("utf-8", "replace"))


def prepare(folder, src, info, chain, at=None, progress=None, cancel=None):
    executable()
    stopped(cancel)
    width, height = info["width"], info["height"]
    count = 1 if at is not None else check_rate(src, info)
    # Include space for input PNGs, 4x RGB, and the encoded file.
    free = shutil.disk_usage(folder).free
    need = width * height * count * 56 + 64 * 1024**2
    if need > free:
        raise ValueError(f"AI cần khoảng {need / 1024**3:.1f} GB trống. Có thể dùng FFmpeg.")
    original, unique, outputs, ordered = [folder / s for s in ("raw", "unique", "ai", "frames")]
    for path in (original, unique, outputs, ordered):
        path.mkdir()
    seek = ["-ss", f"{at:.5f}"] if at is not None else []
    limit = ["-frames:v", "1"] if at is not None else []
    ffmpeg("-n", *seek, "-i", src, "-map", "0:v:0", "-vf", ",".join(chain) or "null",
           "-vsync", "0", *limit, "-pix_fmt", "rgb24", original / "%08d.png")
    frames = sorted(original.glob("*.png"))
    if len(frames) != count:
        raise ValueError(f"Chờ {count} khung hình nhưng chỉ đọc được {len(frames)}.")
    # Reuse only pixel-identical decoded frames. Keep one output for every original timestamp.
    seen, sequence = {}, []
    for frame in frames:
        stopped(cancel)
        digest = hashlib.sha256(frame.read_bytes()).digest()
        if digest not in seen:
            seen[digest] = frame.name
            frame.rename(unique / frame.name)
        sequence.append(seen[digest])
    upscale(folder, unique, outputs, len(seen), progress, cancel)
    for index, name in enumerate(sequence, 1):
        stopped(cancel)
        result = outputs / name
        with result.open("rb") as handle:
            header = handle.read(24)
        if (len(header) != 24 or not header.startswith(b"\x89PNG\r\n\x1a\n")
                or struct.unpack(">II", header[16:]) != (width * 4, height * 4)):
            raise ValueError(f"Khung hình AI không đúng kích thước x4 tại {index}.")
        dest = ordered / f"{index:08d}.png"
        try:
            os.link(result, dest)
        except OSError:
            shutil.copyfile(result, dest)
    return ordered


def blend(size, source, chain, amount):
    """Mix back source detail so a GAN never wholly replaces the actual fabric."""
    resize = f"scale={size[0]}:{size[1]}:flags=lanczos+accurate_rnd,setsar=1,format=yuv444p"
    return (f"[0:v]{resize}[enhanced];{source}{','.join(chain) or 'null'},{resize}[base];"
            "[enhanced][base]blend=all_mode=normal:all_opacity=0.55:shortest=1,"
            f"unsharp=5:5:{amount}:5:5:0,format=yuv420p")


def encode(src, info, chain, size, amount, encoding, progress, cancel):
    folder = encoding[-1].parent
    frames = prepare(folder, src, info, chain, progress=progress, cancel=cancel)
    stopped(cancel)
    if progress:
        progress("Đang ghép hình AI với âm thanh gốc…")
    graph = blend(size, "[1:v:0]", chain, amount) + "[out]"
    ffmpeg("-n", "-framerate", info["fps_ratio"], "-i", frames / "%08d.png",
           "-i", src, "-filter_complex", graph, "-map", "[out]", "-map", "1:a:0?", *encoding)


def ai_preview(src, info, chain, size, amount, at, view_width):
    with tempfile.TemporaryDirectory(prefix="flow-preview-") as tmp:
        frames = prepare(Path(tmp), src.resolve(), info, chain, at)
        display = f"scale={view_width}:{view_width*16//9}:flags=bicubic,setsar=1"
        graph = ("[1:v:0]split[original][input];" + blend(size, "[input]", chain, amount)
                 + f",{display}[right];[original]{display}[left];[left][right]hstack")
        return ffmpeg("-i", frames / "00000001.png", "-ss", f"{at:.5f}", "-i", src.resolve(),
                      "-filter_complex", graph, "-frames:v", "1", "-c:v", "png",
                      "-f", "image2pipe", "pipe:1", timeout=30)
