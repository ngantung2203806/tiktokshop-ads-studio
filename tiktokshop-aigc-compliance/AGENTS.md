# AGENTS.md — TikTok Shop AIGC Compliance Guard

Guide for coding agents (OpenAI Codex, Antigravity, Claude Code) working in this repository.

## Project Purpose
Hybrid local-first + optional cloud multimodal system that:
1. Detects whether a video is a TikTok Shop promotional/affiliate marketing video.
2. Detects AI-generated content (AIGC) across container metadata/C2PA, visual/optical-flow/FFT forensics, audio TTS spectral forensics, Vietnamese Whisper ASR, and EasyOCR.
3. Evaluates compliance against TikTok Shop policies (including Vietnam Seller University *Nội dung không tương tác* rules, AIGC disclosure, misleading claims, and pricing risks) with dynamic CHR (`0..200`) risk tiers.
4. Supports real violation feedback learning (`data/violation_feedback.jsonl` with sample weights), FFmpeg auto-remediation (`fix`), and Appeal Kit generation (`appeal`).

## Environment & Key Commands (Windows PowerShell)
- Virtualenv Python: `.\.venv\Scripts\python.exe`
- CLI entry point: `.\.venv\Scripts\tiktokshop-guard.exe`
- System dependencies required on `PATH`: `ffmpeg` and `ffprobe`.
- Run all tests:
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- Train / evaluate ML ensemble models (`artifacts/models/tiktokshop_guard_bundle.joblib`):
  ```powershell
  .\.venv\Scripts\tiktokshop-guard.exe train --samples 1800
  .\.venv\Scripts\tiktokshop-guard.exe eval
  ```
- Run Web Dashboard (5 tabs):
  ```powershell
  .\.venv\Scripts\tiktokshop-guard.exe serve --host 127.0.0.1 --port 8090
  ```

## Architecture Map
- `src/tiktokshop_guard/schemas.py` — Pydantic v2 schemas (`AuditReport`, `VisualSignals`, `AudioSignals`, `TextSignals`, `RemediationResult`, `AppealKit`).
- `src/tiktokshop_guard/extractors/`
  - `metadata.py`: `ffprobe` + MP4 box/atom scanner (skips `mdat` payload) for C2PA & AI tool tags.
  - `visual.py`: OpenCV/NumPy/SciPy forensics (9:16, scene cuts, static frames, masked Ken Burns zoompan, spatial static overlay >=50%, loop/GIF repetition, split-screen asymmetry, delogo box detector, FFT decay, face/overlay occlusion).
  - `audio.py`: `ffmpeg` PCM extraction, 600–3400 Hz speech-band isolation, 12 kHz STFT BGM-subtracted cliff for neural TTS detection, F0 jitter, silence/pause regularity.
  - `asr.py` & `ocr.py`: Offline `faster-whisper` and `EasyOCR` (`vi`+`en`) cached under `artifacts/cache/`.
  - `text_analyzer.py`: Diacritic-aware + ASCII-folded Vietnamese pattern engine (promo/CTA, safe vs hard-coded prices, medical/exaggerated claims, profanity/offensive, screen-recording UI, disclosure hits).
- `src/tiktokshop_guard/ml/` — Feature vector (`features.py`), weighted dataset + feedback loader (`dataset.py`), multi-model ensemble trainer (`trainer.py`), predictor (`predictor.py`).
- `src/tiktokshop_guard/policies/` — `policy_catalog.json` + CHR-tiered evaluation engine (`engine.py`).
- `src/tiktokshop_guard/llm/` — Optional cloud multimodal auditors (`gemini_auditor.py` via `google-genai`, `openai_auditor.py` via OpenAI Vision `httpx` client).
- `src/tiktokshop_guard/feedback/` — TikTok Shop violation ticket OCR/text parser & JSONL feedback store.
- `src/tiktokshop_guard/remediation/` — FFmpeg auto-fix pipeline (`fixer.py`).
- `src/tiktokshop_guard/appeal/` — Bilingual TikTok App appeal kit generator (`generator.py`).
- `src/tiktokshop_guard/web/` — FastAPI app (`app.py`) and single-page UI (`static/index.html`).

## Coding Conventions
- Keep all local extractors, ML inference, FFmpeg auto-fix, and tests 100% functional **offline without cloud API keys**.
- OpenCV on this environment is `opencv-python-headless` 5.1+ (`cv2.CascadeClassifier` is unavailable; keep YCrCb skin-ROI fallback intact).
- Never commit `.venv/`, `artifacts/cache/`, `artifacts/remediated/`, `.mp4` files, or `.env`.
- Always run `.\.venv\Scripts\python.exe -m pytest -v` after edits, and re-run `tiktokshop-guard train` whenever `FEATURE_SPECS` in `ml/features.py` changes.
