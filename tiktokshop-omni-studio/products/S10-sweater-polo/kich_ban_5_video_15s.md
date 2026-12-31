# 5 Kịch Bản Quảng Cáo TikTok Shop (15 Giây) — S10 Sweater Cổ Polo Phối Màu (Đồng Bộ 1 Mẫu Nam & 1 Mẫu Nữ Gốc Cho Gemini Omni 1.2 Flash)

Tài liệu này được nâng cấp từ bộ **10 ảnh sản phẩm** trong thư mục Google Drive `S10 - Sweater cổ polo phối màu` để chạy đồng bộ **1 khuôn mặt Nữ (`MODEL_NU.png`) + 1 khuôn mặt Nam (`MODEL_NAM.png`)** xuyên suốt toàn bộ kênh TikTok Shop bằng mô hình `gemini-omni-1.2-flash` (`9:16`, `15s`).

---

## 1. Giải pháp đồng bộ khuôn mặt, giữ chuẩn tỉ lệ & an toàn chính sách TikTok Shop

### 1.1. Giảm rủi ro giống người nổi tiếng & vi phạm bản quyền hình ảnh
Khi chỉ gõ văn bản (*"a young Vietnamese girl..."*), mô hình tạo video dễ sinh ra khuôn mặt ngẫu nhiên theo phân phối phổ biến (đôi khi na ná idol/diễn viên hoặc thay đổi mặt liên tục giữa các video). Giải pháp an toàn nhất là **tạo sẵn 1 cặp "KOC ảo" độc quyền của shop** trước khi render video:
1. **Không dùng ảnh người thật ngoài đời** và **không nhắc tên nghệ sĩ/KOL/hãng** trong prompt.
2. **Tránh từ khóa khuôn mặt "idol hóa"**: không dùng `supermodel`, `k-pop idol`, `celebrity look`, `perfect symmetrical face` (vì đây là các từ kéo gương mặt về khuôn mẫu người nổi tiếng).
3. **Chủ động thêm đặc điểm đời thường tự nhiên (Anti-Celebrity Anchors)**: mô tả da có kết cấu tự nhiên (`natural un-airbrushed skin texture, subtle pores`), nét mặt hơi bất đối xứng tự nhiên, đường nét phổ thông thân thiện ("girl/boy-next-door") và **1–2 dấu nhận diện nhẹ** (ví dụ: nốt ruồi nhỏ gần xương hàm trái ở mẫu nữ, kiểu tóc layer/hai mái tự nhiên ở mẫu nam) để tạo bản sắc riêng không trùng người thật.
4. **Kiểm tra thủ công trước khi dùng hàng loạt**: Sau khi tạo `MODEL_NU.png` và `MODEL_NAM.png`, dùng mắt kiểm tra 1 lần duy nhất (nếu thấy giống ai nổi tiếng chỉ cần tạo lại 1 biến thể khác) rồi khóa cứng dùng cho tất cả video của shop.

### 1.2. Giữ đúng tỉ lệ khuôn mặt & cơ thể khi thay áo Sweater
Video AI thường bị **méo tỉ lệ đầu – vai – thân** (đầu quá to/nhỏ so với áo hoặc bị kéo giãn mặt) khi ảnh tham chiếu nhân vật chụp quá sát mặt (selfie/headshot). Để `gemini-omni-1.2-flash` giữ chuẩn tỉ lệ:
- **Khung hình ảnh gốc bắt buộc là Waist-Up (từ đỉnh đầu tới ngang hông):** Để mô hình nhìn thấy trọn vẹn tỷ lệ **đầu : cổ : độ rộng vai : thân trên**, tránh biến dạng khi mặc áo sweater form rộng (oversized/boxy).
- **Ống kính 50mm ngang tầm mắt (`eye-level 50mm lens`):** Không dùng ảnh chụp góc rộng/selfie sát mặt vì tiêu cự rộng làm phình mũi/trán và sai tỷ lệ đầu.
- **Mặc áo thun cổ tròn trơn ôm vừa (`plain fitted crew-neck t-shirt`, không cổ, không logo):** Nếu ảnh mẫu gốc đang mặc áo cổ sơ mi/hoodie, khi ghép sweater cổ polo `S10` sẽ bị chồng 2 lớp cổ áo hoặc phình vai bất thường.
- **Không dùng ảnh ghép nhiều khung (split-screen grid) làm ảnh tham chiếu duy nhất:** Video model đôi khi copy nhầm đường chia khung hình ở những giây đầu. Với kịch bản chỉ dùng 1 mẫu (như Kịch bản 3), nếu còn dư slot ảnh (≤ 6 ảnh), hãy tách thành **2 tệp ảnh riêng** (`MODEL_NU_front.png` và `MODEL_NU_34.png`) bằng kỹ thuật giữ đồng bộ nhân vật 360 độ của Nano Banana.
- **Ưu tiên cự ly Medium / Medium Close-up trong kịch bản:** Hạn chế quay mặt nhân vật quá xa toàn thân (khi đầu nhỏ hơn vài chục pixel, mô hình dễ bị nhòe/lệch ngũ quan). Nếu cần quay dáng áo, ưu tiên góc **3/4 thân trên (từ đùi/hông lên)** để mặt vẫn đủ chi tiết bám sát ảnh gốc.

### 1.3. Prompt tạo bộ ảnh mẫu gốc (`MODEL_NU.png` & `MODEL_NAM.png`) bằng Nano Banana
Bạn có thể chạy trực tiếp bằng model `gemini-2.5-flash-image` hoặc `gemini-3.1-flash-image` để tạo 2 ảnh gốc đặt cùng thư mục với `TK01–TK10`:

