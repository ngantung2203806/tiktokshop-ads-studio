# AGENTS.md — Multi-Model Guide for TikTok Shop Ads Studio

This repository is a unified monorepo for **TikTok Shop vertical (`9:16`, `1080×1920`) ad production, prompt automation, FFmpeg post-production, and AIGC policy compliance**.

All coding agents (Antigravity, Gemini CLI, Claude Code, OpenAI Codex, Cursor, Windsurf, OpenCode) should read this file first before modifying code, generating prompts, or running pipelines.

---

## ChatGPT → Google Flow Web

Use [GOOGLE_FLOW.md](tiktokshop-flow-pipeline/GOOGLE_FLOW.md) for Flow or GG Flow. The default is the signed-in, browser-enabled ChatGPT session. Use the browser to fill the actual project from `flow_direct.py`, including uploads in array order. The planner alone never generates media. No TobyFlow, Gemini API, extension or background webhook is required. Use the legacy exporter only on request.

A preview ends before Generate. For authorized generation check the live price and user budget, reserve each job once, match its result and verify the download. Check existing pending runs before resubmission. Never commit staged inputs, session state or private project links.

## 1. Repository Map & Source of Truth

| Subproject | Purpose | Entry Docs & Configs |
| :--- | :--- | :--- |
| `tiktokshop-google-flow/` | **Active production specs & batch prompts** for Google Flow / Omni Flash 1.2 (`S05`, `S09`, `S11+` standards) and clean shared character models (`00_shared_models/`) | `00_standards/00_Huong_dan_Bo_Model_Dung_Chung.md`, `00_standards/01_Quy_chuan_van_hanh_S11_Omni_Flash_15s.md` |
| `tiktokshop-omni-studio/` | **Product registry & pre-flight validator** for SKUs `S01–S11+`, 5-script matrix (`A–E`), and video tracking checklists | `config/shop_profile.json`, `config/products_registry.json`, `scripts/pipeline_helper.py` |
| `tiktokshop-flow-pipeline/` | **6-stage automation CLI**: TikTok Shop policy linter, Google Flow Web via the ChatGPT browser (legacy TobyFlow export on request), `ffprobe` ingestor, `edge-tts` voiceover generator, and FFmpeg safe-zone video assembler | `GEMINI.md`, `scripts/check_policy.py`, `scripts/assemble_tiktok_video.py` |
| `tiktokshop-aigc-compliance/` | **Local-first AIGC & TikTok Shop Policy Guard v2**: forensics extractors, CHR risk tiers (`standard`/`strict`/`recovery`), ML ensemble, FFmpeg auto-fix, feedback loop, Appeal Kit, FastAPI dashboard | `AGENTS.md`, `pyproject.toml`, `src/tiktokshop_guard/` |
| `s4-tiktokshop-video/` | **HyperFrames reference case study (`S04`)**: HTML/CSS/GSAP vertical ad compositions + strict QA audit | `AGENTS.md`, `SPEC.md`, `REVIEW.md` |
| `s4-tiktok-video/` | **Archived Python/FFmpeg reference (`S04`)**: v1–v3 FFmpeg + `edge-tts` + `.ass` subtitle build scripts (requires external local assets in `assets/` or `S4_ASSETS_DIR`) | `build_video_v3.py`, `generate_vo_v3.py`, `prepare_audio_v3.py` |

Workspace-level skills live in `.agents/skills/` (and subproject copies under `tiktokshop-omni-studio/.agents/skills/` and `tiktokshop-flow-pipeline/.agents/skills/`).

---

## 2. Hard Rules Across All Models

