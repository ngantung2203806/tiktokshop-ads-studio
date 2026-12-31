"""Optional Google Gemini Multimodal video compliance auditor using official google-genai SDK."""

from __future__ import annotations

import os
import time
from typing import List, Optional

from pydantic import BaseModel, Field

from ..schemas import GeminiDeepAudit, GeminiViolationItem, MetadataSignals, TextSignals


class _GeminiAuditPayload(BaseModel):
    is_tiktokshop_marketing: bool = Field(description="True if this video is promotional / affiliate marketing for a product.")
    marketing_reasoning_vi: str = Field(description="Brief reasoning in Vietnamese for marketing classification.")
    aigc_visual_elements: List[str] = Field(description="Detected AI-generated visual elements (e.g., AI video clip, AI avatar, AI image).")
    aigc_audio_assessment_vi: str = Field(description="Assessment in Vietnamese of whether voice/audio sounds AI-generated (TTS) or natural human.")
    product_consistency_risk_vi: str = Field(description="Assessment in Vietnamese of product visual consistency and distortion risks.")
    has_real_product_footage: bool = Field(description="True if real physical product footage or authentic product photos appear.")
    unrelated_background_footage: bool = Field(description="True if moving background video is unrelated to the product.")
    offensive_or_inappropriate_visual: bool = Field(description="True if offensive gestures, profanity, or inappropriate visuals appear.")
    ai_disclosure_visible_in_video: bool = Field(description="True if an AI disclosure watermark/text is visibly shown inside the video.")
    violations: List[GeminiViolationItem] = Field(description="List of specific TikTok Shop policy violations detected.")
    safe_script_rewrites_vi: List[str] = Field(description="Suggested compliant Vietnamese rewrites if risky claims or prices exist.")
    summary_vi: str = Field(description="Concise Vietnamese compliance summary.")


