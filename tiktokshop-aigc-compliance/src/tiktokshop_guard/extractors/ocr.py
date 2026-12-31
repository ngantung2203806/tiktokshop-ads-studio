"""Vietnamese & English on-screen text OCR extractor using EasyOCR."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

from ..schemas import KeyframePreview, OcrEntry

_OCR_READER = None
DEFAULT_OCR_CACHE_DIR = Path(__file__).resolve().parents[3] / "artifacts" / "cache" / "easyocr"


def _get_easyocr_reader():
    global _OCR_READER
    if _OCR_READER is None:
        import easyocr

        cache_dir = Path(os.environ.get("TIKTOK_GUARD_OCR_CACHE", str(DEFAULT_OCR_CACHE_DIR)))
        cache_dir.mkdir(parents=True, exist_ok=True)
        _OCR_READER = easyocr.Reader(
            ["vi", "en"],
            gpu=False,
            verbose=False,
            model_storage_directory=str(cache_dir),
            user_network_directory=str(cache_dir),
        )
    return _OCR_READER


def _normalize_dedupe_key(text: str) -> str:
    return " ".join(text.lower().split())


def extract_ocr_signals(
    keyframes: List[Tuple[float, np.ndarray]],
    keyframe_previews: Optional[List[KeyframePreview]] = None,
    enabled: bool = True,
) -> Tuple[List[OcrEntry], str, str]:
    """Run OCR on sampled video keyframes and annotate keyframe previews.

    Returns (ocr_entries, combined_unique_text, engine_status).
    """
    if not enabled or not keyframes:
        return [], "", "skipped"

    try:
        reader = _get_easyocr_reader()
    except Exception as exc:
        return [], "", f"ocr_unavailable:{type(exc).__name__}"

    entries: List[OcrEntry] = []
    seen_texts: set[str] = set()
    unique_lines: List[str] = []

    for idx, (ts, bgr) in enumerate(keyframes):
        h, w = bgr.shape[:2]
        if w > 720:
            scale = 720.0 / float(w)
            proc = cv2.resize(bgr, (720, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
        else:
            proc = bgr
        pw = max(1, proc.shape[1])
        ph = max(1, proc.shape[0])
        rgb = cv2.cvtColor(proc, cv2.COLOR_BGR2RGB)

        try:
            results = reader.readtext(rgb, detail=1, paragraph=False)
        except Exception:
            continue

        # Sort OCR boxes in natural reading order (line buckets of 28px top-to-bottom, then left-to-right)
        def _reading_order(item):
            bbox = item[0]
            cx = sum(pt[0] for pt in bbox) / max(1, len(bbox))
            cy = sum(pt[1] for pt in bbox) / max(1, len(bbox))
            return (int(cy // 28), cx)

        frame_lines: List[str] = []
        for bbox, text, conf in sorted(results, key=_reading_order):
            cleaned = " ".join(str(text).split()).strip()
            if not cleaned or float(conf) < 0.25 or len(cleaned) < 2:
                continue
            xs = [float(pt[0]) for pt in bbox]
            ys = [float(pt[1]) for pt in bbox]
            cy = sum(ys) / max(1, len(ys))
            if cy < ph * 0.20:
                region = "top_margin"
            elif cy > ph * 0.78:
                region = "bottom_margin"
            else:
                region = "safe_zone"

            bbox_norm = (
                round(max(0.0, min(1.0, min(xs) / pw)), 3),
                round(max(0.0, min(1.0, min(ys) / ph)), 3),
                round(max(0.0, min(1.0, max(xs) / pw)), 3),
                round(max(0.0, min(1.0, max(ys) / ph)), 3),
            )
            entries.append(OcrEntry(timestamp_sec=ts, text=cleaned, region=region, bbox_norm=bbox_norm))
            frame_lines.append(cleaned)
            key = _normalize_dedupe_key(cleaned)
            if key not in seen_texts:
                seen_texts.add(key)
                unique_lines.append(cleaned)

        if keyframe_previews is not None and idx < len(keyframe_previews):
            keyframe_previews[idx].ocr_snippet = " | ".join(frame_lines[:5])

    return entries, " | ".join(unique_lines), "easyocr:vi+en"
