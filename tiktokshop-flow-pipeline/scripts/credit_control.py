"""Local Flow credit ledger. All calls are serialized by StudioServer.lock and the queue owner."""
from __future__ import annotations

from datetime import date, datetime
import json
from uuid import uuid4

from analytics48 import VN
from flow_plan import require
from product_images import atomic_write
from scriptwriter import digest

MAX_CREDITS = 10_000_000


class DuplicateVideo(ValueError):
    def __init__(self, prior):
        self.prior = prior["id"]
        super().__init__(f"{prior['code']}-{prior['variant']} đã có video hoặc đã ghi chi cho lượt tương ứng. "
                         "Kiểm tra thư viện và Flow trước khi chuẩn bị một lượt mới.")


def flow_key(code, variant, task):
    """Local changes to narration, captions and outro do not justify another Flow generation."""
    return digest([code, variant, task["model"], task["mode"], task["duration"], task["resolution"],
                   task["prompt"], [r["sha256"] for r in task["inputs"]]])


def amount(value):
    require(type(value) is int and 0 <= value <= MAX_CREDITS, "Nhập số credit nguyên từ 0 đến 10.000.000.")
    return value


def period(entries, prefix, limit):
    spent = sum(e["actual"] for e in entries if e["actual"] is not None and e["day"].startswith(prefix))
    # Unresolved runs carry forward, including across midnight and a change of month.
    held = sum(e["estimate"] for e in entries if e["actual"] is None)
    left = None if limit is None else max(0, limit - spent - held)
    return dict(limit=limit, spent=spent, held=held, left=left,
                alert="full" if left == 0 else "near" if limit and left * 5 <= limit else "")


