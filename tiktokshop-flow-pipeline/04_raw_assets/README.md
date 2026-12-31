# `04_raw_assets/` — Kho chứa ảnh Keyframe & clip tải từ Google Flow / TobyFlow

## Quy ước đặt tên khuyến nghị
Khi tải clip đạt yêu cầu về (hoặc chạy `scripts/ingest_raw_assets.py`), nên đặt tên theo thứ tự cảnh để ghép tự động nhanh nhất:
- `hook_a.mp4`, `hook_b.mp4`, `hook_c.mp4`
- `scene_02_reveal.mp4`
- `scene_03_demo_handle.mp4`
- `scene_04_proof_drink.mp4`
- `scene_05_cta.mp4`

## Google Flow trực tiếp

Với [chế độ ChatGPT](../GOOGLE_FLOW.md), các clip nằm trong `RUN/results/`. Kế hoạch ghép cảnh dùng đúng các tệp này, không cần chép vào đây.

## Đồng bộ từ TobyFlow khi dùng quy trình cũ
Nếu TobyFlow lưu về thư mục mặc định `Downloads\tobyflow_mcp`, chạy lệnh sau để gom vào đây và tự kiểm tra độ phân giải (`360p` / `720p` / `1080p`), tỷ lệ `9:16` và FPS:

```powershell
python scripts/ingest_raw_assets.py --source "$env:USERPROFILE\Downloads\tobyflow_mcp" --copy
```
