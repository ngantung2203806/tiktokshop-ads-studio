import json
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work_v2")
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
    with open(os.path.join(WORK, "audio_timeline_v2.json"), "r", encoding="utf-8") as f:
        audio_meta = json.load(f)

    segs = audio_meta["segments"]
    # Exact VO placement: lead 0.10s, 0.18s brisk gap between segments, 0.45s tail
    t = 0.10
    vo_events = []
    for s in segs:
        start = round(t, 3)
        end = round(t + s["duration"], 3)
        vo_events.append({**s, "start": start, "end": end})
        t = end + 0.18
    total_dur = round(t + 0.35, 3)

    # 10 non-repeating visual beats mapped cleanly to the 7 VO segments:
    # Clip 1: 4a.mp4 (hand touching V-collar) -> 3.30s (J-cuts right onto "đổi gió" -> 4b.mp4)
    # Clip 2: 4b.mp4 (3D spinning shirt) -> 5.20s
    # Clip 3: ao-retro-den-than-studio.png (tie-dye texture close-up) -> ends at seg2 end + 0.09
    # Clip 4: 1.mp4 (straight runway walk) -> 5.40s
    # Clip 5: 3.mp4 (45-deg side profile turn) -> ends at seg4 end + 0.09
    # Clip 6: S4-01 part 1 (tilt-up sneakers -> cargo) -> mid seg5
    # Clip 7: S4-01 part 2 (full streetwear zoom-out) -> ends at seg5 end + 0.09
    # Clip 8: 2.mp4 (Kem Xam sunlit head turn & smile) -> ends at seg6 end + 0.09
    # Clip 9: ADS-01-S4-02-Den-xam.png -> mid seg7
    # Clip 10: ADS-01-S4-03-Kem-xam.png -> total_dur
    b0 = 0.00
    b1 = 3.30
    b2 = 8.50
    b3 = round(vo_events[1]["end"] + 0.09, 3)
    b4 = round(b3 + 5.50, 3)
    b5 = round(vo_events[3]["end"] + 0.09, 3)
    b6 = round(vo_events[4]["start"] + vo_events[4]["duration"] * 0.48, 3)
    b7 = round(vo_events[4]["end"] + 0.09, 3)
    b8 = round(vo_events[5]["end"] + 0.09, 3)
    b9 = round(vo_events[6]["start"] + vo_events[6]["duration"] * 0.46, 3)
    b10 = total_dur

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


