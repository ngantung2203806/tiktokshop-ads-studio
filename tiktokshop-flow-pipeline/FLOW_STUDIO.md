# Flow Studio · Hậu kỳ hàng loạt trên máy

Flow Studio nhận MP4, MOV, MKV hoặc WebM dọc 9:16. Công cụ đọc video đã tải về và xuất bản mới, không gửi video lên mạng, không dùng credit và không thao tác với tài khoản Google. Video cần điểm ảnh vuông, không có cờ xoay. Dùng nguồn 360 × 640 để thử trước.

## Cài đặt

Chạy từ thư mục `tiktokshop-flow-pipeline`. Cần Python 3.10 trở lên, Tk 8.6 cho giao diện, FFmpeg và FFprobe trong PATH. FFmpeg cần có libx264, delogo, hqdn3d, blend và unsharp. Đã thử bản 7.1 trên Windows.

```powershell
python -m pip install -r requirements-studio.txt
python scripts/flow_studio.py
```

**AI trên Windows x64** cần GPU hỗ trợ Vulkan. Chỉ chạy lệnh cài dưới đây một lần. Nó tải [gói NCNN chính thức của Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0), đối chiếu SHA-256 với gói đã thử và giải nén mô hình x4plus vào `tools/realesrgan`. Không có tệp thực thi hay trọng số mô hình trong Git.

```powershell
python scripts/setup_flow_ai.py
```

Nếu đã tải gói Windows 20220424, dùng `python scripts/setup_flow_ai.py --zip "duong-dan.zip"`. Có thể dùng [bản NCNN cho hệ điều hành khác](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan) bằng cách đặt biến môi trường `REALESRGAN_EXE` trỏ tới tệp thực thi. Giữ thư mục `models` cạnh tệp thực thi. Mô hình cần hai tệp `realesrgan-x4plus.param` và `realesrgan-x4plus.bin`. Nếu chưa có GPU phù hợp, chọn FFmpeg. Giao diện [Flow 360p ban đầu](FLOW_360P.md) vẫn dùng được mà không cần NumPy.

## Xuất một hoặc nhiều video

1. Mở **FlowStudio.cmd** trên Windows hoặc chạy `python scripts/flow_studio.py`. Bấm **Chọn video** để chọn nhiều tệp hoặc **Mở thư mục**. Danh sách chỉ lấy video trực tiếp trong thư mục.
2. Duyệt từng clip bằng danh sách ở trên. Khung vàng là vùng nghi có logo cố định. Chỉ bấm **Dùng gợi ý** nếu vùng đúng, hoặc kéo chuột trên ảnh gốc để sửa. Khung xanh là vùng sẽ được xử lý. **Bỏ chọn** để giữ nguyên. Mỗi clip lưu một vùng riêng trong phiên. Các clip chưa duyệt giữ nguyên logo.
3. Kéo thanh thời gian qua đầu, giữa, cuối và cảnh tay chạm áo. Ảnh phải mặc định là bản xem nhanh bằng FFmpeg. Bấm **Xem thử 1 khung AI** để so sánh với kết quả Real-ESRGAN ở đúng thời điểm đó. Khi đổi thời điểm, giao diện trở lại bản xem nhanh.
4. Chọn riêng phương pháp xuất **AI · Real-ESRGAN x4+** hoặc **FFmpeg · Xuất nhanh**, mức xử lý và kích thước 720 × 1280 hoặc 1080 × 1920. Các lựa chọn này áp dụng cho cả lô. Với S05 thử **Giữ vân vải** và đối chiếu lại số nút, viền bện, hạt ánh kim. Nếu mặt hoặc vải bị biến đổi, thử FFmpeg.
5. Bấm **Xuất lô và báo cáo**, chọn thư mục cha và kiểm tra số clip sẽ xử lý logo. Chương trình tạo thư mục mới có đuôi `.flow-report`. Chỉ xử lý một video mỗi lần. Có thể dừng lô, các tệp đã lưu vẫn còn. Nếu FFmpeg đang chạy, chương trình chờ bước đó kết thúc.
6. Mở `index.html` để xem hình trước và sau, bảng thông số và các cảnh báo. `report.json` chứa kết quả để xử lý tiếp. Giữ các tệp cùng thư mục. Clip hỏng được ghi riêng, các clip khác vẫn chạy. Kiểm tra video ở kích thước thật và bật nhãn **Nội dung do AI tạo** khi đăng.

