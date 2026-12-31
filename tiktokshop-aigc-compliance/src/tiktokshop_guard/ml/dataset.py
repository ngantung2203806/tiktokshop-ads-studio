"""Training dataset builder combining calibrated multimodal archetypes, real JSONL samples, and TikTok violation feedback."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from ..feedback.store import DEFAULT_FEEDBACK_PATH, list_feedback
from .features import FEATURE_NAMES, feature_dict_to_array

CATEGORY_KEYS: List[str] = [
    "undisclosed_aigc",
    "low_quality_aigc",
    "misleading_claims",
    "price_or_product_risk",
]

CATEGORY_LABELS_VI: Dict[str, str] = {
    "undisclosed_aigc": "Chưa khai báo nhãn AI / Dấu vết công cụ (AIGC-01/02)",
    "low_quality_aigc": "Nội dung AI chất lượng thấp / Thiếu nguyên bản (AIGC-03/MKT-04)",
    "misleading_claims": "Thổi phồng công dụng / Mạo danh / Giật gân (MKT-01/03/AIGC-05)",
    "price_or_product_risk": "Rủi ro lệch giá / Sai lệch sản phẩm AI (MKT-02/AIGC-04)",
}


@dataclass
class TrainingDataset:
    X: np.ndarray
    y_promo: np.ndarray
    y_aigc: np.ndarray
    y_violation: np.ndarray
    y_categories: Dict[str, np.ndarray]
    sample_weights: np.ndarray
    archetypes: List[str]
    real_feedback_count: int


def _clip(v: float, lo: float, hi: float) -> float:
    return float(np.clip(v, lo, hi))


def build_training_dataset(
    n_samples: int = 1800,
    seed: int = 42,
    extra_jsonl_path: Optional[str] = None,
    feedback_path: Optional[Path] = None,
    include_feedback_store: bool = True,
) -> TrainingDataset:
    """Build full weighted multimodal training dataset with 4 multi-label violation category targets."""
    rng = np.random.default_rng(seed)

    archetype_specs = [
        ("non_promo_organic", int(n_samples * 0.22)),
        ("promo_real_human", int(n_samples * 0.20)),
        ("promo_compliant_ai_hybrid", int(n_samples * 0.18)),
        ("promo_low_quality_or_undisclosed_aigc", int(n_samples * 0.22)),
        ("promo_severe_policy_violation", n_samples - int(n_samples * 0.82)),
    ]

    rows: List[np.ndarray] = []
    y_promo: List[int] = []
    y_aigc: List[int] = []
    y_violation: List[int] = []
    y_cats: Dict[str, List[int]] = {k: [] for k in CATEGORY_KEYS}
    weights: List[float] = []
    archetypes: List[str] = []

    for arch, count in archetype_specs:
        for _ in range(count):
            d: Dict[str, float] = {}
            c_undisc = 0
            c_lowq = 0
            c_claim = 0
            c_price_prod = 0

            if arch == "non_promo_organic":
                d["is_vertical_9_16"] = 1.0 if rng.random() < 0.68 else 0.0
                d["duration_sec"] = _clip(rng.normal(28, 18), 5, 150)
                d["scene_cut_rate_per_min"] = _clip(rng.normal(14, 9), 1, 60)
                d["static_frame_ratio"] = _clip(rng.beta(1.5, 8.0), 0.0, 0.55)
                d["affine_ken_burns_ratio"] = _clip(rng.beta(1.2, 10.0), 0.0, 0.35)
                d["organic_motion_ratio"] = _clip(rng.beta(6.0, 2.0), 0.25, 1.0)
                d["mean_optical_flow_mag"] = _clip(rng.normal(2.2, 1.1), 0.2, 8.0)
                d["temporal_flicker_score"] = _clip(rng.beta(1.5, 9.0), 0.0, 0.35)
                d["fft_high_freq_decay"] = _clip(rng.beta(2.0, 6.0), 0.02, 0.55)
                d["color_saturation_mean"] = _clip(rng.normal(0.38, 0.12), 0.1, 0.85)
                d["face_frame_ratio"] = _clip(rng.beta(3.0, 3.0), 0.0, 1.0)
                d["face_blur_anomaly_score"] = _clip(rng.beta(1.2, 9.0), 0.0, 0.35)
                d["delogo_region_count"] = 0.0
                d["has_ai_metadata_or_c2pa"] = 1.0 if rng.random() < 0.04 else 0.0
                d["ocr_entry_density"] = _clip(rng.exponential(0.5), 0.0, 2.5)
                d["speech_duration_ratio"] = _clip(rng.beta(3.0, 3.0), 0.0, 0.95)
                d["digital_silence_ratio"] = _clip(rng.beta(1.2, 9.0), 0.0, 0.25)
                d["pause_regularity_score"] = _clip(rng.beta(1.5, 6.0), 0.0, 0.45)
                d["spectral_rolloff_khz"] = _clip(rng.normal(17.5, 2.5), 11.0, 22.0)
                d["pitch_jitter_ratio"] = _clip(rng.normal(0.036, 0.012), 0.012, 0.09)
                d["breath_event_rate"] = _clip(rng.normal(0.45, 0.18), 0.08, 1.2)
                d["estimated_tts_probability"] = _clip(rng.beta(1.4, 8.0), 0.0, 0.38)
                d["promo_keyword_count"] = float(rng.choice([0, 0, 0, 1], p=[0.7, 0.15, 0.1, 0.05]))
                d["cta_keyword_count"] = 0.0
                d["price_mention_count"] = float(rng.choice([0, 1], p=[0.9, 0.1]))
                d["hardcoded_price_flag"] = 0.0
                d["risky_claim_count"] = 0.0
                d["external_watermark_count"] = 0.0
                d["ai_disclosure_present"] = 0.0
                d["spatial_static_area_ratio"] = _clip(rng.beta(1.5, 8.0), 0.0, 0.35)
                d["loop_repetition_ratio"] = _clip(rng.beta(1.2, 9.0), 0.0, 0.25)
                d["split_screen_static_flag"] = 0.0
                d["face_occluded_by_overlay"] = 0.0
                d["screen_or_profanity_flag"] = 0.0
                p_flag, a_flag, v_flag = 0, 0, 0

            elif arch == "promo_real_human":
                d["is_vertical_9_16"] = 1.0 if rng.random() < 0.94 else 0.0
                d["duration_sec"] = _clip(rng.normal(26, 10), 10, 75)
                d["scene_cut_rate_per_min"] = _clip(rng.normal(24, 8), 8, 55)
                d["static_frame_ratio"] = _clip(rng.beta(1.4, 9.0), 0.0, 0.25)
                d["affine_ken_burns_ratio"] = _clip(rng.beta(1.3, 9.0), 0.0, 0.25)
                d["organic_motion_ratio"] = _clip(rng.beta(7.0, 2.0), 0.45, 1.0)
                d["mean_optical_flow_mag"] = _clip(rng.normal(2.4, 0.9), 0.5, 7.0)
                d["temporal_flicker_score"] = _clip(rng.beta(1.5, 8.0), 0.0, 0.30)
                d["fft_high_freq_decay"] = _clip(rng.beta(2.0, 6.0), 0.05, 0.48)
                d["color_saturation_mean"] = _clip(rng.normal(0.42, 0.11), 0.15, 0.80)
                d["face_frame_ratio"] = _clip(rng.beta(4.0, 2.5), 0.05, 1.0)
                d["face_blur_anomaly_score"] = _clip(rng.beta(1.4, 8.0), 0.0, 0.32)
                d["delogo_region_count"] = 0.0
                d["has_ai_metadata_or_c2pa"] = 0.0
                d["ocr_entry_density"] = _clip(rng.normal(2.1, 0.9), 0.4, 6.0)
                d["speech_duration_ratio"] = _clip(rng.beta(6.0, 2.2), 0.35, 0.96)
                d["digital_silence_ratio"] = _clip(rng.beta(1.3, 9.0), 0.0, 0.22)
                d["pause_regularity_score"] = _clip(rng.beta(1.8, 6.0), 0.0, 0.45)
                d["spectral_rolloff_khz"] = _clip(rng.normal(17.8, 2.0), 12.5, 22.0)
                d["pitch_jitter_ratio"] = _clip(rng.normal(0.035, 0.011), 0.014, 0.085)
                d["breath_event_rate"] = _clip(rng.normal(0.48, 0.16), 0.15, 1.1)
                d["estimated_tts_probability"] = _clip(rng.beta(1.5, 7.5), 0.02, 0.38)
                d["promo_keyword_count"] = float(rng.integers(2, 8))
                d["cta_keyword_count"] = float(rng.integers(1, 4))
                d["price_mention_count"] = float(rng.integers(0, 3))
                d["hardcoded_price_flag"] = 1.0 if rng.random() < 0.05 else 0.0
                d["risky_claim_count"] = 0.0
                d["external_watermark_count"] = 0.0
                d["ai_disclosure_present"] = 0.0
                d["spatial_static_area_ratio"] = _clip(rng.beta(1.4, 8.5), 0.0, 0.30)
                d["loop_repetition_ratio"] = _clip(rng.beta(1.2, 10.0), 0.0, 0.20)
                d["split_screen_static_flag"] = 0.0
                d["face_occluded_by_overlay"] = 0.0
                d["screen_or_profanity_flag"] = 0.0
                p_flag, a_flag, v_flag = 1, 0, 0
                c_price_prod = 1 if d["hardcoded_price_flag"] > 0 else 0

            elif arch == "promo_compliant_ai_hybrid":
                d["is_vertical_9_16"] = 1.0 if rng.random() < 0.95 else 0.0
                d["duration_sec"] = _clip(rng.normal(25, 8), 12, 65)
                d["scene_cut_rate_per_min"] = _clip(rng.normal(24, 7), 10, 48)
                d["static_frame_ratio"] = _clip(rng.beta(1.8, 6.5), 0.0, 0.35)
                d["affine_ken_burns_ratio"] = _clip(rng.beta(2.5, 4.5), 0.05, 0.55)
                d["organic_motion_ratio"] = _clip(rng.beta(4.5, 3.0), 0.28, 0.95)
                d["mean_optical_flow_mag"] = _clip(rng.normal(1.8, 0.7), 0.4, 5.5)
                d["temporal_flicker_score"] = _clip(rng.beta(2.0, 5.5), 0.05, 0.45)
                d["fft_high_freq_decay"] = _clip(rng.beta(3.0, 4.0), 0.15, 0.68)
                d["color_saturation_mean"] = _clip(rng.normal(0.40, 0.12), 0.12, 0.80)
                d["face_frame_ratio"] = _clip(rng.beta(2.5, 4.0), 0.0, 0.85)
                d["face_blur_anomaly_score"] = _clip(rng.beta(1.8, 6.0), 0.0, 0.42)
                d["delogo_region_count"] = 0.0
                d["has_ai_metadata_or_c2pa"] = 1.0 if rng.random() < 0.55 else 0.0
                d["ocr_entry_density"] = _clip(rng.normal(2.4, 0.9), 0.6, 6.5)
                d["speech_duration_ratio"] = _clip(rng.beta(6.5, 2.0), 0.45, 0.96)
                d["digital_silence_ratio"] = _clip(rng.beta(3.5, 3.5), 0.10, 0.72)
                d["pause_regularity_score"] = _clip(rng.beta(4.5, 2.5), 0.30, 0.92)
                d["spectral_rolloff_khz"] = _clip(rng.normal(12.3, 1.8), 9.5, 18.0)
                d["pitch_jitter_ratio"] = _clip(rng.normal(0.015, 0.006), 0.004, 0.032)
                d["breath_event_rate"] = _clip(rng.normal(0.14, 0.10), 0.0, 0.42)
                d["estimated_tts_probability"] = _clip(rng.beta(5.5, 2.0), 0.48, 0.98)
                d["promo_keyword_count"] = float(rng.integers(2, 8))
                d["cta_keyword_count"] = float(rng.integers(1, 4))
                d["price_mention_count"] = float(rng.integers(0, 3))
                d["hardcoded_price_flag"] = 0.0
                d["risky_claim_count"] = 0.0
                d["external_watermark_count"] = 0.0
                d["ai_disclosure_present"] = 1.0
                d["spatial_static_area_ratio"] = _clip(rng.beta(2.0, 6.0), 0.05, 0.42)
                d["loop_repetition_ratio"] = _clip(rng.beta(1.5, 8.0), 0.0, 0.28)
                d["split_screen_static_flag"] = 0.0
                d["face_occluded_by_overlay"] = 0.0
                d["screen_or_profanity_flag"] = 0.0
                p_flag, a_flag, v_flag = 1, 1, 0

            elif arch == "promo_low_quality_or_undisclosed_aigc":
                d["is_vertical_9_16"] = 1.0 if rng.random() < 0.90 else 0.0
                d["duration_sec"] = _clip(rng.normal(23, 9), 8, 60)
                d["scene_cut_rate_per_min"] = _clip(rng.normal(16, 7), 3, 40)
                d["static_frame_ratio"] = _clip(rng.beta(4.0, 2.5), 0.25, 0.92)
                d["affine_ken_burns_ratio"] = _clip(rng.beta(5.0, 2.2), 0.35, 0.95)
                d["organic_motion_ratio"] = _clip(rng.beta(1.3, 6.0), 0.0, 0.32)
                d["mean_optical_flow_mag"] = _clip(rng.normal(0.95, 0.55), 0.05, 3.0)
                d["temporal_flicker_score"] = _clip(rng.beta(3.8, 3.2), 0.22, 0.85)
                d["fft_high_freq_decay"] = _clip(rng.beta(5.0, 2.2), 0.38, 0.95)
                d["color_saturation_mean"] = _clip(rng.normal(0.50, 0.14), 0.20, 0.92)
                d["face_frame_ratio"] = _clip(rng.beta(2.2, 3.5), 0.0, 0.85)
                d["face_blur_anomaly_score"] = _clip(rng.beta(3.2, 3.5), 0.15, 0.85)
                d["delogo_region_count"] = float(rng.choice([0, 1, 2], p=[0.42, 0.42, 0.16]))
                d["has_ai_metadata_or_c2pa"] = 1.0 if rng.random() < 0.65 else 0.0
                d["ocr_entry_density"] = _clip(rng.normal(2.0, 0.9), 0.3, 5.5)
                d["speech_duration_ratio"] = _clip(rng.beta(6.0, 2.0), 0.40, 0.98)
                d["digital_silence_ratio"] = _clip(rng.beta(4.5, 2.5), 0.20, 0.85)
                d["pause_regularity_score"] = _clip(rng.beta(5.5, 2.0), 0.45, 0.96)
                d["spectral_rolloff_khz"] = _clip(rng.normal(11.6, 1.4), 8.5, 16.0)
                d["pitch_jitter_ratio"] = _clip(rng.normal(0.012, 0.005), 0.003, 0.025)
                d["breath_event_rate"] = _clip(rng.normal(0.09, 0.08), 0.0, 0.30)
                d["estimated_tts_probability"] = _clip(rng.beta(6.5, 1.8), 0.55, 0.99)
                d["promo_keyword_count"] = float(rng.integers(2, 7))
                d["cta_keyword_count"] = float(rng.integers(1, 4))
                d["price_mention_count"] = float(rng.integers(0, 3))
                d["hardcoded_price_flag"] = 1.0 if rng.random() < 0.25 else 0.0
                d["risky_claim_count"] = 0.0
                d["external_watermark_count"] = float(rng.choice([0, 1, 2], p=[0.55, 0.35, 0.10]))
                d["ai_disclosure_present"] = 0.0
                d["spatial_static_area_ratio"] = _clip(rng.beta(4.8, 2.2), 0.40, 0.96)
                d["loop_repetition_ratio"] = _clip(rng.beta(3.5, 3.0), 0.18, 0.90)
                d["split_screen_static_flag"] = 1.0 if rng.random() < 0.35 else 0.0
                d["face_occluded_by_overlay"] = 1.0 if rng.random() < 0.22 else 0.0
                d["screen_or_profanity_flag"] = 1.0 if rng.random() < 0.25 else 0.0
                p_flag, a_flag, v_flag = 1, 1, 1
                c_undisc = 1
                c_lowq = 1 if (d["static_frame_ratio"] + d["affine_ken_burns_ratio"] >= 0.55 or d["spatial_static_area_ratio"] >= 0.50 or d["loop_repetition_ratio"] >= 0.45 or d["external_watermark_count"] > 0) else 0
                c_price_prod = 1 if d["hardcoded_price_flag"] > 0 else 0

            else:  # promo_severe_policy_violation
                d["is_vertical_9_16"] = 1.0 if rng.random() < 0.92 else 0.0
                d["duration_sec"] = _clip(rng.normal(24, 10), 10, 65)
                d["scene_cut_rate_per_min"] = _clip(rng.normal(20, 9), 5, 50)
                d["static_frame_ratio"] = _clip(rng.beta(2.8, 3.5), 0.10, 0.80)
                d["affine_ken_burns_ratio"] = _clip(rng.beta(3.5, 3.0), 0.15, 0.85)
                d["organic_motion_ratio"] = _clip(rng.beta(1.5, 4.5), 0.02, 0.45)
                d["mean_optical_flow_mag"] = _clip(rng.normal(1.2, 0.7), 0.1, 4.0)
                d["temporal_flicker_score"] = _clip(rng.beta(4.5, 2.5), 0.30, 0.95)
                d["fft_high_freq_decay"] = _clip(rng.beta(5.0, 2.2), 0.35, 0.96)
                d["color_saturation_mean"] = _clip(rng.normal(0.55, 0.15), 0.22, 0.95)
                d["face_frame_ratio"] = _clip(rng.beta(3.5, 2.5), 0.05, 1.0)
                d["face_blur_anomaly_score"] = _clip(rng.beta(4.5, 2.2), 0.30, 0.95)
                d["delogo_region_count"] = float(rng.choice([0, 1, 2], p=[0.5, 0.35, 0.15]))
                d["has_ai_metadata_or_c2pa"] = 1.0 if rng.random() < 0.60 else 0.0
                d["ocr_entry_density"] = _clip(rng.normal(2.8, 1.1), 0.6, 7.5)
                d["speech_duration_ratio"] = _clip(rng.beta(6.5, 2.0), 0.45, 0.98)
                d["digital_silence_ratio"] = _clip(rng.beta(4.0, 2.8), 0.15, 0.80)
                d["pause_regularity_score"] = _clip(rng.beta(5.0, 2.2), 0.35, 0.95)
                d["spectral_rolloff_khz"] = _clip(rng.normal(12.0, 1.8), 8.5, 17.5)
                d["pitch_jitter_ratio"] = _clip(rng.normal(0.014, 0.006), 0.003, 0.030)
                d["breath_event_rate"] = _clip(rng.normal(0.12, 0.09), 0.0, 0.35)
                d["estimated_tts_probability"] = _clip(rng.beta(5.5, 2.0), 0.45, 0.99)
                d["promo_keyword_count"] = float(rng.integers(2, 8))
                d["cta_keyword_count"] = float(rng.integers(1, 5))
                d["price_mention_count"] = float(rng.integers(1, 4))
                d["hardcoded_price_flag"] = 1.0 if rng.random() < 0.60 else 0.0
                d["risky_claim_count"] = float(rng.integers(1, 5))
                d["external_watermark_count"] = float(rng.choice([0, 1], p=[0.65, 0.35]))
                d["ai_disclosure_present"] = 1.0 if rng.random() < 0.25 else 0.0
                d["spatial_static_area_ratio"] = _clip(rng.beta(2.2, 3.5), 0.0, 0.88)
                d["loop_repetition_ratio"] = _clip(rng.beta(1.5, 4.5), 0.0, 0.80)
                d["split_screen_static_flag"] = 1.0 if rng.random() < 0.30 else 0.0
                d["face_occluded_by_overlay"] = 1.0 if rng.random() < 0.25 else 0.0
                d["screen_or_profanity_flag"] = 1.0 if rng.random() < 0.35 else 0.0
                p_flag, a_flag, v_flag = 1, 1, 1
                c_undisc = 1 if d["ai_disclosure_present"] < 0.5 else 0
                c_lowq = 1 if (d["static_frame_ratio"] + d["affine_ken_burns_ratio"] >= 0.55 or d["spatial_static_area_ratio"] >= 0.50 or d["external_watermark_count"] > 0 or d["screen_or_profanity_flag"] > 0) else 0
                c_claim = 1
                c_price_prod = 1 if (d["hardcoded_price_flag"] > 0 or d["temporal_flicker_score"] >= 0.55) else 0

            rows.append(feature_dict_to_array(d))
            y_promo.append(p_flag)
            y_aigc.append(a_flag)
            y_violation.append(v_flag)
            y_cats["undisclosed_aigc"].append(c_undisc)
            y_cats["low_quality_aigc"].append(c_lowq)
            y_cats["misleading_claims"].append(c_claim)
            y_cats["price_or_product_risk"].append(c_price_prod)
            weights.append(1.0)
            archetypes.append(arch)

    real_feedback_count = 0

    # Append real labeled records from Violation Feedback Store (higher sample_weight!)
    if include_feedback_store:
        fb_records = list_feedback(feedback_path=feedback_path or DEFAULT_FEEDBACK_PATH, limit=5000)
        for rec in fb_records:
            if not rec.feature_vector:
                continue
            arr = np.array([float(rec.feature_vector.get(name, 0.0)) for name in FEATURE_NAMES], dtype=np.float32)
            rules = set(rec.mapped_rule_ids)
            is_viol = 0 if (rec.tiktok_outcome == "passed" or rec.is_false_positive_appeal) else 1
            is_ai = 1 if (
                any(r.startswith("AIGC-") for r in rules)
                or rec.feature_vector.get("estimated_tts_probability", 0.0) >= 0.52
                or rec.feature_vector.get("has_ai_metadata_or_c2pa", 0.0) > 0.0
            ) else 0
            rows.append(arr)
            y_promo.append(1)
            y_aigc.append(is_ai)
            y_violation.append(is_viol)
            y_cats["undisclosed_aigc"].append(1 if is_viol and bool(rules & {"AIGC-01", "AIGC-02"}) else 0)
            y_cats["low_quality_aigc"].append(1 if is_viol and bool(rules & {"AIGC-03", "UNENG-01", "MKT-04"}) else 0)
            y_cats["misleading_claims"].append(1 if is_viol and bool(rules & {"MKT-01", "MKT-03", "AIGC-05"}) else 0)
            y_cats["price_or_product_risk"].append(1 if is_viol and bool(rules & {"MKT-02", "AIGC-04"}) else 0)
            weights.append(float(rec.sample_weight))
            archetypes.append("real_feedback_violation" if is_viol else "real_feedback_passed")
            real_feedback_count += 1

    # Optionally append explicit extra labeled JSONL file
    if extra_jsonl_path and os.path.exists(extra_jsonl_path):
        with open(extra_jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                feats = rec.get("features", {})
                arr = np.array([float(feats.get(name, 0.0)) for name in FEATURE_NAMES], dtype=np.float32)
                rules = set(rec.get("mapped_rule_ids", []))
                is_viol = int(rec["has_policy_violation"])
                rows.append(arr)
                y_promo.append(int(rec["is_tiktokshop_promo"]))
                y_aigc.append(int(rec["is_aigc_present"]))
                y_violation.append(is_viol)
                y_cats["undisclosed_aigc"].append(1 if is_viol and bool(rules & {"AIGC-01", "AIGC-02"}) else 0)
                y_cats["low_quality_aigc"].append(1 if is_viol and bool(rules & {"AIGC-03", "UNENG-01", "MKT-04"}) else 0)
                y_cats["misleading_claims"].append(1 if is_viol and bool(rules & {"MKT-01", "MKT-03", "AIGC-05"}) else 0)
                y_cats["price_or_product_risk"].append(1 if is_viol and bool(rules & {"MKT-02", "AIGC-04"}) else 0)
                weights.append(float(rec.get("sample_weight", 4.0)))
                archetypes.append(str(rec.get("archetype", "real_labeled")))
                real_feedback_count += 1

    X = np.vstack(rows).astype(np.float32)
    return TrainingDataset(
        X=X,
        y_promo=np.array(y_promo, dtype=np.int64),
        y_aigc=np.array(y_aigc, dtype=np.int64),
        y_violation=np.array(y_violation, dtype=np.int64),
        y_categories={k: np.array(v, dtype=np.int64) for k, v in y_cats.items()},
        sample_weights=np.array(weights, dtype=np.float32),
        archetypes=archetypes,
        real_feedback_count=real_feedback_count,
    )


def generate_calibrated_dataset(
    n_samples: int = 1500,
    seed: int = 42,
    extra_jsonl_path: Optional[str] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, List[str]]:
    """Backward-compatible wrapper returning (X, y_promo, y_aigc, y_violation, archetypes)."""
    ds = build_training_dataset(
        n_samples=n_samples,
        seed=seed,
        extra_jsonl_path=extra_jsonl_path,
        include_feedback_store=False,
    )
    return ds.X, ds.y_promo, ds.y_aigc, ds.y_violation, ds.archetypes
