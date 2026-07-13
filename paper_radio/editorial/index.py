import json
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.core.paths import display_path
from paper_radio.editorial.records import load_episode_reviews, load_paper_decisions, load_research_ideas
from paper_radio.episodes.audit import EpisodeAuditReport, audit_episodes
from paper_radio.episodes.audit_capsule import validate_audit_capsule


def _read_object(path: Path) -> dict[str, Any]:
    try:
        data = read_json(path)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _artifact_state(path: Path, root: Path) -> dict[str, Any]:
    return {
        "path": display_path(path, root),
        "exists": path.exists(),
    }


def _read_array(path: Path) -> list[dict[str, Any]]:
    try:
        data = read_json(path)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    return [dict(row) for row in data if isinstance(row, dict)]


def _capsule_paths(episode_dir: Path, root: Path) -> dict[str, str]:
    audit_dir = episode_dir / "audit"
    return {
        "candidate_universe_path": display_path(audit_dir / "candidate_universe.json", root),
        "reviewed_papers_path": display_path(audit_dir / "reviewed_papers.json", root),
        "selection_path": display_path(audit_dir / "episode_selection.json", root),
        "run_receipt_path": display_path(audit_dir / "run_receipt.json", root),
        "reviews_path": display_path(audit_dir / "reviews", root),
    }


def _episode_decisions(selection: dict[str, Any]) -> dict[str, dict[str, Any]]:
    decisions: dict[str, dict[str, Any]] = {}
    for field, status in (("selected_papers", "selected"), ("rejected_papers", "rejected")):
        rows = selection.get(field, [])
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            paper_id = row.get("paper_id")
            if isinstance(paper_id, str) and paper_id:
                decisions[paper_id] = {"status": status, **row}
    return decisions


def _review_summary(review: dict[str, Any]) -> dict[str, Any]:
    return {
        "exists": bool(review),
        "research_score": review.get("research_score"),
        "podcast_score": review.get("podcast_score"),
        "overclaim_score": review.get("overclaim_score"),
        "replication_interest": review.get("replication_interest"),
        "verdict": str(review.get("verdict", "")),
    }


def _reviewed_papers(
    root: Path,
    episode_dir: Path,
    receipt: dict[str, Any],
) -> list[dict[str, Any]]:
    snapshots = _read_array(episode_dir / "audit" / "reviewed_papers.json")
    selection = _read_object(episode_dir / "audit" / "episode_selection.json")
    decisions = _episode_decisions(selection)
    episode_path = display_path(episode_dir, root)
    listing_date = episode_dir.parent.name
    reviewed: list[dict[str, Any]] = []
    for snapshot in snapshots:
        paper_id = snapshot.get("paper_id")
        if not isinstance(paper_id, str) or not paper_id:
            continue
        review_path = episode_dir / "audit" / "reviews" / f"{paper_id}.json"
        decision = decisions.get(paper_id)
        reviewed.append(
            {
                **snapshot,
                "episode_path": episode_path,
                "listing_date": listing_date,
                "selected": decision is not None and decision.get("status") == "selected",
                "reviewed": True,
                "episode_decision": decision,
                "reviewed_papers_path": display_path(
                    episode_dir / "audit" / "reviewed_papers.json", root
                ),
                "review_path": display_path(review_path, root),
                "run_receipt_path": display_path(episode_dir / "audit" / "run_receipt.json", root),
                "executed_at": str(receipt.get("executed_at", "")),
                "agent": str(receipt.get("agent", "")),
                "review": _review_summary(_read_object(review_path)),
            }
        )
    return reviewed