#### Prompt tạo `MODEL_NU.png` (Tỉ lệ `3:4`)
```text
Photorealistic vertical 3:4 studio character reference portrait of an original, everyday young Vietnamese woman aged 22-24 with a friendly, relatable girl-next-door look (NOT a celebrity, idol, or supermodel). Natural oval-to-soft-round face, authentic un-airbrushed skin texture with subtle pores and warm-light Vietnamese complexion, natural straight dark eyebrows, warm dark brown eyes, gentle closed-lip smile, one tiny subtle beauty mark near the lower left jawline for identity consistency, shoulder-length dark brown-black layered hair with soft wispy curtain bangs, minimal natural makeup. She wears a plain fitted light-grey crew-neck cotton t-shirt with no logos and no collar. Framed waist-up (head to hip level) standing straight with relaxed natural shoulders and arms down at sides, shot at eye level on a 50mm lens (zero wide-angle distortion) against a plain solid off-white studio backdrop in soft even commercial daylight. No text, no watermarks, no split screen.
```

#### Prompt tạo `MODEL_NAM.png` (Tỉ lệ `3:4`)
```text
Photorealistic vertical 3:4 studio character reference portrait of an original, everyday young Vietnamese man aged 23-25 with a clean-cut approachable casual Gen-Z look (NOT a celebrity, actor, or idol). Natural balanced facial proportions, authentic skin texture with subtle pores and healthy warm light-tan Vietnamese skin tone, natural medium-thick dark eyebrows, friendly dark brown eyes, relaxed subtle smile, neat textured short dark-black casual layered haircut with a soft natural part, clean-shaven, no glasses. He wears a plain fitted off-white crew-neck cotton t-shirt with no logos and no collar. Framed waist-up (head to hip level) standing straight with relaxed natural shoulders and arms down at sides, shot at eye level on a 50mm lens (zero wide-angle distortion) against a plain solid soft light-grey studio backdrop in soft even commercial daylight. No text, no watermarks, no split screen.
```

> [!TIP]
> **Tùy chọn tăng khóa góc nghiêng (cho Kịch bản 1 mẫu):** Đưa `MODEL_NU.png` vào Nano Banana với prompt `"A studio waist-up portrait of this exact same woman in a plain light-grey crew-neck t-shirt against a soft off-white backdrop, three-quarter view looking slightly right, eye-level 50mm lens"` để xuất thêm `MODEL_NU_34.png` giữ nét mặt chính xác khi mẫu xoay người!

---

## 2. Quy tắc phân bổ 6 ảnh tham chiếu (`MAX_REFERENCE_IMAGES = 6`)

`gemini-omni-1.2-flash` hỗ trợ tối đa **6 ảnh tham chiếu/lượt** (tối đa 3 ảnh/nhân vật cho tối đa 2 nhân vật). Bảng phân bổ mới đảm bảo tất cả 5 kịch bản đều dùng chung **`MODEL_NU.png`** và **`MODEL_NAM.png`** mà không vượt giới hạn:

| Kịch bản | Ảnh Nhân Vật Dùng Chung | Ảnh Áo S10 Tham Chiếu | Tổng ảnh |
| :--- | :--- | :--- | :---: |
| **KB 1: Half-Zip 2-in-1** | `MODEL_NU.png` + `MODEL_NAM.png` | `TK03.png`, `TK04.png`, `TK10.png` | **5 / 6** |
| **KB 2: Áo Đôi Preppy** | `MODEL_NU.png` + `MODEL_NAM.png` | `TK02.png`, `TK05.png`, `TK09.png` | **5 / 6** |
| **KB 3: Đường Viền Tôn Dáng** | `MODEL_NU.png` *(+ tùy chọn `MODEL_NU_34.png`)* | `TK07.png`, `TK06.png`, `TK08.png` | **4 / 6** *(hoặc 5/6)* |
| **KB 4A: Chất Vải + 4 Màu Đại Diện (1 lượt 15s)** | `MODEL_NU.png` + `MODEL_NAM.png` | `TK03.png`, `TK05.png`, `TK07.png`, `TK10.png` | **6 / 6** |
| **KB 4B: Đủ 6 Màu (Extension `8s + 7s = 15s`)** | Lượt 1: `MODEL_NU.png` \| Lượt 2: `MODEL_NAM.png` | Lượt 1: `TK03, TK05, TK06` \| Lượt 2: `TK07, TK09, TK10` | **4 + 4** |
| **KB 5: Outfit Noel – Tết (GRWM)** | `MODEL_NU.png` + `MODEL_NAM.png` | `TK10.png`, `TK05.png`, `TK08.png` | **5 / 6** |

---

## 3. Kiểm kê & Phân loại sản phẩm S10 từ Google Drive

| Dòng thiết kế | Mã tệp trong Drive | Đặc điểm nhận diện thực tế |
| :--- | :--- | :--- |
| **Dòng 1: Cổ Denim (`RAINDROP Est.1967`)** | `S10-TK01` & `S10-TK02` *(cùng ảnh cặp sáng/tối)*, `S10-TK03` (Xám nhạt), `S10-TK04` (Xanh đậm), `S10-TK10` (Đỏ) | Cổ polo denim xanh đậm có đường chỉ nổi trắng, khóa kéo half-zip, đường cắt ngang ngực, thêu ngực trái `RAINDROP Est.1967`. |
| **Dòng 2: Cổ Nâu Preppy (`HEAVEN BOUTIQUE`)** | `S10-TK05` (Trắng cổ nâu), `S10-TK09` (Xanh đậm cổ nâu) | Cổ polo nâu socola tương phản, khóa kéo kim loại sáng, đường cắt ngang ngực, thêu huy hiệu khiên `HEAVEN 1967 BOUTIQUE`. |
| **Dòng 3: Phối Viền Cong (`Có đường viền`)** | `S10-TK06` (Trắng cổ xanh), `S10-TK07` (Đen cổ trắng), `S10-TK08` (Xanh đậm cổ trắng viền đỏ) | Nẹp khóa viền đồng màu cổ, vai raglan, **2 đường gân viền cong dọc thân áo** tạo hiệu ứng gọn dáng, chữ thêu script trước ngực. |

