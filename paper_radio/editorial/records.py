from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from paper_radio.core.io import load_jsonl, upsert_jsonl_by_key

EDITORIAL_DIR = Path("data/editorial")
PAPER_DECISIONS_FILE = "paper_decisions.jsonl"
EPISODE_REVIEWS_FILE = "episode_reviews.jsonl"
RESEARCH_IDEAS_FILE = "research_ideas.jsonl"

PAPER_STATUSES = {"new", "starred", "assigned", "rejected", "used", "saved_for_later"}
EPISODE_STATUSES = {"generated", "needs_review", "needs_revision", "approved", "ready_for_notebooklm", "archived"}
IDEA_STATUSES = {"seed", "collecting_papers", "shaping_angle", "ready_to_run", "promoted", "archived"}


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def editorial_path(root: Path, filename: str) -> Path:
    return root / EDITORIAL_DIR / filename


def load_paper_decisions(root: Path) -> dict[str, dict[str, Any]]:
    return {
        str(row["paper_id"]): row
        for row in load_jsonl(editorial_path(root, PAPER_DECISIONS_FILE))
        if row.get("paper_id")
    }


def load_episode_reviews(root: Path) -> dict[str, dict[str, Any]]:
    return {
        str(row["episode_path"]): row
        for row in load_jsonl(editorial_path(root, EPISODE_REVIEWS_FILE))
        if row.get("episode_path")
    }


def load_research_ideas(root: Path) -> list[dict[str, Any]]:
    return load_jsonl(editorial_path(root, RESEARCH_IDEAS_FILE))


def _clean_tags(tags: list[str] | None) -> list[str]:
    if tags is None:
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        value = str(tag).strip()
        if value and value not in seen:
            cleaned.append(value)
            seen.add(value)
    return cleaned


def _clean_paper_ids(paper_ids: list[str] | None) -> list[str]:
    if paper_ids is None:
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for paper_id in paper_ids:
        value = str(paper_id).strip()
        if value and value not in seen:
            cleaned.append(value)
            seen.add(value)
    return cleaned


def save_paper_decision(
    root: Path,
    *,
    paper_id: str,
    status: str,
    notes: str = "",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    paper_id = paper_id.strip()
    if not paper_id:
        raise ValueError("paper_id is required")
    if status not in PAPER_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(PAPER_STATUSES))}")
    row = {
        "paper_id": paper_id,
        "status": status,
        "notes": notes.strip(),
        "tags": _clean_tags(tags),
        "updated_at": utc_now_iso(),
    }
    upsert_jsonl_by_key(editorial_path(root, PAPER_DECISIONS_FILE), [row], key="paper_id")
    return row


def save_episode_review(
    root: Path,
    *,
    episode_path: str,
    status: str,
    notes: str = "",
) -> dict[str, Any]:
    episode_path = episode_path.strip().strip("/")
    if not episode_path:
        raise ValueError("episode_path is required")
    if status not in EPISODE_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(EPISODE_STATUSES))}")
    row = {
        "episode_path": episode_path,
        "status": status,
        "notes": notes.strip(),
        "updated_at": utc_now_iso(),
    }
    upsert_jsonl_by_key(editorial_path(root, EPISODE_REVIEWS_FILE), [row], key="episode_path")
    return row


def save_research_idea(
    root: Path,
    *,
    idea_id: str,
    title: str,
    status: str,
    notes: str = "",
    paper_ids: list[str] | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    idea_id = idea_id.strip()
    title = title.strip()
    if not idea_id:
        raise ValueError("idea_id is required")
    if not title:
        raise ValueError("title is required")
    if status not in IDEA_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(IDEA_STATUSES))}")
    row = {
        "idea_id": idea_id,
        "title": title,
        "status": status,
        "notes": notes.strip(),
        "paper_ids": _clean_paper_ids(paper_ids),
        "tags": _clean_tags(tags),
        "updated_at": utc_now_iso(),
    }
    upsert_jsonl_by_key(editorial_path(root, RESEARCH_IDEAS_FILE), [row], key="idea_id")
    return row
