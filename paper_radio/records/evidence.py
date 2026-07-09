from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json, write_json


def evidence_path(root: Path, run_date: str, source: str) -> Path:
    return root / "data" / "triage" / "evidence" / run_date / f"{source}.json"


def write_evidence_record(root: Path, run_date: str, source: str, record: dict[str, Any]) -> Path:
    path = evidence_path(root, run_date, source)
    write_json(path, record, sort_keys=True)
    return path


def load_evidence_record(root: Path, run_date: str, source: str) -> dict[str, Any] | None:
    path = evidence_path(root, run_date, source)
    if not path.exists():
        return None
    loaded = read_json(path)
    return loaded if isinstance(loaded, dict) else None
