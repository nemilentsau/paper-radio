from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.agents.jobs import (
    memory_card_selection_job_id,
    promote_memory_job_id,
    research_ideas_job_id,
    review_job_id,
    source_dossier_job_id,
)
from paper_radio.core.io import read_json, upsert_jsonl_by_key
from paper_radio.core.paths import project_relative
from paper_radio.discovery.source_fetch import validate_full_text_source
from paper_radio.episodes.angles import load_recent_episode_angles
from paper_radio.memory.cards import ensure_memory_scaffold, memory_cards_dir
from paper_radio.records.papers import load_paper_record, paper_markdown_relpath


@dataclass(frozen=True)
class EpisodeJobPlan:
    review_job_ids: list[str]
    source_dossier_job_id: str
    memory_card_selection_job_id: str | None = None
    research_ideas_job_id: str | None = None
    promote_memory_job_id: str | None = None


def _relative_episode_path(root: Path, episode_path: str) -> str:
    return project_relative(root, Path(episode_path))


def _manifest_path(root: Path, episode_path: str) -> Path:
    path = Path(episode_path)
    if path.is_absolute():
        return path / "manifest.json"
    return root / path / "manifest.json"


def _paper_ids(manifest: Mapping[str, object]) -> list[str]:
    paper_ids = manifest.get("paper_ids")
    if not isinstance(paper_ids, list):
        raise ValueError("episode manifest paper_ids must be a list")
    return [str(paper_id) for paper_id in paper_ids]


def episode_review_paths(manifest: Mapping[str, object], episode_path: str) -> list[str]:
    return [
        f"{episode_path}/audit/reviews/{paper_id}.json"
        for paper_id in _paper_ids(manifest)
    ]


def _downstream_review_paths(
    manifest: Mapping[str, object],
    episode_path: str,
    review_source: Literal["runtime", "episode_capsule"],
) -> list[str]:
    if review_source == "runtime":
        return [f"data/reviews/{paper_id}.json" for paper_id in _paper_ids(manifest)]
    if review_source == "episode_capsule":
        return episode_review_paths(manifest, episode_path)
    raise ValueError(f"Unsupported episode review source: {review_source!r}")


def _paper_paths(manifest: dict[str, Any]) -> dict[str, str]:
    value = manifest.get("paper_paths", {})
    if not isinstance(value, dict):
        return {}
    return {str(key): str(path) for key, path in value.items()}


def _review_job(root: Path, paper_id: str, paper_paths: dict[str, str]) -> dict[str, Any]:
    paper = load_paper_record(root, paper_id)
    full_text_path = validate_full_text_source(root, paper)
    metadata_path = paper_paths.get(paper_id, paper_markdown_relpath(paper_id))
    return {
        "job_id": review_job_id(paper_id),
        "kind": "review",
        "paper_id": paper_id,
        "input_paths": [metadata_path, full_text_path],
        "output_path": f"data/reviews/{paper_id}.json",
    }


def write_review_job_manifest(root: Path, paper_ids: list[str], paper_paths: dict[str, str] | None = None) -> list[str]:
    review_jobs = [_review_job(root, paper_id, paper_paths or {}) for paper_id in paper_ids]
    upsert_jsonl_by_key(manifest_path_for_kind(root, "review"), review_jobs)
    return [str(job["job_id"]) for job in review_jobs]


def _candidate_card_paths(root: Path) -> list[str]:
    cards_dir = memory_cards_dir(root)
    if not cards_dir.exists():
        return []
    return [path.relative_to(root).as_posix() for path in sorted(cards_dir.glob("*/*.md"))[:50]]


def _memory_card_selection_job(
    root: Path,
    manifest: dict[str, Any],
    episode_path: str,
    review_paths: list[str],
) -> dict[str, Any]:
    paper_ids = _paper_ids(manifest)
    episode_id = str(manifest["episode_id"])
    candidate_card_paths = _candidate_card_paths(root)
    return {
        "job_id": memory_card_selection_job_id(episode_id),
        "kind": "memory_card_selection",
        "episode_id": episode_id,
        "title": str(manifest["title"]),
        "episode_type": str(manifest["episode_type"]),
        "paper_ids": paper_ids,
        "review_paths": review_paths,
        "candidate_card_paths": candidate_card_paths,
        "input_paths": [f"{episode_path}/manifest.json", *review_paths, *candidate_card_paths],
        "episode_manifest_path": f"{episode_path}/manifest.json",
        "output_path": f"{episode_path}/memory_card_selection.json",
    }


