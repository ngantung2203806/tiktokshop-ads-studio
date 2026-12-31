#!/usr/bin/env python3
"""Generate Vietnamese voiceover (.mp3) and synced subtitles (.srt) from a campaign JSON using edge-tts."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def build_offline_srt(scenes: list[dict], out_srt: Path) -> None:
    lines: list[str] = []
    cursor = 0.0
    for idx, scene in enumerate(scenes, 1):
        dur = float(scene.get("duration_sec", 5))
        caption = (scene.get("caption_vi") or scene.get("voiceover_vi") or "").strip()
        if caption:
            lines.append(f"{idx}\n{fmt_srt_time(cursor)} --> {fmt_srt_time(cursor + dur)}\n{caption}\n")
        cursor += dur
    out_srt.write_text("\n".join(lines), encoding="utf-8")


async def synthesize_with_edge_tts(text: str, voice: str, rate: str, out_mp3: Path, out_srt: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    submaker = edge_tts.SubMaker()

    with out_mp3.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                submaker.feed(chunk)

    out_srt.write_text(submaker.get_srt(), encoding="utf-8")


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    default_out = project_root / "05_audio_subs"

    parser = argparse.ArgumentParser(description="Tạo giọng đọc tiếng Việt (edge-tts) và phụ đề .srt.")
    parser.add_argument("campaign_json", type=Path, help="File kịch bản 02_scripts/<campaign>.json")
    parser.add_argument("--hook", default=None, help="ID của Hook muốn tạo (mặc định: hook đầu tiên)")
    parser.add_argument("--all-hooks", action="store_true", help="Tạo cho tất cả biến thể Hook")
    parser.add_argument("--voice", default="vi-VN-HoaiMyNeural", help="Giọng edge-tts (vi-VN-HoaiMyNeural / vi-VN-NamMinhNeural)")
    parser.add_argument("--rate", default="+6%", help="Tốc độ đọc (VD: +0%, +6%, +10% cho nhịp TikTok)")
    parser.add_argument("--out-dir", type=Path, default=default_out, help="Thư mục lưu âm thanh & .srt")
    parser.add_argument("--offline-srt-only", action="store_true", help="Chỉ xuất phụ đề .srt theo duration_sec (không cần mạng)")
    args = parser.parse_args()

    if not args.campaign_json.exists():
        print(f"[ERROR] Không tìm thấy file kịch bản: {args.campaign_json}", file=sys.stderr)
        return 2

    data = json.loads(args.campaign_json.read_text(encoding="utf-8"))
    campaign_id = data.get("campaign_id") or args.campaign_json.stem
    hooks = data.get("hooks", [])
    body_scenes = data.get("body_scenes", [])
    args.out_dir.mkdir(parents=True, exist_ok=True)

    selected_hooks = hooks if args.all_hooks else ([h for h in hooks if h.get("hook_id") == args.hook] if args.hook else hooks[:1])
    if not selected_hooks:
        selected_hooks = [None]

    for hook in selected_hooks:
        variant = hook["hook_id"] if hook else "main"
        scenes = ([hook] if hook else []) + body_scenes
        out_mp3 = args.out_dir / f"{campaign_id}_{variant}.mp3"
        out_srt = args.out_dir / f"{campaign_id}_{variant}.srt"

        if args.offline_srt_only:
            build_offline_srt(scenes, out_srt)
            print(f"[OK] Đã xuất phụ đề mẫu (offline): {out_srt}")
            continue

        full_script = " ".join((s.get("voiceover_vi") or "").strip() for s in scenes if (s.get("voiceover_vi") or "").strip())
        if not full_script:
            print(f"[WARN] Biến thể '{variant}' không có lời thoại voiceover_vi.", file=sys.stderr)
            continue

        asyncio.run(synthesize_with_edge_tts(full_script, args.voice, args.rate, out_mp3, out_srt))
        print(f"[OK] Giọng đọc: {out_mp3}")
        print(f"[OK] Phụ đề:    {out_srt}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
