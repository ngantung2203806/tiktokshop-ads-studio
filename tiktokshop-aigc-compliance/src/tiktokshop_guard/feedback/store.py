"""Persistent JSONL feedback store for real TikTok Shop moderation outcomes."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..schemas import FeedbackRecord, TikTokOutcome

DEFAULT_FEEDBACK_PATH = Path(
    os.environ.get(
        "TIKTOK_GUARD_FEEDBACK_PATH",
        str(Path(__file__).resolve().parents[3] / "data" / "violation_feedback.jsonl"),
    )
)


def _resolve_path(feedback_path: Optional[Path] = None) -> Path:
    return Path(feedback_path) if feedback_path is not None else DEFAULT_FEEDBACK_PATH


def append_feedback(
    video_filename: str,
    tiktok_outcome: TikTokOutcome,
    feature_vector: Dict[str, float],
    points_deducted: int = 0,
    tiktok_reason_raw: str = "",
    mapped_rule_ids: Optional[List[str]] = None,
    is_false_positive_appeal: bool = False,
    declared_aigc_toggle: bool = False,
    sample_weight: Optional[float] = None,
    feedback_path: Optional[Path] = None,
) -> FeedbackRecord:
    """Append a verified real-world TikTok Shop outcome to the feedback dataset."""
    path = _resolve_path(feedback_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Higher learning weight for severe real-world enforcement events
    if sample_weight is None:
        if tiktok_outcome in ("points_deducted", "account_restricted"):
            sample_weight = 6.0
        elif tiktok_outcome == "cart_removed":
            sample_weight = 5.0
        else:
            sample_weight = 4.0

    rec = FeedbackRecord(
        feedback_id=uuid.uuid4().hex[:12],
        created_at=datetime.now(timezone.utc).isoformat(),
        video_filename=video_filename,
        tiktok_outcome=tiktok_outcome,
        points_deducted=max(0, int(points_deducted)),
        tiktok_reason_raw=tiktok_reason_raw.strip(),
        mapped_rule_ids=sorted(set(mapped_rule_ids or [])),
        is_false_positive_appeal=is_false_positive_appeal,
        declared_aigc_toggle=declared_aigc_toggle,
        sample_weight=float(sample_weight),
        feature_vector={k: float(v) for k, v in feature_vector.items()},
    )

    with open(path, "a", encoding="utf-8") as f:
        f.write(rec.model_dump_json() + "\n")
    return rec


def list_feedback(feedback_path: Optional[Path] = None, limit: int = 200) -> List[FeedbackRecord]:
    """Read stored TikTok Shop feedback records (newest first)."""
    path = _resolve_path(feedback_path)
    if not path.exists():
        return []
    records: List[FeedbackRecord] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(FeedbackRecord.model_validate_json(line))
            except Exception:
                continue
    records.reverse()
    return records[:limit]


def delete_feedback(feedback_id: str, feedback_path: Optional[Path] = None) -> bool:
    """Remove a specific feedback entry by ID."""
    path = _resolve_path(feedback_path)
    if not path.exists():
        return False
    kept: List[str] = []
    removed = False
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
                if obj.get("feedback_id") == feedback_id:
                    removed = True
                    continue
            except Exception:
                pass
            kept.append(raw)
    if removed:
        with open(path, "w", encoding="utf-8") as f:
            for item in kept:
                f.write(item + "\n")
    return removed


def feedback_summary(feedback_path: Optional[Path] = None) -> Dict[str, Any]:
    """Compute aggregate statistics over recorded real TikTok Shop moderation outcomes."""
    recs = list_feedback(feedback_path=feedback_path, limit=5000)
    by_outcome: Dict[str, int] = {}
    by_rule: Dict[str, int] = {}
    total_points = 0
    for r in recs:
        by_outcome[r.tiktok_outcome] = by_outcome.get(r.tiktok_outcome, 0) + 1
        total_points += r.points_deducted
        for rid in r.mapped_rule_ids:
            by_rule[rid] = by_rule.get(rid, 0) + 1
    return {
        "total_records": len(recs),
        "total_points_deducted": total_points,
        "by_outcome": by_outcome,
        "by_rule": by_rule,
        "store_path": str(_resolve_path(feedback_path)),
    }