## Đọc kết quả

- **Vùng logo** được đề xuất bằng cách tìm các nét có độ tương phản bền qua tối đa 13 khung hình ở bốn góc. Đây là gợi ý hình học, có thể nhầm với chữ, khuy áo hoặc họa tiết đứng yên. Logo nhỏ, mờ, di động hoặc sát mép có thể bị bỏ sót. Chỉ chọn vùng trên video bạn có quyền chỉnh sửa. Bộ lọc nội suy nền trong vùng được duyệt, có thể tạo vệt mờ khi sản phẩm đi ngang. Không xử lý dấu SynthID ẩn.
- **Độ nét** dùng độ lớn trung bình bình phương của đáp ứng Laplacian rồi lấy căn, **nhiễu** dùng sai số cục bộ trên vùng ít biến thiên. Hai video được lấy mẫu ở cùng kích thước 360 × 640. Chênh lệch độ sáng được tính ngoài vùng logo. Số liệu chỉ giúp tìm cảnh cần xem lại. Cảnh đứng yên có chủ ý, nền trắng hoặc vải dệt dày có thể tạo cảnh báo.
- **Chất lượng** được đánh giá trên khung mẫu. Công cụ chưa xác minh đúng mẫu áo, chữ thêu, giải phẫu, độ chính xác màu hay chính sách TikTok. Chạy quy trình kiểm duyệt riêng của dự án trước khi đăng.
- **AI** chạy Real-ESRGAN x4plus từng khung, ghép 55% hình AI với 45% hình gốc đã đổi kích thước và làm nét kênh sáng. Đây là lựa chọn bảo toàn chi tiết, không bảo đảm khôi phục đúng từng sợi vải. Nên xem kỹ hiện tượng nhấp nháy giữa các khung. Chỉ dùng AI với tốc độ khung hình cố định và mốc bắt đầu đồng bộ. Nếu thiếu mô hình hoặc gặp lỗi GPU, chương trình báo lỗi để bạn chọn lại.
- **Tài nguyên** cần khoảng 4,4 GiB trống cho một clip 15 giây 360 × 640 ở 24 fps theo mức dự phòng. Bộ lọc tái sử dụng ảnh đầu ra cho khung đầu vào trùng khớp. Clip có chuyển động liên tục tốn thời gian hơn nhiều. Ảnh trung gian tự dọn khi kết thúc bình thường. Video giữ FPS, số khung nếu có trong dữ liệu nguồn và luồng AAC đầu tiên, các định dạng tiếng khác được mã hóa sang AAC.

## Dòng lệnh

```powershell
python scripts/flow_batch.py "RUN/results" --scan --out "scan.flow-report"
python scripts/flow_finish.py "ao.mp4" --engine ai --preset fabric --preview 2 --out "ao.compare.png"
python scripts/flow_batch.py "RUN/results" --engine ai --size 1080 --preset fabric --boxes "duyet.json" --out "lo01.flow-report"
```

Dùng thư mục đích mới cho từng lần chạy. Quét thử không tạo MP4. Sau khi xem vùng gợi ý, chỉ thêm tên tệp và bốn tọa độ x, y, rộng, cao đã duyệt vào `duyet.json`, tính trên khung gốc. Ví dụ dưới đây minh họa một logo thử ở góc dưới bên phải.

```json
{
  "ao.mp4": [289, 596, 57, 20]
}
```

Không truyền `--boxes` nếu muốn giữ mọi logo. Tệp vắng mặt trong JSON không bị chỉnh vùng. Không dùng chung tên tệp giữa hai video trong một lô.

## Kiểm thử

```powershell
python -m unittest discover -s tests -v
node --test tests/flow_browser.test.mjs
$env:FLOW_TEST_AI = "1"
python -m unittest discover -s tests -p test_flow_studio.py -v
```

Bài kiểm thử GPU chỉ chạy khi bật `FLOW_TEST_AI`. Nó kiểm tra ảnh xem trước, luồng AAC, đầu ra 1080p và tốc độ 24000/1001 fps trên video thử cục bộ.
