import json
import math
import os
import random
import struct
import subprocess
import wave

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work")
VO_DIR = os.path.join(WORK, "vo")
CLEAN_DIR = os.path.join(WORK, "vo_clean")
os.makedirs(CLEAN_DIR, exist_ok=True)

SEGMENTS = [
    ("seg1_hook", "Anh em mặc áo trơn mãi thấy nhạt, thì thử ngay form áo tay dài loang tie-dye này."),
    ("seg2_collar", "Điểm mình ưng nhất là phần cổ khoét chữ V nhỏ gọn, thoáng cổ mà vẫn đứng dáng, thêm họa tiết loang xám rất có chiều sâu."),
    ("seg3_style1", "Bản đen xám cực kỳ dễ lên đồ. Đi chơi năng động chỉ cần ghép quần túi hộp với sneaker trắng."),
    ("seg4_style2", "Còn đi làm hay hẹn hò gọn gàng hơn, đổi sang quần tây ống rộng với giày da là ra ngay vibe khác."),
    ("seg5_kem", "Bạn nào thích sáng da, nhẹ nhàng hơn thì chọn bản kem xám. Form dáng rộng vai trễ nên mặc đi học hay cà phê đều thoải mái."),
    ("seg6_cta", "Áo có đủ size từ M đến tận 5XL cho anh em dễ chọn. Bấm vào giỏ hàng góc trái để xem bảng size và ưu đãi hiện tại nha."),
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
        # Trim leading/trailing silence, slight 1.07x tempo for crisp TikTok pacing, normalize
        cmd = [
            "ffmpeg", "-y", "-i", src,
            "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,areverse,atempo=1.07,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "44100", "-ac", "2", dst
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dur = ffprobe_duration(dst)
        cleaned.append({"id": seg_id, "text": text, "wav": dst, "duration": round(dur, 3)})
        print(f"{seg_id}: {dur:.3f}s")
    return cleaned


def synthesize_lofi_bgm(out_wav: str, total_sec: float = 42.0, sr: int = 44100):
    """Synthesize a warm, non-intrusive lo-fi chill beat (88 BPM) in pure Python."""
    rng = random.Random(42)
    bpm = 88.0
    beat_s = 60.0 / bpm
    n_samples = int(total_sec * sr)
    buf = [0.0] * n_samples

    # Warm minor9 / maj7 chord progression (2 bars per chord = 8 beats)
    # Cm9 -> Abmaj7 -> Fm9 -> G7sus4
    chords = [
        [130.81, 196.00, 233.08, 293.66, 311.13],  # Cm9
        [103.83, 196.00, 246.94, 311.13, 392.00],  # Abmaj7-ish warm voicing
        [87.31, 174.61, 207.65, 261.63, 311.13],   # Fm9
        [98.00, 174.61, 196.00, 261.63, 349.23],   # G7sus4
    ]
    chord_dur = 4 * beat_s

    # 1. Warm Rhodes-like electric piano pad
    t = 0.0
    chord_idx = 0
    while t < total_sec:
        freqs = chords[chord_idx % len(chords)]
        start_i = int(t * sr)
        end_i = min(n_samples, int((t + chord_dur) * sr))
        for i in range(start_i, end_i):
            lt = (i - start_i) / sr
            env = min(1.0, lt / 0.08) * math.exp(-lt * 0.45)
            # fade out end of chord
            rem = (end_i - i) / sr
            if rem < 0.08:
                env *= rem / 0.08
            s = 0.0
            for k, f in enumerate(freqs):
                detune = 1.0 + (k - 2) * 0.0012
                s += math.sin(2.0 * math.pi * f * detune * lt) * (0.28 / (1 + 0.15 * k))
                s += math.sin(2.0 * math.pi * f * 2.0 * lt) * 0.04 * math.exp(-lt * 2.5)
            buf[i] += s * env * 0.24
        t += chord_dur
        chord_idx += 1

    # 2. Soft lo-fi kick & rim/snare + gentle hat
    step_s = beat_s / 2.0  # 8th note grid
    step = 0
    while step * step_s < total_sec:
        st = step * step_s
        si = int(st * sr)
        pos_in_bar = step % 8
        # Kick on 0, 3, 4 (soft boom)
        if pos_in_bar in (0, 3, 5):
            k_len = min(n_samples - si, int(0.18 * sr))
            for j in range(k_len):
                lt = j / sr
                f_inst = 48.0 + 75.0 * math.exp(-lt * 32.0)
                env = math.exp(-lt * 14.0) * min(1.0, lt / 0.004)
                buf[si + j] += math.sin(2.0 * math.pi * f_inst * lt) * env * 0.22
        # Soft brush snare on 2, 6
        if pos_in_bar in (2, 6):
            s_len = min(n_samples - si, int(0.11 * sr))
            for j in range(s_len):
                lt = j / sr
                env = math.exp(-lt * 26.0)
                noise = (rng.random() * 2.0 - 1.0)
                tone = math.sin(2.0 * math.pi * 185.0 * lt) * math.exp(-lt * 35.0)
                buf[si + j] += (noise * 0.08 + tone * 0.06) * env
        # Gentle hi-hat tick
        h_len = min(n_samples - si, int(0.035 * sr))
        vel = 0.028 if pos_in_bar % 2 == 0 else 0.015
        for j in range(h_len):
            lt = j / sr
            env = math.exp(-lt * 90.0)
            buf[si + j] += (rng.random() * 2.0 - 1.0) * vel * env
        step += 1

    # 3. Simple 1-pole low-pass filter to make it warm and unobtrusive under voice
    lp = 0.0
    alpha = 0.22
    raw = bytearray()
    for s in buf:
        lp = lp + alpha * (s - lp)
        val = max(-0.95, min(0.95, lp))
        pcm = int(val * 32767.0)
        raw.extend(struct.pack("<hh", pcm, pcm))

    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(raw))


def synthesize_whoosh(out_wav: str, dur: float = 0.28, sr: int = 44100):
    rng = random.Random(7)
    n = int(dur * sr)
    lp = 0.0
    raw = bytearray()
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / dur)) ** 1.6
        alpha = 0.05 + 0.30 * math.sin(math.pi * (t / dur))
        noise = rng.random() * 2.0 - 1.0
        lp = lp + alpha * (noise - lp)
        pcm = int(max(-0.9, min(0.9, lp * env * 0.35)) * 32767.0)
        raw.extend(struct.pack("<hh", pcm, pcm))
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(raw))


if __name__ == "__main__":
    cleaned = clean_vo()
    bgm_path = os.path.join(WORK, "bgm.wav")
    whoosh_path = os.path.join(WORK, "whoosh.wav")
    synthesize_lofi_bgm(bgm_path, total_sec=45.0)
    synthesize_whoosh(whoosh_path)
    out_json = os.path.join(WORK, "audio_timeline.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"segments": cleaned, "bgm": bgm_path, "whoosh": whoosh_path}, f, ensure_ascii=False, indent=2)
    print("Prepared audio timeline:", out_json)
