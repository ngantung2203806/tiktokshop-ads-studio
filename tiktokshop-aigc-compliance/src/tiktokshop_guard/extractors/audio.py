"""Audio and AI Text-to-Speech (TTS) forensic feature extractor."""

from __future__ import annotations

import subprocess
from typing import Optional, Tuple

import numpy as np
from scipy import signal

from ..schemas import AudioSignals


def _extract_pcm_mono(video_path: str, target_sr: int = 44100) -> Optional[np.ndarray]:
    """Decode audio stream to float32 mono PCM via ffmpeg pipe."""
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        video_path,
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(target_sr),
        "-f",
        "f32le",
        "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=True, timeout=30)
    except Exception:
        return None
    if not proc.stdout:
        return None
    arr = np.frombuffer(proc.stdout, dtype=np.float32)
    return arr if arr.size > 0 else None


def _estimate_f0_autocorr(frames: np.ndarray, sr: int, fmin: float = 85.0, fmax: float = 320.0) -> np.ndarray:
    """Autocorrelation pitch tracker filtering out weak/polyphonic BGM frames."""
    min_lag = max(1, int(sr / fmax))
    max_lag = max(min_lag + 2, int(sr / fmin))
    f0_list = []

    for frame in frames:
        energy = float(np.mean(frame * frame))
        if energy < 5e-5:
            continue
        f_centered = frame - float(np.mean(frame))
        corr = np.correlate(f_centered, f_centered, mode="full")
        corr = corr[len(corr) // 2 :]
        if corr[0] <= 1e-9 or max_lag >= len(corr):
            continue
        corr_norm = corr / corr[0]
        segment = corr_norm[min_lag:max_lag]
        if segment.size == 0:
            continue
        peak_idx = int(np.argmax(segment))
        peak_val = float(segment[peak_idx])
        if peak_val >= 0.62:
            lag = min_lag + peak_idx
            f0_list.append(sr / float(lag))

    return np.array(f0_list, dtype=np.float32)


def extract_audio_signals(video_path: str, sample_rate: int = 44100) -> Tuple[AudioSignals, Optional[np.ndarray]]:
    """Extract acoustic & neural TTS forensic indicators + 16kHz audio buffer for ASR."""
    pcm = _extract_pcm_mono(video_path, target_sr=sample_rate)
    if pcm is None or pcm.size < sample_rate // 4:
        return AudioSignals(has_audio=False), None

    num_16k = int(round(pcm.size * 16000.0 / float(sample_rate)))
    audio_16k = signal.resample(pcm, num_16k).astype(np.float32) if num_16k > 0 else None

    rms = float(np.sqrt(np.mean(pcm * pcm) + 1e-12))
    rms_db = float(20.0 * np.log10(max(rms, 1e-7)))

    # Bandpass 600-3400 Hz to separate speech formants from BGM bass & cymbals
    sos_vocal = signal.butter(4, [600.0, 3400.0], btype="bandpass", fs=sample_rate, output="sos")
    vocal_pcm = signal.sosfiltfilt(sos_vocal, pcm).astype(np.float32)

    # High-band 2200-6500 Hz for genuine human breath aspiration detection
    sos_breath = signal.butter(3, [2200.0, 6500.0], btype="bandpass", fs=sample_rate, output="sos")
    breath_pcm = signal.sosfiltfilt(sos_breath, pcm).astype(np.float32)

    win_len = int(0.025 * sample_rate)
    hop_len = int(0.015 * sample_rate)
    n_frames = max(1, (pcm.size - win_len) // hop_len)
    if n_frames < 5:
        return AudioSignals(has_audio=True, sample_rate=sample_rate, rms_db=round(rms_db, 2)), audio_16k

    idx = np.arange(win_len)[None, :] + np.arange(n_frames)[:, None] * hop_len
    frames = vocal_pcm[idx]
    raw_frames = pcm[idx]
    breath_frames = breath_pcm[idx]

    frame_rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    frame_db = 20.0 * np.log10(np.maximum(frame_rms, 1e-7))
    raw_frame_db = 20.0 * np.log10(np.maximum(np.sqrt(np.mean(raw_frames * raw_frames, axis=1) + 1e-12), 1e-7))
    breath_db = 20.0 * np.log10(np.maximum(np.sqrt(np.mean(breath_frames * breath_frames, axis=1) + 1e-12), 1e-7))

    p90 = float(np.percentile(frame_db, 90))
    p25 = float(np.percentile(frame_db, 25))
    dynamic_range_db = max(0.0, float(np.percentile(frame_db, 95)) - float(np.percentile(frame_db, 10)))

    digital_silence_ratio = float(np.mean(raw_frame_db < -56.0))
    # Adaptive speech midpoint between BGM floor (p25) and speech peaks (p90)
    speech_threshold_db = max(-40.0, 0.45 * p25 + 0.55 * p90)
    speech_mask = frame_db >= speech_threshold_db
    speech_duration_ratio = float(np.mean(speech_mask))

    # Pause regularity across contiguous inter-phrase speech gaps (>=150ms)
    pause_lengths: list[int] = []
    cur = 0
    for is_sp in speech_mask:
        if not is_sp:
            cur += 1
        elif cur > 0:
            pause_lengths.append(cur)
            cur = 0
    if cur > 0:
        pause_lengths.append(cur)

    phrase_pauses = [p for p in pause_lengths if 10 <= p <= 80]
    if len(phrase_pauses) >= 3:
        p_arr = np.array(phrase_pauses, dtype=np.float32)
        cv = float(np.std(p_arr) / (np.mean(p_arr) + 1e-6))
        pause_regularity_score = float(np.clip(1.0 - (cv / 0.85), 0.0, 1.0))
    else:
        pause_regularity_score = 0.0

    # Spectral analysis via STFT (isolates speech delta spectrum above BGM floor)
    freqs, _, Zxx = signal.stft(pcm, fs=sample_rate, nperseg=2048, noverlap=1024)
    mag = np.abs(Zxx) + 1e-9
    power = mag * mag
    mean_spec = np.mean(power, axis=1)
    cum_power = np.cumsum(mean_spec)
    total_power = float(cum_power[-1]) + 1e-12
    rolloff_idx = int(np.searchsorted(cum_power, 0.96 * total_power))
    rolloff_hz = float(freqs[min(rolloff_idx, len(freqs) - 1)])

    stft_vocal_e = np.mean(power[(freqs >= 600.0) & (freqs <= 3400.0), :], axis=0)
    stft_sp_mask = stft_vocal_e >= float(np.percentile(stft_vocal_e, 55))
    p_sp = np.mean(power[:, stft_sp_mask], axis=1) if np.any(stft_sp_mask) else mean_spec
    p_bg = np.mean(power[:, ~stft_sp_mask], axis=1) if np.any(~stft_sp_mask) else np.zeros_like(mean_spec)
    d_mid = max(0.0, float(np.mean(p_sp[(freqs >= 4000.0) & (freqs <= 11000.0)] - p_bg[(freqs >= 4000.0) & (freqs <= 11000.0)])))
    d_hi = max(0.0, float(np.mean(p_sp[(freqs >= 12200.0) & (freqs <= 18500.0)] - p_bg[(freqs >= 12200.0) & (freqs <= 18500.0)])))
    if d_mid > 1e-10:
        hi_mid_ratio = d_hi / d_mid
        speech_hf_cliff = float(np.clip((0.032 - hi_mid_ratio) / 0.032, 0.0, 1.0))
    else:
        speech_hf_cliff = 0.0

    band_mask = (freqs >= 200.0) & (freqs <= 8000.0)
    band_power = power[band_mask, :]
    geo_mean = np.exp(np.mean(np.log(band_power + 1e-12), axis=0))
    arith_mean = np.mean(band_power, axis=0) + 1e-12
    spectral_flatness_mean = float(np.mean(geo_mean / arith_mean))

    # Pitch F0 & intra-syllable micro-jitter (filtering out octave jumps)
    voiced_frames = frames[speech_mask]
    if len(voiced_frames) > 150:
        voiced_frames = voiced_frames[:: max(1, len(voiced_frames) // 150)]
    f0_vals = _estimate_f0_autocorr(voiced_frames, sample_rate)
    if f0_vals.size >= 5:
        pitch_mean = float(np.median(f0_vals))
        smooth_diffs = []
        for i in range(len(f0_vals) - 1):
            ratio = f0_vals[i + 1] / max(f0_vals[i], 1e-3)
            if 0.78 <= ratio <= 1.28:
                smooth_diffs.append(abs(float(f0_vals[i + 1] - f0_vals[i])))
        if smooth_diffs:
            pitch_jitter = float(np.median(smooth_diffs) / max(pitch_mean, 1.0))
        else:
            pitch_jitter = 0.015
    else:
        pitch_mean = 0.0
        pitch_jitter = 0.0

    # Micro-breath events require sibilant aspiration (2.2-6.5kHz) right before vocal onset
    breath_events = 0
    for i in range(2, len(frame_db) - 2):
        if (
            not speech_mask[i]
            and speech_mask[i + 1]
            and -54.0 <= breath_db[i] <= -36.0
            and breath_db[i] >= frame_db[i] - 6.0
        ):
            breath_events += 1
    dur_sec = max(1.0, pcm.size / float(sample_rate))
    breath_rate = breath_events / dur_sec

    rolloff_cue = float(np.clip((13500.0 - rolloff_hz) / 4000.0, 0.0, 1.0)) if rolloff_hz > 0 else 0.0
    jitter_cue = float(np.clip((0.032 - pitch_jitter) / 0.025, 0.0, 1.0)) if pitch_jitter > 0 else 0.35
    silence_cue = float(np.clip(digital_silence_ratio * 2.2, 0.0, 1.0))
    breath_lack_cue = float(np.clip((0.35 - breath_rate) / 0.35, 0.0, 1.0))

    estimated_tts_prob = float(
        np.clip(
            0.34 * speech_hf_cliff
            + 0.22 * rolloff_cue
            + 0.18 * pause_regularity_score
            + 0.16 * jitter_cue
            + 0.06 * silence_cue
            + 0.04 * breath_lack_cue,
            0.0,
            1.0,
        )
    )

    signals = AudioSignals(
        has_audio=True,
        sample_rate=sample_rate,
        rms_db=round(rms_db, 2),
        dynamic_range_db=round(dynamic_range_db, 2),
        digital_silence_ratio=round(digital_silence_ratio, 4),
        pause_regularity_score=round(pause_regularity_score, 4),
        spectral_rolloff_hz=round(rolloff_hz, 1),
        spectral_flatness_mean=round(spectral_flatness_mean, 4),
        pitch_hz_mean=round(pitch_mean, 2),
        pitch_jitter_ratio=round(pitch_jitter, 5),
        breath_event_rate=round(breath_rate, 3),
        speech_duration_ratio=round(speech_duration_ratio, 4),
        estimated_tts_probability=round(estimated_tts_prob, 4),
    )
    return signals, audio_16k
