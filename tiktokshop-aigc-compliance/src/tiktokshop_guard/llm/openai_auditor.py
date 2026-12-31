"""Optional OpenAI / OpenAI-compatible Vision Multimodal auditor using httpx."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel, Field

from ..schemas import GeminiDeepAudit, GeminiViolationItem, MetadataSignals, TextSignals, VisualSignals


class _OpenAIAuditPayload(BaseModel):
    is_tiktokshop_marketing: bool = Field(description="True if promotional/affiliate marketing video.")
    marketing_reasoning_vi: str = Field(description="Brief Vietnamese reasoning.")
    aigc_visual_elements: List[str] = Field(description="Detected AI visual elements.")
    aigc_audio_assessment_vi: str = Field(description="Vietnamese assessment of voice/audio.")
    product_consistency_risk_vi: str = Field(description="Vietnamese assessment of product consistency.")
    has_real_product_footage: bool = Field(description="True if real product footage/photos appear.")
    unrelated_background_footage: bool = Field(description="True if moving background video is unrelated to the product.")
    offensive_or_inappropriate_visual: bool = Field(description="True if offensive gestures, profanity, or inappropriate visuals appear.")
    ai_disclosure_visible_in_video: bool = Field(description="True if AI disclosure text/watermark is visible.")
    violations: List[GeminiViolationItem] = Field(description="Detected TikTok Shop violations.")
    safe_script_rewrites_vi: List[str] = Field(description="Safe Vietnamese script rewrites.")
    summary_vi: str = Field(description="Concise Vietnamese summary.")


def run_openai_deep_audit(
    metadata: MetadataSignals,
    visual: VisualSignals,
    text: TextSignals,
    declared_aigc_toggle: bool = False,
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
    base_url: Optional[str] = None,
) -> GeminiDeepAudit:
    """Inspect video keyframes + transcript + OCR via OpenAI-compatible Vision Chat Completions."""
    resolved_key = (api_key or os.environ.get("OPENAI_API_KEY", "")).strip()
    resolved_model = (model_name or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")).strip()
    resolved_base = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")

    if not resolved_key:
        return GeminiDeepAudit(enabled=False, provider="openai", model_used=resolved_model)

    prompt = f"""Bạn là chuyên gia kiểm duyệt chính sách bán hàng, nội dung không tương tác & nội dung AI (AIGC) của TikTok Shop Việt Nam.
Hãy phân tích các khung hình đính kèm cùng lời thoại và chữ OCR để đánh giá:
1. Video này có phải video tiếp thị/quảng cáo bán hàng TikTok Shop không?
2. Có sử dụng yếu tố AI tạo sinh (giọng TTS, ảnh/clip AI, avatar AI) không?
3. Kiểm tra các nhóm lỗi:
   - AIGC-01: Có dùng AI đáng kể nhưng chưa khai báo (trạng thái bật toggle AI khi đăng = {declared_aigc_toggle}).
   - AIGC-03: Nội dung AI chất lượng thấp (ghép ảnh tĩnh/zoompan lặp lại thiếu demo sản phẩm thật).
   - UNENG-01 (Nội dung không tương tác): Ảnh tĩnh chiếm >=50% màn hình hoặc che mặt người nói, lặp GIF, bản ghi màn hình, ghép cảnh quay nền không liên quan sản phẩm, thiếu lời thuyết minh hoặc có ngôn từ/cử chỉ xúc phạm.
   - AIGC-04: AI làm sai lệch/biến dạng sản phẩm thật.
   - AIGC-05: Avatar AI đóng giả người dùng thật hoặc mạo danh bác sĩ/chuyên gia.
   - MKT-01: Thổi phồng công dụng, cam kết y tế/100%, before-after giả.
   - MKT-02: Chốt cứng giá lẻ/giá mồi dễ lệch giỏ hàng (cách nói 'chỉ hơn 100K' là an toàn).
   - MKT-03 / MKT-04: Kịch bản giật gân bi kịch hoặc logo nền tảng ngoài.

Thông tin bổ sung:
- Thời lượng: {metadata.duration_sec}s, kích thước: {metadata.width}x{metadata.height}
- Lời thoại ASR: {text.full_transcript[:1500]}
- Chữ OCR trên khung hình: {text.full_ocr_text[:1000]}

Hãy trả về JSON hợp lệ theo schema với các trường:
is_tiktokshop_marketing, marketing_reasoning_vi, aigc_visual_elements, aigc_audio_assessment_vi,
product_consistency_risk_vi, has_real_product_footage, unrelated_background_footage,
offensive_or_inappropriate_visual, ai_disclosure_visible_in_video, violations, safe_script_rewrites_vi, summary_vi."""

    content_parts: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
    for kf in (visual.sampled_keyframes or [])[:6]:
        if kf.thumbnail_b64:
            content_parts.append({"type": "text", "text": f"[Khung hình tại {kf.timestamp_sec}s]"})
            content_parts.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{kf.thumbnail_b64}",
                        "detail": "low",
                    },
                }
            )

    payload: Dict[str, Any] = {
        "model": resolved_model,
        "messages": [
            {"role": "system", "content": "Always respond with a single valid JSON object matching the requested fields."},
            {"role": "user", "content": content_parts},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
    }

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{resolved_base}/chat/completions",
                headers={
                    "Authorization": f"Bearer {resolved_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if resp.status_code >= 400:
            return GeminiDeepAudit(
                enabled=True,
                provider="openai",
                model_used=resolved_model,
                error=f"Lỗi OpenAI API ({resp.status_code}): {resp.text[:300]}",
            )

        body = resp.json()
        raw_text = body["choices"][0]["message"]["content"]
        parsed = _OpenAIAuditPayload.model_validate(json.loads(raw_text))
        return GeminiDeepAudit(
            enabled=True,
            provider="openai",
            model_used=resolved_model,
            is_tiktokshop_marketing=parsed.is_tiktokshop_marketing,
            marketing_reasoning_vi=parsed.marketing_reasoning_vi,
            aigc_visual_elements=parsed.aigc_visual_elements,
            aigc_audio_assessment_vi=parsed.aigc_audio_assessment_vi,
            product_consistency_risk_vi=parsed.product_consistency_risk_vi,
            has_real_product_footage=parsed.has_real_product_footage,
            unrelated_background_footage=parsed.unrelated_background_footage,
            offensive_or_inappropriate_visual=parsed.offensive_or_inappropriate_visual,
            ai_disclosure_visible_in_video=parsed.ai_disclosure_visible_in_video,
            violations=parsed.violations,
            safe_script_rewrites_vi=parsed.safe_script_rewrites_vi,
            summary_vi=parsed.summary_vi,
            error=None,
        )
    except Exception as exc:
        return GeminiDeepAudit(
            enabled=True,
            provider="openai",
            model_used=resolved_model,
            error=f"Lỗi gọi OpenAI Vision API: {exc}",
        )
