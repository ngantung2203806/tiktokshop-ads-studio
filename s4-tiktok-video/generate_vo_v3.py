import asyncio
import json
import os
import edge_tts

VOICE = "vi-VN-HoaiMyNeural"
RATE = "+8%"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work_v3", "vo")

LINES = [
    ("v3_seg1_hook", "Con trai mặc áo tay dài sao cho nhìn vừa cuốn, vừa trẻ mà không bị cứng nhắc? Bí quyết nằm ở phom áo loang tie-dye này nè."),
    ("v3_seg2_collar", "Điểm tinh tế nhất là phần cổ khoét chữ V nhỏ vừa phải, tạo cảm giác phần cổ thoáng và gọn gàng hơn hẳn áo cổ tròn truyền thống."),
    ("v3_seg3_texture", "Họa tiết loang xám được xử lý rất hài hòa, nhìn gần có chiều sâu mà nhìn xa vẫn lịch sự, không sợ kén người mặc."),
    ("v3_seg4_cargo", "Đi cà phê hay dạo phố cuối tuần, chỉ cần phối bản đen xám với quần túi hộp và giày thể thao trắng là nhìn năng động liền."),
    ("v3_seg5_smart", "Còn hôm nào đi làm hay đi hẹn hò, kết hợp cùng quần tây ống rộng và giày da lại ra ngay vẻ điềm đạm, nam tính."),
    ("v3_seg6_form", "Dáng áo rộng vai trễ vừa vặn nên nhìn góc nghiêng rất gọn người, cử động cả ngày vẫn thoải mái."),
    ("v3_seg7_cta", "Mẫu này có hai tông Kem Xám sáng da và Đen Xám cá tính, bảng size từ M đến 5XL. Mình gắn sẵn ở giỏ hàng góc trái để mọi người tiện đối chiếu số đo nha."),
]


async def synth_one(seg_id: str, text: str) -> dict:
    mp3_path = os.path.join(OUT_DIR, f"{seg_id}.mp3")
    if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1000:
        print(f"Skipping existing {seg_id}", flush=True)
        return {"id": seg_id, "text": text, "mp3": mp3_path}

    for attempt in range(6):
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
            print(f"Attempt {attempt+1} failed for {seg_id}: {e}", flush=True)
            await asyncio.sleep(2 + attempt * 2)
    raise RuntimeError(f"Failed all attempts for {seg_id}")


async def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = []
    for seg_id, text in LINES:
        info = await synth_one(seg_id, text)
        results.append(info)
        print(f"Ready {seg_id}", flush=True)
        await asyncio.sleep(1.3)
    meta_path = os.path.join(OUT_DIR, "vo_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"Saved metadata to {meta_path}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
