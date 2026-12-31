#!/usr/bin/env python3
"""Private run state for ChatGPT's signed-in Google Flow browser session.

No API traffic. The browser owns upload, Generate and download. Reserve exactly
one action immediately before its click. Never infer success from that click.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from flow_plan import FLOW_URL, clean_id, image_extension, plan, require, sha256_file
from ingest_raw_assets import probe_video


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_once(path, payload):
    # A second worker cannot obtain a second reservation, even after a timeout.
    with path.open("x", encoding="utf-8") as out:
        json.dump(payload, out, ensure_ascii=False, indent=2)
        out.flush()
        os.fsync(out.fileno())


def stage(folder: Path, batch: dict):
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    (folder / "inputs").mkdir()
    (folder / "results").mkdir()
    copied = {}
    for job in batch["tasks"]:
        for ref in job["inputs"]:
            if "from" in ref:
                continue
            path = Path(ref["path"])
            digest = ref["sha256"]
            if digest not in copied:
                dest = folder / "inputs" / f"{len(copied)+1:02d}-{path.name}"
                shutil.copyfile(path, dest)
                require(sha256_file(dest) == digest, f"Ảnh đã thay đổi: {path.name}")
                copied[digest] = str(dest.relative_to(folder))
        # Avoid mutating shared reference objects used by later campaign scenes.
        job["inputs"] = [x if "from" in x else {**x, "path": copied[x["sha256"]]} for x in job["inputs"]]
    write_once(folder / "plan.json", batch)
    return status(folder)


def checked_path(folder, ref):
    path = (folder / ref["path"]).resolve()
    require(path.is_relative_to(folder.resolve()) and path.is_file(), "Không tìm thấy tệp trong lượt chạy.")
    require(sha256_file(path) == ref["sha256"], f"Tệp đã thay đổi: {path.name}")
    return path


def status(folder: Path):
    batch = read(folder / "plan.json")
    if batch["budget"] is None and (folder / "budget.json").is_file():
        batch["budget"] = read(folder / "budget.json")["credits"]
    require(batch["url"] == FLOW_URL and batch["provider"] == "google_flow_web"
            and batch["aspect_ratio"] == "9:16" and batch["outputs"] == 1, "Sai cấu hình Flow.")
    view = {key: value for key, value in batch.items() if key != "tasks"}
    done, total = {}, 0
    for job in batch["tasks"]:
        key = clean_id(job["id"])
        reserved = folder / f"{key}.reserved.json"
        result = folder / f"{key}.done.json"
        if reserved.exists():
            total += read(reserved)["credits"]
            if result.exists():
                record = read(result)
                checked_path(folder, record)
                done[key] = record
                continue
            state = "pending"
        else:
            state = "draft" if batch["budget"] is None else "ready"
        if job["mode"] == "Extend":
            src = done.get(job["source_id"])
            require(src is not None, "Cần xác nhận clip nguồn trước khi Extend.")
            job["source_clip"] = str(checked_path(folder, src))
        refs = [done[x["from"]] if "from" in x else x for x in job["inputs"]]
        job["inputs"] = [str(checked_path(folder, x)) for x in refs]
        break
    else:
        state, job = "complete", None
    return dict(**view, state=state, run=str(folder.resolve()), reserved_credits=total,
                completed=done, count=len(batch["tasks"]), current=job)


def approve(folder: Path, budget: int):
    view = status(folder)
    require(view["state"] == "draft", "Chỉ có thể cấp ngân sách một lần cho bản nháp.")
    require(view["estimated_credits"] <= budget, "Ngân sách thấp hơn ước tính.")
    write_once(folder / "budget.json", {"credits": budget})
    return status(folder)


def reserve(folder: Path, key: str, quote: int):
    view = status(folder)
    job = view["current"]
    require(view["state"] == "ready", "Chỉ được gửi tác vụ ready. Kiểm tra trạng thái trước khi thử lại.")
    require(key == job["id"], "Sai mã tác vụ hoặc thứ tự.")
    require(0 <= quote <= job["estimated_credits"], "Giá trên Flow vượt ước tính hoặc không hợp lệ.")
    require(view["reserved_credits"] + quote <= view["budget"], "Vượt ngân sách.")
    write_once(folder / f"{key}.reserved.json", {"credits": quote})
    return {"state": "reserved_once", "id": key, "quoted_credits": quote, "current": job}


def finish(folder: Path, key: str, downloaded: Path):
    view = status(folder)
    job = view["current"]
    require(view["state"] == "pending" and key == job["id"], "Chưa giữ chỗ hoặc sai tác vụ.")
    require(downloaded.is_file() and not downloaded.is_symlink(), "Thiếu tệp tải về.")
    output = job["output"]
    clean_id(Path(output).stem)
    require(Path(output).name == output, "Tên kết quả không an toàn.")
    if job["mode"] == "Image":
        output = str(Path(output).with_suffix(image_extension(downloaded)))
        meta = {}
    else:
        # Browser-managed downloads sometimes have an opaque name without a suffix.
        with downloaded.open("rb") as src:
            require(src.read(12)[4:8] == b"ftyp", "Cần tệp MP4 từ Google Flow.")
        meta = probe_video(downloaded.resolve())
        require("error" not in meta, meta.get("error", "Không đọc được video."))
        require(meta["height"] > 0 and abs(meta["width"] / meta["height"] - 9/16) < .02,
                "Video tải về không phải 9:16.")
        require(meta["width"] >= int(job["resolution"][:-1]) and
                abs(meta["duration_sec"] - job.get("output_duration", job["duration"])) <= .5,
                "Sai độ phân giải hoặc thời lượng. Kiểm tra lại đúng ô kết quả trên Flow.")
        meta = {field: meta[field] for field in ("duration_sec", "width", "height", "fps", "has_audio")}
    digest = sha256_file(downloaded)
    require(all(r["sha256"] != digest for r in view["completed"].values()), "Tệp này đã gắn với tác vụ khác.")
    dest = folder / "results" / output
    require(dest.resolve().parent == folder.resolve() / "results", "Thư mục đầu ra không hợp lệ.")
    if not dest.exists():
        with downloaded.open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    require(sha256_file(dest) == digest, "Không ghi đè tệp khác đã có.")
    write_once(folder / f"{key}.done.json",
               {"path": str(dest.relative_to(folder)), "sha256": digest, **meta})
    view = status(folder)
    if view["state"] == "complete" and "campaign_id" in view:
        campaign = view["campaign_id"]
        variant = view["variant"]
        name = f"{campaign}_{variant}"
        clips = [{"scene_id": Path(t["output"]).stem, "path": str(dest.parent.resolve() / t["output"]),
                  "trim_start": 0, "duration": t["trim_to"]}
                 for t in read(folder / "plan.json")["tasks"] if t["mode"] == "Frames"]
        write_once(folder / "render_plan.json", {
            "campaign_id": campaign, "variant": variant, "width": 1080, "height": 1920, "fps": 30,
            "clips": clips, "voiceover": f"05_audio_subs/{name}.mp3", "subtitles": f"05_audio_subs/{name}.srt",
            "output": str(folder.resolve() / f"{name}_1080x1920.mp4"),
        })
    return view


def main(argv=None):
    parser = argparse.ArgumentParser(description="ChatGPT → Google Flow Web, không dùng API key.")
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("plan", help="Xem trước. Thêm --run để chuẩn bị ảnh cho trình duyệt.")
    prep.add_argument("code", nargs="?", type=str.upper)
    prep.add_argument("--variant", type=str.upper, choices=["A", "B", "C", "D", "E", "ALL"])
    prep.add_argument("--resolution", choices=["360p", "720p"])
    prep.add_argument("--economy", choices=["photo", "extend"],
                      help="10 giây 360p + thẻ ảnh cục bộ hoặc Extend thêm 5 giây.")
    prep.add_argument("--optimize-360p", action="store_true",
                      help="Chọn 360p cho mã hàng, bổ sung chỉ dẫn hình ảnh và so sánh credit.")
    prep.add_argument("--campaign", type=Path)
    prep.add_argument("--hook")
    prep.add_argument("--reference", type=Path, action="append", default=[])
    prep.add_argument("--run", type=Path, help="Thư mục mới dùng chung với trình duyệt.")
    prep.add_argument("--budget", type=int, help="Trần credit đã được phép. Bỏ qua để chỉ soạn nháp.")
    for name in ("status", "approve", "reserve", "finish"):
        cmd = commands.add_parser(name)
        cmd.add_argument("run", type=Path)
        if name == "approve":
            cmd.add_argument("--budget", type=int, required=True)
        if name in ("reserve", "finish"):
            cmd.add_argument("id")
        if name == "reserve":
            cmd.add_argument("--quote", type=int, required=True, help="Giá một lượt trên giao diện Flow.")
        if name == "finish":
            cmd.add_argument("--file", type=Path, required=True, help="Tệp vừa tải từ đúng ô kết quả.")
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            result = plan(args)
            if args.run:
                result = stage(args.run, result)
        elif args.command == "approve":
            result = approve(args.run, args.budget)
        elif args.command == "reserve":
            result = reserve(args.run, args.id, args.quote)
        elif args.command == "finish":
            result = finish(args.run, args.id, args.file)
        else:
            result = status(args.run)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        print(f"[FLOW] {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
