# Tạo nhanh · Giai đoạn 4

Trước khi bắt đầu, vào [Ngân sách](DASHBOARD.md#ngân-sách-credit) để đặt hạn mức và rà soát lượt trước. Mỗi lượt chuẩn bị giữ mức credit dự kiến cho đến khi bạn đối soát, kể cả nếu bạn dừng theo dõi. Xác nhận số đã trừ trên Flow sau khi lượt kết thúc. Nếu chỉ cần dựng MP4 đã có, dùng **Hàng đợi → Gắn MP4** để xử lý trực tiếp trên máy.

Chọn [sản phẩm tự tạo](DASHBOARD.md#tạo-sản-phẩm-mới) hoặc kịch bản S05, S09, S10 để xuất video 1080p vào thư viện. Mỗi lượt xử lý một video dọc 360 × 640 dài 10 giây, có thể ghép thêm 5 giây ảnh sản phẩm. Người dùng quyết định việc gửi ảnh, tạo video và tải bản gốc. Không cần kết nối Drive để dùng tính năng này.

## Dùng ngay với MP4 có sẵn

Để dùng ảnh từ máy, mở [Ảnh sản phẩm](DASHBOARD.md#ảnh-sản-phẩm) hoặc bấm **Đổi ảnh** trong **Tạo nhanh**. Lưu bộ ảnh rồi kiểm tra thứ tự trên màn hình trước khi chuẩn bị. Nếu đang theo dõi một lượt, hãy hoàn tất hoặc dừng lượt đó trước khi thay ảnh cho cùng kịch bản.

1. Cài [Flow Studio trên máy](DASHBOARD.md), gồm Python, FFmpeg, FFprobe, NumPy và Pillow. Mở `FlowDashboard.cmd` trên Windows hoặc chạy `python scripts/dashboard.py` trong thư mục này.
2. Chọn **Tạo nhanh**, sản phẩm và một kịch bản A–E. Kiểm tra ảnh, tùy chọn dấu sao và ảnh kết. Bấm **Chuẩn bị và theo dõi Downloads**.
3. Chọn **Chọn MP4 có sẵn** và tải lên từ máy. Dùng đúng tệp gốc của sản phẩm đã chọn. Không cần tiện ích hay credit cho bước này.
4. Xem thời gian từng bước, tải MP4 hoặc mở **Thư viện video**. Kiểm tra chi tiết vải, tay áo, chuyển động, âm thanh và ảnh kết. Khi đăng, nhớ bật nhãn nội dung do AI tạo.

## Cài tiện ích Chrome một lần

1. Trong **Tạo nhanh**, mở **Cài tiện ích Chrome lần đầu**. Tải ZIP và giải nén vào thư mục cố định. Nếu đã lấy kho bằng Git, có thể dùng trực tiếp thư mục [extension](extension).
2. Trong cùng hồ sơ Chrome với Google Flow, mở `chrome://extensions`, bật **Chế độ dành cho nhà phát triển**, chọn **Tải tiện ích đã giải nén** rồi chọn thư mục chứa `manifest.json`. Ghim **Flow Studio · Điền kịch bản**. Cập nhật mã bằng cách tải lại tiện ích tại đây.
3. Mở bảng điều khiển trong hồ sơ Chrome này. Nếu trình duyệt mặc định khác Chrome, sao chép địa chỉ 127.0.0.1 của Studio vào Chrome. Chỉ để một thẻ **Tạo nhanh** trong hồ sơ.

Tiện ích dùng [activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab) và [scripting](https://developer.chrome.com/docs/extensions/reference/api/scripting) để chạy khi bạn bấm vào tiện ích. Quyền truy cập máy cục bộ giới hạn ở `http://127.0.0.1/*`. Tiện ích kiểm tra thẻ Studio, phiên hiện hành, địa chỉ dự án và khung chính. Chỉ gửi prompt cùng các ảnh đã liệt kê vào dự án bạn chọn. Không đọc cookie, mật khẩu hay lịch sử tải xuống. Không gọi API nội bộ của Google.

## Tạo video mới

1. Từ **Kịch bản**, chọn **10s + 5s ảnh thật** với một phiên bản rồi bấm **Tạo nhanh**. Cũng có thể mở từ thanh bên. Chọn **Chuẩn bị và theo dõi Downloads** và giữ nguyên thẻ này.
2. Bấm **Mở Google Flow**, kiểm tra đúng tài khoản và tạo dự án trống. Tắt Tác nhân Flow. Dùng giao diện tiếng Việt nếu tiện ích không tìm thấy điều khiển.
3. Bấm tiện ích. Xem lại sản phẩm và các tên ảnh. **Gửi ảnh và điền prompt** sẽ kiểm tra ô nhập, đặt Video, Thành phần, 9:16, Omni 1.2 Flash, 360p, 10 giây và x1, rồi gắn ảnh theo thứ tự và điền prompt. Nếu chưa chọn đúng mô hình, hãy chọn Omni 1.2 Flash. Khi không đọc được giá hoặc giá trên 10 credit, tiện ích dừng.
4. Đối chiếu ảnh, prompt và giá trực tiếp trên Flow. Nếu đồng ý, **tự bấm Bắt đầu tạo một lần**. Sau khi có kết quả, tải **360p · Kích thước gốc**. Nếu mất kết nối, kiểm tra kết quả trên Flow trước khi định tạo lại. Tiện ích không tự trừ credit, không tự thử lại hoặc mua thêm.
5. Trở lại Studio. Bấm **Dùng tệp này** với đúng MP4. Nếu chọn tự nhận trước đó, tệp hợp lệ duy nhất sẽ tự chuyển sang hậu kỳ. Không cần mở cửa sổ hậu kỳ riêng.

## Cách theo dõi và giới hạn

- Mặc định theo dõi thư mục Downloads của người dùng. Nếu Chrome lưu nơi khác, mở bằng `python scripts/dashboard.py --downloads "D:\Video Flow"`. Có thể tạo thư mục riêng trước để hạn chế nhầm tệp.
- Trong 30 phút, Studio so sánh tên của các MP4 mới với danh sách ban đầu, đợi ít nhất 3 giây ổn định và bỏ qua liên kết, tệp dở, tệp cũ hoặc lớn hơn 500 MB. Lựa chọn tự nhận mặc định tắt. Khi bật, tên phải có dạng `Ten_video_1234abcd.mp4` với 8 ký tự hex, hoặc đúng tên riêng do Studio gợi ý. Đây là cách nhận biết theo tên, không xác minh được nguồn tải. Tải một video mỗi lần. Nếu nhiều tệp mới xuất hiện, Studio yêu cầu chọn.
- Tệp đã tải trước khi theo dõi, tên khác hoặc lưu ngoài thư mục vẫn dùng được bằng **Chọn MP4 có sẵn**. Lượt chờ được giữ trong bộ nhớ đến khi hết hạn, dừng hoặc đóng máy chủ. Bản xuất đã lưu nằm trong thư viện. Giữ máy chủ chạy cho đến khi hoàn tất.
- Khi nhận diện được dấu sao trắng cố định trên nền đủ tối đúng vị trí của mẫu 360p, Studio ước lượng độ trong suốt qua các khung hình, chỉ sửa phần hình sao. Nếu thiếu bằng chứng, dấu di chuyển, clip có tốc độ khung hình biến đổi hoặc nền quá sáng, góc ảnh được giữ nguyên và có cảnh báo. Có thể dùng [Hậu kỳ AI](FLOW_STUDIO.md) để duyệt riêng. Quy trình không xử lý SynthID.
- Studio dùng FFmpeg ở chế độ giữ vân vải và xuất 1080 × 1920. Việc phóng lớn không khôi phục chi tiết chưa có ở bản gốc. Thư viện giữ bản gốc riêng và khử trùng lặp theo nội dung. Khi bật ghép ảnh, bản 15 giây có 450 khung ở 30 fps. Kiểm tra cảnh tĩnh trước khi đăng.
- Thời gian **Chờ mở Flow** và **Chờ tệp** bao gồm thao tác của người dùng. Không suy ra chi phí thực tế từ thời gian hoặc báo giá. Dữ liệu phiên và danh sách Downloads không được đồng bộ Drive. Các video đã lưu có thể được đồng bộ theo thiết lập Drive hiện hành.
- Nếu Flow đổi giao diện, không nhận sự kiện dán ảnh hoặc thiếu xác nhận tệp, tiện ích sẽ dừng. Kiểm tra ô nhập, tiếp tục thủ công bằng **Gói ZIP thủ công** hoặc chuẩn bị lại trong dự án trống. Không tải trùng ảnh và không tạo lại video đã có.

## Kiểm thử ngoại tuyến

Chạy trong thư mục `tiktokshop-flow-pipeline`.

```sh
python -m unittest discover -s tests -v
node --test tests/flow_browser.test.mjs
node tests/quick_browser.cjs
```

Bài cuối cần Playwright và Chromium. Nó dùng máy chủ Studio tạm, chặn kết nối ngoài và mô phỏng trang Flow. Đặt `CHROME_BIN` nếu cần chỉ định trình duyệt, `TEST_MV3=1` để kiểm tra service worker với Chromium hỗ trợ tải tiện ích trong hồ sơ tạm, `QUICK_TEST_MP4` để thử hậu kỳ bằng MP4 cục bộ 360p 10 giây. Kiểm thử mô phỏng không xác nhận được mọi phiên bản giao diện Google Flow. Khi thử trên tài khoản thật, kiểm tra đủ ảnh và cấu hình, dừng trước nút tạo trừ khi có ngân sách được cấp cho lần đó.
