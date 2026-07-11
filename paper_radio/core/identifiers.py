from datetime import date
from pathlib import Path


def validate_safe_path_segment(value: object, label: str) -> str:
    if isinstance(value, str) and value != value.strip():
        raise ValueError(f"{label} must not contain leading or trailing whitespace")
    if (
        not isinstance(value, str)
        or not value
        or value in {".", ".."}
        or "/" in value
        or "\\" in value
        or "\x00" in value
        or Path(value).name != value
    ):
        raise ValueError(f"{label} must be one safe nonempty path segment")
    return value


def validate_run_date(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("run_date must be a canonical ISO date in YYYY-MM-DD form")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("run_date must be a canonical ISO date in YYYY-MM-DD form") from error
    if parsed.isoformat() != value:
        raise ValueError("run_date must be a canonical ISO date in YYYY-MM-DD form")
    return value


def validate_artifact_paper_id(value: object) -> str:
    return validate_safe_path_segment(value, "paper_id")
