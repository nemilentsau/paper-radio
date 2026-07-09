import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from paper_radio.core.io import read_json, write_json
from paper_radio.records.papers import normalize_arxiv_source_id

HF_DAILY_API_URL = "https://huggingface.co/api/daily_papers"
HF_USER_AGENT = "paper-radio/0.1"


@dataclass(frozen=True)
class HFDailyEntry:
    arxiv_source_id: str
    upvotes: int | None
    github_repo: str
    github_stars: int | None


def hf_daily_snapshot_path(root: Path, date: str) -> Path:
    return root / "data" / "triage" / "hf_daily" / f"{date}.json"


def _fetch_json(url: str) -> object:
    request = Request(url, headers={"User-Agent": HF_USER_AGENT})
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _int_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _parse_payload(payload: object) -> dict[str, HFDailyEntry]:
    if not isinstance(payload, list):
        return {}
    entries: dict[str, HFDailyEntry] = {}
    for item in payload:
        if not isinstance(item, dict):
            continue
        paper: Any = item.get("paper")
        if not isinstance(paper, dict) or not paper.get("id"):
            continue
        source_id = normalize_arxiv_source_id(str(paper["id"]))
        entries.setdefault(
            source_id,
            HFDailyEntry(
                arxiv_source_id=source_id,
                upvotes=_int_or_none(paper.get("upvotes")),
                github_repo=str(paper.get("githubRepo") or ""),
                github_stars=_int_or_none(paper.get("githubStars")),
            ),
        )
    return entries


def fetch_hf_daily(
    root: Path,
    date: str,
    *,
    fetch_json: Callable[[str], object] = _fetch_json,
) -> dict[str, HFDailyEntry]:
    snapshot_path = hf_daily_snapshot_path(root, date)
    if snapshot_path.exists():
        payload = read_json(snapshot_path)
    else:
        payload = fetch_json(f"{HF_DAILY_API_URL}?date={date}")
        write_json(snapshot_path, payload)
    return _parse_payload(payload)
