#!/usr/bin/env python3
"""Scan TikTok Shop scripts (.json, .srt, .txt, .md) for restricted/banned claim patterns."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ERROR_PATTERNS: list[tuple[str, str]] = [
    (r"\b100\s*%", "Cam kết tuyệt đối '100%' dễ bị TikTok Shop quét vi phạm tuyên bố phóng đại"),
    (r"tuyệt đối", "Từ ngữ khẳng định tuyệt đối ('tuyệt đối')"),
    (r"vĩnh viễn", "Cam kết hiệu quả 'vĩnh viễn'"),
    (r"chữa khỏi|trị dứt điểm|đặc trị|chữa bệnh", "Tuyên bố công dụng y tế/chữa bệnh trái quy định"),
    (r"hiệu quả tức thì|trắng ngay lập tức", "Cam kết kết quả tức thì phóng đại"),
    (r"tốt nhất thị trường|số\s*1\s*việt nam|duy nhất trên thị trường", "So sánh nhất không có chứng nhận"),
    (r"\bzalo\b|\bfacebook\b|inbox ngoài|chuyển khoản riêng", "Điều hướng giao dịch ra ngoài sàn TikTok Shop"),
    (r"\b0[35789]\d{8}\b", "Chứa số điện thoại cá nhân (rủi ro điều hướng ngoài sàn)"),
]

WARN_PATTERNS: list[tuple[str, str]] = [
    (r"cam kết|đảm bảo", "Kiểm tra ngữ cảnh từ 'cam kết/đảm bảo' để tránh thành lời hứa tuyệt đối"),
    (r"rẻ nhất|siêu rẻ|giá sốc nhất", "Từ ngữ so sánh giá dễ bị rà soát"),
    (r"giảm cân|trắng bật tông|hết mụn|hết nám", "Cụm từ nhạy cảm ngành làm đẹp/sức khỏe — cần diễn đạt trung tính (hỗ trợ/cảm giác)"),
    (r"hoàn tiền", "Kiểm tra điều kiện hoàn tiền khớp chính sách sàn"),
]


def extract_text_entries(path: Path) -> list[tuple[str, str]]:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        if isinstance(data, list):
            return job_text_entries(data)
        if not isinstance(data, dict):
            raise ValueError("Cần một chiến dịch hoặc danh sách jobs.")
        entries: list[tuple[str, str]] = []
        for idx, hook in enumerate(data.get("hooks", []), 1):
            hid = hook.get("hook_id", f"hook_{idx}")
            for field in ("voiceover_vi", "caption_vi"):
                if hook.get(field):
                    entries.append((f"{hid}.{field}", str(hook[field])))
        for idx, scene in enumerate(data.get("body_scenes", []), 1):
            sid = scene.get("scene_id", f"scene_{idx}")
            for field in ("voiceover_vi", "caption_vi"):
                if scene.get(field):
                    entries.append((f"{sid}.{field}", str(scene[field])))
        if not entries:
            entries.append((path.name, raw))
        return entries

    return [(f"line {i}", line.strip()) for i, line in enumerate(raw.splitlines(), 1) if line.strip()]


def job_text_entries(jobs: list[dict]) -> list[tuple[str, str]]:
    entries = []
    for idx, job in enumerate(jobs, 1):
        if not isinstance(job, dict):
            raise ValueError(f"Job {idx} phải là object.")
        for field in ("prompt", "voiceover_vi", "caption_vi"):
            if job.get(field):
                entries.append((f"job_{idx}.{field}", str(job[field])))
    return entries


def check_entries(
    entries: Iterable[tuple[str, str]],
    extra_banned: Iterable[str] = (),
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    extra_compiled = [(re.escape(word.strip()), f"Từ cấm riêng của sản phẩm: '{word.strip()}'") for word in extra_banned if word.strip()]

    for loc, text in entries:
        for pattern, reason in ERROR_PATTERNS + extra_compiled:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                errors.append({"location": loc, "match": match.group(0), "reason": reason, "text": text})
        for pattern, reason in WARN_PATTERNS:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                warnings.append({"location": loc, "match": match.group(0), "reason": reason, "text": text})
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra từ cấm/rủi ro chính sách TikTok Shop.")
    parser.add_argument("target", type=Path, help="File .json kịch bản, .srt phụ đề, hoặc .txt/.md")
    parser.add_argument("--extra-banned", nargs="*", default=[], help="Danh sách từ cấm bổ sung")
    args = parser.parse_args()

    if not args.target.exists():
        print(f"[ERROR] Không tìm thấy file: {args.target}", file=sys.stderr)
        return 2

    entries = extract_text_entries(args.target)
    errors, warnings = check_entries(entries, args.extra_banned)

    print(f"=== TikTok Shop Policy Check: {args.target} ===")
    if not errors and not warnings:
        print("[PASS] Không phát hiện từ cấm hay cụm từ rủi ro cao.")
        return 0

    for item in errors:
        print(f"[ERROR] {item['location']} -> '{item['match']}': {item['reason']}")
        print(f"        Nội dung: {item['text']}")

    for item in warnings:
        print(f"[WARN]  {item['location']} -> '{item['match']}': {item['reason']}")
        print(f"        Nội dung: {item['text']}")

    print(f"\nTổng kết: {len(errors)} lỗi cần sửa, {len(warnings)} cảnh báo cần rà soát.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
