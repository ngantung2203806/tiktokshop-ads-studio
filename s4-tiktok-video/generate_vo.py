import asyncio
import json
import os
import edge_tts

VOICE = "vi-VN-NamMinhNeural"
RATE = "+8%"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "vo")

LINES = [
    ("seg1_hook", "Anh em mặc áo trơn mãi thấy nhạt, thì thử ngay form áo tay dài loang tie-dye này."),
    ("seg2_collar", "Điểm mình ưng nhất là phần cổ khoét chữ V nhỏ gọn, thoáng cổ mà vẫn đứng dáng, thêm họa tiết loang xám rất có chiều sâu."),
    ("seg3_style1", "Bản đen xám cực kỳ dễ lên đồ. Đi chơi năng động chỉ cần ghép quần túi hộp với sneaker trắng."),
    ("seg4_style2", "Còn đi làm hay hẹn hò gọn gàng hơn, đổi sang quần tây ống rộng với giày da là ra ngay vibe khác."),
    ("seg5_kem", "Bạn nào thích sáng da, nhẹ nhàng hơn thì chọn bản kem xám. Form dáng rộng vai trễ nên mặc đi học hay cà phê đều thoải mái."),
    ("seg6_cta", "Áo có đủ size từ M đến tận 5XL cho anh em dễ chọn. Bấm vào giỏ hàng góc trái để xem bảng size và ưu đãi hiện tại nha."),
]


async def synth_one(seg_id: str, text: str) -> dict:
    mp3_path = os.path.join(OUT_DIR, f"{seg_id}.mp3")
    srt_path = os.path.join(OUT_DIR, f"{seg_id}.srt")
    if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1000 and os.path.exists(srt_path):
        print(f"Skipping existing {seg_id}")
        return {
            "id": seg_id,
            "text": text,
            "mp3": mp3_path,
            "srt": srt_path,
            "boundaries": [],
        }

    for attempt in range(5):
        try:
            communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
            submaker = edge_tts.SubMaker()
            boundaries = []
            tmp_mp3 = mp3_path + ".tmp"
            with open(tmp_mp3, "wb") as f:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                        submaker.feed(chunk)
                        boundaries.append({
                            "type": chunk["type"],
                            "offset_s": chunk["offset"] / 10_000_000.0,
                            "duration_s": chunk["duration"] / 10_000_000.0,
                            "text": chunk["text"],
                        })
            os.replace(tmp_mp3, mp3_path)
            with open(srt_path, "w", encoding="utf-8") as sf:
                sf.write(submaker.get_srt())
            return {
                "id": seg_id,
                "text": text,
                "mp3": mp3_path,
                "srt": srt_path,
                "boundaries": boundaries,
            }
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
