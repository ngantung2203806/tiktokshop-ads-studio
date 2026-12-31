# Từ bản nháp Flow 360p đến video TikTok Shop

Dùng cho clip dọc 9:16 của bạn. Các lệnh dưới đây chạy từ thư mục `tiktokshop-flow-pipeline/`. Cần Python 3.10+, FFmpeg và FFprobe trong PATH. Giao diện chọn vùng cần Tk 8.6. Nên dùng FFmpeg 7.1 có libx264, delogo, hqdn3d và unsharp. Không cần cài thư viện Python ngoài, đăng nhập hay tải clip lên dịch vụ nào để hậu kỳ.

## Đã có video

Chạy `python scripts/flow_finish.py` hoặc mở `Flow360.cmd` trên Windows. Có thể kéo một MP4 vào tệp CMD.

1. Bấm **Mở video** và chọn bản tải gốc trong `RUN/results/` hoặc trên máy.
2. Thử **Cân bằng** trước. Chọn **Giữ vân vải** nếu đường dệt, chỉ may hay răng khóa bị bệt. Chọn **Giảm nhiễu** khi nền có nhiều hạt hoặc ô nén. So sánh ở cùng thời điểm.
3. Nếu cần xử lý logo nhỏ đứng yên, kéo một khung trên ảnh trái, bao trọn logo và khoảng 2–3 pixel nền sạch. Giữ khoảng cách ít nhất 2 pixel với mép ảnh gốc. Ảnh phải mô phỏng kết quả. Bấm **Bỏ vùng chọn** để chỉ nâng kích thước.
4. Kéo thanh thời gian qua đầu, giữa, cuối và lúc bàn tay hoặc áo đi ngang logo. Nếu thấy vệt mờ, thu nhỏ vùng hoặc bỏ chọn. Hãy giữ phần nhận diện thương hiệu thật trên sản phẩm.
5. Chọn 720 × 1280 hoặc 1080 × 1920 rồi **Xuất MP4** với tên mới. Chạy kiểm duyệt trước khi đăng và bật nhãn **Nội dung do AI tạo** trên TikTok.

