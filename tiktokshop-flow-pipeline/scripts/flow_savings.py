"""Produce a 10 s Flow shot and either a real product card or a 5 s Extend action."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import tempfile

# Spoken copy is for the editor. D retains the source ASMR.
STORIES = {
    "S05": [
        ("Lên đèn với áo đen", "Áo đen đi tiệc có bị chìm?", "Nhìn kỹ phần viền bện và những sợi ánh kim khi vai áo bắt sáng."),
        ("Cặp đôi diện đồ đen", "Hai người cùng mặc đen, phối sao cho khác?", "Một người cài nút, một người khoác mở. Cùng thử dưới ánh đèn tối nhé."),
        ("Thử dáng áo trước gương", "Muốn mặc lịch sự mà không cần vest?", "Cổ tròn, vai đứng và gấu ngang hông. Nhìn nghiêng để xem dáng áo."),
        ("Âm thanh và bề mặt dạ", "Cận cảnh sợi ánh kim", "Lướt tay theo viền bện, nghe tiếng cài nút áo."),
        ("Thay áo trước buổi hẹn", "Từ áo thun đến một buổi hẹn tối.", "Khoác thêm áo dạ viền bện, chỉnh nhẹ cổ tay rồi bước ra phố."),
    ],
    "S09": [
        ("Mặc mở hay kéo kín?", "Một chiếc áo, hai cách mặc.", "Khoác mở trên áo thun trắng rồi kéo khóa bạc lên. Bạn chọn cách nào?"),
        ("Phối màu khi đi cùng nhau", "Đen, nâu hay be cho buổi hẹn?", "Đặt hai tông màu cạnh nhau để xem sắc nào hợp với bạn hơn."),
        ("Xem dáng áo ngang hông", "Sợ áo khoác quá dài?", "Xem phần gấu ở góc chính diện và khi xoay người, rồi so với chiếc áo bạn hay mặc."),
        ("Soi vân da và khóa bạc", "Cận cảnh bề mặt vân da", "Kéo khóa bạc, chạm nút bấm và lướt qua ba tông màu."),
        ("Chọn màu trước khi ra phố", "Hôm nay mặc màu nâu hay be?", "Phối cùng áo thun sáng màu. Đổi góc nhìn để thấy rõ dáng áo khi bước đi."),
    ],
    "S10": [
        ("Hai kiểu cổ trong một lần kéo", "Thay đổi dáng cổ áo bằng một lần kéo khóa.", "Nhìn gần đường chỉ trên cổ denim, rồi lùi lại để xem dáng phối cùng quần jeans."),
        ("Hai tông màu cho cặp đôi", "Trắng hay xanh đậm cho buổi cà phê?", "Cùng một kiểu cổ nâu, hai tông áo khác nhau. Nhìn gần phần thêu trên ngực nhé."),
        ("Nhìn đường viền từ góc nghiêng", "Bạn thích áo tối màu với cổ trắng?", "Xoay nhẹ trước gương để nhìn đường viền chạy dọc từ vai xuống thân áo."),
        ("Cận chất vải và bảng màu", "Nghe tiếng khóa kéo", "Chạm mặt vải, theo đường thêu rồi chuyển sang các phối màu."),
        ("Áo đỏ cho buổi tối", "Thử một chút đỏ rượu cho tối nay.", "Phối cổ denim với quần jeans sáng màu. Nhìn lại màu áo dưới ánh đèn phố."),
    ],
}
CTA = "Chạm giỏ hàng để xem màu và bảng size"
CUTS = {
    "A": "Hold on the main product feature and show the full fit in one steady shot.",
    "B": "Keep both people in view, sharing a natural glance. Maintain the current outfits.",
    "C": "Turn gently to a three-quarter angle, then hold the hem and silhouette in clear view.",
    "D": "Keep the shot tight on the actual fabric and finish with the existing product in focus.",
    "E": "Continue the same outing. Pause with the garment in clear view and a relaxed expression.",
}


def adapt(tasks, code, method):
    from flow_plan import omni_price, policy, require
    require(method in ("photo", "extend") and code in STORIES, "Chế độ tiết kiệm hỗ trợ S05, S09 và S10.")
    result, warnings = [], []
    for source in tasks:
        variant = source["id"][-1]
        number = "ABCDE".index(variant)
        title, hook, body = STORIES[code][number]
        require(source["duration"] == 15 and source["resolution"] == "360p",
                "Cần kịch bản gốc 15 giây ở chế độ 360p.")
        # Use the original model/garment bindings and first shots, never the old 15 s timeline.
        parts = re.split(r"\[\d+[–-]\d+s\]", source["prompt"])
        require(len(parts) >= 4 and "15 seconds" in parts[0], "Không nhận ra mốc cảnh trong prompt gốc.")
        intro = parts[0].replace("15 seconds", "10 seconds").strip()
        second = parts[2].strip()
        if code == "S10" and variant == "D":
            second = ("Show the woman in the light grey sweater from the third image, then the man "
                      "wearing the black sweater from the fifth image. Match cuts at chest height.")
        sound = ("Only tactile fabric and fastening sounds. No voice or music." if variant == "D"
                 else "Natural ambient sound. No dialogue, no music.")
        prompt = (f"{intro} [0–4s] {parts[1].strip()} [4–10s] {second} "
                  f"End with a steady hold. {sound} No captions, UI or on-screen text.")
        refs = [i for i, ref in enumerate(source["inputs"]) if "MODEL_" not in Path(ref["path"]).name.upper()]
        require(refs, "Không có ảnh sản phẩm để kết video.")
        # Pick a clean product flat among this job's inputs, not a face, poster or close-up.
        photo = next((i for i in refs if re.search(r"-SP0[123]-", Path(source["inputs"][i]["path"]).name)), refs[0])
        vi = [dict(start=a, end=b, text=t, voiceover_vi="" if variant == "D" else t)
              for a, b, t in ((0, 4, hook), (4, 10, body), (10, 15, CTA))]
        warnings.extend(policy([(source["id"], t) for t in (prompt, title, hook, body, CTA)]))
        stem = Path(source["output"]).stem
        job = dict(source, prompt=prompt, duration=10, output=stem+"-10s.mp4",
                   estimated_credits=omni_price(10, "360p"), title=title, scenes_vi=vi)
        if method == "photo":
            job["outro"] = dict(seconds=5, image_index=photo, caption=CTA, product=code,
                                output=stem+"-15s.mp4")
        result.append(job)
        if method == "extend":
            continuation = (f"Continue the selected shot for five seconds, preserving the same people, "
                            f"garments, colors and lighting. {CUTS[variant]} {sound} No text, captions or UI.")
            result.append(dict(id=job["id"]+"-EXT", mode="Extend", model=job["model"],
                               source_id=job["id"], duration=5, output_duration=15, inputs=[],
                               resolution="360p", estimated_credits=omni_price(5, "360p"), prompt=continuation,
                               output=stem+"-15s.mp4"))
    return result, warnings


def font(px, bold=False):
    from PIL import ImageFont
    for face in (("segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf") if bold
                 else ("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf")):
        try:
            return ImageFont.truetype(face, px)
        except OSError:
            pass
    raise ValueError("Cần phông Segoe UI, DejaVu Sans hoặc Arial để hiển thị tiếng Việt.")


def card(photo, name, code, out, caption=CTA):
    """Typeset the closing frame with the source photo, inside the shop safe zone."""
    from PIL import Image, ImageDraw, ImageOps

    canvas = Image.new("RGB", (1080, 1920), "#f7f6f1")
    draw = ImageDraw.Draw(canvas)
    dark = "#162f2c"
    draw.text((105, 318), f"{code}   /   BỘ SƯU TẬP", fill=dark, font=font(32, True))
    draw.line((108, 385, 902, 385), fill="#a1b0aa", width=2)
    draw.rounded_rectangle((105, 425, 905, 1225), radius=42, fill="white")
    with Image.open(photo) as source:
        img = ImageOps.contain(source.convert("RGBA"), (760, 760), Image.Resampling.LANCZOS)
        canvas.paste(img, (505-img.width//2, 825-img.height//2), img)
    size = 53
    while draw.textlength(name, font=font(size, True)) > 804 and size > 28:
        size -= 1
    lines = [""]
    face = font(size, True)
    for word in name.split():
        if draw.textlength((lines[-1]+" "+word).strip(), font=face) > 795 and lines[-1]:
            lines.append("")
        for char in (" " if lines[-1] else "") + word:
            if draw.textlength(lines[-1]+char, font=face) > 795:
                lines.append("")
            lines[-1] += char
    draw.multiline_text((505, 1320), "\n".join(lines), font=face, fill=dark, anchor="mm", align="center")
    draw.rounded_rectangle((105, 1420, 905, 1534), radius=57, fill=dark)
    draw.text((505, 1473), caption, font=font(35, True), fill="white", anchor="mm")
    canvas.save(out)


def join(clip, photo, code, output, *, name=None, caption=CTA):
    from flow_finish import ffmpeg, inspect
    from flow_plan import get_product, require
    info = inspect(clip)
    require(abs(info["duration_sec"] - 10) <= .5, "Chọn clip Flow dài 10 giây.")
    require(output.suffix.lower() == ".mp4" and not output.exists(), "Cần tên MP4 mới.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        still = Path(tmp) / "outro.png"
        card(photo, name or get_product(code)["name"], code, still, caption)
        graph = ("[0:v]setpts=PTS-STARTPTS,fps=30,scale=1080:1920:flags=lanczos,setsar=1,"
                 "tpad=stop_mode=clone:stop_duration=1,trim=end_frame=300,format=yuv420p[first];"
                 "[1:v]setsar=1,format=yuv420p,trim=end_frame=150,fade=t=in:d=0.18[card];"
                 "[first][card]concat=n=2:v=1:a=0[out]")
        sound = (["-map", "0:a:0", "-af", "asetpts=PTS-STARTPTS,afade=t=out:st=9.4:d=0.6,apad",
                  "-c:a", "aac", "-b:a", "192k"] if info["has_audio"] else [])
        ffmpeg("-n", "-i", clip.resolve(), "-loop", "1", "-framerate", "30", "-i", still,
               "-filter_complex", graph, "-map", "[out]", *sound, "-t", "15", "-r", "30", "-c:v",
               "libx264", "-preset", "fast", "-crf", "17", "-movflags", "+faststart", output.resolve())
    result = inspect(output)
    require((result["width"], result["height"], int(result["frames"])) == (1080, 1920, 450)
            and result["has_audio"] == info["has_audio"] and abs(result["duration_sec"]-15) < .08,
            "Cần kiểm tra lại bản ghép 15 giây.")
    return result


if __name__ == "__main__":
    from flow_plan import product_tasks
    p = argparse.ArgumentParser(description="Ghép 10 giây Flow và thẻ ảnh sản phẩm 5 giây.")
    p.add_argument("sku", choices=STORIES)
    p.add_argument("variant", choices=list("ABCDE"))
    p.add_argument("clip", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    jobs, _ = adapt(product_tasks(args.sku, args.variant, "360p")[0], args.sku, "photo")
    task = jobs[0]
    photo = Path(task["inputs"][task["outro"]["image_index"]]["path"])
    print(join(args.clip, photo, args.sku, args.output)["path"])
