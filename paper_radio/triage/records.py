import json
import re
from pathlib import Path
from typing import Any

TRIAGE_DECISIONS = ("advance_to_review", "queue_for_review", "skip")
SELECTED_TRIAGE_DECISIONS = frozenset(("advance_to_review", "queue_for_review"))


def normalize_triage_decision(decision: object) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(decision).strip().lower()).strip("_")
    aliases = {
        "advance": "advance_to_review",
        "advance_to_review": "advance_to_review",
        "promote": "advance_to_review",
        "review": "advance_to_review",
        "selected": "advance_to_review",
        "queue": "queue_for_review",
        "queued": "queue_for_review",
        "queue_review": "queue_for_review",
        "queue_for_review": "queue_for_review",
        "skip": "skip",
        "reject": "skip",
        "rejected": "skip",
        "not_relevant": "skip",
    }
    return aliases.get(normalized, normalized or "unknown")


def read_triage_json(path: Path) -> dict[str, Any]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Invalid triage JSON at {path}: {error}") from error
    if not isinstance(record, dict):
        raise RuntimeError(f"Invalid triage JSON at {path}: expected an object")
    return record


def triage_score(value: object, *, path: Path, field: str) -> float:
    if isinstance(value, bool):
        raise RuntimeError(f"Invalid triage score {field!r} in {path}: expected a number, got {value!r}")
    if isinstance(value, int | float):
        return float(value)
    raise RuntimeError(f"Invalid triage score {field!r} in {path}: expected a number, got {value!r}")
