#!/usr/bin/env python3
"""Ingest media from TobyFlow Downloads into 04_raw_assets/ and audit video specs via ffprobe."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def probe_video(path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
    if res.returncode != 0:
        return {"file": path.name, "error": res.stderr.strip() or "ffprobe failed"}

    info = json.loads(res.stdout)
    vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    astream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not vstream:
        return {"file": path.name, "error": "No video stream found"}

    width = int(vstream.get("width", 0))
    height = int(vstream.get("height", 0))
    fps_raw = vstream.get("avg_frame_rate") or vstream.get("r_frame_rate") or "0/1"
    try:
        num, den = fps_raw.split("/")
        fps = round(float(num) / float(den), 2) if float(den) else 0.0
    except Exception:
        fps = 0.0
    duration = round(float(info.get("format", {}).get("duration", 0.0)), 2)

    flags: list[str] = []
    min_dim = min(width, height)
    if min_dim <= 400:
        flags.append("LOW_RES_360P")
    elif min_dim < 720:
        flags.append("LOW_RES")
    elif min_dim >= 1080:
        flags.append("1080p_OK")
    else:
        flags.append("720p_OK")

    if width >= height:
        flags.append("NOT_VERTICAL_9_16")
    elif abs((width / height) - (9 / 16)) > 0.05:
        flags.append("NON_STANDARD_VERTICAL")

    return {
        "file": path.name,
        "path": str(path),
        "width": width,
        "height": height,
        "fps": fps,
        "fps_ratio": fps_raw,
        "video_start": float(vstream.get("start_time") or 0),
        "audio_start": float(astream.get("start_time") or 0) if astream else 0,
        "duration_sec": duration,
        "has_audio": astream is not None,
        "audio_codec": astream.get("codec_name") if astream else None,
        "frames": vstream.get("nb_frames"),
        "sar": vstream.get("sample_aspect_ratio", "1:1"),
        "rotation": next((s["rotation"] for s in vstream.get("side_data_list", [])
                          if "rotation" in s), vstream.get("tags", {}).get("rotate", 0)),
        "flags": flags,
    }


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    default_target = project_root / "04_raw_assets"

    parser = argparse.ArgumentParser(description="Gom và kiểm tra chất lượng clip từ TobyFlow/Google Flow.")
    parser.add_argument("--source", type=Path, default=None, help="Thư mục tải xuống từ TobyFlow (VD: %USERPROFILE%\\Downloads\\tobyflow_mcp)")
    parser.add_argument("--dir", type=Path, default=default_target, help="Thư mục 04_raw_assets đích")
    parser.add_argument("--copy", action="store_true", help="Copy file mới từ --source sang --dir")
    args = parser.parse_args()

    target_dir = args.dir
    target_dir.mkdir(parents=True, exist_ok=True)

    copied = 0
    if args.source:
        if not args.source.exists():
            print(f"[ERROR] Không tìm thấy thư mục nguồn: {args.source}", file=sys.stderr)
            return 2
        if args.copy:
            for item in sorted(args.source.iterdir()):
                if item.is_file() and item.suffix.lower() in (VIDEO_EXTS | IMAGE_EXTS):
                    dest = target_dir / item.name
                    if not dest.exists():
                        shutil.copy2(item, dest)
                        copied += 1
            print(f"[INGEST] Đã copy {copied} file mới từ {args.source} -> {target_dir}")

    videos = sorted(p for p in target_dir.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
    images = sorted(p for p in target_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)

    print(f"\n=== Kiểm tra tài nguyên trong {target_dir} ===")
    print(f"Ảnh Keyframe: {len(images)} | Video clip: {len(videos)}")

    inventory = {"images": [p.name for p in images], "videos": []}
    need_upscale = 0

    for vid in videos:
        meta = probe_video(vid)
        inventory["videos"].append(meta)
        if "error" in meta:
            print(f"  [ERR] {meta['file']}: {meta['error']}")
            continue
        flag_str = ", ".join(meta["flags"])
        if "LOW_RES_360P" in meta["flags"]:
            need_upscale += 1
        print(
            f"  - {meta['file']:<32} | {meta['width']}x{meta['height']:<5} | "
            f"{meta['fps']:<5} fps | {meta['duration_sec']:<5}s | "
            f"audio={'yes' if meta['has_audio'] else 'no ':<3} | {flag_str}"
        )

    inv_path = target_dir / "inventory.json"
    inv_path.write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nĐã lưu báo cáo kiểm tra tại: {inv_path}")
    if need_upscale:
        print(
            f"[CẢNH BÁO] Có {need_upscale} clip đang ở độ phân giải 360p! "
            "Chạy python scripts/flow_finish.py để xem trước và nâng kích thước trên máy. "
            "Nếu dùng Upscale trên Flow, hãy kiểm tra báo giá trước khi bấm."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
