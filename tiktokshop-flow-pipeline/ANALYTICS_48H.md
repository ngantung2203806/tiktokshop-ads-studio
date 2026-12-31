# Flow Studio · Giai đoạn 3

Mở **Hiệu quả 48 giờ** trong [bảng điều khiển](DASHBOARD.md) để so sánh video, chọn bài gốc và thử hai cách mở đầu cho từng sản phẩm. Có thể dùng lại dữ liệu lịch đăng giai đoạn 2. Phân tích và dựng A/B chạy trên máy. Ứng dụng không tự lấy số liệu TikTok, đăng bài hay gửi yêu cầu tạo video cho Flow.

## Bắt đầu

Từ thư mục `tiktokshop-flow-pipeline`, dùng Python 3.11 trở lên, FFmpeg và FFprobe trong PATH. Nếu đã chạy giai đoạn 2 trên máy này, có thể mở lại `FlowDashboard.cmd`. Đóng phiên cũ trước khi mở phiên mới.

```powershell
python -m pip install -r requirements-dashboard.txt
python scripts/dashboard.py --check
python scripts/dashboard.py
```

1. Trong **Lịch đăng**, sửa bài đã lên lịch, chọn **Đã đăng**, ghi đúng giờ đăng thực tế theo giờ Việt Nam và lưu. Với bài cũ chưa có trong lịch, vào **Hiệu quả 48 giờ → Bài đã đăng** rồi bấm nút thêm. Tên, mã sản phẩm, kịch bản A–E và cách sản xuất phải khớp video. Nên gắn MP4 gốc và đường dẫn TikTok.
2. Trong **Hiệu quả 48 giờ → Bài đã đăng**, xem mốc đo. Ví dụ, một bài đăng lúc 20 giờ ngày 1/8 sẽ được nhập số liệu từ 20 giờ ngày 3/8. Ứng dụng hiển thị nhắc việc khi mở bảng điều khiển. Không cần chạy máy liên tục.
3. Nhập số liệu trong đúng 48 giờ đầu. Nếu đến ngày thứ tư mới nhập, hãy dùng báo cáo đã lọc về hai ngày đầu. Studio không thể suy ra các giá trị này từ tổng tích lũy của ngày thứ tư.
4. Xem **Phân tích** và lọc mã sản phẩm. Bấm **Lưu thử nghiệm A/B** khi đã có gợi ý. Bấm **Kịch bản TXT** để lấy hướng dẫn dựng, hoặc **Xuất hai MP4** trước khi lên lịch. Cả hai bản dùng chung âm thanh và 12 giây cuối.
5. Dùng **Lên lịch A** và **Lên lịch B** trong thẻ thử nghiệm để liên kết đúng hai bài. Cập nhật giờ đăng thực tế và số liệu từng bản sau 48 giờ. Nếu có đủ dữ liệu, Studio sẽ giữ câu mở đầu có tỷ lệ đơn cao hơn khi đề xuất lần tiếp theo cho cùng nhóm.

## Dữ liệu và CSV

Dùng **Nhập CSV → Tải mẫu cho bài đến hạn**. Mẫu chỉ gồm bài đã đăng đủ 48 giờ, chưa đo và khớp bộ lọc sản phẩm. Đây là mẫu riêng của Studio. Không dùng trực tiếp báo cáo tổng hợp nhiều ngày từ TikTok.

Giữ nguyên sáu cột định danh đầu tiên. Nhập các cột còn lại như sau.

| Cột | Cách nhập |
|---|---|
| `views` | Tổng lượt xem trong 48 giờ đầu |
| `retention` | Phần trăm lượt xem ít nhất 3 giây, ví dụ `62.5` cho 62,5%. Nếu không có lượt xem thì nhập 0 |
| `clicks` | Lượt bấm vào sản phẩm trong video |
| `orders` | Số đơn quy cho các lượt bấm đó |
| `revenue` | Tổng doanh thu bằng VND, ghi số nguyên hoặc bỏ trống nếu chưa biết |

- Dùng cùng cách quy đơn cho mọi bài. Mẫu giả định số đơn ≤ lượt bấm ≤ lượt xem. Không ghép số đơn từ nguồn khác. Không nhập số âm, dấu phân cách hàng nghìn hoặc ký hiệu tiền.
- Lưu CSV UTF-8, phân cách bằng dấu phẩy. Bỏ trống cả năm ô nếu muốn bỏ qua một bài. Xem trước và xác nhận để lưu. Giới hạn giao diện là 1 MB và 1.000 bài mỗi lần. Nếu có dòng sai, lặp hoặc đã thay đổi, cả lô chưa được ghi.
- **Báo cáo CSV** xuất các bài đã đo kèm hai cột tỷ lệ. Để sửa một bài, chọn **Sửa số liệu**. Mỗi bài chỉ có một bộ kết quả đang dùng. Khi cần đổi sản phẩm, giờ đăng, video, trạng thái hoặc nhóm kịch bản, xóa số liệu cũ rồi đo lại. Xóa một bài khỏi lịch sẽ loại kết quả khỏi báo cáo.

