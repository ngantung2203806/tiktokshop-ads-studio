# REVIEW.md — Áo Tay Dài Retro Tie-Dye (`s4`) TikTok Shop Promo

## 1. Creative Calls & Storylines Not Built
- **Built:** A 22-second `9:16` (`1080×1920`, `30 fps`) vertical editorial fashion promo uniting **Kịch bản 3 (Street-Art Editorial + Price Twist)** and **Kịch bản 1 (Đen Xám vs Kem Xám Split Contrast)** using 100% authentic high-resolution lookbook photos and cropped studio flatlays from folder `s4`, paired with the brand's exact poster palette (`#21241E`, `#D6D7BF`, `#E6EDB6`, `#303C2A`).
- **Not built here:** **Kịch bản 2 (POV 5 phút lên đồ đời thường)** requires live-action handheld footage (phone notification, grabbing shirt from closet, mirror try-on), which is best filmed directly with the physical garment rather than simulated from still photography.

## 2. What Was Measured vs. Visually Inspected vs. Unheard
- **Measured (`hyperframes check --strict --safe-zone tiktok`):**
  - Lint: `0 errors, 0 warnings` across all 7 files (`index.html` + 6 sub-compositions).
  - Runtime: `0 errors, 0 warnings`.
  - Layout & TikTok Safe Zone (`y: 288..1248`, right rail clearance below `y=840`): `0 errors, 0 warnings`.
  - WCAG AA Contrast: `15/15 passed`.
  - Craft audit (176 samples at 8 fps): `0 errors, 0 warnings` (non-empty frame 0, readable hold durations, continuous motion, sound present).
  - Audio analysis: all 13 non-overlapping transition/impact/pop SFX cues verified; loudness & peaks measured via `hyperframes audio` (never heard by ear — verify levels on phone speakers before posting).
- **Visually inspected (`snapshot --review` + targeted full-res PNGs + decoded MP4 frames):**
  - Verified crisp Vietnamese diacritics across Oswald & Inter fonts (`Đ, Ắ, Ặ, Ư, Ơ, Ệ...`), clean transitions across all 5 cut seams, 360px phone legibility, and zero text/fog covering the model's face after 2 rounds of visual polish.

## 3. Issues Caught & Fixed During Review
- `t=1.2s · scene-01-hook · #s1-sub` breached TikTok bottom safe line by 20px and `"GIÁ CHIẾC ÁO NÀY"` left orphan word `"NÀY"` → adjusted display size `98px → 86px`, tightened kicker to `"RETRO TIE-DYE"` clear of ear, shifted copy block cleanly inside safe zone.
- `t=5.5s · scene-02-den-xam · .s2-sub` brushed model's right eye → narrowed header block and shifted studio portrait right (`x: +96 → +64`).
- `t=9.5s · scene-03-kem-xam · .s3-top-band` washed milky fog over forehead → removed fog over face, relocated `"KEM XÁM"` editorial card beside flatlay card over lower shirt torso so model's face stays 100% sunlit and uncovered.
- `t=13.4s · scene-04-details · #s4-row3` brushed `x=119.86px` mid-entrance → moved spec column to `left: 138px` with `-16px` entrance travel and tightened row stagger (`0.2s / 0.95s / 1.7s`) so all 3 features read well before cut.
- `t=17.0s · scene-05-compare · #s5-tag-bot` overlapped model's lower face → rebalanced split height (`636px`), scaled/shifted bottom portrait right, and placed `"KEM XÁM · DỄ PHỐI"` in clean sunlit wall space at `top: 716px`.
- Optimized 4 lookbook photos from `2.2–2.7 MB` PNG to `256–408 KB` high-quality JPG (`-q:v 2`) so the bundle inlines cleanly and renders smoothly on low available RAM.

## 4. Weakest Shot & Next Improvements With More Time
- **Audio mix (Final Voiced Version — Lựa chọn 3):** 27.6-second voice-driven cut pairing 7 Vietnamese neural voiceover clips (`vi-VN-NamMinhNeural` via local `edge-tts`, normalized to `-16 LUFS`, processed via `<hf-audio-group id="voiceover">` with 85 Hz highpass + 3 kHz clarity boost + `-1.2 dB` limiter) over the ducked 95.1 BPM HeyGen catalog BGM (`0.22` under speech, dipping to `0.12` on pre-payoff suspense, blooming at `23.16s` on `"CHỈ HƠN 100K"`, carved `-4 dB` at 2.4 kHz) plus 13 frame-synced SFX cues.
- **Weakest shot:** Scene 6 (`scene-06-cta`) uses clean studio flatlays on a matte ground; with real video footage of fabric texture / hand feel or AI-animated clips from the prompts in `s4_tiktokshop_production_kit.md`, Scenes 1–5 can gain even richer organic garment movement.

## 5. Warnings Kept On Purpose
- None (`0 errors, 0 warnings` on `--strict --safe-zone tiktok`).
