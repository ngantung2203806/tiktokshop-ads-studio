"""Mix an approved voice take and optional caption graphics in one local FFmpeg pass."""
from __future__ import annotations

from pathlib import Path

from flow_finish import ffmpeg, inspect
from flow_plan import require, sha256_file
from flow_savings import card, font


def caption(text, target, closing=False):
    """A compact, balanced two-line label. Only pixels, never user text, enter the filter graph."""
    from PIL import Image, ImageDraw
    words = text.split()
    for size in range(44 if closing else 54, 31, -2):
        face = font(size, True)
        lines = [text]
        if face.getlength(text) > 760:
            if closing and size > 38:
                continue
            options = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
            if not options:
                continue
            lines = min(options, key=lambda pair: max(face.getlength(line) for line in pair))
        width = int(max(face.getlength(line) for line in lines)) + 60
        if width <= 820:
            break
    else:
        raise ValueError("Dòng phụ đề quá rộng. Hãy rút gọn lời thoại.")
    height = 36 + len(lines) * (size + 14)
    if closing:
        # Cover the existing 800 × 114 CTA on a Flow Studio card while the spoken CTA is visible.
        width, height = 820, 144
    panel = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle((0, 0, width-1, height-1), radius=60 if closing else 25,
                           fill="#113932" if closing else (8, 21, 21, 220))
    for i, line in enumerate(lines):
        left, top, right, bottom = draw.textbbox((0, 0), line, font=face)
        y = height/2 + (i + .5 - len(lines)/2)*(size+14)
        draw.text(((width-left-right)/2, y-(bottom+top)/2), line,
                  fill="#cbf9d9" if closing else "white", font=face)
    panel.save(target)


def render(source, task, voice, cues, folder, bed, captions):
    """Normalize 9:16 video to 450 frames. A 10s source uses the approved product photo for the last 5s."""
    require(type(bed) is int and 0 <= bed <= 50 and type(captions) is bool, "Kiểm tra tiếng nền và phụ đề.")
    info = inspect(source)
    duration = info["duration_sec"]
    short = abs(duration-10) <= .5
    require(short or abs(duration-15) <= .5, "Chọn MP4 dọc dài 10 hoặc 15 giây.")
    require(1 <= info["fps"] <= 60 and max(info["width"], info["height"]) <= 4096,
            "Chọn video tối đa 4K, 60 hình/giây.")
    length = 10 if short else 15
    inputs = ["-i", source.resolve(), "-i", voice.resolve()]
    graph = [f"[0:v:0]setpts=(PTS-STARTPTS)*{length/duration:.8f},fps=30,"
             f"scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=1,"
             f"trim=end_frame={length*30}[clip]"]
    picture = "clip"
    stream = 2
    if short:
        outro = task["outro"]
        ref = task["inputs"][outro["image_index"]]
        path = Path(ref["path"])
        require(sha256_file(path) == ref["sha256"], "Ảnh kết đã thay đổi. Hãy xem lại kịch bản.")
        image = folder / "card.png"
        card(path, outro["name"], outro["product"], image, outro["caption"])
        inputs.extend(["-loop", "1", "-framerate", "30", "-i", image])
        graph.extend(["[2:v]setsar=1,format=yuv420p,trim=end_frame=150,fade=t=in:d=0.18[endcard]",
                      "[clip][endcard]concat=n=2:v=1:a=0[base]"])
        picture, stream = "base", 3
    if captions:
        for i, cue in enumerate(cues):
            file = folder / f"caption-{i}.png"
            closing = cue["scene"] == 2
            caption(cue["text"], file, closing)
            inputs.extend(["-i", file])
            position = "x=95:y=1405" if closing else "x=490-w/2:y=1500-h"
            graph.append(f"[{picture}][{stream+i}:v]overlay={position}:"
                         f"enable='gte(t,{cue['start']})*lt(t,{cue['end']})'[sub{i}]")
            picture = f"sub{i}"
    graph.append("[1:a:0]loudnorm=I=-16:TP=-1.8:LRA=7,aresample=48000,"
                 "aformat=channel_layouts=stereo,apad,atrim=duration=15[voice]")
    sound = "voice"
    if bed and info["has_audio"]:
        graph.extend([f"[0:a:0]asetpts=PTS-STARTPTS,aresample=48000,atempo={duration/length:.8f},"
                      f"volume={bed/100:.2f},afade=t=out:st={length-.4:.1f}:d=0.4,apad,atrim=duration=15[bed]",
                      "[voice][bed]amix=inputs=2:duration=first:normalize=0,"
                      "alimiter=limit=0.94:level=0:latency=1[mix]"])
        sound = "mix"
    out = folder / "narrated.mp4"
    ffmpeg("-n", "-filter_complex_threads", "2", *inputs, "-filter_complex", ";".join(graph),
           "-map", f"[{picture}]", "-map", f"[{sound}]", "-map_metadata", "-1", "-t", "15",
           "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "17",
           "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
           "-movflags", "+faststart", out, timeout=240)
    result = inspect(out)
    require(result["has_audio"] and abs(result["duration_sec"] - 15) <= .08 and
            (result["width"], result["height"], int(result["frames"] or 0)) == (1080, 1920, 450),
            "Cần kiểm tra lại thời lượng và tiếng của video.")
    return out, result
