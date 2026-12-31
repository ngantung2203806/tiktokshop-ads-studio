import json
import math
import os
import random
import struct
import subprocess
import wave

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work_v3")
VO_DIR = os.path.join(WORK, "vo")
CLEAN_DIR = os.path.join(WORK, "vo_clean")
os.makedirs(CLEAN_DIR, exist_ok=True)

SEGMENTS = [
    ("v3_seg1_hook", "Con trai mặc áo tay dài sao cho nhìn vừa cuốn, vừa trẻ mà không bị cứng nhắc? Bí quyết nằm ở phom áo loang tie-dye này nè."),
    ("v3_seg2_collar", "Điểm tinh tế nhất là phần cổ khoét chữ V nhỏ vừa phải, tạo cảm giác phần cổ thoáng và gọn gàng hơn hẳn áo cổ tròn truyền thống."),
    ("v3_seg3_texture", "Họa tiết loang xám được xử lý rất hài hòa, nhìn gần có chiều sâu mà nhìn xa vẫn lịch sự, không sợ kén người mặc."),
    ("v3_seg4_cargo", "Đi cà phê hay dạo phố cuối tuần, chỉ cần phối bản đen xám với quần túi hộp và giày thể thao trắng là nhìn năng động liền."),
    ("v3_seg5_smart", "Còn hôm nào đi làm hay đi hẹn hò, kết hợp cùng quần tây ống rộng và giày da lại ra ngay vẻ điềm đạm, nam tính."),
    ("v3_seg6_form", "Dáng áo rộng vai trễ vừa vặn nên nhìn góc nghiêng rất gọn người, cử động cả ngày vẫn thoải mái."),
    ("v3_seg7_cta", "Mẫu này có hai tông Kem Xám sáng da và Đen Xám cá tính, bảng size từ M đến 5XL. Mình gắn sẵn ở giỏ hàng góc trái để mọi người tiện đối chiếu số đo nha."),
]


def ffprobe_duration(path: str) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path
    ], text=True).strip()
    return float(out)