---

## Kịch bản 1: "1 Chiếc Áo – 2 Phong Cách (Half-Zip 2-in-1)"

* **Nhân vật:** Mẫu Nữ (`MODEL_NU.png`) + Mẫu Nam (`MODEL_NAM.png`)
* **Thứ tự ảnh truyền vào (`5 ảnh`):** `[1] MODEL_NU.png`, `[2] MODEL_NAM.png`, `[3] TK03.png`, `[4] TK04.png`, `[5] TK10.png`

### Storyboard (15 giây — 9:16)
* **[0–3s] Hook:** Cận trung cảnh Mẫu Nữ mặc **Xám nhạt cổ xanh denim (`TK03`)** đưa tay kéo khóa half-zip từ cổ cao xuống chữ V lộ áo thun trắng bên trong. *(Voice: "Một chiếc sweater mà biến hóa hẳn 2 vibe luôn nè mấy bà!")*
* **[3–7s] Proof:** Lùi máy cự ly **3/4 thân trên (từ hông lên)** trước quán cà phê sáng nắng, Mẫu Nữ xoay nhẹ khoe cổ denim chỉ nổi trắng và form rộng đứng dáng. *(Voice: "Kéo khóa cao thì gọn gàng đi học, mở nhẹ cổ chữ V lại cực Hàn Quốc.")*
* **[7–12s] Chuyển màu Nam – Nữ:** Cắt nhịp beat sang Mẫu Nam mặc **Xanh đậm cổ xanh (`TK04`)** dạo phố; cắt tiếp sang Mẫu Nữ mặc **Đỏ cổ xanh (`TK10`)** tươi tắn. *(Voice: "Bảng màu cổ denim siêu lạ, nam nữ mặc đều tôn da.")*
* **[12–15s] CTA:** Quay lại Mẫu Nữ ở cự ly trung cảnh giữ nguyên nét mặt đồng bộ, mỉm cười chỉ xuống góc trái dưới màn hình. *(Voice: "Đang có mã trợ giá ngay giỏ hàng góc trái, bấm chọn màu liền nha!")*

### Prompt Gemini Omni 1.2 Flash (15s, 9:16)
```text
Vertical 9:16 TikTok Shop fashion commercial, 15 seconds total. Use all five provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial identity, natural realistic facial proportions, and head-to-shoulder scale of the young Vietnamese woman in the first image (shoulder-length dark layered hair, wispy bangs, subtle tiny beauty mark near lower left jawline) and the young Vietnamese man in the second image (short casual dark hair, clean-shaven, friendly everyday features). Dress them naturally in the reference sweaters, preserving every textured dark denim polo collar with white contrast stitching, metallic half-zipper, horizontal chest seam, ribbed cuffs, and left-chest embroidery.
[0-3s] Medium close-up shot (50mm natural lens) of the woman from the first image wearing the light heather grey denim-collar sweater from the third image; her hand smoothly zips down the half-zip collar to reveal a crisp white crew-neck tee layered underneath in warm studio daylight.
[3-7s] Smooth pull-back to a natural waist-to-knee three-quarter lifestyle shot outside a sunlit cafe; she steps slightly forward in the same light grey sweater paired with light blue jeans, keeping her face sharp and naturally proportioned while showcasing the collar stitching and boxy drape.
[7-12s] Beat-synced cuts: first cut to a waist-up shot of the man from the second image outdoors wearing the dark navy denim-collar sweater from the fourth image paired with charcoal trousers; second cut to a medium shot of the woman from the first image smiling brightly on a city sidewalk in the burgundy-red denim-collar sweater from the fifth image.
[12-15s] Medium portrait shot back in the light grey denim-collar sweater; the woman from the first image smiles warmly at eye level and points toward the bottom-left corner of the frame.
Style & audio: Natural 50mm handheld smartphone lookbook aesthetic, crisp cotton fleece texture, consistent character proportions across every cut. Audio: Upbeat pop-chill TikTok beat with a crisp metallic zipper sound at 1s and soft street ambience. No dialogue, no on-screen text.
```

---

## Kịch bản 2: "Áo Đôi / Bestie Pick — Cặp Sáng Tối & Cổ Nâu Preppy"

* **Nhân vật:** Mẫu Nữ (`MODEL_NU.png`) + Mẫu Nam (`MODEL_NAM.png`)
* **Thứ tự ảnh truyền vào (`5 ảnh`):** `[1] MODEL_NU.png`, `[2] MODEL_NAM.png`, `[3] TK02.png`, `[4] TK05.png`, `[5] TK09.png`

