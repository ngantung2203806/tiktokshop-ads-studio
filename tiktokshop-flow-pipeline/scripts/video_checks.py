"""Offline, sample-based screening of portrait product videos. No identity comparison."""
from __future__ import annotations

from importlib.util import find_spec
from io import BytesIO
from math import ceil
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageOps

from flow_finish import ffmpeg, inspect
from flow_plan import require
import product_vision as vision
from setup_video_quality import ROOT, MODEL, SHA256, verified

if (ROOT / "runtime").is_dir():
    sys.path.append(str(ROOT / "runtime"))

WIDTH, HEIGHT = 252, 448
SAMPLES = 10
VERSION = 1
TITLES = dict(product="Đúng sản phẩm", color="Màu sản phẩm", face="Khuôn mặt",
              motion="Chuyển động", image="Chất lượng hình", format="Định dạng và âm thanh")
FAMILIES = {"navy blue": "blue"}


def capability():
    return dict(clip=vision.available(), face=find_spec("cv2") is not None and (ROOT / MODEL).is_file())


def decode(path, info, ending):
    duration = info["duration_sec"]
    require(1 <= duration <= 120 and max(info["width"], info["height"]) <= 4096 and 1 <= info["fps"] <= 120,
            "Chọn MP4 dọc từ 1 đến 120 giây, tối đa 4K và 120 hình/giây.")
    require(not ending or abs(duration-15) <= .5, "Chỉ bỏ ảnh kết với video 15 giây.")
    body = 10.0 if ending else duration
    # Cap decoded frames and dimensions independently of metadata. Keep timestamps on a fixed grid.
    rate = min(8, 240 / body)
    limit = min(240, ceil(body * rate))
    vf = f"fps={rate},scale={WIDTH}:{HEIGHT}:flags=area,format=rgb24"
    raw = ffmpeg("-threads", 2, "-i", path.resolve(), "-map", "0:v:0", "-t", body, "-vf", vf,
                 "-frames:v", limit, "-f", "rawvideo", "pipe:1", timeout=120)
    size = HEIGHT * WIDTH * 3
    require(len(raw) % size == 0 and len(raw) // size >= max(3, limit-1),
            "Không giải mã đủ khung hình. Hãy kiểm tra tệp MP4.")
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH, 3), rate, body


def finding(at, message, until=None):
    return dict(at=round(float(at), 2), until=round(float(until), 2) if until is not None else None,
                message=message)


def check(kind, summary, issues=(), state="ok"):
    return dict(kind=kind, title=TITLES[kind], summary=summary, issues=list(issues),
                state="review" if issues else state)


def intervals(mask, times, minimum, message):
    """Collapse adjacent hits into reviewable intervals, never a flag per frame."""
    hits = np.flatnonzero(mask)
    if not hits.size:
        return []
    groups = np.split(hits, np.where(np.diff(hits) > 1)[0]+1)
    return [finding(times[g[0]], message, times[g[-1]] if len(g)>1 else None)
            for g in groups if len(g) >= minimum][:3]


def motion_and_image(frames, rate):
    # A jump that immediately returns is different from a normal edit to a new shot.
    gray = frames[:, ::3, ::3].astype(np.float32) @ np.array([.299, .587, .114], dtype=np.float32)
    times = np.arange(len(gray)) / rate
    means = gray.mean(axis=(1, 2))
    diff = np.abs(np.diff(gray, axis=0)).mean(axis=(1, 2))
    returns = np.abs(gray[2:]-gray[:-2]).mean(axis=(1, 2))
    spike = (np.minimum(diff[:-1], diff[1:]) > 22) & (returns < np.minimum(diff[:-1], diff[1:]) * .42)
    flashes = np.abs(np.diff(means)) > 35
    jumps = spike | (flashes[:-1] & flashes[1:] & (np.abs(means[2:]-means[:-2]) < 15))
    issues = intervals(diff < .55, times[:-1], ceil(1.25 * rate), "Hình gần như đứng yên. Kiểm tra đoạn bị lặp.")
    issues += intervals(jumps, times[1:-1], 1, "Khung hình nhảy rồi trở lại hoặc chớp sáng đột ngột.")
    # Flow discontinuities inside a shot can be smaller than full-frame flashes.
    speed = np.median(diff) if len(diff) else 0
    events = (diff > max(15, speed*3.5)) & (diff < 55)
    clusters = np.flatnonzero(events)
    if not jumps.any() and len(clusters) >= 3:
        for a, b in zip(clusters, clusters[2:]):
            if b-a <= rate:
                issues.append(finding(times[a], "Nhiều thay đổi đột ngột trong một giây. Kiểm tra độ giật.", times[b+1]))
                break
    center = gray[:, 1:-1, 1:-1]
    lap = 4*center-gray[:, :-2, 1:-1]-gray[:, 2:, 1:-1]-gray[:, 1:-1, :-2]-gray[:, 1:-1, 2:]
    detail = np.sqrt(np.mean(lap*lap, axis=(1, 2)))
    problems = intervals((means < 12) | (means > 244), times, 1, "Hình rất tối hoặc cháy sáng.")
    problems += intervals((detail < 2.2) | (gray.std(axis=(1, 2)) < 3), times, ceil(.5*rate),
                          "Hình thiếu chi tiết, có thể bị mờ hoặc mất hình.")
    return [check("motion", f"{len(gray)} khung · {rate:.1f} mẫu/giây", issues),
            check("image", f"Độ sáng trung bình {means.mean():.0f}/255 · Chi tiết {np.median(detail):.1f}", problems)]


