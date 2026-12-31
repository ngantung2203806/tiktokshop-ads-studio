import json
import math
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work")
CLIPS_DIR = os.path.join(WORK, "clips")
OUT_DIR = os.path.join(ROOT, "output")
ASSETS = os.environ.get("S4_ASSETS_DIR", os.path.join(ROOT, "assets"))

os.makedirs(CLIPS_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

FPS = 30
XFADE = 0.22  # transition overlap between clips


def run(cmd):
    subprocess.run(cmd, check=True)


def compute_timeline():
    with open(os.path.join(WORK, "audio_timeline.json"), "r", encoding="utf-8") as f:
        audio_meta = json.load(f)

    segs = audio_meta["segments"]
    # Exact VO placement: lead 0.12s, 0.22s gap between segments, 0.45s tail
    t = 0.12
    vo_events = []
    for s in segs:
        start = round(t, 3)
        end = round(t + s["duration"], 3)
        vo_events.append({**s, "start": start, "end": end})
        t = end + 0.22
    total_dur = round(t + 0.35, 3)

    # Map the 6 VO segments to 10 visual clips with exact xfade-compensated durations
    # Clip boundaries in final timeline:
    b0 = 0.00
    b1 = round(vo_events[0]["end"] + 0.11, 3)                    # end seg1
    b2 = round(vo_events[1]["start"] + vo_events[1]["duration"] * 0.52, 3)  # mid seg2
    b3 = round(vo_events[1]["end"] + 0.11, 3)                    # end seg2
    b4 = round(vo_events[2]["start"] + vo_events[2]["duration"] * 0.44, 3)  # mid seg3
    b5 = round(vo_events[2]["end"] + 0.11, 3)                    # end seg3
    b6 = round(vo_events[3]["end"] + 0.11, 3)                    # end seg4
    # Cap clip7 (2.mp4) at ~4.8s so it matches 5.03s source without stretching
    b7 = round(min(b6 + 4.80, vo_events[4]["start"] + vo_events[4]["duration"] * 0.72), 3)
    b8 = round(vo_events[4]["end"] + 0.11, 3)                    # end seg5
    b9 = round(vo_events[5]["start"] + vo_events[5]["duration"] * 0.46, 3)  # mid seg6
    b10 = total_dur

    bounds = [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10]
    clips = []
    for i in range(10):
        vis_dur = bounds[i + 1] - bounds[i]
        # With xfade of XFADE between clips, each clip except the last needs +XFADE overlap
        src_dur = round(vis_dur + (XFADE if i < 9 else 0.0), 3)
        clips.append({
            "index": i + 1,
            "start": bounds[i],
            "end": bounds[i + 1],
            "vis_dur": round(vis_dur, 3),
            "render_dur": src_dur,
        })
    return vo_events, clips, total_dur


def render_video_clip(src_mp4: str, out_mp4: str, dur: float, mode: str):
    """Render dynamic 1080x1920@30fps clip from motion mp4, removing corner watermark cleanly."""
    frames = max(1, int(round(dur * FPS)))
    # Remove tiny bottom-right Gemini star watermark on 720x1280 (if present) + subtle 94% clean crop
    is_motion1 = os.path.basename(src_mp4) == "1.mp4"
    delogo = "delogo=x=642:y=1198:w=66:h=68," if is_motion1 else ""
    base_crop = "crop=iw*0.93:ih*0.93:iw*0.035:ih*0.03"
    if mode == "push_in":
        z_expr = f"1.0+0.07*(on/{frames})"
    else:  # pull_out
        z_expr = f"1.07-0.07*(on/{frames})"

    vf = (
        f"{delogo}"
        f"{base_crop},"
        f"fps={FPS},"
        f"scale=2160:3840:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={FPS},"
        f"eq=contrast=1.03:saturation=1.05,"
        f"format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-i", src_mp4,
        "-vf", vf,
        "-t", f"{dur:.3f}",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        out_mp4
    ]
    run(cmd)


def render_portrait_ken_burns(src_img: str, out_mp4: str, dur: float, z_start: float, z_end: float,
                              x_start: float, x_end: float, y_start: float, y_end: float,
                              is_4_5: bool = False):
    """Render silky-smooth Ken Burns motion on 9:16 or 4:5 portrait photos at 1080x1920@30fps."""
    frames = max(2, int(round(dur * FPS)))
    # Ease in-out progress p in [0,1]
    p = f"(0.5-0.5*cos(PI*min(on/{frames-1},1)))"
    z_expr = f"({z_start}+({z_end - z_start})*{p})"
    # x_norm, y_norm represent center point (0..1) of the zoomed window
    cx = f"({x_start}+({x_end - x_start})*{p})"
    cy = f"({y_start}+({y_end - y_start})*{p})"

    pre = "crop=ih*9/16:ih:(iw-ih*9/16)/2:0," if is_4_5 else ""
    vf = (
        f"{pre}"
        f"scale=2160:3840:flags=lanczos,"
        f"zoompan=z='{z_expr}':"
        f"x='max(0,min(iw-iw/zoom, iw*{cx}-(iw/zoom/2)))':"
        f"y='max(0,min(ih-ih/zoom, ih*{cy}-(ih/zoom/2)))':"
        f"d={frames}:s=1080x1920:fps={FPS},"
        f"eq=contrast=1.03:saturation=1.04,"
        f"format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-i", src_img,
        "-vf", vf,
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        out_mp4
    ]
    run(cmd)


def render_card_showcase(src_img: str, out_mp4: str, dur: float, z_start: float, z_end: float):
    """Render 4:5 ad graphic card smoothly floating/zooming over a blurred dark 9:16 backdrop."""
    frames = max(2, int(round(dur * FPS)))
    p = f"(0.5-0.5*cos(PI*min(on/{frames-1},1)))"
    z_expr = f"({z_start}+({z_end - z_start})*{p})"
    # Background: fill 1080x1920, heavy blur + darken, looped for exact frame count
    # Foreground card: 800x1000 animated zoom, centered at x=140, y=175 (y: 175..1175 -> zero overlap with subs/CTA)
    fc = (
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        f"gblur=sigma=32,eq=brightness=-0.24:saturation=0.85,loop=loop={frames-1}:size=1:start=0,fps={FPS},setpts=N/({FPS}*TB)[bg];"
        f"[0:v]scale=1600:2000:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=800x1000:fps={FPS}[fg];"
        f"[bg][fg]overlay=x=140:y=175:shortest=1,fps={FPS},format=yuv420p[out]"
    )
    cmd = [
        "ffmpeg", "-y", "-i", src_img,
        "-filter_complex", fc,
        "-map", "[out]",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        out_mp4
    ]
    run(cmd)


def ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build_ass(vo_events, clips, total_dur, ass_path):
    header = """[Script Info]
Title: S4 Tie-Dye TikTok Shop Video
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Tag,Segoe UI,31,&H00B8F1F3,&H000000FF,&H00121412,&HBA121412,1,0,0,0,100,100,1.2,0,3,12,0,2,95,130,665,1
Style: Sub,Segoe UI,44,&H00FFFFFF,&H0000FFFF,&H00000000,&H99000000,1,0,0,0,100,100,0,0,1,4.5,2,2,90,130,550,1
Style: CTA,Segoe UI,34,&H00121412,&H000000FF,&H009EF0E6,&H009EF0E6,1,0,0,0,100,100,0.4,0,3,14,0,2,95,130,455,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []

    # 1. Section Tag pills (one per visual clip, positioned safely at y ~ 1085-1145)
    tags = [
        "ÁO TAY DÀI LOANG RETRO",
        "CỔ KHOÉT V • THOÁNG & ĐỨNG FORM",
        "VỆT LOANG XÁM • CÓ CHIỀU SÂU",
        "BẢN ĐEN XÁM • DỄ PHỐI ĐỒ",
        "STYLE 1: ĐEN XÁM + CARGO",
        "STYLE 2: ĐEN XÁM + QUẦN TÂY",
        "MÀU KEM XÁM • SÁNG DA",
        "FORM RỘNG • VAI TRỄ THOẢI MÁI",
        "ĐEN XÁM • SIZE M – 5XL",
        "KEM XÁM • SIZE M – 5XL",
    ]
    for clip, label in zip(clips, tags):
        s_t = ass_time(clip["start"] + 0.05)
        e_t = ass_time(max(clip["start"] + 0.2, clip["end"] - 0.05))
        events.append(f"Dialogue: 1,{s_t},{e_t},Tag,,0,0,0,,{{\\fad(120,120)}} {label} ")

    # 2. Phrase-by-phrase synced subtitles (short readable lines)
    phrases_by_seg = [
        # seg1_hook
        [
            "Anh em mặc áo trơn mãi thấy nhạt,",
            "thử ngay form tay dài loang tie-dye này."
        ],
        # seg2_collar
        [
            "Điểm ưng nhất là cổ khoét chữ V nhỏ gọn,",
            "thoáng cổ mà vẫn đứng dáng,",
            "thêm họa tiết loang xám có chiều sâu."
        ],
        # seg3_style1
        [
            "Bản đen xám cực kỳ dễ lên đồ.",
            "Đi chơi năng động ghép quần túi hộp",
            "cùng sneaker trắng là chuẩn bài."
        ],
        # seg4_style2
        [
            "Còn đi làm hay hẹn hò gọn gàng hơn,",
            "đổi sang quần tây ống rộng với giày da",
            "là ra ngay vibe khác."
        ],
        # seg5_kem
        [
            "Thích sáng da, nhẹ nhàng hơn thì chọn bản kem xám.",
            "Form dáng rộng vai trễ,",
            "mặc đi học hay cà phê đều thoải mái."
        ],
        # seg6_cta
        [
            "Áo có đủ size từ M đến tận 5XL.",
            "Bấm giỏ hàng góc trái xem bảng size",
            "và ưu đãi hiện tại nha!"
        ],
    ]

    for ev, phrases in zip(vo_events, phrases_by_seg):
        total_chars = sum(len(p) for p in phrases)
        cur = ev["start"]
        dur = ev["duration"]
        for p in phrases:
            p_dur = dur * (len(p) / total_chars)
            s_t = ass_time(cur)
            e_t = ass_time(cur + p_dur)
            events.append(f"Dialogue: 2,{s_t},{e_t},Sub,,0,0,0,,{{\\fad(80,80)}}{p}")
            cur += p_dur

    # 3. Bottom-left CTA pill during last segment pointing toward yellow TikTok cart
    cta_start = ass_time(vo_events[5]["start"])
    cta_end = ass_time(total_dur - 0.1)
    events.append(
        f"Dialogue: 3,{cta_start},{cta_end},CTA,,0,0,0,,{{\\fad(150,150)}} ▼ Bấm giỏ hàng góc trái xem bảng size M–5XL "
    )

    with open(ass_path, "w", encoding="utf-8-sig") as f:
        f.write(header + "\n".join(events) + "\n")
    print("Wrote ASS subtitles:", ass_path)


def main():
    vo_events, clips, total_dur = compute_timeline()
    print(f"Total timeline duration: {total_dur:.3f}s")
    for c in clips:
        print(f"Clip {c['index']:02d}: [{c['start']:.2f} -> {c['end']:.2f}] vis={c['vis_dur']:.2f}s render={c['render_dur']:.2f}s")

    # 1. Render all 10 motion clips
    clip_specs = [
        ("video", os.path.join(ASSETS, "motion", "1.mp4"), "push_in"),
        ("kb", os.path.join(ASSETS, "ao-retro-than-chi-studio.png"), (1.06, 1.24, 0.50, 0.48, 0.44, 0.42, False)),
        ("kb", os.path.join(ASSETS, "ao-retro-den-than-studio.png"), (1.22, 1.06, 0.48, 0.52, 0.52, 0.48, False)),
        ("kb", os.path.join(ASSETS, "S4-01-cargo-sneaker.png"), (1.26, 1.12, 0.50, 0.50, 0.36, 0.62, True)),
        ("kb", os.path.join(ASSETS, "S4-01-cargo-sneaker.png"), (1.16, 1.02, 0.50, 0.50, 0.65, 0.48, True)),
        ("video", os.path.join(ASSETS, "motion", "1.mp4"), "pull_out"),
        ("video", os.path.join(ASSETS, "motion", "2.mp4"), "push_in"),
        ("kb", os.path.join(ASSETS, "chan-dung-am-ap.png"), (1.18, 1.03, 0.52, 0.50, 0.46, 0.50, False)),
        ("card", os.path.join(ASSETS, "ADS-01-S4-02-Den-xam.png"), (1.00, 1.08)),
        ("card", os.path.join(ASSETS, "ADS-01-S4-03-Kem-xam.png"), (1.00, 1.08)),
    ]

    clip_paths = []
    for c, spec in zip(clips, clip_specs):
        out_p = os.path.join(CLIPS_DIR, f"clip_{c['index']:02d}.mp4")
        clip_paths.append(out_p)
        kind, src, params = spec
        if kind == "kb" and os.path.exists(out_p) and os.path.getsize(out_p) > 50000:
            print(f"Reusing existing clip {c['index']:02d}...")
            continue
        print(f"Rendering clip {c['index']:02d} ({kind}, {c['render_dur']:.2f}s)...")
        if kind == "video":
            render_video_clip(src, out_p, c["render_dur"], params)
        elif kind == "kb":
            render_portrait_ken_burns(src, out_p, c["render_dur"], *params)
        elif kind == "card":
            render_card_showcase(src, out_p, c["render_dur"], *params)

    # 2. Stitch all 10 clips with smooth xfade transitions
    transitions = ["smoothleft", "fade", "slideup", "fade", "smoothright", "fade", "smoothleft", "dissolve", "smoothleft"]
    inputs = []
    for p in clip_paths:
        inputs.extend(["-i", p])

    xf_filters = []
    for i in range(10):
        xf_filters.append(f"[{i}:v]fps={FPS},settb=1/15360,setpts=PTS-STARTPTS[n{i}]")

    cur_label = "[n0]"
    offset = 0.0
    for i in range(9):
        offset += clips[i]["vis_dur"]
        nxt_label = f"[n{i+1}]"
        out_label = "[v_joined]" if i == 8 else f"[vx{i}]"
        tr = transitions[i]
        xf_filters.append(f"{cur_label}{nxt_label}xfade=transition={tr}:duration={XFADE}:offset={offset:.3f}{out_label}")
        cur_label = out_label

    joined_mp4 = os.path.join(WORK, "video_joined.mp4")
    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(xf_filters),
        "-map", "[v_joined]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        joined_mp4
    ])

    # 3. Mix master audio: 6 VO segments + whoosh SFX at major scene transitions + ducked lo-fi BGM
    bgm_wav = os.path.join(WORK, "bgm.wav")
    whoosh_wav = os.path.join(WORK, "whoosh.wav")
    whoosh_times = [clips[2]["start"], clips[3]["start"], clips[5]["start"], clips[6]["start"], clips[8]["start"]]

    a_inputs = ["-i", bgm_wav]
    for ev in vo_events:
        a_inputs.extend(["-i", ev["wav"]])
    a_inputs.extend(["-i", whoosh_wav])  # last input index = 7

    af_parts = []
    # BGM: trim to total_dur, fade in/out, low volume bed (-19dB under voice)
    af_parts.append(
        f"[0:a]atrim=0:{total_dur:.3f},afade=t=in:st=0:d=0.6,afade=t=out:st={total_dur-1.2:.3f}:d=1.2,volume=0.14[bgm]"
    )
    mix_labels = ["[bgm]"]
    for idx, ev in enumerate(vo_events):
        in_i = idx + 1
        ms = int(round(ev["start"] * 1000))
        lbl = f"[vo{idx}]"
        af_parts.append(f"[{in_i}:a]adelay={ms}|{ms},volume=1.15{lbl}")
        mix_labels.append(lbl)

    # Split whoosh for transition hits
    split_n = len(whoosh_times)
    w_splits = "".join([f"[ws{k}]" for k in range(split_n)])
    af_parts.append(f"[7:a]asplit={split_n}{w_splits}")
    for k, wt in enumerate(whoosh_times):
        ms = max(0, int(round((wt - 0.12) * 1000)))
        lbl = f"[w{k}]"
        af_parts.append(f"[ws{k}]adelay={ms}|{ms},volume=0.22{lbl}")
        mix_labels.append(lbl)

    af_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]"
    )
    master_wav = os.path.join(WORK, "master_audio.wav")
    run([
        "ffmpeg", "-y", *a_inputs,
        "-filter_complex", ";".join(af_parts),
        "-map", "[aout]",
        "-ar", "44100", "-ac", "2", master_wav
    ])

    # 4. Burn ASS subtitles + encode final TikTok-ready MP4
    ass_path = os.path.join(WORK, "subtitles.ass")
    build_ass(vo_events, clips, total_dur, ass_path)

    final_mp4 = os.path.join(OUT_DIR, "ao-tay-dai-tie-dye-s4-tiktokshop.mp4")
    # Escape path for ffmpeg ass filter on Windows
    ass_escaped = ass_path.replace("\\", "/").replace(":", "\\:")
    run([
        "ffmpeg", "-y",
        "-i", joined_mp4,
        "-i", master_wav,
        "-vf", f"ass='{ass_escaped}'",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-shortest",
        final_mp4
    ])
    print("DONE! Final video:", final_mp4)


if __name__ == "__main__":
    main()