### Storyboard (15 giây — 9:16)
* **[0–3s] Hook:** Góc trung cảnh đi ngang/ngược nhẹ rồi hai bạn cùng quay đầu mỉm cười tự nhiên trên phố cây xanh: Mẫu Nữ mặc **Trắng cổ nâu (`TK05`)**, Mẫu Nam mặc **Xanh đậm cổ nâu (`TK09`)**. *(Voice: "Đi với người yêu hay bạn thân mà chưa biết mặc gì cho đồng điệu?")*
* **[3–7s] Chi tiết cặp:** Ngồi cạnh nhau tại bàn cà phê ngoài trời (cự ly ngang ngực-vai giữ rõ mặt cả hai), zoom nhẹ qua 2 cổ áo nâu socola, khóa bạc và huy hiệu thêu `HEAVEN BOUTIQUE`. *(Voice: "Thử ngay cặp sweater cổ nâu Preppy này, 1 sáng 1 tối lên hình cực sang!")*
* **[7–12s] Biến thể cặp Denim (`TK02`):** Cắt sang cả hai đứng cạnh nhau (nửa thân trên tới ngang hông) trong cặp **Sáng – Tối cổ denim (`TK02`)** cười nói thoải mái. *(Voice: "Form rộng unisex nam nữ mặc đều tôn dáng, vải nỉ dày dặn đứng form.")*
* **[12–15s] CTA:** Hai bạn cùng mặc cặp cổ nâu dưới nắng chiều ấm, chỉ tay về góc trái màn hình. *(Voice: "Combo 2 chiếc trong giỏ hàng tiết kiệm hơn hẳn, rủ nửa kia chốt đơn ngay!")*

### Prompt Gemini Omni 1.2 Flash (15s, 9:16)
```text
Vertical 9:16 lifestyle couple fashion ad, 15 seconds total. Use all five provided images strictly as character and garment reference images rather than literal starting frames. Keep consistent facial identity and accurate natural head-to-shoulder proportions for the woman in the first image and the man in the second image across every shot, preserving their exact hairstyles and natural everyday Vietnamese features. Match the exact solid dark brown polo collars, silver half-zippers, horizontal chest seams, and "HEAVEN BOUTIQUE" shield crest embroidery from the fourth and fifth images, and the matching light-and-dark denim-collar pair from the third image.
[0-3s] Medium eye-level tracking shot (50mm lens) along a tree-lined autumn sidewalk: the woman from the first image wears the off-white brown-collar sweater from the fourth image, walking beside the man from the second image wearing the deep navy brown-collar sweater from the fifth image; both turn toward the camera with natural friendly smiles.
[3-7s] Medium close-up framing both hosts side-by-side at an outdoor cafe table, keeping both faces clear and well-proportioned while highlighting the contrast brown polo collars, gleaming silver zippers, and embroidered shield crests.
[7-12s] Clean lifestyle cut to a waist-up shot of the same woman and man wearing the light off-white and dark navy denim-collar sweater pair from the third image, showing comfortable oversized drape and ribbed cuffs.
[12-15s] Warm golden-hour two-shot back in the brown-collar pair; both look toward the camera, smile naturally, and gesture toward the bottom-left corner of the frame.
Style & audio: Warm golden-hour daylight, shallow depth of field, authentic TikTok couple vlog feel. Audio: Feel-good indie acoustic pop melody with soft cafe ambience. No dialogue, no on-screen text.
```

---

## Kịch bản 3: "Hack Dáng Gọn Eo Với Đường Viền Cong Sporty-Retro"

* **Nhân vật:** Mẫu Nữ (`MODEL_NU.png`) *(hoặc đổi sang `MODEL_NAM.png` nếu bạn muốn làm phiên bản nam; nếu muốn khóa nét mặt tối đa khi xoay người trước gương, có thể thêm `MODEL_NU_34.png` vào vị trí ảnh thứ 2 thành tổng 5 ảnh)*
* **Thứ tự ảnh truyền vào (`4 ảnh`):** `[1] MODEL_NU.png`, `[2] TK07.png`, `[3] TK06.png`, `[4] TK08.png`

### Storyboard (15 giây — 9:16)
* **[0–3s] Hook:** Cự ly trung-toàn thân (từ đầu gối lên) trước gương phòng thay đồ sáng sủa: Mẫu Nữ mặc **Đen cổ trắng có đường viền (`TK07`)**, dùng tay vuốt dọc theo 2 đường viền cong trắng hai bên hông. *(Voice: "Ai bảo mặc sweater nỉ rộng là nhìn bị tròn? Nhìn kỹ đường viền này đi!")*
* **[3–7s] Proof:** Tiến lại gần gương (ngang eo-hông) xoay nhẹ 3/4 để thấy đường gân cong ôm gọn thị giác, cổ trắng + nẹp khóa viền trắng và vai raglan gọn gàng. *(Voice: "Thiết kế 2 đường gân cong kéo gọn vòng eo, kết hợp vai raglan cực kỳ gọn vai.")*
* **[7–12s] 3 màu Sporty:** Búng tay chuyển mượt qua **Trắng cổ xanh viền tối (`TK06`)** rồi sang **Xanh đậm cổ trắng viền đỏ (`TK08`)**. *(Voice: "Có tận 3 phối màu sporty-retro: Đen cổ trắng, Trắng cổ xanh và Navy viền đỏ.")*
* **[12–15s] CTA:** Mẫu Nữ đứng góc trung cảnh ngang ngực-eo trong mẫu `TK08`, chỉnh nhẹ cổ áo rồi chỉ xuống góc trái dưới. *(Voice: "Form đẹp, phối viền độc quyền mà giá siêu mềm ở giỏ hàng góc trái nha!")*

