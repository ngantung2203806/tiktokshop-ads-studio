"""Visual and AIGC forensics extractor using OpenCV, NumPy, and SciPy."""

from __future__ import annotations

import base64
from typing import List, Tuple

import cv2
import numpy as np

from ..schemas import DelogoRegion, KeyframePreview, VisualSignals


def _encode_jpeg_b64(frame_bgr: np.ndarray, max_width: int = 360) -> str:
    h, w = frame_bgr.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        frame_bgr = cv2.resize(frame_bgr, (max_width, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 78])
    if not ok:
        return ""
    return base64.b64encode(buf.tobytes()).decode("ascii")


def _compute_fft_high_freq_decay(gray_frames: List[np.ndarray]) -> float:
    """Estimate high-frequency spectral drop-off relative to mid-band energy.

    Diffusion/AI-generated visuals tend to exhibit steeper high-frequency decay
    or smoother texture spectra than natural CMOS camera sensors.
    Returns a normalized score in [0, 1] where higher = steeper AI-like decay.
    """
    if not gray_frames:
        return 0.0

    ratios: List[float] = []
    for gray in gray_frames[:12]:
        patch = cv2.resize(gray, (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
        patch -= float(np.mean(patch))
        window = np.outer(np.hanning(256), np.hanning(256)).astype(np.float32)
        spec = np.fft.fftshift(np.fft.fft2(patch * window))
        mag = np.log1p(np.abs(spec))

        yy, xx = np.ogrid[:256, :256]
        rr = np.sqrt((yy - 128) ** 2 + (xx - 128) ** 2)
        mid_mask = (rr >= 18) & (rr < 55)
        high_mask = (rr >= 75) & (rr < 120)
        mid_e = float(np.mean(mag[mid_mask]))
        high_e = float(np.mean(mag[high_mask]))
        if mid_e > 1e-6:
            ratios.append(high_e / mid_e)

    if not ratios:
        return 0.0
    mean_ratio = float(np.mean(ratios))
    # Empirical mapping: natural sharp camera ~0.68-0.85, smooth synthetic ~0.35-0.62
    decay_score = float(np.clip((0.72 - mean_ratio) / 0.35, 0.0, 1.0))
    return round(decay_score, 4)


def _detect_delogo_regions(gray_frames: List[np.ndarray], orig_w: int, orig_h: int) -> List[DelogoRegion]:
    """Detect persistent localized blurred/low-gradient patches (e.g. ffmpeg delogo boxes)."""
    if len(gray_frames) < 6:
        return []

    fh, fw = gray_frames[0].shape[:2]
    grid_y, grid_x = 16, 12
    cell_h = max(4, fh // grid_y)
    cell_w = max(4, fw // grid_x)

    grad_stack = np.zeros((grid_y, grid_x), dtype=np.float32)
    for gray in gray_frames:
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        gmag = np.sqrt(gx * gx + gy * gy)
        for iy in range(grid_y):
            for ix in range(grid_x):
                y0, y1 = iy * cell_h, min(fh, (iy + 1) * cell_h)
                x0, x1 = ix * cell_w, min(fw, (ix + 1) * cell_w)
                grad_stack[iy, ix] += float(np.mean(gmag[y0:y1, x0:x1]))

    grad_mean = grad_stack / float(len(gray_frames))
    regions: List[DelogoRegion] = []

    candidate_cells = []
    for iy in range(grid_y):
        for ix in range(grid_x):
            in_watermark_band = (iy <= 1 or iy >= grid_y - 3)
            # Only inspect interior side margins if bounded horizontally on both sides (avoids flat editorial sidebars)
            in_side_corner = (iy <= 2 or iy >= grid_y - 4) and (ix <= 1 or ix >= grid_x - 2)
            if not (in_watermark_band or in_side_corner):
                continue
            y_lo, y_hi = max(0, iy - 1), min(grid_y, iy + 2)
            x_lo, x_hi = max(0, ix - 1), min(grid_x, ix + 2)
            ring = []
            for ny in range(y_lo, y_hi):
                for nx in range(x_lo, x_hi):
                    if ny != iy or nx != ix:
                        ring.append(float(grad_mean[ny, nx]))
            if not ring:
                continue
            neigh_median = float(np.median(ring))
            center_val = float(grad_mean[iy, ix])
            # Require non-trivial blur/content inside patch AND high surrounding gradient (not blank letterbox)
            if neigh_median > 14.0 and 0.4 < center_val < neigh_median * 0.40:
                deficit = float(np.clip(1.0 - (center_val / neigh_median), 0.0, 1.0))
                if deficit >= 0.62:
                    candidate_cells.append((iy, ix, deficit))

    # Keep only isolated/small suspicious clusters (1-8 cells, < 5% of frame), not large letterbox bars
    if 1 <= len(candidate_cells) <= 8:
        for iy, ix, deficit in candidate_cells:
            corner_y = "top" if iy < grid_y // 2 else "bottom"
            corner_x = "left" if ix < grid_x // 3 else ("right" if ix >= (2 * grid_x) // 3 else "center")
            rx = int(round((ix * cell_w / fw) * orig_w))
            ry = int(round((iy * cell_h / fh) * orig_h))
            rw = int(round((cell_w / fw) * orig_w))
            rh = int(round((cell_h / fh) * orig_h))
            regions.append(
                DelogoRegion(
                    x=rx,
                    y=ry,
                    width=rw,
                    height=rh,
                    corner_label=f"{corner_y}-{corner_x}",
                    deficit_score=round(deficit, 3),
                )
            )

    return regions


def _analyze_optical_flow(
    prev_gray: np.ndarray, curr_gray: np.ndarray
) -> Tuple[float, float, float]:
    """Return (mean_flow_mag, affine_r2_fit, nonrigid_residual_ratio)."""
    flow = cv2.calcOpticalFlowFarneback(
        prev_gray,
        curr_gray,
        None,
        pyr_scale=0.5,
        levels=2,
        winsize=15,
        iterations=2,
        poly_n=5,
        poly_sigma=1.1,
        flags=0,
    )
    mag = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)
    mean_mag = float(np.mean(mag))
    if mean_mag < 0.08:
        return mean_mag, 0.0, 0.0

    # Sample grid of points to check if motion is purely global affine (zoom/pan on static image)
    h, w = prev_gray.shape[:2]
    step = 12
    ys, xs = np.mgrid[step // 2 : h : step, step // 2 : w : step]
    pts_x = xs.ravel().astype(np.float32)
    pts_y = ys.ravel().astype(np.float32)
    u = flow[ys, xs, 0].ravel()
    v = flow[ys, xs, 1].ravel()

    # Fit global affine motion ONLY over actively moving pixels so stationary UI overlays don't disguise Ken Burns zooms
    orig_mag_all = np.sqrt(u ** 2 + v ** 2)
    moving = orig_mag_all >= 0.22
    if int(np.sum(moving)) < 18:
        return mean_mag, 0.0, 0.0

    mx, my, mu, mv = pts_x[moving], pts_y[moving], u[moving], v[moving]
    A = np.column_stack([mx, my, np.ones_like(mx)])
    coef_u, _, _, _ = np.linalg.lstsq(A, mu, rcond=None)
    coef_v, _, _, _ = np.linalg.lstsq(A, mv, rcond=None)
    pred_u = A @ coef_u
    pred_v = A @ coef_v

    res_mag = np.sqrt((mu - pred_u) ** 2 + (mv - pred_v) ** 2)
    orig_mag = orig_mag_all[moving]
    denom = float(np.mean(orig_mag)) + 1e-6
    residual_ratio = float(np.mean(res_mag) / denom)
    affine_fit = float(np.clip(1.0 - residual_ratio, 0.0, 1.0))
    return mean_mag, affine_fit, residual_ratio


def extract_visual_signals(
    video_path: str,
    sample_fps: float = 1.5,
    max_samples: int = 48,
    max_keyframes: int = 8,
) -> Tuple[VisualSignals, List[Tuple[float, np.ndarray]]]:
    """Sample frames from video, compute visual/AIGC forensics, and return keyframe BGR images for OCR."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video stream: {video_path}")

    native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if native_fps <= 1.0 or native_fps > 240.0:
        native_fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    duration_est = total_frames / native_fps if total_frames > 0 else 20.0
    effective_fps = min(sample_fps, max_samples / max(duration_est, 1.0))
    stride = max(1, int(round(native_fps / max(effective_fps, 0.2))))

    work_w = 270
    work_h = max(1, int(round((orig_h / max(orig_w, 1)) * work_w))) if orig_w > 0 else 480

    sampled_bgr_full: List[Tuple[float, np.ndarray]] = []
    work_grays: List[np.ndarray] = []
    histograms: List[np.ndarray] = []
    sharpness_vals: List[float] = []
    sat_vals: List[float] = []

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if frame_idx % stride == 0:
            ts = round(frame_idx / native_fps, 2)
            sampled_bgr_full.append((ts, frame))
            small = cv2.resize(frame, (work_w, work_h), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            work_grays.append(gray)

            hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
            cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
            histograms.append(hist)

            lap_var = float(cv2.Laplacian(gray, cv2.CV_32F).var())
            sharpness_vals.append(lap_var)
            sat_vals.append(float(np.mean(hsv[..., 1]) / 255.0))

            if len(sampled_bgr_full) >= max_samples:
                break
        frame_idx += 1

    cap.release()

    if not sampled_bgr_full:
        return VisualSignals(), []

    n = len(work_grays)
    scene_cuts = 0
    static_count = 0
    ken_burns_count = 0
    organic_count = 0
    flow_mags: List[float] = []
    flicker_scores: List[float] = []
    static_pixel_accum = np.zeros_like(work_grays[0], dtype=np.float32)
    non_cut_pairs = 0

    for i in range(1, n):
        g0, g1 = work_grays[i - 1], work_grays[i]
        mad = float(np.mean(np.abs(g1.astype(np.float32) - g0.astype(np.float32))))
        hist_corr = float(cv2.compareHist(histograms[i - 1], histograms[i], cv2.HISTCMP_CORREL))

        is_cut = hist_corr < 0.65 or mad > 36.0
        if is_cut:
            scene_cuts += 1
            continue

        non_cut_pairs += 1
        static_pixel_accum += (np.abs(g1.astype(np.float32) - g0.astype(np.float32)) <= 2.2).astype(np.float32)

        if mad < 1.35:
            static_count += 1
        else:
            mean_mag, affine_fit, residual_ratio = _analyze_optical_flow(g0, g1)
            flow_mags.append(mean_mag)
            if mean_mag >= 0.12 and affine_fit >= 0.68 and residual_ratio < 0.34:
                ken_burns_count += 1
            elif residual_ratio >= 0.34 or mean_mag >= 0.6:
                organic_count += 1

        # Temporal high-frequency flicker in moderately stationary pixels
        diff_mask = np.abs(g1.astype(np.float32) - g0.astype(np.float32)) < 10.0
        if np.mean(diff_mask) > 0.35:
            lap0 = cv2.Laplacian(g0, cv2.CV_32F)
            lap1 = cv2.Laplacian(g1, cv2.CV_32F)
            hf_diff = float(np.mean(np.abs(lap1 - lap0)[diff_mask]))
            flicker_scores.append(hf_diff)

    transitions = max(1, n - 1 - scene_cuts)
    static_ratio = static_count / transitions
    ken_burns_ratio = ken_burns_count / transitions
    organic_ratio = organic_count / transitions

    # Spatial static area coverage (<50% policy rule) & split-screen asymmetry
    if non_cut_pairs > 0:
        static_prob_map = static_pixel_accum / float(non_cut_pairs)
        static_bin = static_prob_map >= 0.72
        spatial_static_area_ratio = float(np.mean(static_bin))
        mh, mw = static_bin.shape
        top_s = float(np.mean(static_bin[: mh // 2, :]))
        bot_s = float(np.mean(static_bin[mh // 2 :, :]))
        left_s = float(np.mean(static_bin[:, : mw // 2]))
        right_s = float(np.mean(static_bin[:, mw // 2 :]))
        split_screen_static_detected = (
            max(top_s, bot_s) >= 0.75 and min(top_s, bot_s) <= 0.35 and abs(top_s - bot_s) >= 0.45
        ) or (
            max(left_s, right_s) >= 0.75 and min(left_s, right_s) <= 0.35 and abs(left_s - right_s) >= 0.45
        )
    else:
        spatial_static_area_ratio = 1.0 if n == 1 else 0.0
        split_screen_static_detected = False

    # Loop / GIF repetition detection across frames separated by >= 1.8s
    thumbs_32 = [cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32) for g in work_grays]
    timestamps = [ts for ts, _ in sampled_bgr_full]
    loop_eligible = 0
    loop_matches = 0
    for j in range(2, n):
        if timestamps[j] - timestamps[0] < 1.8:
            continue
        loop_eligible += 1
        for i in range(j):
            if timestamps[j] - timestamps[i] < 1.8:
                continue
            t_mad = float(np.mean(np.abs(thumbs_32[j] - thumbs_32[i])))
            if t_mad <= 5.5:
                h_corr = float(cv2.compareHist(histograms[j], histograms[i], cv2.HISTCMP_CORREL))
                if h_corr >= 0.95:
                    loop_matches += 1
                    break
    loop_repetition_ratio = (loop_matches / float(loop_eligible)) if loop_eligible > 0 else 0.0

    # Face / portrait skin smoothness check (supports OpenCV 4.x CascadeClassifier & OpenCV 5.x YCrCb skin-ROI fallback)
    cascade_cls = getattr(cv2, "CascadeClassifier", None)
    face_cascade = None
    if cascade_cls is not None and hasattr(cv2, "data"):
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cand = cascade_cls(cascade_path)
        if not cand.empty():
            face_cascade = cand

    face_frames = 0
    face_smooth_anomalies: List[float] = []
    face_boxes_norm: List[Tuple[float, float, float, float]] = []

    face_sample_indices = np.linspace(0, n - 1, min(14, n), dtype=int)
    for idx in face_sample_indices:
        ii = int(idx)
        gray = work_grays[ii]
        frame_lap = sharpness_vals[ii] + 1e-6

        if face_cascade is not None:
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(28, 28))
            if len(faces) > 0:
                face_frames += 1
                fx, fy, fw, fh = faces[0]
                face_boxes_norm.append(
                    (fx / work_w, fy / work_h, (fx + fw) / work_w, (fy + fh) / work_h)
                )
                roi = gray[fy : fy + fh, fx : fx + fw]
                if roi.size > 100:
                    face_lap = float(cv2.Laplacian(roi, cv2.CV_32F).var())
                    ratio = face_lap / frame_lap
                    if ratio < 0.38:
                        face_smooth_anomalies.append(float(np.clip((0.45 - ratio) / 0.35, 0.0, 1.0)))
                    else:
                        face_smooth_anomalies.append(0.0)
        else:
            # OpenCV 5.x portrait skin-region fallback on upper-center portrait band
            _, orig_bgr = sampled_bgr_full[ii]
            small_bgr = cv2.resize(orig_bgr, (work_w, work_h), interpolation=cv2.INTER_AREA)
            y0, y1 = int(work_h * 0.10), int(work_h * 0.65)
            x0, x1 = int(work_w * 0.15), int(work_w * 0.85)
            ycrcb = cv2.cvtColor(small_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2YCrCb)
            skin_mask = (
                (ycrcb[..., 1] >= 133)
                & (ycrcb[..., 1] <= 173)
                & (ycrcb[..., 2] >= 77)
                & (ycrcb[..., 2] <= 127)
            )
            skin_frac = float(np.mean(skin_mask))
            if skin_frac >= 0.06:
                face_frames += 1
                ys_s, xs_s = np.where(skin_mask)
                if ys_s.size > 0:
                    bx0 = float(x0 + int(np.percentile(xs_s, 10))) / work_w
                    bx1 = float(x0 + int(np.percentile(xs_s, 90))) / work_w
                    by0 = float(y0 + int(np.percentile(ys_s, 10))) / work_h
                    by1 = float(y0 + int(np.percentile(ys_s, 90))) / work_h
                    face_boxes_norm.append((bx0, by0, bx1, by1))
                lap_map = np.abs(cv2.Laplacian(gray[y0:y1, x0:x1], cv2.CV_32F))
                skin_energy = float(np.mean(lap_map[skin_mask]))
                bg_energy = float(np.mean(lap_map[~skin_mask])) if np.any(~skin_mask) else skin_energy
                ratio = skin_energy / max(bg_energy, 1e-5)
                if ratio < 0.42:
                    face_smooth_anomalies.append(float(np.clip((0.48 - ratio) / 0.35, 0.0, 1.0)))
                else:
                    face_smooth_anomalies.append(0.0)

    face_frame_ratio = face_frames / max(1, len(face_sample_indices))
    face_blur_anomaly = float(np.mean(face_smooth_anomalies)) if face_smooth_anomalies else 0.0
    med_face_bbox: Optional[Tuple[float, float, float, float]] = None
    if face_boxes_norm:
        arr_fb = np.array(face_boxes_norm, dtype=np.float32)
        med = np.median(arr_fb, axis=0)
        med_face_bbox = (round(float(med[0]), 3), round(float(med[1]), 3), round(float(med[2]), 3), round(float(med[3]), 3))

    delogo_regions = _detect_delogo_regions(work_grays, orig_w, orig_h)
    fft_decay = _compute_fft_high_freq_decay(work_grays)
    mean_flicker = float(np.mean(flicker_scores)) if flicker_scores else 0.0
    norm_flicker = float(np.clip(mean_flicker / 28.0, 0.0, 1.0))

    # Select evenly spaced keyframes for OCR + Web UI timeline previews
    kf_indices = sorted(set(int(i) for i in np.linspace(0, n - 1, min(max_keyframes, n))))
    keyframe_bgls: List[Tuple[float, np.ndarray]] = []
    keyframe_previews: List[KeyframePreview] = []
    for ki in kf_indices:
        ts, bgr = sampled_bgr_full[ki]
        keyframe_bgls.append((ts, bgr))
        flags: List[str] = []
        if ki > 0 and float(np.mean(np.abs(work_grays[ki].astype(np.float32) - work_grays[ki - 1].astype(np.float32)))) < 1.35:
            flags.append("static_frame")
        if delogo_regions:
            flags.append("delogo_suspect")
        keyframe_previews.append(
            KeyframePreview(
                timestamp_sec=ts,
                label=f"Khung {ts:.1f}s",
                thumbnail_b64=_encode_jpeg_b64(bgr, max_width=320),
                flags=flags,
            )
        )

    duration_min = max(duration_est / 60.0, 1.0 / 60.0)
    ai_visual_likelihood = float(
        np.clip(
            0.30 * fft_decay
            + 0.25 * (1.0 if delogo_regions else 0.0)
            + 0.20 * ken_burns_ratio
            + 0.15 * norm_flicker
            + 0.10 * face_blur_anomaly,
            0.0,
            1.0,
        )
    )

    signals = VisualSignals(
        sampled_frames_count=n,
        scene_cut_count=scene_cuts,
        scene_cut_rate_per_min=round(scene_cuts / duration_min, 2),
        static_frame_ratio=round(static_ratio, 4),
        affine_ken_burns_ratio=round(ken_burns_ratio, 4),
        organic_motion_ratio=round(organic_ratio, 4),
        mean_optical_flow_mag=round(float(np.mean(flow_mags)) if flow_mags else 0.0, 4),
        temporal_flicker_score=round(norm_flicker, 4),
        fft_high_freq_decay=fft_decay,
        laplacian_sharpness_mean=round(float(np.mean(sharpness_vals)), 2),
        color_saturation_mean=round(float(np.mean(sat_vals)), 4),
        face_frame_ratio=round(face_frame_ratio, 4),
        face_blur_anomaly_score=round(face_blur_anomaly, 4),
        face_bbox_norm=med_face_bbox,
        face_occluded_by_overlay=False,
        spatial_static_area_ratio=round(spatial_static_area_ratio, 4),
        loop_repetition_ratio=round(loop_repetition_ratio, 4),
        split_screen_static_detected=split_screen_static_detected,
        delogo_suspect_regions=delogo_regions,
        ai_visual_likelihood=round(ai_visual_likelihood, 4),
        sampled_keyframes=keyframe_previews,
    )
    return signals, keyframe_bgls
