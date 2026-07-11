import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.io import load_jsonl, read_json, write_jsonl
from paper_radio.core.paths import project_relative, resolve_project_path

APPLIED_ASSESSMENT_BATCH_SIZE = 40


@dataclass(frozen=True)
class AppliedAssessmentPlan:
    job_id: str
    output_path: str
    primary_domain_lane: str
    paper_ids: tuple[str, ...]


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


def write_applied_assessment_job_manifests(
    root: Path,
    candidate_path: Path,
    *,
    run_date: str,
    batch_size: int = APPLIED_ASSESSMENT_BATCH_SIZE,
) -> list[AppliedAssessmentPlan]:
    if batch_size < 1 or batch_size > APPLIED_ASSESSMENT_BATCH_SIZE:
        raise ValueError(f"batch_size must be between 1 and {APPLIED_ASSESSMENT_BATCH_SIZE}")

    resolved_candidate_path = resolve_project_path(root, candidate_path)
    loaded = read_json(resolved_candidate_path)
    if not isinstance(loaded, list):
        raise ValueError(f"Expected candidate list in {resolved_candidate_path}")

    lane_paper_ids: dict[str, list[str]] = {}
    seen_paper_ids: set[str] = set()
    for candidate in loaded:
        if not isinstance(candidate, Mapping):
            raise ValueError(f"Expected candidate object in {resolved_candidate_path}")
        paper_id_value = candidate.get("paper_id")
        if not isinstance(paper_id_value, str) or not paper_id_value:
            raise ValueError(f"Candidate paper_id must be a nonempty string in {resolved_candidate_path}")
        if paper_id_value != paper_id_value.strip():
            raise ValueError(
                f"Candidate paper_id must not contain leading or trailing whitespace in {resolved_candidate_path}"
            )
        paper_id = paper_id_value
        if paper_id in seen_paper_ids:
            raise ValueError(f"Duplicate candidate paper_id {paper_id!r} in {resolved_candidate_path}")
        seen_paper_ids.add(paper_id)

        primary_lane = candidate_domain_lanes(candidate)[0]
        lane_paper_ids.setdefault(primary_lane, []).append(paper_id)

    relative_candidate_path = project_relative(root, resolved_candidate_path)
    source = resolved_candidate_path.stem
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
    unrelated_rows = [
        row
        for row in load_jsonl(manifest_path)
        if not (
            row.get("kind") == "applied_candidate_assessment"
            and row.get("candidate_path") == relative_candidate_path
        )
    ]
    if manifest_path.exists() or jobs:
        write_jsonl(manifest_path, [*unrelated_rows, *jobs])
    return plans
