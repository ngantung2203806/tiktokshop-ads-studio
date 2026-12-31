# CLAUDE.md

This repository follows the shared multi-model engineering and production standards in [`AGENTS.md`](./AGENTS.md).

## Quick Orientation for Claude Code
1. Read [`AGENTS.md`](./AGENTS.md) first for repository layout, TikTok Shop policy rules, Omni Flash prompting rules, and verification commands.
2. When working inside a specific module, also read its local instructions:
   - `tiktokshop-aigc-compliance/AGENTS.md` — Python package architecture, offline-first tests, CHR policy engine, FFmpeg auto-fixer.
   - `tiktokshop-flow-pipeline/GEMINI.md` — 6-stage direct Google Flow Web + FFmpeg contract.
   - `tiktokshop-omni-studio/config/shop_profile.json` & `products_registry.json` — SKU catalog (`S01–S11+`) and 5-script matrix.
   - `s4-tiktokshop-video/AGENTS.md` & `SPEC.md` — HyperFrames composition rules.
3. Always run the relevant validator/test suite before finishing edits, keep all paths OS-portable, and never commit secrets or heavy media binaries.