def render_motion_clip(src_mp4: str, out_mp4: str, target_dur: float, mode: str, has_watermark: bool):
    """Render 1080x1920@30fps clip from AI motion mp4 with exact watermark removal and smooth pacing."""
    src_dur = ffprobe_duration(src_mp4)
    # Automatically apply gentle slow-mo only if target_dur > src_dur - 0.05 (keeps motion continuous, never freezes)
    pts_factor = 1.0
    if target_dur > src_dur - 0.04:
        pts_factor = min(1.32, (target_dur + 0.08) / src_dur)

    frames = max(2, int(round(target_dur * FPS)))
    delogo = "delogo=x=572:y=1132:w=56:h=56," if has_watermark else ""
    pts_f = f"setpts={pts_factor:.4f}*PTS," if pts_factor > 1.001 else ""

    if mode == "push_in":
        z_expr = f"1.0+0.06*(on/{frames})"
    elif mode == "pull_out":
        z_expr = f"1.06-0.06*(on/{frames})"
    else:  # subtle_float
        z_expr = f"1.01+0.04*(on/{frames})"

    vf = (
        f"{delogo}"
        f"{pts_f}"
        f"fps={FPS},"
        f"scale=2160:3840:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={FPS},"
        f"eq=contrast=1.03:saturation=1.05,"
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
                              is_4_5: bool = False):
    frames = max(2, int(round(dur * FPS)))
    p = f"(0.5-0.5*cos(PI*min(on/{frames-1},1)))"
    z_expr = f"({z_start}+({z_end - z_start})*{p})"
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
    frames = max(2, int(round(dur * FPS)))
    p = f"(0.5-0.5*cos(PI*min(on/{frames-1},1)))"
    z_expr = f"({z_start}+({z_end - z_start})*{p})"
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
Title: S4 Tie-Dye TikTok Shop Video V2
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

    tags = [
        "ĐỔI GU KHỎI ÁO TRƠN?",
        "CỔ KHOÉT V • XOAY CẬN CHẤT 3D",
        "VỆT LOANG XÁM • CÓ CHIỀU SÂU",
        "VIBE 1: CHỈN CHU • ĐEN XÁM + QUẦN TÂY",
        "FORM RỘNG VAI TRỄ • CHE DÁNG CỰC TỐT",
        "VIBE 2: STREETWEAR • ĐEN XÁM + CARGO",
        "PHỐI SNEAKER TRẮNG • NĂNG ĐỘNG",
        "BẢN KEM XÁM • TÔN DA, SÁNG KHUNG HÌNH",
        "ĐEN XÁM • ĐỦ SIZE M – 5XL",
        "KEM XÁM • ĐỦ SIZE M – 5XL",
    ]
    for clip, label in zip(clips, tags):
        s_t = ass_time(clip["start"] + 0.05)
        e_t = ass_time(max(clip["start"] + 0.2, clip["end"] - 0.05))
        events.append(f"Dialogue: 1,{s_t},{e_t},Tag,,0,0,0,,{{\\fad(110,110)}} {label} ")

    phrases_by_seg = [
        # seg1_hook
        [
            "Tủ đồ toàn áo trơn hơi an toàn quá rồi,",
            "thử đổi gió sang em tay dài loang tie-dye này!"
        ],
        # seg2_detail
        [
            "Ăn tiền ở đúng hai điểm:",
            "cổ khoét chữ V gọn gàng giúp thoáng cổ,",
            "thêm vệt loang xám có chiều sâu,",
            "mặc lên có gu liền mà không rối mắt."
        ],
        # seg3_vibe1
        [
            "Bản đen xám này cân mọi cuộc hẹn.",
            "Đi làm hay đi date muốn chỉn chu,",
            "cứ ghép quần tây ống rộng với giày da."
        ],
        # seg4_form
        [
            "Nhìn góc nghiêng thấy rõ form rộng vai trễ,",
            "che khuyết điểm dáng tốt",
            "mà mặc cả ngày vẫn siêu thoải mái."
        ],
        # seg5_vibe2
        [
            "Cuối tuần thích bụi bặm, năng động hơn?",
            "Đổi sang quần túi hộp với sneaker trắng",
            "là ra ngay chất streetwear."
        ],
        # seg6_kem
        [
            "Anh em mê tone sáng, tôn da nhẹ nhàng,",
            "đi học hay ngồi cà phê",
            "chốt ngay bản kem xám cực sáng khung hình!"
        ],
        # seg7_cta
        [
            "Cả hai màu đủ size từ M tới tận 5XL.",
            "Bấm giỏ hàng góc trái xem bảng số đo",
            "và chọn đúng màu hợp gu bạn nha!"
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
        f"Dialogue: 3,{cta_start},{cta_end},CTA,,0,0,0,,{{\\fad(150,150)}} ▼ Bấm giỏ hàng góc trái chọn màu & size "
    )

    with open(ass_path, "w", encoding="utf-8-sig") as f:
        f.write(header + "\n".join(events) + "\n")
    print("Wrote v2 ASS subtitles:", ass_path)


def main():
    vo_events, clips, total_dur = compute_timeline()
    print(f"Total v2 timeline duration: {total_dur:.3f}s")
    for c in clips:
        print(f"Clip {c['index']:02d}: [{c['start']:.2f} -> {c['end']:.2f}] vis={c['vis_dur']:.2f}s render={c['render_dur']:.2f}s")

    # Every motion clip appears EXACTLY ONCE!
    clip_specs = [
        ("motion", os.path.join(ASSETS, "motion", "4a.mp4"), ("push_in", True)),         # 1. Hand touching V-collar
        ("motion", os.path.join(ASSETS, "motion", "4b.mp4"), ("subtle_float", True)),    # 2. 3D floating shirt spin
        ("kb", os.path.join(ASSETS, "ao-retro-den-than-studio.png"), (1.22, 1.06, 0.48, 0.52, 0.50, 0.46, False)), # 3. Texture close-up
        ("motion", os.path.join(ASSETS, "motion", "1.mp4"), ("push_in", True)),          # 4. Straight runway walk
        ("motion", os.path.join(ASSETS, "motion", "3.mp4"), ("pull_out", True)),         # 5. 45-deg side profile turn
        ("kb", os.path.join(ASSETS, "S4-01-cargo-sneaker.png"), (1.26, 1.12, 0.50, 0.50, 0.68, 0.42, True)), # 6. Streetwear tilt-up
        ("kb", os.path.join(ASSETS, "S4-01-cargo-sneaker.png"), (1.14, 1.02, 0.50, 0.50, 0.44, 0.50, True)), # 7. Full streetwear reveal
        ("motion", os.path.join(ASSETS, "motion", "2.mp4"), ("push_in", False)),         # 8. Kem Xam sunlit smile
        ("card", os.path.join(ASSETS, "ADS-01-S4-02-Den-xam.png"), (1.00, 1.08)),        # 9. Color card Den Xam
        ("card", os.path.join(ASSETS, "ADS-01-S4-03-Kem-xam.png"), (1.00, 1.08)),        # 10. Color card Kem Xam
    ]

    clip_paths = []
    for c, spec in zip(clips, clip_specs):
        out_p = os.path.join(CLIPS_DIR, f"v2_clip_{c['index']:02d}.mp4")
        clip_paths.append(out_p)
        kind, src, params = spec
        print(f"Rendering v2 clip {c['index']:02d} ({kind}, {c['render_dur']:.2f}s) from {os.path.basename(src)}...")
        if kind == "motion":
            mode, has_wm = params
            render_motion_clip(src, out_p, c["render_dur"], mode, has_wm)
        elif kind == "kb":
            render_portrait_ken_burns(src, out_p, c["render_dur"], *params)
        elif kind == "card":
            render_card_showcase(src, out_p, c["render_dur"], *params)

    # Stitch all 10 clips with sleek xfade transitions
    transitions = ["smoothleft", "fade", "smoothright", "fade", "slideup", "fade", "dissolve", "smoothleft", "smoothleft"]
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

    joined_mp4 = os.path.join(WORK, "video_v2_joined.mp4")
    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(xf_filters),
        "-map", "[v_joined]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        joined_mp4
    ])

    # Mix master audio: 7 VO segments + whoosh SFX at major scene switches + upbeat chill BGM
    bgm_wav = os.path.join(WORK, "bgm_v2.wav")
    whoosh_wav = os.path.join(WORK, "whoosh_v2.wav")
    whoosh_times = [clips[1]["start"], clips[3]["start"], clips[5]["start"], clips[7]["start"], clips[8]["start"]]

    a_inputs = ["-i", bgm_wav]
    for ev in vo_events:
        a_inputs.extend(["-i", ev["wav"]])
    a_inputs.extend(["-i", whoosh_wav])  # index 8

    af_parts = [
        f"[0:a]atrim=0:{total_dur:.3f},afade=t=in:st=0:d=0.5,afade=t=out:st={total_dur-1.1:.3f}:d=1.1,volume=0.14[bgm]"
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
        af_parts.append(f"[ws{k}]adelay={ms}|{ms},volume=0.22{lbl}")
        mix_labels.append(lbl)

    af_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]"
    )
    master_wav = os.path.join(WORK, "master_audio_v2.wav")
    run([
        "ffmpeg", "-y", *a_inputs,
        "-filter_complex", ";".join(af_parts),
        "-map", "[aout]",
        "-ar", "44100", "-ac", "2", master_wav
    ])

    ass_path = os.path.join(WORK, "subtitles_v2.ass")
    build_ass(vo_events, clips, total_dur, ass_path)

    final_mp4 = os.path.join(OUT_DIR, "ao-tay-dai-tie-dye-s4-v2-tiktokshop.mp4")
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
    print("DONE V2! Final video:", final_mp4)


if __name__ == "__main__":
    main()
