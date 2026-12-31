import json
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work_v3")
CLIPS_DIR = os.path.join(WORK, "clips")
OUT_DIR = os.path.join(ROOT, "output")
ASSETS = os.environ.get("S4_ASSETS_DIR", os.path.join(ROOT, "assets"))

os.makedirs(CLIPS_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

FPS = 30
XFADE = 0.22


def run(cmd):
    subprocess.run(cmd, check=True)


def ffprobe_duration(path: str) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path
    ], text=True).strip()
    return float(out)


def compute_timeline():
    with open(os.path.join(WORK, "audio_timeline_v3.json"), "r", encoding="utf-8") as f:
        audio_meta = json.load(f)

    segs = audio_meta["segments"]
    t = 0.10
    vo_events = []
    for s in segs:
        start = round(t, 3)
        end = round(t + s["duration"], 3)
        vo_events.append({**s, "start": start, "end": end})
        t = end + 0.18
    total_dur = round(t + 0.35, 3)

    # 10 non-repeating visual clips, keeping every motion clip comfortably within 1.0x-1.25x natural speed:
    b0 = 0.00
    b1 = round(min(5.55, vo_events[0]["end"] + 0.09), 3)                      # 1. 2.mp4 (Kem Xam sunlit smile)
    b2 = round(min(b1 + 3.55, vo_events[1]["start"] + 3.45), 3)               # 2. 4a.mp4 (hand touching V-collar)
    b3 = round(vo_events[1]["end"] + 0.09, 3)                                 # 3. than-chi collar macro KB
    b4 = round(min(b3 + 5.65, vo_events[2]["end"] + 0.09), 3)                 # 4. 4b.mp4 (3D spinning shirt)
    b5 = round(vo_events[3]["start"] + vo_events[3]["duration"] * 0.48, 3)    # 5. S4-01 cargo part 1
    b6 = round(vo_events[3]["end"] + 0.09, 3)                                 # 6. S4-01 cargo part 2
    b7 = round(min(b6 + 5.65, vo_events[4]["end"] + 0.09), 3)                 # 7. 1.mp4 (smart-casual walk)
    b8 = round(vo_events[5]["end"] + 0.09, 3)                                 # 8. 3.mp4 (45-deg side profile turn)
    b9 = round(vo_events[6]["start"] + vo_events[6]["duration"] * 0.48, 3)    # 9. ADS Kem Xam card
    b10 = total_dur                                                           # 10. ADS Den Xam card

    bounds = [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10]
    clips = []
    for i in range(10):
        vis_dur = round(bounds[i + 1] - bounds[i], 3)
        render_dur = round(vis_dur + (XFADE if i < 9 else 0.0), 3)
        clips.append({
            "index": i + 1,
            "start": bounds[i],
            "end": bounds[i + 1],
            "vis_dur": vis_dur,
            "render_dur": render_dur,
        })
    return vo_events, clips, total_dur


def render_motion_clip(src_mp4: str, out_mp4: str, target_dur: float, mode: str,
                       has_watermark: bool, flip_h: bool = True):
    """Render 1080x1920@30fps clip with watermark removed BEFORE optional hflip and warm editorial grade."""
    src_dur = ffprobe_duration(src_mp4)
    pts_factor = 1.0
    if target_dur > src_dur - 0.04:
        pts_factor = (target_dur + 0.08) / src_dur

    frames = max(2, int(round(target_dur * FPS)))
    delogo = "delogo=x=572:y=1132:w=56:h=56," if has_watermark else ""
    flip = "hflip," if flip_h else ""
    pts_f = f"setpts={pts_factor:.4f}*PTS," if pts_factor > 1.001 else ""

    if mode == "push_in":
        z_expr = f"1.01+0.06*(on/{frames})"
    elif mode == "pull_out":
        z_expr = f"1.07-0.06*(on/{frames})"
    else:
        z_expr = f"1.02+0.04*(on/{frames})"

    vf = (
        f"{delogo}"
        f"{flip}"
        f"{pts_f}"
        f"fps={FPS},"
        f"scale=2160:3840:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={FPS},"
        f"eq=contrast=1.04:saturation=1.06:gamma_r=1.02:gamma_b=0.98,"
        f"format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-i", src_mp4,
        "-vf", vf,
        "-t", f"{target_dur:.3f}",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        out_mp4
    ]
    run(cmd)


