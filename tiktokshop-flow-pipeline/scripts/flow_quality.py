"""Local sample-based diagnostics. Suggested logo coordinates are never an edit."""
from __future__ import annotations

import math
import numpy as np

from flow_finish import ffmpeg, inspect

WIDTH, HEIGHT = 360, 640


def sample(path, info):
    # Compare both videos at the same scale so that resizing alone cannot inflate scores.
    frames = int(info["frames"] or round(info["duration_sec"] * info["fps"]))
    indices = sorted({round(i * (frames-1) / 12) for i in range(13)})
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    vf = f"select={select},scale={WIDTH}:{HEIGHT}:flags=area,format=gray"
    raw = ffmpeg("-i", path.resolve(), "-map", "0:v:0", "-vf", vf, "-vsync", "0",
                 "-frames:v", "13", "-f", "rawvideo", "pipe:1", timeout=120)
    if not raw or len(raw) % (WIDTH * HEIGHT):
        raise ValueError("Không lấy được mẫu hình đầy đủ.")
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH)


def runs(mask, gap):
    active = np.flatnonzero(mask)
    if active.size:
        for group in np.split(active, np.flatnonzero(np.diff(active) > gap + 1) + 1):
            yield int(group[0]), int(group[-1]) + 1


def suggest(frames, info):
    """Look for stationary, contrasting strokes in a small area within any corner."""
    if len(frames) < 3:
        return None
    best = None
    for x0 in (0, WIDTH - 100):
        for y0 in (0, HEIGHT - 78):
            crop = frames[:, y0:y0+78, x0:x0+100].astype(np.int16)
            mid = crop[:, 4:-4, 4:-4]
            signal = np.zeros_like(mid)
            for d in (2, 4):
                for axis in (1, 2):
                    # Opposite sides of a thin stroke should have the same contrast sign.
                    a = mid - np.roll(crop, d, axis=axis)[:, 4:-4, 4:-4]
                    b = mid - np.roll(crop, -d, axis=axis)[:, 4:-4, 4:-4]
                    signal = np.maximum(signal, np.maximum(np.minimum(a, b), np.minimum(-a, -b)))
            votes = (signal >= 18).mean(axis=0)
            ink = votes >= .76
            for top, bottom in runs(ink.sum(axis=1) >= 3, 2):
                if not 6 <= bottom-top <= 36:
                    continue
                band = ink[top:bottom]
                for left, right in runs(band.any(axis=0), 5):
                    w, h = right-left, bottom-top
                    if not (12 <= w <= 84 and .85 <= w/h <= 7):
                        continue
                    patch = band[:, left:right]
                    if patch.sum() < 28 or not .075 <= patch.mean() <= .8:
                        continue
                    x, y = x0 + left + 4, y0 + top + 4
                    edge = min(x, WIDTH-x-w) + min(y, HEIGHT-y-h)
                    score = float(patch.sum()) / (20 + edge)
                    if edge > 80 or (best and score <= best[0]):
                        continue
                    sx, sy = info["width"]/WIDTH, info["height"]/HEIGHT
                    x1, y1 = max(2, int((x-4)*sx)), max(2, int((y-4)*sy))
                    x2 = min(info["width"]-2, math.ceil((x+w+4)*sx))
                    y2 = min(info["height"]-2, math.ceil((y+h+4)*sy))
                    if min(x2-x1, y2-y1) >= 4:
                        best = (score, [x1, y1, x2-x1, y2-y1])
    return best[1] if best else None


def measure(frames):
    """Laplacian RMS and a robust residual on low-gradient regions, in 8-bit levels."""
    f = frames.astype(np.float32)
    c = f[:, 1:-1, 1:-1]
    l, r, u, d = f[:, 1:-1, :-2], f[:, 1:-1, 2:], f[:, :-2, 1:-1], f[:, 2:, 1:-1]
    lap = 4*c - l - r - u - d
    flat = (np.abs(l-r) + np.abs(u-d)) < 12
    residual = np.abs(lap[flat]) / 4 if flat.any() else np.array([0.])
    detail = np.sqrt(np.mean(lap**2, axis=(1, 2)))
    means = f.mean(axis=(1, 2))
    low_contrast = f.std(axis=(1, 2)) < 3
    freezes = (np.abs(np.diff(f, axis=0)).mean(axis=(1, 2)) < .45)
    summary = dict(samples=len(f), detail=round(float(np.median(detail)), 2),
                   noise=round(float(np.median(residual)), 2),
                   brightness=round(float(means.mean()), 1),
                   flat_samples=int(low_contrast.sum()), similar_pairs=int(freezes.sum()))
    warnings = []
    if summary["detail"] < 3.5:
        warnings.append("Ít chi tiết hoặc có thể bị mờ")
    if summary["noise"] >= 5:
        warnings.append("Nhiễu hạt ở vùng ít chi tiết")
    if low_contrast.any():
        warnings.append("Có khung hình gần như một màu")
    if (means < 12).any() or (means > 244).any():
        warnings.append("Có khung hình rất tối hoặc rất sáng")
    if len(f) >= 4 and freezes.mean() > .65:
        warnings.append("Ít chuyển động hoặc hình bị đứng")
    return {**summary, "warnings": warnings}


def analyze(path):
    info = inspect(path)
    frames = sample(path, info)
    data = {k: info[k] for k in ("width", "height", "fps", "duration_sec", "frames", "has_audio")}
    return {**data, **measure(frames), "suggested_logo": suggest(frames, info)}, frames


def compare(before, after, original, result, logo):
    """Measure luma change outside the explicitly selected rectangle."""
    mask = np.ones((HEIGHT, WIDTH), dtype=bool)
    if logo:
        x, y, w, h = logo
        sx, sy = WIDTH/before["width"], HEIGHT/before["height"]
        mask[max(0, int(y*sy)-3):math.ceil((y+h)*sy)+3,
             max(0, int(x*sx)-3):math.ceil((x+w)*sx)+3] = False
    warnings = []
    diff = None
    if len(original) == len(result) and mask.any():
        delta = np.abs(original.astype(np.int16) - result.astype(np.int16))
        diff = round(float(delta[:, mask].mean()), 2)
        if diff > 8:
            warnings.append("Hình thay đổi nhiều ngoài vùng logo")
    else:
        warnings.append("Không đủ mẫu tương ứng để so sánh")
    if after["detail"] < before["detail"] * .72:
        warnings.append("Độ nét giảm mạnh, kiểm tra vân vải")
    if after["detail"] > before["detail"] * 1.65 + 2:
        warnings.append("Kiểm tra viền gắt hoặc chi tiết AI")
    if after["noise"] > before["noise"] + 2:
        warnings.append("Nhiễu tăng")
    if logo and after["suggested_logo"]:
        ax, ay, aw, ah = after["suggested_logo"]
        if (ax / after["width"] < (x+w) / before["width"] and
                (ax+aw) / after["width"] > x / before["width"] and
                ay / after["height"] < (y+h) / before["height"] and
                (ay+ah) / after["height"] > y / before["height"]):
            warnings.append("Kiểm tra lại vùng logo")
    return {"mean_absolute_luma_change": diff, "warnings": warnings}