Công cụ dùng điểm ảnh xung quanh để lấp vùng đã chọn suốt clip, trước khi đổi kích thước. Không cắt góc hay phóng to để giấu logo. Phương pháp này phù hợp nền ít chi tiết. Logo động, áp sát mép hoặc che lên áo có thể để lại vệt. Chỉ xử lý clip bạn có quyền chỉnh sửa. [Google giải thích về watermark](https://support.google.com/flow/answer/16353333?hl=en) và tùy chọn Visible watermarking tùy tài khoản. Logo nhìn thấy khác với SynthID ẩn. Công cụ này không nhắm tới SynthID.

FFmpeg lọc nhiễu nhẹ, đổi kích thước bằng Lanczos, tăng nét trên độ sáng và xuất H.264 CRF 17. Chế độ vân vải bỏ qua lọc nhiễu. Xuất 1080p từ 360p không thể phục hồi chi tiết chưa có trong bản gốc. Ảnh xem trước được thu nhỏ, chưa qua nén MP4 và có thể chênh nhẹ vì bộ lọc dùng khung hình lân cận. Hãy xem bản xuất ở kích thước thật. Công cụ giữ FPS, chép nguyên luồng AAC đầu tiên, đổi âm thanh định dạng khác sang AAC và giữ im lặng nếu nguồn không có tiếng. FFprobe kiểm tra đầu ra trước khi lưu. Tệp đã có được giữ nguyên.

## Chuẩn bị lượt tạo mới

```powershell
python scripts/flow_direct.py plan S05 --variant D --optimize-360p
python scripts/flow_direct.py plan S09 --variant ALL --optimize-360p
```

Cờ này chỉ áp dụng cho mã hàng, giữ nguyên thứ tự ảnh, thời lượng và các mốc cảnh. Cờ bổ sung hướng dẫn làm rõ sản phẩm, giữ ánh sáng ổn định, hạn chế nhòe và giữ chi tiết chính xa góc dưới bên phải. Kịch bản gốc và lệnh cũ không thay đổi. Hãy chọn một phiên bản trước khi tính chuyện tạo cả bộ.

Lệnh chỉ lập kế hoạch. Làm theo [quy trình tạo trên Flow](GOOGLE_FLOW.md) để duyệt dự toán và lưu kết quả. Đối chiếu giá trực tiếp trước mỗi lượt. Bảng dưới đây dựa trên [bảng credit Omni Flash 1.2 của Google](https://support.google.com/flow/answer/16526234?hl=en) cho tài khoản đủ điều kiện, mỗi kịch bản một kết quả.

| Phương án 15 giây | 1 video | 5 video |
| --- | ---: | ---: |
| Tạo 720p | 60 | 300 |
| Tạo 360p và hậu kỳ trên máy | 20 | 100 |
| Tạo 360p và nâng lên 1080p trong Flow | 25 | 125 |
| Tạo 360p trong 10 giây rồi Extend thêm 5 giây và hậu kỳ trên máy | 15 | 75 |

`credit_comparison` tách chi phí hậu kỳ khỏi giá tạo. `optional_flow_upscale_1080p` chỉ là phần cộng thêm. `manual_10s_plus_extend_5s` là phương án tham khảo cần chia lại kịch bản và thao tác [Extend](https://support.google.com/flow/answer/16935718?hl=en) riêng trên Flow. Hai lượt có thể lệch chuyển động hoặc đổi chi tiết sản phẩm. Không dùng dự toán này để đặt trước một lượt 15 giây. Lệnh không tự cắt ngắn, tự tạo thêm, tự nâng độ phân giải hay cấp ngân sách.

## Dòng lệnh

Ví dụ với logo giả định trên khung 360 × 640. Thay bốn số bằng tọa độ x, y, chiều rộng, chiều cao đọc từ giao diện. Gốc tọa độ ở góc trên trái của tệp nguồn. Bỏ cả `--logo` và bốn số nếu không cần xử lý logo.

```powershell
python scripts/flow_finish.py "ao.mp4" --gui
python scripts/flow_finish.py "ao.mp4" --preset fabric --logo 288 596 60 22 --preview 3 --out "so-sanh.png"
python scripts/flow_finish.py "ao.mp4" --preset fabric --logo 288 596 60 22 --size 1080 --out "ao-1080p.mp4"
python scripts/flow_finish.py "ao.mp4" --preset balanced --size 720 --out "ao-720p.mp4"
```

## Ghép cảnh và phụ đề trong một lần mã hóa

Nếu còn dựng giọng đọc hoặc chữ, dùng trực tiếp video gốc trong `render_plan.json` và thêm `local_finish` vào từng clip cần xử lý. Tránh nén lại bản MP4 đã nâng kích thước. Cảnh không có trường này giữ cách dựng cũ. Cả dự án ghép dùng FPS của kế hoạch. Nếu muốn giữ tiếng ASMR, bật `keep_clip_audio` và chọn mức âm lượng phù hợp.

```json
{
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "keep_clip_audio": true,
  "clip_audio_volume": 1.0,
  "output": "06_exports/ao-xuat.mp4",
  "clips": [
    {
      "path": "04_raw_assets/ao.mp4",
      "local_finish": { "preset": "fabric", "logo": [288, 596, 60, 22] }
    }
  ]
}
```

Chọn `balanced`, `fabric` hoặc `soft`. Bỏ khóa `logo` để giữ nguyên logo. Lưu ví dụ thành `06_exports/render_plan.json`, thay đường dẫn và vùng chọn, rồi chạy thử trước khi xuất.

```powershell
python scripts/assemble_tiktok_video.py --plan 06_exports/render_plan.json --dry-run
python scripts/assemble_tiktok_video.py --plan 06_exports/render_plan.json
```