def run_gemini_deep_audit(
    video_path: str,
    metadata: MetadataSignals,
    text: TextSignals,
    declared_aigc_toggle: bool = False,
    api_key: Optional[str] = None,
    model_name: str = "gemini-4-hydrogen",
) -> GeminiDeepAudit:
    """Upload video via Gemini Files API and inspect AIGC/TikTok Shop compliance via Interactions API."""
    resolved_key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not resolved_key:
        return GeminiDeepAudit(enabled=False, model_used=model_name)

    try:
        from google import genai
    except ImportError as exc:
        return GeminiDeepAudit(
            enabled=False,
            model_used=model_name,
            error=f"Thiếu thư viện google-genai: {exc}",
        )

    client = genai.Client(api_key=resolved_key)
    uploaded_file = None

    prompt = f"""Bạn là chuyên gia kiểm duyệt chính sách bán hàng & nội dung AI (AIGC) của TikTok Shop Việt Nam.
Hãy xem kỹ toàn bộ hình ảnh, chữ trên màn hình và nghe âm thanh/giọng nói trong video đính kèm để đánh giá:
1. Video này có phải là video tiếp thị/quảng cáo bán hàng TikTok Shop (affiliate/seller) không?
2. Trong video có sử dụng nội dung do AI tạo ra không (giọng đọc AI TTS, hình ảnh AI, video AI tạo chuyển động, nhân vật/avatar AI, hiệu ứng làm đẹp/biến dạng vật thể AI)?
3. Kiểm tra các vi phạm chính sách TikTok Shop AIGC & Affiliate:
   - AIGC-01: Có dùng AI đáng kể nhưng không có dấu hiệu khai báo trong video (lưu ý người dùng báo trạng thái bật nút AI toggle khi đăng = {declared_aigc_toggle}).
   - AIGC-03: Nội dung AI chất lượng thấp (ghép ảnh tĩnh/zoompan + TTS thiếu quay sản phẩm thật).
   - UNENG-01 (Nội dung không tương tác): Ảnh tĩnh chiếm >=50% màn hình hoặc che mặt người nói, GIF/clip lặp lại, bản ghi màn hình, ghép cảnh quay nền không liên quan sản phẩm, thiếu lời nói hoặc có cử chỉ/ngôn từ xúc phạm.
   - AIGC-04: Hình ảnh sản phẩm có bị AI tạo sai lệch, méo mó, khác thực tế hoặc hoàn toàn không có ảnh/quay sản phẩm thật không?
   - AIGC-05: Có dùng avatar AI giả làm người dùng thật hoặc mạo danh bác sĩ/chuyên gia không?
   - MKT-01: Có thổi phồng công dụng, cam kết y tế/trị bệnh, hiệu quả 100%, before-after giả không?
   - MKT-02: Có chốt cứng con số giá bán lẻ/giá mồi dễ lệch giá giỏ hàng không? (Cách nói "chỉ hơn 100K" là an toàn, không phải lỗi).
   - MKT-03: Có bịa hoàn cảnh bi kịch/giật gân ép mua hàng không?
   - MKT-04: Có logo nền tảng/công cụ khác hoặc dấu vết xóa watermark lộ liễu không?

Thông tin trích xuất cục bộ bổ sung:
- Thời lượng: {metadata.duration_sec}s, kích thước: {metadata.width}x{metadata.height}
- Lời thoại ASR (nếu có): {text.full_transcript[:1500]}
- Chữ OCR trên khung hình: {text.full_ocr_text[:1000]}

Hãy trả về JSON đúng schema yêu cầu, giải thích ngắn gọn, chính xác bằng tiếng Việt kèm mốc giây (timestamp_sec) nếu phát hiện lỗi."""

    try:
        uploaded_file = client.files.upload(file=video_path)
        wait_loops = 0
        while not uploaded_file.state or uploaded_file.state.name != "ACTIVE":
            if uploaded_file.state and uploaded_file.state.name == "FAILED":
                return GeminiDeepAudit(
                    enabled=True,
                    model_used=model_name,
                    error="Gemini Files API xử lý video thất bại (FAILED).",
                )
            wait_loops += 1
            if wait_loops > 36:
                return GeminiDeepAudit(
                    enabled=True,
                    model_used=model_name,
                    error="Quá thời gian chờ Gemini xử lý file video.",
                )
            time.sleep(2.5)
            uploaded_file = client.files.get(name=uploaded_file.name)

        interaction = client.interactions.create(
            model=model_name,
            input=[
                {
                    "type": "video",
                    "uri": uploaded_file.uri,
                    "mime_type": uploaded_file.mime_type or "video/mp4",
                },
                {"type": "text", "text": prompt},
            ],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": _GeminiAuditPayload.model_json_schema(),
            },
            store=False,
        )

        if not interaction.output_text:
            return GeminiDeepAudit(
                enabled=True,
                model_used=model_name,
                error="Gemini không trả về nội dung JSON.",
            )

        payload = _GeminiAuditPayload.model_validate_json(interaction.output_text)
        return GeminiDeepAudit(
            enabled=True,
            provider="gemini",
            model_used=model_name,
            is_tiktokshop_marketing=payload.is_tiktokshop_marketing,
            marketing_reasoning_vi=payload.marketing_reasoning_vi,
            aigc_visual_elements=payload.aigc_visual_elements,
            aigc_audio_assessment_vi=payload.aigc_audio_assessment_vi,
            product_consistency_risk_vi=payload.product_consistency_risk_vi,
            has_real_product_footage=payload.has_real_product_footage,
            unrelated_background_footage=payload.unrelated_background_footage,
            offensive_or_inappropriate_visual=payload.offensive_or_inappropriate_visual,
            ai_disclosure_visible_in_video=payload.ai_disclosure_visible_in_video,
            violations=payload.violations,
            safe_script_rewrites_vi=payload.safe_script_rewrites_vi,
            summary_vi=payload.summary_vi,
            error=None,
        )
    except Exception as exc:
        return GeminiDeepAudit(
            enabled=True,
            model_used=model_name,
            error=f"Lỗi gọi Gemini API: {exc}",
        )
    finally:
        if uploaded_file is not None and getattr(uploaded_file, "name", None):
            try:
                client.files.delete(name=uploaded_file.name)
            except Exception:
                pass
