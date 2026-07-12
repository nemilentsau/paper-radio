import os
import re
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.identifiers import (
    validate_artifact_paper_id,
    validate_run_date,
    validate_safe_path_segment,
)
from paper_radio.core.io import load_jsonl, read_json, write_json, write_jsonl
from paper_radio.core.paths import project_relative, resolve_project_path

APPLIED_ASSESSMENT_BATCH_SIZE = 40
APPLIED_POOL_ENRICHMENT_FIELDS = frozenset(
    {
        "author_affiliations",
        "affiliation_source",
        "email_domains",
        "trusted_orgs",
        "venue_acceptance",
        "hf_daily_date",
        "hf_daily_upvotes",
        "hf_github_stars",
    }
)


@dataclass(frozen=True)
class AppliedAssessmentPlan:
    job_id: str
    output_path: str
    primary_domain_lane: str
    paper_ids: tuple[str, ...]


@dataclass(frozen=True)
class AppliedPoolSummary:
    pool_path: Path
    assessment_paths: tuple[str, ...]
    counts: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "counts", MappingProxyType(dict(self.counts)))


def _pool_base_record(record: Mapping[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in record.items()
        if key not in APPLIED_POOL_ENRICHMENT_FIELDS
    }


def _pool_base_matches(existing: object, expected: list[dict[str, object]]) -> bool:
    if not isinstance(existing, list) or len(existing) != len(expected):
        return False
    for existing_record, expected_record in zip(existing, expected, strict=True):
        if not isinstance(existing_record, Mapping):
            return False
        if existing_record.get("paper_id") != expected_record.get("paper_id"):
            return False
        if _pool_base_record(existing_record) != _pool_base_record(expected_record):
            return False
    return True


def _resolved_project_input(root: Path, path: Path, label: str) -> tuple[Path, str]:
    resolved_root = root.resolve()
    resolved_path = resolve_project_path(resolved_root, path).resolve()
    try:
        relative_path = project_relative(resolved_root, resolved_path)
    except ValueError as error:
        raise ValueError(f"{label} resolves outside project root: {path}") from error
    return resolved_path, relative_path


def _write_json_atomic(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    temporary_path = Path(temporary_name)
    try:
        os.close(descriptor)
        write_json(temporary_path, data)
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def candidate_domain_lanes(candidate: Mapping[str, object]) -> tuple[str, ...]:
    raw_lanes = candidate.get("candidate_queries")
    if not isinstance(raw_lanes, list):
        raise ValueError("Candidate candidate_queries must be a nonempty list of domain lanes")
    if not raw_lanes:
        raise ValueError("Candidate candidate_queries must be a nonempty list of domain lanes")

    lanes: list[str] = []
    seen: set[str] = set()
    for raw_lane in raw_lanes:
        if not isinstance(raw_lane, str) or not raw_lane.strip():
            raise ValueError("Candidate candidate_queries must contain nonempty domain lane strings")
        lane = raw_lane.strip()
        if lane not in seen:
            lanes.append(lane)
            seen.add(lane)
    if not lanes:
        raise ValueError("Candidate candidate_queries must contain at least one nonempty domain lane")
    return tuple(lanes)


def _lane_slug(lane: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", lane.lower()).strip("_")
    if not slug:
        raise ValueError(f"Domain lane {lane!r} produces an empty slug")
    return slug


def applied_artifact_namespace(root: Path, candidate_path: Path, run_date: str) -> str:
    run_date = validate_run_date(run_date)
    resolved_root = root.resolve()
    resolved_candidate_path = resolve_project_path(
        resolved_root,
        candidate_path,
    ).resolve()
    source = validate_safe_path_segment(
        resolved_candidate_path.stem,
        "candidate source stem",
    )
    relative_candidate_path = project_relative(resolved_root, resolved_candidate_path)
    canonical_candidate_path = f"data/candidates/{run_date}/{source}.json"
    if relative_candidate_path == canonical_candidate_path:
        return source
    path_digest = sha256(relative_candidate_path.encode("utf-8")).hexdigest()[:12]
    return f"{source}-{path_digest}"


def write_applied_assessment_job_manifests(
    root: Path,
    candidate_path: Path,
    *,
    run_date: str,
    batch_size: int = APPLIED_ASSESSMENT_BATCH_SIZE,
) -> list[AppliedAssessmentPlan]:
    run_date = validate_run_date(run_date)
    if (
        isinstance(batch_size, bool)
        or not isinstance(batch_size, int)
        or not 1 <= batch_size <= APPLIED_ASSESSMENT_BATCH_SIZE
    ):
        raise ValueError(f"batch_size must be between 1 and {APPLIED_ASSESSMENT_BATCH_SIZE}")

    resolved_candidate_path = resolve_project_path(root, candidate_path)
    source = applied_artifact_namespace(root, resolved_candidate_path, run_date)
    loaded = read_json(resolved_candidate_path)
    if not isinstance(loaded, list):
        raise ValueError(f"Expected candidate list in {resolved_candidate_path}")

    lane_paper_ids: dict[str, list[str]] = {}
    seen_paper_ids: set[str] = set()
    for candidate in loaded:
        if not isinstance(candidate, Mapping):
            raise ValueError(f"Expected candidate object in {resolved_candidate_path}")
        try:
            paper_id = validate_artifact_paper_id(candidate.get("paper_id"))
        except ValueError as error:
            raise ValueError(f"Candidate paper_id is unsafe in {resolved_candidate_path}: {error}") from error
        if paper_id in seen_paper_ids:
            raise ValueError(f"Duplicate candidate paper_id {paper_id!r} in {resolved_candidate_path}")
        seen_paper_ids.add(paper_id)

        primary_lane = candidate_domain_lanes(candidate)[0]
        lane_paper_ids.setdefault(primary_lane, []).append(paper_id)

    relative_candidate_path = project_relative(root, resolved_candidate_path)
    lane_slugs: dict[str, str] = {}
    lanes_by_slug: dict[str, str] = {}
    for lane in sorted(lane_paper_ids):
        slug = _lane_slug(lane)
        colliding_lane = lanes_by_slug.get(slug)
        if colliding_lane is not None:
            raise ValueError(
                f"Domain lanes {colliding_lane!r} and {lane!r} normalize to the same slug {slug!r}"
            )
        lane_slugs[lane] = slug
        lanes_by_slug[slug] = lane

    jobs: list[dict[str, Any]] = []
    plans: list[AppliedAssessmentPlan] = []
    for lane in sorted(lane_paper_ids):
        lane_slug = lane_slugs[lane]
        paper_ids = sorted(lane_paper_ids[lane])
        for offset in range(0, len(paper_ids), batch_size):
            index = offset // batch_size + 1
            batch_paper_ids = tuple(paper_ids[offset : offset + batch_size])
            output_path = (
                f"data/triage/applied-assessments/{run_date}/{source}/"
                f"{lane_slug}-{index:04d}.json"
            )
            job_id = f"applied-assessment-{run_date}-{source}-{lane_slug}-{index:04d}"
            jobs.append(
                {
                    "job_id": job_id,
                    "kind": "applied_candidate_assessment",
                    "candidate_path": relative_candidate_path,
                    "input_paths": [relative_candidate_path],
                    "output_path": output_path,
                    "domain_lane": lane,
                    "paper_ids": list(batch_paper_ids),
                    "candidate_count": len(batch_paper_ids),
                }
            )
            plans.append(
                AppliedAssessmentPlan(
                    job_id=job_id,
                    output_path=output_path,
                    primary_domain_lane=lane,
                    paper_ids=batch_paper_ids,
                )
            )

    manifest_path = manifest_path_for_kind(root, "applied_candidate_assessment")
    existing_rows = load_jsonl(manifest_path)
    planned_job_ids = {job["job_id"] for job in jobs}
    unrelated_rows = [
        row
        for row in existing_rows
        if not (
            row.get("kind") == "applied_candidate_assessment"
            and (
                row.get("candidate_path") == relative_candidate_path
                or row.get("job_id") in planned_job_ids
            )
        )
    ]
    if manifest_path.exists() or jobs:
        write_jsonl(manifest_path, [*unrelated_rows, *jobs])
    return plans


def build_applied_candidate_pool(
    root: Path,
    candidate_path: Path,
    assessment_paths: list[Path],
    *,
    run_date: str,
) -> AppliedPoolSummary:
    run_date = validate_run_date(run_date)
    resolved_candidate_path = resolve_project_path(root, candidate_path)
    source = applied_artifact_namespace(root, resolved_candidate_path, run_date)
    loaded_candidates = read_json(resolved_candidate_path)
    if not isinstance(loaded_candidates, list):
        raise ValueError(f"Expected candidate list in {resolved_candidate_path}")

    candidates: list[Mapping[str, object]] = []
    candidate_ids: set[str] = set()
    for candidate in loaded_candidates:
        if not isinstance(candidate, Mapping):
            raise ValueError(f"Expected candidate object in {resolved_candidate_path}")
        try:
            paper_id = validate_artifact_paper_id(candidate.get("paper_id"))
        except ValueError as error:
            raise ValueError(f"Candidate paper_id is unsafe in {resolved_candidate_path}: {error}") from error
        if paper_id in candidate_ids:
            raise ValueError(f"Duplicate candidate paper_id {paper_id!r} in {resolved_candidate_path}")
        candidates.append(candidate)
        candidate_ids.add(paper_id)

    resolved_assessment_inputs = [
        _resolved_project_input(root, path, f"assessment_paths[{index}]")
        for index, path in enumerate(assessment_paths)
    ]
    resolved_assessment_paths = tuple(path for path, _ in resolved_assessment_inputs)
    if len(set(resolved_assessment_paths)) != len(resolved_assessment_paths):
        raise ValueError("Duplicate assessment path after project-path resolution")
    relative_assessment_paths = tuple(relative for _, relative in resolved_assessment_inputs)

    assessments_by_id: dict[str, tuple[dict[str, object], str]] = {}
    counts = {"advance": 0, "hold": 0, "drop": 0}
    for assessment_path, relative_assessment_path in zip(
        resolved_assessment_paths,
        relative_assessment_paths,
        strict=True,
    ):
        assessment_output = read_json(assessment_path)
        if not isinstance(assessment_output, Mapping):
            raise ValueError(f"Expected assessment output object in {assessment_path}")
        assessments = assessment_output.get("assessments")
        if not isinstance(assessments, list):
            raise ValueError(f"Expected assessments list in {assessment_path}")
        for assessment in assessments:
            if not isinstance(assessment, Mapping):
                raise ValueError(f"Expected assessment object in {assessment_path}")
            try:
                paper_id = validate_artifact_paper_id(assessment.get("paper_id"))
            except ValueError as error:
                raise ValueError(f"Assessment paper_id is unsafe in {assessment_path}: {error}") from error
            if paper_id in assessments_by_id:
                raise ValueError(f"Duplicate assessment paper_id {paper_id!r} across assessment files")
            outcome = assessment.get("outcome")
            if not isinstance(outcome, str) or outcome not in counts:
                raise ValueError(f"Assessment for {paper_id!r} has invalid outcome {outcome!r}")
            assessments_by_id[paper_id] = (dict(assessment), relative_assessment_path)
            counts[outcome] += 1

    assessment_ids = set(assessments_by_id)
    missing_ids = sorted(candidate_ids - assessment_ids)
    unknown_ids = sorted(assessment_ids - candidate_ids)
    if missing_ids or unknown_ids:
        missing_text = ", ".join(missing_ids) if missing_ids else "<none>"
        unknown_text = ", ".join(unknown_ids) if unknown_ids else "<none>"
        raise ValueError(
            "Applied assessment coverage mismatch; "
            f"missing IDs: {missing_text}; unknown IDs: {unknown_text}"
        )
    if counts["advance"] == 0:
        raise RuntimeError("Applied assessment produced no advance candidates")

    pool: list[dict[str, object]] = []
    for candidate in candidates:
        paper_id = candidate["paper_id"]
        if not isinstance(paper_id, str):
            raise AssertionError("Candidate paper_id was validated as a string")
        assessment, relative_assessment_path = assessments_by_id[paper_id]
        if assessment["outcome"] == "drop":
            continue
        pool.append(
            {
                **candidate,
                "applied_assessment_path": relative_assessment_path,
                "applied_assessment": assessment,
            }
        )

    pool_path = (
        root
        / "data"
        / "triage"
        / "applied-pools"
        / run_date
        / f"{source}.json"
    )
    summary = AppliedPoolSummary(
        pool_path=pool_path,
        assessment_paths=relative_assessment_paths,
        counts=counts,
    )
    if pool_path.exists():
        try:
            existing_pool = read_json(pool_path)
        except (OSError, UnicodeError, ValueError):
            existing_pool = None
        if _pool_base_matches(existing_pool, pool):
            return summary

    _write_json_atomic(pool_path, pool)
    return summary
