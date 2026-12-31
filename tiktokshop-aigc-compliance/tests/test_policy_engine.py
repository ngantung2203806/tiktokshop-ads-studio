"""Tests for Vietnamese text compliance analyzer and TikTok Shop policy engine."""

from tiktokshop_guard.extractors.text_analyzer import analyze_text_signals
from tiktokshop_guard.policies.engine import evaluate_policy_compliance
from tiktokshop_guard.schemas import (
    AudioSignals,
    DelogoRegion,
    MLPrediction,
    MetadataSignals,
    OcrEntry,
    TranscriptSegment,
    VisualSignals,
)


def test_text_analyzer_safe_range_vs_hardcoded_price():
    txt_safe = analyze_text_signals(
        transcript_segments=[TranscriptSegment(start_sec=0.0, end_sec=3.0, text="Áo phom rộng chỉ hơn 100K, bấm giỏ hàng góc trái nha.")],
        full_transcript="Áo phom rộng chỉ hơn 100K, bấm giỏ hàng góc trái nha.",
        detected_language="vi",
        asr_engine="test",
        ocr_entries=[OcrEntry(timestamp_sec=1.0, text="CHỈ HƠN 100K · NHẤN GIỎ HÀNG", region="safe_zone")],
        full_ocr_text="CHỈ HƠN 100K · NHẤN GIỎ HÀNG",
        ocr_engine="test",
    )
    assert len(txt_safe.cta_keywords_found) >= 1
    assert len(txt_safe.price_mentions_found) >= 1
    assert txt_safe.hardcoded_price_hits == []

    txt_risky = analyze_text_signals(
        transcript_segments=[],
        full_transcript="Thuốc trị dứt điểm nám, hiệu quả 100%, giá 135.477đ chỉ hôm nay!",
        detected_language="vi",
        asr_engine="test",
        ocr_entries=[],
        full_ocr_text="Kling AI",
        ocr_engine="test",
    )
    assert len(txt_risky.medical_claim_hits) >= 1
    assert len(txt_risky.exaggerated_claim_hits) >= 1
    assert len(txt_risky.hardcoded_price_hits) >= 1
    assert "Kling AI" in txt_risky.external_platform_watermarks


def test_policy_engine_compliant_disclosed_ai_vs_undisclosed():
    meta = MetadataSignals(duration_sec=24.0, width=1080, height=1920, is_vertical_9_16=True)
    vis = VisualSignals(
        sampled_frames_count=36,
        scene_cut_count=8,
        scene_cut_rate_per_min=20.0,
        static_frame_ratio=0.10,
        affine_ken_burns_ratio=0.25,
        organic_motion_ratio=0.45,
        ai_visual_likelihood=0.25,
    )
    aud = AudioSignals(
        has_audio=True,
        estimated_tts_probability=0.82,
        pause_regularity_score=0.78,
        spectral_rolloff_hz=11800.0,
    )
    txt = analyze_text_signals(
        transcript_segments=[],
        full_transcript="Mẫu áo khoét chữ V phom rộng cực đẹp, nhấn giỏ hàng góc trái để xem size nhé.",
        detected_language="vi",
        asr_engine="test",
        ocr_entries=[],
        full_ocr_text="CHỈ HƠN 100K · GIỎ HÀNG GÓC TRÁI",
        ocr_engine="test",
    )
    ml = MLPrediction(
        is_tiktokshop_promo=True,
        tiktokshop_promo_prob=0.92,
        aigc_detected=True,
        aigc_probability=0.85,
        policy_violation_prob=0.12,
    )

    # With declared_aigc_toggle=True: should be SAFE without AIGC-01
    is_promo, _, is_aigc, _, status_ok, risk_ok, pts_ok, _, findings_ok, _ = evaluate_policy_compliance(
        meta, vis, aud, txt, ml, declared_aigc_toggle=True
    )
    assert is_promo is True
    assert is_aigc is True
    assert status_ok == "SAFE"
    assert risk_ok < 30
    assert pts_ok == (0, 0)
    assert not any(f.rule_id == "AIGC-01" for f in findings_ok)

    # Without disclosure and with static slideshow + delogo: must trigger AIGC-01, AIGC-02, AIGC-03
    vis_bad = vis.model_copy(
        update={
            "static_frame_ratio": 0.45,
            "affine_ken_burns_ratio": 0.40,
            "organic_motion_ratio": 0.08,
            "delogo_suspect_regions": [
                DelogoRegion(x=570, y=1130, width=60, height=60, corner_label="bottom-center", deficit_score=0.79)
            ],
        }
    )
    ml_bad = ml.model_copy(update={"policy_violation_prob": 0.88})
    _, _, _, _, status_bad, risk_bad, pts_bad, _, findings_bad, _ = evaluate_policy_compliance(
        meta, vis_bad, aud, txt, ml_bad, declared_aigc_toggle=False
    )
    rule_ids = {f.rule_id for f in findings_bad}
    assert {"AIGC-01", "AIGC-02", "AIGC-03"}.issubset(rule_ids)
    assert status_bad in ("HIGH_RISK", "CRITICAL")
    assert risk_bad >= 60
    assert pts_bad[1] >= 8
