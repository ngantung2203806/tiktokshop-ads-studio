"""Vietnamese scene copy for the editor. Never changes a Flow prompt or quote."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata

from flow_plan import policy, require
from flow_savings import CTA, STORIES
from product_images import atomic_write
from setup_scriptwriter import ROOT, EXE, MODEL

TIMES = ((0, 4), (4, 10), (10, 15))
LIMITS = (14, 21, 17)
TONES = {
    "friendly": ("Gần gũi", "Trò chuyện như bạn bè, xưng mình và gọi bạn.",
                 "Bạn ghé giỏ hàng xem kỹ mẫu này nhé."),
    "curious": ("Gợi tò mò", "Mở đầu bằng câu hỏi gợi tò mò, sau đó hé lộ chi tiết.",
                "Bạn muốn xem thêm góc nào? Ghé giỏ hàng xem nhé."),
    "short": ("Ngắn gọn", "Câu ngắn, vào ngay chi tiết đáng chú ý. Không dùng câu cảm thán.",
              "Chạm giỏ hàng để xem chi tiết."),
}
UNSAFE = re.compile(
    r"https?://|www\.|\b[\w-]+\.(?:com|vn|net|org|io|me)\b|"
    r"\d[\d., ]*\s*(?:[đk]\b|đồng\b|nghìn\b|ngàn\b|vnđ\b|vnd\b|₫|%)|"
    r"\b(?:da thật|da bò|chính hãng|rẻ nhất|bán chạy nhất|cam kết|đảm bảo)\b", re.I)


def check_content(lines):
    for line in lines:
        require(not UNSAFE.search(line), "Bỏ giá, liên kết hoặc lời khẳng định chưa kiểm chứng.")
    warnings = policy([(f"Cảnh {i}", line) for i, line in enumerate(lines, 1)])
    require(not warnings, "Kiểm tra lại lời bán hàng. " + " ".join(warnings))


def validate(lines):
    require(isinstance(lines, list) and len(lines) == 3, "Cần đủ ba cảnh.")
    result = []
    for value, limit, (start, end) in zip(lines, LIMITS, TIMES):
        require(isinstance(value, str) and len(value) <= 180 and
                not any(unicodedata.category(c).startswith("C") for c in value),
                "Mỗi cảnh chỉ nhập một dòng, tối đa 180 ký tự.")
        line = unicodedata.normalize("NFC", " ".join(value.split()))
        require(any(c.isalpha() for c in line) and len(line.split()) <= limit,
                f"Cảnh {start}–{end}s cần có lời và tối đa {limit} tiếng.")
        result.append(line)
    check_content(result)
    return result


def evidence(task):
    report = task.get("vision", {})
    disabled = report.get("disabled", [])
    if report.get("status") != "ready" or "all" in disabled:
        return {}
    return {key: report[key + "_vi"] for key in ("color", "detail")
            if key not in disabled and report.get(key + "_vi")}


def original(code, task):
    if task.get("scenes_vi"):
        return [scene["text"] for scene in task["scenes_vi"]]
    # Legacy single-shot 15s plans only have visual prompts.
    _, hook, body = STORIES[code]["ABCDE".index(task["id"][-1])]
    return [hook, body, CTA]


def hooks(code, letter, base, facts):
    # The three built-in collections have different shots from a newly uploaded product.
    catalog = {
        "S05": {
            "A": ["Áo đen mà vẫn bắt sáng, bạn thấy chưa?", "Đố bạn tìm được ánh kim trên vai áo."],
            "B": ["Cùng diện áo đen, bạn thích cài nút hay khoác mở?", "Đi hẹn đôi, cả hai mặc đen thì sao?"],
            "C": ["Đứng trước gương, bạn ngắm cổ áo hay dáng vai?", "Áo ngang hông nhìn nghiêng trông thế nào?"],
            "D": ["Mở bằng tiếng cài nút áo.", "Bắt nét trên đường viền bện khi tay lướt qua."],
            "E": ["Tối nay đi hẹn mà vẫn đang mặc áo thun?", "Thêm một lớp áo, bạn thấy khác chưa?"],
        },
        "S09": {
            "A": ["Bạn thường kéo kín khóa hay để mở?", "Cùng một áo khoác, thử hai cách mặc nhé."],
            "B": ["Đi hẹn đôi, bạn ghép hai màu nào?", "Đặt đen cạnh nâu, bạn nghiêng về màu nào?"],
            "C": ["Gấu áo đến đâu khi bạn xoay người?", "Bạn thường chọn áo khoác dài đến đâu?"],
            "D": ["Bắt đầu với tiếng kéo khóa.", "Đưa máy sát vân da và nút bấm."],
            "E": ["Ra phố mặc nâu hay be với áo thun sáng?", "Bạn chọn màu nào cho hôm nay?"],
        },
        "S10": {
            "A": ["Bạn đã thử đổi dáng cổ áo bằng khóa kéo?", "Kéo khóa một chút, nhìn lại cổ áo nhé."],
            "B": ["Cà phê cuối tuần, bạn chọn áo trắng hay xanh?", "Cùng cổ nâu, bạn thích tông áo nào?"],
            "C": ["Bạn có thấy đường viền trên vai áo?", "Thử nhìn cổ trắng trên nền áo tối nhé."],
            "D": ["Lấy nét vào đường thêu.", "Bắt đầu bằng tiếng kéo khóa thật gần."],
            "E": ["Tối nay thử áo đỏ rượu với jeans nhé?", "Bạn thấy sắc đỏ dưới đèn phố thế nào?"],
        },
    }
    if code in catalog:
        return [base[0], *catalog[code][letter]]
    detail = facts.get("detail", "chi tiết này")
    color = "màu " + facts["color"] if facts.get("color") else "màu sắc"
    options = {
        "A": [f"Bạn có để ý {detail} không?", "Đoán thử xem mình đang quay gì nào?"],
        "B": ["Hôm nay bạn sẽ chọn mẫu nào?", f"Ra gần cửa sổ xem {color} nhé."],
        "C": ["Thử nhìn nghiêng một chút nhé.", f"Nhìn từ góc này, bạn thấy {detail} chưa?"],
        "D": [f"Lấy nét chậm vào {detail}.", "Mở bằng cảnh cận, giữ tiếng động tự nhiên."],
        "E": [f"Bạn thích {color} hay kiểu dáng hơn?", "Chi tiết nào khiến bạn muốn xem lại?"],
    }
    return list(dict.fromkeys([base[0], *options[letter]]))


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def context(code, name, task):
    return digest([code, name, task["id"], [ref["sha256"] for ref in task["inputs"]],
                   original(code, task), evidence(task), task.get("vision", {}).get("disabled", [])])


class ScriptWriter:
    """One local override per SKU and variant. Re-evaluate against the current photo order."""
    def __init__(self, root):
        self.folder = root / "writer"

    def path(self, code, variant):
        require(re.fullmatch(r"[SP][0-9]+", code) and variant in tuple("ABCDE"), "Chọn một kịch bản A–E.")
        return self.folder / f"{code}-{variant}.json"

    def read(self, code, variant):
        path = self.path(code, variant)
        return json.loads(path.read_bytes()) if path.is_file() else None

    def draft(self, code, name, task):
        letter = task["id"][-1]
        base, facts = original(code, task), evidence(task)
        key = context(code, name, task)
        entry = self.read(code, letter)
        active = entry and entry["context"] == key
        return dict(code=code, variant=letter, name=name, facts=facts, original=base,
                    lines=validate(entry["lines"]) if active else base, applied=bool(active),
                    stale=bool(entry and not active), revision=digest([key, entry]), context=key,
                    hooks=hooks(code, letter, base, facts), limits=LIMITS, times=TIMES,
                    tones={key: val[0] for key, val in TONES.items()},
                    available=(ROOT / EXE).is_file() and (ROOT / MODEL).is_file())

    def save(self, draft, previous, lines):
        require(draft["revision"] == previous, "Ảnh hoặc kịch bản đã thay đổi. Hãy mở lại trình viết lời.")
        path = self.path(draft["code"], draft["variant"])
        if lines is None:
            path.unlink(missing_ok=True)
        else:
            entry = dict(context=draft["context"], lines=validate(lines))
            self.folder.mkdir(parents=True, exist_ok=True)
            atomic_write(path, json.dumps(entry, ensure_ascii=False).encode("utf-8"))
        return {"ok": True}

    def apply(self, code, name, batch):
        for task in batch["tasks"]:
            if task["mode"] != "Ingredients":
                continue
            letter = task["id"][-1]
            entry = self.read(code, letter)
            if not entry:
                continue
            if entry["context"] != context(code, name, task):
                batch["warnings"].append(f"Bản {letter} đã đổi ảnh hoặc phân tích. Đang dùng lời gốc.")
                continue
            task["scenes_vi"] = [dict(start=a, end=b, text=line, voiceover_vi="" if letter == "D" else line)
                                 for (a, b), line in zip(TIMES, validate(entry["lines"]))]
            task["edited_vi"] = True


def notes(code, name, batch):
    output = [f"{code} · {name}"]
    for task in batch["tasks"]:
        if task["mode"] != "Ingredients":
            continue
        letter = task["id"][-1]
        labels = ("Cảnh cận", "Chuyển nét", "Kết") if letter == "D" else ("Mở đầu", "Giới thiệu", "Mời xem")
        output.extend(["", f"{letter} · " + ("ASMR, không đọc lời" if letter == "D" else "Lời thu âm")])
        lines = original(code, task)
        policy(list(zip(labels, lines)))
        for (start, end), label, text in zip(TIMES, labels, lines):
            output.append(f"{start:02d}–{end:02d}s  {label}  ·  {text}")
    return ("\r\n".join(output) + "\r\n").encode("utf-8-sig")
