"""Parse TikTok Shop violation notification text or screenshot images into structured policy codes."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

import cv2
import numpy as np

from ..extractors.ocr import _get_easyocr_reader
from ..extractors.text_analyzer import fold_vietnamese
from ..schemas import ParsedViolationTicket, TikTokOutcome

TICKET_RULE_PATTERNS: List[Tuple[str, str]] = [
    ("AIGC-01", r"(noi dung do ai|ai[- ]generated|aigc|khong gan nhan ai|chua khai bao ai|synthetic media)"),
    ("AIGC-02", r"(xoa logo|watermark|delogo|che logo)"),
    ("AIGC-03", r"(chat luong thap|low[- ]quality|slideshow)"),
    ("UNENG-01", r"(khong tuong tac|non[- ]interactive|anh tinh|ban ghi man hinh|lap lai|xuc pham|ban quay)"),
    ("AIGC-04", r"(san pham khong khop|inconsistent product|sai lech san pham|khong trung khop|khac san pham thuc)"),
    ("AIGC-05", r"(mao danh|impersonat|deepfake|quyen nhan than|bac si|chuyen gia gia|avatar)"),
    ("MKT-01", r"(gay hieu lam|misleading|thoi phong|cong dung|before[- ]and[- ]after|truoc va sau|y te|cam ket)"),
    ("MKT-02", r"(lech gia|sai gia|gia khong khop|misleading pric|khuyen mai het han|flash sale)"),
    ("MKT-03", r"(giat gan|sensational|thao tung|bi kich|khung hoang gia)"),
    ("MKT-04", r"(khong nguyen ban|unoriginal|reup|sao chep|nen tang khac|logo ngoai)"),
]

POINTS_PATTERNS = [
    re.compile(r"(?:tru|giam|-)\s*(\d{1,2})\s*diem"),
    re.compile(r"(\d{1,2})\s*diem\s*(?:vi pham|phat)"),
    re.compile(r"(\d{1,2})\s*violation\s*points?"),
    re.compile(r"(?:deducted|penalty)\s*[:\-]?\s*(\d{1,2})\s*pts?"),
]


def parse_violation_ticket_text(raw_text: str, source: str = "text") -> ParsedViolationTicket:
    """Extract violation rules, deducted CHR points, and severity outcome from TikTok Shop notice text."""
    folded = fold_vietnamese(raw_text)

    mapped_rules: List[str] = []
    for rule_id, rx in TICKET_RULE_PATTERNS:
        if re.search(rx, folded):
            mapped_rules.append(rule_id)

    points = 0
    for pat in POINTS_PATTERNS:
        m = pat.search(folded)
        if m:
            try:
                val = int(m.group(1))
                if 1 <= val <= 48:
                    points = max(points, val)
            except ValueError:
                pass

    outcome: TikTokOutcome = "points_deducted"
    if re.search(r"(khoa tai khoan|han che ban hang|dinh chi|tam khoa|suspend|ban)", folded):
        outcome = "account_restricted"
    elif re.search(r"(go gio hang|go lien ket|xoa neo san pham|anchor removed|product link removed)", folded):
        outcome = "cart_removed"
    elif re.search(r"(bop tuong tac|giam hien thi|khong de xuat|not eligible for for you|reduced visibility)", folded) and points == 0:
        outcome = "low_reach"
    elif points == 0 and not mapped_rules and re.search(r"(dat|duyet|approved|khong vi pham|passed)", folded):
        outcome = "passed"

    if mapped_rules:
        summary = f"Nhận diện được {len(mapped_rules)} nhóm lỗi ({', '.join(mapped_rules)})"
        if points > 0:
            summary += f", bị trừ {points} điểm."
        else:
            summary += "."
    else:
        summary = "Chưa khớp tự động mã lỗi cụ thể — bạn có thể chọn thủ công mã lỗi tương ứng bên dưới."

    return ParsedViolationTicket(
        raw_text=raw_text.strip(),
        extracted_from="screenshot_ocr" if source == "screenshot_ocr" else "text",
        detected_points_deducted=points,
        mapped_rule_ids=mapped_rules,
        suggested_outcome=outcome,
        summary_vi=summary,
    )


def parse_violation_ticket_image(image_path: str) -> ParsedViolationTicket:
    """Run offline EasyOCR on a TikTok Shop violation notification screenshot and parse it."""
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Không đọc được ảnh chụp thông báo vi phạm: {image_path}")

    h, w = img.shape[:2]
    if w > 1280:
        scale = 1280.0 / float(w)
        img = cv2.resize(img, (1280, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)

    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    reader = _get_easyocr_reader()
    results = reader.readtext(rgb, detail=1, paragraph=True)
    lines: List[str] = []
    for item in results:
        if len(item) >= 2:
            txt = str(item[1]).strip()
            if txt:
                lines.append(txt)

    extracted_text = "\n".join(lines)
    return parse_violation_ticket_text(extracted_text, source="screenshot_ocr")
