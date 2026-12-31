"""Deterministic + ML-calibrated TikTok Shop AIGC & Affiliate Policy Compliance Engine."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..schemas import (
    AudioSignals,
    ComplianceFinding,
    GeminiDeepAudit,
    MLPrediction,
    MetadataSignals,
    OverallStatus,
    RemediationTier,
    RiskMode,
    TextSignals,
    VisualSignals,
)

CATALOG_PATH = Path(__file__).resolve().parent / "policy_catalog.json"

SEVERITY_BASE_WEIGHT = {
    "critical": 44.0,
    "high": 30.0,
    "medium": 18.0,
    "low": 8.0,
}

RISK_MODE_PROFILES: Dict[RiskMode, Dict[str, float]] = {
    "standard": {
        "aigc_thr": 0.50,
        "tts_thr": 0.62,
        "static_kb_thr": 0.56,
        "organic_min": 0.26,
        "score_mult": 1.00,
        "high_floor": 38.0,
    },
    "strict": {
        "aigc_thr": 0.43,
        "tts_thr": 0.52,
        "static_kb_thr": 0.46,
        "organic_min": 0.30,
        "score_mult": 1.16,
        "high_floor": 48.0,
    },
    "recovery": {
        "aigc_thr": 0.36,
        "tts_thr": 0.45,
        "static_kb_thr": 0.38,
        "organic_min": 0.35,
        "score_mult": 1.30,
        "high_floor": 60.0,
    },
}

AUTO_FIXABLE_RULES = {"AIGC-01", "AIGC-02", "MKT-01", "MKT-02", "MKT-03", "MKT-04"}
SEMI_AUTO_CLIP_RULES = {"AIGC-03", "UNENG-01"}
MANUAL_ONLY_RULES = {"AIGC-04", "AIGC-05"}


def resolve_risk_mode(chr_score: int = 200, requested_mode: str = "auto") -> RiskMode:
    """Choose protection strictness from explicit mode or current TikTok Shop CHR score (0..200)."""
    if requested_mode in ("standard", "strict", "recovery"):
        return requested_mode  # type: ignore[return-value]
    if chr_score < 120:
        return "recovery"
    if chr_score < 160:
        return "strict"
    return "standard"


def classify_remediation_plan(findings: List[ComplianceFinding]) -> Tuple[RemediationTier, List[str]]:
    """Determine highest intervention tier needed and which rule IDs can be auto-remediated."""
    if not findings:
        return "none", []
    ids = [f.rule_id for f in findings]
    auto_ids = sorted({rid for rid in ids if rid in AUTO_FIXABLE_RULES})
    if any(rid in MANUAL_ONLY_RULES for rid in ids):
        return "manual_or_appeal", auto_ids
    if any(rid in SEMI_AUTO_CLIP_RULES for rid in ids):
        return "semi_auto_clip", auto_ids
    return "auto_fix", auto_ids


@lru_cache(maxsize=1)
def load_policy_catalog() -> Dict[str, Any]:
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _rule_lookup() -> Dict[str, Dict[str, Any]]:
    catalog = load_policy_catalog()
    return {r["rule_id"]: r for r in catalog.get("rules", [])}


def _make_finding(
    rule_id: str,
    confidence: float,
    evidence_text: str,
    evidence_source: str,
    timestamp_sec: Optional[float] = None,
    override_severity: Optional[str] = None,
    override_remediation: Optional[str] = None,
) -> ComplianceFinding:
    rule = _rule_lookup()[rule_id]
    pts = rule.get("points_impact", [2, 6])
    return ComplianceFinding(
        rule_id=rule_id,
        category=rule["category"],
        title_vi=rule["title_vi"],
        severity=override_severity or rule["severity"],
        confidence=round(float(max(0.0, min(1.0, confidence))), 3),
        timestamp_sec=timestamp_sec,
        evidence_text=evidence_text,
        evidence_source=evidence_source,  # type: ignore[arg-type]
        estimated_points_min=int(pts[0]),
        estimated_points_max=int(pts[1]),
        remediation_vi=override_remediation or rule["remediation_vi"],
    )


def evaluate_policy_compliance(
    metadata: MetadataSignals,
    visual: VisualSignals,
    audio: AudioSignals,
    text: TextSignals,
    ml_pred: MLPrediction,
    declared_aigc_toggle: bool = False,
    gemini_audit: Optional[GeminiDeepAudit] = None,
    chr_score: int = 200,
    risk_mode: str = "auto",
) -> Tuple[
    bool,
    float,
    bool,
    float,
    OverallStatus,
    int,
    Tuple[int, int],
    str,
    List[ComplianceFinding],
    List[str],
]:
    """Fuse local signals, ML predictions, risk tier profile, and optional Gemini findings into a verdict."""
    active_mode = resolve_risk_mode(chr_score=chr_score, requested_mode=risk_mode)
    prof = RISK_MODE_PROFILES[active_mode]
    # 1. Determine TikTok Shop marketing classification
    promo_signals = 0.0
    if text.cta_keywords_found:
        promo_signals += 0.30
    if len(text.promo_keywords_found) >= 2:
        promo_signals += 0.25
    elif len(text.promo_keywords_found) == 1:
        promo_signals += 0.12
    if text.price_mentions_found:
        promo_signals += 0.15
    if metadata.is_vertical_9_16:
        promo_signals += 0.10

    promo_conf = 0.65 * ml_pred.tiktokshop_promo_prob + 0.35 * min(1.0, promo_signals)
    if gemini_audit and gemini_audit.enabled and gemini_audit.is_tiktokshop_marketing is not None:
        g_val = 1.0 if gemini_audit.is_tiktokshop_marketing else 0.0
        promo_conf = 0.60 * promo_conf + 0.40 * g_val
    promo_conf = round(float(max(0.0, min(1.0, promo_conf))), 4)
    is_promo = promo_conf >= 0.48 or (len(text.cta_keywords_found) > 0 and len(text.promo_keywords_found) > 0)

    # 2. Determine AIGC presence confidence
    tts_cue = audio.estimated_tts_probability if audio.has_audio else 0.0
    meta_cue = 1.0 if (metadata.has_c2pa_manifest or metadata.detected_ai_tools) else 0.0
    vis_cue = visual.ai_visual_likelihood
    aigc_heuristic = max(tts_cue * 0.90, vis_cue * 0.90, meta_cue * 0.95)
    aigc_conf = 0.55 * ml_pred.aigc_probability + 0.45 * aigc_heuristic
    if gemini_audit and gemini_audit.enabled and gemini_audit.aigc_visual_elements:
        aigc_conf = max(aigc_conf, 0.78)
    aigc_conf = round(float(max(0.0, min(1.0, aigc_conf))), 4)
    is_aigc = aigc_conf >= prof["aigc_thr"] or tts_cue >= prof["tts_thr"] or meta_cue >= 0.90

    findings: List[ComplianceFinding] = []

    # Rule AIGC-01: Undisclosed AI content
    has_onscreen_disclosure = len(text.ai_disclosure_text_hits) > 0 or (
        bool(gemini_audit and gemini_audit.enabled and gemini_audit.ai_disclosure_visible_in_video)
    )
    if is_aigc and not declared_aigc_toggle and not has_onscreen_disclosure:
        reasons: List[str] = []
        if tts_cue >= 0.55:
            reasons.append(f"giọng đọc nghi vấn AI TTS ({tts_cue:.0%})")
        if vis_cue >= 0.45:
            reasons.append(f"tín hiệu hình ảnh AI ({vis_cue:.0%})")
        if metadata.detected_ai_tools:
            reasons.append(f"metadata công cụ: {', '.join(metadata.detected_ai_tools)}")
        if metadata.has_c2pa_manifest:
            reasons.append("chứa C2PA Content Credentials")
        if gemini_audit and gemini_audit.aigc_visual_elements:
            reasons.append("Gemini ghi nhận: " + "; ".join(gemini_audit.aigc_visual_elements[:2]))
        if not reasons:
            reasons.append(f"xác suất tổng hợp AI đạt {aigc_conf:.0%}")

        findings.append(
            _make_finding(
                "AIGC-01",
                confidence=max(0.65, aigc_conf),
                evidence_text="Phát hiện yếu tố AI (" + ", ".join(reasons) + ") nhưng chưa thấy nhãn khai báo trên video và chưa bật công tắc AI-generated content.",
                evidence_source="audio" if tts_cue >= vis_cue else "visual",
            )
        )

    # Rule AIGC-02: Watermark removal / delogo box or tool metadata trace
    if visual.delogo_suspect_regions:
        locs = ", ".join(f"{r.corner_label} ({r.width}x{r.height}px)" for r in visual.delogo_suspect_regions[:3])
        findings.append(
            _make_finding(
                "AIGC-02",
                confidence=0.82,
                evidence_text=f"Phát hiện vùng làm mờ tĩnh nghi vấn xóa watermark (delogo/inpaint) tại: {locs}.",
                evidence_source="visual",
            )
        )
    elif metadata.detected_ai_tools and not declared_aigc_toggle:
        findings.append(
            _make_finding(
                "AIGC-02",
                confidence=0.72,
                evidence_text=f"File container còn lưu chữ ký công cụ AI ({', '.join(metadata.detected_ai_tools)}), nền tảng có thể tự quét C2PA/metadata để gắn cờ nếu không khai báo.",
                evidence_source="metadata",
                override_severity="low",
            )
        )

    # Rule AIGC-03: Low-Quality AIGC (static / Ken Burns slideshow + TTS, low organic motion)
    static_plus_kb = visual.static_frame_ratio + visual.affine_ken_burns_ratio
    if is_aigc and static_plus_kb >= prof["static_kb_thr"] and visual.organic_motion_ratio < prof["organic_min"]:
        findings.append(
            _make_finding(
                "AIGC-03",
                confidence=min(0.95, 0.55 + 0.40 * static_plus_kb),
                evidence_text=(
                    f"Tỷ lệ khung tĩnh ({visual.static_frame_ratio:.0%}) + zoom/pan trên ảnh tĩnh ({visual.affine_ken_burns_ratio:.0%}) "
                    f"cao trong khi chuyển động thực tế chỉ đạt {visual.organic_motion_ratio:.0%}, dễ bị quét 'Low Quality AIGC'."
                ),
                evidence_source="visual",
            )
        )

    # Rule UNENG-01: Non-Interactive / Low-Quality Content (TikTok Seller University VN Policy 09/12/2026)
    uneng_reasons: List[str] = []
    if visual.spatial_static_area_ratio >= 0.50 and visual.organic_motion_ratio < 0.35:
        uneng_reasons.append(f"vùng tĩnh/ảnh đứng yên chiếm {visual.spatial_static_area_ratio:.0%} màn hình (ngưỡng an toàn <50%)")
    if visual.face_occluded_by_overlay:
        uneng_reasons.append("lớp phủ ảnh/chữ che khuất vùng khuôn mặt người xuất hiện")
    if visual.loop_repetition_ratio >= 0.45:
        uneng_reasons.append(f"phát hiện khung hình/GIF phát lặp chu kỳ ({visual.loop_repetition_ratio:.0%})")
    if visual.split_screen_static_detected:
        uneng_reasons.append("bố cục chia màn hình giữ ảnh/chữ tĩnh cạnh cảnh quay riêng biệt")
    if gemini_audit and gemini_audit.enabled and gemini_audit.unrelated_background_footage:
        uneng_reasons.append("cảnh quay nền không liên quan trực tiếp đến sản phẩm")
    if text.screen_recording_hits:
        uneng_reasons.append("dấu hiệu ảnh chụp/bản ghi màn hình (" + ", ".join(text.screen_recording_hits) + ")")
    if audio.has_audio and audio.speech_duration_ratio < 0.12 and text.transcript_word_count < 6:
        uneng_reasons.append("thiếu lời nói giới thiệu sản phẩm (chỉ có nhạc nền/im lặng)")
    elif not audio.has_audio:
        uneng_reasons.append("video không có âm thanh/lời thuyết minh")
    elif tts_cue >= 0.65 and visual.face_frame_ratio < 0.12 and visual.organic_motion_ratio < 0.32:
        uneng_reasons.append("giọng đọc máy tính TTS kết hợp thiếu người thật/demo trực tiếp")
    if text.profanity_hits:
        uneng_reasons.append("ngôn từ thô tục/xúc phạm (" + ", ".join(text.profanity_hits) + ")")
    if gemini_audit and gemini_audit.enabled and gemini_audit.offensive_or_inappropriate_visual:
        uneng_reasons.append("cử chỉ hoặc hình ảnh phản cảm/xúc phạm")

    if uneng_reasons:
        uneng_sev = (
            "critical"
            if len(uneng_reasons) >= 3
            else ("high" if (len(uneng_reasons) >= 2 or text.profanity_hits) else "medium")
        )
        findings.append(
            _make_finding(
                "UNENG-01",
                confidence=min(0.96, 0.68 + 0.08 * len(uneng_reasons)),
                evidence_text="Vi phạm tiêu chí 'Nội dung không tương tác': " + "; ".join(uneng_reasons) + ".",
                evidence_source="visual" if not text.profanity_hits else "asr",
                override_severity=uneng_sev,
            )
        )

    # Rule AIGC-04: Product representation distortion / lack of real product footage
    if (
        is_aigc
        and is_promo
        and (
            (visual.temporal_flicker_score >= 0.55 and visual.fft_high_freq_decay >= 0.58 and visual.organic_motion_ratio < 0.22)
            or (gemini_audit and gemini_audit.enabled and gemini_audit.has_real_product_footage is False)
        )
    ):
        ev = (
            gemini_audit.product_consistency_risk_vi
            if (gemini_audit and gemini_audit.product_consistency_risk_vi)
            else "Hình ảnh có độ mịn/nhiễu biến thiên kiểu video sinh hoàn toàn bởi AI, thiếu cảnh quay sản phẩm thực tế rõ nét."
        )
        findings.append(
            _make_finding(
                "AIGC-04",
                confidence=0.76,
                evidence_text=ev,
                evidence_source="gemini" if (gemini_audit and gemini_audit.enabled) else "visual",
            )
        )

    # Rule AIGC-05: Fake AI expert / uncanny avatar reviewer
    if text.fake_authority_hits or (
        visual.face_frame_ratio >= 0.25 and visual.face_blur_anomaly_score >= 0.52 and tts_cue >= 0.58
    ):
        ev_parts = []
        if text.fake_authority_hits:
            ev_parts.append("lời thoại/chữ nhắc danh xưng chuyên gia: " + ", ".join(text.fake_authority_hits))
        if visual.face_blur_anomaly_score >= 0.52:
            ev_parts.append(f"khuôn mặt có độ mịn/lọc bất thường ({visual.face_blur_anomaly_score:.2f}) kết hợp giọng AI TTS")
        findings.append(
            _make_finding(
                "AIGC-05",
                confidence=0.78 if text.fake_authority_hits else 0.66,
                evidence_text="Dấu hiệu avatar AI hoặc mạo danh chuyên gia: " + "; ".join(ev_parts),
                evidence_source="asr" if text.fake_authority_hits else "visual",
            )
        )

    # Rule MKT-01: Medical / exaggerated claims
    if text.medical_claim_hits or text.exaggerated_claim_hits:
        hits = text.medical_claim_hits + text.exaggerated_claim_hits
        findings.append(
            _make_finding(
                "MKT-01",
                confidence=0.90 if text.medical_claim_hits else 0.80,
                evidence_text="Phát hiện từ ngữ cam kết y tế hoặc thổi phồng công dụng: " + ", ".join(hits),
                evidence_source="asr" if text.full_transcript else "ocr",
            )
        )

    # Rule MKT-02: Hardcoded exact / bait price mismatch risk
    if text.hardcoded_price_hits:
        findings.append(
            _make_finding(
                "MKT-02",
                confidence=0.78,
                evidence_text="Phát hiện chốt giá lẻ/giá mồi cố định (" + ", ".join(text.hardcoded_price_hits) + "), dễ bị đánh lỗi sai lệch giá nếu flash sale/voucher thay đổi.",
                evidence_source="ocr" if text.full_ocr_text else "asr",
            )
        )

    # Rule MKT-03: Sensationalist / tragedy manipulation
    if text.sensational_hits:
        findings.append(
            _make_finding(
                "MKT-03",
                confidence=0.82,
                evidence_text="Phát hiện yếu tố kịch tính/thao túng tâm lý ép mua: " + ", ".join(text.sensational_hits),
                evidence_source="asr",
            )
        )

    # Rule MKT-04: External platform watermarks / unoriginal
    if text.external_platform_watermarks:
        findings.append(
            _make_finding(
                "MKT-04",
                confidence=0.85,
                evidence_text="Phát hiện tên/watermark công cụ hoặc nền tảng khác trong khung hình/văn bản: " + ", ".join(text.external_platform_watermarks),
                evidence_source="ocr",
            )
        )

    # Merge Gemini multimodal violations if available
    if gemini_audit and gemini_audit.enabled and gemini_audit.violations:
        existing_ids = {f.rule_id for f in findings}
        valid_catalog = _rule_lookup()
        for gv in gemini_audit.violations:
            if gv.rule_id not in valid_catalog:
                continue
            # Respect user's platform toggle for AIGC-01 if confirmed
            if gv.rule_id == "AIGC-01" and (declared_aigc_toggle or has_onscreen_disclosure):
                continue
            if gv.rule_id in existing_ids:
                for f in findings:
                    if f.rule_id == gv.rule_id:
                        f.evidence_text += f" | Gemini: {gv.evidence_vi}"
                        if f.timestamp_sec is None and gv.timestamp_sec is not None:
                            f.timestamp_sec = gv.timestamp_sec
                        f.confidence = max(f.confidence, 0.85)
            else:
                findings.append(
                    _make_finding(
                        gv.rule_id,
                        confidence=0.84,
                        evidence_text=gv.evidence_vi,
                        evidence_source="gemini",
                        timestamp_sec=gv.timestamp_sec,
                        override_severity=gv.severity,
                        override_remediation=gv.fix_vi,
                    )
                )
                existing_ids.add(gv.rule_id)

    # 3. Compute overall risk score (0..100) and estimated violation points
    if findings:
        rule_score = 0.0
        for idx, f in enumerate(sorted(findings, key=lambda x: SEVERITY_BASE_WEIGHT[x.severity], reverse=True)):
            decay = 1.0 if idx == 0 else (0.78 if idx == 1 else 0.58)
            rule_score += SEVERITY_BASE_WEIGHT[f.severity] * f.confidence * decay
        rule_score = min(98.0, rule_score * prof["score_mult"])
        blended_score = 0.78 * rule_score + 0.22 * (ml_pred.policy_violation_prob * 100.0)
        # Ensure overall risk score never undercuts the highest active finding severity
        severities = {f.severity for f in findings}
        sev_floor = (
            65.0
            if "critical" in severities
            else (prof["high_floor"] if "high" in severities else (30.0 if "medium" in severities else 12.0))
        )
        risk_score = int(round(max(sev_floor, min(100.0, blended_score))))
    else:
        # Clean video: cap low risk based purely on ML soft prior
        risk_score = int(round(min(24.0, ml_pred.policy_violation_prob * 26.0 * prof["score_mult"])))

    # If it's clearly NOT a TikTok Shop promotional video and has no risky claims, moderate commercial risk
    if not is_promo and not findings:
        risk_score = min(risk_score, 15)

    # Estimate CHR violation points impact
    if not findings or risk_score < 30:
        pts_range = (0, 0)
    else:
        min_pts = max(f.estimated_points_min for f in findings)
        max_pts = min(24, sum(f.estimated_points_max for f in findings[:2]))
        pts_range = (min_pts, max(min_pts, max_pts))

    if risk_score >= 80:
        overall_status: OverallStatus = "CRITICAL"
        chr_summary = (
            f"Rủi ro rất cao ({pts_range[0]}–{pts_range[1]} điểm vi phạm): Video có dấu hiệu vi phạm nặng chính sách TikTok Shop "
            "và dễ bị gỡ video, khóa giỏ hàng hoặc hạn chế tiếp thị liên kết."
        )
    elif risk_score >= 60:
        overall_status = "HIGH_RISK"
        chr_summary = (
            f"Rủi ro cao ({pts_range[0]}–{pts_range[1]} điểm vi phạm): Dễ bị hệ thống tự động gắn cờ AIGC/bán hàng và hạn chế giỏ hàng 3–7 ngày."
        )
    elif risk_score >= 30:
        overall_status = "WARNING"
        chr_summary = (
            f"Cần lưu ý ({pts_range[0]}–{pts_range[1]} điểm tiềm ẩn): Nên xử lý các cảnh báo (ví dụ bật nhãn AI / sửa câu chữ) để tránh bóp tương tác."
        )
    else:
        overall_status = "SAFE"
        if is_aigc and (declared_aigc_toggle or has_onscreen_disclosure):
            chr_summary = "An toàn (0 điểm): Video sử dụng AI có kiểm soát, đã khai báo minh bạch và không phát hiện lỗi thổi phồng hay sai lệch sản phẩm."
        elif is_aigc:
            chr_summary = "Tương đối an toàn (0 điểm), nhưng lưu ý luôn bật công tắc 'Nội dung do AI tạo' khi đăng nếu video có giọng/cảnh AI."
        else:
            chr_summary = "An toàn (0 điểm): Không phát hiện vi phạm chính sách AIGC hay nội dung tiếp thị TikTok Shop."

    # Build deduplicated actionable checklist
    checklist: List[str] = []
    if is_aigc and not declared_aigc_toggle and not has_onscreen_disclosure:
        checklist.append("BẮT BUỘC: Bật công tắc 'Nội dung do AI tạo' (AI-generated content) ở màn hình cài đặt trước khi bấm đăng trên TikTok.")
    elif is_aigc and declared_aigc_toggle:
        checklist.append("ĐẠT: Bạn đã chọn xác nhận bật nhãn 'Nội dung do AI tạo' khi đăng — giữ nguyên tùy chọn này trên TikTok.")

    for f in findings:
        if f.remediation_vi not in checklist:
            checklist.append(f"[{f.rule_id}] {f.remediation_vi}")

    if gemini_audit and gemini_audit.safe_script_rewrites_vi:
        for rw in gemini_audit.safe_script_rewrites_vi[:2]:
            checklist.append(f"[Gợi ý sửa lời thoại] {rw}")

    if not checklist:
        checklist.append("Giữ nguyên bố cục safe-zone TikTok và kiểm tra lại giá giỏ hàng thực tế ngay trước khi xuất bản.")

    return (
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
    )
