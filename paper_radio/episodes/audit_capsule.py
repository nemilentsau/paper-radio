from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import job_contract
from paper_radio.agents.jobs import (
    memory_card_selection_job_id,
    promote_memory_job_id,
    research_ideas_job_id,
    review_job_id,
    source_dossier_job_id,
)
from paper_radio.core.identifiers import validate_artifact_paper_id
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.discovery.announcement_batches import resolve_announcement_batch
from paper_radio.records.papers import PaperRecord, paper_json_path
from paper_radio.validation.outputs import (
    OutputValidationError,
    validate_episode_selection_record,
    validate_review_record,
)

AUDIT_CAPSULE_SCHEMA_VERSION = 1
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_GIT_COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_UTC_TIMESTAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z")
_UNIVERSE_FIELDS = {
    "schema_version",
    "listing_date",
    "submitted_at_start",
    "submitted_at_end",
    "schedule_kind",
    "timezone",
    "preset",
    "queries",
    "deduplicated_count",
    "eligible_count",
    "papers",
    "candidate_id_rows_sha256",
}
_SNAPSHOT_REQUIRED_FIELDS = {
    "paper_id",
    "source",
    "source_id",
    "source_version_id",
    "title",
    "authors",
    "categories",
    "source_query_memberships",
    "submitted_at",
    "updated_at",
    "abstract_url",
    "pdf_url",
    "review_path",
}
_SNAPSHOT_OPTIONAL_FIELDS = {"pdf_sha256", "full_text_sha256", "review_status"}
_DOSSIER_REQUIRED_DOWNSTREAM_PATHS = (
    "manifest.json",
    "episode_angle.json",
    "notebooklm_bundle/research_dossier.md",
    "notebooklm_bundle/HANDOFF.md",
    "memory_note.md",
)
_FULL_ONLY_DOWNSTREAM_PATHS = ("research_ideas.json", "research_ideas.md")
_REQUIRED_DOWNSTREAM_PATHS = (*_DOSSIER_REQUIRED_DOWNSTREAM_PATHS, *_FULL_ONLY_DOWNSTREAM_PATHS)
_OPTIONAL_DOWNSTREAM_PATHS = (
    "script.json",
    "memory_card_selection.json",
    "memory_update.json",
)
_EPISODE_IDENTITY_JOB_KINDS = {
    "review",
    "episode_selection",
    "memory_card_selection",
    "source_dossier",
    "research_ideas",
    "promote_memory",
}
_OPERATIONAL_JOB_KINDS = {
    "candidate_shortlist",
    "applied_candidate_assessment",
    "applied_candidate_shortlist",
}
_OPERATIONAL_JOB_ID_PREFIXES = {
    "candidate_shortlist": "candidate-shortlist-",
    "applied_candidate_assessment": "applied-assessment-",
    "applied_candidate_shortlist": "applied-candidate-shortlist-",
}
_EPISODE_IDENTITY_FIELDS = {"episode_id", "paper_id", "paper_ids", "review_paths"}
_STRUCTURED_REFERENCE_PATHS = (
    "episode_angle.json",
    "research_ideas.json",
    "memory_update.json",
    "script.json",
)
_PAPER_REFERENCE_KEYS = {"paper_id", "paper_ids", "supporting_papers", "seed_papers"}


class AuditCapsuleError(ValueError):
    pass


@dataclass(frozen=True)
class AuditCapsulePaths:
    root: Path
    candidate_universe: Path
    reviewed_papers: Path
    reviews_dir: Path
    selection: Path
    run_receipt: Path


def _has_parent_reference(path: Path) -> bool:
    return ".." in path.parts


def _check_no_symlinks(project_root: Path, path: Path, label: str) -> None:
    if project_root.is_symlink():
        raise AuditCapsuleError(f"{label} has symlinked project root")
    try:
        relative = path.relative_to(project_root)
    except ValueError as error:
        raise AuditCapsuleError(f"{label} is outside project root") from error
    current = project_root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise AuditCapsuleError(f"{label} contains symlink component {display_path(current, project_root)}")
        if not current.exists():
            break


def _safe_project_path(project_root: Path, raw_path: Path | str, label: str) -> Path:
    root = Path(os.path.abspath(project_root))
    supplied = Path(raw_path)
    if _has_parent_reference(supplied):
        raise AuditCapsuleError(f"{label} must not contain '..'")
    resolved = resolve_project_path(root, supplied)
    lexical = Path(os.path.abspath(resolved))
    try:
        lexical.relative_to(root)
    except ValueError as error:
        raise AuditCapsuleError(f"{label} is outside project root") from error
    _check_no_symlinks(root, lexical, label)
    return lexical


def _safe_receipt_job_path(project_root: Path, raw_path: object, label: str) -> tuple[Path, str]:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise AuditCapsuleError(f"{label} must be a nonblank project-relative path")
    supplied = Path(raw_path)
    if supplied.is_absolute():
        raise AuditCapsuleError(f"{label} must be project-relative")
    resolved = _safe_project_path(project_root, supplied, label)
    normalized = resolved.relative_to(Path(os.path.abspath(project_root))).as_posix()
    if raw_path != normalized:
        raise AuditCapsuleError(f"{label} must use the normalized project-relative path {normalized!r}")
    return resolved, normalized


def _episode_directory(project_root: Path, episode_path: Path) -> Path:
    episode = _safe_project_path(project_root, episode_path, "episode_path")
    relative = episode.relative_to(Path(os.path.abspath(project_root)))
    if len(relative.parts) != 3 or relative.parts[0] != "episodes":
        raise AuditCapsuleError("episode_path must identify episodes/<listing-date>/<slug>")
    try:
        date.fromisoformat(relative.parts[1])
    except ValueError as error:
        raise AuditCapsuleError("episode_path listing date must use YYYY-MM-DD") from error
    if relative.parts[2] in {"", ".", ".."}:
        raise AuditCapsuleError("episode_path slug must be nonblank")
    return episode


def audit_capsule_paths(project_root: Path, episode_path: Path) -> AuditCapsulePaths:
    episode = _episode_directory(project_root, episode_path)
    root = _safe_project_path(project_root, episode / "audit", "audit capsule path")
    for path in (
        root / "candidate_universe.json",
        root / "reviewed_papers.json",
        root / "reviews",
        root / "episode_selection.json",
        root / "run_receipt.json",
    ):
        try:
            path.relative_to(episode)
        except ValueError as error:
            raise AuditCapsuleError("audit capsule path escapes episode directory") from error
        _safe_project_path(project_root, path, "audit capsule path")
    return AuditCapsulePaths(
        root=root,
        candidate_universe=root / "candidate_universe.json",
        reviewed_papers=root / "reviewed_papers.json",
        reviews_dir=root / "reviews",
        selection=root / "episode_selection.json",
        run_receipt=root / "run_receipt.json",
    )


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def _canonical_sha256(value: object) -> str:
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_regular_bytes(project_root: Path, path: Path, label: str) -> bytes:
    safe_path = _safe_project_path(project_root, path, label)
    flags = (
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    try:
        before = os.stat(safe_path, follow_symlinks=False)
        descriptor = os.open(safe_path, flags)
    except (FileNotFoundError, NotADirectoryError) as error:
        raise AuditCapsuleError(f"{label} is missing: {safe_path}") from error
    except OSError as error:
        raise AuditCapsuleError(f"{label} cannot be opened safely: {error}") from error
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode):
            raise AuditCapsuleError(f"{label} must be a regular file")
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise AuditCapsuleError(f"{label} changed identity before it was read")
        chunks: list[bytes] = []
        while chunk := os.read(descriptor, 1024 * 1024):
            chunks.append(chunk)
        after = os.stat(safe_path, follow_symlinks=False)
        if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) != (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
        ):
            raise AuditCapsuleError(f"{label} changed while it was read")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _safe_file_sha256(project_root: Path, path: Path, label: str) -> str:
    return hashlib.sha256(_read_regular_bytes(project_root, path, label)).hexdigest()