def render_portrait_ken_burns(src_img: str, out_mp4: str, dur: float, z_start: float, z_end: float,
                              x_start: float, x_end: float, y_start: float, y_end: float,
                              is_4_5: bool = False, flip_h: bool = True):
    frames = max(2, int(round(dur * FPS)))
    p = f"(0.5-0.5*cos(PI*min(on/{frames-1},1)))"
    z_expr = f"({z_start}+({z_end - z_start})*{p})"
    cx = f"({x_start}+({x_end - x_start})*{p})"
    cy = f"({y_start}+({y_end - y_start})*{p})"

    pre = "crop=ih*9/16:ih:(iw-ih*9/16)/2:0," if is_4_5 else ""
    flip = "hflip," if flip_h else ""
    vf = (
        f"{pre}"
        f"{flip}"
        f"scale=2160:3840:flags=lanczos,"
        f"zoompan=z='{z_expr}':"
        f"x='max(0,min(iw-iw/zoom, iw*{cx}-(iw/zoom/2)))':"
        f"y='max(0,min(ih-ih/zoom, ih*{cy}-(ih/zoom/2)))':"
        f"d={frames}:s=1080x1920:fps={FPS},"
        f"eq=contrast=1.04:saturation=1.05:gamma_r=1.02:gamma_b=0.98,"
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
    """Never flip text cards! Render clean 800x1000 card floating over warm blurred backdrop."""
    frames = max(2, int(round(dur * FPS)))
    p = f"(0.5-0.5*cos(PI*min(on/{frames-1},1)))"
    z_expr = f"({z_start}+({z_end - z_start})*{p})"
    fc = (
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        f"gblur=sigma=36,eq=brightness=-0.20:saturation=0.90,loop=loop={frames-1}:size=1:start=0,fps={FPS},setpts=N/({FPS}*TB)[bg];"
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
    # Fresh Editorial Cream-Ivory & Espresso theme (visually distinct from v1/v2 dark-lime pills!)
    header = """[Script Info]
Title: S4 Tie-Dye TikTok Shop Video V3 (Female Stylist Angle)
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Tag,Segoe UI,30,&H001B1E23,&H000000FF,&H00EAEFE8,&HDCEAEFE8,1,0,0,0,100,100,1.1,0,3,12,0,2,95,130,665,1
Style: Sub,Segoe UI,44,&H00F6FAFF,&H0000FFFF,&H00101215,&H99101215,1,0,0,0,100,100,0,0,1,4.8,2,2,90,130,550,1
Style: CTA,Segoe UI,33,&H00FFFFFF,&H000000FF,&H00242B28,&HE6242B28,1,0,0,0,100,100,0.4,0,3,14,0,2,95,130,455,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []

    tags = [
        "GỢI Ý ĐỒ NAM • TRẺ & CÓ GU",
        "CỔ KHOÉT CHỮ V • GỌN & THOÁNG CỔ",
        "ĐỨNG DÁNG • KHÔNG BỊ CỨNG NHẮC",
        "HỌA TIẾT TIE-DYE • HÀI HÒA, DỄ MẶC",
        "DẠO PHỐ CUỐI TUẦN • QUẦN TÚI HỘP",
        "NĂNG ĐỘNG CÙNG SNEAKER TRẮNG",
        "ĐI LÀM, HẸN HÒ • QUẦN TÂY & GIÀY DA",
        "FORM RỘNG VAI TRỄ • GỌN NGƯỜI",
        "TÔNG KEM XÁM • SÁNG DA, NHẸ NHÀNG",
        "TÔNG ĐEN XÁM • CÁ TÍNH (SIZE M–5XL)",
    ]
    for clip, label in zip(clips, tags):
        s_t = ass_time(clip["start"] + 0.05)
        e_t = ass_time(max(clip["start"] + 0.2, clip["end"] - 0.05))
        events.append(f"Dialogue: 1,{s_t},{e_t},Tag,,0,0,0,,{{\\fad(110,110)}} {label} ")

    phrases_by_seg = [
        [
            "Con trai mặc áo tay dài sao cho vừa cuốn,",
            "vừa trẻ mà không bị cứng nhắc?",
            "Bí quyết nằm ở phom áo loang tie-dye này nè."
        ],
        [
            "Tinh tế nhất là cổ khoét chữ V nhỏ vừa phải,",
            "giúp phần cổ thoáng và gọn gàng hơn hẳn",
            "so với áo cổ tròn truyền thống."
        ],
        [
            "Họa tiết loang xám xử lý rất hài hòa,",
            "nhìn gần có chiều sâu, nhìn xa vẫn lịch sự,",
            "không sợ kén người mặc."
        ],
        [
            "Đi cà phê hay dạo phố cuối tuần,",
            "phối bản đen xám cùng quần túi hộp",
            "và giày thể thao trắng là năng động liền."
        ],
        [
            "Hôm nào đi làm hay đi hẹn hò,",
            "kết hợp quần tây ống rộng và giày da",
            "lại ra ngay vẻ điềm đạm, nam tính."
        ],
        [
            "Dáng áo rộng vai trễ vừa vặn,",
            "nhìn góc nghiêng rất gọn người,",
            "cử động cả ngày vẫn thoải mái."
        ],
        [
            "Có hai tông Kem Xám sáng da và Đen Xám cá tính,",
            "bảng size từ M đến 5XL.",
            "Xem ở giỏ hàng góc trái để đối chiếu số đo nha!"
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
            events.append(f"Dialogue: 2,{s_t},{e_t},Sub,,0,0,0,,{{\\fad(75,75)}}{p}")
            cur += p_dur

    cta_start = ass_time(vo_events[6]["start"])
    cta_end = ass_time(total_dur - 0.1)
    events.append(
        f"Dialogue: 3,{cta_start},{cta_end},CTA,,0,0,0,,{{\\fad(150,150)}} ▼ Mở giỏ hàng góc trái xem 2 màu & bảng size M–5XL "
    )

    with open(ass_path, "w", encoding="utf-8-sig") as f:
        f.write(header + "\n".join(events) + "\n")
    print("Wrote v3 ASS subtitles:", ass_path)


def main():
    vo_events, clips, total_dur = compute_timeline()
    print(f"Total v3 timeline duration: {total_dur:.3f}s")
    for c in clips:
        print(f"Clip {c['index']:02d}: [{c['start']:.2f} -> {c['end']:.2f}] vis={c['vis_dur']:.2f}s render={c['render_dur']:.2f}s")

    # Completely reordered visual storytelling + flipped camera orientation on text-free model shots
    clip_specs = [
        ("motion", os.path.join(ASSETS, "motion", "2.mp4"), ("push_in", False, True)),        # 1. Sunlit Kem Xam smile (Hook!)
        ("motion", os.path.join(ASSETS, "motion", "4a.mp4"), ("push_in", True, True)),        # 2. Hand touching V-collar
        ("kb", os.path.join(ASSETS, "ao-retro-than-chi-studio.png"), (1.14, 1.26, 0.50, 0.50, 0.43, 0.41, False, True)), # 3. Collar detail
        ("motion", os.path.join(ASSETS, "motion", "4b.mp4"), ("subtle_float", True, True)),   # 4. 3D spinning shirt
        ("kb", os.path.join(ASSETS, "S4-01-cargo-sneaker.png"), (1.20, 1.08, 0.50, 0.50, 0.40, 0.62, True, True)),       # 5. Cargo pan down
        ("kb", os.path.join(ASSETS, "S4-01-cargo-sneaker.png"), (1.15, 1.02, 0.50, 0.50, 0.66, 0.48, True, True)),       # 6. Cargo full reveal
        ("motion", os.path.join(ASSETS, "motion", "1.mp4"), ("pull_out", True, True)),        # 7. Smart-casual walk
        ("motion", os.path.join(ASSETS, "motion", "3.mp4"), ("push_in", True, True)),         # 8. 45-deg side profile turn
        ("card", os.path.join(ASSETS, "ADS-01-S4-03-Kem-xam.png"), (1.00, 1.08)),             # 9. Kem Xam card FIRST
        ("card", os.path.join(ASSETS, "ADS-01-S4-02-Den-xam.png"), (1.00, 1.08)),             # 10. Den Xam card SECOND
    ]

    clip_paths = []
    for c, spec in zip(clips, clip_specs):
        out_p = os.path.join(CLIPS_DIR, f"v3_clip_{c['index']:02d}.mp4")
        clip_paths.append(out_p)
        kind, src, params = spec
        print(f"Rendering v3 clip {c['index']:02d} ({kind}, {c['render_dur']:.2f}s) from {os.path.basename(src)}...")
        if kind == "motion":
            mode, has_wm, flip_h = params
            render_motion_clip(src, out_p, c["render_dur"], mode, has_wm, flip_h)
        elif kind == "kb":
            render_portrait_ken_burns(src, out_p, c["render_dur"], *params)
        elif kind == "card":
            render_card_showcase(src, out_p, c["render_dur"], *params)

    transitions = ["dissolve", "fade", "smoothright", "slideup", "fade", "smoothleft", "fade", "dissolve", "smoothright"]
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
        xf_filters.append(f"{cur_label}{nxt_label}xfade=transition={transitions[i]}:duration={XFADE}:offset={offset:.3f}{out_label}")
        cur_label = out_label

    joined_mp4 = os.path.join(WORK, "video_v3_joined.mp4")
    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(xf_filters),
        "-map", "[v_joined]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        joined_mp4
    ])

    bgm_wav = os.path.join(WORK, "bgm_v3.wav")
    whoosh_wav = os.path.join(WORK, "whoosh_v3.wav")
    whoosh_times = [clips[1]["start"], clips[3]["start"], clips[4]["start"], clips[6]["start"], clips[8]["start"]]

    a_inputs = ["-i", bgm_wav]
    for ev in vo_events:
        a_inputs.extend(["-i", ev["wav"]])
    a_inputs.extend(["-i", whoosh_wav])  # index 8

    af_parts = [
        f"[0:a]atrim=0:{total_dur:.3f},afade=t=in:st=0:d=0.5,afade=t=out:st={total_dur-1.2:.3f}:d=1.2,volume=0.14[bgm]"
    ]
    mix_labels = ["[bgm]"]
    for idx, ev in enumerate(vo_events):
        in_i = idx + 1
        ms = int(round(ev["start"] * 1000))
        lbl = f"[vo{idx}]"
        af_parts.append(f"[{in_i}:a]adelay={ms}|{ms},volume=1.15{lbl}")
        mix_labels.append(lbl)

    split_n = len(whoosh_times)
    w_splits = "".join([f"[ws{k}]" for k in range(split_n)])
    af_parts.append(f"[8:a]asplit={split_n}{w_splits}")
    for k, wt in enumerate(whoosh_times):
        ms = max(0, int(round((wt - 0.11) * 1000)))
        lbl = f"[w{k}]"
        af_parts.append(f"[ws{k}]adelay={ms}|{ms},volume=0.20{lbl}")
        mix_labels.append(lbl)

    af_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]"
    )
    master_wav = os.path.join(WORK, "master_audio_v3.wav")
    run([
        "ffmpeg", "-y", *a_inputs,
        "-filter_complex", ";".join(af_parts),
        "-map", "[aout]",
        "-ar", "44100", "-ac", "2", master_wav
    ])

    ass_path = os.path.join(WORK, "subtitles_v3.ass")
    build_ass(vo_events, clips, total_dur, ass_path)

    final_mp4 = os.path.join(OUT_DIR, "ao-tay-dai-tie-dye-s4-v3-stylist-tiktokshop.mp4")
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
    print("DONE V3! Final video:", final_mp4)


if __name__ == "__main__":
    main()
