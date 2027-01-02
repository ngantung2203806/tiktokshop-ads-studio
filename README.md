# TikTok Shop Ads Studio (Multi-Model AI Monorepo)

Hệ sinh thái sản xuất, tối ưu hóa và kiểm duyệt video quảng cáo **TikTok Shop (`9:16`, `1080×1920`)** được chuẩn hóa thành một **Monorepo duy nhất**, tối ưu để mọi mô hình & công cụ AI lập trình (**Antigravity, Gemini CLI, Claude Code, OpenAI Codex, Cursor, Windsurf...**) đều đọc hiểu ngay kiến trúc, quy chuẩn và tự vận hành nhất quán.

## Từ ChatGPT sang Google Flow

**[Flow Studio · Giai đoạn 10](tiktokshop-flow-pipeline/DASHBOARD.md#bộ-đăng-tiktok)** chuẩn bị bộ đăng TikTok từ video đã duyệt. Mở `FlowDashboard.cmd --post-kit` để chọn ảnh bìa, chỉnh caption và hashtag, gắn lịch đăng rồi tải ZIP. Tất cả chạy trên máy với 0 credit Flow.

**[Flow Studio · Giai đoạn 9](tiktokshop-flow-pipeline/DASHBOARD.md#kiểm-tra-ai)** đối chiếu video với ảnh sản phẩm và đánh dấu những lúc màu sắc, khuôn mặt hoặc chuyển động có dấu hiệu bất thường. Mở `FlowDashboard.cmd --quality` để xem chậm, ghi chú và duyệt trước khi lên lịch. Quét trên máy dùng 0 credit Flow.

**[Flow Studio · Giai đoạn 8](tiktokshop-flow-pipeline/DASHBOARD.md#ngân-sách-credit)** quản lý hạn mức ngày và tháng, giữ credit cho lượt đang chờ, đối soát chi phí và cảnh báo tạo trùng. Chạy `FlowDashboard.cmd --budget` để đặt hạn mức hoặc tạm dừng sản xuất.

**[Flow Studio · Giai đoạn 7](tiktokshop-flow-pipeline/DASHBOARD.md#hàng-đợi-sản-xuất)** nhập nhiều thư mục sản phẩm, tạo 5 kịch bản A–E cho mỗi mã và dự toán credit. Mở `FlowDashboard.cmd --queue` để chuẩn bị từng lượt trên Google Flow hoặc hậu kỳ một loạt MP4 có sẵn trên máy.

**[Flow Studio · Giai đoạn 6](tiktokshop-flow-pipeline/DASHBOARD.md#giọng-và-phụ-đề)** tạo giọng đọc tiếng Việt trên máy, căn phụ đề theo từng cụm lời và ghép vào video 1080 × 1920. Nghe thử, tải WAV và SRT, hoặc lưu MP4 mới vào thư viện.

**[Flow Studio · Giai đoạn 5](tiktokshop-flow-pipeline/DASHBOARD.md#viết-lời-bán-hàng)** thêm trình viết lời bán hàng theo từng cảnh. Bạn có thể chọn câu mở đầu, nhờ AI trên máy viết lại, chỉnh lời mời xem giỏ hàng và tải bản tiếng Việt cho cả A–E.

**[Flow Studio · Giai đoạn 4](tiktokshop-flow-pipeline/QUICK_FLOW.md)** thêm mục Tạo nhanh, tiện ích Chrome hỗ trợ điền ảnh và prompt, theo dõi MP4 mới trong Downloads, xử lý dấu sao trên video 360p phù hợp, xuất 1080p và đo thời gian từng bước. Bạn kiểm tra giá và tự bấm tạo trên Flow.

**[Flow Studio · Giai đoạn 3](tiktokshop-flow-pipeline/ANALYTICS_48H.md)** phân tích kết quả 48 giờ đầu, tìm kịch bản có tỷ lệ chuyển đổi tốt theo từng sản phẩm và xuất hai video thử nghiệm A/B chỉ khác 3 giây mở đầu.

**[Flow Studio · Giai đoạn 2](tiktokshop-flow-pipeline/DASHBOARD.md)** quản lý kịch bản 360p, dự toán credit, thư viện video, lịch đăng và đồng bộ Google Drive. Mở `tiktokshop-flow-pipeline/FlowDashboard.cmd` trên Windows sau khi cài đặt. Có thể dùng ảnh sản phẩm thật để kết video 15 giây từ clip Flow 10 giây.

**[Flow Studio · Giai đoạn 1](tiktokshop-flow-pipeline/FLOW_STUDIO.md)** có thể xuất cả thư mục video, thử Real-ESRGAN trên GPU, duyệt vùng logo và đối chiếu kết quả bằng báo cáo HTML cục bộ. Mở `tiktokshop-flow-pipeline/FlowStudio.cmd` trên Windows sau khi cài đặt.

[Hậu kỳ 360p trên máy](tiktokshop-flow-pipeline/FLOW_360P.md) hỗ trợ so sánh chi phí, chọn vùng logo cố định bằng chuột, giữ chi tiết vải và xuất MP4 720p hoặc 1080p. Mở `tiktokshop-flow-pipeline/Flow360.cmd` trên Windows hoặc chạy `python tiktokshop-flow-pipeline/scripts/flow_finish.py`.

Trong phiên ChatGPT có GitHub, Python và trình duyệt hỗ trợ tải tệp, hãy nhắn **“Mở dự án tiktokshop-ads-studio, soạn S05-D trên Google Flow ở 360p, dừng trước nút Tạo.”**

ChatGPT lấy đúng kịch bản và ảnh rồi thao tác trên [Flow Web](https://flow.google.com/) bằng tài khoản bạn chọn. TobyFlow vẫn dùng được khi cần xuất tệp theo cách cũ. Xem [cách chạy, dự toán và xử lý khi mất kết nối](tiktokshop-flow-pipeline/GOOGLE_FLOW.md).

> **Tệp chỉ dẫn cho AI Agent:**
> - Chuẩn chung đa nền tảng: [`AGENTS.md`](./AGENTS.md)
> - Claude Code: [`CLAUDE.md`](./CLAUDE.md)
> - Gemini CLI / Antigravity: [`GEMINI.md`](./GEMINI.md)
> - Agent Skills gốc: [`.agents/skills/`](./.agents/skills/)

---

## 1. Kiến trúc Monorepo (6 mô-đun)

| Thư mục | Vai trò chính | Stack / Công cụ | Trạng thái |
| :--- | :--- | :--- | :--- |
| [`tiktokshop-google-flow/`](./tiktokshop-google-flow/) | **Bộ chuẩn sản xuất mới nhất (`S11+`, `S05`, `S09`)**: cặp model nam/nữ dùng chung đã xóa watermark, quy chuẩn vận hành, kịch bản & prompt batch `jobs.json` | Google Flow Web · Gemini Omni 1.2 Flash | Active (Production) |
| [`tiktokshop-omni-studio/`](./tiktokshop-omni-studio/) | **Xưởng vận hành 15s (`S01–S11+`)**: danh bạ sản phẩm, bộ lọc ảnh sạch (`SP/TK/CT`), kiểm định pre-flight (`pipeline_helper.py`), bảng kiểm 35 video | Python 3.10+ · Gemini Omni 1.2 Flash | Active (Studio) |
| [`tiktokshop-flow-pipeline/`](./tiktokshop-flow-pipeline/) | **Pipeline 6 bước đầu-cuối**: kiểm tra từ cấm TikTok Shop (`check_policy.py`), chuẩn bị và kiểm tra lượt tạo trên Google Flow Web, ingest `ffprobe`, tạo voiceover `edge-tts` và ghép hậu kỳ `FFmpeg` safe-zone | Python · FFmpeg · `edge-tts` · Google Flow Web | Active (Automation) |
| [`tiktokshop-aigc-compliance/`](./tiktokshop-aigc-compliance/) | **Hệ thống kiểm duyệt & tự sửa tuân thủ AIGC (`tiktokshop-guard` v2)**: phân tích tín hiệu hình/âm/metadata, đánh giá theo điểm sức khỏe kênh CHR (`0–200`), FFmpeg auto-fix, feedback loop & Appeal Kit | Python · FastAPI · OpenCV · Whisper · EasyOCR · scikit-learn | Production (`11/11` tests pass) |
| [`s4-tiktokshop-video/`](./s4-tiktokshop-video/) | **Case study mã `S04` (HyperFrames)**: dự án video editorial 9:16 dựng bằng HTML/CSS/GSAP kèm `SPEC.md`, `REVIEW.md` và ảnh lookbook/flatlay | HyperFrames · HTML/CSS · GSAP | Reference / Case Study |
| [`s4-tiktok-video/`](./s4-tiktok-video/) | **Case study mã `S04` (Python + FFmpeg)**: bộ script dựng video v1–v3, tách giọng `edge-tts`, mix nhạc nền và burn phụ đề `.ass` | Python · FFmpeg · `edge-tts` | Reference / Archived |

---

## 2. Yêu cầu môi trường

- **Python** `>= 3.10`
- **FFmpeg & FFprobe** đã cài sẵn trên `PATH`
- **Node.js** `>= 18` *(nếu chạy HyperFrames ở `s4-tiktokshop-video/`)*
- *(Tùy chọn)* `edge-tts` (`pip install edge-tts`) cho tạo giọng đọc tiếng Việt ở `tiktokshop-flow-pipeline/`
- Luồng tạo video trên web cần đăng nhập Google Flow. Không cần Gemini API key.

> **Lưu ý về tệp nặng:** Video thành phẩm `.mp4`, tệp âm thanh `.wav/.mp3`, `.venv/`, bộ nhớ đệm Whisper/EasyOCR và model `.joblib` được loại trừ khỏi Git qua [`.gitignore`](./.gitignore). Xem liên kết Google Drive trong [`tiktokshop-omni-studio/tong_hop_video_da_tao_tiktokshop.md`](./tiktokshop-omni-studio/tong_hop_video_da_tao_tiktokshop.md).

---

## 3. Bắt đầu nhanh theo nhu cầu

### A. Kiểm tra trạng thái xưởng sản xuất & validate kịch bản (`S01–S11+`)
```powershell
cd tiktokshop-omni-studio
python scripts/pipeline_helper.py status
python scripts/pipeline_helper.py scan S10
python scripts/pipeline_helper.py validate S10
```

### B. Chuẩn bị một kịch bản để ChatGPT thao tác trên Google Flow

Chạy từ gốc kho. Các lệnh xem trước không tiêu credit.

```powershell
python tiktokshop-omni-studio/scripts/pipeline_helper.py validate S09
python tiktokshop-flow-pipeline/scripts/flow_direct.py plan S09 --variant B --resolution 360p
```

Để tạo thật, xem [quy trình Google Flow](tiktokshop-flow-pipeline/GOOGLE_FLOW.md). Chế độ xuất tệp TobyFlow nằm trong [hướng dẫn tương thích](tiktokshop-flow-pipeline/README.md).

### C. Cài đặt & chạy hệ thống kiểm duyệt AIGC (`tiktokshop-aigc-compliance`)
```powershell
cd tiktokshop-aigc-compliance
python -m venv .venv
.\.venv\Scripts\pip.exe install -e .
.\.venv\Scripts\tiktokshop-guard.exe train --samples 1800
.\.venv\Scripts\python.exe -m pytest -v
# Mở Web Dashboard 5 tab:
.\.venv\Scripts\tiktokshop-guard.exe serve --host 127.0.0.1 --port 8090
```

### D. Xem bộ chuẩn Google Flow (`S05`, `S09`, `S11+`) và cặp Model dùng chung
- Ảnh mẫu dùng chung đã làm sạch watermark: [`tiktokshop-google-flow/00_shared_models/`](./tiktokshop-google-flow/00_shared_models/) (`MODEL_NAM.png`, `MODEL_NU.png`) — đồng bộ hoàn toàn với [`tiktokshop-omni-studio/00_MODELS/`](./tiktokshop-omni-studio/00_MODELS/).
- Quy chuẩn vận hành: [`tiktokshop-google-flow/00_standards/`](./tiktokshop-google-flow/00_standards/).

---

## 4. Các chuẩn hóa đã hoàn tất trước khi đưa lên GitHub

1. **Làm sạch watermark bộ Model dùng chung:** Xóa sạch dấu sao Gemini góc dưới phải trên `MODEL_NAM.png` và `MODEL_NU.png` bằng reverse alpha blending (`gwr`).
2. **Đồng bộ `MODEL_NU.png` chuẩn waist-up áo thun trơn:** Thay thế ảnh cũ mặc blazer ở `tiktokshop-omni-studio/00_MODELS/`, cập nhật `shop_profile.json` và `products/S10-sweater-polo/jobs.json`.
3. **Vá lỗi đồng bộ thời lượng audio/video trong `assemble_tiktok_video.py`:** Neo luồng mix vào độ dài video thực tế (`target_dur`), tự kéo nhẹ khung hình cuối (`tpad`) khi voiceover dài hơn video và giữ nguyên độ lớn giọng đọc (`normalize=0` + `alimiter`).
4. **Chuẩn hóa đường dẫn đa hệ điều hành & bảo mật Public repo:** Loại bỏ đường dẫn cục bộ chứa tên người dùng Windows, không commit `.env`, `.venv`, cache hay video nặng.
