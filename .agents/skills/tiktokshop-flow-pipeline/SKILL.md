---
name: tiktokshop-flow-pipeline
description: >-
  End-to-end TikTok Shop ad video production workflow combining ChatGPT and
  Google Flow Web. TobyFlow export is optional.
  Use whenever the user wants to create a TikTok Shop product ad campaign,
  write multi-hook scripts, export TobyFlow batch prompts, inspect downloaded
  Google Flow clips, generate Vietnamese voiceovers, or assemble final 9:16
  TikTok Shop MP4 videos.
---

# TikTok Shop Video Pipeline (`ChatGPT + Google Flow Web`)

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

## Stage 3 — Plan the run
Use [Google Flow Web](../../../tiktokshop-flow-pipeline/GOOGLE_FLOW.md) by default. From the pipeline directory, run `python scripts/flow_direct.py plan --campaign 02_scripts/<campaign>.json --hook hook_a --reference 01_product/<photo>.png --run <new-shared-directory>`. Use one real reference per `--reference`. For SKU jobs use `plan S05 --variant A` instead of a campaign. Keep TobyFlow export for explicit legacy requests only.

## Stage 4 — Use the ChatGPT browser
Open the signed-in Google Flow project. Upload the ordered references, select the requested settings, fill the prompt and verify it on screen. A draft ends before Generate. Follow the runbook to approve the budget, reserve each authorized job immediately before its single click and reconcile any uncertain result. Never send a batch merely because it was staged.

## Stage 5 — Collect and inspect
Match the completed tile to the job, download and run `finish` with the exact returned path. Review each keyframe before reuse. Check the completed campaign's `render_plan.json` for the selected hook and trim durations. Independent SKU clips remain independent.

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
3. Use the completed run’s `render_plan.json` and render the final `1080x1920`, `30fps`, `H.264/AAC` MP4 using [assemble_tiktok_video.py](../../../tiktokshop-flow-pipeline/scripts/assemble_tiktok_video.py):
   ```powershell
   python scripts/assemble_tiktok_video.py --plan <run>/render_plan.json
   ```
4. Verify the exported video with `ffprobe` (confirm `1080x1920`, `30fps`, audio present, duration matches voiceover) before delivering the clickable file link to the user.
