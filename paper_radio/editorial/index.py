from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.core.paths import display_path
from paper_radio.editorial.records import load_episode_reviews, load_paper_decisions, load_research_ideas
from paper_radio.episodes.audit import audit_episodes
from paper_radio.episodes.history import find_episode_paper_usage


def _read_object(path: Path) -> dict[str, Any]:
    try:
        data = read_json(path)
    except FileNotFoundError:
        return {}
    return data if isinstance(data, dict) else {}


def _artifact_state(path: Path, root: Path) -> dict[str, Any]:
    return {
        "path": display_path(path, root),
        "exists": path.exists(),
    }


def _episode_rows(root: Path, episode_reviews: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    audit_by_path = {report.episode_path: report.to_dict() for report in audit_episodes(root)}
    rows: list[dict[str, Any]] = []
    for manifest_path in sorted((root / "episodes").glob("*/*/manifest.json")):
        episode_dir = manifest_path.parent
        episode_path = display_path(episode_dir, root)
        manifest = _read_object(manifest_path)
        angle = _read_object(episode_dir / "episode_angle.json")
        paper_ids = [str(paper_id) for paper_id in manifest.get("paper_ids", []) if isinstance(paper_id, str)]
        rows.append(
            {
                "episode_path": episode_path,
                "episode_id": str(manifest.get("episode_id", "")),
                "title": str(manifest.get("title") or angle.get("title") or episode_dir.name),
                "episode_type": str(manifest.get("episode_type") or angle.get("episode_type") or ""),
                "date": episode_dir.parent.name,
                "slug": episode_dir.name,
                "paper_ids": paper_ids,
                "paper_count": len(paper_ids),
                "lead_angle": str(angle.get("lead_angle", "")),
                "brief_summary": str(angle.get("brief_summary", "")),
                "audit": audit_by_path.get(episode_path, {}),
                "editorial": episode_reviews.get(episode_path),
                "artifacts": {
                    "manifest": _artifact_state(manifest_path, root),
                    "episode_angle": _artifact_state(episode_dir / "episode_angle.json", root),
                    "research_ideas": _artifact_state(episode_dir / "research_ideas.json", root),
                    "audio_review": _artifact_state(episode_dir / "audio_review.json", root),
                    "research_dossier": _artifact_state(
                        episode_dir / "notebooklm_bundle" / "research_dossier.md", root
                    ),
                    "handoff": _artifact_state(episode_dir / "notebooklm_bundle" / "HANDOFF.md", root),
                },
            }
        )
    return rows


def _paper_rows(root: Path, paper_decisions: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    usage = find_episode_paper_usage(root)
    rows: list[dict[str, Any]] = []
    for paper_path in sorted((root / "data" / "papers").glob("*.json")):
        paper = _read_object(paper_path)
        paper_id = str(paper.get("paper_id") or paper_path.stem)
        review = _read_object(root / "data" / "reviews" / f"{paper_id}.json")
        rows.append(
            {
                "paper_id": paper_id,
                "title": str(paper.get("title", "")),
                "source": str(paper.get("source", "")),
                "source_id": str(paper.get("source_id", "")),
                "categories": paper.get("categories", []),
                "source_types": paper.get("source_types", []),
                "status": str(paper.get("status", "")),
                "triage_decision": str(paper.get("triage_decision", "")),
                "triage_rationale": str(paper.get("triage_rationale", "")),
                "research_score_estimate": paper.get("research_score_estimate"),
                "podcast_score_estimate": paper.get("podcast_score_estimate"),
                "review": {
                    "exists": bool(review),
                    "research_score": review.get("research_score"),
                    "podcast_score": review.get("podcast_score"),
                    "overclaim_score": review.get("overclaim_score"),
                    "replication_interest": review.get("replication_interest"),
                    "verdict": str(review.get("verdict", "")),
                },
                "episode_usage": usage.get(paper_id, []),
                "editorial": paper_decisions.get(paper_id),
                "paths": {
                    "paper_json": display_path(paper_path, root),
                    "paper_markdown": display_path(paper_path.with_suffix(".md"), root),
                    "review_json": display_path(root / "data" / "reviews" / f"{paper_id}.json", root),
                },
            }
        )
    return rows


def build_editorial_index(root: Path) -> dict[str, Any]:
    paper_decisions = load_paper_decisions(root)
    episode_reviews = load_episode_reviews(root)
    research_ideas = load_research_ideas(root)
    episodes = _episode_rows(root, episode_reviews)
    papers = _paper_rows(root, paper_decisions)
    return {
        "episodes": episodes,
        "papers": papers,
        "research_ideas": research_ideas,
        "counts": {
            "episodes": len(episodes),
            "papers": len(papers),
            "research_ideas": len(research_ideas),
            "starred_papers": sum(1 for decision in paper_decisions.values() if decision.get("status") == "starred"),
        },
    }
