---
description: Root rules for TikTok Shop Ads Studio monorepo (Gemini CLI & Antigravity).
---

# GEMINI.md

Follow all shared architecture, policy, prompting, and verification standards defined in [`AGENTS.md`](./AGENTS.md).

## Quick Orientation for Gemini / Antigravity
1. Always read [`AGENTS.md`](./AGENTS.md) and activate the matching workspace skill under `.agents/skills/`:
   - `.agents/skills/tiktokshop-omni-pipeline/SKILL.md` — 6-stage Omni Flash 15s studio workflow (`tiktokshop-omni-studio/` & `tiktokshop-google-flow/`).
   - `.agents/skills/tiktokshop-flow-pipeline/SKILL.md` — 6-stage direct Google Flow Web + `edge-tts` + FFmpeg workflow (`tiktokshop-flow-pipeline/`).
2. Read subproject rules when editing a specific module (`tiktokshop-aigc-compliance/AGENTS.md`, `tiktokshop-flow-pipeline/GEMINI.md`, `s4-tiktokshop-video/AGENTS.md`).
3. Keep `MODEL_NAM.png` and `MODEL_NU.png` synced and watermark-free across `tiktokshop-google-flow/00_shared_models/` and `tiktokshop-omni-studio/00_MODELS/`.
4. Verify every code or prompt change with the module's CLI validator or `pytest` before concluding.
