# Flow Studio · Bảng điều khiển

**[Bản nâng cấp giai đoạn 3](ANALYTICS_48H.md)** bổ sung mục **Hiệu quả 48 giờ** trong cùng ứng dụng. Khi đồng bộ, dữ liệu quản lý gồm cả kết quả bán hàng và thử nghiệm A/B. Dùng bản mới trên tất cả máy tham gia đồng bộ.

Một bảng điều khiển tiếng Việt để soạn kịch bản, so sánh credit, ghép ảnh sản phẩm, quản lý video, theo dõi lịch đăng và đồng bộ dữ liệu. Ứng dụng chạy tại 127.0.0.1 trên máy của bạn. Không tự bấm Tạo trên Google Flow, không đọc số dư Google và không đăng bài lên TikTok.

## Mở trên Windows

Trong thư mục `tiktokshop-flow-pipeline`, dùng Python 3.11 trở lên có Tk, FFmpeg và FFprobe trong PATH. Chạy một lần trong PowerShell.

```powershell
python -m pip install -r requirements-dashboard.txt
python scripts/dashboard.py --check
```

Bấm đúp `FlowDashboard.cmd` hoặc chạy `python scripts/dashboard.py`. Giữ cửa sổ lệnh khi làm việc. Nhấn Ctrl+C để dừng. Nếu không muốn tự mở trình duyệt, thêm `--no-open` rồi mở địa chỉ được in ra. Dùng `--data "D:\FlowData"` để chọn nơi lưu riêng. Chỉ chạy một phiên cho mỗi thư mục dữ liệu.

Nếu chỉ dùng thư mục Drive có sẵn, bạn có thể cài `python -m pip install -r requirements-studio.txt "Pillow>=10,<14"`. Nút **Hậu kỳ AI** mở [trình xử lý hàng loạt](FLOW_STUDIO.md) với cấu hình GPU của giai đoạn 1. Tính năng ghép ảnh chạy bằng FFmpeg và Pillow, không cần GPU.

## Bộ đăng TikTok

Lần đầu sử dụng, xem [storyboard S05-A và các bước thực hiện](STORYBOARD_S05.md).

Giai đoạn 10 giúp bạn chuẩn bị bài đăng ngay trên máy. Mở **Bộ đăng TikTok** trên thanh bên, bấm `FlowDashboard.cmd --post-kit` hoặc chạy `python scripts/dashboard.py --post-kit`. Nếu bạn đã dùng giai đoạn 9, có thể dùng lại thư mục dữ liệu và các công cụ đã cài. Bước này dùng **0 credit Google Flow**.

### Từ duyệt video đến tải ZIP

