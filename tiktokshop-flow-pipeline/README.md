# TikTok Shop AI Video Pipeline (`Antigravity + Google Flow + TobyFlow`)

Dây chuyền sản xuất video quảng cáo TikTok Shop dọc **`9:16` (`1080×1920`)** kết hợp:
- **Antigravity:** Phân tích sản phẩm, viết kịch bản/đa biến thể Hook, kiểm duyệt từ cấm TikTok Shop, xuất prompt chuẩn cho TobyFlow, tạo giọng đọc tiếng Việt (`edge-tts`) + phụ đề, và hậu kỳ tự động bằng `FFmpeg`.
- **Google Flow (gói Google AI Pro):** Tạo ảnh Keyframe chuẩn nhãn mác bằng **Nano Banana (`0 credit`)**, sau đó tạo video bằng **Veo 3.1 Lite (`10 credit/clip`, upscale `1080p` miễn phí)** hoặc **Omni Flash 1.2 (`360p` 1 credit/giây → upscale `1080p` miễn phí cho clip ≤10s)**.
- **TobyFlow:** Tự động chạy hàng loạt (Batch Generate / Workflow) trên Google Flow và tải file về máy. Hỗ trợ **cả 2 chế độ**:
  - **Chế độ A (TobyFlow Free — dùng ngay):** Antigravity xuất file prompt `.txt` vào `03_prompts/` → bạn dán chạy hàng loạt trên TobyFlow → kéo/import clip vào `04_raw_assets/` → Antigravity hậu kỳ tự động.
  - **Chế độ B (TobyFlow Premium + MCP — tự động hóa toàn phần):** Khi đã nâng cấp TobyFlow Premium và điền Token vào `~/.gemini/config/mcp_config.json`, Antigravity gọi thẳng `gen_image` / `gen_video` / `run_workflow` qua MCP.

---

## Cấu trúc thư mục

```text
tiktokshop-flow-pipeline/
├── GEMINI.md                          # Luật cố định của dự án (chính sách TikTok Shop, tối ưu credit)
├── README.md                          # Hướng dẫn sử dụng nhanh
├── .agents/
│   └── skills/
│       └── tiktokshop-flow-pipeline/
│           └── SKILL.md               # Quy trình 6 bước để Antigravity tự vận hành
├── 01_product/                        # Ảnh chụp thật sản phẩm + file product_brief.json
├── 02_scripts/                        # Kịch bản phân cảnh JSON (có nhiều biến thể Hook)
├── 03_prompts/                        # File prompt .txt & manifest .json xuất cho TobyFlow
├── 04_raw_assets/                     # Ảnh Keyframe & clip tải từ TobyFlow / Google Flow về
├── 05_audio_subs/                     # Giọng đọc tiếng Việt (.mp3/.wav), nhạc nền, phụ đề (.srt)
├── 06_exports/                        # Video thành phẩm 1080x1920 (9:16) sẵn sàng đăng TikTok Shop
└── scripts/
    ├── check_policy.py                # Quét từ cấm / rủi ro vi phạm chính sách TikTok Shop
    ├── export_tobyflow_prompts.py     # Xuất file batch .txt + ước tính credit Google Flow
    ├── ingest_raw_assets.py           # Gom & kiểm tra độ phân giải/FPS/tỷ lệ clip bằng ffprobe
    ├── generate_voiceover.py          # Tạo giọng đọc tiếng Việt + phụ đề .srt bằng edge-tts
    └── assemble_tiktok_video.py       # Ghép cảnh + lồng tiếng + phụ đề vùng an toàn bằng FFmpeg
```

---

## Bắt đầu nhanh trong 5 phút (Chạy ngay trên TobyFlow Free)

1. **Mở thư mục `tiktokshop-flow-pipeline/` làm Workspace** trong công cụ AI của bạn.
2. **Nạp thông tin sản phẩm:**
   - Bỏ 3–5 ảnh chụp thật sản phẩm vào `01_product/`.
   - Copy `01_product/product_brief.template.json` thành `01_product/product_brief.json` rồi điền thông tin sản phẩm (hoặc gửi thẳng ảnh & mô tả sản phẩm vào khung chat để Antigravity tự điền).
3. **Sinh kịch bản & xuất prompt cho TobyFlow:**
   - Nhắn Antigravity: *"Tạo kịch bản chiến dịch TikTok Shop cho sản phẩm trong `01_product/product_brief.json` với 3 Hook khác nhau và xuất prompt cho TobyFlow."*
   - Hoặc tự chạy thử trên kịch bản mẫu:
     ```powershell
     python scripts/export_tobyflow_prompts.py 02_scripts/sample_campaign.json
     ```
4. **Chạy tạo ảnh → tạo video trên Google Flow bằng TobyFlow (2 chặng để không méo nhãn):**
   - **Chặng 1 (Ảnh Keyframe – `0 credit`):** Mở `03_prompts/<campaign>_01_keyframes_nanobanana.txt`, nạp ảnh thật sản phẩm vào mục tham chiếu (*Ingredients*) trên Google Flow rồi chạy Batch Generate qua TobyFlow ở tỷ lệ `9:16`. Duyệt các ảnh giữ đúng bao bì/logo 100%.
   - **Chặng 2 (Image-to-Video):** Mở `03_prompts/<campaign>_02_videos_ggflow.txt`, gắn từng ảnh Keyframe đã duyệt làm khung hình đầu, chọn **Veo 3.1 Lite** (10 credit/clip, 720p→1080p miễn phí) hoặc **Omni Flash 1.2 `360p`** (1 credit/giây → upscale `1080p` miễn phí cho clip ≤10s trên gói Google Pro). **Không chọn `4K` cho video trên Google Pro.**
5. **Đưa clip về `04_raw_assets/` và kiểm tra chất lượng tự động:**
   ```powershell
   python scripts/ingest_raw_assets.py --source "$env:USERPROFILE\Downloads\tobyflow_mcp" --copy
   ```
   *(Lệnh sẽ tự cảnh báo nếu còn clip ở `360p` chưa upscale hoặc sai tỷ lệ dọc `9:16`.)*
6. **Tạo voiceover tiếng Việt + ghép video hoàn chỉnh `1080×1920`:**
   ```powershell
   python scripts/generate_voiceover.py 02_scripts/sample_campaign.json --voice vi-VN-HoaiMyNeural
   python scripts/assemble_tiktok_video.py --plan 06_exports/render_plan.json
   ```
   Thành phẩm `.mp4` sẽ nằm trong `06_exports/`.
