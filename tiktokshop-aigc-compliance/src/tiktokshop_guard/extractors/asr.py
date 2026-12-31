"""Automatic Speech Recognition (ASR) for Vietnamese/English marketing videos using faster-whisper."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from ..schemas import TranscriptSegment

_WHISPER_CACHE: dict[str, object] = {}
DEFAULT_WHISPER_CACHE_DIR = Path(__file__).resolve().parents[3] / "artifacts" / "cache" / "whisper"


def _get_whisper_model(model_size: str):
    if model_size in _WHISPER_CACHE:
        return _WHISPER_CACHE[model_size]
    from faster_whisper import WhisperModel

    device = os.environ.get("TIKTOK_GUARD_WHISPER_DEVICE", "cpu")
    compute_type = "int8" if device == "cpu" else "float16"
    cache_dir = Path(os.environ.get("TIKTOK_GUARD_WHISPER_CACHE", str(DEFAULT_WHISPER_CACHE_DIR)))
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=str(cache_dir),
            local_files_only=True,
        )
    except Exception:
        model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=str(cache_dir),
            local_files_only=False,
        )
    _WHISPER_CACHE[model_size] = model
    return model


def extract_asr_signals(
    audio_16k: Optional[np.ndarray],
    model_size: Optional[str] = None,
    enabled: bool = True,
) -> Tuple[List[TranscriptSegment], str, str, str]:
    """Transcribe 16kHz float32 audio buffer.

    Returns (segments, full_text, detected_language, engine_status).
    """
    if not enabled or audio_16k is None or audio_16k.size < 4000:
        return [], "", "unknown", "skipped_no_audio" if audio_16k is None else "skipped"

    chosen_size = model_size or os.environ.get("TIKTOK_GUARD_WHISPER_MODEL", "base")
    try:
        model = _get_whisper_model(chosen_size)
        segments_iter, info = model.transcribe(
            audio_16k,
            beam_size=3,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 250},
        )
        segs: List[TranscriptSegment] = []
        texts: List[str] = []
        for seg in segments_iter:
            txt = seg.text.strip()
            if txt:
                segs.append(
                    TranscriptSegment(
                        start_sec=round(float(seg.start), 2),
                        end_sec=round(float(seg.end), 2),
                        text=txt,
                    )
                )
                texts.append(txt)
        lang = getattr(info, "language", None) or "unknown"
        return segs, " ".join(texts), str(lang), f"faster-whisper:{chosen_size}"
    except Exception as exc:
        return [], "", "unknown", f"asr_unavailable:{type(exc).__name__}"