## Cách chọn kịch bản

Studio dùng quy tắc trong [hồ sơ shop](../tiktokshop-omni-studio/config/shop_profile.json) và tính lại khi dữ liệu thay đổi. Gợi ý dùng mẫu câu tiếng Việt theo sản phẩm S01–S10 và góc tiếp cận A–E. Không có mô hình gửi số liệu ra ngoài để huấn luyện.

- Tỷ lệ xem ít nhất 3 giây là trung bình có trọng số theo số lượt xem. Tỷ lệ bấm = tổng lượt bấm / tổng lượt xem. Tỷ lệ chuyển đổi = tổng đơn / tổng lượt bấm. Mẫu số bằng 0 hiển thị **—**. Doanh thu chỉ cộng những bài đã ghi doanh thu.
- Mỗi sản phẩm được so sánh độc lập, theo kịch bản và cách sản xuất. Nhóm có tỷ lệ bấm cao nhất và tối thiểu 100 lượt xem được đánh dấu riêng. Gợi ý thử mới ưu tiên chuyển đổi. Chỉ xét nhóm có ít nhất 20 lượt bấm và 1 đơn.
- Khi xếp hạng nhóm và chọn bài đại diện, Studio giảm ảnh hưởng của mẫu nhỏ bằng công thức `(đơn + 20 × tỷ lệ đơn chung của sản phẩm) / (lượt bấm + 20)`. Tỷ lệ chung ở đây là số từ 0 đến 1. Ưu tiên bài đại diện có đơn và ít nhất 20 lượt bấm nếu có. Bảng vẫn hiển thị tỷ lệ thực tế.
- A/B chỉ so sánh tỷ lệ đơn giữa hai bài khi cả hai đã có số liệu và mỗi bản đạt 20 lượt bấm. Nếu ngang nhau hoặc chưa đủ mẫu, ứng dụng chưa chọn bên tốt hơn. Đây là ngưỡng thực hành ban đầu trong `scripts/analytics48.py`. Chênh lệch quan sát được chưa chứng minh tác động của câu mở đầu. Giữ ổn định giá, ưu đãi, khung giờ và tệp khách khi có thể.

## Dựng A/B trên máy

Chọn video dọc 9:16 dài 15 giây (sai số tối đa 0,25 giây), cùng mã sản phẩm, chưa chèn chữ mở đầu. Nếu video chỉ có trên Drive, tải về hoặc thêm MP4 vào thư viện trước. Kiểm tra đúng bản gốc nếu phải chọn thủ công.

Studio đặt hai câu mở đầu khác nhau trên 90 khung hình đầu tiên. Đoạn hình từ giây 3 đến giây 15 được mã hóa một lần và dùng chung cho cả hai bản. Âm thanh nếu có được lấy từ cùng clip. Đầu ra là hai MP4 H.264 dọc 1080 × 1920, 30 khung hình/giây. Các tệp gốc được giữ nguyên. Dự toán tạo lại A/B cục bộ là 0 credit Flow.

Xem lại cỡ chữ, vùng hiển thị, chuyển động và tính chính xác của chi tiết sản phẩm. Chữ có sẵn trên clip nguồn sẽ vẫn còn. Studio cảnh báo khi clip ít chuyển động hoặc thiếu âm thanh. Khi đăng video AI, hãy kiểm tra nhãn **Nội dung do AI tạo** trên TikTok.

## Dữ liệu riêng và đồng bộ

Các kết quả gắn với bài đăng trong `.flow-dashboard/studio.json`. Video nằm trong `.flow-dashboard/media/`. Sao lưu thư mục dữ liệu khi ứng dụng đã đóng. Dùng cùng phiên bản giai đoạn 3 trên các máy đồng bộ vì phiên bản trước chưa đọc được bản ghi A/B.

Khi xác nhận **Google Drive**, bản dữ liệu quản lý gồm cả số liệu, doanh thu nếu nhập và nội dung thử nghiệm. Tệp MP4 vẫn cần chọn riêng. Bản lịch sử trên Drive có thể lưu số liệu đã xóa tại máy. Chỉ dùng thư mục tin cậy và giữ các báo cáo CSV ở nơi riêng.

## Kiểm thử

```powershell
python -m unittest discover -s tests -v
node --test tests/flow_browser.test.mjs
```

Bộ kiểm thử bao gồm mốc 48 giờ, dữ liệu thiếu, xử lý CSV, bảo vệ lịch đã đo, đồng bộ thử hai thư mục, chọn nhóm theo sản phẩm, phản hồi vòng A/B và so sánh từng khung hình trên clip tổng hợp. Bật `FLOW_TEST_AI=1` để kiểm thử cả GPU khi đã cài Real-ESRGAN.
