"""End-to-end tests for v2 upgrades: CHR risk tiers, Feedback Loop, Multi-Label ML, FFmpeg Auto-Fix, and Appeal Kit."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from tiktokshop_guard.appeal import generate_appeal_kit
from tiktokshop_guard.feedback import (
    append_feedback,
    delete_feedback,
    feedback_summary,
    list_feedback,
    parse_violation_ticket_text,
)
from tiktokshop_guard.ml import CATEGORY_KEYS, build_feature_dict, predict_from_features, train_and_save_models
from tiktokshop_guard.policies import evaluate_policy_compliance, resolve_risk_mode
from tiktokshop_guard.remediation import find_risky_audio_spans, remediate_video
from tiktokshop_guard.schemas import (
    AppealRequest,
    AudioSignals,
    MLPrediction,
    MetadataSignals,
    RemediationOptions,
    TextSignals,
    TranscriptSegment,
    VisualSignals,
)
from tiktokshop_guard.web import app as web_module
from tests.test_extractors import _make_synthetic_video


def test_chr_risk_tier_escalation():
    assert resolve_risk_mode(200, "auto") == "standard"
    assert resolve_risk_mode(140, "auto") == "strict"
    assert resolve_risk_mode(95, "auto") == "recovery"
    assert resolve_risk_mode(200, "recovery") == "recovery"

    meta = MetadataSignals(duration_sec=25.0, width=1080, height=1920, is_vertical_9_16=True)
    vis = VisualSignals(sampled_frames_count=30, static_frame_ratio=0.10, affine_ken_burns_ratio=0.15, organic_motion_ratio=0.55)
    aud = AudioSignals(has_audio=True, estimated_tts_probability=0.68)
    txt = TextSignals(promo_keywords_found=["phối đồ", "chất liệu"], cta_keywords_found=["giỏ hàng góc trái"])
    ml = MLPrediction(is_tiktokshop_promo=True, tiktokshop_promo_prob=0.88, aigc_detected=True, aigc_probability=0.70, policy_violation_prob=0.40)

    _, _, _, _, st_std, score_std, _, _, _, _ = evaluate_policy_compliance(meta, vis, aud, txt, ml, declared_aigc_toggle=False, chr_score=200)
    _, _, _, _, st_rec, score_rec, _, _, _, _ = evaluate_policy_compliance(meta, vis, aud, txt, ml, declared_aigc_toggle=False, chr_score=90)
    assert st_std == "WARNING"
    assert st_rec in ("HIGH_RISK", "CRITICAL")
    assert score_rec >= 60 and score_rec > score_std


def test_feedback_ticket_parser_store_and_weighted_ml(tmp_path):
    parsed = parse_violation_ticket_text(
        "Thông báo vi phạm: Video bị gỡ giỏ hàng và trừ 6 điểm vi phạm do Nội dung AI chất lượng thấp và Sản phẩm không khớp mô tả."
    )
    assert parsed.detected_points_deducted == 6
    assert "AIGC-03" in parsed.mapped_rule_ids
    assert "AIGC-04" in parsed.mapped_rule_ids
    assert parsed.suggested_outcome == "cart_removed"

    fb_file = tmp_path / "feedback.jsonl"
    sample_feats = build_feature_dict(
        MetadataSignals(duration_sec=20.0, is_vertical_9_16=True),
        VisualSignals(sampled_frames_count=30, static_frame_ratio=0.55, affine_ken_burns_ratio=0.35, organic_motion_ratio=0.05),
        AudioSignals(has_audio=True, estimated_tts_probability=0.85, spectral_rolloff_hz=11500.0),
        TextSignals(promo_keywords_found=["sản phẩm"], cta_keywords_found=["giỏ hàng"]),
    )
    rec1 = append_feedback(
        video_filename="bad_clip.mp4",
        tiktok_outcome="points_deducted",
        feature_vector=sample_feats,
        points_deducted=6,
        tiktok_reason_raw=parsed.raw_text,
        mapped_rule_ids=parsed.mapped_rule_ids,
        feedback_path=fb_file,
    )
    rec2 = append_feedback(
        video_filename="good_clip.mp4",
        tiktok_outcome="passed",
        feature_vector=sample_feats,
        points_deducted=0,
        mapped_rule_ids=[],
        feedback_path=fb_file,
    )
    assert len(list_feedback(feedback_path=fb_file)) == 2
    assert feedback_summary(feedback_path=fb_file)["total_points_deducted"] == 6

    model_dir = tmp_path / "models"
    metrics = train_and_save_models(
        n_samples=600,
        seed=21,
        feedback_path=fb_file,
        include_feedback_store=True,
        artifact_dir=model_dir,
    )
    assert metrics["real_feedback_samples"] == 2
    for ck in CATEGORY_KEYS:
        assert ck in metrics["category_models"]
        assert metrics["category_models"][ck]["test_roc_auc"] >= 0.85

    pred = predict_from_features(sample_feats, artifact_dir=model_dir)
    assert set(pred.category_risk_probs.keys()) == set(CATEGORY_KEYS)

    assert delete_feedback(rec1.feedback_id, feedback_path=fb_file) is True
    assert len(list_feedback(feedback_path=fb_file)) == 1
    assert list_feedback(feedback_path=fb_file)[0].feedback_id == rec2.feedback_id


def test_audio_span_finder_and_ffmpeg_auto_remediation(tmp_path):
    segs = [
        TranscriptSegment(start_sec=0.0, end_sec=3.0, text="Áo phom rộng cực đẹp cho nam."),
        TranscriptSegment(start_sec=3.2, end_sec=6.5, text="Kem này trị dứt điểm nám, hiệu quả 100% sau 1 đêm."),
        TranscriptSegment(start_sec=6.8, end_sec=9.0, text="Mua ngay hôm nay giá 135.477đ nhé!"),
    ]
    spans = find_risky_audio_spans(segs)
    assert len(spans) == 2
    assert spans[0].matched_rule_id == "MKT-01"
    assert spans[1].matched_rule_id == "MKT-02"

    src_mp4 = tmp_path / "violating.mp4"
    real_clip = tmp_path / "real_product.mp4"
    out_mp4 = tmp_path / "fixed.mp4"
    _make_synthetic_video(src_mp4, with_delogo_box=True, static_scene=True)
    _make_synthetic_video(real_clip, with_delogo_box=False, static_scene=False)

    model_dir = tmp_path / "models"
    train_and_save_models(n_samples=400, seed=17, artifact_dir=model_dir)

    res = remediate_video(
        video_path=str(src_mp4),
        output_path=str(out_mp4),
        options=RemediationOptions(
            strip_metadata=True,
            crop_corners=True,
            add_ai_disclosure_badge=True,
            mute_risky_audio=True,
            refresh_fingerprint=True,
            interleave_real_clips=True,
            re_audit=True,
        ),
        real_clip_paths=[str(real_clip)],
        enable_asr=False,
        enable_ocr=False,
        artifact_dir=model_dir,
    )
    assert Path(res.output_video_path).exists()
    assert len(res.inserted_real_clip_windows) == 1
    assert res.after_report is not None
    assert res.after_report.metadata.detected_ai_tools == []
    assert res.after_risk_score < res.before_risk_score
    assert "AIGC-01" in res.resolved_rule_ids
    assert "AIGC-02" in res.resolved_rule_ids


def test_appeal_kit_and_v2_fastapi_endpoints(tmp_path, monkeypatch):
    # Isolate feedback store & remediated output folder in tmp_path
    fb_file = tmp_path / "api_fb.jsonl"
    rem_dir = tmp_path / "remediated"
    rem_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("tiktokshop_guard.feedback.store.DEFAULT_FEEDBACK_PATH", fb_file)
    monkeypatch.setattr("tiktokshop_guard.web.app.DEFAULT_REMEDIATED_DIR", rem_dir)
    monkeypatch.setattr("tiktokshop_guard.remediation.fixer.DEFAULT_REMEDIATED_DIR", rem_dir)

    client = TestClient(web_module.app)

    # 1. Parse ticket text
    r_parse = client.post(
        "/api/feedback/parse-ticket",
        data={"ticket_text": "Trừ 4 điểm vi phạm vì Nội dung do AI tạo chưa gắn nhãn"},
    )
    assert r_parse.status_code == 200
    assert "AIGC-01" in r_parse.json()["mapped_rule_ids"]
    assert r_parse.json()["detected_points_deducted"] == 4

    # 2. Audit video with strict CHR mode
    mp4 = tmp_path / "api_vid.mp4"
    _make_synthetic_video(mp4, with_delogo_box=True, static_scene=True)
    with open(mp4, "rb") as f:
        r_aud = client.post(
            "/api/audit",
            files={"video": ("api_vid.mp4", f, "video/mp4")},
            data={"chr_score": "110", "risk_mode": "auto", "enable_asr": "false", "enable_ocr": "false"},
        )
    assert r_aud.status_code == 200
    audit_payload = r_aud.json()
    assert audit_payload["risk_mode"] == "recovery"
    assert audit_payload["chr_score"] == 110

    # 3. Submit feedback using feature_vector_json (without retrain for speed)
    r_fb = client.post(
        "/api/feedback",
        data={
            "tiktok_outcome": "points_deducted",
            "points_deducted": "4",
            "tiktok_reason_raw": "Chưa gắn nhãn AI",
            "mapped_rule_ids": "AIGC-01",
            "video_filename": "api_vid.mp4",
            "feature_vector_json": json.dumps(audit_payload["feature_vector"]),
            "auto_retrain": "false",
        },
    )
    assert r_fb.status_code == 200
    assert r_fb.json()["summary"]["total_records"] == 1

    # 4. Generate Appeal Kit from audit report JSON
    r_app = client.post(
        "/api/appeal",
        data={
            "ticket_id": "TTS-999",
            "creator_or_shop_name": "Shop S4",
            "product_name": "Áo Tie-Dye Retro",
            "listing_price_vnd": "139.000đ",
            "report_json": json.dumps(audit_payload),
        },
    )
    assert r_app.status_code == 200
    kit = r_app.json()
    assert "TTS-999" in kit["appeal_letter_vi"]
    assert "TTS-999" in kit["appeal_letter_en"]

    # 5. Remediate & download fixed MP4
    with open(mp4, "rb") as f:
        r_rem = client.post(
            "/api/remediate",
            files={"video": ("api_vid.mp4", f, "video/mp4")},
            data={"enable_asr": "false", "enable_ocr": "false", "re_audit": "true"},
        )
    assert r_rem.status_code == 200
    rem_data = r_rem.json()
    assert rem_data["after_risk_score"] < rem_data["before_risk_score"]
    r_dl = client.get(rem_data["download_url"])
    assert r_dl.status_code == 200
    assert len(r_dl.content) > 1000


def test_non_interactive_policy_uneng01_and_openai_adapter(monkeypatch):
    from tiktokshop_guard.extractors.text_analyzer import analyze_text_signals
    from tiktokshop_guard.llm import run_cloud_deep_audit
    from tiktokshop_guard.pipeline import _check_face_overlay_occlusion
    from tiktokshop_guard.schemas import KeyframePreview, OcrEntry

    # 1. Face occlusion check
    assert _check_face_overlay_occlusion(
        (0.25, 0.15, 0.75, 0.45),
        [OcrEntry(timestamp_sec=1.0, text="GIÁ SỐC", region="safe_zone", bbox_norm=(0.25, 0.18, 0.75, 0.40))],
    ) is True

    # 2. Screen recording & profanity text signals
    txt = analyze_text_signals(
        transcript_segments=[],
        full_transcript="",
        detected_language="vi",
        asr_engine="test",
        ocr_entries=[OcrEntry(timestamp_sec=0.5, text="15:57 5G 82%", region="top_margin")],
        full_ocr_text="15:57 5G 82% | Thêm vào giỏ hàng",
        ocr_engine="test",
    )
    assert len(txt.screen_recording_hits) >= 1

    txt_profane = analyze_text_signals(
        transcript_segments=[],
        full_transcript="Sản phẩm này mặc đẹp vcl luôn anh em ơi.",
        detected_language="vi",
        asr_engine="test",
        ocr_entries=[],
        full_ocr_text="",
        ocr_engine="test",
    )
    assert len(txt_profane.profanity_hits) >= 1

    # 3. Mock OpenAI Vision HTTP call
    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "is_tiktokshop_marketing": True,
                                    "marketing_reasoning_vi": "Video bán hàng",
                                    "aigc_visual_elements": ["AI background"],
                                    "aigc_audio_assessment_vi": "TTS",
                                    "product_consistency_risk_vi": "OK",
                                    "has_real_product_footage": True,
                                    "unrelated_background_footage": True,
                                    "offensive_or_inappropriate_visual": False,
                                    "ai_disclosure_visible_in_video": False,
                                    "violations": [],
                                    "safe_script_rewrites_vi": [],
                                    "summary_vi": "Phát hiện nền không liên quan.",
                                }
                            )
                        }
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **kw):
            return _FakeResp()

    monkeypatch.setattr("tiktokshop_guard.llm.openai_auditor.httpx.Client", _FakeClient)
    vis = VisualSignals(
        sampled_frames_count=20,
        spatial_static_area_ratio=0.62,
        loop_repetition_ratio=0.50,
        split_screen_static_detected=True,
        face_occluded_by_overlay=True,
        organic_motion_ratio=0.20,
        sampled_keyframes=[KeyframePreview(timestamp_sec=0.0, label="0s", thumbnail_b64="ZmFrZQ==")],
    )
    meta = MetadataSignals(duration_sec=12.0, width=1080, height=1920, is_vertical_9_16=True)
    aud = AudioSignals(has_audio=True, speech_duration_ratio=0.05)
    ml = MLPrediction(is_tiktokshop_promo=True, tiktokshop_promo_prob=0.85, aigc_detected=True, aigc_probability=0.70, policy_violation_prob=0.75)

    cloud = run_cloud_deep_audit(
        provider="openai",
        video_path="dummy.mp4",
        metadata=meta,
        visual=vis,
        text=txt,
        openai_api_key="sk-test",
    )
    assert cloud is not None and cloud.provider == "openai" and cloud.unrelated_background_footage is True

    _, _, _, _, st, risk, _, _, findings, _ = evaluate_policy_compliance(
        meta, vis, aud, txt, ml, gemini_audit=cloud
    )
    assert any(f.rule_id == "UNENG-01" for f in findings)
    assert st in ("HIGH_RISK", "CRITICAL") and risk >= 60

