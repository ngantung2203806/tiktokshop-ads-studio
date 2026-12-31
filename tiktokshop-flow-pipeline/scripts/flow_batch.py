#!/usr/bin/env python3
"""Serial local finishing with per-file approval, sampled QA and an offline review page."""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import threading
from pathlib import Path
from urllib.parse import quote

from flow_finish import PRESETS, SIZES, ffmpeg, render
from flow_quality import analyze, compare
from ingest_raw_assets import VIDEO_EXTS


def sources(path):
    if path.is_file():
        return [path.resolve()]
    if not path.is_dir():
        raise ValueError("Không tìm thấy thư mục hoặc video.")
    return sorted((p.resolve() for p in path.iterdir()
                   if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_EXTS),
                  key=lambda p: p.name.casefold())


def poster(src, dst, seconds, out):
    scale = "scale=270:480:flags=area,setsar=1"
    args = ["-ss", str(seconds), "-i", src]
    if dst:
        args += ["-ss", str(seconds), "-i", dst, "-filter_complex",
                 f"[0:v:0]{scale}[a];[1:v:0]{scale}[b];[a][b]hstack"]
    else:
        args += ["-vf", scale]
    ffmpeg("-n", *args, "-frames:v", "1", "-q:v", "3", out, timeout=60)
    if not out.is_file():
        raise ValueError("Không lấy được ảnh so sánh.")


def review(data):
    esc = html.escape
    items = []
    for i, row in enumerate(data["items"], 1):
        before, after = row.get("before"), row.get("after")
        errors = row.get("error")
        title = esc(row["name"])
        parts = [f"<h2>{i:02} &nbsp; {title}</h2>"]
        if errors:
            parts.append(f'<p class="note">{esc(errors)}</p>')
        if before:
            candidates = before["suggested_logo"]
            decision = f'Đã xử lý {row["logo"]}' if row.get("output") and row["logo"] else "Giữ nguyên"
            parts.append(f"<p>Gợi ý logo &nbsp; {candidates or 'Không phát hiện'} &nbsp; · &nbsp; {decision}</p>")
            parts.append("<table><tr><th></th><th>Kích thước</th><th>Giây</th><th>FPS</th>"
                         "<th>Độ nét</th><th>Nhiễu</th><th>Âm thanh</th></tr>")
            for label, m in (("Gốc", before), ("Xuất", after)):
                if m:
                    parts.append(f'<tr><th>{label}</th><td>{m["width"]} × {m["height"]}</td>'
                                 f'<td>{m["duration_sec"]}</td><td>{m["fps"]}</td>'
                                 f'<td>{m["detail"]}</td><td>{m["noise"]}</td>'
                                 f'<td>{"Có" if m["has_audio"] else "Không"}</td></tr>')
            parts.append("</table>")
            for label, m in (("Gốc", before), ("Xuất", after), ("So sánh", row.get("comparison"))):
                if m and m["warnings"]:
                    parts.append(f'<p class="note">{label} · {esc(" · ".join(m["warnings"]))}</p>')
            if "comparison" in row:
                change = row["comparison"]["mean_absolute_luma_change"]
                parts.append(f'<p>Chênh lệch độ sáng trung bình ngoài vùng chọn &nbsp; {change if change is not None else "—"} / 255</p>')
        if "output" in row:
            parts.append(f'<a href="{quote(row["output"])}">Mở video đã xuất ↗</a>')
        if "poster" in row:
            image = f'<figure><img alt="Khung hình mẫu" src="{quote(row["poster"])}">'
            image += "<figcaption>Gốc &nbsp; / &nbsp; Bản xuất</figcaption></figure>" if after else "<figcaption>Gốc</figcaption></figure>"
        else:
            image = ""
        items.append(f"<article>{image}<div>{''.join(parts)}</div></article>")
    complete = sum("output" in i for i in data["items"])
    engine = "Real-ESRGAN x4+" if data["engine"] == "ai" else "FFmpeg"
    summary = "Quét thử" if data["scan"] else f"{complete} video đã xuất"
    return f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Kiểm tra video Flow</title>
