# Tạo video trên Google Flow từ ChatGPT

Bạn cần một phiên ChatGPT có thể đọc kho GitHub, chạy Python, điều khiển trình duyệt và tải tệp lên. Đăng nhập Google trong chính trình duyệt đó khi Google yêu cầu. Kết nối Drive chỉ giúp đọc ảnh và tệp. Không gửi mật khẩu, cookie hoặc khóa API qua chat.

## Câu lệnh mẫu

Mở [bảng điều khiển giai đoạn 2](DASHBOARD.md) để chuẩn bị kịch bản S05, S09 hoặc S10. Lệnh `plan` hỗ trợ `--economy photo` cho 10 giây 360p và 5 giây ảnh thật, hoặc `--economy extend` cho hai lượt 10 giây và 5 giây. Mỗi lượt cần kiểm tra báo giá và clip nguồn trước khi tạo.

Sau khi `finish` xác nhận video trong `RUN/results/`, mở [Flow Studio](FLOW_STUDIO.md) để duyệt vùng logo, xem thử một khung AI và xuất cả thư mục kèm báo cáo. Tệp gốc và sổ theo dõi credit không bị thay đổi.

Để [tối ưu 360p, so sánh credit và xử lý logo cố định](FLOW_360P.md), thêm `--optimize-360p` vào lệnh `plan` của mã hàng. Sau khi `finish` xác nhận bản gốc, chạy `python tiktokshop-flow-pipeline/scripts/flow_finish.py` để xuất một bản riêng. Giữ nguyên tệp trong `RUN/results/` vì trạng thái lượt tạo kiểm tra lại nội dung tệp này.

- “Đọc AGENTS.md trong ngantung2203806/tiktokshop-ads-studio. Soạn S05-D trên Google Flow, 360p. Dừng trước nút Tạo.”
- “Chạy S09-B trên Google Flow, 15 giây, 9:16, 360p, một kết quả, tối đa 20 credit. Tải MP4 về.”
- “Lập dự toán cho cả 5 kịch bản S10 ở 720p, chưa gửi.”

ChatGPT thao tác trong giao diện Flow Web. Mô hình mặc định của nhóm thời trang là Omni Flash 1.2. Không cần TobyFlow, máy chủ trung gian hay Gemini API key. Nếu phiên chỉ đọc GitHub, ChatGPT chỉ có thể lập kế hoạch. Kho mã không tự cài ứng dụng vào tài khoản ChatGPT.

## Quy trình cho trợ lý

### 1. Chọn đúng dữ liệu

Dùng bản mới nhất của nhánh được người dùng chọn. Nếu chỉ có kết nối GitHub, đọc các tệp cần thiết vào vùng làm việc tạm, giữ nguyên cấu trúc và lấy đúng ảnh nhị phân. Không cần tải các dự án S04 hoặc mô hình ML để chuẩn bị Flow. Chạy các lệnh sau từ gốc kho.

```sh
python tiktokshop-omni-studio/scripts/pipeline_helper.py validate S05
python tiktokshop-flow-pipeline/scripts/flow_direct.py plan S05 --variant D
```

- S05, S09 dùng thư mục `tiktokshop-google-flow/Sxx/02_scripts_prompts/`. S10 dùng `tiktokshop-omni-studio/products/S10-sweater-polo/`. Mã mới có thể dùng một trong hai cấu trúc. Nếu cả hai đều tồn tại, ưu tiên bản Google Flow.
- A = KB1, B = KB2, C = KB3, D = KB4, E = KB5. Chỉ dùng `--variant ALL` khi được yêu cầu đủ bộ. Mặc định là A. Xem ảnh và đối chiếu chi tiết thực tế trước khi chuyển lên Flow.
- Định dạng chiến dịch cũ hỗ trợ một hook và phần thân chung. Thay ảnh ví dụ bằng ảnh thật đúng sản phẩm. Công cụ tạo các bước ảnh trước, rồi liên kết đúng ảnh đã duyệt với clip tương ứng.

```sh
python tiktokshop-flow-pipeline/scripts/flow_direct.py plan --campaign tiktokshop-flow-pipeline/02_scripts/sample_campaign.json --hook hook_a --reference "tiktokshop-flow-pipeline/01_product/binh.png"
```

### 2. Chuẩn bị bản nháp và mở trình duyệt

Dùng đường dẫn mới trong thư mục chung mà trình duyệt của phiên có thể đọc để thay cho `RUN`. Chỉ đưa tệp trong danh sách `current.inputs` vào cửa sổ chọn tệp. Bỏ `--run` nếu chỉ tính dự toán. Khi đã có lượt chạy, dùng lại `status`.

```sh
python tiktokshop-flow-pipeline/scripts/flow_direct.py plan S05 --variant D --resolution 360p --run RUN
python tiktokshop-flow-pipeline/scripts/flow_direct.py status RUN
```

