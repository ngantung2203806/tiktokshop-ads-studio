# TikTok Shop Ads Studio (Multi-Model AI Monorepo)

Hệ sinh thái sản xuất, tối ưu hóa và kiểm duyệt video quảng cáo **TikTok Shop (`9:16`, `1080×1920`)** được chuẩn hóa thành một **Monorepo duy nhất**, tối ưu để mọi mô hình & công cụ AI lập trình (**Antigravity, Gemini CLI, Claude Code, OpenAI Codex, Cursor, Windsurf...**) đều đọc hiểu ngay kiến trúc, quy chuẩn và tự vận hành nhất quán.

> **Tệp chỉ dẫn cho AI Agent:**
> - Chuẩn chung đa nền tảng: [`AGENTS.md`](./AGENTS.md)
> - Claude Code: [`CLAUDE.md`](./CLAUDE.md)
> - Gemini CLI / Antigravity: [`GEMINI.md`](./GEMINI.md)
> - Agent Skills gốc: [`.agents/skills/`](./.agents/skills/)

---

## 1. Kiến trúc Monorepo (6 mô-đun)

| Thư mục | Vai trò chính | Stack / Công cụ | Trạng thái |
| :--- | :--- | :--- | :--- |
| [`tiktokshop-google-flow/`](./tiktokshop-google-flow/) | **Bộ chuẩn sản xuất mới nhất (`S11+`, `S05`, `S09`)**: cặp model nam/nữ dùng chung đã xóa watermark, quy chuẩn vận hành, kịch bản & prompt batch `jobs.json` | Google Flow · Gemini Omni 1.2 Flash · TobyFlow | Active (Production) |
| [`tiktokshop-omni-studio/`](./tiktokshop-omni-studio/) | **Xưởng vận hành 15s (`S01–S11+`)**: danh bạ sản phẩm, bộ lọc ảnh sạch (`SP/TK/CT`), kiểm định pre-flight (`pipeline_helper.py`), bảng kiểm 35 video | Python 3.10+ · Gemini Omni 1.2 Flash | Active (Studio) |
| [`tiktokshop-flow-pipeline/`](./tiktokshop-flow-pipeline/) | **Pipeline 6 bước đầu-cuối**: kiểm tra từ cấm TikTok Shop (`check_policy.py`), xuất prompt TobyFlow + ước tính credit, ingest `ffprobe`, tạo voiceover `edge-tts` và ghép hậu kỳ `FFmpeg` safe-zone | Python · FFmpeg · `edge-tts` · TobyFlow | Active (Automation) |
| [`tiktokshop-aigc-compliance/`](./tiktokshop-aigc-compliance/) | **Hệ thống kiểm duyệt & tự sửa tuân thủ AIGC (`tiktokshop-guard` v2)**: phân tích tín hiệu hình/âm/metadata, đánh giá theo điểm sức khỏe kênh CHR (`0–200`), FFmpeg auto-fix, feedback loop & Appeal Kit | Python · FastAPI · OpenCV · Whisper · EasyOCR · scikit-learn | Production (`11/11` tests pass) |
| [`s4-tiktokshop-video/`](./s4-tiktokshop-video/) | **Case study mã `S04` (HyperFrames)**: dự án video editorial 9:16 dựng bằng HTML/CSS/GSAP kèm `SPEC.md`, `REVIEW.md` và ảnh lookbook/flatlay | HyperFrames · HTML/CSS · GSAP | Reference / Case Study |
| [`s4-tiktok-video/`](./s4-tiktok-video/) | **Case study mã `S04` (Python + FFmpeg)**: bộ script dựng video v1–v3, tách giọng `edge-tts`, mix nhạc nền và burn phụ đề `.ass` | Python · FFmpeg · `edge-tts` | Reference / Archived |

---

## 2. Yêu cầu môi trường

- **Python** `>= 3.10`
- **FFmpeg & FFprobe** đã cài sẵn trên `PATH`
- **Node.js** `>= 18` *(nếu chạy HyperFrames ở `s4-tiktokshop-video/`)*
- *(Tùy chọn)* `edge-tts` (`pip install edge-tts`) cho tạo giọng đọc tiếng Việt ở `tiktokshop-flow-pipeline/`
- *(Tùy chọn)* `google-genai >= 2.30.1` + biến môi trường `GEMINI_API_KEY` khi render trực tiếp qua API Omni Flash 1.2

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

### B. Chạy pipeline kiểm duyệt từ cấm, xuất prompt TobyFlow & dựng hậu kỳ FFmpeg
```powershell
cd tiktokshop-flow-pipeline
python scripts/check_policy.py 02_scripts/sample_campaign.json
python scripts/export_tobyflow_prompts.py 02_scripts/sample_campaign.json
# Sau khi có clip trong 04_raw_assets/ và giọng đọc trong 05_audio_subs/:
python scripts/assemble_tiktok_video.py --plan 06_exports/sample_tumbler_900ml_render_plan.template.json
```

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