class CreditBook:
    def __init__(self, store, clock=None):
        self.store = store
        self.path = store.root / "credits.json"
        self.clock = clock or (lambda: datetime.now(VN))
        self.data = dict(daily=None, monthly=None, paused=False, version=0, entries={})

    @property
    def entries(self):
        return self.data["entries"]

    @property
    def paused(self):
        return self.data["paused"]

    def today(self):
        return self.clock().astimezone(VN).date().isoformat()

    def load(self):
        if self.path.is_file():
            try:
                data = json.loads(self.path.read_bytes())
                for k in ("daily", "monthly"):
                    if data[k] is not None:
                        amount(data[k])
                require(type(data["paused"]) is bool and type(data["version"]) is int, "Sai cấu hình.")
                for key, entry in data["entries"].items():
                    require(key == entry["id"], "Sai mã lượt.")
                    date.fromisoformat(entry["day"])
                    amount(entry["estimate"])
                    if entry["actual"] is not None:
                        amount(entry["actual"])
                self.data = data
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ValueError("Không đọc được credits.json. Khôi phục sổ credit trước khi tiếp tục.") from exc

    def commit(self, **updates):
        # Publish to memory only after atomic replacement succeeded.
        data = {**self.data, **updates, "version": self.data["version"] + 1}
        atomic_write(self.path, json.dumps(data, ensure_ascii=False).encode("utf-8"))
        self.data = data

    def put(self, entry):
        self.commit(entries={**self.entries, entry["id"]: entry})

    def totals(self):
        day = self.today()
        entries = self.entries.values()
        return dict(today=day, paused=self.paused, version=self.data["version"],
                    daily=period(entries, day, self.data["daily"]),
                    monthly=period(entries, day[:7], self.data["monthly"]),
                    pending=sum(e["actual"] is None for e in entries))

    def view(self, active=None):
        result = self.totals()
        rows = [{k: v for k, v in entry.items() if k not in ("key", "original")}
                for entry in reversed(self.entries.values())]
        complete = [r for r in rows if r["origin"] == "flow" and r.get("video") and r["actual"] is not None]
        average = round(sum(r["actual"] for r in complete) / len(complete), 2) if complete else None
        return dict(**result, active=active, entries=rows, completed=len(complete), average=average)

    def running(self):
        require(not self.paused, "Sản xuất đang tạm dừng. Mở Ngân sách để tiếp tục.")

    def check(self, extra=0):
        self.running()
        totals = self.totals()
        for name, label in (("daily", "ngày"), ("monthly", "tháng")):
            p = totals[name]
            require(p["limit"] is None or p["spent"] + p["held"] + extra <= p["limit"],
                    f"Vượt ngân sách {label}. Còn {p['left']} credit. Hãy kiểm tra mục Ngân sách.")

    def legacy_match(self, code, variant):
        # Earlier versions did not save prompt fingerprints. Match only identifiable local exports.
        for entry in self.store.read().values():
            if (entry["kind"] != "video" or entry.get("deleted") or entry["code"] != code or
                    not (entry.get("voiceVariant") == variant or entry["title"].startswith(f"{code}-{variant} · "))):
                continue
            if (self.store.media / (entry["id"] + ".mp4")).is_file():
                return dict(id=entry["id"], code=code, variant=variant)
        return None

    def reserve(self, job, code, variant, task, repeat=None):
        self.check(amount(task["estimated_credits"]))
        key = flow_key(code, variant, task)
        prior = None
        known_export = False
        for row in self.entries.values():
            if (row["code"], row["variant"]) != (code, variant):
                continue
            known_export |= bool(row.get("video"))
            if row.get("key") != key and row["origin"] != "legacy":
                continue
            require(row["actual"] is not None, "Lượt trùng đang tạm giữ credit. Hãy đối soát ở mục Ngân sách.")
            if row.get("video") or row["actual"]:
                prior = row
        if not prior and not known_export:
            prior = self.legacy_match(code, variant)
        if prior and repeat != prior["id"]:
            raise DuplicateVideo(prior)
        now = self.clock().astimezone(VN)
        self.put(dict(id=job, origin="flow", code=code, variant=variant, key=key,
                      day=now.date().isoformat(), started=now.date().isoformat(), time=now.strftime("%H:%M"),
                      estimate=task["estimated_credits"], quote=None, actual=None, video=None))

    def quote(self, job, value):
        entry = self.entries[job]
        require(amount(value) <= entry["estimate"], "Giá vượt dự toán.")
        self.put({**entry, "quote": value})

    def complete(self, job, outputs):
        entry = self.entries[job]
        self.put({**entry, "original": outputs["original"],
                  "video": outputs.get("voice") or outputs.get("ending") or outputs["full"]})

    def has_export(self, row):
        return any(self.entries.get(k, {}).get("video") for k in (row.get("run"), row["id"]))

    def complete_queue(self, row):
        """A recovered export updates its existing reservation. An imported file has no new Flow charge."""
        outputs = row["outputs"]
        job = row.get("run")
        if job in self.entries and self.entries[job].get("key") == row.get("flowKey"):
            self.complete(job, outputs)
        elif row["id"] not in self.entries:
            self.put(dict(id=row["id"], origin="local" if row.get("flowKey") else "legacy",
                          code=row["code"], variant=row["variant"], day=self.today(), key=row.get("flowKey"),
                          estimate=0, quote=None, actual=0, original=outputs.get("original"),
                          video=outputs.get("voice") or outputs.get("ending") or outputs.get("full")))

    def command(self, data, active):
        require(data["op"] == "pause" or (type(data.get("version")) is int and data["version"] == self.data["version"]),
                "Sổ credit đã thay đổi. Hãy tải lại trước khi ghi.")
        op = data["op"]
        if op == "limits":
            self.commit(**{k: amount(data[k]) if data[k] is not None else None for k in ("daily", "monthly")})
        elif op in ("pause", "resume"):
            self.commit(paused=op == "pause")
        else:
            require(op in ("settle", "manual"), "Thao tác credit không hợp lệ.")
            day = date.fromisoformat(data["day"]).isoformat()
            require(day <= self.today(), "Chọn ngày đã phát sinh chi phí.")
            actual = amount(data["actual"])
            if op == "manual":
                require(actual > 0, "Nhập số credit đã dùng ngoài Studio.")
                entry = dict(id=uuid4().hex, origin="manual", code="", variant="", estimate=0, quote=None, video=None)
            else:
                entry = self.entries.get(data["id"])
                require(entry and entry["origin"] in ("flow", "manual") and entry["id"] != active,
                        "Chờ lượt kết thúc hoặc dừng theo dõi rồi ghi chi phí.")
                require(entry["origin"] != "flow" or day >= entry.get("started", entry["day"]),
                        "Ngày dùng credit phải từ lúc chuẩn bị lượt trở đi.")
            self.put({**entry, "day": day, "actual": actual})
