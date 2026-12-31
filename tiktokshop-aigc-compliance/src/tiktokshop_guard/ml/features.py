"""Multimodal feature vector engineering for TikTok Shop marketing & AIGC compliance ML."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np

from ..schemas import AudioSignals, MetadataSignals, TextSignals, VisualSignals


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    label_vi: str
    group: str  # "promo" | "aigc" | "policy"


FEATURE_SPECS: List[FeatureSpec] = [
    FeatureSpec("is_vertical_9_16", "Định dạng dọc 9:16 chuẩn TikTok", "promo"),
    FeatureSpec("duration_sec", "Thời lượng video (giây)", "promo"),
    FeatureSpec("scene_cut_rate_per_min", "Nhịp cắt cảnh mỗi phút", "promo"),
    FeatureSpec("static_frame_ratio", "Tỷ lệ khung hình tĩnh", "aigc"),
    FeatureSpec("affine_ken_burns_ratio", "Tỷ lệ zoom/pan trên ảnh tĩnh (Ken Burns)", "aigc"),
    FeatureSpec("organic_motion_ratio", "Tỷ lệ chuyển động thực tế tự nhiên", "policy"),
    FeatureSpec("mean_optical_flow_mag", "Độ lớn chuyển động trung bình", "promo"),
    FeatureSpec("temporal_flicker_score", "Độ rung/nhiễu chi tiết AI theo thời gian", "aigc"),
    FeatureSpec("fft_high_freq_decay", "Độ suy hao tần số cao FFT (dấu vết ảnh AI)", "aigc"),
    FeatureSpec("color_saturation_mean", "Độ bão hòa màu trung bình", "aigc"),
    FeatureSpec("face_frame_ratio", "Tỷ lệ khung hình có khuôn mặt", "promo"),
    FeatureSpec("face_blur_anomaly_score", "Độ mịn da mặt bất thường (avatar/filter)", "aigc"),
    FeatureSpec("delogo_region_count", "Số vùng nghi vấn xóa/làm mờ watermark", "aigc"),
    FeatureSpec("has_ai_metadata_or_c2pa", "Dấu vết metadata/C2PA của công cụ AI", "aigc"),
    FeatureSpec("ocr_entry_density", "Mật độ chữ trên khung hình (OCR)", "promo"),
    FeatureSpec("speech_duration_ratio", "Tỷ lệ thời lượng có lời thoại", "promo"),
    FeatureSpec("digital_silence_ratio", "Tỷ lệ khoảng lặng số tuyệt đối (không tạp âm phòng)", "aigc"),
    FeatureSpec("pause_regularity_score", "Độ đều đặn bất thường của nhịp ngắt câu", "aigc"),
    FeatureSpec("spectral_rolloff_khz", "Tần số cắt phổ âm thanh (kHz)", "aigc"),
    FeatureSpec("pitch_jitter_ratio", "Độ dao động tự nhiên của cao độ giọng (jitter)", "aigc"),
    FeatureSpec("breath_event_rate", "Tần suất lấy hơi tự nhiên khi nói", "aigc"),
    FeatureSpec("estimated_tts_probability", "Điểm xác suất giọng đọc AI (TTS)", "aigc"),
    FeatureSpec("promo_keyword_count", "Số nhóm từ khóa giới thiệu sản phẩm", "promo"),
    FeatureSpec("cta_keyword_count", "Số nhóm từ khóa kêu gọi giỏ hàng/mua ngay", "promo"),
    FeatureSpec("price_mention_count", "Số lần nhắc đến giá/ưu đãi", "promo"),
    FeatureSpec("hardcoded_price_flag", "Chốt cứng con số giá lẻ dễ lệch giỏ hàng", "policy"),
    FeatureSpec("risky_claim_count", "Số nhóm câu khẳng định y tế/thổi phồng/giật gân", "policy"),
    FeatureSpec("external_watermark_count", "Số watermark nền tảng/công cụ ngoài", "policy"),
    FeatureSpec("ai_disclosure_present", "Đã có khai báo AI (công tắc hoặc chữ trên video)", "policy"),
    FeatureSpec("spatial_static_area_ratio", "Tỷ lệ diện tích màn hình đứng yên (>=50% là vi phạm)", "policy"),
    FeatureSpec("loop_repetition_ratio", "Tỷ lệ khung hình/GIF phát lặp chu kỳ", "policy"),
    FeatureSpec("split_screen_static_flag", "Bố cục ghép ảnh tĩnh cạnh video không liên quan", "policy"),
    FeatureSpec("face_occluded_by_overlay", "Chữ/ảnh tĩnh che khuất khuôn mặt người quay", "policy"),
    FeatureSpec("screen_or_profanity_flag", "Dấu hiệu bản ghi màn hình hoặc ngôn từ xúc phạm", "policy"),
]

FEATURE_NAMES: List[str] = [f.name for f in FEATURE_SPECS]
FEATURE_LABELS_VI: Dict[str, str] = {f.name: f.label_vi for f in FEATURE_SPECS}


def build_feature_dict(
    metadata: MetadataSignals,
    visual: VisualSignals,
    audio: AudioSignals,
    text: TextSignals,
    declared_aigc_toggle: bool = False,
) -> Dict[str, float]:
    """Convert raw multimodal signals into an ordered dictionary of 29 numeric ML features."""
    sampled = max(1, visual.sampled_frames_count)
    ocr_density = float(len(text.ocr_entries)) / float(sampled)

    has_ai_meta = 1.0 if (metadata.has_c2pa_manifest or len(metadata.detected_ai_tools) > 0) else 0.0
    risky_claims = (
        len(text.medical_claim_hits)
        + len(text.exaggerated_claim_hits)
        + len(text.sensational_hits)
        + len(text.fake_authority_hits)
    )
    ai_disclosed = 1.0 if (declared_aigc_toggle or len(text.ai_disclosure_text_hits) > 0) else 0.0

    return {
        "is_vertical_9_16": 1.0 if metadata.is_vertical_9_16 else 0.0,
        "duration_sec": float(min(max(metadata.duration_sec, 0.0), 180.0)),
        "scene_cut_rate_per_min": float(min(visual.scene_cut_rate_per_min, 120.0)),
        "static_frame_ratio": float(visual.static_frame_ratio),
        "affine_ken_burns_ratio": float(visual.affine_ken_burns_ratio),
        "organic_motion_ratio": float(visual.organic_motion_ratio),
        "mean_optical_flow_mag": float(min(visual.mean_optical_flow_mag, 25.0)),
        "temporal_flicker_score": float(visual.temporal_flicker_score),
        "fft_high_freq_decay": float(visual.fft_high_freq_decay),
        "color_saturation_mean": float(visual.color_saturation_mean),
        "face_frame_ratio": float(visual.face_frame_ratio),
        "face_blur_anomaly_score": float(visual.face_blur_anomaly_score),
        "delogo_region_count": float(min(len(visual.delogo_suspect_regions), 6)),
        "has_ai_metadata_or_c2pa": has_ai_meta,
        "ocr_entry_density": float(min(ocr_density, 10.0)),
        "speech_duration_ratio": float(audio.speech_duration_ratio),
        "digital_silence_ratio": float(audio.digital_silence_ratio),
        "pause_regularity_score": float(audio.pause_regularity_score),
        "spectral_rolloff_khz": float(audio.spectral_rolloff_hz / 1000.0),
        "pitch_jitter_ratio": float(min(audio.pitch_jitter_ratio, 0.2)),
        "breath_event_rate": float(min(audio.breath_event_rate, 3.0)),
        "estimated_tts_probability": float(audio.estimated_tts_probability),
        "promo_keyword_count": float(min(len(text.promo_keywords_found), 12)),
        "cta_keyword_count": float(min(len(text.cta_keywords_found), 8)),
        "price_mention_count": float(min(len(text.price_mentions_found), 8)),
        "hardcoded_price_flag": 1.0 if len(text.hardcoded_price_hits) > 0 else 0.0,
        "risky_claim_count": float(min(risky_claims, 10)),
        "external_watermark_count": float(min(len(text.external_platform_watermarks), 6)),
        "ai_disclosure_present": ai_disclosed,
        "spatial_static_area_ratio": float(visual.spatial_static_area_ratio),
        "loop_repetition_ratio": float(visual.loop_repetition_ratio),
        "split_screen_static_flag": 1.0 if visual.split_screen_static_detected else 0.0,
        "face_occluded_by_overlay": 1.0 if visual.face_occluded_by_overlay else 0.0,
        "screen_or_profanity_flag": 1.0 if (text.screen_recording_hits or text.profanity_hits) else 0.0,
    }


def feature_dict_to_array(feature_dict: Dict[str, float]) -> np.ndarray:
    """Convert feature dictionary into a 1D float32 numpy array ordered by FEATURE_NAMES."""
    return np.array([float(feature_dict.get(name, 0.0)) for name in FEATURE_NAMES], dtype=np.float32)