def _source_dossier_job(
    root: Path,
    manifest: dict[str, Any],
    episode_path: str,
    review_paths: list[str],
) -> dict[str, Any]:
    paper_ids = _paper_ids(manifest)
    episode_id = str(manifest["episode_id"])
    source_job_id = str(manifest.get("script_job_id", source_dossier_job_id(episode_id)))
    memory_card_selection_path = f"{episode_path}/memory_card_selection.json"
    return {
        "job_id": source_job_id,
        "kind": "source_dossier",
        "episode_id": episode_id,
        "title": str(manifest["title"]),
        "episode_type": str(manifest["episode_type"]),
        "paper_ids": paper_ids,
        "review_paths": review_paths,
        "angle_history": load_recent_episode_angles(root, manifest),
        "input_paths": [
            f"{episode_path}/manifest.json",
            *review_paths,
            memory_card_selection_path,
        ],
        "episode_manifest_path": f"{episode_path}/manifest.json",
        "output_path": f"{episode_path}/script.json",
        "notebooklm_bundle_dir": f"{episode_path}/notebooklm_bundle",
        "bundle_output_path": f"{episode_path}/notebooklm_bundle/research_dossier.md",
        "memory_note_path": f"{episode_path}/memory_note.md",
        "memory_card_selection_path": memory_card_selection_path,
    }


def _promote_memory_job(root: Path, manifest: dict[str, Any], episode_path: str) -> dict[str, Any]:
    episode_id = str(manifest["episode_id"])
    candidate_card_paths = _candidate_card_paths(root)
    return {
        "job_id": promote_memory_job_id(episode_id),
        "kind": "promote_memory",
        "episode_id": episode_id,
        "title": str(manifest["title"]),
        "episode_type": str(manifest["episode_type"]),
        "paper_ids": _paper_ids(manifest),
        "episode_manifest_path": f"{episode_path}/manifest.json",
        "bundle_output_path": f"{episode_path}/notebooklm_bundle/research_dossier.md",
        "memory_note_path": f"{episode_path}/memory_note.md",
        "vocab_path": "data/memory/vocab.json",
        "cards_dir": "data/memory/cards",
        "candidate_card_paths": candidate_card_paths,
        "input_paths": [
            f"{episode_path}/manifest.json",
            f"{episode_path}/script.json",
            f"{episode_path}/notebooklm_bundle/research_dossier.md",
            f"{episode_path}/memory_note.md",
            "data/memory/vocab.json",
            *candidate_card_paths,
        ],
        "output_path": f"{episode_path}/memory_update.json",
    }


def _research_ideas_job(
    manifest: dict[str, Any],
    episode_path: str,
    review_paths: list[str],
) -> dict[str, Any]:
    paper_ids = _paper_ids(manifest)
    episode_id = str(manifest["episode_id"])
    return {
        "job_id": research_ideas_job_id(episode_id),
        "kind": "research_ideas",
        "episode_id": episode_id,
        "title": str(manifest["title"]),
        "episode_type": str(manifest["episode_type"]),
        "paper_ids": paper_ids,
        "review_paths": review_paths,
        "input_paths": [
            f"{episode_path}/manifest.json",
            f"{episode_path}/script.json",
            f"{episode_path}/notebooklm_bundle/research_dossier.md",
            *review_paths,
        ],
        "episode_manifest_path": f"{episode_path}/manifest.json",
        "source_output_path": f"{episode_path}/script.json",
        "bundle_output_path": f"{episode_path}/notebooklm_bundle/research_dossier.md",
        "output_path": f"{episode_path}/research_ideas.json",
        "research_ideas_markdown_path": f"{episode_path}/research_ideas.md",
    }


def write_episode_job_manifests(
    root: Path,
    episode_path: str,
    *,
    review_source: Literal["runtime", "episode_capsule"] = "runtime",
) -> EpisodeJobPlan:
    ensure_memory_scaffold(root)
    relative_episode_path = _relative_episode_path(root, episode_path)
    manifest = read_json(_manifest_path(root, episode_path))
    if not isinstance(manifest, dict):
        raise ValueError(f"Expected episode manifest object at {_manifest_path(root, episode_path)}")
    review_paths = _downstream_review_paths(manifest, relative_episode_path, review_source)
    paper_paths = _paper_paths(manifest)
    review_jobs = [_review_job(root, paper_id, paper_paths) for paper_id in _paper_ids(manifest)]
    memory_card_selection_job = _memory_card_selection_job(
        root,
        manifest,
        relative_episode_path,
        review_paths,
    )
    source_dossier_job = _source_dossier_job(root, manifest, relative_episode_path, review_paths)
    research_ideas_job = _research_ideas_job(manifest, relative_episode_path, review_paths)
    promote_memory_job = _promote_memory_job(root, manifest, relative_episode_path)

    upsert_jsonl_by_key(manifest_path_for_kind(root, "review"), review_jobs)
    upsert_jsonl_by_key(manifest_path_for_kind(root, "memory_card_selection"), [memory_card_selection_job])
    upsert_jsonl_by_key(manifest_path_for_kind(root, "source_dossier"), [source_dossier_job])
    upsert_jsonl_by_key(manifest_path_for_kind(root, "research_ideas"), [research_ideas_job])
    upsert_jsonl_by_key(manifest_path_for_kind(root, "promote_memory"), [promote_memory_job])

    return EpisodeJobPlan(
        review_job_ids=[str(job["job_id"]) for job in review_jobs],
        memory_card_selection_job_id=str(memory_card_selection_job["job_id"]),
        source_dossier_job_id=str(source_dossier_job["job_id"]),
        research_ideas_job_id=str(research_ideas_job["job_id"]),
        promote_memory_job_id=str(promote_memory_job["job_id"]),
    )
