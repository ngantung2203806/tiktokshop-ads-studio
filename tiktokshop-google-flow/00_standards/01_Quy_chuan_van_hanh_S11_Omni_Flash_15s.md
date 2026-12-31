# Quy chuẩn Vận hành & Tự động hóa Quảng cáo TikTok Shop (Từ S11 trở đi)

Tài liệu này quy định cấu trúc chuẩn trên Google Drive cho mọi mã hàng từ **`S11` trở đi** (giữ nguyên toàn bộ hệ thống `S01–S10` cũ không xáo trộn).

---

## 1. Cấu trúc thư mục chuẩn trên Google Drive (`sản phẩm `)

```text
sản phẩm /
├── 00 - S01–S10 - Kịch bản, lịch 14 ngày và tra cứu tên tệp   (Hệ thống cũ giữ nguyên)
├── S01 ... S10                                                (Hệ thống cũ giữ nguyên)
│
├── 00 - Bộ Model Dùng Chung (S11+)                            (Chứa MODEL_NU.png & MODEL_NAM.png)
├── 00 - Quy chuẩn & Mẫu vận hành (S11+)                       (Tài liệu này + jobs_template.json)
├── 00 - S11+ - Bảng kịch bản 5 Video 15s & Theo dõi           (Google Sheet tổng hợp S11+)
│
└── S11 - [Tên sản phẩm]                                       (Mỗi mã hàng mới nhân bản từ mẫu)
    ├── 01 - Ảnh sản phẩm (TK, SP, CT)
    ├── 02 - Ảnh Model riêng (Để trống nếu dùng Bộ Model Chung)
    ├── 03 - Kịch bản & Prompt (AI xuất)
    └── 04 - Video 15s thành phẩm (9x16)
```

---

## 2. Quy ước đặt tên tệp (Kế thừa chuẩn `S01–S10`)

Khi đưa ảnh sản phẩm vào thư mục `01 - Ảnh sản phẩm (TK, SP, CT)`, giữ đúng các mã loại từ hệ thống cũ để dễ tra cứu:

| Mã loại | Ý nghĩa | Ví dụ đặt tên cho mã S11 |
| :--- | :--- | :--- |
| **`TK`** | Ảnh tham khảo (ảnh trang bán hàng, bảng màu, bảng size) | `S11-TK01 - Trang san pham.PNG` |
| **`SP`** | Ảnh sản phẩm sạch (flat-lay, treo móc, chính diện nền trắng/studio) | `S11-SP01 - Ao khoac den chinh dien.png` |
| **`CT`** | Ảnh cận cảnh (chất liệu vải, đường may, khóa kéo, hình thêu/in) | `S11-CT01 - Can khoa keo va be mat vai.png` |
| **`MD`** | Ảnh phối đồ / lookbook có sẵn (nếu có) | `S11-MD01 - Phoi quan jeans ong rong.png` |
| **`QC`** | Poster / ảnh quảng cáo có chữ (chỉ dùng tham khảo thông tin, không đưa vào Omni Flash nếu không muốn AI lặp chữ) | `S11-QC01 - Thong tin gia uu dai.png` |
| **`VD`** | Video 15s thành phẩm do Omni Flash xuất | `S11-VD01 - KB1 Hook tinh nang.mp4` |

---

## 3. Quy trình tự động 5 Kịch bản TikTok Shop (15s — Gemini Omni 1.2 Flash)

Mỗi khi mở mã hàng mới (`S11`, `S12`, `S13`...), bạn chỉ cần:
1. Nhân bản thư mục mẫu **`S11 - [Mẫu] Tên sản phẩm`**, đổi tên thành mã & tên sản phẩm mới (ví dụ: `S12 - Quần jeans wash xám ống suông`).
2. Thả toàn bộ ảnh sản phẩm vào **`01 - Ảnh sản phẩm (TK, SP, CT)`**.
3. Gửi link thư mục sản phẩm đó cho AI kèm câu ngắn:
   > *"Lên 5 kịch bản TikTok Shop 15s cho thư mục này."*

### Nguyên tắc AI tự động dựng 5 kịch bản chuẩn chuyển đổi:
- **Giới hạn ảnh tham chiếu:** Luôn giữ **≤ 6 ảnh / lượt tạo video** (`MODEL_NU.png` + `MODEL_NAM.png` + tối đa `4` ảnh sản phẩm chọn lọc, hoặc tách `8s + 7s` Extension nếu cần hiện >4 màu với cả 2 mẫu).
- **5 góc kịch bản cố định bao phủ toàn phễu TikTok Shop:**
  - `KB1` (`-A`): **Hook Tính năng / Điểm ăn tiền** (0–3s chứng minh ngay công năng/chi tiết độc đáo).
  - `KB2` (`-B`): **Phối đồ Cặp đôi / Unisex Nam & Nữ** (đẩy đơn x2, dùng cả `MODEL_NU` và `MODEL_NAM`).
  - `KB3` (`-C`): **Hack dáng / Giải quyết nỗi lo người mặc** (so sánh form, che khuyết điểm).
  - `KB4` (`-D`): **ASMR Soi cận chất vải & Bảng màu** (tạo niềm tin chất lượng thật trước khi chốt đơn).
  - `KB5` (`-E`): **Ngữ cảnh thực tế / GRWM theo mùa & dịp mặc** (đi học, đi làm, đi chơi cuối tuần/lễ hội).
- **Chuẩn kỹ thuật Omni Flash (`gemini-omni-1.2-flash`):**
  - Tỉ lệ dọc **`9:16`**, thời lượng **`15s`**, độ phân giải **`1080p`** (hoặc `720p` khi test nhanh).
  - Sử dụng R2V (`--image`) với lời nhắc *"Use all provided images strictly as character and garment reference images rather than literal starting frames"*.
  - Khóa `50mm lens`, khung `waist-up` / `three-quarter` ở các cảnh có mặt mẫu để giữ tỉ lệ tự nhiên.
  - Xuất `No dialogue, no on-screen text` để ghép voiceover tiếng Việt chuẩn + sticker/giỏ hàng TikTok Shop sạch chữ ở khâu hậu kỳ (hoặc bật âm thanh/chữ theo yêu cầu riêng).
