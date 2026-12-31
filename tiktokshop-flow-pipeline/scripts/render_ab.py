"""Make two local ad cuts with a single shared 12-second encoded body."""
from pathlib import Path

from flow_finish import ffmpeg, inspect
from flow_plan import policy, require
from flow_savings import font


def caption(text, out):
    from PIL import Image, ImageDraw

    canvas = Image.new("RGBA", (1080, 1920))
    draw = ImageDraw.Draw(canvas)
    for px in range(55, 31, -1):
        face = font(px, True)
        words = text.split()
        lines = [" ".join(words)]
        def width(line):
            return draw.textlength(line, font=face)
        if width(lines[0]) > 730 and len(words) > 1:
            options = [(" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words))]
            lines = min(options, key=lambda pair:max(map(width,pair)))
        if all(line and width(line) <= 730 for line in lines):
            break
    else:
        raise ValueError("Câu mở đầu quá dài để hiển thị an toàn.")
    y = 1390
    draw.rounded_rectangle((90, y-104, 900, y+104), radius=32, fill=(12,38,34,228))
    for n, line in enumerate(lines):
        draw.text((495, y + (n-(len(lines)-1)/2)*72), line, font=face, anchor="mm", fill="white")
    canvas.save(out)


def render_pair(source: Path, hooks: dict, work: Path):
    meta = inspect(source)
    require(abs(meta["duration_sec"] - 15) <= .25, "Bản thử cần nguồn 15 giây, sai số tối đa 0,25 giây.")
    require(abs(meta["video_start"]) < .1 and
            (not meta["has_audio"] or abs(meta["audio_start"] - meta["video_start"]) < .1),
            "Cần căn lại thời gian âm thanh và hình ảnh trước khi thử.")
    policy(list(hooks.items()))
    encode = ("-an", "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "17",
              "-g", "90", "-bf", "0", "-pix_fmt", "yuv420p", "-video_track_timescale", "30000")
    normalize = "setpts=PTS-STARTPTS,fps=30,tpad=stop_mode=clone:stop_duration=0.3,"
    scale = "setpts=PTS-STARTPTS,scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p"
    tail = work / "body.mp4"
    ffmpeg("-n", "-i", source, "-vf", normalize+"trim=start_frame=90:end_frame=450,"+scale,
           *encode, tail, timeout=240)
    require(int(inspect(tail)["frames"]) == 360, "Không đủ 12 giây hình ảnh cho thân bài.")
    result = {}
    for arm in ("A","B"):
        png, head = work / f"{arm}.png", work / f"head-{arm}.mp4"
        caption(hooks[arm], png)
        graph = f"[0:v]{normalize}trim=end_frame=90,{scale}[base];[base][1:v]overlay=0:0[out]"
        ffmpeg("-n", "-i", source, "-i", png, "-filter_complex", graph, "-map", "[out]",
               "-frames:v", "90", *encode, head, timeout=120)
        manifest = work / f"{arm}.txt"
        require(int(inspect(head)["frames"]) == 90, "Không đủ 3 giây mở đầu.")
        manifest.write_text(f"file '{head.name}'\nduration 3.000\nfile '{tail.name}'\n", encoding="ascii")
        final = work / f"{arm}.mp4"
        sound = (["-map", "1:a:0", "-af", "apad", "-c:a", "aac", "-b:a", "192k"]
                 if meta["has_audio"] else [])
        ffmpeg("-n", "-f", "concat", "-safe", "1", "-i", manifest, "-i", source, "-map", "0:v:0",
               "-c:v", "copy", *sound, "-t", "15", "-movflags", "+faststart", final, timeout=120)
        check = inspect(final)
        require((check["width"], check["height"], int(check["frames"])) == (1080,1920,450) and
                check["has_audio"] == meta["has_audio"] and abs(check["duration_sec"]-15)<.08,
                "Hãy kiểm tra thời lượng và âm thanh của cặp A/B.")
        result[arm] = final, check
    return result
