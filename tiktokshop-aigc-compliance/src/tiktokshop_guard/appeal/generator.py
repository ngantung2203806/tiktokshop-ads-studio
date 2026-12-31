"""TikTok Shop Seller/Creator Center Appeal Kit generator for false-positive violation flags."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from ..schemas import AppealKit, AppealRequest, AuditReport


def generate_appeal_kit(
    report: AuditReport,
    req: Optional[AppealRequest] = None,
) -> AppealKit:
    """Build a structured Vietnamese + English Appeal Kit with technical forensics evidence."""
    info = req or AppealRequest()
    target_rules = sorted(set(info.mapped_rule_ids or [f.rule_id for f in report.findings]))

    # Assess honest appeal eligibility
    hard_blockers = [f.rule_id for f in report.findings if f.rule_id in ("MKT-01", "MKT-03", "AIGC-05")]
    if hard_blockers:
        eligibility = (
            f"KHÔNG NÊN KHÁNG NGHỊ NGAY: Hệ thống phát hiện dấu hiệu vi phạm thực sự ({', '.join(hard_blockers)}). "
            "Khuyến nghị dùng chức năng 'Tự động sửa video' để loại bỏ nội dung vi phạm và đăng bản mới thay vì kháng nghị."
        )
    elif report.risk_score <= 45 and not report.text.external_platform_watermarks:
        eligibility = (
            "ĐỦ ĐIỀU KIỆN KHÁNG NGHỊ CAO: Video không chứa từ ngữ cam kết y tế/thổi phồng, không có logo nền tảng ngoài "
            "và đạt các chỉ số kỹ thuật nguyên bản. Bạn có thể gửi kháng nghị trực tiếp qua ứng dụng TikTok kèm bằng chứng đính kèm bên dưới."
        )
    else:
        eligibility = (
            "CÓ THỂ KHÁNG NGHỊ CÓ ĐIỀU KIỆN: Hãy đính kèm ảnh/video quay gốc chứng minh sản phẩm thực tế khớp giỏ hàng "
            "và ảnh chụp giá niêm yết tại thời điểm đăng bài để tăng tỷ lệ duyệt kháng nghị."
        )

    evidence_points: List[str] = [
        f"Định dạng nguyên bản dọc chuẩn TikTok: {report.metadata.width}x{report.metadata.height} @ {report.metadata.fps} fps, thời lượng {report.metadata.duration_sec:.1f}s.",
        f"Độ nguyên bản chuyển động: {report.visual.scene_cut_count} chuyển cảnh, tỷ lệ chuyển động tự nhiên đạt {report.visual.organic_motion_ratio:.0%}, tỷ lệ khung tĩnh chỉ {report.visual.static_frame_ratio:.0%}.",
        "Kiểm tra từ ngữ chính sách (ASR + OCR): "
        + (
            "Không chứa từ ngữ cam kết y tế, chữa bệnh, thổi phồng 100% hay thao túng cảm xúc."
            if not (report.text.medical_claim_hits or report.text.exaggerated_claim_hits or report.text.sensational_hits)
            else "Cần rà soát lại các cụm từ: " + ", ".join(report.text.medical_claim_hits + report.text.exaggerated_claim_hits)
        ),
        "Kiểm tra nguồn gốc nền tảng: "
        + (
            "Không phát hiện logo/watermark của nền tảng thương mại hoặc mạng xã hội khác."
            if not report.text.external_platform_watermarks
            else "Phát hiện từ khóa nền tảng ngoài: " + ", ".join(report.text.external_platform_watermarks)
        ),
        "Trạng thái minh bạch AI: "
        + (
            "Đã khai báo/gắn nhãn minh bạch nội dung có hỗ trợ AI."
            if (report.declared_aigc_toggle or report.text.ai_disclosure_text_hits)
            else "Sử dụng tư liệu sản phẩm thực tế; cam kết bật nhãn AI nếu có dùng giọng đọc hoặc kỹ xảo hỗ trợ."
        ),
    ]

    if info.listing_price_vnd:
        evidence_points.append(f"Giá niêm yết thực tế trên giỏ hàng TikTok Shop tại thời điểm đăng: {info.listing_price_vnd}.")
    if info.shooting_notes_vi:
        evidence_points.append(f"Chứng minh quá trình quay dựng gốc: {info.shooting_notes_vi}.")

    ticket_str = info.ticket_id or "[Nhập Mã Ticket Vi Phạm]"
    creator_str = info.creator_or_shop_name or "[Tên Kênh / Gian Hàng]"
    product_str = info.product_name or "[Tên Sản Phẩm Gắn Giỏ Hàng]"
    reason_str = info.violation_reason_vi or (", ".join(target_rules) if target_rules else "Cảnh báo AIGC / Nội dung tiếp thị")
    price_clause_vi = f" Giá bán hiển thị khớp với giỏ hàng thực tế ({info.listing_price_vnd})." if info.listing_price_vnd else ""
    shoot_clause_vi = f" {info.shooting_notes_vi}" if info.shooting_notes_vi else ""

    appeal_vi = (
        f"Kính gửi Bộ phận Kiểm duyệt Chính sách TikTok Shop,\n\n"
        f"Tôi là chủ tài khoản/gian hàng {creator_str}, xin gửi yêu cầu xem xét lại thông báo vi phạm "
        f"(Mã ticket: {ticket_str}, lý do ghi nhận: {reason_str}) đối với video '{report.video_filename}' giới thiệu sản phẩm '{product_str}'.\n\n"
        f"Qua rà soát nội dung gốc, video này được chúng tôi trực tiếp biên tập mới (độ phân giải {report.metadata.width}x{report.metadata.height}, "
        f"{report.visual.scene_cut_count} phân cảnh, thời lượng {report.metadata.duration_sec:.1f}s) sử dụng hình ảnh/tư liệu chân thực của sản phẩm đang bán trong giỏ hàng, "
        f"không sao chép từ nền tảng khác và không đưa ra cam kết sai sự thật hay thổi phồng công dụng.{price_clause_vi}{shoot_clause_vi}\n\n"
        f"Nếu video có sử dụng công cụ hỗ trợ (như giọng đọc thuyết minh hoặc hậu kỳ ánh sáng), chúng tôi hoàn toàn tuân thủ minh bạch thông tin và giữ nguyên hình ảnh sản phẩm thực tế mà khách hàng nhận được.\n\n"
        f"Đính kèm theo đơn này là file ảnh/video sản phẩm thực tế, ảnh chụp timeline dự án dựng phim gốc và thông tin đối chiếu trang sản phẩm (PDP). "
        f"Kính mong đội ngũ TikTok Shop thẩm định lại thủ công và khôi phục quyền hiển thị / hoàn điểm tình trạng nhà sáng tạo cho tài khoản.\n\n"
        f"Xin chân thành cảm ơn!"
    )

    price_clause_en = f" Any price reference matches the active TikTok Shop listing ({info.listing_price_vnd})." if info.listing_price_vnd else ""
    appeal_en = (
        f"Dear TikTok Shop Policy Review Team,\n\n"
        f"I am appealing the violation notice (Ticket ID: {ticket_str}; Reason: {reason_str}) issued for my video '{report.video_filename}' "
        f"promoting '{product_str}' on account '{creator_str}'.\n\n"
        f"This video is original creator-edited promotional content ({report.metadata.width}x{report.metadata.height}, {report.visual.scene_cut_count} scenes, "
        f"{report.metadata.duration_sec:.1f}s) depicting the exact physical product linked in the TikTok Shop anchor without deceptive product distortion, "
        f"third-party platform watermarks, or exaggerated medical/performance claims.{price_clause_en}\n\n"
        f"We have attached our original source assets, editing project proof, and Product Detail Page (PDP) verification screenshots showing 100% consistency "
        f"between the video and the real item delivered to buyers. We kindly request a manual review to restore the video and remove any violation points.\n\n"
        f"Thank you for your time and support."
    )

    attachments: List[str] = [
        "Ảnh chụp màn hình timeline phần mềm dựng video (CapCut / Premiere / HyperFrames / thư mục file gốc) thể hiện ngày tạo và file nguồn.",
        "Ảnh hoặc video quay trực tiếp sản phẩm thực tế cầm trên tay kèm nhãn mác/màu sắc khớp với sản phẩm trong video.",
        "Ảnh chụp màn hình trang chi tiết sản phẩm (PDP) trên TikTok Shop thể hiện rõ mẫu mã, màu sắc, bảng size và giá bán tại thời điểm đăng.",
    ]
    if "MKT-02" in target_rules:
        attachments.append("Ảnh chụp lịch sử giá / chương trình Flash Sale hoặc Voucher đang áp dụng đúng thời điểm video được phân phối.")
    if any(r.startswith("AIGC-") for r in target_rules):
        attachments.append("Ảnh chụp màn hình xác nhận đã bật công tắc 'Nội dung do AI tạo' (nếu có dùng giọng đọc/hiệu ứng AI) và ảnh sản phẩm gốc chưa qua AI.")

    now_iso = datetime.now(timezone.utc).isoformat()
    md_lines = [
        f"# Hồ Sơ Kháng Nghị TikTok Shop — {report.video_filename}",
        f"- **Thời điểm tạo:** {now_iso}",
        f"- **Mã Ticket:** {ticket_str}",
        f"- **Đánh giá khả năng kháng nghị:** {eligibility}",
        "",
        "## 1. Bằng chứng kỹ thuật trích xuất từ video",
        *[f"- {p}" for p in evidence_points],
        "",
        "## 2. Mẫu đơn kháng nghị (Tiếng Việt — copy dán khi kháng nghị qua ứng dụng TikTok)",
        "```text",
        appeal_vi,
        "```",
        "",
        "## 3. Appeal Draft (English — for Global/Manual Escalation)",
        "```text",
        appeal_en,
        "```",
        "",
        "## 4. Danh sách chứng từ cần đính kèm khi nộp kháng nghị qua ứng dụng TikTok",
        *[f"- [ ] {a}" for a in attachments],
    ]

    return AppealKit(
        generated_at=now_iso,
        video_filename=report.video_filename,
        ticket_id=info.ticket_id,
        appeal_eligibility_vi=eligibility,
        technical_evidence_points_vi=evidence_points,
        appeal_letter_vi=appeal_vi,
        appeal_letter_en=appeal_en,
        required_attachments_vi=attachments,
        markdown_document="\n".join(md_lines),
    )
