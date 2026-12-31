#!/usr/bin/env python3
"""Export TobyFlow batch prompt files (.txt), MCP/Workflow manifest (.json),
credit estimates for Google AI Pro, and a starter FFmpeg render plan."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from check_policy import check_entries, extract_text_entries

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def clean_single_line(text: str) -> str:
    return " ".join(text.replace("\r", " ").replace("\n", " ").split())


def estimate_credits(all_scenes: list[dict]) -> dict[str, dict[str, int]]:
    clip_count = len(all_scenes)
    total_sec = sum(int(s.get("duration_sec", 5)) for s in all_scenes)

    # Google AI Pro current Flow rates:
    # - Nano Banana images: 0 credits (daily quota)
    # - Veo 3.1 Lite: 10 credits/clip (4s/6s/8s at 720p, free 1080p upscale <=10s)
    # - Omni Flash 1.2 (360p): 1 credit/sec <=10s (+ free 1080p upscale <=10s on Pro)
    # - Omni Flash 1.2 (720p): 3 credits/sec <=10s
    veo_base = clip_count * 10
    omni_360_base = sum(min(int(s.get("duration_sec", 5)), 10) * 1 + max(int(s.get("duration_sec", 5)) - 10, 0) * 2 for s in all_scenes)
    omni_720_base = sum(min(int(s.get("duration_sec", 5)), 10) * 3 + max(int(s.get("duration_sec", 5)) - 10, 0) * 6 for s in all_scenes)

    return {
        "clip_count": {"base": clip_count, "with_50pct_retries": int(round(clip_count * 1.5))},
        "total_seconds": {"base": total_sec, "with_50pct_retries": int(round(total_sec * 1.5))},
        "nano_banana_keyframes": {"base": 0, "with_50pct_retries": 0},
        "veo_3_1_lite": {"base": veo_base, "with_50pct_retries": int(round(veo_base * 1.5))},
        "omni_1_2_360p_draft": {"base": omni_360_base, "with_50pct_retries": int(round(omni_360_base * 1.5))},
        "omni_1_2_720p": {"base": omni_720_base, "with_50pct_retries": int(round(omni_720_base * 1.5))},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Xuất prompt batch cho TobyFlow từ file kịch bản JSON.")
    parser.add_argument("campaign_json", type=Path, help="Đường dẫn tới 02_scripts/<campaign>.json")
    parser.add_argument("--out-dir", type=Path, default=None, help="Thư mục xuất prompt (mặc định: 03_prompts)")
    parser.add_argument("--export-dir", type=Path, default=None, help="Thư mục lưu render_plan mẫu (mặc định: 06_exports)")
    parser.add_argument("--strict-policy", action="store_true", help="Dừng nếu phát hiện lỗi chính sách TikTok Shop")
    args = parser.parse_args()

    if not args.campaign_json.exists():
        print(f"[ERROR] Không tìm thấy file kịch bản: {args.campaign_json}", file=sys.stderr)
        return 2

    project_root = Path(__file__).resolve().parent.parent
    out_dir = args.out_dir or (project_root / "03_prompts")
    export_dir = args.export_dir or (project_root / "06_exports")
    out_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)

    # 1. Policy check first
    errors, warnings = check_entries(extract_text_entries(args.campaign_json))
    if errors:
        print(f"[POLICY ERROR] Phát hiện {len(errors)} lỗi chính sách TikTok Shop:")
        for e in errors:
            print(f"  - {e['location']}: '{e['match']}' ({e['reason']})")
        if args.strict_policy:
            return 1
    elif warnings:
        print(f"[POLICY WARN] Có {len(warnings)} cảnh báo cần xem lại:")
        for w in warnings:
            print(f"  - {w['location']}: '{w['match']}' ({w['reason']})")
    else:
        print("[POLICY PASS] Kịch bản sạch từ cấm TikTok Shop.")

    data = json.loads(args.campaign_json.read_text(encoding="utf-8"))
    campaign_id = data.get("campaign_id") or args.campaign_json.stem
    hooks = data.get("hooks", [])
    body_scenes = data.get("body_scenes", [])

    ordered_items: list[dict] = []
    for h in hooks:
        ordered_items.append({
            "id": h["hook_id"],
            "kind": "hook",
            "duration_sec": int(h.get("duration_sec", 4)),
            "voiceover_vi": h.get("voiceover_vi", ""),
            "caption_vi": h.get("caption_vi", ""),
            "image_prompt": clean_single_line(h["image_prompt"]),
            "video_prompt": clean_single_line(h["video_prompt"]),
        })
    for s in body_scenes:
        ordered_items.append({
            "id": s["scene_id"],
            "kind": "body",
            "duration_sec": int(s.get("duration_sec", 5)),
            "voiceover_vi": s.get("voiceover_vi", ""),
            "caption_vi": s.get("caption_vi", ""),
            "image_prompt": clean_single_line(s["image_prompt"]),
            "video_prompt": clean_single_line(s["video_prompt"]),
        })

    # 2. Write 1-line-per-prompt batch files for TobyFlow
    img_txt = out_dir / f"{campaign_id}_01_keyframes_nanobanana.txt"
    vid_txt = out_dir / f"{campaign_id}_02_videos_ggflow.txt"
    manifest_json = out_dir / f"{campaign_id}_tobyflow_manifest.json"

    img_txt.write_text("\n".join(item["image_prompt"] for item in ordered_items) + "\n", encoding="utf-8")
    vid_txt.write_text("\n".join(item["video_prompt"] for item in ordered_items) + "\n", encoding="utf-8")

    credits = estimate_credits(ordered_items)
    manifest = {
        "campaign_id": campaign_id,
        "product_name": data.get("product_name", ""),
        "google_flow_settings": {
            "account_tier": "Google AI Pro",
            "aspect_ratio": data.get("aspect_ratio", "9:16"),
            "stage_1_image_model": "Nano Banana (0 credits, attach real product Ingredients)",
            "stage_2_video_model": data.get("recommended_flow_model", "veo-3.1-lite"),
            "download_image_resolution": "1K",
            "download_video_resolution": "1080p",
            "note": "NEVER select 4K video upscale on Google AI Pro (max 1080p)."
        },
        "credit_estimate": credits,
        "items": ordered_items,
    }
    manifest_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 3. Write starter FFmpeg render plan for first hook + body scenes
    default_hook = hooks[0]["hook_id"] if hooks else None
    plan_clips = []
    if default_hook:
        plan_clips.append({
            "scene_id": default_hook,
            "path": f"04_raw_assets/{default_hook}.mp4",
            "trim_start": 0.0,
            "duration": float(hooks[0].get("duration_sec", 4)),
        })
    for s in body_scenes:
        plan_clips.append({
            "scene_id": s["scene_id"],
            "path": f"04_raw_assets/{s['scene_id']}.mp4",
            "trim_start": 0.0,
            "duration": float(s.get("duration_sec", 5)),
        })

    render_plan = {
        "campaign_id": campaign_id,
        "variant": default_hook or "main",
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "keep_clip_audio": False,
        "clip_audio_volume": 0.25,
        "voiceover": f"05_audio_subs/{campaign_id}_{default_hook or 'main'}.mp3",
        "bgm": None,
        "bgm_volume": 0.12,
        "subtitles": f"05_audio_subs/{campaign_id}_{default_hook or 'main'}.srt",
        "output": f"06_exports/{campaign_id}_{default_hook or 'main'}_1080x1920.mp4",
        "clips": plan_clips,
    }
    render_plan_path = export_dir / f"{campaign_id}_render_plan.template.json"
    render_plan_path.write_text(json.dumps(render_plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== Đã xuất file cho TobyFlow ===")
    print(f"  1) Ảnh Keyframe (Nano Banana - 0 credit): {img_txt}")
    print(f"  2) Video (Google Flow Image-to-Video):    {vid_txt}")
    print(f"  3) Manifest (Workflow / MCP):             {manifest_json}")
    print(f"  4) Render plan FFmpeg mẫu:                {render_plan_path}")
    print("\n=== Ước tính Credit Google Flow (Google AI Pro) ===")
    print(f"  - Tổng số phân cảnh cần tạo (gồm {len(hooks)} Hook + {len(body_scenes)} Body): {credits['clip_count']['base']} clip ({credits['total_seconds']['base']} giây)")
    print(f"  - Tạo ảnh Keyframe (Nano Banana):         0 credit")
    print(f"  - Veo 3.1 Lite (10 cr/clip, up 1080p 0đ): {credits['veo_3_1_lite']['base']} credit (trừ hao 50% lỗi: ~{credits['veo_3_1_lite']['with_50pct_retries']} credit)")
    print(f"  - Omni Flash 1.2 (360p -> up 1080p 0đ):   {credits['omni_1_2_360p_draft']['base']} credit (trừ hao 50% lỗi: ~{credits['omni_1_2_360p_draft']['with_50pct_retries']} credit)")
    print(f"  - Omni Flash 1.2 (chạy thẳng 720p):       {credits['omni_1_2_720p']['base']} credit (trừ hao 50% lỗi: ~{credits['omni_1_2_720p']['with_50pct_retries']} credit)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