def _parse_json_bytes(contents: bytes, label: str) -> object:
    try:
        return json.loads(contents.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise AuditCapsuleError(f"{label} is not valid JSON: {error}") from error


def _read_json(path: Path, label: str) -> object:
    if not path.is_file():
        raise AuditCapsuleError(f"{label} is missing: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise AuditCapsuleError(f"{label} is not valid JSON: {error}") from error


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise AuditCapsuleError(f"{label} must be an object")
    return {str(key): item for key, item in value.items()}


def _candidate_universe_errors(universe: object, listing_date: str, project_root: Path) -> list[str]:
    if not isinstance(universe, Mapping):
        return ["candidate universe must be an object"]
    errors: list[str] = []
    missing = _UNIVERSE_FIELDS - set(universe)
    extra = set(universe) - _UNIVERSE_FIELDS
    if missing:
        errors.append(f"candidate universe is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"candidate universe has unexpected fields: {', '.join(sorted(extra))}")
    if universe.get("schema_version") != 1:
        errors.append("candidate universe schema_version must be 1")
    if universe.get("listing_date") != listing_date:
        errors.append(
            f"candidate universe listing_date {universe.get('listing_date')!r} does not match episode {listing_date!r}"
        )
    for field in ("submitted_at_start", "submitted_at_end"):
        value = universe.get(field)
        if not isinstance(value, str) or _UTC_TIMESTAMP_RE.fullmatch(value) is None:
            errors.append(f"candidate universe {field} must be a canonical UTC timestamp")
    start = universe.get("submitted_at_start")
    end = universe.get("submitted_at_end")
    if isinstance(start, str) and isinstance(end, str) and start > end:
        errors.append("candidate universe submitted_at_start must not exceed submitted_at_end")
    schedule_kind = universe.get("schedule_kind")
    if not isinstance(schedule_kind, str) or schedule_kind not in {"normal", "deferred"}:
        errors.append("candidate universe schedule_kind must be normal or deferred")
    if universe.get("timezone") != "America/New_York":
        errors.append("candidate universe timezone must be America/New_York")
    schedule_path = project_root / "config" / "arxiv_announcement_schedule.yaml"
    if not schedule_path.is_file():
        errors.append("candidate universe cannot be checked because announcement schedule is missing")
    else:
        try:
            expected_batch = resolve_announcement_batch(schedule_path, listing_date)
        except (OSError, ValueError) as error:
            errors.append(f"candidate universe announcement batch cannot be resolved: {error}")
        else:
            expected_metadata = {
                "submitted_at_start": expected_batch.submitted_at_start,
                "submitted_at_end": expected_batch.submitted_at_end,
                "schedule_kind": expected_batch.schedule_kind,
                "timezone": expected_batch.timezone,
            }
            for field, expected in expected_metadata.items():
                if universe.get(field) != expected:
                    errors.append(
                        f"candidate universe {field} {universe.get(field)!r} does not match announcement batch "
                        f"{expected!r}"
                    )
    preset = universe.get("preset")
    if not isinstance(preset, Mapping):
        errors.append("candidate universe preset must be an object")
    else:
        if set(preset) != {"name", "source", "config_sha256"}:
            errors.append("candidate universe preset fields are invalid")
        for field in ("name", "source"):
            if not isinstance(preset.get(field), str) or not str(preset.get(field)).strip():
                errors.append(f"candidate universe preset {field} must be nonblank")
        if not _is_sha256(preset.get("config_sha256")):
            errors.append("candidate universe preset config_sha256 is malformed")
    queries = universe.get("queries")
    query_names: list[str] = []
    if not isinstance(queries, list) or not queries:
        errors.append("candidate universe queries must be a nonempty list")
    else:
        for index, query in enumerate(queries):
            if not isinstance(query, Mapping):
                errors.append(f"candidate universe queries[{index}] must be an object")
                continue
            name = query.get("name")
            if not isinstance(name, str) or not name.strip():
                errors.append(f"candidate universe queries[{index}].name must be nonblank")
            else:
                if name in query_names:
                    errors.append(f"candidate universe repeats query name {name!r}")
                query_names.append(name)
            if not _is_sha256(query.get("query_text_sha256")):
                errors.append(f"candidate universe queries[{index}].query_text_sha256 is malformed")
            raw_count = query.get("raw_count")
            if isinstance(raw_count, bool) or not isinstance(raw_count, int) or raw_count < 0:
                errors.append(f"candidate universe queries[{index}].raw_count must be nonnegative")
    papers = universe.get("papers")
    paper_ids: list[str] = []
    eligible = 0
    if not isinstance(papers, list):
        errors.append("candidate universe papers must be a list")
        papers = []
    for index, row in enumerate(papers):
        if not isinstance(row, Mapping):
            errors.append(f"candidate universe papers[{index}] must be an object")
            continue
        if set(row) != {"paper_id", "query_memberships", "exclusion_reason"}:
            errors.append(f"candidate universe papers[{index}] fields are invalid")
        paper_id = row.get("paper_id")
        try:
            paper_id = validate_artifact_paper_id(paper_id)
        except ValueError as error:
            errors.append(f"candidate universe papers[{index}] has invalid paper_id: {error}")
            continue
        paper_ids.append(paper_id)
        memberships = row.get("query_memberships")
        if not isinstance(memberships, list) or not memberships:
            errors.append(f"candidate universe papers[{index}].query_memberships must be nonempty")
        elif any(not isinstance(item, str) or item not in query_names for item in memberships) or len(
            set(memberships)
        ) != len(memberships):
            errors.append(f"candidate universe papers[{index}].query_memberships are invalid")
        reason = row.get("exclusion_reason")
        if reason is None:
            eligible += 1
        elif not isinstance(reason, str) or not reason.strip():
            errors.append(f"candidate universe papers[{index}].exclusion_reason must be null or nonblank")
    if paper_ids != sorted(paper_ids) or len(set(paper_ids)) != len(paper_ids):
        errors.append("candidate universe paper IDs must be unique and sorted")
    if universe.get("deduplicated_count") != len(papers):
        errors.append("candidate universe deduplicated_count does not match papers")
    if universe.get("eligible_count") != eligible:
        errors.append("candidate universe eligible_count does not match papers")
    expected_rows_digest = _canonical_sha256(papers)
    if universe.get("candidate_id_rows_sha256") != expected_rows_digest:
        errors.append("candidate universe candidate_id_rows_sha256 does not match papers")
    return errors


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and _SHA256_RE.fullmatch(value) is not None


def _universe_memberships(universe: Mapping[str, Any]) -> dict[str, list[str]]:
    memberships: dict[str, list[str]] = {}
    papers = universe.get("papers", [])
    if isinstance(papers, list):
        for row in papers:
            if isinstance(row, Mapping) and isinstance(row.get("paper_id"), str):
                raw = row.get("query_memberships")
                if isinstance(raw, list) and all(isinstance(item, str) for item in raw):
                    memberships[str(row["paper_id"])] = list(raw)
    return memberships


def _source_digest(project_root: Path, value: str | None, label: str) -> str | None:
    if not value:
        return None
    path = _safe_project_path(project_root, value, label)
    if not path.exists():
        return None
    return hashlib.sha256(_read_regular_bytes(project_root, path, label)).hexdigest()


def _reviewed_snapshot(
    project_root: Path,
    paper_id: str,
    memberships: Sequence[str],
) -> dict[str, object]:
    path = _safe_project_path(
        project_root, paper_json_path(Path(os.path.abspath(project_root)), paper_id), "paper record"
    )
    label = f"paper record for {paper_id}"
    raw = _mapping(
        _parse_json_bytes(_read_regular_bytes(project_root, path, label), label),
        label,
    )
    try:
        paper = PaperRecord.from_dict(dict(raw))
    except (KeyError, TypeError, ValueError) as error:
        raise AuditCapsuleError(f"paper record for {paper_id} is invalid: {error}") from error
    if paper.paper_id != paper_id:
        raise AuditCapsuleError(f"paper record for {paper_id} has paper_id {paper.paper_id!r}, expected {paper_id!r}")
    pdf_digest = _source_digest(project_root, paper.local_pdf_path, f"PDF source for {paper_id}")
    full_text_digest = _source_digest(project_root, paper.full_text_path, f"full-text source for {paper_id}")
    version_digest = pdf_digest or full_text_digest
    source_version_id = (
        paper.source_id
        if re.search(r"v\d+$", paper.source_id)
        else f"{paper.source_id}@sha256:{version_digest}"
        if version_digest is not None
        else f"{paper.source_id}@version-unavailable"
    )
    snapshot: dict[str, object] = {
        "paper_id": paper.paper_id,
        "source": paper.source,
        "source_id": paper.source_id,
        "source_version_id": source_version_id,
        "title": paper.title,
        "authors": list(paper.authors),
        "categories": list(paper.categories),
        "source_query_memberships": list(memberships),
        "submitted_at": paper.published_at,
        "updated_at": paper.updated_at,
        "abstract_url": paper.abs_url,
        "pdf_url": paper.pdf_url,
        "review_path": f"reviews/{paper_id}.json",
    }
    if pdf_digest is not None:
        snapshot["pdf_sha256"] = pdf_digest
    if full_text_digest is not None:
        snapshot["full_text_sha256"] = full_text_digest
    return snapshot


def _selection_errors(
    project_root: Path,
    reviewed_ids: list[str],
    selection: object,
) -> list[str]:
    if not isinstance(selection, Mapping):
        return ["episode selection must be an object"]
    errors: list[str] = []
    review_paths_raw = selection.get("review_paths")
    review_paths = list(review_paths_raw) if isinstance(review_paths_raw, list) else []
    expected_ids_from_paths: list[str] = []
    if not isinstance(review_paths_raw, list) or any(not isinstance(path, str) for path in review_paths):
        errors.append("episode selection review_paths must be a list of strings")
    else:
        for index, raw_path in enumerate(review_paths):
            try:
                path = _safe_project_path(project_root, str(raw_path), f"selection review_paths[{index}]")
            except AuditCapsuleError as error:
                errors.append(str(error))
                continue
            if path.suffix != ".json":
                errors.append(f"episode selection review_paths[{index}] must end in .json")
                continue
            expected_ids_from_paths.append(path.stem)
            if index < len(reviewed_ids):
                expected_path = project_root / "data" / "reviews" / f"{reviewed_ids[index]}.json"
            else:
                expected_path = None
            if expected_path is not None and path != expected_path:
                errors.append(
                    f"episode selection review_paths[{index}] must identify the validated runtime review "
                    f"data/reviews/{reviewed_ids[index]}.json"
                )
        if expected_ids_from_paths != reviewed_ids:
            errors.append("episode selection review_paths must preserve reviewed paper order")
    citations = selection.get("citations")
    if isinstance(citations, list):
        for index, citation in enumerate(citations):
            if not isinstance(citation, str):
                continue
            try:
                _safe_project_path(project_root, citation, f"selection citations[{index}]")
            except AuditCapsuleError as error:
                errors.append(str(error))
    max_selected = selection.get("max_selected")
    job: dict[str, object] = {
        "episode_id": selection.get("episode_id"),
        "title": selection.get("title"),
        "episode_type": selection.get("episode_type"),
        "paper_ids": reviewed_ids,
        "review_paths": review_paths,
        "max_selected": max_selected,
    }
    try:
        validate_episode_selection_record(job, selection)
    except (KeyError, TypeError, ValueError, OutputValidationError) as error:
        errors.append(str(error))
    return errors


def _validated_review_bytes(project_root: Path, paper_id: str) -> bytes:
    review_path = _safe_project_path(
        project_root,
        Path("data") / "reviews" / f"{paper_id}.json",
        f"review source for {paper_id}",
    )
    label = f"review source for {paper_id}"
    review_bytes = _read_regular_bytes(project_root, review_path, label)
    review = _mapping(_parse_json_bytes(review_bytes, label), label)
    try:
        validate_review_record(review, paper_id, display_path(review_path, Path(os.path.abspath(project_root))))
    except OutputValidationError as error:
        raise AuditCapsuleError(str(error)) from error
    return review_bytes


def _existing_stage_is_identical(paths: AuditCapsulePaths, expected: Mapping[Path, bytes]) -> bool:
    if not paths.root.is_dir():
        return False
    actual = {path for path in paths.root.rglob("*") if path.is_file()}
    if actual != set(expected):
        return False
    for path in expected:
        _check_no_symlinks(paths.root.parents[3], path, f"existing audit capsule file {path.name}")
    return all(path.read_bytes() == contents for path, contents in expected.items())


def _write_staged_tree(paths: AuditCapsulePaths, expected: Mapping[Path, bytes]) -> None:
    paths.root.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(dir=paths.root.parent, prefix=".audit-capsule-"))
    try:
        for destination, contents in expected.items():
            relative = destination.relative_to(paths.root)
            staged = temporary / relative
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(contents)
        os.replace(temporary, paths.root)
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def stage_audit_capsule_evidence(
    project_root: Path,
    episode_path: Path,
    candidate_universe_path: Path,
    reviewed_paper_ids: list[str],
    selection_path: Path,
) -> AuditCapsulePaths:
    paths = audit_capsule_paths(project_root, episode_path)
    project = Path(os.path.abspath(project_root))
    candidate_path = _safe_project_path(project, candidate_universe_path, "candidate universe source")
    source_selection_path = _safe_project_path(project, selection_path, "episode selection source")
    if not reviewed_paper_ids:
        raise AuditCapsuleError("reviewed_paper_ids must not be empty")
    reviewed_ids: list[str] = []
    for raw_paper_id in reviewed_paper_ids:
        try:
            paper_id = validate_artifact_paper_id(raw_paper_id)
        except ValueError as error:
            raise AuditCapsuleError(str(error)) from error
        if paper_id in reviewed_ids:
            raise AuditCapsuleError(f"duplicate reviewed paper ID: {paper_id}")
        reviewed_ids.append(paper_id)

    universe_bytes = _read_regular_bytes(project, candidate_path, "candidate universe source")
    universe = _parse_json_bytes(universe_bytes, "candidate universe source")
    listing_date = paths.root.parent.parent.name
    universe_errors = _candidate_universe_errors(universe, listing_date, project)
    if universe_errors:
        raise AuditCapsuleError("Invalid candidate universe:\n- " + "\n- ".join(universe_errors))
    universe_mapping = _mapping(universe, "candidate universe")
    memberships = _universe_memberships(universe_mapping)
    absent = [paper_id for paper_id in reviewed_ids if paper_id not in memberships]
    if absent:
        raise AuditCapsuleError(f"reviewed papers absent from candidate universe: {', '.join(absent)}")

    selection_bytes = _read_regular_bytes(project, source_selection_path, "episode selection source")
    selection = _parse_json_bytes(selection_bytes, "episode selection source")
    selection_errors = _selection_errors(project, reviewed_ids, selection)
    if selection_errors:
        raise AuditCapsuleError("Invalid episode selection:\n- " + "\n- ".join(selection_errors))

    snapshots: list[dict[str, object]] = []
    review_contents: dict[str, bytes] = {}
    for paper_id in reviewed_ids:
        snapshots.append(_reviewed_snapshot(project, paper_id, memberships[paper_id]))
        review_contents[paper_id] = _validated_review_bytes(project, paper_id)

    expected: dict[Path, bytes] = {
        paths.candidate_universe: universe_bytes,
        paths.reviewed_papers: _json_bytes(snapshots),
        paths.selection: _json_bytes(selection),
        **{paths.reviews_dir / f"{paper_id}.json": contents for paper_id, contents in review_contents.items()},
    }
    if paths.root.exists():
        if _existing_stage_is_identical(paths, expected):
            return paths
        raise AuditCapsuleError("audit capsule contains pre-existing partial or conflicting output")
    try:
        _write_staged_tree(paths, expected)
    except FileExistsError as error:
        raise AuditCapsuleError("audit capsule was created concurrently") from error
    return paths


def _profile_downstream_paths(completion_profile: str) -> tuple[str, ...]:
    return _DOSSIER_REQUIRED_DOWNSTREAM_PATHS if completion_profile == "dossier_only" else _REQUIRED_DOWNSTREAM_PATHS


def _required_path_errors(
    paths: AuditCapsulePaths,
    episode: Path,
    completion_profile: str | None = None,
) -> list[str]:
    downstream_paths = (
        _DOSSIER_REQUIRED_DOWNSTREAM_PATHS
        if completion_profile is None
        else _profile_downstream_paths(completion_profile)
    )
    required = (
        paths.candidate_universe,
        paths.reviewed_papers,
        paths.reviews_dir,
        paths.selection,
        paths.run_receipt,
        *(episode / relative for relative in downstream_paths),
    )
    errors: list[str] = []
    for path in required:
        try:
            _check_no_symlinks(episode.parents[2], path, path.relative_to(episode).as_posix())
        except AuditCapsuleError as error:
            errors.append(str(error))
            continue
        expected_directory = path == paths.reviews_dir
        exists = path.is_dir() if expected_directory else path.is_file()
        if not exists:
            label = path.relative_to(episode).as_posix()
            errors.append(f"{label} is missing")
    return errors


def _review_snapshot_errors(paths: AuditCapsulePaths, snapshots: object) -> tuple[list[str], list[str]]:
    if not isinstance(snapshots, list) or not snapshots:
        return ["reviewed_papers.json must be a nonempty list"], []
    errors: list[str] = []
    reviewed_ids: list[str] = []
    for index, snapshot in enumerate(snapshots):
        label = f"reviewed_papers[{index}]"
        if not isinstance(snapshot, Mapping):
            errors.append(f"{label} must be an object")
            continue
        missing = _SNAPSHOT_REQUIRED_FIELDS - set(snapshot)
        extra = set(snapshot) - _SNAPSHOT_REQUIRED_FIELDS - _SNAPSHOT_OPTIONAL_FIELDS
        if missing:
            errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
        if extra:
            errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")
        try:
            paper_id = validate_artifact_paper_id(snapshot.get("paper_id"))
        except ValueError as error:
            errors.append(f"{label} has invalid paper_id: {error}")
            continue
        if paper_id in reviewed_ids:
            errors.append(f"reviewed_papers repeats paper_id {paper_id!r}")
        reviewed_ids.append(paper_id)
        expected_review_path = f"reviews/{paper_id}.json"
        if snapshot.get("review_path") != expected_review_path:
            errors.append(f"{label} review_path must be {expected_review_path!r}")
        for field in ("pdf_sha256", "full_text_sha256"):
            if field in snapshot and not _is_sha256(snapshot.get(field)):
                errors.append(f"{label} {field} is malformed")
        if "review_status" in snapshot:
            review_status = snapshot.get("review_status")
            if not isinstance(review_status, str) or review_status not in {"executed", "reused"}:
                errors.append(f"{label} review_status must be executed or reused")
        for field in (
            "source",
            "source_id",
            "source_version_id",
            "title",
            "submitted_at",
            "updated_at",
            "abstract_url",
            "pdf_url",
        ):
            if not isinstance(snapshot.get(field), str) or not str(snapshot.get(field)).strip():
                errors.append(f"{label} {field} must be nonblank")
        for field in ("authors", "categories", "source_query_memberships"):
            value = snapshot.get(field)
            if not isinstance(value, list) or not value or any(not isinstance(item, str) or not item for item in value):
                errors.append(f"{label} {field} must be a nonempty string list")
        review_file = paths.reviews_dir / f"{paper_id}.json"
        try:
            _check_no_symlinks(paths.root.parents[3], review_file, f"audit review for {paper_id}")
        except AuditCapsuleError as error:
            errors.append(str(error))
            continue
        if not review_file.is_file():
            errors.append(f"audit review for {paper_id} is missing")
            continue
        try:
            review = json.loads(review_file.read_text(encoding="utf-8"))
            if not isinstance(review, Mapping):
                errors.append(f"audit review for {paper_id} must be an object")
            else:
                validate_review_record(review, paper_id, f"audit review for {paper_id}")
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            errors.append(f"audit review for {paper_id} is not valid JSON: {error}")
        except (KeyError, TypeError, ValueError, OutputValidationError) as error:
            errors.append(str(error))
    extra_reviews = sorted(path.name for path in paths.reviews_dir.glob("*.json") if path.stem not in set(reviewed_ids))
    if extra_reviews:
        errors.append(f"audit reviews directory has unaccounted files: {', '.join(extra_reviews)}")
    return errors, reviewed_ids


def _manifest_errors(
    episode: Path, selection: object, reviewed_ids: list[str]
) -> tuple[list[str], Mapping[str, Any] | None]:
    manifest_path = episode / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
        return [f"manifest.json is not readable valid JSON: {error}"], None
    if not isinstance(manifest, Mapping):
        return ["manifest.json must be an object"], None
    errors: list[str] = []
    selected_ids: list[str] = []
    if isinstance(selection, Mapping) and isinstance(selection.get("selected_papers"), list):
        for row in selection["selected_papers"]:
            if isinstance(row, Mapping) and isinstance(row.get("paper_id"), str):
                selected_ids.append(str(row["paper_id"]))
    raw_manifest_ids = manifest.get("paper_ids")
    manifest_ids = list(raw_manifest_ids) if isinstance(raw_manifest_ids, list) else []
    if manifest_ids != selected_ids:
        errors.append("manifest paper_ids must exactly equal selection selected IDs in order")
    if any(not isinstance(item, str) or item not in reviewed_ids for item in manifest_ids):
        errors.append("manifest paper_ids reference papers outside reviewed set")
    if isinstance(selection, Mapping):
        for field in ("episode_id", "episode_type", "title"):
            if selection.get(field) != manifest.get(field):
                errors.append(f"selection {field} must match manifest {field}")
    if not isinstance(manifest.get("episode_id"), str) or not str(manifest.get("episode_id")).strip():
        errors.append("manifest episode_id must be nonblank")
    if not isinstance(manifest.get("episode_type"), str) or not str(manifest.get("episode_type")).strip():
        errors.append("manifest episode_type must be nonblank")
    if not isinstance(manifest.get("title"), str) or not str(manifest.get("title")).strip():
        errors.append("manifest title must be nonblank")
    return errors, {str(key): value for key, value in manifest.items()}


def _collect_paper_references(value: object, key: str | None = None) -> set[str]:
    references: set[str] = set()
    if key in _PAPER_REFERENCE_KEYS:
        if isinstance(value, str):
            references.add(value)
        elif isinstance(value, list):
            references.update(str(item) for item in value if isinstance(item, str))
    if isinstance(value, Mapping):
        for child_key, child in value.items():
            references.update(_collect_paper_references(child, str(child_key)))
    elif isinstance(value, list):
        for child in value:
            references.update(_collect_paper_references(child, key))
    return references


def _optional_path_errors(project_root: Path, episode: Path) -> list[str]:
    errors: list[str] = []
    for relative in _OPTIONAL_DOWNSTREAM_PATHS:
        path = episode / relative
        try:
            _check_no_symlinks(project_root, path, relative)
        except AuditCapsuleError as error:
            errors.append(str(error))
            continue
        if path.exists() and not path.is_file():
            errors.append(f"{relative} must be a regular file")
    return errors


def _downstream_reference_errors(project_root: Path, episode: Path, reviewed_ids: list[str]) -> list[str]:
    errors: list[str] = []
    allowed = set(reviewed_ids)
    for relative in _STRUCTURED_REFERENCE_PATHS:
        path = episode / relative
        try:
            _check_no_symlinks(project_root, path, relative)
        except AuditCapsuleError as error:
            errors.append(str(error))
            continue
        if not path.exists():
            continue
        if not path.is_file():
            errors.append(f"{relative} must be a regular file")
            continue
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            errors.append(f"{relative} is not valid JSON: {error}")
            continue
        unknown = sorted(_collect_paper_references(value) - allowed)
        if unknown:
            errors.append(f"{relative} references papers outside reviewed set: {', '.join(unknown)}")
    return errors


def _artifact_paths(
    paths: AuditCapsulePaths,
    episode: Path,
    completion_profile: str,
) -> dict[str, Path]:
    artifacts: dict[str, Path] = {}
    for path in (
        paths.candidate_universe,
        paths.reviewed_papers,
        paths.selection,
        *sorted(paths.reviews_dir.glob("*.json")),
        *(episode / relative for relative in _profile_downstream_paths(completion_profile)),
    ):
        label = path.relative_to(episode).as_posix()
        _check_no_symlinks(episode.parents[2], path, label)
        if path.is_file():
            artifacts[label] = path
    return dict(sorted(artifacts.items()))


def _receipt_errors(
    paths: AuditCapsulePaths,
    episode: Path,
    manifest: Mapping[str, Any] | None,
    reviewed_ids: list[str],
    receipt: object,
) -> list[str]:
    if not isinstance(receipt, Mapping):
        return ["run_receipt.json must be an object"]
    errors: list[str] = []
    required = {
        "schema_version",
        "completion_profile",
        "episode_id",
        "episode_type",
        "listing_date",
        "executed_at",
        "source_git",
        "agent",
        "jobs",
        "usage",
        "usage_log_sha256",
        "usage_log_path",
        "usage_log_policy",
        "artifact_sha256",
        "validation_status",
    }
    missing = required - set(receipt)
    extra = set(receipt) - required
    if missing:
        errors.append(f"run receipt is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"run receipt has unexpected fields: {', '.join(sorted(extra))}")
    if receipt.get("schema_version") != AUDIT_CAPSULE_SCHEMA_VERSION:
        errors.append("run receipt schema_version must be 1")
    completion_profile = receipt.get("completion_profile")
    if not isinstance(completion_profile, str) or completion_profile not in {"full", "dossier_only"}:
        errors.append("run receipt completion_profile must be full or dossier_only")
        completion_profile = "full"
    if receipt.get("listing_date") != episode.parent.name:
        errors.append("run receipt listing_date does not match episode path")
    if manifest is not None:
        for field in ("episode_id", "episode_type"):
            if receipt.get(field) != manifest.get(field):
                errors.append(f"run receipt {field} does not match manifest")
    if (
        not isinstance(receipt.get("executed_at"), str)
        or _UTC_TIMESTAMP_RE.fullmatch(str(receipt.get("executed_at"))) is None
    ):
        errors.append("run receipt executed_at must be a canonical UTC timestamp")
    source_git = receipt.get("source_git")
    if not isinstance(source_git, Mapping):
        errors.append("run receipt source_git must be an object")
    else:
        if set(source_git) != {"commit", "dirty"}:
            errors.append("run receipt source_git fields are invalid")
        if (
            not isinstance(source_git.get("commit"), str)
            or _GIT_COMMIT_RE.fullmatch(str(source_git.get("commit"))) is None
        ):
            errors.append("run receipt source_git commit is malformed")
        if not isinstance(source_git.get("dirty"), bool):
            errors.append("run receipt source_git dirty must be boolean")
    if receipt.get("validation_status") != "valid":
        errors.append("run receipt validation_status must be valid")
    receipt_agent = receipt.get("agent")
    if not isinstance(receipt_agent, str) or not receipt_agent.strip():
        errors.append("run receipt agent must be nonblank")
    if not _is_sha256(receipt.get("usage_log_sha256")):
        errors.append("run receipt usage_log_sha256 is malformed")
    usage_log_path = receipt.get("usage_log_path")
    if not isinstance(usage_log_path, str) or not usage_log_path:
        errors.append("run receipt usage_log_path must be nonblank")
    elif receipt.get("usage_log_policy") != "transient":
        errors.append("run receipt usage_log_policy must be transient")
    else:
        try:
            resolved_usage_log = _safe_project_path(episode.parents[2], usage_log_path, "run receipt usage_log_path")
        except AuditCapsuleError as error:
            errors.append(str(error))
        else:
            if not _is_known_transient_path(usage_log_path):
                errors.append("run receipt usage_log_path must identify transient runtime state")
            if resolved_usage_log.exists():
                try:
                    actual_usage_digest = hashlib.sha256(
                        _read_regular_bytes(episode.parents[2], resolved_usage_log, "run receipt usage log")
                    ).hexdigest()
                except (AuditCapsuleError, OSError) as error:
                    errors.append(f"run receipt usage log {usage_log_path!r} is invalid: {error}")
                else:
                    if actual_usage_digest != receipt.get("usage_log_sha256"):
                        errors.append("run receipt usage log digest mismatch")
    artifact_digests = receipt.get("artifact_sha256")
    try:
        expected_paths = _artifact_paths(paths, episode, str(completion_profile))
    except AuditCapsuleError as error:
        errors.append(str(error))
        expected_paths = {}
    if not isinstance(artifact_digests, Mapping):
        errors.append("run receipt artifact_sha256 must be an object")
    else:
        if "audit/run_receipt.json" in artifact_digests:
            errors.append("run receipt must not digest itself")
        if set(artifact_digests) != set(expected_paths):
            errors.append("run receipt artifact_sha256 keys do not match durable artifacts")
        for key, digest in artifact_digests.items():
            artifact_key = Path(str(key))
            if artifact_key.is_absolute() or _has_parent_reference(artifact_key):
                errors.append(f"run receipt artifact key {key!r} is unsafe")
            if not _is_sha256(digest):
                errors.append(f"run receipt artifact {key} has malformed SHA256")
                continue
            path = expected_paths.get(str(key))
            if path is not None:
                try:
                    actual_digest = _safe_file_sha256(
                        episode.parents[2],
                        path,
                        f"run receipt artifact {key}",
                    )
                except (AuditCapsuleError, OSError) as error:
                    errors.append(f"run receipt artifact {key} cannot be read: {error}")
                else:
                    if actual_digest != digest:
                        errors.append(f"run receipt artifact digest mismatch for {key}")
    jobs = receipt.get("jobs")
    job_ids: set[str] = set()
    receipt_jobs: list[Mapping[str, Any]] = []
    manifest_cache: dict[Path, tuple[list[dict[str, Any]], str]] = {}
    required_identities: dict[str, dict[str, object]] = {}
    if manifest is not None:
        try:
            required_identities = _required_job_identities(manifest, reviewed_ids, str(completion_profile))
        except (AuditCapsuleError, KeyError, TypeError, ValueError) as error:
            errors.append(f"run receipt job identity contract is invalid: {error}")
    if not isinstance(jobs, list) or not jobs:
        errors.append("run receipt jobs must be a nonempty list")
    else:
        for index, job in enumerate(jobs):
            if not isinstance(job, Mapping):
                errors.append(f"run receipt jobs[{index}] must be an object")
                continue
            for field in (
                "job_id",
                "kind",
                "stage",
                "agent",
                "model",
                "status",
                "prompt_contract",
                "output_schema_sha256",
                "manifest_path",
                "manifest_sha256",
                "output_path",
                "identity_scope",
            ):
                if not isinstance(job.get(field), str) or not str(job.get(field)).strip():
                    errors.append(f"run receipt jobs[{index}].{field} must be nonblank")
            job_id = job.get("job_id")
            if isinstance(job_id, str):
                if job_id in job_ids:
                    errors.append(f"run receipt has duplicate job_id {job_id!r}")
                job_ids.add(job_id)
            receipt_jobs.append(job)
            status = job.get("status")
            if not isinstance(status, str) or status not in {"executed", "reused"}:
                errors.append(f"run receipt jobs[{index}].status is invalid")
            if isinstance(receipt_agent, str) and job.get("agent") != receipt_agent:
                errors.append(f"run receipt jobs[{index}].agent does not match receipt agent")
            kind = job.get("kind")
            if (
                completion_profile == "dossier_only"
                and isinstance(kind, str)
                and kind in {"research_ideas", "promote_memory"}
            ):
                errors.append(
                    f"run receipt dossier_only profile forbids post-dossier job kind {kind!r}"
                )
            try:
                contract = job_contract(kind)
            except ValueError:
                errors.append(f"run receipt jobs[{index}].kind is unsupported")
                contract = None
            else:
                if job.get("prompt_contract") != contract.prompt_contract:
                    errors.append(f"run receipt jobs[{index}].prompt_contract is inconsistent")
                if job.get("output_schema_sha256") != _canonical_sha256(contract.schema):
                    errors.append(f"run receipt jobs[{index}].output_schema_sha256 is inconsistent")
            job_expected_identity: dict[str, object] | None = None
            if manifest is not None and isinstance(job_id, str) and isinstance(kind, str):
                try:
                    job_expected_identity = _job_identity_for_kind(manifest, reviewed_ids, kind, job_id)
                except (AuditCapsuleError, KeyError, TypeError, ValueError) as error:
                    errors.append(f"run receipt jobs[{index}] identity is invalid: {error}")
                else:
                    expected_scope = "episode" if job_expected_identity is not None else "operational"
                    if job.get("identity_scope") != expected_scope:
                        errors.append(
                            f"run receipt jobs[{index}] identity_scope must be {expected_scope!r}"
                        )
                    if job_expected_identity is not None:
                        for field, value in job_expected_identity.items():
                            if job.get(field) != value:
                                errors.append(
                                    f"run receipt jobs[{index}] identity {field} must be {value!r}"
                                )
                    else:
                        errors.extend(
                            _operational_identity_errors(
                                job,
                                f"run receipt jobs[{index}]",
                                manifest_row=False,
                            )
                        )
            if not _is_sha256(job.get("output_schema_sha256")):
                errors.append(f"run receipt jobs[{index}].output_schema_sha256 is malformed")
            project_root = episode.parents[2]
            resolved_manifest: Path | None = None
            normalized_manifest: str | None = None
            try:
                resolved_manifest, normalized_manifest = _safe_receipt_job_path(
                    project_root,
                    job.get("manifest_path"),
                    f"run receipt jobs[{index}].manifest_path",
                )
            except AuditCapsuleError as error:
                errors.append(str(error))
            if contract is not None and normalized_manifest is not None:
                expected_manifest = contract.manifest_path(project_root).relative_to(project_root).as_posix()
                if normalized_manifest != expected_manifest:
                    errors.append(
                        f"run receipt jobs[{index}].manifest_path does not match job kind {kind!r}"
                    )
            manifest_digest = job.get("manifest_sha256")
            manifest_jobs: list[dict[str, Any]] | None = None
            if not _is_sha256(manifest_digest):
                errors.append(f"run receipt jobs[{index}].manifest_sha256 is malformed")
            elif resolved_manifest is not None and resolved_manifest.exists():
                try:
                    manifest_jobs, actual_manifest_digest = _load_validated_job_manifest(
                        project_root,
                        resolved_manifest,
                        manifest_cache,
                    )
                except (AuditCapsuleError, OSError) as error:
                    errors.append(str(error))
                else:
                    if actual_manifest_digest != manifest_digest:
                        errors.append(f"run receipt jobs[{index}].manifest_sha256 digest mismatch")
            normalized_output: str | None = None
            try:
                _, normalized_output = _safe_receipt_job_path(
                    project_root,
                    job.get("output_path"),
                    f"run receipt jobs[{index}].output_path",
                )
            except AuditCapsuleError as error:
                errors.append(str(error))
            if manifest_jobs is not None and resolved_manifest is not None and isinstance(job_id, str):
                try:
                    manifest_job = _manifest_job_for_id(resolved_manifest, manifest_jobs, job_id)
                    manifest_output = _safe_project_path(
                        project_root,
                        str(manifest_job.get("output_path", "")),
                        f"run receipt jobs[{index}] manifest primary output_path",
                    ).relative_to(project_root).as_posix()
                except AuditCapsuleError as error:
                    errors.append(str(error))
                else:
                    if job_expected_identity is not None:
                        errors.extend(
                            f"run receipt jobs[{index}] manifest {error}"
                            for error in _manifest_job_identity_errors(
                                manifest_job,
                                job_id,
                                job_expected_identity,
                            )
                        )
                    else:
                        errors.extend(
                            _operational_identity_errors(
                                manifest_job,
                                f"run receipt jobs[{index}] manifest job",
                                manifest_row=True,
                            )
                        )
                    if manifest_job.get("kind") != kind:
                        errors.append(f"run receipt jobs[{index}].kind does not match manifest job")
                    if normalized_output is not None and manifest_output != normalized_output:
                        errors.append(
                            f"run receipt jobs[{index}].output_path does not match manifest primary output_path"
                        )
                    for field in ("stage", "episode_id", "paper_id", "paper_ids", "review_paths"):
                        if field in job and field in manifest_job and job[field] != manifest_job[field]:
                            errors.append(f"run receipt jobs[{index}].{field} does not match manifest job")
            elapsed = job.get("elapsed_seconds")
            if isinstance(elapsed, bool) or not isinstance(elapsed, int | float) or elapsed < 0:
                errors.append(f"run receipt jobs[{index}].elapsed_seconds is invalid")
            job_usage = job.get("usage")
            if not isinstance(job_usage, Mapping) or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in job_usage.values()
            ):
                errors.append(f"run receipt jobs[{index}].usage is invalid")
            for digest_field in ("input_sha256", "output_sha256"):
                digest_map = job.get(digest_field)
                if not isinstance(digest_map, Mapping) or not digest_map:
                    errors.append(f"run receipt jobs[{index}].{digest_field} must be a nonempty object")
                    continue
                non_durable_field = (
                    "non_durable_input_paths" if digest_field == "input_sha256" else "non_durable_output_paths"
                )
                raw_non_durable = job.get(non_durable_field)
                if not isinstance(raw_non_durable, list) or any(
                    not isinstance(value, str) for value in raw_non_durable
                ):
                    errors.append(f"run receipt jobs[{index}].{non_durable_field} must be a string list")
                    non_durable: set[str] = set()
                else:
                    non_durable = set(raw_non_durable)
                    if len(non_durable) != len(raw_non_durable) or not non_durable <= set(digest_map):
                        errors.append(f"run receipt jobs[{index}].{non_durable_field} is inconsistent")
                    if any(not _is_known_transient_path(path) for path in non_durable):
                        errors.append(f"run receipt jobs[{index}].{non_durable_field} contains a durable path")
                for key, digest in digest_map.items():
                    digest_path = Path(str(key))
                    if digest_path.is_absolute() or _has_parent_reference(digest_path):
                        errors.append(f"run receipt jobs[{index}].{digest_field} has unsafe path {key!r}")
                        continue
                    if not _is_sha256(digest):
                        errors.append(f"run receipt jobs[{index}].{digest_field} has malformed SHA256 for {key}")
                        continue
                    try:
                        available_path = _safe_project_path(
                            episode.parents[2],
                            str(key),
                            f"run receipt jobs[{index}].{digest_field}[{key}]",
                        )
                    except (AuditCapsuleError, OSError) as error:
                        errors.append(str(error))
                        continue
                    if available_path.exists():
                        try:
                            actual_digest = _safe_file_sha256(
                                episode.parents[2],
                                available_path,
                                f"run receipt jobs[{index}].{digest_field}[{key}]",
                            )
                        except (AuditCapsuleError, OSError) as error:
                            errors.append(str(error))
                        else:
                            if actual_digest != digest:
                                prefix = (
                                    "run receipt review output"
                                    if job.get("kind") == "review" and digest_field == "output_sha256"
                                    else f"run receipt jobs[{index}].{digest_field}"
                                )
                                errors.append(f"{prefix} digest mismatch for {key}")
                    elif str(key) not in non_durable:
                        errors.append(
                            f"run receipt jobs[{index}].{digest_field} required durable path is missing: {key}"
                        )
                    if isinstance(artifact_digests, Mapping) and key in artifact_digests:
                        if artifact_digests[key] != digest:
                            errors.append(
                                f"run receipt jobs[{index}].{digest_field} disagrees with artifact_sha256 for {key}"
                            )
            output_digests = job.get("output_sha256")
            if normalized_output is not None and (
                not isinstance(output_digests, Mapping)
                or not _is_sha256(output_digests.get(normalized_output))
            ):
                errors.append(
                    f"run receipt jobs[{index}].output_path is not bound to its output_sha256 digest"
                )
            if job.get("kind") == "review" and isinstance(job_id, str):
                paper_id = job_id.removeprefix("review-")
                expected_runtime = f"data/reviews/{paper_id}.json"
                expected_durable = f"audit/reviews/{paper_id}.json"
                link = job.get("review_output_link")
                if not isinstance(link, Mapping):
                    errors.append(f"run receipt review output {job_id!r} is missing durable digest linkage")
                else:
                    output_digests = job.get("output_sha256")
                    runtime_digest = (
                        output_digests.get(expected_runtime) if isinstance(output_digests, Mapping) else None
                    )
                    durable_digest = (
                        artifact_digests.get(expected_durable) if isinstance(artifact_digests, Mapping) else None
                    )
                    if link.get("runtime_path") != expected_runtime:
                        errors.append(f"run receipt review output {job_id!r} has invalid runtime_path")
                    if link.get("durable_path") != expected_durable:
                        errors.append(f"run receipt review output {job_id!r} has invalid durable_path")
                    if (
                        not _is_sha256(link.get("sha256"))
                        or link.get("sha256") != runtime_digest
                        or link.get("sha256") != durable_digest
                    ):
                        errors.append(f"run receipt review output {job_id!r} digest linkage is inconsistent")
            elif job.get("kind") == "episode_selection" and isinstance(job_id, str):
                expected_runtime = normalized_output
                expected_durable = paths.selection.relative_to(episode).as_posix()
                link = job.get("selection_output_link")
                if not isinstance(link, Mapping):
                    errors.append(f"run receipt selection output {job_id!r} is missing durable linkage")
                else:
                    if link.get("runtime_path") != expected_runtime:
                        errors.append(f"run receipt selection output {job_id!r} has invalid runtime_path")
                    if link.get("durable_path") != expected_durable:
                        errors.append(f"run receipt selection output {job_id!r} has invalid durable_path")
                    linked_digest = link.get("canonical_sha256")
                    try:
                        durable_selection = _parse_json_bytes(
                            _read_regular_bytes(
                                episode.parents[2],
                                paths.selection,
                                "durable audit selection",
                            ),
                            "durable audit selection",
                        )
                    except (AuditCapsuleError, OSError) as error:
                        errors.append(
                            f"run receipt selection output {job_id!r} cannot read durable selection: {error}"
                        )
                    else:
                        if (
                            not _is_sha256(linked_digest)
                            or linked_digest != _canonical_sha256(durable_selection)
                        ):
                            errors.append(
                                f"run receipt selection output {job_id!r} canonical linkage is inconsistent"
                            )
                    if isinstance(expected_runtime, str):
                        try:
                            runtime_selection_path = _safe_project_path(
                                episode.parents[2],
                                expected_runtime,
                                f"run receipt selection output {job_id!r}",
                            )
                            if runtime_selection_path.exists():
                                runtime_selection = _parse_json_bytes(
                                    _read_regular_bytes(
                                        episode.parents[2],
                                        runtime_selection_path,
                                        f"run receipt selection output {job_id!r}",
                                    ),
                                    f"run receipt selection output {job_id!r}",
                                )
                                if linked_digest != _canonical_sha256(runtime_selection):
                                    errors.append(
                                        f"run receipt selection output {job_id!r} canonical linkage is inconsistent"
                                    )
                        except (AuditCapsuleError, OSError) as error:
                            errors.append(
                                f"run receipt selection output {job_id!r} cannot read runtime selection: {error}"
                            )
    if manifest is not None:
        required_jobs = {
            job_id: str(identity["kind"]) for job_id, identity in required_identities.items()
        }
        missing_jobs = sorted(set(required_jobs) - job_ids)
        if missing_jobs:
            errors.append(f"run receipt is missing required job provenance: {', '.join(missing_jobs)}")
        for index, job in enumerate(receipt_jobs):
            job_id = job.get("job_id")
            if isinstance(job_id, str) and job_id in required_identities:
                expected_identity = required_identities[job_id]
                for field, value in expected_identity.items():
                    if job.get(field) != value:
                        if field == "kind":
                            errors.append(
                                f"run receipt jobs[{index}] {job_id!r} has kind {job.get(field)!r}; "
                                f"expected kind {value!r}"
                            )
                        else:
                            errors.append(
                                f"run receipt jobs[{index}] identity {field} must be {value!r}"
                            )
    usage = receipt.get("usage")
    if not isinstance(usage, Mapping):
        errors.append("run receipt usage must be an object")
    else:
        if set(usage) != {"run_id", "call_count", "token_usage_totals", "elapsed_seconds_total"}:
            errors.append("run receipt usage fields are invalid")
        if not isinstance(usage.get("run_id"), str) or not str(usage.get("run_id")).strip():
            errors.append("run receipt usage run_id must be nonblank")
        call_count = usage.get("call_count")
        if isinstance(call_count, bool) or not isinstance(call_count, int) or call_count < 1:
            errors.append("run receipt usage call_count is invalid")
        token_totals = usage.get("token_usage_totals")
        if not isinstance(token_totals, Mapping) or any(
            isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in token_totals.values()
        ):
            errors.append("run receipt usage token_usage_totals is invalid")
        elapsed_total = usage.get("elapsed_seconds_total")
        if isinstance(elapsed_total, bool) or not isinstance(elapsed_total, int | float) or elapsed_total < 0:
            errors.append("run receipt usage elapsed_seconds_total is invalid")
        calculated_tokens: dict[str, int] = {}
        calculated_elapsed = 0.0
        for job in receipt_jobs:
            job_usage = job.get("usage")
            if isinstance(job_usage, Mapping):
                for key, value in job_usage.items():
                    if isinstance(value, int) and not isinstance(value, bool):
                        calculated_tokens[str(key)] = calculated_tokens.get(str(key), 0) + value
            job_elapsed = job.get("elapsed_seconds")
            if isinstance(job_elapsed, int | float) and not isinstance(job_elapsed, bool):
                calculated_elapsed += float(job_elapsed)
        if usage.get("call_count") != len(receipt_jobs):
            errors.append("run receipt usage call_count does not match jobs")
        if usage.get("token_usage_totals") != calculated_tokens:
            errors.append("run receipt usage token_usage_totals do not match jobs")
        if not isinstance(elapsed_total, bool) and isinstance(elapsed_total, int | float):
            if abs(float(elapsed_total) - calculated_elapsed) > 1e-9:
                errors.append("run receipt usage elapsed_seconds_total does not match jobs")
    return errors


def validate_audit_capsule(project_root: Path, episode_path: Path) -> list[str]:
    try:
        paths = audit_capsule_paths(project_root, episode_path)
    except AuditCapsuleError as error:
        return [str(error)]
    episode = paths.root.parent
    errors = _required_path_errors(paths, episode)
    if errors:
        return errors
    universe: object
    snapshots: object
    selection: object
    receipt: object
    values: list[object] = []
    for path, label in (
        (paths.candidate_universe, "candidate universe"),
        (paths.reviewed_papers, "reviewed papers"),
        (paths.selection, "episode selection"),
        (paths.run_receipt, "run receipt"),
    ):
        try:
            values.append(_read_json(path, label))
        except AuditCapsuleError as error:
            errors.append(str(error))
            values.append(None)
    universe, snapshots, selection, receipt = values
    raw_completion_profile = receipt.get("completion_profile") if isinstance(receipt, Mapping) else None
    completion_profile = (
        raw_completion_profile
        if isinstance(raw_completion_profile, str) and raw_completion_profile in {"full", "dossier_only"}
        else "full"
    )
    profile_path_errors = _required_path_errors(paths, episode, completion_profile)
    if profile_path_errors:
        return profile_path_errors
    errors.extend(_candidate_universe_errors(universe, episode.parent.name, Path(os.path.abspath(project_root))))
    snapshot_errors, reviewed_ids = _review_snapshot_errors(paths, snapshots)
    errors.extend(snapshot_errors)
    if isinstance(universe, Mapping):
        universe_memberships = _universe_memberships({str(key): value for key, value in universe.items()})
        universe_ids = set(universe_memberships)
        absent = [paper_id for paper_id in reviewed_ids if paper_id not in universe_ids]
        if absent:
            errors.append(f"reviewed papers absent from candidate universe: {', '.join(absent)}")
        if isinstance(snapshots, list):
            for index, snapshot in enumerate(snapshots):
                if not isinstance(snapshot, Mapping):
                    continue
                paper_id = snapshot.get("paper_id")
                if isinstance(paper_id, str) and paper_id in universe_memberships:
                    if snapshot.get("source_query_memberships") != universe_memberships[paper_id]:
                        errors.append(
                            f"reviewed_papers[{index}] source_query_memberships do not match candidate universe"
                        )
    errors.extend(_selection_errors(Path(os.path.abspath(project_root)), reviewed_ids, selection))
    manifest_errors, manifest = _manifest_errors(episode, selection, reviewed_ids)
    errors.extend(manifest_errors)
    project = Path(os.path.abspath(project_root))
    errors.extend(_optional_path_errors(project, episode))
    errors.extend(_downstream_reference_errors(project, episode, reviewed_ids))
    if isinstance(receipt, Mapping) and isinstance(receipt.get("jobs"), list) and isinstance(snapshots, list):
        review_status_by_id = {
            str(job.get("job_id", "")).removeprefix("review-"): job.get("status")
            for job in receipt["jobs"]
            if isinstance(job, Mapping) and job.get("kind") == "review"
        }
        for index, snapshot in enumerate(snapshots):
            if not isinstance(snapshot, Mapping) or not isinstance(snapshot.get("paper_id"), str):
                continue
            paper_id = str(snapshot["paper_id"])
            if snapshot.get("review_status") != review_status_by_id.get(paper_id):
                errors.append(f"reviewed_papers[{index}] review_status does not match run receipt")
    errors.extend(_receipt_errors(paths, episode, manifest, reviewed_ids, receipt))
    return errors


def _load_usage_records(
    project_root: Path,
    usage_log_path: Path,
    agent: str,
) -> tuple[list[dict[str, Any]], str]:
    path = _safe_project_path(project_root, usage_log_path, "usage log path")
    contents = _read_regular_bytes(project_root, path, "usage log")
    records: list[dict[str, Any]] = []
    seen_job_ids: set[str] = set()
    try:
        lines = contents.decode("utf-8").splitlines()
    except UnicodeDecodeError as error:
        raise AuditCapsuleError(f"usage log is not UTF-8: {error}") from error
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as error:
            raise AuditCapsuleError(f"usage log line {line_number} is malformed JSON: {error}") from error
        if not isinstance(value, Mapping):
            raise AuditCapsuleError(f"usage log line {line_number} must be an object")
        record = {str(key): item for key, item in value.items()}
        for field in ("run_id", "job_id", "kind", "stage", "agent", "status"):
            if not isinstance(record.get(field), str) or not str(record.get(field)).strip():
                raise AuditCapsuleError(f"usage log line {line_number} has missing provenance field {field}")
        if record["agent"] != agent:
            raise AuditCapsuleError(f"usage log line {line_number} agent does not match {agent!r}")
        model = record.get("model")
        if not isinstance(model, str) or not model.strip():
            raise AuditCapsuleError(f"usage log line {line_number} has no actual model provenance for {agent!r}")
        if record["status"] not in {"executed", "reused"}:
            raise AuditCapsuleError(f"usage log line {line_number} has unsuccessful status {record['status']!r}")
        elapsed = record.get("elapsed_seconds")
        if isinstance(elapsed, bool) or not isinstance(elapsed, int | float) or elapsed < 0:
            raise AuditCapsuleError(f"usage log line {line_number} has invalid elapsed_seconds")
        usage = record.get("usage")
        if not isinstance(usage, Mapping) or any(
            isinstance(counter, bool) or not isinstance(counter, int) or counter < 0 for counter in usage.values()
        ):
            raise AuditCapsuleError(f"usage log line {line_number} has invalid usage counters")
        job_id = str(record["job_id"])
        if job_id in seen_job_ids:
            raise AuditCapsuleError(f"usage log has duplicate job_id {job_id!r}")
        seen_job_ids.add(job_id)
        records.append(record)
    if not records:
        raise AuditCapsuleError("usage log contains no job records")
    return records, hashlib.sha256(contents).hexdigest()


def _usage_totals(records: Sequence[Mapping[str, Any]]) -> tuple[dict[str, int], float, int, int]:
    totals: dict[str, int] = {}
    elapsed = 0.0
    executed = 0
    reused = 0
    for record in records:
        elapsed += float(record["elapsed_seconds"])
        if record["status"] == "reused":
            reused += 1
        else:
            executed += 1
        for key, value in record["usage"].items():
            totals[str(key)] = totals.get(str(key), 0) + int(value)
    return totals, elapsed, executed, reused


def _validate_usage_summary(
    project_root: Path,
    summary: Mapping[str, object],
    usage_path: Path,
    records: list[dict[str, Any]],
) -> tuple[dict[str, int], float]:
    totals, elapsed, executed, reused = _usage_totals(records)
    comparisons: dict[str, object] = {
        "call_count": len(records),
        "executed_call_count": executed,
        "reused_call_count": reused,
        "failed_call_count": 0,
        "token_usage_totals": totals,
    }
    for field, actual in comparisons.items():
        if summary.get(field) != actual:
            raise AuditCapsuleError(f"usage summary {field} is inconsistent with usage JSONL")
    summary_elapsed = summary.get("elapsed_seconds_total")
    if (
        isinstance(summary_elapsed, bool)
        or not isinstance(summary_elapsed, int | float)
        or abs(float(summary_elapsed) - elapsed) > 1e-9
    ):
        raise AuditCapsuleError("usage summary elapsed_seconds_total is inconsistent with usage JSONL")
    run_ids = {str(record["run_id"]) for record in records}
    if len(run_ids) != 1 or summary.get("run_id") not in run_ids:
        raise AuditCapsuleError("usage summary run_id is inconsistent with usage JSONL")
    stored_path = summary.get("usage_log_path")
    if not isinstance(stored_path, str):
        raise AuditCapsuleError("usage summary usage_log_path is inconsistent with usage JSONL")
    stored_usage_path = _safe_project_path(project_root, stored_path, "usage summary usage_log_path")
    if stored_usage_path != usage_path:
        raise AuditCapsuleError("usage summary usage_log_path is inconsistent with usage JSONL")
    return totals, elapsed


def _required_job_kinds(
    manifest: Mapping[str, Any],
    reviewed_ids: list[str],
    completion_profile: str,
) -> dict[str, str]:
    episode_id = str(manifest["episode_id"])
    required_rows = [
        *((review_job_id(paper_id), "review") for paper_id in reviewed_ids),
        (f"{episode_id}-selection", "episode_selection"),
        (memory_card_selection_job_id(episode_id), "memory_card_selection"),
        (str(manifest.get("script_job_id") or source_dossier_job_id(episode_id)), "source_dossier"),
    ]
    if completion_profile == "full":
        required_rows.extend(
            [
                (research_ideas_job_id(episode_id), "research_ideas"),
                (promote_memory_job_id(episode_id), "promote_memory"),
            ]
        )
    required: dict[str, str] = {}
    for job_id, kind in required_rows:
        previous = required.get(job_id)
        if previous is not None and previous != kind:
            raise AuditCapsuleError(
                f"required job_id {job_id!r} is assigned conflicting kinds {previous!r} and {kind!r}"
            )
        required[job_id] = kind
    return required


def _required_job_identities(
    manifest: Mapping[str, Any],
    reviewed_ids: list[str],
    completion_profile: str,
) -> dict[str, dict[str, object]]:
    identities: dict[str, dict[str, object]] = {}
    for job_id, kind in _required_job_kinds(manifest, reviewed_ids, completion_profile).items():
        identity = _job_identity_for_kind(manifest, reviewed_ids, kind, job_id)
        if identity is None:
            raise AuditCapsuleError(f"required job {job_id!r} cannot use operational kind {kind!r}")
        identities[job_id] = identity
    return identities


def _job_identity_for_kind(
    manifest: Mapping[str, Any],
    reviewed_ids: list[str],
    kind: str,
    job_id: str,
) -> dict[str, object] | None:
    if kind in _OPERATIONAL_JOB_KINDS:
        prefix = _OPERATIONAL_JOB_ID_PREFIXES[kind]
        if not job_id.startswith(prefix) or job_id == prefix:
            raise AuditCapsuleError(f"{kind} operational job_id must start with {prefix!r}")
        return None
    if kind not in _EPISODE_IDENTITY_JOB_KINDS:
        raise AuditCapsuleError(f"job {job_id!r} has no audit identity contract for kind {kind!r}")
    episode_id = str(manifest["episode_id"])
    raw_selected_ids = manifest.get("paper_ids")
    selected_ids = [str(paper_id) for paper_id in raw_selected_ids] if isinstance(raw_selected_ids, list) else []
    reviewed_paths = [f"data/reviews/{paper_id}.json" for paper_id in reviewed_ids]
    selected_review_paths = [f"data/reviews/{paper_id}.json" for paper_id in selected_ids]
    if kind == "review":
        if not job_id.startswith("review-"):
            raise AuditCapsuleError(f"review job {job_id!r} identity must encode a reviewed paper ID")
        paper_id = job_id.removeprefix("review-")
        if paper_id not in reviewed_ids:
            raise AuditCapsuleError(f"review job {job_id!r} identity references an unreviewed paper")
        return {"kind": kind, "paper_id": paper_id}
    if kind == "episode_selection":
        return {
            "kind": kind,
            "episode_id": episode_id,
            "paper_ids": list(reviewed_ids),
            "review_paths": reviewed_paths,
        }
    identity: dict[str, object] = {
        "kind": kind,
        "episode_id": episode_id,
        "paper_ids": selected_ids,
    }
    if kind in {"memory_card_selection", "source_dossier", "research_ideas"}:
        identity["review_paths"] = selected_review_paths
    return identity


def _operational_identity_errors(
    row: Mapping[str, Any],
    label: str,
    *,
    manifest_row: bool,
) -> list[str]:
    forbidden = set(_EPISODE_IDENTITY_FIELDS)
    if manifest_row:
        forbidden.add("identity_scope")
    present = sorted(forbidden & set(row))
    if not present:
        return []
    return [f"{label} operational identity fields are forbidden: {', '.join(present)}"]


def _manifest_job_identity_errors(
    job: Mapping[str, Any],
    job_id: str,
    expected: Mapping[str, object],
) -> list[str]:
    errors: list[str] = []
    for field, value in expected.items():
        if job.get(field) != value:
            errors.append(f"job {job_id!r} identity {field} must be {value!r}")
    kind = expected.get("kind")
    if kind == "review":
        paper_id = str(expected["paper_id"])
        if job_id != review_job_id(paper_id):
            errors.append(f"review job {job_id!r} identity does not encode paper_id {paper_id!r}")
        if job.get("output_path") != f"data/reviews/{paper_id}.json":
            errors.append(f"review job {job_id!r} identity output must link paper_id {paper_id!r}")
    elif kind == "episode_selection" and job.get("input_paths") != expected.get("review_paths"):
        errors.append(f"job {job_id!r} identity input_paths must equal ordered review_paths")
    return errors


def _digest_declared_paths(project_root: Path, values: Sequence[object], label: str) -> dict[str, str]:
    digests: dict[str, str] = {}
    for index, value in enumerate(values):
        if not isinstance(value, str) or not value:
            raise AuditCapsuleError(f"{label}[{index}] must be a nonblank path")
        path = _safe_project_path(project_root, value, f"{label}[{index}]")
        if not path.is_file():
            raise AuditCapsuleError(f"{label}[{index}] is missing or not a file: {path}")
        digests[path.relative_to(project_root).as_posix()] = _file_sha256(path)
    return dict(sorted(digests.items()))


def _is_known_transient_path(value: str) -> bool:
    path = Path(value)
    parts = path.parts
    if len(parts) >= 2 and parts[:2] in {
        ("agent_jobs", "manifests"),
        ("data", "candidates"),
        ("data", "papers"),
        ("data", "reviews"),
        ("data", "triage"),
    }:
        return True
    if parts and parts[0] == "logs":
        return True
    return (
        len(parts) >= 4
        and parts[0] == "episodes"
        and path.name
        in {
            "script.json",
            "episode_selection.json",
            "memory_card_selection.json",
            "memory_update.json",
        }
    )


def _load_validated_job_manifest(
    project_root: Path,
    manifest_path: Path,
    manifest_cache: dict[Path, tuple[list[dict[str, Any]], str]],
) -> tuple[list[dict[str, Any]], str]:
    cached = manifest_cache.get(manifest_path)
    if cached is not None:
        return cached
    try:
        contents = _read_regular_bytes(project_root, manifest_path, "job manifest provenance")
        text = contents.decode("utf-8")
    except (AuditCapsuleError, OSError, UnicodeDecodeError) as error:
        raise AuditCapsuleError(f"cannot read job manifest provenance {manifest_path}: {error}") from error
    jobs: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as error:
            raise AuditCapsuleError(
                f"job manifest provenance {manifest_path} line {line_number} is malformed JSON: {error}"
            ) from error
        if not isinstance(value, Mapping):
            raise AuditCapsuleError(
                f"job manifest provenance {manifest_path} line {line_number} must be an object"
            )
        jobs.append({str(key): item for key, item in value.items()})
    seen_manifest_ids: set[str] = set()
    for index, row in enumerate(jobs):
        manifest_job_id = row.get("job_id")
        if not isinstance(manifest_job_id, str) or not manifest_job_id.strip():
            raise AuditCapsuleError(f"job manifest provenance {manifest_path} row {index} has a blank job_id")
        if manifest_job_id in seen_manifest_ids:
            raise AuditCapsuleError(
                f"job manifest provenance {manifest_path} has duplicate job_id {manifest_job_id!r}"
            )
        seen_manifest_ids.add(manifest_job_id)
    result = (jobs, hashlib.sha256(contents).hexdigest())
    manifest_cache[manifest_path] = result
    return result


def _manifest_job_for_id(
    manifest_path: Path,
    jobs: Sequence[Mapping[str, Any]],
    job_id: str,
) -> Mapping[str, Any]:
    matches = [row for row in jobs if row.get("job_id") == job_id]
    if not matches:
        raise AuditCapsuleError(f"job manifest provenance {manifest_path} is missing job_id {job_id!r}")
    if len(matches) != 1:
        raise AuditCapsuleError(f"job manifest provenance {manifest_path} has duplicate job_id {job_id!r}")
    return matches[0]


def _job_io_digests(
    project_root: Path,
    record: Mapping[str, Any],
    durable_artifact_keys: set[str],
    manifest_cache: dict[Path, tuple[list[dict[str, Any]], str]],
) -> tuple[Mapping[str, Any], str, dict[str, str], dict[str, str], list[str], list[str]]:
    manifest_value = record.get("manifest_path")
    if not isinstance(manifest_value, str) or not manifest_value:
        raise AuditCapsuleError(f"usage job {record.get('job_id')!r} is missing manifest_path")
    manifest_path = _safe_project_path(project_root, manifest_value, "usage job manifest_path")
    jobs, manifest_sha256 = _load_validated_job_manifest(project_root, manifest_path, manifest_cache)
    job_id = str(record["job_id"])
    job = _manifest_job_for_id(manifest_path, jobs, job_id)
    if record.get("kind") != job.get("kind"):
        raise AuditCapsuleError(
            f"usage job {job_id!r} kind {record.get('kind')!r} does not match manifest {job.get('kind')!r}"
        )
    manifest_output = _safe_project_path(project_root, str(job.get("output_path", "")), "manifest output_path")
    usage_output = _safe_project_path(project_root, str(record.get("output_path", "")), "usage output_path")
    if manifest_output != usage_output:
        raise AuditCapsuleError(f"usage job {job_id!r} output_path does not match manifest output_path")
    for field in ("episode_id", "paper_id", "stage"):
        if field in record and field in job and record[field] != job[field]:
            raise AuditCapsuleError(f"usage job {job_id!r} {field} does not match manifest")
    raw_inputs = job.get("input_paths")
    if not isinstance(raw_inputs, list) or not raw_inputs:
        raise AuditCapsuleError(f"job {job_id!r} has no declared input_paths provenance")
    output_values: list[object] = [job.get("output_path") or record.get("output_path")]
    for field in ("bundle_output_path", "memory_note_path", "research_ideas_markdown_path"):
        value = job.get(field)
        if value:
            output_values.append(value)
    if job.get("kind") == "source_dossier":
        bundle_path = _safe_project_path(project_root, str(job["bundle_output_path"]), "bundle_output_path")
        output_values.extend(
            [
                str(bundle_path.parent / "HANDOFF.md"),
                str(
                    _safe_project_path(project_root, str(job["output_path"]), "output_path").parent
                    / "episode_angle.json"
                ),
            ]
        )
    input_sha256 = _digest_declared_paths(project_root, raw_inputs, f"job {job_id} input_paths")
    output_sha256 = _digest_declared_paths(project_root, output_values, f"job {job_id} output_paths")
    return (
        job,
        manifest_sha256,
        input_sha256,
        output_sha256,
        sorted(path for path in input_sha256 if path not in durable_artifact_keys and _is_known_transient_path(path)),
        sorted(path for path in output_sha256 if path not in durable_artifact_keys and _is_known_transient_path(path)),
    )


def _validate_required_job_records(
    records: list[dict[str, Any]],
    required_jobs: Mapping[str, str],
) -> None:
    seen = {str(record["job_id"]) for record in records}
    missing = sorted(set(required_jobs) - seen)
    if missing:
        raise AuditCapsuleError(f"usage log is missing required job provenance: {', '.join(missing)}")
    for record in records:
        job_id = str(record["job_id"])
        expected_kind = required_jobs.get(job_id)
        if expected_kind is not None and record.get("kind") != expected_kind:
            raise AuditCapsuleError(
                f"required job {job_id!r} has kind {record.get('kind')!r}; expected kind {expected_kind!r}"
            )


def _job_receipts(
    project_root: Path,
    records: list[dict[str, Any]],
    episode_manifest: Mapping[str, Any],
    reviewed_ids: list[str],
    required_identities: Mapping[str, Mapping[str, object]],
    durable_artifact_keys: set[str],
) -> list[dict[str, object]]:
    required_jobs = {job_id: str(identity["kind"]) for job_id, identity in required_identities.items()}
    _validate_required_job_records(records, required_jobs)
    receipts: list[dict[str, object]] = []
    manifest_cache: dict[Path, tuple[list[dict[str, Any]], str]] = {}
    for record in records:
        (
            job,
            manifest_sha256,
            input_sha256,
            output_sha256,
            non_durable_inputs,
            non_durable_outputs,
        ) = _job_io_digests(
            project_root, record, durable_artifact_keys, manifest_cache
        )
        job_id = str(record["job_id"])
        expected_identity = _job_identity_for_kind(
            episode_manifest,
            reviewed_ids,
            str(job.get("kind", "")),
            job_id,
        )
        if expected_identity is None:
            operational_errors = _operational_identity_errors(
                job,
                f"job {job_id!r}",
                manifest_row=True,
            )
            if operational_errors:
                raise AuditCapsuleError("invalid operational audit identity:\n- " + "\n- ".join(operational_errors))
        else:
            identity_errors = _manifest_job_identity_errors(job, job_id, expected_identity)
            if identity_errors:
                raise AuditCapsuleError("invalid audit job identity:\n- " + "\n- ".join(identity_errors))
        manifest_kind = str(job["kind"])
        contract = job_contract(manifest_kind)
        manifest_path = _safe_project_path(project_root, str(record["manifest_path"]), "manifest_path")
        expected_manifest_path = contract.manifest_path(project_root)
        if manifest_path != expected_manifest_path:
            raise AuditCapsuleError(
                f"usage job {record['job_id']!r} manifest_path does not match kind {manifest_kind!r} contract"
            )
        receipt_job: dict[str, object] = {
            "job_id": job_id,
            "kind": manifest_kind,
            "stage": str(record["stage"]),
            "agent": str(record["agent"]),
            "model": str(record["model"]),
            "status": str(record["status"]),
            "prompt_contract": contract.prompt_contract,
            "output_schema_sha256": _canonical_sha256(contract.schema),
            "manifest_path": manifest_path.relative_to(project_root).as_posix(),
            "manifest_sha256": manifest_sha256,
            "output_path": _safe_project_path(project_root, str(job["output_path"]), "output_path")
            .relative_to(project_root)
            .as_posix(),
            "elapsed_seconds": float(record["elapsed_seconds"]),
            "usage": dict(record["usage"]),
            "input_sha256": input_sha256,
            "output_sha256": output_sha256,
            "non_durable_input_paths": non_durable_inputs,
            "non_durable_output_paths": non_durable_outputs,
        }
        receipt_job["identity_scope"] = "episode" if expected_identity is not None else "operational"
        if expected_identity is not None:
            for field in ("episode_id", "paper_id", "paper_ids", "review_paths"):
                if field in expected_identity:
                    receipt_job[field] = expected_identity[field]
        receipts.append(receipt_job)
    return receipts


def _run_git_provenance(project_root: Path, *arguments: str) -> str:
    git_environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        return subprocess.run(
            ["git", *arguments],
            cwd=project_root,
            check=True,
            capture_output=True,
            text=True,
            env=git_environment,
            timeout=10,
        ).stdout.strip()
    except subprocess.TimeoutExpired as error:
        command = " ".join(arguments)
        raise AuditCapsuleError(f"source git provenance timed out for {command}") from error
    except subprocess.CalledProcessError as error:
        command = " ".join(arguments)
        detail = (error.stderr or "").strip()
        suffix = f": {detail}" if detail else ""
        raise AuditCapsuleError(f"source git provenance failed for {command}{suffix}") from error
    except OSError as error:
        raise AuditCapsuleError(f"source git provenance is unavailable: {error}") from error


def _receipt_source_git(project_root: Path) -> dict[str, object]:
    commit = _run_git_provenance(project_root, "rev-parse", "HEAD")
    dirty = bool(_run_git_provenance(project_root, "status", "--porcelain"))
    if not isinstance(commit, str) or _GIT_COMMIT_RE.fullmatch(commit) is None:
        raise AuditCapsuleError("source_git_commit provenance is malformed")
    if not isinstance(dirty, bool):
        raise AuditCapsuleError("source_git_dirty provenance is malformed")
    return {"commit": commit, "dirty": dirty}


def _receipt_executed_at(records: Sequence[Mapping[str, Any]]) -> str:
    timestamps: list[datetime] = []
    for index, record in enumerate(records):
        value = record.get("timestamp")
        if not isinstance(value, str):
            raise AuditCapsuleError(f"usage log record {index} is missing timestamp provenance")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise AuditCapsuleError(f"usage log record {index} has malformed timestamp provenance") from error
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise AuditCapsuleError(f"usage log record {index} timestamp lacks UTC offset")
        timestamps.append(parsed.astimezone(UTC))
    return max(timestamps).isoformat().replace("+00:00", "Z")


def _build_run_receipt(
    project_root: Path,
    paths: AuditCapsulePaths,
    episode: Path,
    manifest: Mapping[str, Any],
    reviewed_ids: list[str],
    usage_summary: Mapping[str, object],
    usage_path: Path,
    usage_log_sha256: str,
    records: list[dict[str, Any]],
    agent: str,
    completion_profile: str,
    reviewed_papers_bytes: bytes,
) -> dict[str, object]:
    totals, elapsed = _validate_usage_summary(project_root, usage_summary, usage_path, records)
    executed_at = _receipt_executed_at(records)
    artifacts = _artifact_paths(paths, episode, completion_profile)
    reviewed_papers_key = paths.reviewed_papers.relative_to(episode).as_posix()
    artifact_sha256 = {
        key: (
            hashlib.sha256(reviewed_papers_bytes).hexdigest()
            if key == reviewed_papers_key
            else _file_sha256(path)
        )
        for key, path in artifacts.items()
    }
    job_receipts = _job_receipts(
        project_root,
        records,
        manifest,
        reviewed_ids,
        _required_job_identities(manifest, reviewed_ids, completion_profile),
        set(artifacts),
    )
    for job in job_receipts:
        if job["kind"] == "episode_selection":
            runtime_path = str(job["output_path"])
            durable_path = paths.selection.relative_to(episode).as_posix()
            runtime_selection = _parse_json_bytes(
                _read_regular_bytes(
                    project_root,
                    project_root / runtime_path,
                    "selection output",
                ),
                "selection output",
            )
            durable_selection = _parse_json_bytes(
                _read_regular_bytes(
                    project_root,
                    paths.selection,
                    "durable audit selection",
                ),
                "durable audit selection",
            )
            runtime_digest = _canonical_sha256(runtime_selection)
            durable_digest = _canonical_sha256(durable_selection)
            if runtime_digest != durable_digest:
                raise AuditCapsuleError("selection output does not match durable audit selection")
            job["selection_output_link"] = {
                "runtime_path": runtime_path,
                "durable_path": durable_path,
                "canonical_sha256": runtime_digest,
            }
            continue
        if job["kind"] != "review":
            continue
        paper_id = str(job["job_id"]).removeprefix("review-")
        runtime_path = f"data/reviews/{paper_id}.json"
        durable_path = f"audit/reviews/{paper_id}.json"
        output_digests = job["output_sha256"]
        if not isinstance(output_digests, Mapping):
            raise AuditCapsuleError(f"review output {paper_id!r} has no output digest mapping")
        runtime_digest = output_digests.get(runtime_path)
        durable_digest = artifact_sha256.get(durable_path)
        if not _is_sha256(runtime_digest) or runtime_digest != durable_digest:
            raise AuditCapsuleError(f"review output {paper_id!r} does not match durable audit review")
        job["review_output_link"] = {
            "runtime_path": runtime_path,
            "durable_path": durable_path,
            "sha256": runtime_digest,
        }
    relative_usage_path = usage_path.relative_to(project_root).as_posix()
    return {
        "schema_version": AUDIT_CAPSULE_SCHEMA_VERSION,
        "completion_profile": completion_profile,
        "episode_id": str(manifest["episode_id"]),
        "episode_type": str(manifest["episode_type"]),
        "listing_date": episode.parent.name,
        "executed_at": executed_at,
        "source_git": _receipt_source_git(project_root),
        "agent": agent,
        "jobs": job_receipts,
        "usage": {
            "run_id": str(usage_summary["run_id"]),
            "call_count": len(records),
            "token_usage_totals": totals,
            "elapsed_seconds_total": elapsed,
        },
        "usage_log_sha256": usage_log_sha256,
        "usage_log_path": relative_usage_path,
        "usage_log_policy": "transient",
        "artifact_sha256": artifact_sha256,
        "validation_status": "valid",
    }


def _stage_audit_output(path: Path, contents: bytes) -> Path:
    descriptor, raw_temporary = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    os.close(descriptor)
    temporary = Path(raw_temporary)
    try:
        temporary.write_bytes(contents)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return temporary


def _restore_audit_output(path: Path, previous: bytes | None) -> None:
    if previous is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(previous)


def _commit_audit_outputs(
    paths: AuditCapsulePaths,
    reviewed_papers_bytes: bytes,
    run_receipt_bytes: bytes,
    validation: Callable[[], list[str]],
) -> None:
    previous_snapshot = paths.reviewed_papers.read_bytes() if paths.reviewed_papers.is_file() else None
    previous_receipt = paths.run_receipt.read_bytes() if paths.run_receipt.is_file() else None
    if previous_snapshot == reviewed_papers_bytes and previous_receipt == run_receipt_bytes:
        errors = validation()
        if errors:
            raise AuditCapsuleError("Audit capsule validation failed:\n- " + "\n- ".join(errors))
        return
    temporaries: list[Path] = []
    try:
        snapshot_temporary = _stage_audit_output(paths.reviewed_papers, reviewed_papers_bytes)
        temporaries.append(snapshot_temporary)
        receipt_temporary = _stage_audit_output(paths.run_receipt, run_receipt_bytes)
        temporaries.append(receipt_temporary)
        os.replace(snapshot_temporary, paths.reviewed_papers)
        os.replace(receipt_temporary, paths.run_receipt)
        errors = validation()
        if errors:
            raise AuditCapsuleError("Audit capsule validation failed:\n- " + "\n- ".join(errors))
    except Exception:
        _restore_audit_output(paths.reviewed_papers, previous_snapshot)
        _restore_audit_output(paths.run_receipt, previous_receipt)
        raise
    finally:
        for temporary in temporaries:
            temporary.unlink(missing_ok=True)


def finalize_audit_capsule(
    project_root: Path,
    episode_path: Path,
    usage_summary: Mapping[str, object],
    usage_log_path: Path,
    agent: str,
    *,
    dossier_only: bool = False,
) -> AuditCapsulePaths:
    paths = audit_capsule_paths(project_root, episode_path)
    episode = paths.root.parent
    completion_profile = "dossier_only" if dossier_only else "full"
    required_before_receipt = (
        (paths.candidate_universe, False),
        (paths.reviewed_papers, False),
        (paths.selection, False),
        (paths.reviews_dir, True),
        *((episode / relative, False) for relative in _profile_downstream_paths(completion_profile)),
    )
    pre_path_errors: list[str] = []
    for path, is_directory in required_before_receipt:
        label = path.relative_to(episode).as_posix()
        exists = path.is_dir() if is_directory else path.is_file()
        if not exists:
            pre_path_errors.append(f"{label} is missing")
            continue
        try:
            _check_no_symlinks(episode.parents[2], path, label)
        except AuditCapsuleError as error:
            pre_path_errors.append(str(error))
    if pre_path_errors:
        raise AuditCapsuleError("required staged or downstream output is invalid:\n- " + "\n- ".join(pre_path_errors))
    snapshots = _read_json(paths.reviewed_papers, "reviewed papers")
    snapshot_errors, reviewed_ids = _review_snapshot_errors(paths, snapshots)
    selection = _read_json(paths.selection, "episode selection")
    universe = _read_json(paths.candidate_universe, "candidate universe")
    pre_errors = [
        *_candidate_universe_errors(universe, episode.parent.name, Path(os.path.abspath(project_root))),
        *snapshot_errors,
        *_selection_errors(Path(os.path.abspath(project_root)), reviewed_ids, selection),
    ]
    manifest_errors, manifest = _manifest_errors(episode, selection, reviewed_ids)
    pre_errors.extend(manifest_errors)
    project = Path(os.path.abspath(project_root))
    pre_errors.extend(_optional_path_errors(project, episode))
    pre_errors.extend(_downstream_reference_errors(project, episode, reviewed_ids))
    if pre_errors or manifest is None:
        raise AuditCapsuleError("Audit capsule cannot be finalized:\n- " + "\n- ".join(pre_errors))
    usage_path = _safe_project_path(project_root, usage_log_path, "usage log path")
    records, usage_log_sha256 = _load_usage_records(
        Path(os.path.abspath(project_root)),
        usage_path,
        agent,
    )
    _validate_required_job_records(
        records,
        _required_job_kinds(manifest, reviewed_ids, completion_profile),
    )
    review_status_by_id = {
        str(record["job_id"]).removeprefix("review-"): str(record["status"])
        for record in records
        if record["kind"] == "review"
    }
    snapshot_rows = snapshots if isinstance(snapshots, list) else []
    updated_snapshots = [
        {
            **dict(snapshot),
            "review_status": review_status_by_id[str(snapshot["paper_id"])],
        }
        for snapshot in snapshot_rows
        if isinstance(snapshot, Mapping) and str(snapshot.get("paper_id", "")) in review_status_by_id
    ]
    if len(updated_snapshots) != len(reviewed_ids):
        raise AuditCapsuleError("usage log is missing review execution/reuse provenance")
    reviewed_papers_bytes = _json_bytes(updated_snapshots)
    receipt = _build_run_receipt(
        Path(os.path.abspath(project_root)),
        paths,
        episode,
        manifest,
        reviewed_ids,
        usage_summary,
        usage_path,
        usage_log_sha256,
        records,
        agent,
        completion_profile,
        reviewed_papers_bytes,
    )
    _commit_audit_outputs(
        paths,
        reviewed_papers_bytes,
        _json_bytes(receipt),
        lambda: validate_audit_capsule(project_root, episode_path),
    )
    return paths
