"""End-to-end Hybrid Audit Pipeline orchestrating extractors, ML models, risk tiers, rules, and Cloud LLM."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from .extractors import (
    analyze_text_signals,
    extract_asr_signals,
    extract_audio_signals,
    extract_metadata_signals,
    extract_ocr_signals,
    extract_visual_signals,
)
from .llm import run_cloud_deep_audit
from .ml import build_feature_dict, predict_from_features
from .policies import classify_remediation_plan, evaluate_policy_compliance, resolve_risk_mode
from .schemas import AuditReport, GeminiDeepAudit, OcrEntry


def _check_face_overlay_occlusion(
    face_bbox: Optional[Tuple[float, float, float, float]],
    ocr_entries: List[OcrEntry],
) -> bool:
    """Check if static/text overlays overlap significantly (>=20%) with detected face/portrait ROI."""
    if face_bbox is None or not ocr_entries:
        return False
    fx0, fy0, fx1, fy1 = face_bbox
    face_area = max(1e-5, (fx1 - fx0) * (fy1 - fy0))
    covered_area = 0.0
    for entry in ocr_entries:
        if entry.bbox_norm is None:
            continue
        ox0, oy0, ox1, oy1 = entry.bbox_norm
        ix0, iy0 = max(fx0, ox0), max(fy0, oy0)
        ix1, iy1 = min(fx1, ox1), min(fy1, oy1)
        if ix1 > ix0 and iy1 > iy0:
            covered_area += (ix1 - ix0) * (iy1 - iy0)
    # Average across frames by checking peak or cumulative normalized overlap
    return (covered_area / face_area) >= 0.28


def audit_video(
    video_path: str,
    declared_aigc_toggle: bool = False,
    enable_asr: bool = True,
    enable_ocr: bool = True,
    whisper_model: Optional[str] = None,
    gemini_api_key: Optional[str] = None,
    gemini_model: str = "gemini-4-hydrogen",
    use_gemini: bool = False,
    llm_provider: str = "auto",
    openai_api_key: Optional[str] = None,
    openai_model: Optional[str] = None,
    chr_score: int = 200,
    risk_mode: str = "auto",
    artifact_dir: Optional[Path] = None,
) -> AuditReport:
    """Analyze a local MP4 video for TikTok Shop promotional classification & AIGC compliance."""
    abs_path = os.path.abspath(video_path)
    if not os.path.exists(abs_path):
        raise FileNotFoundError(f"Không tìm thấy file video: {abs_path}")

    active_risk_mode = resolve_risk_mode(chr_score=chr_score, requested_mode=risk_mode)

    # 1. Container & Metadata extraction
    metadata = extract_metadata_signals(abs_path)

    # 2. Visual forensics & keyframes
    visual, keyframe_bgrs = extract_visual_signals(abs_path)

    # 3. Audio forensics & 16kHz waveform
    audio, audio_16k = extract_audio_signals(abs_path)

    # 4. Vietnamese/English ASR & OCR
    transcript_segs, full_transcript, detected_lang, asr_engine = extract_asr_signals(
        audio_16k, model_size=whisper_model, enabled=enable_asr
    )
    ocr_entries, full_ocr_text, ocr_engine = extract_ocr_signals(
        keyframe_bgrs, keyframe_previews=visual.sampled_keyframes, enabled=enable_ocr
    )

    if _check_face_overlay_occlusion(visual.face_bbox_norm, ocr_entries):
        visual.face_occluded_by_overlay = True

    text_signals = analyze_text_signals(
        transcript_segments=transcript_segs,
        full_transcript=full_transcript,
        detected_language=detected_lang,
        asr_engine=asr_engine,
        ocr_entries=ocr_entries,
        full_ocr_text=full_ocr_text,
        ocr_engine=ocr_engine,
    )

    # 5. Build 34-feature vector & run local ML ensemble
    feature_dict = build_feature_dict(
        metadata=metadata,
        visual=visual,
        audio=audio,
        text=text_signals,
        declared_aigc_toggle=declared_aigc_toggle,
    )
    ml_pred = predict_from_features(feature_dict, artifact_dir=artifact_dir)

    # 6. Optional Cloud Multimodal deep audit (Gemini or OpenAI Vision)
    resolved_provider = llm_provider.lower().strip()
    if use_gemini and resolved_provider in ("none", "auto"):
        resolved_provider = "gemini"
    elif openai_api_key and openai_api_key.strip() and resolved_provider in ("none", "auto"):
        resolved_provider = "openai"
    elif gemini_api_key and gemini_api_key.strip() and resolved_provider in ("none", "auto"):
        resolved_provider = "gemini"
    elif not use_gemini and resolved_provider == "auto" and not (openai_api_key or gemini_api_key):
        # Do not silently invoke cloud calls unless explicitly requested via use_gemini/llm_provider
        resolved_provider = "none"

    gemini_audit: Optional[GeminiDeepAudit] = run_cloud_deep_audit(
        provider=resolved_provider,
        video_path=abs_path,
        metadata=metadata,
        visual=visual,
        text=text_signals,
        declared_aigc_toggle=declared_aigc_toggle,
        gemini_api_key=gemini_api_key,
        gemini_model=gemini_model,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
    )

    # 7. Policy Compliance Evaluation (risk-tiered by CHR score)
    (
        is_promo,
        promo_conf,
        is_aigc,
        aigc_conf,
        overall_status,
        risk_score,
        pts_range,
        chr_summary,
        findings,
        checklist,
    ) = evaluate_policy_compliance(
        metadata=metadata,
        visual=visual,
        audio=audio,
        text=text_signals,
        ml_pred=ml_pred,
        declared_aigc_toggle=declared_aigc_toggle,
        gemini_audit=gemini_audit,
        chr_score=chr_score,
        risk_mode=active_risk_mode,
    )

    remediation_tier, auto_fixable = classify_remediation_plan(findings)
    if gemini_audit and gemini_audit.enabled and not gemini_audit.error:
        mode = "hybrid_openai" if gemini_audit.provider == "openai" else "hybrid_gemini"
    else:
        mode = "local_ml"

    return AuditReport(
        video_filename=os.path.basename(abs_path),
        video_path=abs_path,
        analyzed_at=datetime.now(timezone.utc).isoformat(),
        analysis_mode=mode,  # type: ignore[arg-type]
        declared_aigc_toggle=declared_aigc_toggle,
        chr_score=max(0, min(200, int(chr_score))),
        risk_mode=active_risk_mode,
        is_tiktokshop_promo=is_promo,
        tiktokshop_promo_confidence=promo_conf,
        is_aigc_present=is_aigc,
        aigc_confidence=aigc_conf,
        overall_status=overall_status,
        risk_score=risk_score,
        estimated_violation_points_range=pts_range,
        chr_impact_summary_vi=chr_summary,
        remediation_tier=remediation_tier,
        auto_fixable_rules=auto_fixable,
        metadata=metadata,
        visual=visual,
        audio=audio,
        text=text_signals,
        ml_prediction=ml_pred,
        findings=findings,
        action_checklist_vi=checklist,
        gemini_audit=gemini_audit,
        feature_vector=feature_dict,
    )
