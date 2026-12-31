---
name: tiktokshop-omni-pipeline
description: >-
  Run the standardized 6-stage TikTok Shop 15-second video ad production pipeline
  for Gemini Omni 1.2 Flash using shared male and female models. Use whenever the
  user provides a product code (S01-S10, S11+), a Google Drive product folder, or
  a local product assets folder and asks to create ad scripts, Omni Flash prompts,
  jobs.json, or manage the ad production workflow.
---

# TikTok Shop Omni Flash 15s Pipeline

Follow this standardized 6-stage workflow for every product (`S01–S10` and `S11+`). Keep all settings aligned with [shop_profile.json](../../../tiktokshop-omni-studio/config/shop_profile.json) and [products_registry.json](../../../tiktokshop-omni-studio/config/products_registry.json).

> **Monorepo working directory:** Run all commands below from `tiktokshop-omni-studio/`.

## Stage 1 — Sync & Audit Assets
1. Check `00_MODELS/MODEL_NU.png` and `00_MODELS/MODEL_NAM.png`.
   - If the product folder contains a custom model folder (`02 - Ảnh Model riêng`), prefer those; otherwise use the shared models from `00_MODELS/` (or sync from Drive folder `shared_models_folder_id` in `config/shop_profile.json`).
2. Locate product assets in `products/<slug>/assets/` (or download clean images from Drive via `gdrive readonly ls` + `gdrive readonly download` — avoid burst requests if Drive API rate-limits).
3. Run asset scan:
   ```powershell
   python scripts/pipeline_helper.py scan <CODE>
   ```
   - Prioritize `SP`, `TK`, `CT` images.
   - Exclude `QC` (posters with promo text/prices) from Omni Flash inputs.
   - Flag exact duplicate PNGs before selecting reference images.
4. Visually inspect every selected product image (and model image if not previously inspected) with `read_file` to record exact garment details: collar, zipper/buttons, piping/seams, embroidery/print, colors, and silhouette.

## Stage 2 — Classify Category & Cast Matrix
1. Read product category (`nam` vs `unisex`) from `config/products_registry.json` (or infer from garment inspection):
   - **`nam` (menswear):** `MODEL_NAM.png` is the primary host across all 5 scripts; `MODEL_NU.png` appears as companion / gift-giver / styling reaction in KB2 and KB5.
   - **`unisex`:** Pair `MODEL_NU.png` and `MODEL_NAM.png` across KB1, KB2, KB4, KB5 (driving couple/combo AOV).
2. Group variants by sub-design before pairing colors so Omni Flash never mixes different collars/badges within the same SKU claim.

## Stage 3 — Generate 5 TikTok Shop Scripts & Omni Flash Prompts (`15s`, `9:16`)
Create `products/<slug>/kich_ban_5_video_15s.md` and `products/<slug>/jobs.json` following the 5 angles in `config/shop_profile.json`:
- **KB1 (`-A`):** Signature feature / physical action hook (`0–3s`).
- **KB2 (`-B`):** Couple / Unisex / Companion styling (`AOV x2`).
- **KB3 (`-C`):** Fit / Silhouette / Solving buyer hesitation (mirror try-on).
- **KB4 (`-D`):** Macro ASMR fabric/craftsmanship + colorway showcase.
  - Enforce **max 6 reference images per request** (`<= 6`). If using 2 models, pick 4 representative colorways for a single 15s run, OR define a 2-turn extension (`8s` + `7s`, omitting `--task`) if >4 colors are mandatory.
- **KB5 (`-E`):** Real-life context / seasonal GRWM.

### Mandatory Omni Flash Prompt Rules (`gemini-omni-1.2-flash`)
- Bind reference images strictly in natural language order (`first image`, `second image`, ...) matching the exact `"image"` array order in `jobs.json`. Never use deprecated `<IMAGE_REF_N>` or `<FIRST_FRAME>` tags.
- Always open with: `"Use all provided images strictly as character and garment reference images rather than literal starting frames."`
- Default output settings: `aspect_ratio: "9:16"`, `duration: 15`, `resolution: "360p"` (to minimize credit usage; only bump to `720p`/`1080p` if the user explicitly asks for a proven winning ad).
- Lock face proportions and policy safety:
  - Specify `eye-level 50mm lens` and `waist-up` or `medium close-up` framing whenever faces appear (especially important at `360p` / `360x640` so facial features and garment details stay clear without tiny blurred heads).
  - Repeat 2–3 neutral physical anchors of the shared model (hairstyle, natural skin texture) without celebrity/idol keywords.
- Use explicit timecodes totaling `15s`: `[0-3s]`, `[3-7s]`, `[7-12s]`, `[12-15s]`.
- Follow `audio_mode` and `on_screen_text_mode` from `config/shop_profile.json` (default: `No dialogue, no on-screen text` for clean BGM/SFX so Vietnamese voiceover & TikTok Shop captions are added cleanly in CapCut).

## Stage 4 — Pre-Flight Validation (Mandatory Before Render)
Run:
```powershell
python scripts/pipeline_helper.py validate <CODE>
```
Resolve every error (missing files, >6 images, wrong aspect ratio/duration, forbidden tags) before spending Flow credits.

## Stage 5 — Render & Post-Production
1. Follow [Google Flow Web](../../../tiktokshop-flow-pipeline/GOOGLE_FLOW.md). From the repository root use `python tiktokshop-flow-pipeline/scripts/flow_direct.py plan <CODE> --variant A --run <new-shared-directory>`. In the signed-in ChatGPT browser fill Video → Ingredients from the ordered files. For a preview, stop before Generate. For an authorized run, verify the quote and reserve one action just before clicking Generate.
2. Download the matching output. Run `finish` with its actual path, then inspect it. Upscale only on request after a separate price check.
3. Add crisp Vietnamese voiceover + Hook/Price/Yellow-Basket CTA text in CapCut/TikTok editor.
4. Save final videos into `products/<slug>/outputs/` (and upload to Drive `04 - Video 15s thành phẩm (9x16)` when requested).

## Stage 6 — 48-Hour A/B Hook Loop
Log 48h metrics (`Lượt xem`, `Tỷ lệ >= 3s`, `Bấm sản phẩm`, `Số đơn`) into the tracking sheet. For top click-through winners, iterate **only the `0–3s` Hook (Mở A vs Mở B)** while keeping `3–15s` identical.