### Prompt Gemini Omni 1.2 Flash (15s, 9:16)
```text
Vertical 9:16 mirror-try-on TikTok fashion ad, 15 seconds total. Use all four provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial likeness, natural skin texture, shoulder-length dark layered hair with wispy bangs, tiny lower-left jawline beauty mark, and accurate head-to-body proportions of the woman in the first image across all cuts. Faithfully preserve the raglan shoulder seams, contrast polo collar, contrast zipper placket trim, cursive left-chest embroidery, and the two curved contrast side-piping seams running down the front torso to the ribbed hem on each sweater.
[0-3s] Three-quarter length (head to mid-thigh) mirror shot in a bright clean dressing studio on a natural 50mm lens: the woman from the first image wears the charcoal-black sweater with cream-white collar and curved white side-piping from the second image, smoothly tracing one hand down the curved white piping line to show the slimming waist contour.
[3-7s] She steps slightly closer toward the mirror into a waist-up framing so her face remains natural and sharp while turning slightly side-to-side to highlight the contrast collar, white zipper placket trim, and raglan fit.
[7-12s] Beat-synced studio transitions: on a hand clap, her sweater switches cleanly to the off-white sweater with dark navy collar and dark curved piping from the third image; on the next beat, it switches to the deep navy sweater with crisp white collar and vibrant red curved side-piping from the fourth image.
[12-15s] Waist-up portrait shot in the navy white-collar red-piping sweater; she smiles naturally, adjusts the collar cleanly, and points toward the bottom-left corner of the frame.
Style & audio: Bright clean indoor studio daylight, sharp focus on curved piping lines and fleece drape, no wide-angle distortion. Audio: Punchy upbeat R&B hip-hop beat with crisp finger-snap and soft cloth-whoosh transitions. No dialogue, no on-screen text.
```

---

## Kịch bản 4: "Soi Cận Chất Vải & Bảng Màu Bán Chạy (Tối Ưu Giới Hạn 6 Ảnh)"

Để không vượt giới hạn **6 ảnh tham chiếu/lượt** của `gemini-omni-1.2-flash` khi đã có `MODEL_NU.png` + `MODEL_NAM.png`, bạn chọn 1 trong 2 phương án dưới đây:

### Phương án 4A (Khuyên dùng — Chạy 1 lượt 15s duy nhất, đúng 6/6 ảnh)
Chọn **4 phối màu đại diện cho cả 3 dòng** (`TK03` Cổ denim xám, `TK05` Cổ nâu trắng, `TK07` Đường viền đen, `TK10` Cổ denim đỏ) + `MODEL_NU.png` + `MODEL_NAM.png` = **6 ảnh**.

* **Thứ tự ảnh truyền vào (`6 ảnh`):** `[1] MODEL_NU.png`, `[2] MODEL_NAM.png`, `[3] TK03.png`, `[4] TK05.png`, `[5] TK07.png`, `[6] TK10.png`
* **Storyboard (15s):**
  * **[0–5s] Hook ASMR Cận Chất (chỉ tay + cận áo, giữ độ nét tối đa):** Macro bàn tay vuốt bề mặt nỉ dày của `TK03`, kéo nhẹ khóa kim loại half-zip, rồi lia sát cổ nâu + logo thêu khiên `HEAVEN BOUTIQUE` trên `TK05`. *(Voice: "Khoan lướt! Soi tận mắt chất nỉ dày và logo thêu chỉ nổi của em S10 này trước khi chốt đơn!")*
  * **[5–12s] Showcase nhanh 4 màu Nam – Nữ (cự ly waist-up):** Cắt nhịp mỗi ~1.7s luân phiên: Mẫu Nữ mặc `TK03` (Xám cổ denim) → Mẫu Nam mặc `TK07` (Đen cổ trắng viền) → Mẫu Nữ mặc `TK05` (Trắng cổ nâu) → Mẫu Nam hoặc Mẫu Nữ mặc `TK10` (Đỏ cổ denim). *(Voice: "Từ xám basic, đen viền sporty, trắng cổ nâu đến đỏ đô nổi bật — lên dáng nam nữ đều chuẩn!")*
  * **[12–15s] CTA:** Mẫu Nữ & Mẫu Nam đứng trước giá treo đầy đủ bộ sưu tập `S10` (mặc `TK10` & `TK05`), chỉ tay xuống giỏ hàng góc trái. *(Voice: "Đủ 8 phối màu trong giỏ hàng, ưng màu nào bấm đặt liền kẻo hết size!")*

#### Prompt Gemini Omni 1.2 Flash — Phương án 4A (15s, 9:16)
```text
Vertical 9:16 macro product quality and multi-colorway showcase ad, 15 seconds total. Use all six provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial identity, natural realistic proportions, and consistent features of the woman in the first image and the man in the second image whenever faces appear, and faithfully reproduce every collar texture, piping seam, zipper, and embroidered chest logo from the third through sixth images.
[0-5s] Extreme macro close-up on a sunlit wooden studio table (hands only, no faces): a hand gently strokes the dense soft cotton fleece of the light grey denim-collar sweater from the third image and pulls the metallic half-zipper, then pans cleanly across the brown collar and raised "HEAVEN BOUTIQUE" embroidered shield crest of the white brown-collar sweater from the fourth image.
[5-12s] Clean rhythmic waist-up lookbook cuts on a neutral 50mm lens in a bright studio: 5-6.8s the woman from the first image wears the light grey denim-collar sweater (third image); 6.8-8.6s the man from the second image wears the black white-collar curved-piping sweater (fifth image); 8.6-10.3s the woman wears the white brown-collar sweater (fourth image); 10.3-12s the man wears the burgundy-red denim-collar sweater (sixth image).
[12-15s] Warm waist-up two-shot in front of a tidy boutique clothing rack showing multiple S10 sweaters: the woman in the burgundy-red denim-collar sweater and the man in the white brown-collar sweater smile naturally and gesture toward the bottom-left corner.
Style & audio: Ultra-sharp commercial textile detail, true-to-life colors, zero facial distortion. Audio: Crisp ASMR fabric brush and zipper click during 0-5s, transitioning into a bright rhythmic upbeat electronic beat synced to the lookbook cuts from 5s onward. No dialogue, no on-screen text.
```

