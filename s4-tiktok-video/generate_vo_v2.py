import asyncio
import json
import os
import edge_tts

VOICE = "vi-VN-NamMinhNeural"
RATE = "+10%"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work_v2", "vo")

LINES = [
    ("v2_seg1_hook", "Tủ đồ toàn áo trơn nhìn hơi an toàn quá rồi, thử đổi gió sang em tay dài loang tie-dye này xem sao."),
    ("v2_seg2_detail", "Ăn tiền ở đúng hai điểm: cổ khoét chữ V gọn gàng giúp thoáng cổ hơn hẳn, cộng thêm vệt loang xám có chiều sâu, mặc lên có gu liền mà không hề rối mắt."),
    ("v2_seg3_vibe1", "Bản đen xám này đúng kiểu cân mọi cuộc hẹn. Đi làm hay đi date muốn chỉn chu, cứ ghép cùng quần tây ống rộng với giày da."),
    ("v2_seg4_form", "Nhìn góc nghiêng mới thấy rõ form rộng vai trễ nó rủ đẹp cỡ nào, che khuyết điểm dáng tốt mà mặc cả ngày vẫn siêu thoải mái."),
    ("v2_seg5_vibe2", "Cuối tuần thích bụi bặm, năng động hơn? Đổi sang quần túi hộp với sneaker trắng là ra ngay chất streetwear."),
    ("v2_seg6_kem", "Còn anh em nào mê tone sáng, mặc tôn da nhẹ nhàng đi học hay ngồi cà phê, thì chốt ngay bản kem xám cực sáng khung hình này."),
    ("v2_seg7_cta", "Cả hai màu đều đủ size từ M tới tận 5XL cho anh em dễ chọn. Bấm giỏ hàng góc trái xem bảng số đo và chọn đúng màu hợp gu bạn nha!"),
]


async def synth_one(seg_id: str, text: str) -> dict:
    mp3_path = os.path.join(OUT_DIR, f"{seg_id}.mp3")
    if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1000:
        print(f"Skipping existing {seg_id}")
        return {"id": seg_id, "text": text, "mp3": mp3_path}

    for attempt in range(5):
        try:
            communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
            tmp_mp3 = mp3_path + ".tmp"
            with open(tmp_mp3, "wb") as f:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
            os.replace(tmp_mp3, mp3_path)
            return {"id": seg_id, "text": text, "mp3": mp3_path}
        except Exception as e:
            print(f"Attempt {attempt+1} failed for {seg_id}: {e}")
            await asyncio.sleep(2 + attempt * 2)
    raise RuntimeError(f"Failed all attempts for {seg_id}")


async def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = []
    for seg_id, text in LINES:
        info = await synth_one(seg_id, text)
        results.append(info)
        print(f"Ready {seg_id}")
        await asyncio.sleep(1.2)
    meta_path = os.path.join(OUT_DIR, "vo_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"Saved metadata to {meta_path}")


if __name__ == "__main__":
    asyncio.run(main())