def _capsule_data(
    root: Path,
    episode_dir: Path,
    capsule_is_valid: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    paths = _capsule_paths(episode_dir, root)
    if not capsule_is_valid:
        return [], {}, paths
    receipt = _read_object(episode_dir / "audit" / "run_receipt.json")
    reviewed = _reviewed_papers(root, episode_dir, receipt)
    capsule = {
        **paths,
        "listing_date": str(receipt.get("listing_date", episode_dir.parent.name)),
        "executed_at": str(receipt.get("executed_at", "")),
        "agent": str(receipt.get("agent", "")),
        "source_git": receipt.get("source_git", {}),
        "validation_status": str(receipt.get("validation_status", "")),
    }
    usage = receipt.get("usage")
    return reviewed, dict(usage) if isinstance(usage, dict) else {}, capsule


def _review_snapshot_key(snapshot: dict[str, Any]) -> tuple[str, str]:
    return (
        str(snapshot.get("listing_date", "")),
        str(snapshot.get("episode_path", "")),
    )


def _latest_review_snapshot(snapshots: list[dict[str, Any]]) -> dict[str, Any]:
    return max(snapshots, key=_review_snapshot_key)


def _qualify_capsule_errors(episode_path: str, report: dict[str, Any]) -> dict[str, Any]:
    errors = report.get("errors")
    if not isinstance(errors, list):
        return report
    qualified: list[str] = []
    for raw_error in errors:
        error = str(raw_error)
        qualified.append(
            f"{episode_path}/{error}"
            if error.startswith("audit/")
            else f"{episode_path}: {error}"
        )
    return {**report, "errors": qualified}


def _episode_rows(
    root: Path,
    episode_reviews: dict[str, dict[str, Any]],
    audit_reports: list[EpisodeAuditReport],
) -> list[dict[str, Any]]:
    audit_by_path = {report.episode_path: report for report in audit_reports}
    rows: list[dict[str, Any]] = []
    for manifest_path in sorted((root / "episodes").glob("*/*/manifest.json")):
        episode_dir = manifest_path.parent
        episode_path = display_path(episode_dir, root)
        manifest = _read_object(manifest_path)
        angle = _read_object(episode_dir / "episode_angle.json")
        paper_ids = [str(paper_id) for paper_id in manifest.get("paper_ids", []) if isinstance(paper_id, str)]
        audit_report = audit_by_path.get(episode_path)
        capsule_is_valid = not validate_audit_capsule(root, episode_dir)
        reviewed_papers, usage, capsule = _capsule_data(root, episode_dir, capsule_is_valid)
        audit = audit_report.to_dict() if audit_report is not None else {}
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
                "reviewed_papers": reviewed_papers,
                "reviewed_paper_count": len(reviewed_papers),
                "lead_angle": str(angle.get("lead_angle", "")),
                "brief_summary": str(angle.get("brief_summary", "")),
                "audit": _qualify_capsule_errors(episode_path, audit),
                "usage": usage,
                "capsule": capsule,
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


def _paper_rows(
    episodes: list[dict[str, Any]],
    paper_decisions: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    usage: dict[str, list[str]] = {}
    snapshots_by_id: dict[str, list[dict[str, Any]]] = {}
    for episode in episodes:
        reviewed_papers = episode.get("reviewed_papers", [])
        if not isinstance(reviewed_papers, list) or not reviewed_papers:
            continue
        episode_path = str(episode.get("episode_path", ""))
        paper_ids = episode.get("paper_ids", [])
        if isinstance(paper_ids, list) and episode_path:
            for selected_paper_id in paper_ids:
                if isinstance(selected_paper_id, str) and selected_paper_id:
                    usage.setdefault(selected_paper_id, []).append(episode_path)
        for snapshot in reviewed_papers:
            if not isinstance(snapshot, dict):
                continue
            paper_id = snapshot.get("paper_id")
            if isinstance(paper_id, str) and paper_id:
                snapshots_by_id.setdefault(paper_id, []).append(snapshot)

    rows: list[dict[str, Any]] = []
    for paper_id in sorted(snapshots_by_id):
        selected_episode_usage = usage.get(paper_id, [])
        snapshots = sorted(
            snapshots_by_id[paper_id],
            key=_review_snapshot_key,
            reverse=True,
        )
        latest = _latest_review_snapshot(snapshots)
        review = latest.get("review", {})
        review_summary = dict(review) if isinstance(review, dict) else _review_summary({})
        decision = latest.get("episode_decision")
        selection_status = str(decision.get("status", "")) if isinstance(decision, dict) else ""
        rows.append(
            {
                "paper_id": paper_id,
                "title": str(latest.get("title", "")),
                "source": str(latest.get("source", "")),
                "source_id": str(latest.get("source_id", "")),
                "categories": latest.get("categories", []),
                "source_types": [],
                "status": selection_status,
                "triage_decision": "",
                "triage_rationale": "",
                "selected": bool(selected_episode_usage),
                "reviewed": True,
                "review_status": str(latest.get("review_status", "")),
                "research_score_estimate": None,
                "podcast_score_estimate": None,
                "review": review_summary,
                "review_snapshots": snapshots,
                "episode_usage": selected_episode_usage,
                "editorial": paper_decisions.get(paper_id),
                "paths": {
                    "paper_json": str(latest.get("reviewed_papers_path", "")),
                    "paper_markdown": "",
                    "review_json": str(latest.get("review_path", "")),
                    "run_receipt": str(latest.get("run_receipt_path", "")),
                },
            }
        )
    return rows


def build_editorial_index(root: Path) -> dict[str, Any]:
    paper_decisions = load_paper_decisions(root)
    episode_reviews = load_episode_reviews(root)
    research_ideas = load_research_ideas(root)
    audit_reports = audit_episodes(root)
    episodes = _episode_rows(root, episode_reviews, audit_reports)
    papers = _paper_rows(episodes, paper_decisions)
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
