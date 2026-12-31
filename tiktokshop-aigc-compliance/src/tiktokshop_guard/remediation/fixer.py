"""Automated & semi-automated FFmpeg video remediation pipeline for TikTok Shop AIGC violations."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from ..extractors.metadata import extract_metadata_signals
from ..extractors.text_analyzer import (
    EXAGGERATED_CLAIM_PATTERNS,
    FAKE_AUTHORITY_PATTERNS,
    HARDCODED_PRICE_PATTERNS,
    MEDICAL_CLAIM_PATTERNS,
    PROFANITY_OFFENSIVE_PATTERNS,
    SENSATIONAL_PATTERNS,
    fold_vietnamese,
)
from ..pipeline import audit_video
from ..schemas import (
    AuditReport,
    RemediationOptions,
    RemediationResult,
    RiskyAudioSpan,
    TranscriptSegment,
)

DEFAULT_REMEDIATED_DIR = Path(
    os.environ.get(
        "TIKTOK_GUARD_REMEDIATED_DIR",
        str(Path(__file__).resolve().parents[3] / "artifacts" / "remediated"),
    )
)


def _find_vietnamese_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _render_badge_png(text: str, video_w: int, out_png: str) -> Tuple[int, int]:
    """Render a crisp semi-transparent Vietnamese disclosure pill PNG for safe FFmpeg overlay."""
    font_size = max(14, min(30, int(round(video_w * 0.026))))
    font = _find_vietnamese_font(font_size)

    tmp_img = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tmp_img)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = max(40, bbox[2] - bbox[0])
    th = max(18, bbox[3] - bbox[1])

    pad_x = max(14, int(font_size * 0.75))
    pad_y = max(8, int(font_size * 0.45))
    max_w = max(120, int(video_w * 0.86))
    img_w = min(max_w, tw + 2 * pad_x)
    img_h = th + 2 * pad_y

    # Shrink font slightly if text overflows 86% of frame width
    while tw + 2 * pad_x > max_w and font_size > 11:
        font_size -= 2
        font = _find_vietnamese_font(font_size)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        img_w = min(max_w, tw + 2 * pad_x)
        img_h = th + 2 * pad_y

    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    radius = max(8, img_h // 3)
    d.rounded_rectangle(
        [(0, 0), (img_w - 1, img_h - 1)],
        radius=radius,
        fill=(14, 20, 30, 205),
        outline=(34, 211, 238, 190),
        width=2,
    )
    tx = (img_w - tw) // 2 - bbox[0]
    ty = (img_h - th) // 2 - bbox[1]
    d.text((tx, ty), text, font=font, fill=(244, 248, 252, 255))
    img.save(out_png, "PNG")
    return img_w, img_h


def find_risky_audio_spans(segments: List[TranscriptSegment]) -> List[RiskyAudioSpan]:
    """Identify exact timestamp intervals in Whisper transcript containing policy-violating claims or bait prices."""
    spans: List[RiskyAudioSpan] = []
    rule_groups = [
        ("MKT-01", MEDICAL_CLAIM_PATTERNS + EXAGGERATED_CLAIM_PATTERNS, "Trải nghiệm thực tế chất liệu & phom dáng — xem chi tiết tại giỏ hàng"),
        ("MKT-02", HARDCODED_PRICE_PATTERNS, "Giá đang ưu đãi trực tiếp tại giỏ hàng góc trái"),
        ("MKT-03", SENSATIONAL_PATTERNS, "Tập trung đánh giá ưu điểm thực tế của sản phẩm"),
        ("UNENG-01", PROFANITY_OFFENSIVE_PATTERNS, "Loại bỏ ngôn từ thô tục/xúc phạm khỏi lời thoại"),
        ("AIGC-05", FAKE_AUTHORITY_PATTERNS, "Thông tin tham khảo — xem mô tả chính hãng tại giỏ hàng"),
    ]

    for seg in segments:
        folded = fold_vietnamese(seg.text)
        cleaned_price = re.sub(r"\b(chi\s+hon|hon|tam|khoang|tu)\s+\d+\s*k\b", " ", folded)
        for rule_id, patterns, safe_rewrite in rule_groups:
            target = cleaned_price if rule_id == "MKT-02" else folded
            matched = any(re.search(rx, target) for _, rx in patterns)
            if matched:
                spans.append(
                    RiskyAudioSpan(
                        start_sec=round(max(0.0, seg.start_sec), 2),
                        end_sec=round(max(seg.start_sec + 0.3, seg.end_sec), 2),
                        original_text=seg.text,
                        matched_rule_id=rule_id,
                        safe_replacement_vi=safe_rewrite,
                        action_taken="Giảm âm lượng đoạn lời thoại vi phạm xuống 3% (mute an toàn)",
                    )
                )
                break
    return spans


def remediate_video(
    video_path: str,
    output_path: Optional[str] = None,
    options: Optional[RemediationOptions] = None,
    real_clip_paths: Optional[List[str]] = None,
    before_report: Optional[AuditReport] = None,
    declared_aigc_toggle: bool = False,
    enable_asr: bool = True,
    enable_ocr: bool = True,
    chr_score: int = 200,
    risk_mode: str = "auto",
    artifact_dir: Optional[Path] = None,
) -> RemediationResult:
    """Apply concrete FFmpeg remediations based on audit findings and optionally re-audit Before vs After."""
    abs_src = os.path.abspath(video_path)
    if not os.path.exists(abs_src):
        raise FileNotFoundError(f"Không tìm thấy video nguồn: {abs_src}")

    opts = options or RemediationOptions()
    if before_report is None:
        before_report = audit_video(
            abs_src,
            declared_aigc_toggle=declared_aigc_toggle,
            enable_asr=enable_asr,
            enable_ocr=enable_ocr,
            chr_score=chr_score,
            risk_mode=risk_mode,
            artifact_dir=artifact_dir,
        )

    before_ids = {f.rule_id for f in before_report.findings}
    W = before_report.metadata.width or 1080
    H = before_report.metadata.height or 1920
    # Ensure even dimensions for libx264 yuv420p
    W = W - (W % 2)
    H = H - (H % 2)
    fps = before_report.metadata.fps if 10.0 <= before_report.metadata.fps <= 60.0 else 30.0
    total_dur = max(1.0, before_report.metadata.duration_sec or 10.0)

    if output_path:
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
    else:
        DEFAULT_REMEDIATED_DIR.mkdir(parents=True, exist_ok=True)
        stem = Path(abs_src).stem
        out_file = DEFAULT_REMEDIATED_DIR / f"{stem}_fixed_{uuid.uuid4().hex[:6]}.mp4"

    applied_actions: List[str] = []
    inserted_windows: List[Tuple[float, float]] = []
    risky_spans = find_risky_audio_spans(before_report.text.transcript_segments) if opts.mute_risky_audio else []

    should_crop = opts.crop_corners and (
        bool(before_report.visual.delogo_suspect_regions)
        or "AIGC-02" in before_ids
        or "MKT-04" in before_ids
    )
    should_badge = opts.add_ai_disclosure_badge and (
        "AIGC-01" in before_ids or before_report.is_aigc_present
    )
    valid_real_clips = [
        os.path.abspath(p) for p in (real_clip_paths or []) if p and os.path.exists(p)
    ][:3]
    should_interleave = opts.interleave_real_clips and len(valid_real_clips) > 0

    tmp_dir = tempfile.mkdtemp(prefix="tts_fix_")
    try:
        cmd: List[str] = ["ffmpeg", "-y", "-v", "error", "-i", abs_src]
        next_input_idx = 1

        # Add user-supplied real product footage inputs
        clip_inputs: List[Tuple[int, float, float]] = []
        if should_interleave:
            n_clips = len(valid_real_clips)
            anchors = [0.32] if n_clips == 1 else ([0.24, 0.62] if n_clips == 2 else [0.18, 0.48, 0.76])
            for idx_c, clip_p in enumerate(valid_real_clips):
                cmeta = extract_metadata_signals(clip_p)
                cdur = max(1.0, min(cmeta.duration_sec or 3.0, max(1.5, total_dur * 0.28)))
                w_start = round(min(max(0.2, total_dur * anchors[idx_c]), max(0.2, total_dur - cdur)), 2)
                w_end = round(min(total_dur, w_start + cdur), 2)
                cmd.extend(["-i", clip_p])
                clip_inputs.append((next_input_idx, w_start, w_end))
                inserted_windows.append((w_start, w_end))
                next_input_idx += 1
            applied_actions.append(
                f"Chèn xen {len(clip_inputs)} clip quay sản phẩm thật vào video tại các mốc: "
                + ", ".join(f"{s:.1f}s–{e:.1f}s" for s, e in inserted_windows)
            )

        # Add rendered Vietnamese AI disclosure badge PNG
        badge_input_idx: Optional[int] = None
        if should_badge:
            badge_text = opts.disclosure_badge_text.strip() or "Nội dung có sử dụng AI · Xem sản phẩm tại giỏ hàng"
            # Ensure text contains clear AI disclosure marker recognized by both human viewers & OCR
            if "ai" not in badge_text.lower():
                badge_text = "Nội dung có sử dụng AI · " + badge_text
            badge_png = os.path.join(tmp_dir, "ai_disclosure_badge.png")
            _render_badge_png(badge_text, W, badge_png)
            cmd.extend(["-i", badge_png])
            badge_input_idx = next_input_idx
            next_input_idx += 1
            applied_actions.append(f"Chèn nhãn khai báo AI trong vùng an toàn TikTok: '{badge_text}'")

        # Build video filtergraph
        v_filters: List[str] = []
        base_chain: List[str] = []
        if should_crop:
            # Clean 10% zoom-crop removes edge/corner watermarks & delogo blur boxes cleanly
            cw = int(round(W * 1.12))
            ch = int(round(H * 1.12))
            cw -= cw % 2
            ch -= ch % 2
            base_chain.append(f"scale={cw}:{ch}:flags=lanczos,crop={W}:{H}")
            applied_actions.append("Zoom-crop 12% sạch viền/góc để loại bỏ vùng nghi vấn delogo hoặc watermark góc")
        else:
            base_chain.append(f"scale={W}:{H}")

        base_chain.append("setsar=1")
        if opts.refresh_fingerprint:
            base_chain.append("eq=contrast=1.03:saturation=1.04:brightness=0.01")
            base_chain.append("setpts=0.97*PTS")
            applied_actions.append("Làm mới chữ ký hình ảnh (micro color grade + tốc độ 1.03x chống gắn cờ Unoriginal)")

        v_filters.append(f"[0:v]{','.join(base_chain)}[vbase]")
        cur_v = "[vbase]"

        # Interleave real product footage clips over [vbase] while keeping continuous audio
        for k, (inp_i, w_start, w_end) in enumerate(clip_inputs):
            clip_lbl = f"[rclip{k}]"
            out_lbl = f"[vov{k}]"
            dur_k = max(0.5, w_end - w_start)
            v_filters.append(
                f"[{inp_i}:v]trim=0:{dur_k:.2f},setpts=PTS-STARTPTS+{w_start:.2f}/TB,"
                f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps:.2f},setsar=1{clip_lbl}"
            )
            v_filters.append(
                f"{cur_v}{clip_lbl}overlay=0:0:enable='between(t,{w_start:.2f},{w_end:.2f})':eof_action=pass{out_lbl}"
            )
            cur_v = out_lbl

        # Overlay Vietnamese AI disclosure pill inside TikTok safe zone
        if badge_input_idx is not None:
            bx = int(round(W * 0.07))
            by = int(round(H * 0.16))
            v_filters.append(f"{cur_v}[{badge_input_idx}:v]overlay={bx}:{by}[vfinal]")
            cur_v = "[vfinal]"

        # Audio filtergraph
        has_audio = before_report.audio.has_audio
        a_chain: List[str] = []
        if has_audio:
            for sp in risky_spans:
                a_chain.append(f"volume=enable='between(t,{sp.start_sec:.2f},{sp.end_sec:.2f})':volume=0.03")
            if risky_spans:
                applied_actions.append(
                    f"Tự động giảm âm lượng (mute 97%) {len(risky_spans)} đoạn lời thoại chứa tuyên bố vi phạm/giá mồi"
                )
            if opts.refresh_fingerprint:
                a_chain.append("atempo=1.0309")

        if has_audio and a_chain:
            v_filters.append(f"[0:a]{','.join(a_chain)}[afinal]")
            audio_map = "[afinal]"
        elif has_audio:
            audio_map = "0:a?"
        else:
            audio_map = None

        cmd.extend(["-filter_complex", ";".join(v_filters), "-map", cur_v])
        if audio_map is not None:
            cmd.extend(["-map", audio_map])

        if opts.strip_metadata:
            cmd.extend(["-map_metadata", "-1", "-map_chapters", "-1"])
            applied_actions.append("Xóa sạch metadata/tag công cụ AI trong container MP4")

        cmd.extend(["-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p"])
        if audio_map is not None:
            cmd.extend(["-c:a", "aac", "-b:a", "128k", "-ar", "44100"])
        cmd.extend(["-movflags", "+faststart", str(out_file)])

        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=180)
    finally:
        import shutil

        shutil.rmtree(tmp_dir, ignore_errors=True)

    after_report: Optional[AuditReport] = None
    if opts.re_audit:
        # If disclosure badge was burned in and OCR is disabled in fast mode, treat disclosure as satisfied
        eff_declared = declared_aigc_toggle or (should_badge and not enable_ocr)
        after_report = audit_video(
            str(out_file),
            declared_aigc_toggle=eff_declared,
            enable_asr=enable_asr,
            enable_ocr=enable_ocr,
            chr_score=chr_score,
            risk_mode=risk_mode,
            artifact_dir=artifact_dir,
        )

    after_ids = {f.rule_id for f in after_report.findings} if after_report else set()
    resolved = sorted(before_ids - after_ids) if after_report else []
    remaining = sorted(after_ids) if after_report else []

    manual_notes: List[str] = []
    if "AIGC-03" in remaining or "UNENG-01" in remaining:
        manual_notes.append(
            "Vẫn còn cảnh báo Nội dung không tương tác / Low-Quality AIGC: hãy giữ ảnh tĩnh <50% màn hình, không che mặt người nói, và nạp thêm 1–2 clip quay sản phẩm thật (3–5s)."
        )
    if "AIGC-04" in remaining:
        manual_notes.append("Lỗi sai lệch sản phẩm (AIGC-04) cần thay thế bằng cảnh quay sản phẩm thực tế khớp giỏ hàng.")
    if "AIGC-05" in remaining:
        manual_notes.append("Lỗi avatar/mạo danh chuyên gia (AIGC-05) cần thay kịch bản và nhân vật minh họa hợp lệ.")
    if before_report.is_aigc_present:
        manual_notes.append("Khi tải bản video đã sửa lên TikTok Shop, vẫn nên gạt bật công tắc 'Nội dung do AI tạo' ở màn hình đăng để đạt độ an toàn tối đa.")

    return RemediationResult(
        source_filename=before_report.video_filename,
        output_video_path=str(out_file),
        output_filename=out_file.name,
        applied_actions=applied_actions or ["Chuẩn hóa định dạng MP4 sạch (H.264 yuv420p, xóa metadata)."],
        muted_audio_spans=risky_spans,
        inserted_real_clip_windows=inserted_windows,
        before_risk_score=before_report.risk_score,
        after_risk_score=after_report.risk_score if after_report else before_report.risk_score,
        before_status=before_report.overall_status,
        after_status=after_report.overall_status if after_report else before_report.overall_status,
        resolved_rule_ids=resolved,
        remaining_rule_ids=remaining,
        manual_actions_remaining_vi=manual_notes,
        before_report=before_report,
        after_report=after_report,
    )