<style>
*{{box-sizing:border-box}}body{{margin:auto;max-width:1160px;padding:4vw 3vw;background:#eff4f4;color:#19333d;font:15px/1.5 Segoe UI,Arial,sans-serif}}
header{{padding:26px 32px;background:#12313b;color:white;border-radius:18px}}h1,h2,p{{margin:0 0 12px}}header b{{color:#8de9ce}}
h1{{font-size:clamp(24px,4vw,40px);line-height:1.25;margin-top:8px}}h2{{font-size:20px;overflow-wrap:anywhere}}
article{{display:flex;align-items:center;gap:24px;background:white;padding:22px;margin:22px 0;border-radius:16px}}
div{{min-width:0;flex:1;overflow:auto}}figure{{margin:0;width:36%;text-align:center}}img{{max-width:100%;border:1px solid #e2eae9}}
figcaption{{font-size:13px;color:#567}}table{{width:100%;border-collapse:collapse;margin:12px 0;font-variant-numeric:tabular-nums}}
th,td{{font-size:13px;text-align:left;padding:8px 5px;border-bottom:1px solid #deebea;white-space:nowrap}}
th{{color:#426068}}a{{font-weight:bold;color:#006c5e}}.note{{background:#fff4de;color:#784307;padding:8px 12px;border-radius:8px;overflow-wrap:anywhere}}
@media(max-width:860px){{article{{display:block}}figure{{width:100%;margin-bottom:16px}}}}
</style><header><b>TIKTOK SHOP &nbsp; / &nbsp; FLOW STUDIO</b><h1>Kiểm tra video</h1>
{summary} &nbsp; · &nbsp; {engine} &nbsp; · &nbsp; {esc(data['preset'])} &nbsp; · &nbsp; {data['size']}p</header>
{''.join(items)}
<p>So sánh tối đa 13 mẫu ở 360 × 640. Độ nét và nhiễu là chỉ báo tương đối. Độ nét cao cũng có thể do nhiễu.
Hãy xem lại vân vải, logo và chuyển động trong bản xuất. Khi đăng, nhớ khai báo nội dung do AI tạo.</p></html>"""


def save_report(folder, data):
    for name, content in (("report.json", json.dumps(data, ensure_ascii=False, indent=2)),
                          ("index.html", review(data))):
        tmp = folder / (name + ".partial")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, folder / name)


def run(paths, folder, *, preset="balanced", size=1080, engine="ffmpeg", boxes=None,
        scan=False, progress=print, cancel=None):
    if not paths:
        raise ValueError("Không có clip trong danh sách.")
    if engine not in ("ffmpeg", "ai") or preset not in PRESETS or size not in SIZES:
        raise ValueError("Cấu hình xuất không hợp lệ.")
    if engine == "ai" and not scan:
        from flow_ai import executable
        executable()
    cancel = cancel or threading.Event()
    boxes = boxes or {}
    if not isinstance(boxes, dict) or set(boxes) - {p.name for p in paths}:
        raise ValueError("Danh sách vùng logo phải dùng đúng tên tệp nguồn.")
    if len({p.name.casefold() for p in paths}) != len(paths):
        raise ValueError("Trùng tên tệp. Vui lòng tách thành hai lô.")
    folder.mkdir(parents=True, exist_ok=False)
    data = dict(engine=engine, preset=preset, size=size, scan=scan, total=len(paths), items=[])
    for i, src in enumerate(paths, 1):
        if cancel.is_set():
            break
        prefix = f"[{i}/{len(paths)}] {src.name[:35]}  ·  "
        row = dict(name=src.name, logo=None if scan else boxes.get(src.name))
        data["items"].append(row)
        try:
            progress(prefix + "Kiểm tra nguồn")
            before, original = analyze(src)
            row["before"] = before
            dst = None
            if not scan:
                progress(prefix + "Đang xuất")
                dst = folder / f"{i:03}-{src.stem}.{engine}.{size}p.mp4"
                render(src, dst, preset, size, row["logo"], engine=engine,
                       progress=lambda msg: progress(prefix + msg), cancel=cancel)
                row["output"] = dst.name
                progress(prefix + "Đối chiếu đầu ra")
                after, result = analyze(dst)
                row["after"] = after
                row["comparison"] = compare(before, after, original, result, row["logo"])
            image = folder / f"{i:03}.jpg"
            poster(src, dst, round(max(0, before["duration_sec"]/2 - 1/before["fps"]), 4), image)
            row["poster"] = image.name
        except Exception as exc:
            row["error"] = str(exc)
            progress(prefix + row["error"][:110])
        save_report(folder, data)
    data["cancelled"] = cancel.is_set()
    save_report(folder, data)
    return data


def main(argv=None):
    p = argparse.ArgumentParser(description="Kiểm tra và xuất lần lượt video Flow.")
    p.add_argument("source", type=Path, help="Một video hoặc thư mục video")
    p.add_argument("--out", type=Path, required=True, help="Thư mục mới cho báo cáo và video")
    p.add_argument("--engine", choices=["ffmpeg", "ai"], default="ffmpeg")
    p.add_argument("--size", type=int, choices=SIZES, default=1080)
    p.add_argument("--preset", choices=PRESETS, default="balanced")
    choices = p.add_mutually_exclusive_group()
    choices.add_argument("--scan", action="store_true", help="Chỉ phân tích, không xuất video")
    choices.add_argument("--boxes", type=Path, help="JSON vùng đã duyệt theo tên từng tệp")
    args = p.parse_args(argv)
    try:
        boxes = None
        if args.boxes:
            boxes = json.loads(args.boxes.read_text(encoding="utf-8-sig"))
            if not isinstance(boxes, dict):
                raise ValueError("Cần JSON dạng đối tượng.")
        data = run(sources(args.source), args.out, scan=args.scan, boxes=boxes, preset=args.preset,
                   size=args.size, engine=args.engine)
        print((args.out / "index.html").resolve())
        return int(any("error" in item for item in data["items"]))
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