def clean_vo():
    cleaned = []
    for seg_id, text in SEGMENTS:
        src = os.path.join(VO_DIR, f"{seg_id}.mp3")
        dst = os.path.join(CLEAN_DIR, f"{seg_id}.wav")
        cmd = [
            "ffmpeg", "-y", "-i", src,
            "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse,atempo=1.08,acompressor=threshold=-18dB:ratio=2.4:attack=10:release=120,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "44100", "-ac", "2", dst
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dur = ffprobe_duration(dst)
        cleaned.append({"id": seg_id, "text": text, "wav": dst, "duration": round(dur, 3)})
        print(f"{seg_id}: {dur:.3f}s")
    return cleaned


def synthesize_indie_acoustic_bgm(out_wav: str, total_sec: float = 52.0, sr: int = 44100):
    """Synthesize a bright, warm 104 BPM Indie-Chill Acoustic Pluck groove (completely distinct audio fingerprint)."""
    rng = random.Random(303)
    bpm = 104.0
    beat_s = 60.0 / bpm
    n_samples = int(total_sec * sr)
    buf = [0.0] * n_samples

    # Bright warm major/add9 progression: Fmaj7 -> G6 -> Em7 -> Am9
    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [196.00, 246.94, 293.66, 329.63],  # G6
        [164.81, 246.94, 293.66, 392.00],  # Em7
        [220.00, 261.63, 329.63, 493.88],  # Am9
    ]
    bass_notes = [87.31, 98.00, 82.41, 110.00]
    chord_dur = 4 * beat_s

    # 1. Arpeggiated warm acoustic-like plucks + airy pad
    t = 0.0
    idx = 0
    while t < total_sec:
        freqs = chords[idx % len(chords)]
        bfreq = bass_notes[idx % len(bass_notes)]
        # Bass note on beat 1 and beat 3
        for b_off in (0.0, 2.0 * beat_s):
            bs = int((t + b_off) * sr)
            be = min(n_samples, int((t + b_off + 1.9 * beat_s) * sr))
            for i in range(bs, be):
                lt = (i - bs) / sr
                env = min(1.0, lt / 0.015) * math.exp(-lt * 1.6)
                buf[i] += math.sin(2.0 * math.pi * bfreq * lt) * env * 0.14

        # 8th-note gentle arpeggio plucks across the 4 chord tones
        arp_order = [0, 1, 2, 3, 2, 1, 3, 2]
        for step_k, note_idx in enumerate(arp_order):
            ns = int((t + step_k * (beat_s / 2.0)) * sr)
            ne = min(n_samples, int((t + step_k * (beat_s / 2.0) + 1.2 * beat_s) * sr))
            f = freqs[note_idx]
            for i in range(ns, ne):
                lt = (i - ns) / sr
                env = min(1.0, lt / 0.008) * math.exp(-lt * 2.8)
                # Pluck harmonics
                s = (
                    math.sin(2.0 * math.pi * f * lt) * 0.65
                    + math.sin(2.0 * math.pi * f * 2.0 * lt) * 0.25 * math.exp(-lt * 4.0)
                    + math.sin(2.0 * math.pi * f * 3.0 * lt) * 0.10 * math.exp(-lt * 7.0)
                )
                buf[i] += s * env * 0.11
        t += chord_dur
        idx += 1

    # 2. Light shaker & soft kick/woodblock groove
    step_s = beat_s / 2.0
    step = 0
    while step * step_s < total_sec:
        si = int(step * step_s * sr)
        pos = step % 8
        if pos in (0, 4):
            k_len = min(n_samples - si, int(0.14 * sr))
            for j in range(k_len):
                lt = j / sr
                f_inst = 54.0 + 70.0 * math.exp(-lt * 38.0)
                env = math.exp(-lt * 18.0) * min(1.0, lt / 0.003)
                buf[si + j] += math.sin(2.0 * math.pi * f_inst * lt) * env * 0.22
        if pos in (2, 6):
            # Soft warm rim click
            r_len = min(n_samples - si, int(0.06 * sr))
            for j in range(r_len):
                lt = j / sr
                env = math.exp(-lt * 48.0)
                tone = math.sin(2.0 * math.pi * 420.0 * lt) * 0.07 + (rng.random() * 2.0 - 1.0) * 0.05
                buf[si + j] += tone * env
        # Shaker
        h_len = min(n_samples - si, int(0.028 * sr))
        vel = 0.024 if pos % 2 == 1 else 0.015
        for j in range(h_len):
            lt = j / sr
            env = math.exp(-lt * 100.0)
            buf[si + j] += (rng.random() * 2.0 - 1.0) * vel * env
        step += 1

    lp = 0.0
    alpha = 0.32
    raw = bytearray()
    for s in buf:
        lp = lp + alpha * (s - lp)
        pcm = int(max(-0.95, min(0.95, lp)) * 32767.0)
        raw.extend(struct.pack("<hh", pcm, pcm))

    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(raw))


def synthesize_soft_swoosh(out_wav: str, dur: float = 0.22, sr: int = 44100):
    rng = random.Random(19)
    n = int(dur * sr)
    lp = 0.0
    raw = bytearray()
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / dur)) ** 1.6
        alpha = 0.08 + 0.36 * math.sin(math.pi * (t / dur))
        noise = rng.random() * 2.0 - 1.0
        lp = lp + alpha * (noise - lp)
        pcm = int(max(-0.9, min(0.9, lp * env * 0.32)) * 32767.0)
        raw.extend(struct.pack("<hh", pcm, pcm))
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(raw))


if __name__ == "__main__":
    cleaned = clean_vo()
    bgm_path = os.path.join(WORK, "bgm_v3.wav")
    whoosh_path = os.path.join(WORK, "whoosh_v3.wav")
    synthesize_indie_acoustic_bgm(bgm_path, total_sec=52.0)
    synthesize_soft_swoosh(whoosh_path)
    out_json = os.path.join(WORK, "audio_timeline_v3.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"segments": cleaned, "bgm": bgm_path, "whoosh": whoosh_path}, f, ensure_ascii=False, indent=2)
    print("Prepared v3 audio timeline:", out_json)