Mở [Google Flow](https://flow.google.com/) bằng trình duyệt của ChatGPT. Dùng tài khoản và dự án mà người dùng chọn, hoặc tạo dự án trống riêng cho mã hàng khi được giao tạo bản nháp mới. Giữ nguyên các bản nháp có sẵn. Nếu cần xác thực, dùng giao diện đăng nhập an toàn. Dừng khi bị từ chối quyền truy cập.

1. Dùng ô nhập chuẩn của Flow, tắt Agent trong ô đó nếu cần để kiểm soát chính xác số kết quả. Chọn **Video → Ingredients** cho ảnh tham chiếu thời trang. Với `Image`, tạo ảnh tĩnh theo ảnh sản phẩm. Với `Frames`, chọn đúng ảnh đã duyệt làm khung hình đầu.
2. Chọn `current.model`, tỷ lệ **9:16**, **1** kết quả, đúng thời lượng và độ phân giải của tác vụ. Nếu tài khoản không có tùy chọn khớp, báo lại. Không tự đổi mô hình, cắt thời lượng hoặc bỏ ảnh.
3. Nạp lần lượt ảnh theo **thứ tự mảng**, chờ từng ảnh hiện trong ô nhập. Nếu dùng lại ảnh của dự án, đối chiếu đúng ảnh. Điền nguyên văn `current.prompt`. Xem lại nội dung, danh sách ảnh và giá hiện hành. Không nhấn Enter khi điền.
4. Với yêu cầu soạn thử, dừng ở đây và trả lại bản nháp cho người dùng xem. Không báo đã tạo video. Nếu công cụ trình duyệt không có, báo rõ bước chưa thực hiện, không tự chuyển sang TobyFlow hoặc API tính tiền riêng.

### 3. Tạo và nhận kết quả khi đã được phép

Chỉ cấp ngân sách khi người dùng yêu cầu tạo thật và đã cho phép mức chi cho lượt chạy. Ví dụ dưới đây dành cho một S05-D với trần 20 credit, khi giá thực tế cũng là 20. Không dùng giá ví dụ thay cho báo giá trực tiếp. Có thể cấp `--budget` ngay lúc `plan` nếu đã có giới hạn.

```sh
python tiktokshop-flow-pipeline/scripts/flow_direct.py approve RUN --budget 20
python tiktokshop-flow-pipeline/scripts/flow_direct.py reserve RUN S05-KB4-D --quote 20
```

- `draft` chỉ soạn thử. `ready` có ngân sách. Ngay trước khi bấm Tạo, dùng `reserve` với đúng mã và báo giá hiện trên Flow. Lệnh này chỉ giữ chỗ cục bộ. Chỉ bấm **một lần** khi lệnh vừa trả `reserved_once` và mọi thông số vẫn khớp. Nếu giá vượt dự toán hoặc đổi giữa chừng, dừng lại.
- `pending` có thể đã tiêu credit. Nếu mất kết nối, kiểm tra đúng dự án và ô kết quả trước. Không gửi lại, xóa dấu giữ chỗ hoặc mở lượt mới để thử lại tự động. Chỉ thử lại khi đã xác định kết quả và được phép. Không tự mua thêm credit.
- Chờ đúng kết quả hoàn tất. Dùng chức năng tải xuống của Flow, lấy đường dẫn thực tế do trình duyệt trả về. Với ảnh tĩnh, xem kỹ sản phẩm rồi mới xác nhận. Không chọn nâng độ phân giải có phí khi chưa được yêu cầu.

```sh
python tiktokshop-flow-pipeline/scripts/flow_direct.py finish RUN S05-KB4-D --file "DUONG_DAN_TEP_VUA_TAI.mp4"
```

Lệnh kiểm tra MP4 bằng FFprobe rồi trả tác vụ kế tiếp. Với chiến dịch nhiều cảnh, sau khi tất cả clip đạt yêu cầu, dùng `RUN/render_plan.json` để ghép bằng `assemble_tiktok_video.py`. Với mã thời trang, mỗi tệp trong `RUN/results/` là một phiên bản độc lập. Trả đúng tệp cho người dùng. Kiểm tra AIGC trước khi đăng. Không tự đăng lên TikTok. Không commit thư mục chạy, dữ liệu tài khoản hoặc đường dẫn dự án riêng.

## Thông số và phạm vi

- Python 3.10+ chuẩn bị ảnh và quản lý trạng thái. FFprobe kiểm tra clip tải về. Lệnh Python không đăng nhập hoặc tự điều khiển trang. Trợ lý thực hiện thao tác bằng khả năng duyệt web của phiên.
- `scripts/flow_browser.mjs` cung cấp thao tác cho môi trường có trang Playwright đã kết nối. Truyền các điều khiển đang hiển thị qua `ui`, gồm bộ chọn cấu hình, ô nhập, tải ảnh, kiểm tra thứ tự, đọc báo giá và nút Tạo. `draft` tách riêng khỏi `generate`. Truyền hàm gọi `reserve` vào `generate`, không giữ chỗ hai lần. Trong phiên dùng công cụ trình duyệt tích hợp, trợ lý thao tác trực tiếp theo các bước trên. Không cài tiện ích hoặc chạy mã JavaScript trong trang web.
- Theo [mô hình Google Flow](https://support.google.com/flow/answer/16352836) và [bảng credit](https://support.google.com/flow/answer/16526234), Omni 15 giây cần gói Google AI Plus, Pro hoặc Ultra. Ước tính 20 credit ở 360p, 60 ở 720p. Với tệp cũ ghi 1080p, mặc định tạo nháp 360p. Nâng lên 1080p là bước riêng, có thể mất thêm 5 credit cho clip 15 giây. Giá trên giao diện được ưu tiên.
- Với Veo 3.1 Lite ở chế độ Frames, thời lượng được làm tròn lên 4, 6 hoặc 8 giây. Kế hoạch FFmpeg cắt về đúng thời lượng kịch bản. Xem [hướng dẫn tạo video](https://support.google.com/flow/answer/16353334).
- Trạng thái và khóa chống gửi trùng chỉ có hiệu lực trong cùng thư mục chạy. Nếu phiên làm việc đã mất tệp, đối chiếu dự án trên Flow trước khi tiếp tục.

## Kiểm thử ngoại tuyến

```sh
python -m unittest discover -s tiktokshop-flow-pipeline/tests -v
node --test tiktokshop-flow-pipeline/tests/flow_browser.test.mjs
```

Các bài kiểm tra JavaScript mô phỏng thao tác trình duyệt. Việc kiểm tra với tài khoản thật cần phiên Google Flow đã đăng nhập.