1. Chọn một MP4 trên máy trong **Thư viện video**. Nếu chưa có video đã duyệt, mở [Kiểm tra AI](#kiểm-tra-ai), chọn đúng kịch bản A–E, quét và xem toàn bộ video. Bấm **Duyệt video** rồi **Chuẩn bị đăng**.
2. **Chọn ảnh bìa** trên dải khung hình hoặc kéo thanh trượt tới thời điểm mong muốn. Studio gợi ý một mốc trong phần đã quét, ưu tiên tránh đoạn có cảnh báo. Ảnh JPG lấy trực tiếp từ MP4, giữ nguyên kích thước và cả phụ đề đã có ở khung đó. Nếu muốn ảnh không chữ, chọn lúc phụ đề chưa xuất hiện.
3. **Soạn caption** bằng gợi ý theo kịch bản, bản ngắn hoặc câu hỏi tương tác. Các mẫu dùng tên sản phẩm và lời hiện hành của kịch bản. Nếu chưa có kịch bản, Studio dùng mẫu chung. Hãy đối chiếu lời với video thực tế, nhất là khi đã sửa kịch bản sau lúc dựng. Bạn có thể chỉnh lại từng chữ.
4. **Chỉnh hashtag** theo nhu cầu. Dùng khoảng trắng để phân tách. Studio thêm dấu `#` nếu thiếu và bỏ thẻ trùng. **Sao chép caption và hashtag** đưa cả hai phần vào bộ nhớ tạm. Bộ kiểm tra từ ngữ của dự án chạy khi sao chép, lưu và xuất. Nếu có cảnh báo, chỉnh nội dung rồi thử lại. Giới hạn trong trình soạn là 1.200 ký tự cho caption và 12 thẻ, tối đa 48 ký tự mỗi thẻ.
5. **Gắn lịch đăng** bằng cách chọn lịch chờ của đúng video và kịch bản, hoặc bấm **Tạo lịch**. Kiểm tra ngày, giờ Việt Nam và phương án sản xuất, chọn **Đã lên lịch** rồi lưu. Bạn cũng có thể mở **Bộ đăng** từ một mục trong **Lịch đăng**. Nếu để **Chưa gắn lịch**, ZIP chưa có tệp ICS.
6. **Lưu bản nháp** để quay lại sau hoặc bấm **Tải bộ đăng ZIP** để lưu và tải ngay. Giải nén rồi tự đăng lên TikTok. Gắn đúng sản phẩm và bật **Nội dung do AI tạo** khi đăng video AI. Cập nhật trạng thái **Đã đăng** và liên kết trong lịch để theo dõi kết quả sau 48 giờ.

### Các tệp trong bộ đăng

| Tệp ví dụ | Nội dung |
| --- | --- |
| `S05-A.mp4` | Bản video đã duyệt, giữ nguyên từng byte và âm thanh. |
| `anh-bia.jpg` | Khung hình vừa chọn từ video. |
| `caption.txt` | Caption và dòng hashtag đã chuẩn hóa, có thể sao chép cùng lúc. |
| `lich-dang.ics` | Một lịch hẹn đã chọn, chuyển từ giờ Việt Nam sang UTC. Mở tệp trong ứng dụng lịch để thêm lời nhắc. |
| `huong-dan.txt` | Mốc ảnh bìa và các bước cần kiểm tra trước, sau khi đăng. |

Mỗi video có một bản nháp ở thư mục `post-kits` trong thư mục dữ liệu Studio. Bản nháp nằm trên máy, tách khỏi đồng bộ Drive. Lịch đã lưu vẫn dùng cơ chế đồng bộ lịch hiện có. ZIP không chứa ghi chú duyệt, ghi chú lịch, số liệu credit, đường dẫn máy hoặc ảnh nguồn.

Nếu đổi ảnh, sửa lịch, thu hồi duyệt hoặc mở cùng bản ở hai cửa sổ, Studio kiểm tra lại phiên bản trước khi giao tệp. Khi có thay đổi, hãy mở lại bộ đăng, kiểm tra nội dung và chọn lại lịch nếu cần. Các tệp ZIP đã tải về trước đó vẫn nằm trên máy. Việc tạo lịch và tải ZIP không tự đăng bài hay gửi tệp tới TikTok.

### Kiểm thử bộ đăng

Các bài thử dùng thư mục tạm và lịch giả lập. Bài Chrome cần Node.js, Playwright, Chrome, FFmpeg và một MP4 S05-A 1080 × 1920 dài 15 giây, có 5 giây ảnh kết. Không cần đăng nhập TikTok hoặc mở Google Flow.

```powershell
python -m unittest discover -s tests -p test_post_kit.py -v
$env:TEST_QUALITY_MP4 = 'D:\Video\S05-A-15s.mp4'
$env:CHROME_BIN = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
node tests/post_kit_browser.cjs
```

## Kiểm tra AI

**Giai đoạn 9** giúp bạn xem lại những đoạn đáng chú ý trước khi lên lịch đăng. Mỗi lần quét dùng **0 credit Google Flow**. Studio đọc tệp trên máy và giữ nguyên video gốc.

### Quét và duyệt một video

1. Sau khi cài [bảng điều khiển](#mở-trên-windows), chạy `SetupVideoQuality.cmd` một lần để cài CLIP và YuNet. Bước cài cần mạng và dùng lại các tệp CLIP đã có nếu đúng phiên bản. Nếu thiếu mô hình, phần tương ứng sẽ ghi **Chưa đủ dữ liệu**. Bạn vẫn có thể kiểm tra chuyển động, độ nét, độ sáng và âm thanh.
2. Mở `FlowDashboard.cmd --quality` hoặc bấm **Kiểm tra AI** trong **Thư viện video**, kết quả **Tạo nhanh**, chi tiết **Hàng đợi** hoặc sau khi lồng tiếng. Với tệp bên ngoài, chọn **Thêm MP4**, chọn đúng mã sản phẩm và đặt tên. Dùng MP4 dọc 9:16 đã có trên máy, tối đa 500 MB, dài 1–120 giây, tối đa 4096 px mỗi chiều và 120 hình/giây.
3. Chọn kịch bản A–E, bấm vào ảnh thu nhỏ để kiểm tra đúng bộ ảnh. Studio lấy cả ảnh đã thay cho kịch bản đó và loại ảnh người mẫu chung `MODEL_` khỏi phép so sản phẩm. Khi bản 15 giây có 10 giây chuyển động và 5 giây ảnh kết, bật **Bỏ qua 5 giây ảnh kết**. Studio tự đánh dấu cho bản mới do Studio ghép. Với 15 giây chuyển động liên tục, để trống ô này.
4. Bấm **Quét video**. Chọn một cảnh báo hoặc một hình trên dải thời gian để tua đến đó. Chọn tốc độ **0,5×** hoặc **0,25×**, rồi bấm phát. Xem cả video, kể cả đoạn ảnh kết đã bỏ qua, và nghe lại âm thanh.
5. Nhập ghi chú rồi bấm **Duyệt video** hoặc **Cần sửa**. Sau khi duyệt, bấm **Lên lịch** để mở biểu mẫu. Lịch hiển thị trạng thái duyệt và cảnh báo khi chưa có báo cáo khớp. Việc duyệt và lưu lịch không tự đăng TikTok. Khi đăng, nhớ bật **Nội dung do AI tạo**.

Mỗi video có một báo cáo hiện hành. Thay bộ ảnh, kịch bản hoặc lựa chọn ảnh kết sẽ ẩn quyết định cũ nếu dữ liệu không khớp. **Quét lại** thay thế báo cáo và ghi chú cũ sau khi bạn xác nhận. Để sửa ghi chú, chỉnh nội dung rồi bấm lại nút quyết định. Báo cáo, ảnh xem trước, ghi chú và tuỳ chọn tự quét nằm trong thư mục `quality` bên trong thư mục dữ liệu Studio. Chúng không được đồng bộ lên Drive.

### Khi xuất nhiều video

**Tự quét bản 15 giây sau khi xuất** mặc định tắt. Khi bật, Studio lần lượt quét các bản mới do Tạo nhanh, Hàng đợi, Ghép ảnh kết hoặc Giọng và phụ đề xuất ra. Tệp nhập sẵn, bản gốc 360p và bản 10 giây vẫn quét thủ công được. Bản trùng nội dung đã có báo cáo sẽ giữ kết quả cũ. Tạm dừng sản xuất ở mục **Ngân sách** cho phép quét xong tệp đang chạy và giữ các lượt chờ tới khi tiếp tục. Giữ cửa sổ lệnh mở tới khi hoàn tất. Nếu đóng giữa chừng, hãy mở lại video trong thư viện và quét các bản còn thiếu.

### Cách đọc kết quả

| Mục | Dấu hiệu cần xem lại |
| --- | --- |
| Đúng sản phẩm | CLIP so độ tương đồng giữa ảnh gốc và tối đa 10 mẫu video. Điểm là độ tương đồng, không phải xác suất xác nhận đúng mã hàng. |
| Màu sản phẩm | So màu chủ đạo ở giữa hình với các màu trên ảnh gốc. Ánh đèn, phông nền và nhiều sản phẩm cùng khung có thể ảnh hưởng kết quả. |
| Khuôn mặt | YuNet tìm năm điểm ở mắt, mũi và miệng. Studio tìm tỷ lệ bất thường hoặc thay đổi đột ngột. Không xác định danh tính. Góc nghiêng, che khuất hoặc mặt nhỏ có thể làm thiếu dữ liệu. |
| Chuyển động | Đánh dấu hình gần như tĩnh kéo dài, các khung hình nhảy rồi trở lại và thay đổi dồn dập. Chuyển cảnh có chủ ý có thể bị đánh dấu. |
| Chất lượng hình | Tìm hình quá tối, quá sáng hoặc thiếu chi tiết. |
| Định dạng và âm thanh | Hiện độ phân giải, tốc độ khung hình và kiểm tra có rãnh âm thanh. Người duyệt tự kiểm tra lời, âm lượng và đồng bộ. |

Studio lấy tối đa 8 mẫu/giây và 240 khung hình, giảm độ phân giải để kiểm tra trên CPU. Lỗi thoáng qua giữa các mẫu có thể bị bỏ sót. **Chưa thấy lỗi** chỉ áp dụng cho mẫu đã đo. **Chưa đủ dữ liệu** nhắc bạn xem bằng mắt. **Không áp dụng** ở mục khuôn mặt có nghĩa là không có ảnh người mẫu chung và không đo được khuôn mặt nào. Báo cáo này không thay thế bước kiểm tra nội dung, bản quyền hoặc chính sách đăng bài.

Chương trình cài đặt kiểm tra SHA-256 của mô hình trước khi sử dụng. Tham khảo [CLIP ViT-B/32 ONNX](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6b7c523703ae26e39be4b03774966f8571c7f523), [YuNet trong OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet) và [cách OpenCV trả về các điểm trên mặt](https://docs.opencv.org/4.x/d0/dd4/tutorial_dnn_face.html).

### Kiểm thử cục bộ

Lệnh đầu dùng dữ liệu giả lập. Để kiểm tra cả hai mô hình và thao tác trên Chrome, đặt `TEST_QUALITY_MP4` trỏ đến bản S05-A áo đen có 10 giây chuyển động, 5 giây ảnh kết và âm thanh. Bài này đối chiếu thêm với bộ ảnh S10 để thử phát hiện sai sản phẩm. Kết quả phụ thuộc video cụ thể. Bài trình duyệt cần Node.js, Playwright và Chrome, dùng thư mục tạm và chặn kết nối ngoài máy.

```powershell
python -m unittest discover -s tests -p test_video_quality.py -v
$env:TEST_QUALITY_MP4 = 'D:\Video\S05-A-15s.mp4'
$env:CHROME_BIN = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
python -m unittest discover -s tests -p test_video_quality.py -v
node tests/quality_browser.cjs
```

## Ngân sách credit

Chọn **Ngân sách** hoặc chạy `FlowDashboard.cmd --budget`. Hạn mức áp dụng cho các lượt **Tạo nhanh** mở trực tiếp hoặc từ **Hàng đợi** của cùng thư mục dữ liệu. Studio không đọc số dư Google, không bấm **Tạo** và không kiểm soát các thao tác trực tiếp trên Google Flow, công cụ dòng lệnh hay máy khác.

### Đặt trần và theo dõi

1. Bấm **Đặt hạn mức**. Nhập trần theo ngày, tháng hoặc cả hai. Mặc định cả hai để trống. Số 0 chặn lượt Flow mới và vẫn cho phép hậu kỳ MP4 có sẵn. Ngày bắt đầu lúc 0 giờ Việt Nam, tháng tính theo lịch dương.
2. Chọn **Ghi chi ngoài Studio** nếu đã dùng credit trong kỳ qua kênh khác. Nhập đúng ngày bị trừ. Dữ liệu chi phí của Lịch đăng được thống kê riêng để tránh cộng hai lần.
3. Khi bạn chuẩn bị một lượt, Studio tạm giữ mức dự kiến cho lượt đó. Việc chỉ xếp kịch bản vào hàng đợi chưa giữ credit. Thanh xanh thể hiện số đã ghi, phần vàng là số đang tạm giữ. Studio cảnh báo khi tổng đạt 80% một trong hai trần và chặn lượt mới nếu không đủ hạn mức. Giá tiện ích đọc được trên Flow chỉ là báo giá.
4. Sau khi lượt kết thúc hoặc bạn dừng theo dõi, chọn **Đối soát credit**. Kiểm tra giao dịch thực tế trên Google Flow rồi nhập số đã bị trừ. Chọn **Không bị trừ · 0 credit** nếu chắc chắn lượt chưa phát sinh chi phí. Dùng **Sửa** để điều chỉnh nếu ghi nhầm. Vẫn có thể ghi chi phí thực tế cao hơn trần.
5. Các lượt đang chờ đối soát tiếp tục giữ hạn mức khi sang ngày hoặc tháng mới. Khi đối soát, khoản giữ được thay bằng chi phí của ngày bạn chọn. Chi phí bình quân tính trên toàn bộ lượt Flow đã có thành phẩm và đã đối soát. Các bản gốc, nâng độ phân giải, ảnh kết và lồng tiếng của cùng lượt chỉ được tính một lần. Chi ngoài Studio và lượt chỉ hậu kỳ MP4 không tham gia chỉ số này.

Ví dụ, nếu trần ngày là 30 credit và bạn đã ghi 12, một lượt dự kiến 10 sẽ để lại 8 credit có thể dùng. Nếu Flow trừ 7 và bạn ghi nhận 7, phần còn lại trong ngày tăng lên 11. Kiểm tra riêng trần tháng trước khi tạo thêm.

### Tránh tạo trùng, tạm dừng và phục hồi

- Studio so sánh mã hàng, chữ cái kịch bản, cấu hình Flow, prompt và nội dung ảnh theo thứ tự. Thay giọng đọc, phụ đề hoặc ảnh kết trong hậu kỳ không tạo ra một yêu cầu Flow mới. Nếu có lượt trùng đang chờ, phải đối soát trước. Nếu đã có video hoặc ghi chi phí, Studio yêu cầu xác nhận thêm trước khi chuẩn bị lại. Với video cũ thiếu dữ liệu ảnh và prompt, Studio chỉ có thể cảnh báo qua mã hàng và kịch bản nhận diện được trong thư viện.
- **Tạm dừng sản xuất** dừng theo dõi Downloads và chặn lượt mới, hậu kỳ hàng loạt, xuất giọng và dựng A/B trong bảng điều khiển. Video đang dựng được hoàn tất. Lệnh đã gửi cho Google Flow có thể vẫn chạy và phát sinh chi phí. Trạng thái tạm dừng được giữ khi khởi động lại. Chọn **Tiếp tục sản xuất** rồi chủ động mở lượt tiếp theo.
- Khi lỗi đọc ghi hoặc mã hoá tạm thời, Studio thử lại một lần trên máy. Khi mở lại sau gián đoạn, Hàng đợi có thể phục hồi bước đang dựng từ bản sao MP4 đã gắn hoặc bản 1080p đã lưu. Nếu đang tạm dừng, tệp sẽ chờ bạn cho chạy. Khi ảnh, kịch bản hay MP4 không khớp, hãy kiểm tra ở **Chi tiết**. Lượt chờ Google Flow không được gửi lại tự động.
- Sổ `.flow-dashboard/credits.json` nằm trên máy, không đồng bộ Drive. Giữ cùng thư mục dữ liệu khi nâng cấp và chỉ mở một máy chủ Studio cho thư mục đó. Xoá lượt trong hàng đợi vẫn giữ lịch sử credit.

Các bài kiểm thử dùng thư mục tạm. Bài Chrome cần Node.js, Playwright, Chrome và một video mẫu 360 × 640 dài 10 giây. Các giá trị credit trong bài thử là dữ liệu mô phỏng.

```powershell
python -m unittest discover -s tests -p test_credit_control.py -v
$env:QUICK_TEST_MP4 = 'D:\Video\S05-A.mp4'
node tests/budget_browser.cjs
```

## Hàng đợi sản xuất

Mở **Hàng đợi** trên thanh bên hoặc chạy `FlowDashboard.cmd --queue`. Từ mục **Kịch bản** với cách làm **10s + 5s ảnh thật**, bấm **Xếp hàng** để chọn sẵn mã hàng và bản đang xem.

### Chuẩn bị nhiều sản phẩm

1. Chọn mã đã có hoặc bấm **Nhập thư mục** trong Chrome. Chọn thư mục cha có cấu trúc như bên dưới. Studio chỉ đọc ảnh nằm ngay trong mỗi thư mục con. Tên thư mục con là tên sản phẩm, ảnh đầu tiên theo thứ tự tên làm ảnh chính. Dùng 1–6 ảnh JPG, PNG hoặc WebP khác nhau, tối đa 12 MB mỗi ảnh.
2. Kiểm tra danh sách trước khi bấm **Tạo sản phẩm và kịch bản**. Studio lưu từng sản phẩm hợp lệ, cấp mã P và viết 5 bản A–E. Mục trùng tên được bỏ qua. Nếu một sản phẩm gặp lỗi, các sản phẩm đã nhập thành công vẫn còn trong danh mục.
3. Chọn các chữ cái cần xếp hàng. Tuỳ chọn giọng đọc sẽ chèn cả phụ đề, dùng tốc độ thường và giữ 12% tiếng nền. Bản D luôn giữ ASMR. Để duyệt giọng trước hoặc tự chỉnh âm lượng, chọn **Giữ âm thanh gốc** rồi dùng [Giọng và phụ đề](#giọng-và-phụ-đề) riêng sau.
4. Xem dự toán rồi bấm **Thêm vào hàng đợi**. Với giá mẫu 10 credit mỗi video, 10 sản phẩm × 5 kịch bản là 50 lượt, ước tính 500 credit nếu phải tạo mới tất cả. Studio chỉ cộng các lượt chưa nhận MP4, kể cả lượt đang chờ hoặc cần kiểm tra. Con số này không phản ánh số dư hoặc số đã trừ. Lập kế hoạch và hậu kỳ cục bộ dùng 0 credit Flow.

```text
Bo_san_pham/
  Áo khoác đen/
    01-chinh-dien.png
    02-dang-mac.jpg
  Túi đeo vai nâu/
    01-chinh-dien.webp
```

### Khi cần tạo video

Bấm **Chuẩn bị** để mở đúng một lượt trong [Tạo nhanh](QUICK_FLOW.md). Giữ một thẻ Tạo nhanh mở trong cùng hồ sơ Chrome với Google Flow. Kiểm tra ảnh, prompt, giá thực tế, 9:16, 360p, 10 giây và x1 trước khi tự bấm **Tạo**. Tải MP4 gốc. Mặc định bạn chọn tệp. Nếu bật tự nhận ở **Tuỳ chọn khi nhận video**, tránh tải các video khác cùng lúc. Studio hậu kỳ trên máy, lưu vào thư viện và cập nhật hàng đợi. Bấm **Về hàng đợi** để chuẩn bị lượt tiếp theo.

### Khi đã có MP4

- Bấm **Gắn MP4** ở đúng dòng, hoặc đặt tên theo mã như `S05-A.mp4`, `P001-B.mp4`, rồi bấm **Gắn nhiều MP4**. Kiểm tra từng cặp tên và kịch bản. Chỉ dùng video bạn có quyền chỉnh sửa. Studio lưu bản sao tạm trên máy, giới hạn 500 MB mỗi tệp.
- Bấm **Hậu kỳ** để xử lý tuần tự các tệp đang chờ. Chỉ dùng MP4 gốc 360 × 640, dài 10 giây. Mỗi lượt lưu bản gốc, bản 1080p dài 10 giây và bản 15 giây có ảnh kết. Tải bản cuối ở từng dòng hoặc mở **Chi tiết** để xem cảnh báo và các phiên bản. Xem lại video và bật **Nội dung do AI tạo** khi đăng TikTok.
- **Dừng sau video này** cho phép lượt đang chạy hoàn tất. Tệp lỗi được giữ lại để sửa hoặc gỡ. Nếu lồng tiếng lỗi, sửa lời nếu cần, chọn **Chi tiết → Thử lại từ bản 1080p** rồi bấm **Hậu kỳ**. Các lượt còn lại vẫn tiếp tục.

### Lưu tiến độ

Hàng đợi và bản sao MP4 chờ được lưu riêng trong thư mục dữ liệu cục bộ, mặc định là `.flow-dashboard/queue.json` và `queue-*.mp4`. Những tệp này không tham gia đồng bộ Drive. Video đã lưu trong thư viện vẫn theo cài đặt đồng bộ hiện có. Chỉ dùng một máy chủ Studio cho cùng thư mục dữ liệu. Giữ máy chủ chạy đến khi hậu kỳ hoàn tất.

Trong **Chi tiết**, chọn **Ưu tiên** để đưa một lượt lên đầu. Mỗi cặp mã và kịch bản chỉ xuất hiện một lần, kể cả khi hoàn tất. Để làm lại, xoá lượt cũ khỏi hàng đợi rồi thêm lại. Thao tác này giữ nguyên video trong thư viện và tệp gốc của bạn.

Sau khi máy chủ bị ngắt, lượt chưa nhận MP4 sẽ hiện **Cần kiểm tra**. Việc dừng theo dõi không huỷ lệnh trên Google Flow. Hãy xem kết quả và Downloads trước, ưu tiên gắn lại MP4 đã có. Nếu đổi bộ ảnh hoặc lời, xem lại kịch bản rồi bấm **Cập nhật lượt**. Đối soát credit đã dùng ở **Ngân sách**. Studio không tự gửi lại yêu cầu tạo.

### Kiểm thử hàng đợi

Chạy từ thư mục `tiktokshop-flow-pipeline`. Bài Chrome cần Node.js, Playwright, Chrome và một MP4 mẫu trên máy. Đặt `FLOW_TEST_VOICE=1` nếu đã cài bộ giọng và muốn kiểm thử cả lồng tiếng. Các bài dùng kho dữ liệu tạm.

```powershell
python -m unittest discover -s tests -p test_production_queue.py -v
$env:QUICK_TEST_MP4 = 'D:\Video\S05-A.mp4'
node tests/queue_browser.cjs
```

## Giọng và phụ đề

### Cài đặt một lần

Mở `SetupVoiceVI.cmd` trên Windows x64 với Python 3.11 trở lên, FFmpeg và FFprobe. Bộ cài tải thư viện trong `requirements-voice.txt`, mô hình ONNX khoảng 77 MB và cấu hình tương ứng. Studio kiểm tra SHA-256 trước khi dùng. Sau đó chạy `FlowDashboard.cmd --voice`. Việc đọc lời và ghép MP4 chạy trên máy, không gửi văn bản lên dịch vụ đọc giọng, không dùng credit Flow. Nếu thiếu bộ giọng, các mục khác vẫn dùng được.

### Dựng một video

1. Mở **Kịch bản**, kiểm tra lời của A, B, C hoặc E. Khi sửa, chọn **Lưu và áp dụng** trước khi bấm **Lồng tiếng**. Bản D giữ ASMR, Studio không đọc ghi chú dựng. Bạn cũng có thể đi từ **Tạo nhanh** sau khi có kết quả hoặc từ **Thư viện video**.
2. Trong **Giọng và phụ đề**, chọn một trong năm giọng Bắc hoặc Nam và tốc độ. Bấm **Nghe thử** để nghe cả ba cảnh. Studio chỉ dùng bản đang áp dụng. Nên nghe lại cách đọc tên riêng, số và từ mượn. Đổi cách viết trong **Kịch bản** nếu cần. Có thể tải riêng lời đọc WAV và phụ đề SRT trước khi có video.
3. Chọn MP4 gốc cùng mã hàng hoặc **Thêm MP4** vào thư viện. Dùng video dọc 9:16 dài 10 hoặc 15 giây, tối đa 500 MB. Với clip 10 giây, Studio ghép 5 giây ảnh kết từ bộ tham chiếu hiện tại. Với clip 15 giây, Studio giữ cả ba cảnh. Kiểm tra đúng hình và chữ cái kịch bản khi chọn tệp thủ công.
4. Chọn mức **Âm thanh gốc** từ 0 đến 50%. Chọn tắt nếu clip đã có người nói. Bật **In phụ đề vào video** nếu muốn chữ luôn hiện khi phát. Khi tắt, vẫn có thể tải SRT. Bấm **Xuất MP4** để dùng bản thu đã nghe hoặc tạo bản thu nếu chưa nghe thử.
5. Xem lại video, tải MP4 hoặc **Lên lịch**. Studio lưu bản 1080 × 1920, 30 hình/giây, âm thanh AAC vào thư viện và giữ nguyên tệp gốc. Khi đăng lên TikTok, bật **Nội dung do AI tạo**.

### Cách căn lời và lưu tệp

Studio chia câu theo cụm, đo số mẫu âm thanh thực tế rồi đặt mốc SRT trong các cảnh 0–4, 4–10 và 10–15 giây. Đây là phụ đề theo cụm, không tô sáng từng từ. Nếu lời dài hơn cảnh một chút, Studio tăng tốc trong giới hạn cho phép. Nếu vẫn quá dài, hệ thống báo cảnh cần rút ngắn. Bản nghe thử được lưu tại `.flow-dashboard/voice/` theo mặc định. Khi thay giọng, tốc độ, lời hoặc ảnh, Studio kiểm tra lại bản thu để tránh dùng nhầm. WAV và SRT nằm trên máy tạo chúng. MP4 đi theo thiết lập đồng bộ thư viện hiện có.

Mô hình [Cake by VPBank, Piper tiếng Việt 5 giọng](https://huggingface.co/CakeByVPBank/piper-pgl-v4-vi_VN-version39_epoch39) được tải riêng. Nguồn triển khai gồm [Piper TTS của Michael Hansen](https://github.com/rhasspy/piper), [piper-voices](https://huggingface.co/rhasspy/piper-voices) và [OHF-Voice Piper](https://github.com/OHF-Voice/piper1-gpl). Công cụ dòng lệnh `generate_voiceover.py` dùng Edge TTS trước đây vẫn hoạt động riêng.

### Kiểm thử

Trong thư mục `tiktokshop-flow-pipeline`, dùng PowerShell với bộ giọng đã cài. Bài Chrome cần thêm Node.js, Playwright, Chrome và một tệp 10 giây có sẵn. Chỉ định tệp trên máy của bạn.

```powershell
$env:FLOW_TEST_VOICE = '1'
python -m unittest discover -s tests -p test_narration.py -v
$env:TEST_VOICE_MP4 = 'D:\Video\S05-A-10s.mp4'
node tests/voice_browser.cjs
```

## Viết lời bán hàng

Trong **Kịch bản**, chọn sản phẩm và một bản A–E hoặc cả năm bản. Cũng có thể mở thẳng bằng `FlowDashboard.cmd --writer`. Dùng được cho S05, S09, S10 và các mã P tạo từ ảnh của bạn.

1. Bấm **Viết lời bán hàng** ở bản muốn chỉnh. Chọn một câu mở đầu có sẵn hoặc sửa ngay trong ô. Với D, **Ghi chú ASMR** chỉ lưu hướng dẫn dựng, trường lời đọc luôn để trống.
2. Để thử AI, chạy `SetupScriptwriter.cmd` một lần trên Windows x64 với Python 3.11 trở lên. Bộ cài tải [Qwen3-1.7B Q4_K_M](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF) và [llama.cpp b8500](https://github.com/ggml-org/llama.cpp/releases/tag/b8500), khoảng 1,16 GB, kiểm tra SHA-256 và đặt trong `tools/scriptwriter/`. Đóng rồi mở lại trình viết lời. Nếu chưa cài, các câu gợi ý, chỉnh tay và xuất TXT vẫn hoạt động.
3. Chọn **Gần gũi**, **Gợi tò mò** hoặc **Ngắn gọn**, sau đó bấm **AI viết bản mới**. Studio dùng tên, hai cảnh gốc và các gợi ý ảnh đang bật để viết tại máy. AI viết câu mở đầu và phần giới thiệu. Lời mời xem giỏ hàng dùng mẫu theo giọng viết. Không cần khóa API hay credit Flow. Kiểm tra màu, đặc điểm và câu chữ rồi chọn **Dùng bản này** hoặc **Bỏ qua**.
4. Đọc thử theo mốc 0–4, 4–10 và 10–15 giây. Giới hạn từng ô là 14, 21 và 17 tiếng, ước tính bằng cách đếm nhóm ký tự cách nhau bằng khoảng trắng. Nếu câu quá dài, lặp từ hoặc thêm một số thuộc tính chưa có trong dữ liệu, Studio dùng lại câu có sẵn và ghi rõ cảnh đó. Bộ lọc không phát hiện được mọi sai sót. Tránh ghi giá cố định, liên kết ngoài và công dụng chưa xác minh.
5. **Lưu và áp dụng** cập nhật đúng mã hàng và chữ cái đang mở ở cả bốn cách thực hiện. Muốn bỏ thay đổi, bấm **Khôi phục bản gốc** rồi **Lưu và áp dụng**. Khi đổi ảnh hoặc thiết lập phân tích, Studio bỏ qua bản chỉnh không còn khớp và hiện cảnh báo.
6. Bấm **Lời Việt TXT** để tải lời và mốc dựng của lựa chọn hiện tại. Dùng **Lưu kịch bản** nếu muốn giữ một bản riêng trong lịch sử. Các bản lịch sử cũ giữ nguyên. Gói Flow ZIP chứa nội dung áp dụng trong `plan.json`.

Lời chỉnh lưu riêng tại `.flow-dashboard/writer/` theo mặc định. Chỉ bản chụp qua **Lưu kịch bản** mới đi theo quy tắc đồng bộ của Studio. Trình viết lời giữ nguyên prompt hình ảnh, thứ tự ảnh, dự toán credit và chữ trên ảnh kết. Việc thu âm, lồng tiếng và chèn phụ đề là các bước hậu kỳ riêng.

## Tạo sản phẩm mới

1. Chọn **Tạo sản phẩm** trên thanh bên hoặc chạy `FlowDashboard.cmd --new-product`.
2. Nhập tên, kéo thả hoặc chọn 1–6 ảnh tĩnh JPG, PNG hoặc WebP khác nhau của cùng một sản phẩm. Mỗi ảnh tối đa 12 MB. Dùng mũi tên để đưa ảnh chính lên đầu. Studio cũng dùng ảnh đầu tiên làm ảnh kết cho bản 15 giây ghép trên máy.
3. Bấm **Tạo 5 kịch bản A–E**. Studio tự cấp mã từ `P001`, thêm sản phẩm vào **Tổng quan**, lưu cả bộ trong **Kịch bản đã lưu** và mở ngay năm bản. Nếu có ảnh lỗi hoặc trùng, hãy thay hoặc bỏ ảnh đó rồi bấm lại.
4. Đọc từng kịch bản, kiểm tra ảnh và mở **Prompt cho Flow**. Để thay ảnh cho một bản, chọn đúng bản A–E và mở **Ảnh sản phẩm**. Để thử một bản, dùng **Tạo nhanh** ngay bên cạnh tên kịch bản. Studio chưa gửi ảnh hoặc tạo video ở bước viết kịch bản.

| Bản | Ý tưởng |
|---|---|
| A | Mở bằng chi tiết rồi lùi máy để lộ toàn bộ sản phẩm |
| B | Đặt sản phẩm trong một bối cảnh đời thường theo nhóm hàng |
| C | So sánh góc chính diện và góc nghiêng |
| D | Cận cảnh bề mặt, âm thanh tự nhiên, không đọc lời |
| E | Đặt câu hỏi về màu sắc và hình dáng, kết cảnh nối về đầu |

Studio dùng tên, ảnh và năm mẫu kể chuyện để soạn prompt tiếng Anh cùng gợi ý hậu kỳ tiếng Việt. Viết kịch bản không tốn credit Google Flow.

Mã P chỉ dùng trong Flow Studio tại thư mục dữ liệu đang mở. Tên, ảnh, kịch bản, lịch và video liên quan được giữ cục bộ và bỏ qua khi Studio đồng bộ Drive. Để sao lưu, đóng Studio rồi sao chép cả thư mục dữ liệu, mặc định là `.flow-dashboard`. Gói ZIP tải từ kịch bản có chứa ảnh đã chọn.

## AI phân tích ảnh sản phẩm

**Cài một lần trên Windows.** Sau khi cài bảng điều khiển, chạy `SetupProductVision.cmd` bằng cùng môi trường Python rồi mở lại Studio. Cần mạng để tải thư viện và khoảng 156 MB tệp mô hình từ [Xenova CLIP ViT-B/32](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6b7c523703ae26e39be4b03774966f8571c7f523). Trình cài kiểm tra tệp trước khi dùng. Các bước tương đương trong thư mục này gồm

```powershell
python -m pip install -r requirements-vision.txt
python scripts/setup_product_vision.py
python scripts/product_vision.py
```

**Cách sử dụng.** Tạo sản phẩm mới hoặc mở một mã P đã có trong **Kịch bản**. Studio phân tích bộ ảnh đang chọn cho từng bản A–E bằng CPU. Không cần kết nối mạng để nhận diện, không gửi ảnh lên dịch vụ AI. Mô hình và bộ nhớ đệm không được đưa vào gói ZIP. Tên, ảnh và nội dung kịch bản vẫn có trong các tệp xuất tương ứng.

- **Phân tích ảnh sản phẩm** cho biết nhóm hàng, góc chụp, màu ước tính và chi tiết kèm số thứ tự ảnh. Ảnh đầu quyết định nhóm hàng và màu chủ đạo. Ảnh cận cảnh hoặc ảnh mặc thử bổ sung thông tin cho cảnh quay. Đổi ảnh hoặc thứ tự trong **Ảnh sản phẩm** rồi lưu để áp dụng.
- **Điều chỉnh gợi ý AI** cho phép bỏ gợi ý màu, chi tiết hoặc tắt AI cho mã hàng. Bấm **Cập nhật kịch bản** để áp dụng cho A–E. Bấm **Lưu kịch bản** nếu muốn thêm một bản lưu mới. Các bản đã lưu trước đó giữ nguyên nội dung.
- Nếu có cảnh báo ảnh khác mẫu hoặc màu, hãy kiểm tra lại trong **Ảnh sản phẩm**. Bỏ qua một ảnh khi phân tích vẫn giữ ảnh đó trong bộ tham chiếu gửi sang Flow khi bạn chọn gửi. Thay ảnh không phù hợp trước khi dùng **Tạo nhanh**.

**Giới hạn.** [CLIP](https://huggingface.co/openai/clip-vit-base-patch32) so khớp ảnh với danh sách mô tả có sẵn. Studio ước tính màu bằng các điểm ảnh ở vùng giữa sau khi loại nền đơn sắc. Ánh sáng, vật che khuất và nhiều sản phẩm cùng khung hình có thể gây nhầm lẫn. Hệ thống không xác minh nhãn hiệu, thành phần, chất liệu hay công dụng. Khi mô hình chưa sẵn sàng hoặc ảnh chưa rõ, Studio báo trạng thái và dùng mẫu theo tên. Các kịch bản biên soạn sẵn S05, S09 và S10 được giữ nguyên.

**Kiểm thử.** Khi đã cài mô hình, đặt `$env:FLOW_TEST_VISION='1'` trong PowerShell rồi chạy `python -m unittest discover -s tests -p test_product_vision.py -v`. Bài thử dùng ba ảnh trong kho với cùng tên sản phẩm để đối chiếu prompt. Có thể kiểm thử giao diện với Node.js, Playwright, `$env:TEST_PRODUCT='1'` và `node tests/quick_browser.cjs`. Bài thử trình duyệt dùng trang Flow mô phỏng.

## Ảnh sản phẩm

1. Mở **Ảnh sản phẩm** trên thanh bên, hoặc chạy `FlowDashboard.cmd --images`. Chọn mã hàng và kịch bản. Kho ảnh hỗ trợ sản phẩm mới và S01–S10. S05, S09 và S10 có sẵn kịch bản A–E để dùng với Flow.
2. Kéo thả một hoặc nhiều ảnh tĩnh hoặc bấm **chọn từ máy**. Mỗi ảnh JPG, PNG hoặc WebP có thể nặng tối đa 12 MB, tối đa 24 megapixel và 12.000 px mỗi cạnh. Studio tự xoay ảnh theo hướng chụp, bỏ EXIF, loại ảnh trùng trong kho và giữ nguyên tệp trên máy bạn.
3. Bấm ảnh để xem lớn. Studio điền ảnh mới vào các vị trí sản phẩm còn dùng ảnh gốc. Chọn ảnh trong từng danh sách để thay thế hoặc đổi chỗ. Ảnh người mẫu được giữ cố định. Ví dụ, S05-A dùng ảnh người mẫu, áo chính diện và dáng mặc. S05-D chỉ cần một ảnh sản phẩm. Ảnh có nhãn **Ảnh kết** được ghép vào 5 giây cuối nếu bạn chọn phương án ảnh thật.
4. Kiểm tra đúng mẫu, màu và góc chụp. Mã P có thể cập nhật prompt theo phân tích ảnh. Mã S dùng nội dung mẫu có sẵn. **Lưu bộ ảnh** áp dụng cho đúng mã hàng và kịch bản đang chọn, gồm cả khi tải ZIP hoặc ghép ảnh. **Lưu và tạo nhanh** mở trang chuẩn bị để bạn xem lại. Để khôi phục, chọn **Dùng lại ảnh gốc** rồi lưu. Để xóa ảnh bổ sung khỏi kho, bỏ ảnh đó khỏi các kịch bản đang dùng, lưu và bấm dấu × trên ảnh.

Kho ảnh và thứ tự ảnh nằm trong `.flow-dashboard/product-images` hoặc thư mục dữ liệu riêng đã chọn. Đồng bộ Drive của Studio không chuyển các tệp ảnh này. Bản lưu kịch bản chỉ ghi tên tệp do Studio đặt cho ảnh đã thêm. Gói ZIP chứa cả ảnh đã chọn nên chỉ chia sẻ khi bạn có quyền. Bước thêm ảnh không dùng credit. Xem [Tạo nhanh](QUICK_FLOW.md) để chuyển bản nháp sang Google Flow.

## Thử với S05

1. Mở **Tổng quan**, chọn áo khoác S05. Chọn một bản A–E hoặc cả năm. S09 và S10 cũng có đủ năm bản. Số sản phẩm lấy từ danh mục, bỏ qua mã mẫu. Mục video bao gồm các dòng trong checklist cũ, kể cả video chưa tải về máy.
2. Chọn phương án và xem các cảnh. Tiếng Việt là gợi ý hậu kỳ. Bản D ưu tiên ASMR. **Lưu kịch bản** giữ bản sao nội dung và thứ tự ảnh. **Dùng lại** lập kế hoạch mới từ bộ ảnh và prompt hiện hành.
3. **Sao chép prompt** để dùng trên Flow hoặc **Gói Flow ZIP** để tải bộ ảnh, `plan.json` và thư mục kết quả. Giải nén vào thư mục mới, kiểm tra bằng `python scripts/flow_direct.py status DUONG_DAN_THU_MUC`. Gói này là bản nháp của [quy trình Flow](GOOGLE_FLOW.md), chưa có ngân sách. Không đưa ZIP hoặc thư mục làm việc lên GitHub.
4. Với phương án ảnh thật, chọn một kịch bản, bấm **Ghép ảnh kết** và chọn MP4 dọc 9:16 dài 10 giây (sai số 0,5 giây). Có thể hậu kỳ clip nguồn trước. Ứng dụng ghép thêm 5 giây ảnh sản phẩm cùng lời mời xem giỏ hàng, xuất H.264 1080 × 1920, 30 fps, 450 khung hình. Âm thanh gốc nếu có sẽ nhỏ dần và kết thúc trước thẻ ảnh. Phần này không tự tạo giọng đọc.
5. Xem lại từng bản. Ứng dụng lấy mẫu clip nguồn để cảnh báo hình đứng, thiếu chi tiết hoặc thiếu âm thanh. Nên dùng cảnh sản phẩm chuyển động thật ở phần đầu, tránh ghép một ảnh tĩnh với một ảnh tĩnh khác. Kiểm tra màu áo, chuyển động, tiếng, lời giới thiệu, quyền sử dụng và nhãn **Nội dung do AI tạo** trước khi đăng. Kiểm tra tự động không đảm bảo video được duyệt.
6. **Thư viện video** nhận MP4 dọc tối đa 500 MB. Tệp trùng nội dung chỉ lưu một lần. Tệp cũ trên Drive mở bằng liên kết từ checklist nếu có. Chọn **Lên lịch** từ video hoặc kịch bản để gắn với sản phẩm.

## Dự toán cho video 15 giây

| Lựa chọn | 1 video | 5 video | Phần tạo trên Flow |
|---|---:|---:|---|
| Ảnh thật | 10 | 50 | 10 giây 360p |
| Extend | 15 | 75 | 10 giây 360p, sau đó Extend 5 giây |
| Flow 360p | 20 | 100 | 15 giây 360p |
| Flow 720p | 60 | 300 | 15 giây 720p |

Ước tính theo [bảng credit của Google Flow](https://support.google.com/flow/answer/16526234?hl=en) với Omni Flash 1.2, một kết quả mỗi lần. Giá trên màn hình Flow quyết định chi phí thực tế. Chưa tính lần tạo lại và nâng độ phân giải có thu phí. Nếu tài khoản không cho chọn đúng thời lượng hoặc giá, dừng để kiểm tra.

Có thể lập kế hoạch bằng dòng lệnh từ thư mục này.

```powershell
python scripts/flow_direct.py plan S05 --variant D --economy photo
python scripts/flow_direct.py plan S09 --variant ALL --economy extend
python scripts/flow_savings.py S05 D clip-10s.mp4 S05-D-15s.mp4
```

**Extend** cần hai lần kiểm tra giá, giữ chỗ và xác nhận tệp tải về. Bước thứ hai chỉ xuất hiện khi clip đầu hợp lệ. Chọn đúng clip 10 giây đã xác nhận trong Flow. Bộ điều khiển trình duyệt cần cung cấp `readExtensionSource()` trả về đúng `source_id` sau khi đối chiếu ô kết quả. Nếu chưa xác minh được nguồn, trình điều khiển dừng. Tệp cuối phải là bản liền mạch dài 15 giây. Với **ảnh thật**, trạng thái hoàn thành của Flow chỉ xác nhận clip 10 giây. Bước ghép chạy riêng trên máy.

## Theo dõi lịch đăng

- Nhập giờ Việt Nam (UTC+7), chọn bản nháp, đã lên lịch hoặc đã đăng. Bản nháp được để trống giờ. Hai bài đã đăng hoặc đã lên lịch không thể trùng phút.
- Có thể ghi credit thực tế, liên kết TikTok và ghi chú. Tổng đã ghi chỉ cộng các số người dùng nhập ở những mục chưa xóa. Dự toán lịch chờ tính theo phương án từng bài đang chờ. Việc xóa lịch cũng bỏ số credit đó khỏi tổng.
- **Xuất lịch ICS** chỉ gồm bài đã lên lịch. Nhập tệp vào lịch cá nhân để đặt nhắc việc. Nếu đổi giờ trong Studio, cần cập nhật lịch cá nhân. Trạng thái đã đăng do bạn xác nhận thủ công.

## Google Drive

Chọn **một** trong hai cách và dùng cùng cách trên các máy để tránh tạo hai thư mục cùng tên.

- **Thư mục Drive trên máy**. Dùng [Google Drive cho máy tính](https://support.google.com/drive/answer/10838124?hl=en), nhập đường dẫn tuyệt đối đến thư mục đã đồng bộ, ví dụ `G:\My Drive`. Studio tạo thư mục con `TikTok Shop - Flow Studio`. Kiểm tra biểu tượng Drive để xác nhận tệp đã thực sự lên đám mây. Với một thư mục cục bộ thông thường, thao tác này chỉ sao chép trên máy.
- **Google Drive API**. Làm theo [hướng dẫn OAuth Desktop của Google](https://developers.google.com/workspace/drive/api/quickstart/python) để bật Drive API, tạo OAuth client loại Desktop và lưu JSON thành `.flow-dashboard/drive-client.json` hoặc đặt biến môi trường `FLOW_DRIVE_CLIENT` trỏ tới tệp đó. Bấm **Kết nối Google**, xác nhận trên trang của Google. Ứng dụng xin quyền [drive.file](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) và dùng thư mục riêng do ứng dụng tạo. Mã truy cập chỉ nằm trong bộ nhớ phiên. Dùng cùng tài khoản và ứng dụng OAuth trên các máy.

Bấm **Xem trước đồng bộ** rồi **Xác nhận đồng bộ**. Mặc định chỉ chuyển bản ghi kịch bản, thông tin video và lịch, gồm ghi chú, liên kết và bản ghi đã xóa. Đánh dấu **Đồng bộ cả tệp MP4 đã thêm** nếu muốn chuyển video theo cả hai chiều. Ứng dụng không tải lên ảnh tham chiếu, thông tin đăng nhập, checklist cũ hoặc video ngoài thư viện.

Mỗi bản dữ liệu có tên theo SHA-256. Khi nhận, ứng dụng đối chiếu mã kiểm tra, giữ bản sửa mới nhất của từng mục theo giờ UTC và chặn lịch trùng. Hãy giữ đồng hồ máy đúng giờ. Nếu dữ liệu thay đổi giữa hai thao tác thì xem trước lại. Đồng bộ lần lượt từng máy và chờ Drive tải xong. Tệp lịch sử trên Drive được giữ nguyên nên các bản cũ và mục đã xóa vẫn có thể đọc được. Chỉ dùng thư mục riêng, tin cậy.

Dữ liệu mặc định nằm ở `.flow-dashboard/studio.json`, `media/` và `snapshots/` bên trong thư mục dữ liệu. Sao lưu thư mục này khi ứng dụng đã đóng. Không chia sẻ tệp OAuth, token, đường dẫn riêng hoặc dữ liệu thư viện qua kho công khai.

## Kiểm thử ngoại tuyến

```powershell
python -m unittest discover -s tests -v
node --test tests/flow_browser.test.mjs
```

Đặt `$env:FLOW_TEST_AI='1'` khi đã cài Real-ESRGAN và có GPU Vulkan để thử thêm việc xử lý video thật. Bộ thử dùng thư mục tạm và mô phỏng Google Drive, không chạy lệnh Tạo trên Flow.
