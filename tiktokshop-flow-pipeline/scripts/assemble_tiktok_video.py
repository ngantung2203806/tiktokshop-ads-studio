#!/usr/bin/env python3
"""Assemble normalized 9:16 (1080x1920, 30fps) TikTok Shop MP4 video with FFmpeg,
including optional voiceover, ducked BGM, and TikTok safe-zone burned subtitles."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from flow_finish import filters, inspect

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def escape_ffmpeg_filter_path(path: Path) -> str:
    # FFmpeg filtergraph requires forward slashes and escaped colon/quotes on Windows
    text = path.resolve().as_posix()
    text = text.replace(":", r"\:")
    text = text.replace("'", r"\'")
    return text


def srt_time_to_ass(t: str) -> str:
    # 00:00:04,500 -> 0:00:04.50
    hms, ms = t.strip().replace(".", ",").split(",")
    h, m, s = hms.split(":")
    cs = int(round(int(ms[:3].ljust(3, "0")) / 10))
    if cs == 100:
        cs = 99
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{cs:02d}"


def convert_srt_to_tiktok_ass(srt_path: Path, ass_path: Path, width: int = 1080, height: int = 1920) -> None:
    """Convert .srt into pixel-accurate .ass positioned inside TikTok Shop safe zone."""
    raw = srt_path.read_text(encoding="utf-8-sig").strip()
    blocks = re.split(r"\r?\n\r?\n+", raw)

    # Safe zone for 1080x1920 TikTok Shop:
    # - MarginR=180 avoids right-side like/comment/share buttons
    # - MarginV=380 avoids bottom description + TikTok Shop yellow basket anchor
    header = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: TikTokSafe,Arial,58,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,70,180,380,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    events: list[str] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        time_idx = 1 if "-->" in lines[1] else (0 if "-->" in lines[0] else -1)
        if time_idx == -1:
            continue
        start_raw, end_raw = [x.strip() for x in lines[time_idx].split("-->")[:2]]
        start_ass = srt_time_to_ass(start_raw)
        end_ass = srt_time_to_ass(end_raw)
        text = r"\N".join(lines[time_idx + 1 :])
        events.append(f"Dialogue: 0,{start_ass},{end_ass},TikTokSafe,,0,0,0,,{text}")

    ass_path.write_text(header + "\n" + "\n".join(events) + "\n", encoding="utf-8")


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return max(0.0, float(res.stdout.strip()))
    except Exception:
        return 0.0


def has_audio_stream(path: Path) -> bool:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    return "audio" in res.stdout


def resolve_path(project_root: Path, raw_path: str | None) -> Path | None:
    if not raw_path:
        return None
    p = Path(raw_path)
    return p if p.is_absolute() else (project_root / p)


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent

    parser = argparse.ArgumentParser(description="Ghép video quảng cáo TikTok Shop 9:16 chuẩn 1080x1920 bằng FFmpeg.")
    parser.add_argument("--plan", type=Path, required=True, help="File render_plan.json")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ in câu lệnh FFmpeg, không render")
    args = parser.parse_args()

    if not args.plan.exists():
        print(f"[ERROR] Không tìm thấy render plan: {args.plan}", file=sys.stderr)
        return 2

    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    width = int(plan.get("width", 1080))
    height = int(plan.get("height", 1920))
    fps = int(plan.get("fps", 30))
    keep_clip_audio = bool(plan.get("keep_clip_audio", False))
    clip_audio_vol = float(plan.get("clip_audio_volume", 0.25))
    bgm_vol = float(plan.get("bgm_volume", 0.12))

    clips = plan.get("clips", [])
    if not clips:
        print("[ERROR] render_plan.json không có danh sách clips.", file=sys.stderr)
        return 2

    resolved_clips: list[tuple[dict, Path]] = []
    for clip in clips:
        cp = resolve_path(project_root, clip.get("path"))
        if not cp or not cp.exists():
            print(f"[ERROR] Thiếu file clip: {clip.get('path')}", file=sys.stderr)
            return 2
        resolved_clips.append((clip, cp))

    vo_path = resolve_path(project_root, plan.get("voiceover"))
    if vo_path and not vo_path.exists():
        print(f"[WARN] Không thấy file voiceover ({vo_path}) — sẽ bỏ qua voiceover.")
        vo_path = None

    bgm_path = resolve_path(project_root, plan.get("bgm"))
    if bgm_path and not bgm_path.exists():
        print(f"[WARN] Không thấy file nhạc nền ({bgm_path}) — sẽ bỏ qua nhạc nền.")
        bgm_path = None

    sub_path = resolve_path(project_root, plan.get("subtitles"))
    if sub_path and not sub_path.exists():
        print(f"[WARN] Không thấy file phụ đề ({sub_path}) — sẽ bỏ qua phụ đề.")
        sub_path = None

    out_path = resolve_path(project_root, plan.get("output")) or (project_root / "06_exports" / "final_tiktok.mp4")
    local_finish = any("local_finish" in clip for clip, _ in resolved_clips)
    if local_finish and (out_path.exists() or out_path.is_symlink()):
        print("[ERROR] Hãy chọn đường dẫn xuất mới để giữ nguyên tệp đã có.", file=sys.stderr)
        return 2
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="tiktok_ass_") as tmpdir:
        ass_file: Path | None = None
        if sub_path:
            ass_file = Path(tmpdir) / "captions.ass"
            convert_srt_to_tiktok_ass(sub_path, ass_file, width=width, height=height)

        inputs: list[str] = []
        filter_parts: list[str] = []
        concat_inputs: list[str] = []
        total_video_dur = 0.0

        for idx, (clip_cfg, clip_path) in enumerate(resolved_clips):
            inputs.extend(["-i", str(clip_path)])
            trim_start = float(clip_cfg.get("trim_start", 0.0))
            duration = clip_cfg.get("duration")
            src_dur = probe_duration(clip_path)
            avail_dur = max(0.1, src_dur - trim_start) if src_dur > 0 else (float(duration) if duration is not None else 5.0)
            eff_dur = min(avail_dur, float(duration)) if duration is not None else avail_dur
            total_video_dur += eff_dur

            # Normalize timestamps before filtering. Some filters lose the EOF timestamp,
            # so running fps after them can drop the last frame of each trimmed shot.
            v_chain = [f"fps={fps}"] if "local_finish" in clip_cfg else []
            if trim_start > 0 or duration is not None:
                trim_expr = f"trim=start={trim_start}" + (f":duration={float(duration)}" if duration is not None else "")
                v_chain.append(trim_expr)
            v_chain.append("setpts=PTS-STARTPTS")
            # Work on the original frame, before concatenating or burning captions.
            if "local_finish" in clip_cfg:
                spec = clip_cfg["local_finish"]
                if not isinstance(spec, dict) or set(spec) - {"preset", "logo"}:
                    print(f"[ERROR] {clip_path.name}: local_finish chỉ nhận preset và logo.", file=sys.stderr)
                    return 2
                try:
                    v_chain.extend(filters(inspect(clip_path), width, height,
                                           spec.get("preset", "balanced"), spec.get("logo")))
                except (OSError, ValueError) as error:
                    print(f"[ERROR] {clip_path.name}: {error}", file=sys.stderr)
                    return 2
            else:
                v_chain.extend([f"scale={width}:{height}:force_original_aspect_ratio=increase",
                                f"crop={width}:{height}", "setsar=1", f"fps={fps}", "format=yuv420p"])
            filter_parts.append(f"[{idx}:v]{','.join(v_chain)}[v{idx}]")

            if keep_clip_audio:
                if has_audio_stream(clip_path):
                    a_chain = []
                    if trim_start > 0 or duration is not None:
                        atrim_expr = f"atrim=start={trim_start}" + (f":duration={float(duration)}" if duration is not None else "")
                        a_chain.append(atrim_expr)
                    a_chain.extend(["asetpts=PTS-STARTPTS", f"volume={clip_audio_vol}", "aformat=sample_rates=48000:channel_layouts=stereo"])
                    filter_parts.append(f"[{idx}:a]{','.join(a_chain)}[a{idx}]")
                else:
                    filter_parts.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={eff_dur:.3f}[a{idx}]")
                concat_inputs.append(f"[v{idx}][a{idx}]")
            else:
                concat_inputs.append(f"[v{idx}]")

        n_clips = len(resolved_clips)
        if keep_clip_audio:
            filter_parts.append(f"{''.join(concat_inputs)}concat=n={n_clips}:v=1:a=1[vcat][aclip]")
        else:
            filter_parts.append(f"{''.join(concat_inputs)}concat=n={n_clips}:v=1:a=0[vcat]")

        # Sync video & audio target duration so voiceover is never cut off and BGM fills the full video
        vo_dur = probe_duration(vo_path) if vo_path else 0.0
        target_dur = total_video_dur
        v_stage = "[vcat]"
        if vo_dur > total_video_dur + 0.15:
            pad_sec = round(vo_dur - total_video_dur, 3)
            print(
                f"[WARN] Giọng đọc ({vo_dur:.2f}s) dài hơn tổng video ({total_video_dur:.2f}s) — "
                f"tự động kéo nhẹ khung hình cuối thêm {pad_sec:.2f}s để không cắt cụt lời CTA."
            )
            filter_parts.append(f"[vcat]tpad=stop_mode=clone:stop_duration={pad_sec:.3f}[vpad]")
            v_stage = "[vpad]"
            target_dur = vo_dur

        # Subtitles overlay inside TikTok safe zone
        if ass_file:
            esc_ass = escape_ffmpeg_filter_path(ass_file)
            filter_parts.append(f"{v_stage}ass='{esc_ass}'[vout]")
        else:
            filter_parts.append(f"{v_stage}null[vout]")

        # Audio mixing anchored to exact target_dur via silent bed + normalize=0 to preserve voice loudness
        next_idx = n_clips
        filter_parts.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={target_dur:.3f}[asilence]")
        audio_tracks: list[str] = ["[asilence]"]
        if keep_clip_audio:
            audio_tracks.append("[aclip]")

        if vo_path:
            inputs.extend(["-i", str(vo_path)])
            filter_parts.append(f"[{next_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11[avo]")
            audio_tracks.append("[avo]")
            next_idx += 1

        if bgm_path:
            inputs.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
            fade_start = max(0.0, target_dur - 1.0)
            fade_dur = min(1.0, target_dur)
            filter_parts.append(
                f"[{next_idx}:a]atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"aformat=sample_rates=48000:channel_layouts=stereo,volume={bgm_vol},"
                f"afade=t=out:st={fade_start:.3f}:d={fade_dur:.3f}[abgm]"
            )
            audio_tracks.append("[abgm]")
            next_idx += 1

        cmd = ["ffmpeg", "-n" if local_finish else "-y", *inputs]
        if len(audio_tracks) == 1:
            filter_parts.append("[asilence]anull[aout]")
        else:
            filter_parts.append(
                f"{''.join(audio_tracks)}amix=inputs={len(audio_tracks)}:duration=first:dropout_transition=0:normalize=0,"
                f"atrim=0:{target_dur:.3f},alimiter=limit=0.95[aout]"
            )

        cmd.extend([
            "-filter_complex", ";".join(filter_parts),
            "-map", "[vout]",
            "-map", "[aout]",
            "-t", f"{target_dur:.3f}",
            *(["-r", str(fps)] if local_finish else []),
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac",
            "-b:a", "192k",
            str(out_path),
        ])

        if args.dry_run:
            print("=== DRY RUN FFmpeg Command ===")
            print(" ".join(cmd))
            return 0

        print(f"[RENDER] Đang dựng {out_path.name} ({width}x{height} @ {fps}fps)...")
        res = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", check=False)
        if res.returncode != 0:
            print("[ERROR] FFmpeg thất bại:", file=sys.stderr)
            print(res.stderr, file=sys.stderr)
            return res.returncode

    print(f"[DONE] Đã xuất video TikTok Shop hoàn chỉnh tại: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
