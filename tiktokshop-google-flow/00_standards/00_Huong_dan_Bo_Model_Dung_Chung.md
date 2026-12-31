# Hướng dẫn chuẩn hóa Bộ Model Dùng Chung (Từ S11 trở đi)

Thư mục này chứa **1 khuôn mặt Nữ** và **1 khuôn mặt Nam** dùng chung cho mọi mã sản phẩm từ `S11` trở đi nhằm:
1. **Đồng bộ nhận diện thương hiệu kênh TikTok Shop.**
2. **Giữ đúng tỷ lệ đầu – cổ – vai – thân** khi `gemini-omni-1.2-flash` ghép các mẫu quần áo khác nhau.
3. **Giảm rủi ro vi phạm chính sách** (tránh tạo mặt giống người nổi tiếng / idol, không dùng ảnh người thật ngoài đời).

---

## 1. Quy chuẩn đặt tên ảnh trong thư mục này

Hãy lưu các tệp ảnh mẫu vào đây theo đúng tên sau (từ S11 trở đi Agent sẽ tự nhận diện):

- `MODEL_NU.png` — Chân dung nửa thân trên (chính diện / hơi xoay nhẹ 10–15°) của mẫu Nữ.
- `MODEL_NAM.png` — Chân dung nửa thân trên (chính diện / hơi xoay nhẹ 10–15°) của mẫu Nam.
- *(Tùy chọn khóa góc nghiêng cho video quay xoay người / soi gương 1 nhân vật):*
  - `MODEL_NU_34.png` — Góc nghiêng 3/4 của **cùng** mẫu Nữ.
  - `MODEL_NAM_34.png` — Góc nghiêng 3/4 của **cùng** mẫu Nam.

---

## 2. Năm tiêu chuẩn bắt buộc để giữ đúng tỉ lệ & không giống idol

1. **Khung hình Waist-Up (từ đỉnh đầu đến ngang hông):** Không dùng ảnh selfie cận sát mặt, vì model video cần thấy độ rộng vai và chiều dài cổ để ghép áo đúng tỉ lệ.
2. **Ống kính 50mm ngang tầm mắt:** Không dùng góc chụp rộng từ trên xuống hoặc dưới lên gây méo mũi/trán.
3. **Trang phục nền trung tính tối giản:** Mặc **áo thun cổ tròn trơn ôm vừa màu trắng kem hoặc xám nhạt**, không cổ bẻ, không mũ hoodie, không logo. Tránh tình trạng áo khoác/hoodie trong ảnh gốc đè lên cổ áo sản phẩm mới.
4. **Nền phẳng sạch & ánh sáng đều:** Nền trơn xám nhạt/trắng ngà, ánh sáng studio dịu đều hai bên mặt.
5. **Nét mặt đời thường tự nhiên (Anti-Celebrity):** Da có kết cấu tự nhiên (không láng mịn kiểu idol), bỏ phụ kiện nổi bật (kẹp tóc lạ, khuyên tai lớn, nhuộm highlight sặc sỡ) để tập trung sự chú ý của người xem vào sản phẩm và tránh bị nhận diện nhầm với nghệ sĩ/KOL.

---

## 3. Prompt chuẩn Nano Banana (`gemini-2.5-flash-image` / `gemini-3.1-flash-image`) để tạo 2 mẫu gốc

### Prompt tạo `MODEL_NU.png` (Tỉ lệ `3:4`)
```text
Photorealistic vertical 3:4 studio character reference portrait of an original, everyday young Vietnamese woman aged 22-24 with a friendly, relatable girl-next-door look (NOT a celebrity, idol, or supermodel). Natural oval-to-soft-round face, authentic un-airbrushed skin texture with subtle pores and warm-light Vietnamese complexion, natural straight dark eyebrows, warm dark brown eyes, gentle closed-lip smile, one tiny subtle beauty mark near the lower left jawline for identity consistency, shoulder-length dark brown-black layered hair with soft wispy curtain bangs, minimal natural everyday makeup. She wears a plain fitted light-grey crew-neck cotton t-shirt with no logos and no collar. Framed waist-up (head to hip level) standing straight with relaxed natural shoulders and arms down at sides, shot at eye level on a 50mm lens (zero wide-angle distortion) against a plain solid off-white studio backdrop in soft even commercial daylight. No text, no watermarks, no split screen.
```

### Prompt tạo `MODEL_NAM.png` (Tỉ lệ `3:4`)
```text
Photorealistic vertical 3:4 studio character reference portrait of an original, everyday young Vietnamese man aged 23-25 with a clean-cut approachable casual Gen-Z look (NOT a celebrity, actor, or idol). Natural balanced facial proportions, authentic skin texture with subtle pores and healthy warm light-tan Vietnamese skin tone, natural medium-thick dark eyebrows, friendly dark brown eyes, relaxed subtle smile, neat textured short dark-black casual layered haircut with a soft natural part, clean-shaven, no glasses. He wears a plain fitted off-white crew-neck cotton t-shirt with no logos and no collar. Framed waist-up (head to hip level) standing straight with relaxed natural shoulders and arms down at sides, shot at eye level on a 50mm lens (zero wide-angle distortion) against a plain solid soft light-grey studio backdrop in soft even commercial daylight. No text, no watermarks, no split screen.
```

### Ghi chú nếu muốn điều chỉnh từ các ảnh `av1.png`–`av4.png` cũ trên Drive
Các ảnh `av1`–`av4` hiện tại đều là mẫu nam mang phong cách khá giống idol (tóc nhuộm sáng/highlight đỏ, khuyên tai, trang điểm đậm) và đang mặc hoodie/vest/áo khoác có cổ. Nếu bạn muốn giữ cảm hứng gương mặt từ bộ cũ nhưng làm tự nhiên và đúng tỉ lệ hơn, hãy tạo mới theo 2 prompt trên (không phụ kiện, tóc đen tự nhiên, áo thun trơn waist-up).