### Phương án 4B (Nếu muốn lên hình đủ cả 6 màu riêng biệt — Multi-turn Extension `8s + 7s = 15s`)
* **Lượt 1 (`--duration 8 --aspect-ratio 9:16`):** Truyền `MODEL_NU.png` + `TK03.png`, `TK05.png`, `TK06.png` (**4 ảnh**) → Macro chất vải `0–3s` + Mẫu Nữ mặc 3 tông sáng (`TK03`, `TK05`, `TK06`) từ `3–8s`.
* **Lượt 2 (`--previous-interaction-id <ID_luot_1> --duration 7 --aspect-ratio 9:16`, bỏ `--task`):** Truyền `MODEL_NAM.png` + `TK07.png`, `TK09.png`, `TK10.png` (**4 ảnh**) với prompt bắt đầu bằng `"Extend this video..."` → Nối liền sang Mẫu Nam mặc 3 tông đậm/nổi (`TK07`, `TK09`, `TK10`) + chốt đơn góc trái dưới, cho ra trọn vẹn **15 giây đủ 6 màu & 2 khuôn mặt đồng bộ**!

---

## Kịch bản 5: "Outfit Cuối Năm / Noel – Tết Nổi Bật Không Sến (GRWM 15s)"

* **Nhân vật:** Mẫu Nữ (`MODEL_NU.png` làm chính) + Mẫu Nam (`MODEL_NAM.png` đồng hành)
* **Thứ tự ảnh truyền vào (`5 ảnh`):** `[1] MODEL_NU.png`, `[2] MODEL_NAM.png`, `[3] TK10.png`, `[4] TK05.png`, `[5] TK08.png`

### Storyboard (15 giây — 9:16)
* **[0–3s] Hook:** Trong căn phòng có ánh đèn vàng ấm áp cuối năm, Mẫu Nữ mặc áo thun trắng cầm móc treo chiếc **Đỏ cổ xanh denim (`TK10`)** giơ trước ống kính rồi ném nhẹ tạo transition. *(Voice: "Đi chơi Noel hay Tết mà muốn mặc màu đỏ cho nổi nhưng không bị sến?")*
* **[3–7s] Outfit Đỏ Đô (`TK10`):** Chuyển cảnh mượt ra phố buổi tối có đèn lễ hội ấm: Mẫu Nữ đã mặc `TK10` phối chân váy kem hoặc quần jeans sáng màu, xoay nhẹ ở cự ly 3/4 thân trên khoe sắc đỏ đô trầm tôn da. *(Voice: "Chốt ngay em đỏ đô phối cổ denim này, tone đỏ trầm siêu tôn da trắng răng luôn!")*
* **[7–12s] Gợi ý thêm cho cả hai (`TK05` & `TK08`):** Cắt sang Mẫu Nữ mặc **Trắng cổ nâu (`TK05`)** cầm ly cacao ấm trong quán cà phê; cắt tiếp sang Mẫu Nam mặc **Xanh đậm cổ trắng viền đỏ (`TK08`)** dạo phố tối năng động. *(Voice: "Thích dịu nhẹ có trắng cổ nâu, còn bạn nam thích cá tính thì xanh navy viền đỏ quá hợp mùa lạnh.")*
* **[12–15s] CTA:** Quay lại Mẫu Nữ mặc `TK10` đỏ cổ xanh cười rạng rỡ dưới ánh đèn bokeh phố đêm, chỉ tay vào góc trái dưới. *(Voice: "Kho còn ít hàng chuẩn bị lễ, bấm giỏ hàng rinh ngay một em mặc đi chơi nha!")*

### Prompt Gemini Omni 1.2 Flash (15s, 9:16)
```text
Vertical 9:16 festive year-end Get-Ready-With-Me fashion ad, 15 seconds total. Use all five provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial identity, hairstyles, and natural everyday proportions of the woman in the first image and the man in the second image across all shots. Keep the exact burgundy-red sweater with dark denim collar and "RAINDROP" embroidery from the third image, the off-white brown-collar shield-crest sweater from the fourth image, and the deep navy sweater with white collar and red curved side-piping from the fifth image.
[0-3s] Medium waist-up shot in a cozy room with soft warm amber fairy lights: the woman from the first image wearing a plain grey crew-neck tee holds up the burgundy-red denim-collar sweater from the third image on a wooden hanger, smiling playfully before tossing it gently toward the lens for a transition.
[3-7s] Smooth match-cut to a medium-three-quarter shot on an evening festive street (50mm lens): the same woman now wears the burgundy-red denim-collar sweater styled with light-wash jeans as warm shop-window lights illuminate the rich wine-red fleece and indigo denim collar.
[7-12s] Cozy seasonal cuts: first, a waist-up cafe shot of the woman from the first image wearing the white brown-collar sweater from the fourth image while holding a warm ceramic mug; second, a waist-up night-walk street shot of the man from the second image wearing the deep navy white-collar red-piping sweater from the fifth image.
[12-15s] Medium portrait shot back with the woman from the first image in the burgundy-red denim-collar sweater under soft bokeh street lights; she waves warmly and points clearly to the bottom-left corner of the frame.
Style & audio: Warm festive lighting balanced with crisp true-to-life garment colors and natural facial proportions. Audio: Cozy upbeat festive jazz-pop beat with a soft sparkle transition sound at 3s and gentle evening street ambience. No dialogue, no on-screen text.
```