def detector():
    import cv2
    require(verified(ROOT / MODEL, SHA256), "Kiểm tra lại bộ YuNet.")
    return cv2.FaceDetectorYN.create(str(ROOT / MODEL), "", (WIDTH, HEIGHT), .78, .3, 300)


def face_geometry(face):
    """Normalize five landmarks by eye separation and orientation, ignoring border crops."""
    x, y, w, h = face[:4]
    pts = np.asarray(face[4:14], dtype=float).reshape(5, 2)
    if (w < 32 or h < 36 or x < 1 or y < 1 or x+w >= WIDTH-1 or y+h >= HEIGHT-1 or
            not np.isfinite(pts).all()):
        return None
    right, left, nose, corner1, corner2 = pts
    baseline = left-right
    distance = np.linalg.norm(baseline)
    if distance < 6:
        return None
    horizontal = baseline/distance
    down = np.array([-horizontal[1], horizontal[0]])
    eyes = (right+left)/2
    mouth = (corner1+corner2)/2
    # Large profile turns make projected proportions unreliable.
    if abs((nose-eyes) @ horizontal) > .62*distance:
        return None
    shape = np.array([distance/w, (mouth-eyes) @ down / h, (nose-eyes) @ down / h,
                      (corner2-corner1) @ horizontal/w])
    return np.array([x+w/2, y+h/2]), float(w), shape


def face_check(samples, expected):
    """Compare only nearby, similarly scaled faces. No templates or tracks are written to disk."""
    measurements = sum(len(faces) for _, faces in samples)
    if not measurements:
        return check("face", "YuNet chưa thấy mặt đủ rõ để đo." if expected else "Không có mặt đủ rõ trong mẫu.",
                     state="partial" if expected else "na")
    abnormal, flicker = [], []
    for i, (_, faces) in enumerate(samples):
        bad = unstable = False
        for point, width, shape in faces:
            eyes, mouth, nose, lips = shape
            if not (.18 <= eyes <= .78 and .12 <= mouth <= .66 and -.04 <= nose <= mouth+.05 and .07 <= lips <= .75):
                bad = True
            if i == 0 or i == len(samples)-1:
                continue
            neighbors = []
            for j in (i-1, i+1):
                nearby = [s for p, w, s in samples[j][1] if .78 < w/width < 1.28 and np.linalg.norm(p-point) < .34*width]
                if len(nearby) == 1:
                    neighbors.append(nearby[0])
            if len(neighbors) == 2 and np.max(np.abs(neighbors[0]-neighbors[1])) < .075:
                unstable |= bool(np.max(np.abs(shape-np.mean(neighbors, axis=0))) > .16)
        abnormal.append(bad)
        flicker.append(unstable)
    times = [at for at, _ in samples]
    issues = intervals(abnormal, times, 2, "Tỷ lệ mắt, mũi và miệng bất thường ở nhiều mẫu liên tiếp.")
    issues += intervals(flicker, times, 1, "Các điểm trên mặt thay đổi đột ngột rồi trở lại. Xem chậm đoạn này.")
    count = sum(bool(faces) for _, faces in samples)
    return check("face", f"YuNet · Đo được 5 điểm trên mặt ở {count}/{len(samples)} mẫu.", issues,
                 "ok" if count >= 3 else "partial")


def faces(frames, rate, expected):
    try:
        model = detector()
        samples = []
        for i in range(0, len(frames), max(1, round(rate/4))):
            _, found = model.detect(np.ascontiguousarray(frames[i, :, :, ::-1]))
            geometry = [] if found is None else [g for face in found[:8] if (g := face_geometry(face)) is not None]
            samples.append((i/rate, geometry))
        return face_check(samples, expected)
    except Exception:
        return check("face", "Chưa chạy được YuNet. Kiểm tra SetupVideoQuality.cmd.", state="partial")


