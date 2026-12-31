---
name: tiktokshop-flow-pipeline
description: >-
  End-to-end TikTok Shop ad video production workflow combining Antigravity,
  Google Flow (Google AI Pro), and TobyFlow (Free batch mode or Premium MCP).
  Use whenever the user wants to create a TikTok Shop product ad campaign,
  write multi-hook scripts, export TobyFlow batch prompts, inspect downloaded
  Google Flow clips, generate Vietnamese voiceovers, or assemble final 9:16
  TikTok Shop MP4 videos.
---

# TikTok Shop Video Pipeline (`Antigravity + Google Flow + TobyFlow`)

Follow this 6-stage runbook whenever producing a TikTok Shop product ad campaign.

> **Monorepo working directory:** Run all commands below from `tiktokshop-flow-pipeline/`.

## Stage 1: Product Intake (`01_product/`)
1. Collect from the user (or read existing files in `01_product/`):
   - Real product images (front, angle, texture/detail).
   - `01_product/product_brief.json` (use [product_brief.template.json](../../../tiktokshop-flow-pipeline/01_product/product_brief.template.json) as schema).
2. Confirm core selling points (3–5 concrete USPs), target buyer, pain point, price/promo angle, and visual appearance details (exact color, bottle/box shape, label placement) to lock consistency across prompts.

## Stage 2: Storyboard, Multi-Hook Script & Policy Check (`02_scripts/`)
1. Draft `02_scripts/<campaign_slug>.json` following the schema in [sample_campaign.json](../../../tiktokshop-flow-pipeline/02_scripts/sample_campaign.json):
   - Total target length: **15–30 seconds**, split into **4–6 scenes** (each **4–6s** to fit Google Flow Veo 3.1 Lite / Omni clips cleanly).
   - Use **PAS** or **AIDA** conversion flow: `Hook (0–3s) -> Pain/Context -> Product Demo -> Proof/Benefit -> TikTok Shop CTA (chỉ giỏ hàng góc trái)`.
   - Include **3 Hook variants** (`hook_a`, `hook_b`, `hook_c`) sharing the same body scenes for A/B ad testing.
   - Write `image_prompt` and `video_prompt` in concrete **English** specifying `vertical 9:16`, realistic lighting, and subtle camera motion (no AI-generated Vietnamese text).
   - Write `voiceover_vi` and `caption_vi` in crisp, conversational Vietnamese.
2. Run policy verification immediately:
   ```powershell
   python scripts/check_policy.py 02_scripts/<campaign_slug>.json
   ```
   Fix every `ERROR` (banned claim) and review every `WARN` before proceeding.

## Stage 3: Export Prompts & Credit Estimate for TobyFlow (`03_prompts/`)
1. Run [export_tobyflow_prompts.py](../../../tiktokshop-flow-pipeline/scripts/export_tobyflow_prompts.py):
   ```powershell
   python scripts/export_tobyflow_prompts.py 02_scripts/<campaign_slug>.json
   ```
2. This produces:
   - `03_prompts/<campaign>_01_keyframes_nanobanana.txt` (1 prompt/line for TobyFlow Batch Generate — Nano Banana `0 credits`)
   - `03_prompts/<campaign>_02_videos_ggflow.txt` (1 prompt/line for TobyFlow Image-to-Video)
   - `03_prompts/<campaign>_tobyflow_manifest.json` (structured workflow/MCP manifest)
   - A console credit estimate for **Veo 3.1 Lite** vs **Omni Flash 1.2 (360p draft / 720p)** on Google AI Pro.

## Stage 4: Execute Generation on Google Flow + TobyFlow
- **If `tobyflow` MCP tools are connected (Premium mode):**
  1. Call `get_provider_status` and confirm Google Flow is signed in and ready.
  2. Upload real product photo(s) via `upload_ref` into the current Flow project.
  3. Generate Keyframe images first (`gen_image`), poll `get_job`, inspect saved results via `list_saved_results`, and confirm product fidelity.
  4. Generate video clips (`gen_video` or `run_workflow`) using approved keyframes, staying at `<= 1080p` (never `4K` on Google AI Pro).
- **If MCP is NOT connected (TobyFlow Free / File Bridge mode):**
  1. Hand the user the exact `.txt` files in `03_prompts/` with a short checklist:
     - Phase 1: Paste `01_keyframes_nanobanana.txt` into TobyFlow Batch Generate with real product photos attached as Ingredients (`9:16`). Approve best images.
     - Phase 2: Run 1–2 test scenes first, then paste `02_videos_ggflow.txt` for Image-to-Video (`Veo 3.1 Lite` or `Omni 360p -> 1080p upscale`). Never choose `4K` on Google AI Pro.
  2. Wait until the user confirms clips are downloaded.

## Stage 5: Ingest & Inspect Raw Clips (`04_raw_assets/`)
1. Run [ingest_raw_assets.py](../../../tiktokshop-flow-pipeline/scripts/ingest_raw_assets.py) to import (if needed) and inspect every clip via `ffprobe`:
   ```powershell
   python scripts/ingest_raw_assets.py --source "$env:USERPROFILE\Downloads\tobyflow_mcp" --copy
   ```
   Or inspect files already placed in `04_raw_assets/`:
   ```powershell
   python scripts/ingest_raw_assets.py --dir 04_raw_assets
   ```
2. Check the audit output:
   - Flag any clip still at `360p` (remind user to upscale to `1080p` inside Google Flow for `0 credits` instead of stretching low-res video).
   - Flag any horizontal (`16:9`) clip or overly short clip.
   - If Veo/Gemini visible watermarks appear and need cleanup on owned assets, the local `gwr` tool is available on this machine.

## Stage 6: Voiceover, Subtitles & Final 9:16 Assembly (`05_audio_subs/` -> `06_exports/`)
1. Generate Vietnamese neural voiceover and synced `.srt` subtitles using [generate_voiceover.py](../../../tiktokshop-flow-pipeline/scripts/generate_voiceover.py) (note: requires network access for `edge-tts`):
   ```powershell
   python scripts/generate_voiceover.py 02_scripts/<campaign_slug>.json --hook hook_a --voice vi-VN-HoaiMyNeural
   ```
   *(Or accept user-recorded `.mp3`/`.wav` voiceover in `05_audio_subs/`.)*
2. Run policy check on the final `.srt`:
   ```powershell
   python scripts/check_policy.py 05_audio_subs/<campaign_slug>_hook_a.srt
   ```
3. Build a `render_plan.json` (or pass `--clips` directly) and render the final `1080x1920`, `30fps`, `H.264/AAC` MP4 using [assemble_tiktok_video.py](../../../tiktokshop-flow-pipeline/scripts/assemble_tiktok_video.py):
   ```powershell
   python scripts/assemble_tiktok_video.py --plan 06_exports/render_plan.json
   ```
4. Verify the exported video with `ffprobe` (confirm `1080x1920`, `30fps`, audio present, duration matches voiceover) before delivering the clickable file link to the user.
