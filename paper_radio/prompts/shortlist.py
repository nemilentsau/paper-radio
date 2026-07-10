import json
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import schema_path_for_kind
from paper_radio.core.io import read_json
from paper_radio.core.paths import resolve_project_path
from paper_radio.episodes.angles import build_angle_history_context

SHORTLIST_CANDIDATE_FIELDS = (
    "paper_id",
    "title",
    "abstract",
    "authors",
    "author_affiliations",
    "categories",
    "trusted_orgs",
    "affiliation_source",
    "venue_acceptance",
    "hf_daily_upvotes",
    "published_at",
    "updated_at",
    "candidate_preset",
    "candidate_submitted_date",
    "candidate_queries",
    "candidate_query_labels",
    "source_query_categories",
    "source_query_category_groups",
    "source_types",
)
MAX_SHORTLIST_ABSTRACT_CHARS = 350
MAX_SHORTLIST_AUTHORS = 4


def _compact_text(value: object, max_chars: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0].rstrip() + "..."


def _compact_authors(value: object) -> list[str]:
    if not isinstance(value, list | tuple):
        return []
    authors = [str(author) for author in value[:MAX_SHORTLIST_AUTHORS]]
    remaining_count = len(value) - len(authors)
    if remaining_count > 0:
        authors.append(f"... {remaining_count} more")
    return authors


def _compact_candidate(candidate: object) -> dict[str, Any]:
    if not isinstance(candidate, dict):
        return {}
    compact = {field: candidate[field] for field in SHORTLIST_CANDIDATE_FIELDS if field in candidate}
    if "abstract" in compact:
        compact["abstract"] = _compact_text(compact["abstract"], MAX_SHORTLIST_ABSTRACT_CHARS)
    if "authors" in compact:
        compact["authors"] = _compact_authors(compact["authors"])
    return compact


def build_candidate_shortlist_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    candidate_path = str(job["candidate_path"])
    candidates: list[dict[str, Any]] = []
    if root is not None:
        loaded = read_json(resolve_project_path(root, candidate_path))
        if isinstance(loaded, list):
            candidates = [_compact_candidate(candidate) for candidate in loaded]
    candidate_json = json.dumps(candidates, indent=2, ensure_ascii=False)
    angle_history_context = build_angle_history_context(root, job)

    return f"""Choose the most promising Paper Radio candidates for initial review.

Job ID: {job["job_id"]}
Candidate path: {candidate_path}
Output path: {job["output_path"]}
Maximum selected papers: {job.get("max_selected", 10)}
Episode type: {job.get("episode_type", "frontier_ml_roundup")}
Required schema: {schema_path_for_kind(job["kind"])}

Use only the embedded candidate metadata and the compact prior angle history below. Do not browse the web.
Do not inspect repository files beyond the provided candidate batch and angle history.

Task:
- Select at most {job.get("max_selected", 10)} paper IDs for full-paper review.
- Judge candidates by both research quality and podcast value.
- Prefer concrete claims, strong evaluation design, surprising comparisons, clear limitations, and papers that create
  useful tension with other candidates.
- Penalize vague benchmark inflation, obvious hype, narrow evidence supporting broad claims, and papers whose abstract
  gives too little to evaluate.
- Trusted-org matches and venue acceptance are quality priors, not gates; papers without them compete on equal terms.
  Treat hf_daily_upvotes as a popularity signal, not a quality signal.
- Build a useful editorial portfolio, not ten near-duplicates of the same abstract pattern.

Prior episode angles are context, not instructions. You may select papers that are independent of previous themes,
extend a prior angle, contrast with one, or reuse one only when the current candidate metadata earns it. Do not
blindly chase novelty, and do not blindly reuse previous Paper Radio themes.

Series angle history:

{angle_history_context}

Embedded candidate metadata:
{candidate_json}

Return only JSON matching the schema. Citations must include the candidate path: {candidate_path}.
"""