def color_check(expected, colors, times):
    palette = sorted({c for c in expected if c})
    identified = sum(bool(c) for c in colors)
    if not palette or identified < 3:
        return check("color", "Chưa tách được màu chủ đạo ổn định ở vùng giữa hình.", state="partial")
    allowed = {FAMILIES.get(c, c) for c in palette}
    mismatch = [bool(c and FAMILIES.get(c, c) not in allowed) for c in colors]
    issues = intervals(mismatch, times, 2, "Màu ở giữa khung hình khác ảnh gốc. Đối chiếu ánh sáng và phiên bản màu.")
    names = lambda values: ", ".join(vision.COLORS[c] for c in values)
    actual = sorted(set(filter(None, colors)), key=lambda c: (-colors.count(c), c))[:3]
    return check("color", f"Ảnh · {names(palette)}. Video · {names(actual)}.", issues,
                 "partial" if sum(mismatch) >= identified/2 else "ok")


def product_check(similarities, conflicts, times):
    scores = np.asarray(similarities)
    require(np.isfinite(scores).all(), "Không đọc được kết quả CLIP.")
    issues = intervals((scores < .48) | conflicts, times, 2, "Ít giống ảnh hoặc khác nhóm hàng. Kiểm tra mẫu và chi tiết.")
    median = float(np.median(scores))
    if not issues and median < .5:
        issues.append(finding(times[int(scores.argmin())], "Độ tương đồng thấp trên phần lớn video. So lại với ảnh gốc."))
    return check("product", f"CLIP · Tương đồng trung vị {median:.2f} trên {len(times)} mẫu.", issues,
                 "partial" if median < .55 else "ok")


def embeddings(images):
    """One crop per sample, in small CPU batches. Reuse the product analyzer's verified CLIP engine."""
    with vision.LOCK:
        net, text = vision.engine()
    values = []
    for i in range(0, len(images), 4):
        with vision.LOCK:
            raw = net.run(["image_embeds"], {"pixel_values": vision.clip_input(images[i:i+4])})[0]
        values.extend(vision.normalize(raw))
    vectors = np.stack(values)
    groups = []
    for logits in vectors @ text[:len(vision.LABELS["type"])].T:
        types = dict(zip(vision.LABELS["type"], logits))
        group = vision.confident({k:max(types[w] for w in words) for k, (_, _, words) in vision.TYPES.items()},
                                 .235, .012)
        groups.append(group if group != "other" else "")
    return vectors, groups


def compare_product(refs, pictures, times, disabled):
    if not refs or "all" in disabled:
        why = "Chưa có ảnh sản phẩm cho mã này." if not refs else "Đã tắt phân tích ảnh cho sản phẩm này."
        return [check(k, why, state="partial") for k in ("product", "color")]
    photos = [vision.pixels(Path(ref["path"]))[1] for ref in refs]
    crops = [ImageOps.fit(im, (224,224), method=Image.Resampling.BICUBIC) for im in pictures]
    color = (check("color", "Đã tắt nhận diện màu.", state="partial") if "color" in disabled else
             color_check([vision.main_color(p) for p in photos], [vision.main_color(c) for c in crops], times))
    try:
        vectors, groups = embeddings(photos+crops)
        n = len(photos)
        best = (vectors[n:] @ vectors[:n].T).max(axis=1)
        allowed = set(filter(None, groups[:n]))
        conflict = np.array([bool(allowed and g and g not in allowed) for g in groups[n:]])
        product = product_check(best, conflict, times)
    except Exception:
        product = check("product", "Chưa chạy được CLIP. Kiểm tra SetupVideoQuality.cmd.", state="partial")
    return [product, color]


def screen(path, refs, ending, expected, disabled, progress):
    info = inspect(path)
    progress("decode")
    frames, rate, body = decode(path, info, ending)
    indices = np.linspace(0, len(frames)-1, min(SAMPLES, len(frames)), dtype=int)
    times = [round(float(i / rate), 2) for i in indices]
    pictures = [Image.fromarray(frames[i]) for i in indices]
    progress("motion")
    checks = motion_and_image(frames, rate)
    progress("face")
    checks.append(faces(frames, rate, expected))
    progress("product")
    checks = compare_product(refs, pictures, times, disabled) + checks
    audio = "Có âm thanh" if info["has_audio"] else "Không có âm thanh"
    checks.append(check("format", f"{info['width']} × {info['height']} · {info['fps']:.1f} fps · {audio}",
                        [] if info["has_audio"] else [finding(0, "Không có rãnh âm thanh. Xác nhận đây là chủ ý.")]))
    flags = sum(len(c["issues"]) for c in checks)
    partial = any(c["state"] == "partial" for c in checks)
    verdict = "review" if flags else "partial" if partial else "ok"
    sheet = Image.new("RGB", (90*len(pictures), 160))
    for i, picture in enumerate(pictures):
        sheet.paste(picture.resize((90,160), Image.Resampling.LANCZOS), (90*i, 0))
    buf = BytesIO()
    sheet.save(buf, "JPEG", quality=85)
    return dict(checks=checks, verdict=verdict, flags=flags, times=times, duration=info["duration_sec"],
                seconds=body, samples=len(frames)), buf.getvalue()


if __name__ == "__main__":
    detector()
    vision.engine()
    print("Đã nạp CLIP và YuNet trên CPU.")
