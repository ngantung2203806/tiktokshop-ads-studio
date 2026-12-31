# TikTok Shop Omni Flash 15s Studio

Xưởng vận hành sản xuất quảng cáo TikTok Shop 15 giây (`9:16`) dùng chung 1 cặp Model Nam – Nữ cho toàn bộ chuỗi sản phẩm `S01–S10` và `S11+` trên mô hình `gemini-omni-1.2-flash`.

## Cấu trúc thư mục
- `.agents/skills/tiktokshop-omni-pipeline/SKILL.md` — Quy trình tự động 6 khâu cho AI Agent.
- `config/shop_profile.json` — Cấu hình trung tâm (ID Drive, tiêu chuẩn Model, ma trận 5 kịch bản, thông số Omni Flash).
- `config/products_registry.json` — Danh bạ toàn bộ `S01–S11` (ID Drive, phân loại `nam`/`unisex`, lộ trình 3 đợt).
- `00_MODELS/` — Lưu cố định `MODEL_NU.png` và `MODEL_NAM.png`.
- `scripts/pipeline_helper.py` — Công cụ xem tiến độ (`status`), khởi tạo mã (`init`), quét/lọc ảnh (`scan`), kiểm định trước render (`validate`).
- `products/` — Mỗi mã sản phẩm là 1 thư mục độc lập gồm `assets/`, `kich_ban_5_video_15s.md`, `jobs.json`, `outputs/`.

## Bắt đầu nhanh

Ảnh model đã nằm trong kho. Chạy từ thư mục này để xem trạng thái và duyệt kịch bản.

```sh
python scripts/pipeline_helper.py status
python scripts/pipeline_helper.py scan S05
python scripts/pipeline_helper.py validate S09
python ../tiktokshop-flow-pipeline/scripts/flow_direct.py plan S10 --variant D
```

S05 và S09 dùng cấu trúc Google Flow. S10 dùng thư mục products. Xem [cách chạy từ ChatGPT](../tiktokshop-flow-pipeline/GOOGLE_FLOW.md).