---

## 4. Cấu hình Batch JSON mới (`jobs.json` đồng bộ 2 mẫu gốc)

Đặt 2 ảnh gốc **`MODEL_NU.png`** và **`MODEL_NAM.png`** vào thư mục `00_MODELS/` (đã chuẩn hóa sẵn trong repo), sau đó chạy `--batch jobs.json` từ thư mục `products/S10-sweater-polo/`:

```json
[
  {
    "prompt": "Vertical 9:16 TikTok Shop fashion commercial, 15 seconds total. Use all five provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial identity, natural realistic facial proportions, and head-to-shoulder scale of the young Vietnamese woman in the first image (shoulder-length dark layered hair, wispy bangs, subtle tiny beauty mark near lower left jawline) and the young Vietnamese man in the second image (short casual dark hair, clean-shaven, friendly everyday features). Dress them naturally in the reference sweaters, preserving every textured dark denim polo collar with white contrast stitching, metallic half-zipper, horizontal chest seam, ribbed cuffs, and left-chest embroidery. [0-3s] Medium close-up shot (50mm natural lens) of the woman from the first image wearing the light heather grey denim-collar sweater from the third image; her hand smoothly zips down the half-zip collar to reveal a crisp white crew-neck tee layered underneath in warm studio daylight. [3-7s] Smooth pull-back to a natural waist-to-knee three-quarter lifestyle shot outside a sunlit cafe; she steps slightly forward in the same light grey sweater paired with light blue jeans, keeping her face sharp and naturally proportioned while showcasing the collar stitching and boxy drape. [7-12s] Beat-synced cuts: first cut to a waist-up shot of the man from the second image outdoors wearing the dark navy denim-collar sweater from the fourth image paired with charcoal trousers; second cut to a medium shot of the woman from the first image smiling brightly on a city sidewalk in the burgundy-red denim-collar sweater from the fifth image. [12-15s] Medium portrait shot back in the light grey denim-collar sweater; the woman from the first image smiles warmly at eye level and points toward the bottom-left corner of the frame. Style & audio: Natural 50mm handheld smartphone lookbook aesthetic, crisp cotton fleece texture, consistent character proportions across every cut. Audio: Upbeat pop-chill TikTok beat with a crisp metallic zipper sound at 1s and soft street ambience. No dialogue, no on-screen text.",
    "image": ["../../00_MODELS/MODEL_NU.png", "../../00_MODELS/MODEL_NAM.png", "assets/TK03.png", "assets/TK04.png", "assets/TK10.png"],
    "aspect_ratio": "9:16",
    "duration": 15,
    "resolution": "360p",
    "output": "media/s10_kb1_halfzip_2in1.mp4"
  },
  {
    "prompt": "Vertical 9:16 lifestyle couple fashion ad, 15 seconds total. Use all five provided images strictly as character and garment reference images rather than literal starting frames. Keep consistent facial identity and accurate natural head-to-shoulder proportions for the woman in the first image and the man in the second image across every shot, preserving their exact hairstyles and natural everyday Vietnamese features. Match the exact solid dark brown polo collars, silver half-zippers, horizontal chest seams, and \"HEAVEN BOUTIQUE\" shield crest embroidery from the fourth and fifth images, and the matching light-and-dark denim-collar pair from the third image. [0-3s] Medium eye-level tracking shot (50mm lens) along a tree-lined autumn sidewalk: the woman from the first image wears the off-white brown-collar sweater from the fourth image, walking beside the man from the second image wearing the deep navy brown-collar sweater from the fifth image; both turn toward the camera with natural friendly smiles. [3-7s] Medium close-up framing both hosts side-by-side at an outdoor cafe table, keeping both faces clear and well-proportioned while highlighting the contrast brown polo collars, gleaming silver zippers, and embroidered shield crests. [7-12s] Clean lifestyle cut to a waist-up shot of the same woman and man wearing the light off-white and dark navy denim-collar sweater pair from the third image, showing comfortable oversized drape and ribbed cuffs. [12-15s] Warm golden-hour two-shot back in the brown-collar pair; both look toward the camera, smile naturally, and gesture toward the bottom-left corner of the frame. Style & audio: Warm golden-hour daylight, shallow depth of field, authentic TikTok couple vlog feel. Audio: Feel-good indie acoustic pop melody with soft cafe ambience. No dialogue, no on-screen text.",
    "image": ["MODEL_NU.jpg", "MODEL_NAM.png", "TK02.png", "TK05.png", "TK09.png"],
    "aspect_ratio": "9:16",
    "duration": 15,
    "resolution": "360p",
    "output": "media/s10_kb2_couple_preppy.mp4"
  },
  {
    "prompt": "Vertical 9:16 mirror-try-on TikTok fashion ad, 15 seconds total. Use all four provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial likeness, natural skin texture, shoulder-length dark layered hair with wispy bangs, tiny lower-left jawline beauty mark, and accurate head-to-body proportions of the woman in the first image across all cuts. Faithfully preserve the raglan shoulder seams, contrast polo collar, contrast zipper placket trim, cursive left-chest embroidery, and the two curved contrast side-piping seams running down the front torso to the ribbed hem on each sweater. [0-3s] Three-quarter length (head to mid-thigh) mirror shot in a bright clean dressing studio on a natural 50mm lens: the woman from the first image wears the charcoal-black sweater with cream-white collar and curved white side-piping from the second image, smoothly tracing one hand down the curved white piping line to show the slimming waist contour. [3-7s] She steps slightly closer toward the mirror into a waist-up framing so her face remains natural and sharp while turning slightly side-to-side to highlight the contrast collar, white zipper placket trim, and raglan fit. [7-12s] Beat-synced studio transitions: on a hand clap, her sweater switches cleanly to the off-white sweater with dark navy collar and dark curved piping from the third image; on the next beat, it switches to the deep navy sweater with crisp white collar and vibrant red curved side-piping from the fourth image. [12-15s] Waist-up portrait shot in the navy white-collar red-piping sweater; she smiles naturally, adjusts the collar cleanly, and points toward the bottom-left corner of the frame. Style & audio: Bright clean indoor studio daylight, sharp focus on curved piping lines and fleece drape, no wide-angle distortion. Audio: Punchy upbeat R&B hip-hop beat with crisp finger-snap and soft cloth-whoosh transitions. No dialogue, no on-screen text.",
    "image": ["MODEL_NU.jpg", "TK07.png", "TK06.png", "TK08.png"],
    "aspect_ratio": "9:16",
    "duration": 15,
    "resolution": "360p",
    "output": "media/s10_kb3_sporty_piping.mp4"
  },
  {
    "prompt": "Vertical 9:16 macro product quality and multi-colorway showcase ad, 15 seconds total. Use all six provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial identity, natural realistic proportions, and consistent features of the woman in the first image and the man in the second image whenever faces appear, and faithfully reproduce every collar texture, piping seam, zipper, and embroidered chest logo from the third through sixth images. [0-5s] Extreme macro close-up on a sunlit wooden studio table (hands only, no faces): a hand gently strokes the dense soft cotton fleece of the light grey denim-collar sweater from the third image and pulls the metallic half-zipper, then pans cleanly across the brown collar and raised \"HEAVEN BOUTIQUE\" embroidered shield crest of the white brown-collar sweater from the fourth image. [5-12s] Clean rhythmic waist-up lookbook cuts on a neutral 50mm lens in a bright studio: 5-6.8s the woman from the first image wears the light grey denim-collar sweater (third image); 6.8-8.6s the man from the second image wears the black white-collar curved-piping sweater (fifth image); 8.6-10.3s the woman wears the white brown-collar sweater (fourth image); 10.3-12s the man wears the burgundy-red denim-collar sweater (sixth image). [12-15s] Warm waist-up two-shot in front of a tidy boutique clothing rack showing multiple S10 sweaters: the woman in the burgundy-red denim-collar sweater and the man in the white brown-collar sweater smile naturally and gesture toward the bottom-left corner. Style & audio: Ultra-sharp commercial textile detail, true-to-life colors, zero facial distortion. Audio: Crisp ASMR fabric brush and zipper click during 0-5s, transitioning into a bright rhythmic upbeat electronic beat synced to the lookbook cuts from 5s onward. No dialogue, no on-screen text.",
    "image": ["MODEL_NU.jpg", "MODEL_NAM.png", "TK03.png", "TK05.png", "TK07.png", "TK10.png"],
    "aspect_ratio": "9:16",
    "duration": 15,
    "resolution": "360p",
    "output": "media/s10_kb4_macro_6colors.mp4"
  },
  {
    "prompt": "Vertical 9:16 festive year-end Get-Ready-With-Me fashion ad, 15 seconds total. Use all five provided images strictly as character and garment reference images rather than literal starting frames. Maintain exact facial identity, hairstyles, and natural everyday proportions of the woman in the first image and the man in the second image across all shots. Keep the exact burgundy-red sweater with dark denim collar and \"RAINDROP\" embroidery from the third image, the off-white brown-collar shield-crest sweater from the fourth image, and the deep navy sweater with white collar and red curved side-piping from the fifth image. [0-3s] Medium waist-up shot in a cozy room with soft warm amber fairy lights: the woman from the first image wearing a plain grey crew-neck tee holds up the burgundy-red denim-collar sweater from the third image on a wooden hanger, smiling playfully before tossing it gently toward the lens for a transition. [3-7s] Smooth match-cut to a medium-three-quarter shot on an evening festive street (50mm lens): the same woman now wears the burgundy-red denim-collar sweater styled with light-wash jeans as warm shop-window lights illuminate the rich wine-red fleece and indigo denim collar. [7-12s] Cozy seasonal cuts: first, a waist-up cafe shot of the woman from the first image wearing the white brown-collar sweater from the fourth image while holding a warm ceramic mug; second, a waist-up night-walk street shot of the man from the second image wearing the deep navy white-collar red-piping sweater from the fifth image. [12-15s] Medium portrait shot back with the woman from the first image in the burgundy-red denim-collar sweater under soft bokeh street lights; she waves warmly and points clearly to the bottom-left corner of the frame. Style & audio: Warm festive lighting balanced with crisp true-to-life garment colors and natural facial proportions. Audio: Cozy upbeat festive jazz-pop beat with a soft sparkle transition sound at 3s and gentle evening street ambience. No dialogue, no on-screen text.",
    "image": ["MODEL_NU.jpg", "MODEL_NAM.png", "TK10.png", "TK05.png", "TK08.png"],
    "aspect_ratio": "9:16",
    "duration": 15,
    "resolution": "360p",
    "output": "media/s10_kb5_festive_grwm.mp4"
  }
]
```
