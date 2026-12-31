# SPEC.md — Áo Tay Dài Retro Tie-Dye (`s4`) TikTok Shop Promo

```text
GOAL:    Make male 16-28 streetwear viewers stop scrolling in frame 0, feel the retro tie-dye
         shirt looks like a 400K-500K local brand piece across both Đen Xám and Kem Xám colorways,
         then tap the bottom-left TikTok Shop cart after the "Chỉ hơn 100K · 40.3K+ đã bán" reveal.

OUTPUT:  HyperFrames, 1080 x 1920 (9:16 portrait), 30 fps
TIME:    22.0 s x 30 fps = 660 frames (95.1 BPM HeyGen catalog hip-hop fashion groove trimmed
         to 20.82s strongest groove bar + 13 frame-synced SFX cues + payoff-dip volume envelope)

LOOK:    Two alternating editorial worlds sampled verbatim from the s4 brand posters:
         - World A (Đen Xám): ground #21241E, primary ink #F4F3E8, muted ink #B9BEA9,
           accent #E6EDB6 (used on at most 1 focal phrase/bar/CTA per scene).
         - World B (Kem Xám): ground #D6D7BF, primary ink #21241E, secondary ink #303C2A,
           accent block #303C2A with #F4F3E8 text.
         - Display face: Oswald, weight 700, uppercase, 92-116 px, tracking -0.01em, line-height 0.98.
         - Body / spec face: Inter, weights 500/700/800, 32-44 px (strict floor >= 32 px), tracking 0em.
         - Medium: high-resolution editorial lookbook photography + crisp matte print bands and
           sharp 1px structural dividers; subtle 5% photographic grain overlay (static SVG noise
           to avoid unseeded/infinite CSS jitter).
         - Light & depth: matte editorial scrims (rgba(33,36,30,0.82) -> 0) behind text over
           photos for >= 7:1 WCAG AA contrast; flatlay cards carry soft contact shadow
           (0 24px 48px rgba(15,18,13,0.42)).
         - Safe zone: all readable text, callouts, badges, and CTA stay strictly inside
           TikTok safe zone (y: 295..1235 px; x: 120..880 px above y=840, x: 120..770 px below y=840).

OBJECTS: Real s4 product photography only — never invented clothing or mockups:
         - model-den-concrete.png (941x1672): Đen Xám on concrete wall, full boxy drape & split V-neck
         - model-den-studio.png (941x1672): Đen Xám seated studio portrait with golden rim light
         - model-kem-window.png (941x1672): Kem Xám sunlit window lookbook showing loose drape
         - model-kem-closeup.png (941x1672): Kem Xám warm close-up detailing split V-neck collar
         - flatlay-den.png (604x766): cropped clean studio flatlay of Đen Xám shirt
         - flatlay-kem.png (584x780): cropped clean studio flatlay of Kem Xám shirt

MOTION:  - Entrances: expo.out (0.35-0.55 s) for hero reveals; blur-in 8px->0px (0.18-0.25 s,
           power4.out) for display copy; once landed, copy holds dead still for readability.
         - Camera moves: slow continuous editorial push/pull (scale 1.04-1.15, power2.out /
           power1.inOut) on inner image wrappers so photography stays alive without dizzying drift.
         - Transitions (4 purposeful types, never crossfading worlds):
           (1) Matte vertical curtain sweep (#21241E, power3.in, 0.28 s) S1 -> S2
           (2) Horizontal sage-cream colour flood (#D6D7BF, power3.inOut, 0.34 s) S2 -> S3
           (3) Vertical shutter split-reveal S3 -> S4 & S4 -> S5
           (4) Tight scale-lock whip into matte end card S5 -> S6

SHOTS:   - S1 Hook (0-105 f / 0.0-3.5s): Frame 0 shows model-den-concrete pushed in on tie-dye
           fabric & collar, pulling back to waist-up; "ĐỪNG VỘI ĐOÁN / GIÁ CHIẾC ÁO NÀY" visible
           from frame 0; subtitle "Xem hết 20s để thấy cú lật kèo" blurs in at 0.5s. Impact SFX at 0.05s.
           Wipes up via dark curtain at 3.2s -> S2.
         - S2 Đen Xám (105-225 f / 3.5-7.5s): model-den-studio revealed; "ĐEN XÁM" + "Vệt loang xám
           trên nền đen"; flatlay-den card slides in at 1.8s with soft pop SFX; bottom matte bar
           "Bụi bặm · Gọn dáng · Dễ phối". Sage-cream colour flood sweeps right->left at 3.65s -> S3.
         - S3 Kem Xám (225-345 f / 7.5-11.5s): model-kem-window revealed in warm sunlit sage-cream
           world; "KEM XÁM" + "Vệt loang ấm áp dưới nắng"; flatlay-kem card wipes in at 1.8s with
           soft pop SFX; bottom olive bar "Sáng da · Nổi bật · Chuẩn Retro". Shutter wipe -> S4.
         - S4 Details (345-465 f / 11.5-15.5s): model-kem-closeup anchored on split V-neck collar;
           architectural pointer line highlights "CỔ KHOÉT CHỮ V NHỎ" (0.2s), followed by
           "PHOM RỘNG VAI TRỄ" (1.4s) and "FULL SIZE M – 5XL" (2.5s) in crisp matte strips.
         - S5 Split Compare (465-555 f / 15.5-18.5s): Horizontal split screen (top: Đen Xám,
           bottom: Kem Xám) sliding from opposite sides; solid #E6EDB6 center band slams in at 0.5s
           "BẠN CHỌN MÀU NÀO?" with impact SFX.
         - S6 Payoff & CTA (555-660 f / 18.5-22.0s): Matte #21241E ground with flatlay-den &
           flatlay-kem staged side by side; "Nhìn như hàng thiết kế 400K – 500K" strikes through
           at 0.45s -> "CHỈ HƠN 100K" slams in #E6EDB6 at 0.65s (held 2.6s) -> "★ 4.6 · 40.3K+ ĐÃ BÁN
           · SIZE M–5XL" (1.05s) -> solid #E6EDB6 CTA bar "NHẤN GIỎ HÀNG GÓC TRÁI ↙" (1.35s).

BANNED:  - Pure #000 black void or dark navy gradient
         - Glow, bloom, neon borders, glassmorphism cards, floating bokeh/particles
         - Three equal icon cards in a row or fake KPI grids
         - Pill chips everywhere, corner HUD brackets, drifting/breathing text after landing
         - Hard-coded Flash Sale price ("135.477đ") that risks TikTok Shop price-mismatch violation
         - Empty frame 0 or text outside TikTok safe zone (y > 1248 or x > 780 below y=840)

QA:      - Frame 0 (0.0s): Hero portrait + headline already sharp & readable (no blank frame)
         - Midpoints of all 6 scenes (1.5s, 5.5s, 9.5s, 13.8s, 17.0s, 20.5s): Vietnamese diacritics
           crisp, contrast >= 4.5:1, zero overlap, all text inside TikTok safe zone
         - Cut seams (3.5s, 7.5s, 11.5s, 15.5s, 18.5s): smooth wipe handoffs, zero blank frames
         - Phone 360px sheet: every line clearly readable without squinting
```
