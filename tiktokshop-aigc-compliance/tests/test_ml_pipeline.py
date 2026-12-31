"""Tests for ML dataset synthesis, ensemble training, evaluation metrics, and inference."""

from tiktokshop_guard.ml.features import FEATURE_NAMES, build_feature_dict
from tiktokshop_guard.ml.predictor import predict_from_features
from tiktokshop_guard.ml.trainer import train_and_save_models
from tiktokshop_guard.schemas import AudioSignals, MetadataSignals, TextSignals, VisualSignals


def test_ml_train_evaluate_and_predict(tmp_path):
    metrics = train_and_save_models(n_samples=600, seed=7, artifact_dir=tmp_path)
    assert metrics["feature_count"] == len(FEATURE_NAMES)

    for task_key in ("promo_recognition", "aigc_detection", "policy_violation_risk"):
        ht = metrics["tasks"][task_key]["holdout_test"]
        assert ht["f1"] >= 0.88, f"Expected F1 >= 0.88 for {task_key}, got {ht['f1']}"
        assert ht["roc_auc"] >= 0.92, f"Expected AUC >= 0.92 for {task_key}, got {ht['roc_auc']}"

    # Case 1: Compliant disclosed AI-assisted TikTok Shop video
    feat_safe_ai = build_feature_dict(
        metadata=MetadataSignals(duration_sec=25.0, is_vertical_9_16=True),
        visual=VisualSignals(
            sampled_frames_count=35,
            scene_cut_rate_per_min=24.0,
            static_frame_ratio=0.10,
            affine_ken_burns_ratio=0.20,
            organic_motion_ratio=0.55,
            fft_high_freq_decay=0.35,
        ),
        audio=AudioSignals(
            has_audio=True,
            speech_duration_ratio=0.78,
            digital_silence_ratio=0.35,
            pause_regularity_score=0.68,
            spectral_rolloff_hz=12000.0,
            pitch_jitter_ratio=0.015,
            breath_event_rate=0.12,
            estimated_tts_probability=0.82,
        ),
        text=TextSignals(
            promo_keywords_found=["chất liệu", "phối đồ", "bảng size"],
            cta_keywords_found=["giỏ hàng góc trái"],
            price_mentions_found=["chỉ hơn 100k"],
        ),
        declared_aigc_toggle=True,
    )
    pred_safe = predict_from_features(feat_safe_ai, artifact_dir=tmp_path)
    assert pred_safe.is_tiktokshop_promo is True
    assert pred_safe.aigc_detected is True
    assert pred_safe.policy_violation_prob < 0.45

    # Case 2: Severe violating AIGC video
    feat_bad = build_feature_dict(
        metadata=MetadataSignals(duration_sec=22.0, is_vertical_9_16=True, detected_ai_tools=["Kling AI"]),
        visual=VisualSignals(
            sampled_frames_count=30,
            scene_cut_rate_per_min=12.0,
            static_frame_ratio=0.48,
            affine_ken_burns_ratio=0.42,
            organic_motion_ratio=0.05,
            temporal_flicker_score=0.65,
            fft_high_freq_decay=0.78,
        ),
        audio=AudioSignals(
            has_audio=True,
            speech_duration_ratio=0.80,
            digital_silence_ratio=0.55,
            pause_regularity_score=0.88,
            spectral_rolloff_hz=11200.0,
            pitch_jitter_ratio=0.010,
            breath_event_rate=0.04,
            estimated_tts_probability=0.92,
        ),
        text=TextSignals(
            promo_keywords_found=["review", "sản phẩm"],
            cta_keywords_found=["mua ngay"],
            hardcoded_price_hits=["giá lẻ cố định"],
            medical_claim_hits=["trị dứt điểm"],
        ),
        declared_aigc_toggle=False,
    )
    pred_bad = predict_from_features(feat_bad, artifact_dir=tmp_path)
    assert pred_bad.is_tiktokshop_promo is True
    assert pred_bad.aigc_detected is True
    assert pred_bad.policy_violation_prob >= 0.70
