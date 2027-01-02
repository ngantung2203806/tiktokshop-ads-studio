# TikTok Shop với ChatGPT và Google Flow

[Xem storyboard S05-A và các bước thực hiện đầu tiên](STORYBOARD_S05.md) để thử một video dọc 15 giây từ cảnh cận sản phẩm đến gói đăng.

**[Bộ đăng TikTok · Giai đoạn 10](DASHBOARD.md#bộ-đăng-tiktok)** đóng gói MP4 đã duyệt kèm ảnh bìa JPG, caption, hashtag và lịch ICS. Chạy `FlowDashboard.cmd --post-kit` hoặc bấm **Chuẩn bị đăng** ngay sau khi duyệt video.

**[Kiểm tra AI · Giai đoạn 9](DASHBOARD.md#kiểm-tra-ai)** so video với ảnh của kịch bản A–E, tìm đoạn nghi sai màu, biến dạng mặt, đứng hình hoặc nhấp nháy. Chạy `SetupVideoQuality.cmd` một lần rồi mở `FlowDashboard.cmd --quality` để xem từng mốc và duyệt video trên máy.

**[Ngân sách credit · Giai đoạn 8](DASHBOARD.md#ngân-sách-credit)** dùng chung cho Tạo nhanh và Hàng đợi. Chạy `FlowDashboard.cmd --budget` để đặt hạn mức, đối soát số đã trừ và xem chi phí bình quân. Có thể tạm dừng sản xuất và phục hồi hậu kỳ từ tệp trên máy.

**[Hàng đợi sản xuất · Giai đoạn 7](DASHBOARD.md#hàng-đợi-sản-xuất)** hỗ trợ nhập nhiều thư mục ảnh, xếp A–E theo mã sản phẩm, dự toán credit và xử lý lần lượt các MP4 có sẵn. Mở `FlowDashboard.cmd --queue`. Bạn xác nhận riêng từng lần tạo trên Google Flow.

**[Giọng và phụ đề · Giai đoạn 6](DASHBOARD.md#giọng-và-phụ-đề)** dùng lời đã áp dụng trong Kịch bản để tạo giọng tiếng Việt, phụ đề SRT và MP4 dọc 15 giây. Chạy `SetupVoiceVI.cmd` một lần rồi mở `FlowDashboard.cmd --voice`.

**[Viết lời bán hàng · Giai đoạn 5](DASHBOARD.md#viết-lời-bán-hàng)** cho phép chọn câu mở đầu, thử ba giọng viết và lưu từng cảnh tiếng Việt. Chạy `SetupScriptwriter.cmd` một lần nếu muốn dùng Qwen3 trên máy, rồi mở `FlowDashboard.cmd --writer`.

**[AI phân tích ảnh sản phẩm](DASHBOARD.md#ai-phân-tích-ảnh-sản-phẩm)** dùng CLIP trên máy để gợi ý nhóm hàng, góc chụp và chi tiết cho 5 kịch bản. Cài một lần bằng `SetupProductVision.cmd`. Ảnh được phân tích cục bộ, không cần khóa API.

**[Tạo sản phẩm mới](DASHBOARD.md#tạo-sản-phẩm-mới)** cần tên và 1–6 ảnh. Mở `FlowDashboard.cmd --new-product` để tự tạo và lưu năm kịch bản A–E trên máy, sau đó chọn bản muốn thử trong Google Flow.

**[Tạo nhanh · Giai đoạn 4](QUICK_FLOW.md)** hỗ trợ điền bản nháp bằng tiện ích Chrome, nhận MP4 từ Downloads, xử lý dấu sao nhìn thấy và xuất video 1080p trên máy. Mở `FlowDashboard.cmd` và chọn **Tạo nhanh** để bắt đầu.

**[Hiệu quả 48 giờ · Giai đoạn 3](ANALYTICS_48H.md)** hỗ trợ nhập kết quả từng bài hoặc bằng CSV, so sánh theo sản phẩm, đề xuất kịch bản và xuất cặp MP4 thử nghiệm A/B trên máy. Mở `FlowDashboard.cmd` sau khi cài đặt.

**[Flow Studio · Giai đoạn 2](DASHBOARD.md)** có bảng điều khiển tiếng Việt, kịch bản tiết kiệm 360p, thư viện video, lịch đăng và đồng bộ Google Drive. Cài thư viện theo hướng dẫn rồi mở `FlowDashboard.cmd`.

**[Flow Studio · Hậu kỳ hàng loạt](FLOW_STUDIO.md)** hỗ trợ Real-ESRGAN, gợi ý vùng logo cố định theo từng clip và báo cáo so sánh trước–sau. Mở `FlowStudio.cmd` hoặc chạy `python scripts/flow_studio.py` sau khi cài các thư viện.

**[Tối ưu 360p và xử lý logo nhìn thấy](FLOW_360P.md)** · Dùng `python scripts/flow_direct.py plan S05 --variant D --optimize-360p` để so sánh chi phí. Mở `Flow360.cmd` trên Windows hoặc chạy `python scripts/flow_finish.py` để khoanh logo, xem trước và xuất MP4 trên máy.

Mặc định dùng [Google Flow trực tiếp](GOOGLE_FLOW.md). ChatGPT cần quyền thao tác trong trình duyệt để nạp ảnh, điền prompt, tạo và tải kết quả. Mở phiên có GitHub rồi nhắn “Chuẩn bị S09-B trên Google Flow, 360p, chưa tạo video”.

Từ thư mục này, có thể tính thử chi phí bằng `python scripts/flow_direct.py plan S09 --variant B`. Không cần cài TobyFlow. Lệnh Python chỉ lập kế hoạch và quản lý trạng thái.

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
    ├── flow_direct.py                # Hàng đợi, giới hạn chi phí, kiểm tra tệp tải về
    ├── flow_plan.py                  # Đọc cả jobs.json và chiến dịch nhiều cảnh
    ├── flow_finish.py                # Hậu kỳ clip dọc, xem trước và kiểm tra đầu ra
    ├── flow_editor.py                # So sánh khung hình và chọn vùng logo bằng chuột
    ├── flow_browser.mjs              # Thao tác trên trang Flow đã đăng nhập
    ├── check_policy.py                # Quét từ cấm / rủi ro vi phạm chính sách TikTok Shop
    ├── export_tobyflow_prompts.py     # Xuất file batch .txt + ước tính credit Google Flow
    ├── ingest_raw_assets.py           # Gom & kiểm tra độ phân giải/FPS/tỷ lệ clip bằng ffprobe
    ├── generate_voiceover.py          # Tạo giọng đọc tiếng Việt + phụ đề .srt bằng edge-tts
    └── assemble_tiktok_video.py       # Ghép cảnh + lồng tiếng + phụ đề vùng an toàn bằng FFmpeg
```

---

## Tương thích với TobyFlow khi được yêu cầu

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
