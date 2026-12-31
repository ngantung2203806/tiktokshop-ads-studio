"""Pydantic data models for TikTok Shop video marketing & AIGC compliance analysis."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field


SeverityLevel = Literal["critical", "high", "medium", "low"]
OverallStatus = Literal["SAFE", "WARNING", "HIGH_RISK", "CRITICAL"]
RiskMode = Literal["standard", "strict", "recovery"]
TikTokOutcome = Literal["passed", "low_reach", "cart_removed", "points_deducted", "account_restricted"]
RemediationTier = Literal["none", "auto_fix", "semi_auto_clip", "manual_or_appeal"]


class DelogoRegion(BaseModel):
    x: int
    y: int
    width: int
    height: int
    corner_label: str
    deficit_score: float = Field(ge=0.0, le=1.0)


class KeyframePreview(BaseModel):
    timestamp_sec: float
    label: str
    thumbnail_b64: Optional[str] = None
    ocr_snippet: str = ""
    flags: List[str] = Field(default_factory=list)


class MetadataSignals(BaseModel):
    file_size_bytes: int = 0
    duration_sec: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    aspect_ratio: float = 0.0
    is_vertical_9_16: bool = False
    video_codec: str = ""
    audio_codec: str = ""
    bitrate_kbps: float = 0.0
    encoder_tags: Dict[str, str] = Field(default_factory=dict)
    detected_ai_tools: List[str] = Field(default_factory=list)
    has_c2pa_manifest: bool = False
    c2pa_markers: List[str] = Field(default_factory=list)
    creation_tool_hits: List[str] = Field(default_factory=list)


class VisualSignals(BaseModel):
    sampled_frames_count: int = 0
    scene_cut_count: int = 0
    scene_cut_rate_per_min: float = 0.0
    static_frame_ratio: float = 0.0
    affine_ken_burns_ratio: float = 0.0
    organic_motion_ratio: float = 0.0
    mean_optical_flow_mag: float = 0.0
    temporal_flicker_score: float = 0.0
    fft_high_freq_decay: float = 0.0
    laplacian_sharpness_mean: float = 0.0
    color_saturation_mean: float = 0.0
    face_frame_ratio: float = 0.0
    face_blur_anomaly_score: float = 0.0
    face_bbox_norm: Optional[Tuple[float, float, float, float]] = None
    face_occluded_by_overlay: bool = False
    spatial_static_area_ratio: float = 0.0
    loop_repetition_ratio: float = 0.0
    split_screen_static_detected: bool = False
    delogo_suspect_regions: List[DelogoRegion] = Field(default_factory=list)
    ai_visual_likelihood: float = 0.0
    sampled_keyframes: List[KeyframePreview] = Field(default_factory=list)


class AudioSignals(BaseModel):
    has_audio: bool = False
    sample_rate: int = 0
    rms_db: float = -60.0
    dynamic_range_db: float = 0.0
    digital_silence_ratio: float = 0.0
    pause_regularity_score: float = 0.0
    spectral_rolloff_hz: float = 0.0
    spectral_flatness_mean: float = 0.0
    pitch_hz_mean: float = 0.0
    pitch_jitter_ratio: float = 0.0
    breath_event_rate: float = 0.0
    speech_duration_ratio: float = 0.0
    estimated_tts_probability: float = 0.0


class TranscriptSegment(BaseModel):
    start_sec: float
    end_sec: float
    text: str


class OcrEntry(BaseModel):
    timestamp_sec: float
    text: str
    region: str = "frame"
    bbox_norm: Optional[Tuple[float, float, float, float]] = None


class TextSignals(BaseModel):
    detected_language: str = "unknown"
    asr_engine: str = "none"
    ocr_engine: str = "none"
    transcript_segments: List[TranscriptSegment] = Field(default_factory=list)
    full_transcript: str = ""
    transcript_word_count: int = 0
    ocr_entries: List[OcrEntry] = Field(default_factory=list)
    full_ocr_text: str = ""
    promo_keywords_found: List[str] = Field(default_factory=list)
    cta_keywords_found: List[str] = Field(default_factory=list)
    price_mentions_found: List[str] = Field(default_factory=list)
    hardcoded_price_hits: List[str] = Field(default_factory=list)
    medical_claim_hits: List[str] = Field(default_factory=list)
    exaggerated_claim_hits: List[str] = Field(default_factory=list)
    sensational_hits: List[str] = Field(default_factory=list)
    ai_disclosure_text_hits: List[str] = Field(default_factory=list)
    external_platform_watermarks: List[str] = Field(default_factory=list)
    fake_authority_hits: List[str] = Field(default_factory=list)
    profanity_hits: List[str] = Field(default_factory=list)
    screen_recording_hits: List[str] = Field(default_factory=list)


class FeatureDriver(BaseModel):
    feature_name: str
    label_vi: str
    value: float
    contribution: float
    direction: Literal["increases_risk", "reduces_risk", "neutral"]


class MLPrediction(BaseModel):
    is_tiktokshop_promo: bool = False
    tiktokshop_promo_prob: float = 0.0
    aigc_detected: bool = False
    aigc_probability: float = 0.0
    policy_violation_prob: float = 0.0
    category_risk_probs: Dict[str, float] = Field(default_factory=dict)
    model_version: str = "unknown"
    top_promo_drivers: List[FeatureDriver] = Field(default_factory=list)
    top_violation_drivers: List[FeatureDriver] = Field(default_factory=list)


class ComplianceFinding(BaseModel):
    rule_id: str
    category: str
    title_vi: str
    severity: SeverityLevel
    confidence: float = Field(ge=0.0, le=1.0)
    timestamp_sec: Optional[float] = None
    evidence_text: str
    evidence_source: Literal["metadata", "visual", "audio", "asr", "ocr", "ml", "gemini"]
    estimated_points_min: int = 0
    estimated_points_max: int = 0
    remediation_vi: str


class GeminiViolationItem(BaseModel):
    rule_id: str = Field(description="Policy rule code such as AIGC-01..05, UNENG-01, MKT-01..04")
    severity: Literal["critical", "high", "medium", "low"]
    timestamp_sec: Optional[float] = Field(default=None, description="Approximate timestamp in seconds where the issue occurs")
    evidence_vi: str = Field(description="Specific visual or spoken evidence observed in the video")
    fix_vi: str = Field(description="Concrete actionable fix in Vietnamese")


class GeminiDeepAudit(BaseModel):
    enabled: bool = False
    provider: str = "gemini"
    model_used: str = ""
    is_tiktokshop_marketing: Optional[bool] = None
    marketing_reasoning_vi: str = ""
    aigc_visual_elements: List[str] = Field(default_factory=list)
    aigc_audio_assessment_vi: str = ""
    product_consistency_risk_vi: str = ""
    has_real_product_footage: Optional[bool] = None
    unrelated_background_footage: Optional[bool] = None
    offensive_or_inappropriate_visual: Optional[bool] = None
    ai_disclosure_visible_in_video: Optional[bool] = None
    violations: List[GeminiViolationItem] = Field(default_factory=list)
    safe_script_rewrites_vi: List[str] = Field(default_factory=list)
    summary_vi: str = ""
    error: Optional[str] = None


class AuditReport(BaseModel):
    video_filename: str
    video_path: str
    analyzed_at: str
    analysis_mode: Literal["local_ml", "hybrid_gemini", "hybrid_openai"]
    declared_aigc_toggle: bool = False
    chr_score: int = Field(default=200, ge=0, le=200)
    risk_mode: RiskMode = "standard"
    is_tiktokshop_promo: bool
    tiktokshop_promo_confidence: float
    is_aigc_present: bool
    aigc_confidence: float
    overall_status: OverallStatus
    risk_score: int = Field(ge=0, le=100)
    estimated_violation_points_range: Tuple[int, int]
    chr_impact_summary_vi: str
    remediation_tier: RemediationTier = "none"
    auto_fixable_rules: List[str] = Field(default_factory=list)
    metadata: MetadataSignals
    visual: VisualSignals
    audio: AudioSignals
    text: TextSignals
    ml_prediction: MLPrediction
    findings: List[ComplianceFinding] = Field(default_factory=list)
    action_checklist_vi: List[str] = Field(default_factory=list)
    gemini_audit: Optional[GeminiDeepAudit] = None
    feature_vector: Dict[str, float] = Field(default_factory=dict)


class ParsedViolationTicket(BaseModel):
    raw_text: str = ""
    extracted_from: Literal["text", "screenshot_ocr"] = "text"
    detected_points_deducted: int = 0
    mapped_rule_ids: List[str] = Field(default_factory=list)
    suggested_outcome: TikTokOutcome = "points_deducted"
    summary_vi: str = ""


class FeedbackRecord(BaseModel):
    feedback_id: str
    created_at: str
    video_filename: str
    tiktok_outcome: TikTokOutcome
    points_deducted: int = Field(default=0, ge=0, le=48)
    tiktok_reason_raw: str = ""
    mapped_rule_ids: List[str] = Field(default_factory=list)
    is_false_positive_appeal: bool = False
    declared_aigc_toggle: bool = False
    sample_weight: float = Field(default=4.0, ge=1.0, le=20.0)
    feature_vector: Dict[str, float] = Field(default_factory=dict)


class RiskyAudioSpan(BaseModel):
    start_sec: float
    end_sec: float
    original_text: str
    matched_rule_id: str
    safe_replacement_vi: str
    action_taken: str


class RemediationOptions(BaseModel):
    strip_metadata: bool = True
    crop_corners: bool = True
    add_ai_disclosure_badge: bool = True
    disclosure_badge_text: str = "Minh họa có hỗ trợ AI · Xem chi tiết thực tế tại giỏ hàng"
    mute_risky_audio: bool = True
    refresh_fingerprint: bool = False
    interleave_real_clips: bool = True
    re_audit: bool = True


class RemediationResult(BaseModel):
    source_filename: str
    output_video_path: str
    output_filename: str
    applied_actions: List[str] = Field(default_factory=list)
    muted_audio_spans: List[RiskyAudioSpan] = Field(default_factory=list)
    inserted_real_clip_windows: List[Tuple[float, float]] = Field(default_factory=list)
    before_risk_score: int = 0
    after_risk_score: int = 0
    before_status: OverallStatus = "SAFE"
    after_status: OverallStatus = "SAFE"
    resolved_rule_ids: List[str] = Field(default_factory=list)
    remaining_rule_ids: List[str] = Field(default_factory=list)
    manual_actions_remaining_vi: List[str] = Field(default_factory=list)
    before_report: Optional[AuditReport] = None
    after_report: Optional[AuditReport] = None


class AppealRequest(BaseModel):
    ticket_id: str = ""
    violation_reason_vi: str = ""
    mapped_rule_ids: List[str] = Field(default_factory=list)
    creator_or_shop_name: str = ""
    product_name: str = ""
    listing_price_vnd: str = ""
    shooting_notes_vi: str = ""


class AppealKit(BaseModel):
    generated_at: str
    video_filename: str
    ticket_id: str = ""
    appeal_eligibility_vi: str
    technical_evidence_points_vi: List[str] = Field(default_factory=list)
    appeal_letter_vi: str
    appeal_letter_en: str
    required_attachments_vi: List[str] = Field(default_factory=list)
    markdown_document: str
