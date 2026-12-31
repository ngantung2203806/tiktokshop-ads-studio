# TikTok Shop AIGC Compliance Guard v2

Hệ thống lai (**Hybrid Adaptive ML + Signal Forensics + FFmpeg Auto-Fix + Appeal Kit + Gemini Multimodal**) giúp:
1. **Nhận diện video tiếp thị TikTok Shop & kiểm tra chính sách AI (AIGC)** theo **chế độ bảo vệ động theo điểm sức khỏe kênh (CHR 0–200)**:
   - `standard` (CHR ≥ 160), `strict` (CHR 120–159), `recovery` (CHR < 120 — siết ngưỡng tối đa để tránh khóa giỏ hàng).
   - Bộ 3 mô hình Ensemble (`promo_recognition`, `aigc_detection`, `policy_violation_risk`) + **4 mô hình dự đoán xác suất từng nhóm lỗi** (`undisclosed_aigc`, `low_quality_aigc`, `misleading_claims`, `price_or_product_risk`).
2. **Vòng phản hồi Án phạt Thực tế (Feedback Loop + Ticket OCR Parser):**
   - Upload ảnh chụp màn hình thông báo phạt từ TikTok Shop Seller/Creator Center (hoặc dán lý do phạt) để tự động trích xuất mã lỗi & điểm trừ, lưu vào `data/violation_feedback.jsonl` với **trọng số mẫu cao (4x–6x)** và huấn luyện lại mô hình ML.
3. **Tự động sửa Video (FFmpeg Auto-Fix Pipeline):**
   - Xóa metadata/tag công cụ AI (`-map_metadata -1`), zoom-crop 12% sạch góc delogo/watermark, chèn nhãn khai báo minh bạch AI tiếng Việt trong vùng an toàn TikTok, tự động tắt tiếng đoạn lời thoại vi phạm theo timestamp Whisper, làm mới chữ ký chống `Unoriginal`, và **chèn xen clip quay sản phẩm thật** để chữa lỗi `AIGC-03`, kèm so sánh rủi ro **Trước vs Sau**.
4. **Tạo Hồ sơ Kháng nghị (Appeal Kit):**
   - Đánh giá khách quan điều kiện kháng nghị, trích xuất bằng chứng kỹ thuật, sinh mẫu đơn kháng nghị song ngữ **Tiếng Việt + English** và checklist chứng từ đính kèm gửi trong 30 ngày.

## Lệnh sử dụng nhanh

```powershell
cd tiktokshop-aigc-compliance

# 1. Mở giao diện Web Dashboard 5 tab
.\.venv\Scripts\tiktokshop-guard.exe serve --host 127.0.0.1 --port 8090

# 2. Kiểm tra video theo điểm sức khỏe kênh CHR
.\.venv\Scripts\tiktokshop-guard.exe audit "video.mp4" --chr-score 135 --risk-mode auto

# 3. Tự động sửa video bị cảnh báo/vi phạm (kèm chèn clip quay sản phẩm thật tùy chọn)
.\.venv\Scripts\tiktokshop-guard.exe fix "video.mp4" --real-clip "clip_that.mp4" --out "video_fixed.mp4"

# 4. Ghi nhận án phạt thật từ TikTok Shop (hoặc ảnh chụp thông báo) & retrain AI ngay
.\.venv\Scripts\tiktokshop-guard.exe feedback "video.mp4" --ticket-image "thong_bao_phat.png" --retrain

# 5. Tạo Hồ sơ Kháng nghị (Appeal Kit) khi bị TikTok Shop quét nhầm
.\.venv\Scripts\tiktokshop-guard.exe appeal "video.mp4" --ticket-id "TTS-12345" --product "Áo Tie-Dye S4" --out "appeal_kit.md"
```
