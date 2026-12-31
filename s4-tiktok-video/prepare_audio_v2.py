import json
import math
import os
import random
import struct
import subprocess
import wave

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work_v2")
VO_DIR = os.path.join(WORK, "vo")
CLEAN_DIR = os.path.join(WORK, "vo_clean")
os.makedirs(CLEAN_DIR, exist_ok=True)

SEGMENTS = [
    ("v2_seg1_hook", "Tủ đồ toàn áo trơn nhìn hơi an toàn quá rồi, thử đổi gió sang em tay dài loang tie-dye này xem sao."),
    ("v2_seg2_detail", "Ăn tiền ở đúng hai điểm: cổ khoét chữ V gọn gàng giúp thoáng cổ hơn hẳn, cộng thêm vệt loang xám có chiều sâu, mặc lên có gu liền mà không hề rối mắt."),
    ("v2_seg3_vibe1", "Bản đen xám này đúng kiểu cân mọi cuộc hẹn. Đi làm hay đi date muốn chỉn chu, cứ ghép cùng quần tây ống rộng với giày da."),
    ("v2_seg4_form", "Nhìn góc nghiêng mới thấy rõ form rộng vai trễ nó rủ đẹp cỡ nào, che khuyết điểm dáng tốt mà mặc cả ngày vẫn siêu thoải mái."),
    ("v2_seg5_vibe2", "Cuối tuần thích bụi bặm, năng động hơn? Đổi sang quần túi hộp với sneaker trắng là ra ngay chất streetwear."),
    ("v2_seg6_kem", "Còn anh em nào mê tone sáng, mặc tôn da nhẹ nhàng đi học hay ngồi cà phê, thì chốt ngay bản kem xám cực sáng khung hình này."),
    ("v2_seg7_cta", "Cả hai màu đều đủ size từ M tới tận 5XL cho anh em dễ chọn. Bấm giỏ hàng góc trái xem bảng số đo và chọn đúng màu hợp gu bạn nha!"),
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
            "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse,atempo=1.06,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "44100", "-ac", "2", dst
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dur = ffprobe_duration(dst)
        cleaned.append({"id": seg_id, "text": text, "wav": dst, "duration": round(dur, 3)})
        print(f"{seg_id}: {dur:.3f}s")
    return cleaned


def synthesize_upbeat_chill_bgm(out_wav: str, total_sec: float = 48.0, sr: int = 44100):
    """Synthesize a crisp, youthful 96 BPM modern chill-groove beat in pure Python."""
    rng = random.Random(99)
    bpm = 96.0
    beat_s = 60.0 / bpm
    n_samples = int(total_sec * sr)
    buf = [0.0] * n_samples

    # Stylish youthful neo-soul / fashion groove progression (Dm9 -> Bbmaj7 -> Gm9 -> A7sus4)
    chords = [
        [146.83, 220.00, 261.63, 329.63, 349.23],  # Dm9
        [116.54, 220.00, 293.66, 349.23, 440.00],  # Bbmaj7
        [98.00, 174.61, 220.00, 293.66, 349.23],   # Gm9
        [110.00, 196.00, 246.94, 293.66, 329.63],  # A7sus4/9
    ]
    bass_notes = [73.42, 58.27, 49.00, 55.00]
    chord_dur = 4 * beat_s

    # 1. Plucky electric piano chords (rhythmic stabs on beat 1 and beat 2.5) + warm pad
    t = 0.0
    idx = 0
    while t < total_sec:
        freqs = chords[idx % len(chords)]
        bfreq = bass_notes[idx % len(bass_notes)]
        for stab_off, amp_scale in [(0.0, 1.0), (2.5 * beat_s, 0.72)]:
            start_i = int((t + stab_off) * sr)
            stab_len = 2.4 * beat_s if stab_off == 0.0 else 1.45 * beat_s
            end_i = min(n_samples, int((t + stab_off + stab_len) * sr))
            for i in range(start_i, end_i):
                lt = (i - start_i) / sr
                env = min(1.0, lt / 0.025) * math.exp(-lt * 1.15)
                s = 0.0
                for k, f in enumerate(freqs):
                    detune = 1.0 + (k - 2) * 0.001
                    s += math.sin(2.0 * math.pi * f * detune * lt) * (0.24 / (1 + 0.14 * k))
                    s += math.sin(2.0 * math.pi * f * 2.0 * lt) * 0.05 * math.exp(-lt * 4.0)
                # warm sub bass
                s += math.sin(2.0 * math.pi * bfreq * lt) * 0.22 * math.exp(-lt * 1.4)
                buf[i] += s * env * 0.23 * amp_scale
        t += chord_dur
        idx += 1

    # 2. Tight modern fashion beat (kick, crisp finger-snap/snare, 16th-feel hats)
    step_s = beat_s / 2.0
    step = 0
    while step * step_s < total_sec:
        si = int(step * step_s * sr)
        pos = step % 8
        if pos in (0, 3, 5):
            k_len = min(n_samples - si, int(0.16 * sr))
            for j in range(k_len):
                lt = j / sr
                f_inst = 50.0 + 82.0 * math.exp(-lt * 36.0)
                env = math.exp(-lt * 16.0) * min(1.0, lt / 0.003)
                buf[si + j] += math.sin(2.0 * math.pi * f_inst * lt) * env * 0.26
        if pos in (2, 6):
            s_len = min(n_samples - si, int(0.095 * sr))
            for j in range(s_len):
                lt = j / sr
                env = math.exp(-lt * 30.0)
                noise = (rng.random() * 2.0 - 1.0)
                snap = math.sin(2.0 * math.pi * 240.0 * lt) * math.exp(-lt * 45.0)
                buf[si + j] += (noise * 0.09 + snap * 0.07) * env
        h_len = min(n_samples - si, int(0.03 * sr))
        vel = 0.032 if pos % 2 == 0 else 0.018
        for j in range(h_len):
            lt = j / sr
            env = math.exp(-lt * 95.0)
            buf[si + j] += (rng.random() * 2.0 - 1.0) * vel * env
        step += 1

    lp = 0.0
    alpha = 0.28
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


def synthesize_whoosh(out_wav: str, dur: float = 0.24, sr: int = 44100):
    rng = random.Random(11)
    n = int(dur * sr)
    lp = 0.0
    raw = bytearray()
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / dur)) ** 1.5
        alpha = 0.06 + 0.34 * math.sin(math.pi * (t / dur))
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
    bgm_path = os.path.join(WORK, "bgm_v2.wav")
    whoosh_path = os.path.join(WORK, "whoosh_v2.wav")
    synthesize_upbeat_chill_bgm(bgm_path, total_sec=50.0)
    synthesize_whoosh(whoosh_path)
    out_json = os.path.join(WORK, "audio_timeline_v2.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"segments": cleaned, "bgm": bgm_path, "whoosh": whoosh_path}, f, ensure_ascii=False, indent=2)
    print("Prepared v2 audio timeline:", out_json)
