"""Conservative restoration of the small stationary white sparkle on 360x640 Flow clips."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from flow_finish import ffmpeg
from flow_ai import check_rate
from flow_plan import require

W, H = 360, 640
X, Y, SIZE = 280, 560, 40
FRAME = W * H * 3 // 2


def estimate(samples):
    """Estimate an alpha map only for a persistent four-point shape on a dark surface.

    A bright background cannot reliably distinguish the overlay from a white
    garment. False negatives are preferable to altering a real product.
    """
    if len(samples) < 24:
        return None
    yy, xx = np.abs(np.indices((SIZE, SIZE)) - 19.5)
    core = (np.hypot(14 - xx, 14 - yy) >= 14.6) & (np.maximum(xx, yy) < 12)
    outside = (np.maximum(xx, yy) > 13)
    footprint = (np.hypot(14 - xx, 14 - yy) >= 12.9) & (np.maximum(xx, yy) < 12)
    floor = np.percentile(samples, 12, axis=0)
    background = np.median(floor[outside])
    if background > 95 or np.std(floor[outside]) > 12:
        return None
    alpha = (floor - background) / (235.0 - background)
    # A solid diamond, cross, text or a flickering mark must not be repaired.
    if (not .265 <= np.median(alpha[core]) <= .335 or np.std(alpha[core]) > .05
            or (alpha[~footprint] > .12).mean() > .01
            or not 165 <= np.count_nonzero(alpha > .14) <= 230
            or np.mean(np.abs(alpha[footprint] - np.rot90(alpha)[footprint])) > .048):
        return None
    mask = np.where(footprint & (alpha >= .02), np.minimum(alpha, .30), 0)
    mask[mask > .282] = .30
    # Never subtract the mark from frames in which it disappeared or moved.
    low = np.percentile(samples[:, core], 10, axis=1)
    contrast = np.median(samples[:, core], axis=1) - np.median(samples[:, outside], axis=1)
    if low.min() < 73 or np.percentile(contrast, 5) < 20:
        return None
    return mask.astype(np.float32)


def restore_frame(frame, alpha, chroma):
    """Modify only the measured footprint. Both luma and chroma use video range."""
    patch = frame[:W*H].reshape(H, W)[Y:Y+SIZE, X:X+SIZE]
    fixed = np.rint((patch - 235 * alpha) / (1 - alpha))
    patch[:] = np.where(alpha > 0, fixed.clip(16, 235), patch)
    for plane in np.split(frame[W*H:], 2):
        uv = plane.reshape(H//2, W//2)[Y//2:(Y+SIZE)//2, X//2:(X+SIZE)//2]
        restored = np.rint((uv - 128 * chroma) / (1 - chroma))
        uv[:] = np.where(chroma > 0, restored.clip(16, 240), uv)


def restore(source: Path, info, target: Path):
    """Write a temporary lossless intermediate. Return False on an uncertain match."""
    if (info["width"], info["height"]) != (W, H) or not 9.5 <= info["duration_sec"] <= 10.5:
        return False
    if not 1 <= info["fps"] <= 60:
        return False
    try:
        check_rate(source, info)
    except ValueError:
        # Rebuilding a variable-rate source at a constant fps could change sync.
        return False
    frames = ffmpeg("-i", source, "-map", "0:v:0", "-vf", f"crop={SIZE}:{SIZE}:{X}:{Y}",
                    "-vsync", "0", "-frames:v", "631", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-",
                    timeout=60)
    frames = np.frombuffer(frames, np.uint8).reshape(-1, SIZE*SIZE*3//2)
    if len(frames) > 630 or len(frames) != int(info["frames"] or 0):
        return False
    alpha = estimate(frames[:, :SIZE*SIZE].reshape(-1, SIZE, SIZE))
    if alpha is None:
        return False
    uv = alpha.reshape(SIZE//2, 2, SIZE//2, 2).mean(axis=(1, 3))
    # Use a bounded temporary stream. No Python array containing an entire video.
    raw = target.with_suffix(".yuv")
    ffmpeg("-n", "-i", source, "-map", "0:v:0", "-vsync", "0", "-pix_fmt", "yuv420p",
           "-frames:v", str(len(frames)), "-f", "rawvideo", raw, timeout=90)
    require(raw.stat().st_size == len(frames)*FRAME, "Thiếu khung hình khi xử lý dấu sao.")
    with raw.open("r+b") as stream:
        for _ in frames:
            data = bytearray(stream.read(FRAME))
            restore_frame(np.frombuffer(data, np.uint8), alpha, uv)
            stream.seek(-FRAME, 1)
            stream.write(data)
    ffmpeg("-n", "-f", "rawvideo", "-s", "360x640", "-pix_fmt", "yuv420p",
           "-r", info["fps_ratio"], "-i", raw, "-i", source, "-map", "0:v:0", "-map", "1:a:0?",
           "-c:v", "ffv1", "-level", "3", "-c:a", "copy", target, timeout=120)
    return True
