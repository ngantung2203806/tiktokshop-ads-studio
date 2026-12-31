"""Offline Vietnamese narration, timed from the synthesized PCM, not a reading-speed estimate."""
from __future__ import annotations

from functools import lru_cache
from importlib.util import find_spec
import json
import re
import subprocess
import sys
import wave

import numpy as np

from flow_plan import require
from generate_voiceover import fmt_srt_time
from scriptwriter import TIMES, validate
from setup_product_vision import ROOT as CLIP_ROOT, verified
from setup_voice_vi import ROOT, MODEL, FILES

# Portable desktop installs can share ONNX Runtime with the existing image analyzer.
for directory in (ROOT / "runtime", CLIP_ROOT / "runtime"):
    if directory.is_dir() and str(directory) not in sys.path:
        sys.path.append(str(directory))

RATE = 22050
SPEAKERS = (
    ("Ngọc Lan · Nữ Bắc", 1.0), ("Minh Anh · Nữ Bắc", 1.2), ("Quang Huy · Nam Bắc", 1.2),
    ("Thu Hà · Nữ Bắc", 1.2), ("Yến Nhi · Nữ Nam", 1.0),
)
SPEEDS = {"calm": .9, "normal": 1., "brisk": 1.1}
READ_AS = {"tweed": "tuýt", "size": "sai", "jeans": "jin", "denim": "đe nim", "polo": "pô lô",
           "hoodie": "hu đi", "sweater": "sờ que tơ", "tiktok": "tích tốc"}


def available():
    return (all((ROOT / name).is_file() for name in FILES) and
            all(find_spec(pkg) for pkg in ("onnxruntime", "piper_tts")))


@lru_cache(maxsize=1)
def engine():
    require(available() and all(verified(ROOT / name, sha) for name, sha in FILES.items()),
            "Hãy chạy SetupVoiceVI.cmd để cài hoặc kiểm tra giọng đọc.")
    import onnxruntime as ort
    from piper_tts import PiperVoice, PiperConfig
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(str(ROOT / MODEL), opts, providers=["CPUExecutionProvider"])
    config = PiperConfig.from_dict(json.loads((ROOT / (MODEL + ".json")).read_bytes()))
    return PiperVoice(session, config)


def phrases(text):
    """Keep complete words, prefer punctuation and avoid stranding a single word on the next cue."""
    words = text.split()
    require(all(len(w) <= 24 for w in words), "Có từ quá dài. Hãy viết tách từ trong Kịch bản.")
    if len(words) <= 10 and len(text) <= 47:
        return [text]
    choices = []
    for i in range(2, min(len(words), 11)):
        head = " ".join(words[:i])
        if len(head) <= 47 and len(words) - i != 1:
            cost = abs(i - len(words) / (3 if len(words) > 19 else 2))
            if words[i-1].endswith((".", "?", "!", ",", "…")):
                cost -= 3
            if words[i-1].casefold() in {"những", "các", "một", "và", "khi", "với", "của", "màu", "để",
                                         "từ", "sợi", "phần", "đến", "hay", "cùng", "trên", "bên"}:
                cost += 4
            if words[i].casefold() in {"và", "khi", "hay", "rồi", "nhưng", "để", "còn"}:
                cost -= 1.5
            choices.append((cost, i))
    require(choices, "Hãy rút ngắn câu để phụ đề vừa khung hình.")
    _, cut = min(choices)
    return [" ".join(words[:cut]), *phrases(" ".join(words[cut:]))]


def speak(text, speaker, speed):
    model = engine()
    from piper_tts import SynthesisConfig
    config = SynthesisConfig(speaker_id=speaker, length_scale=SPEAKERS[speaker][1]/SPEEDS[speed])
    # Keep the exact approved spelling in the subtitles. Adapt a few common loan words only for speech.
    spoken = re.sub(r"\w+", lambda m: READ_AS.get(m[0].casefold(), m[0]), text)
    samples = []
    for chunk in model.synthesize(spoken, config):
        require(chunk.sample_rate == RATE, "Sai tần số giọng đọc. Cài lại SetupVoiceVI.cmd.")
        if samples:
            samples.append(np.zeros(int(.09 * RATE), np.float32))
        samples.append(chunk.audio_float_array.reshape(-1))
    require(samples, "Không tạo được tiếng. Hãy kiểm tra lời thoại.")
    data = np.concatenate(samples)
    active = np.flatnonzero(np.abs(data) > .008)
    require(active.size and np.isfinite(data).all(), "Không nhận được tiếng đọc rõ.")
    data = data[max(0, active[0]-int(.025*RATE)):active[-1]+int(.055*RATE)]
    return np.clip(data * 26500, -32000, 32000).astype("<i2")


def compress(samples, factor):
    """Speed up a slightly long take without changing pitch. Never truncate speech."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "s16le", "-ar", str(RATE),
           "-ac", "1", "-i", "pipe:0", "-af", f"atempo={factor:.6f}", "-f", "s16le", "pipe:1"]
    result = subprocess.run(cmd, input=samples.tobytes(), capture_output=True, timeout=15,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    require(not result.returncode and result.stdout, "FFmpeg chưa căn được tốc độ đọc.")
    return np.frombuffer(result.stdout, dtype="<i2")


def timeline(lines, speaker, speed):
    require(type(speaker) is int and 0 <= speaker < len(SPEAKERS) and speed in SPEEDS, "Chọn giọng và tốc độ.")
    lines = validate(lines)
    require(not any(re.search(r"[\[\]{}<>\\]|-->", text) or len(re.findall(r"\d", text)) > 12
                    for text in lines), "Bỏ mã định dạng và viết số dài thành chữ trước khi đọc.")
    track = np.zeros(15 * RATE, dtype="<i2")
    cues = []
    for i, (line, (start, end)) in enumerate(zip(lines, TIMES)):
        parts = phrases(line)
        chunks = [speak(part, speaker, speed) for part in parts]
        gap = round(.09 * RATE)
        cursor = round((start + .12) * RATE)
        stop = round((end - .10) * RATE)
        space = stop - cursor - (len(parts)-1)*gap
        factor = sum(map(len, chunks)) / space
        error = f"Lời cảnh {start}–{end}s quá dài. Chọn nhịp nhanh hoặc rút gọn câu trong Kịch bản."
        if factor > 1:
            require(factor <= 1.28, error)
            chunks = [compress(chunk, factor * 1.02) for chunk in chunks]
        for text, chunk in zip(parts, chunks):
            finish = cursor + len(chunk)
            require(finish <= stop and len(chunk) > 0, error)
            track[cursor:finish] = chunk
            cues.append(dict(scene=i, start=round(cursor/RATE, 3), end=round(finish/RATE, 3), text=text))
            cursor = finish + gap
    return track, cues


def save_track(folder, track, cues):
    with wave.open(str(folder / "voice.wav"), "wb") as out:
        out.setparams((1, 2, RATE, len(track), "NONE", "not compressed"))
        out.writeframes(track.tobytes())
    srt = "".join(f"{n}\n{fmt_srt_time(c['start'])} --> {fmt_srt_time(c['end'])}\n{c['text']}\n\n"
                  for n, c in enumerate(cues, 1))
    (folder / "voice.srt").write_text(srt, encoding="utf-8")


if __name__ == "__main__":
    speak("Xin chào, bạn muốn nghe thử giọng nào?", 0, "normal")
    print("Đã kiểm tra giọng đọc tiếng Việt trên máy.")
