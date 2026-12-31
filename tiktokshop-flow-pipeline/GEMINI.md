---
description: Workspace rules for TikTok Shop AI video ads using Antigravity, Google Flow (Pro), and TobyFlow.
---

# Project Rules: TikTok Shop Video Pipeline (`Antigravity + Google Flow + TobyFlow`)

## 1. Core Pipeline Contract
- Every campaign follows the 6-stage folder flow:
  1. `01_product/` — Real product photos + `product_brief.json`
  2. `02_scripts/` — Structured storyboard JSON (`<campaign>.json`) with 4–6 scenes + 3–5 Hook variants
  3. `03_prompts/` — Generated TobyFlow batch `.txt` files (1 prompt per line) + `.json` manifest
  4. `04_raw_assets/` — Approved keyframes and downloaded video clips (`scene_01.mp4`, `scene_02.mp4`...)
  5. `05_audio_subs/` — Vietnamese voiceover audio, BGM, and `.srt` subtitles
  6. `06_exports/` — Final `1080x1920` (9:16, H.264/AAC, 30fps) TikTok Shop MP4 files
- Always activate the workspace skill `.agents/skills/tiktokshop-flow-pipeline/SKILL.md` when running or creating a campaign.

## 2. Google Flow (Google AI Pro) Credit & Quality Guardrails
- User account tier is **Google AI Pro** (`1,000 credits/month` + `50 free daily credits`).
- **Two-stage rule (mandatory for product fidelity):** NEVER jump straight to Text-to-Video for branded products. Always generate **`9:16` Keyframe images first** via Nano Banana (`0 credits`) using real product reference photos, then run **Image-to-Video** with subtle, controlled camera motion so labels/logos stay intact.
- **Resolution ceiling:** Maximum video upscale on Google AI Pro is **`1080p`** (0 credits for clips ≤10s). NEVER configure or recommend `4K` video upscale on Google AI Pro (4K is Ultra-only).
- **Default credit-efficient model choices:**
  - `Veo 3.1 Lite`: `10 credits/clip` (4s/6s/8s at 720p, free 1080p upscale) — most reliable batch choice.
  - `Omni Flash 1.2 (360p draft)`: `1 credit/sec` (≤10s), then upscale approved takes to `1080p` (`0 credits` for ≤10s).
- **Pre-batch safety:** Always instruct testing 1–2 scenes before submitting a full batch queue in TobyFlow.

## 3. Dual-Mode TobyFlow Integration
- **Mode A (TobyFlow Free / File Bridge — default when MCP is not connected):**
  - Export clean 1-line-per-prompt `.txt` files to `03_prompts/` using `scripts/export_tobyflow_prompts.py`.
  - After user downloads clips via TobyFlow, ingest and inspect them using `scripts/ingest_raw_assets.py`.
- **Mode B (TobyFlow Premium MCP — active when `tobyflow` MCP tools are available):**
  - Always call `get_provider_status` first before any generation.
  - Poll `get_job` until completion and verify returned result counts before reusing saved results as references.

## 4. TikTok Shop Policy & Conversion Guardrails
- **Run `scripts/check_policy.py` on every script and subtitle file** before generating media or exporting video.
- Never use banned or high-risk claims in Vietnamese voiceovers or on-screen text:
  - Absolute/medical guarantees: *"cam kết 100%"*, *"hiệu quả tức thì"*, *"chữa khỏi"*, *"trị dứt điểm"*, *"vĩnh viễn"*, *"tốt nhất thị trường"*, *"số 1 Việt Nam"*.
  - Off-platform traffic diversion: *"nhắn Zalo"*, *"qua Facebook"*, *"inbox ngoài"*, phone numbers or external links.
  - Unverified disparagement of named competitor brands.
- **TikTok Safe Zone for subtitles & overlays (`1080x1920`):**
  - Keep burned-in captions within the lower-middle safe area (`MarginV >= 320` px from bottom, `MarginR >= 160` px from right edge, `MarginL >= 60` px from left edge) so TikTok's right action buttons and bottom description/product anchor never cover text.
- **Prompting rules for Google Flow:**
  - Write image and video prompts in clear, concrete **English** (natural smartphone/UGC lighting, clean textures, explicit `vertical 9:16 framing`, subtle camera movement, no floating random text unless matching real product packaging).
  - Keep Vietnamese text strictly in voiceover (`vi`) and `.srt` subtitles added during FFmpeg post-production—never ask AI video models to render Vietnamese text on screen.