### A. TikTok Shop Policy & Safe-Zone Guardrails
1. **Never put banned/high-risk claims** in Vietnamese voiceovers or burned-in text:
   - Absolute/medical guarantees (*"cam kết 100%"*, *"hiệu quả tức thì"*, *"chữa khỏi"*, *"trị dứt điểm"*, *"vĩnh viễn"*, *"số 1 Việt Nam"*).
   - Off-platform traffic diversion (*"nhắn Zalo"*, *"qua Facebook"*, *"inbox ngoài"*, phone numbers, external URLs).
   - Hard-coded Flash Sale prices (e.g., *"135.477đ"*, *"chỉ 99k"*) that risk price-mismatch penalties; use safe phrasing (*"xem ưu đãi tại giỏ hàng góc trái"*).
   - False material claims (e.g., never call faux-leather `S09` *"da thật"* — use *"vân da"*).
2. **Always run policy checks** before rendering or exporting:
   - Text/JSON/SRT scripts: `python tiktokshop-flow-pipeline/scripts/check_policy.py <file>`
   - Rendered MP4 videos: `tiktokshop-guard audit <video.mp4> --chr-score <score>`
3. **TikTok `1080×1920` Safe Zone:** Keep burned subtitles and overlays inside `MarginV >= 320` (bottom), `MarginR >= 160` (right rail), `MarginL >= 60` (left), and keep the bottom-left shopping cart anchor corner clear.
4. **AIGC Disclosure:** When publishing videos containing AI visuals or neural TTS, remind the operator to enable TikTok's **"AI-generated content" (`Nội dung do AI tạo`)** toggle.

### B. Shared Character Models & Reference Image Hygiene
1. **Canonical clean models (watermark-free):**
   - `tiktokshop-google-flow/00_shared_models/MODEL_NAM.png` and `MODEL_NU.png`
   - Mirrored identically in `tiktokshop-omni-studio/00_MODELS/MODEL_NAM.png` and `MODEL_NU.png`
   - Standards: waist-up framing, 50mm eye-level lens, plain crew-neck t-shirt (no blazers/collars/logos), natural everyday look (no celebrity/idol keywords).
2. **Omni Flash 1.2 (`gemini-omni-1.2-flash`) Prompting Rules:**
   - Maximum **6 reference images per request**.
   - Bind images in natural language order (`first image`, `second image`, ...) matching the exact `"image"` array order in `jobs.json`. Never use deprecated `<IMAGE_REF_N>` or `<FIRST_FRAME>` tags.
   - Start R2V prompts with: `"Use all provided images strictly as character and garment reference images rather than literal starting frames."`
   - Keep English prompts strictly focused on visuals + SFX (`No dialogue, no on-screen text`); add Vietnamese voiceover and captions in post-production (`FFmpeg` / `CapCut`).
   - Prefer clean `SP`/`TK`/`CT` product images; avoid `QC` promo posters, multi-panel collages, or text-heavy size charts whenever clean product flats exist.
3. **Google AI Pro Credit Guardrails:**
   - Prefer two-stage Keyframe (`Nano Banana`, `0 credits`) → Image-to-Video (`Veo 3.1 Lite` or `Omni Flash 1.2` `360p` test draft → free `1080p` upscale for clips `<=10s`). Never configure `4K` video upscale on Google AI Pro.

### C. Engineering & Testing Conventions
- **Never commit** `.env`, API keys, `.venv/`, `node_modules/`, heavy `.mp4`/`.wav`/`.mp3` renders, `.joblib` bundles, or Whisper/EasyOCR caches.
- **Keep paths portable** (relative paths or `Path(__file__).resolve()`); do not hardcode machine-specific user directories.
- **Verification commands after changes:**
  - `tiktokshop-omni-studio`: `python scripts/pipeline_helper.py status` and `python scripts/pipeline_helper.py validate <CODE>`
  - `tiktokshop-flow-pipeline`: `python scripts/check_policy.py <script.json>`
  - `tiktokshop-aigc-compliance`: `pytest -v` (inside its virtualenv; all local extractors, ML inference, FFmpeg auto-fix, and tests must remain 100% offline-capable without cloud API keys)
  - `s4-tiktokshop-video`: `npm run check` (HyperFrames strict safe-zone & contrast check)
