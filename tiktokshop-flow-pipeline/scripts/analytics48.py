"""First 48 hours, measured from actual posting time in Vietnam. No external requests."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from io import StringIO
import math
import re
from uuid import uuid4

from flow_plan import policy, require

VN = timezone(timedelta(hours=7))
MIN_CLICKS = 20
MIN_VIEWS = 100
MEASURES = ("views", "retention", "clicks", "orders", "revenue")
FIELDS = ["id", "modified", "code", "at", "variant", "title", *MEASURES]
# These are editorial angles, never inferred product claims.
DETAILS = {
    "S01": ("áo len cổ tròn", "đường rách xước"),
    "S02": ("áo khoác kaki", "hàng nút áo"),
    "S03": ("blazer ánh kim", "chuỗi hạt"),
    "S04": ("áo dài tay retro", "vệt màu loang"),
    "S05": ("áo tweed đen", "viền bện ánh kim"),
    "S06": ("áo dài tay", "khóa kéo ở cổ"),
    "S07": ("giày Derby đen", "rãnh đế dày"),
    "S08": ("vest cổ đứng", "hàng nút áo"),
    "S09": ("áo khoác vân da", "khóa kéo bạc"),
    "S10": ("sweater cổ polo", "phần phối màu"),
}


def due(event):
    return datetime.fromisoformat(event["at"]).replace(tzinfo=VN) + timedelta(hours=48)


def validate_numbers(m):
    require(isinstance(m, dict) and set(m) == set(MEASURES), "Cần đủ các cột kết quả 48 giờ.")
    for key in ("views", "clicks", "orders"):
        require(type(m[key]) is int and 0 <= m[key] <= 10**10, "Lượt xem, lượt bấm và đơn phải là số nguyên không âm.")
    require(m["orders"] <= m["clicks"] <= m["views"], "Kiểm tra lại số đơn ≤ số lần bấm ≤ số lượt xem.")
    pct = m["retention"]
    require(type(pct) in (int, float) and math.isfinite(pct) and 0 <= pct <= 100 and
            (m["views"] or pct == 0), "Tỷ lệ xem 3 giây từ 0 đến 100. Khi không có lượt xem, nhập 0.")
    revenue = m["revenue"]
    require(revenue is None or (type(revenue) is int and 0 <= revenue < 10**15 and
                                (m["orders"] or not revenue)), "Doanh thu cần số nguyên VND phù hợp với số đơn.")


def validate_result(event):
    if "result48" not in event:
        return
    require(event["status"] == "posted" and due(event) <= datetime.fromisoformat(event["modified"]),
            "Chỉ đo bài đã đăng đủ 48 giờ.")
    validate_numbers(event["result48"])


def validate_links(rows):
    seen, sides = set(), set()
    for event in rows.values():
        if event["kind"] != "event" or event.get("deleted"):
            continue
        if "result48" in event and event["link"]:
            # Normalise different referral links for the same published TikTok video.
            url = re.split(r"[?#]", event["link"])[0].rstrip("/")
            match = re.search(r"/video/(\d+)$", url)
            key = match[1] if match else url
            require(key not in seen, "Bài TikTok này đã có kết quả. Kiểm tra lại liên kết.")
            seen.add(key)
        if "experiment" in event:
            ab = rows.get(event["experiment"])
            arm = event["arm"]
            require(ab and ab["kind"] == "ab" and arm in ("A", "B") and
                    all(event[k] == ab[k] for k in ("code", "mode", "variant")) and
                    (not ab["outputs"] or ab["outputs"][arm] == event["video"]),
                    "Bài đăng không khớp thử nghiệm A/B.")
            pair = (ab["id"], arm)
            require(pair not in sides, "Mở bài đã lên lịch của phiên bản này để chỉnh sửa.")
            sides.add(pair)


def revision(stamp, previous):
    """Advance a row even when two saves occur within one Windows clock tick."""
    if previous:
        stamp = max(stamp, datetime.fromisoformat(previous) + timedelta(microseconds=1))
    return stamp.isoformat(timespec="microseconds")


def update_results(store, edits, *, preview=False):
    rows = store.read()
    seen = set()
    stamp = datetime.now(timezone.utc)
    require(isinstance(edits, list) and 0 < len(edits) <= 1000, "Chọn từ 1 đến 1.000 kết quả.")
    updates = []
    for edit in edits:
        key = edit["id"]
        row = rows.get(key)
        require(row and row["kind"] == "event" and not row["deleted"] and
                row["modified"] == edit["modified"], "Bài đã thay đổi. Tải lại dữ liệu hoặc mẫu CSV mới.")
        require(key not in seen, "Có hai dòng cho cùng một bài.")
        seen.add(key)
        require(row["status"] == "posted" and stamp >= due(row), "Chỉ nhập khi bài đã đăng đủ 48 giờ.")
        result = edit["result48"]
        if result is None:
            require("result48" in row and len(edits) == 1, "Không có số liệu để xóa.")
            del row["result48"]
        else:
            validate_numbers(result)
            if result == row.get("result48"):
                continue
            row["result48"] = result
        row["modified"] = revision(stamp, row["modified"])
        updates.append({"id": key, "title": row["title"], "result48": result})
    store.validate_calendar(rows)
    if not preview and updates:
        store.write(rows)
    return {"updates": updates}


def pct(num, den):
    return round(num * 100 / den, 2) if den else None


def summarize(events):
    metrics = [e["result48"] for e in events]
    views, clicks, orders = [sum(m[k] for m in metrics) for k in ("views", "clicks", "orders")]
    retained = sum(m["views"] * m["retention"] for m in metrics)
    sales = [m["revenue"] for m in metrics if m["revenue"] is not None]
    return dict(count=len(metrics), views=views, clicks=clicks, orders=orders,
                retention=round(retained/views, 2) if views else None,
                ctr=pct(clicks, views), cvr=pct(orders, clicks),
                revenue=sum(sales) if sales else None, reported=len(sales))


def opening(code, variant, rotation):
    if code.startswith("P"):
        pairs = [("Bạn nhìn thấy chi tiết nào đầu tiên?", "Thử nhìn gần hơn nhé!"),
                 ("Bạn thích góc nhìn nào?", "Nhìn tổng thể trước, rồi soi từng chi tiết."),
                 ("Nhìn nghiêng có gì khác?", "Đổi góc nhìn một chút nhé!")]
        return pairs[rotation % len(pairs)]
    product, detail = DETAILS[code]
    angles = {
        "A": (f"Bạn có để ý {detail}?", f"Nhìn gần {detail} nhé!"),
        "B": (f"Bạn sẽ phối {product} cùng ai?", f"Hẹn hò với {product} thì sao?"),
        "C": (f"{product.capitalize()} lên dáng thế nào?", f"Đổi góc nhìn với {product}"),
        "D": (f"Soi kỹ {detail}", f"Cận cảnh {product} có gì?"),
        "E": (f"Ra phố với {product} nhé?", f"Hôm nay thử {product}"),
    }
    extra = (f"Điểm nhấn của {product} là gì?", f"Thử nhìn từ {detail} nhé!")
    first, second = angles[variant]
    return [(first, second), (extra[0], extra[1]), (first, extra[1]),
            (second, extra[0]), (first, extra[0]), (second, extra[1])][rotation % 6]


def confidence_key(s):
    # Pool 20 pseudo-clicks with the SKU baseline to reduce the influence of small groups.
    return (s["score"], s["orders"], s["clicks"], s["ctr"] or 0)


def candidates(events):
    """Rank variant and mode together. Only pool observations within this product."""
    baseline = summarize(events)
    groups = {}
    for event in events:
        groups.setdefault((event["variant"], event["mode"]), []).append(event)
    ranking = []
    for (variant, mode), group in groups.items():
        s = summarize(group)
        rate = baseline["orders"] / baseline["clicks"] if baseline["clicks"] else 0
        s.update(variant=variant, mode=mode, score=(s["orders"] + MIN_CLICKS*rate)/(s["clicks"]+MIN_CLICKS),
                 eligible=s["clicks"] >= MIN_CLICKS and s["orders"] > 0)
        # Choose a representative post by the same shrinkage rule within the group.
        def evidence(e):
            m = e["result48"]
            return ((m["orders"]+MIN_CLICKS*rate)/(m["clicks"]+MIN_CLICKS), m["orders"], m["clicks"], e["at"])
        converted = [e for e in group if e["result48"]["orders"]]
        reliable = [e for e in converted if e["result48"]["clicks"] >= MIN_CLICKS]
        s["source"] = max(reliable or converted or group, key=evidence)["id"]
        ranking.append(s)
    ranking.sort(key=lambda s: (s["eligible"], confidence_key(s)), reverse=True)
    return ranking


def verdict(arms):
    if not all(arm and "result48" in arm for arm in arms):
        return "waiting"
    a, b = (arm["result48"] for arm in arms)
    if min(a["clicks"], b["clicks"]) < MIN_CLICKS:
        return "small"
    diff = a["orders"] * b["clicks"] - b["orders"] * a["clicks"]
    return "A" if diff > 0 else "B" if diff < 0 else "tie"


def insights(rows, at=None):
    at = at or datetime.now(VN)
    active = [e for e in rows.values() if not e.get("deleted")]
    posts, measured, schedule, split = {}, [], {}, {}
    for e in active:
        if e["kind"] != "event":
            continue
        if "experiment" in e:
            schedule[(e["experiment"], e["arm"])] = e
        if e["status"] != "posted":
            continue
        deadline = due(e)
        state = "waiting" if deadline > at else "ready"
        if state == "ready" and "result48" in e:
            state = "measured"
            measured.append(e)
        posts[e["id"]] = dict(state=state, deadline=deadline.strftime("%Y-%m-%dT%H:%M"),
                              stats=summarize([e]) if state == "measured" else None)
    tests = sorted((r for r in active if r["kind"] == "ab"), key=lambda r:r["modified"], reverse=True)
    for test in tests:
        arms = [schedule.get((test["id"], arm)) for arm in "AB"]
        split[test["id"]] = {"events": [e["id"] if e else None for e in arms], "verdict": verdict(arms)}
    by_code = {}
    for sku in sorted({e["code"] for e in measured}):
        group = [e for e in measured if e["code"] == sku]
        ranking = candidates(group)
        click_leader = max((s for s in ranking if s["views"] >= MIN_VIEWS and s["clicks"]),
                           key=lambda s:s["clicks"]/s["views"], default=None)
        winner = ranking[0] if ranking[0]["eligible"] else None
        by_code[sku] = dict(stats=summarize(group), ranking=ranking,
                            leader=winner, clicks=click_leader, proposal=None)
        if winner and (sku in DETAILS or sku.startswith("P")):
            source = rows[winner["source"]]
            similar = [t for t in tests if t["code"] == sku and t["variant"] == source["variant"]
                       and t["mode"] == source["mode"]]
            hook_a, hook_b = opening(sku, source["variant"], len(similar))
            learned = None
            for trial in similar:
                side = split[trial["id"]]["verdict"]
                if side in ("A", "B"):
                    learned = trial["id"]
                    keep = trial["hooks"][side]
                    options = [h for i in range(6) for h in opening(sku, source["variant"], len(similar)+i)
                               if h not in trial["hooks"].values()]
                    tried = [t["hooks"] for t in similar]
                    # Change the challenger, even when the just-finished B becomes the new A.
                    hook_a, hook_b = keep, min(options, key=lambda h:sum(h in pair.values() for pair in tried))
                    break
            by_code[sku]["proposal"] = dict(source=source["id"], variant=source["variant"], mode=source["mode"],
                                             hooks={"A": hook_a, "B": hook_b}, learned=learned)
    return dict(posts=posts, totals=summarize(measured), products=by_code, tests=split,
                min_clicks=MIN_CLICKS, min_views=MIN_VIEWS, local_time=at.astimezone(VN).strftime("%Y-%m-%dT%H:%M"))


def save_test(store, values):
    rows = store.read()
    code = values["code"]
    proposal = insights(rows)["products"].get(code, {}).get("proposal")
    require(proposal and values["proposal"] == proposal, "Đề xuất đã đổi. Hãy tải lại để đối chiếu số liệu.")
    source = rows[proposal["source"]]
    video = source.get("video", "")
    if source.get("experiment"):
        video = rows[source["experiment"]]["video"]  # use the clean source before titles were added
    if video not in rows:
        video = ""
    key = uuid4().hex
    row = dict(**proposal, kind="ab", code=code, title=source["title"], id=key,
               modified=datetime.now(timezone.utc).isoformat(timespec="microseconds"),
               video=video, outputs={})
    rows[key] = row
    store.write(rows)
    return row


def validate_test(row):
    hooks = row["hooks"]
    require(isinstance(hooks, dict) and set(hooks) == {"A","B"} and hooks["A"] != hooks["B"]
            and all(isinstance(h,str) and 1 <= len(h) <= 90 and not re.search(r"[\r\n]", h)
                    for h in hooks.values()), "Hai câu mở đầu phải khác nhau và nằm trên một dòng.")
    policy(list(hooks.items()))
    require(re.fullmatch("[a-f0-9]{32}",row["source"]) and
            (not row["learned"] or re.fullmatch("[a-f0-9]{32}", row["learned"])), "Sai bài gốc A/B.")
    outputs = row["outputs"]
    require(isinstance(outputs, dict) and (not outputs or set(outputs)=={"A","B"}) and
            all(re.fullmatch("[a-f0-9]{64}", v) for v in outputs.values()) and
            (not row["video"] or re.fullmatch("[a-f0-9]{64}",row["video"])), "Sai video A/B.")


def script_notes(test):
    """Local editing brief, deliberately independent of the paid generation queue."""
    mode = test["mode"]
    ending = {
        "photo":"Giữ thẻ ảnh sản phẩm thật và lời mời xem giỏ hàng.",
        "extend":"Dùng lại đoạn Extend đã nối của bản gốc.",
        "full":"Giữ cảnh kết của bản Flow 360p.",
        "hd":"Giữ cảnh kết của bản Flow 720p.",
    }[mode]
    lines = [f"{test['code']} · Kịch bản {test['variant']} · {test['title']}",
             "Thử nghiệm 15 giây · Chỉ thay chữ mở đầu"]
    for side in ("A","B"):
        lines += ["", "MỞ "+side, "0–3 giây · "+test["hooks"][side],
                  "3–10 giây · Giữ nguyên chuyển động, góc quay và chi tiết sản phẩm từ bài gốc.",
                  "10–15 giây · "+ending, "Dùng cùng âm thanh từ đầu đến cuối cho cả hai bản."]
    return "\r\n".join(lines).encode("utf-8-sig")


def csv_export(rows, code="", template=False):
    buf = StringIO(newline="")
    extra = [] if template else ["ctr_pct","cvr_pct"]
    writer = csv.DictWriter(buf, fieldnames=FIELDS+extra)
    writer.writeheader()
    report = insights(rows)
    for key, entry in report["posts"].items():
        if entry["state"] != ("ready" if template else "measured"):
            continue
        e = rows[key]
        if code and e["code"] != code:
            continue
        row = {k:e[k] for k in FIELDS if k in e}
        if row["title"].lstrip().startswith(("=", "+", "-", "@")):
            row["title"] = "'" + row["title"]
        if not template:
            row.update(**e["result48"], ctr_pct=entry["stats"]["ctr"], cvr_pct=entry["stats"]["cvr"])
        writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")


def csv_import(store, raw, preview):
    require(type(preview) is bool and isinstance(raw, str), "Thiếu nội dung CSV.")
    reader = csv.DictReader(StringIO(raw.lstrip("\ufeff"), newline=""), strict=True)
    require(reader.fieldnames == FIELDS, "Sai cột. Hãy dùng mẫu CSV của Studio.")
    current, edits = store.read(), []
    try:
        for row in reader:
            require(None not in row and None not in row.values(), f"Dòng {reader.line_num} thiếu hoặc dư cột.")
            if not any(row[k].strip() for k in MEASURES):
                continue
            source = current.get(row["id"])
            require(source and "result48" not in source and
                    all(source[k] == row[k] for k in ("code","at","variant")),
                    f"Dòng {reader.line_num} sai bài hoặc đã đo. Hãy tải mẫu mới.")
            vals = {}
            for k in MEASURES:
                txt = row[k].strip()
                if k == "retention":
                    require(re.fullmatch(r"\d+(?:[.,]\d+)?%?", txt), f"Dòng {reader.line_num} sai tỷ lệ xem.")
                    vals[k] = float(txt.rstrip("%").replace(",","."))
                elif k == "revenue" and not txt:
                    vals[k] = None
                else:
                    require(re.fullmatch(r"\d{1,15}", txt), f"Kiểm tra cột {k} dòng {reader.line_num}.")
                    vals[k] = int(txt)
            edits.append(dict(id=row["id"], modified=row["modified"], result48=vals))
    except csv.Error as err:
        raise ValueError("Tệp CSV sai định dạng.") from err
    return update_results(store, edits, preview=preview)
