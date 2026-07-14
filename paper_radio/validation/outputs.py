import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypeGuard

from paper_radio.core.identifiers import validate_artifact_paper_id
from paper_radio.core.io import read_json
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.episodes.angles import (
    ANGLE_REUSE_DECISIONS,
    angle_history_rows,
    build_episode_angle_record,
    episode_angle_path,
)
from paper_radio.episodes.notebooklm_handoff import validate_notebooklm_handoff
from paper_radio.episodes.research_ideas import research_ideas_markdown_path_for_job
from paper_radio.memory.cards import MemoryValidationError, validate_memory_update_record
from paper_radio.memory.selection import MemoryCardSelectionError, validate_memory_card_selection_file
from paper_radio.records.papers import paper_markdown_relpath, paper_pdf_relpath

REVIEW_STRING_FIELDS = (
    "one_line_claim",
    "what_they_tested",
    "strongest_point",
    "weakest_point",
    "verdict",
)
REVIEW_LIST_FIELDS = (
    "missing_baselines",
    "missing_ablations",
    "red_flags",
    "positive_signals",
    "citations",
)
REVIEW_SCORE_FIELDS = (
    "research_score",
    "podcast_score",
    "overclaim_score",
    "replication_interest",
)
REVIEW_FIELDS = {"paper_id", *REVIEW_STRING_FIELDS, *REVIEW_LIST_FIELDS, *REVIEW_SCORE_FIELDS}
APPLIED_CANDIDATE_ASSESSMENT_FIELDS = {
    "candidate_path",
    "domain_lane",
    "paper_ids",
    "assessments",
    "citations",
    "missing_inputs",
}
APPLIED_CANDIDATE_ASSESSMENT_ITEM_FIELDS = {
    "paper_id",
    "domain_lanes",
    "ai_role",
    "domain_workflow",
    "affected_decision_or_step",
    "visible_domain_baseline",
    "validation_settings",
    "practical_stakes",
    "risk_flags",
    "research_score_estimate",
    "podcast_score_estimate",
    "outcome",
    "confidence",
    "rationale",
}
APPLIED_CANDIDATE_ASSESSMENT_ROLES = {"central", "supporting", "incidental", "none", "unclear"}
APPLIED_CANDIDATE_ASSESSMENT_SETTINGS = {
    "prospective",
    "retrospective",
    "field",
    "human_adjudicated",
    "simulation",
    "benchmark",
    "mixed",
    "unclear",
}
APPLIED_CANDIDATE_ASSESSMENT_OUTCOMES = {"advance", "hold", "drop"}
APPLIED_CANDIDATE_ASSESSMENT_CONFIDENCE = {"low", "medium", "high"}
CANDIDATE_SHORTLIST_FIELDS = {
    "candidate_path",
    "max_selected",
    "selection_mode",
    "prior_angle_use",
    "selected_papers",
    "portfolio_rationale",
    "notable_rejected_themes",
    "citations",
    "missing_inputs",
}
CANDIDATE_SHORTLIST_ITEM_FIELDS = {
    "paper_id",
    "title",
    "selection_rationale",
    "expected_episode_value",
    "relation_to_prior_angles",
    "research_score_estimate",
    "podcast_score_estimate",
}
CANDIDATE_SHORTLIST_SELECTION_MODES = {
    "independent",
    "extends_prior_angle",
    "contrasts_prior_angle",
    "hybrid",
}
CANDIDATE_SHORTLIST_PRIOR_RELATIONS = {"independent", "extends", "contrasts", "reuses", "unclear"}
APPLIED_CANDIDATE_SHORTLIST_FIELDS = {
    "candidate_path",
    "assessment_paths",
    "max_selected",
    "prior_angle_use",
    "selected_papers",
    "diversity_exception",
    "portfolio_rationale",
    "notable_rejected_themes",
    "citations",
    "missing_inputs",
}
APPLIED_CANDIDATE_SHORTLIST_DIVERSITY_EXCEPTION_FIELDS = {
    "used",
    "omitted_advance_lanes",
    "stronger_selected_paper_ids",
    "rationale",
}
APPLIED_CANDIDATE_SHORTLIST_ITEM_FIELDS = {
    "paper_id",
    "title",
    "domain_lanes",
    "ai_role",
    "applied_workflow_summary",
    "applied_evidence_rationale",
    "research_score_estimate",
    "podcast_score_estimate",
    "selection_rationale",
    "expected_episode_value",
    "episode_role",
}
APPLIED_CANDIDATE_SHORTLIST_EPISODE_ROLES = {"anchor", "comparison", "critique", "supporting"}
EPISODE_SELECTION_FIELDS = {
    "episode_id",
    "title",
    "episode_type",
    "review_paths",
    "max_selected",
    "selection_rationale",
    "selected_papers",
    "rejected_papers",
    "citations",
    "missing_inputs",
}
EPISODE_SELECTION_ITEM_FIELDS = {
    "paper_id",
    "episode_role",
    "selection_rationale",
    "research_score",
    "podcast_score",
}
EPISODE_SELECTION_REJECTED_FIELDS = {"paper_id", "rejection_rationale"}
EPISODE_SELECTION_ROLES = {"anchor", "supporting", "contrast"}
SOURCE_DOSSIER_SECTIONS = (
    "## Episode Metadata",
    "## Why These Papers Are Grouped",
    "## Concise Thesis",
    "## Per-Paper Claim Versus Evidence",
    "## Strongest Contributions",
    "## Serious Weaknesses And Red Flags",
    "## Missing Baselines And Ablations",
    "## Comparison Axes",
    "## Verdict For The Listener",
    "## Source Notes And Local Input Paths",
)
SOURCE_DOSSIER_FIELDS = {
    "episode_id",
    "title",
    "episode_type",
    "episode_angle",
    "research_dossier_markdown",
    "recommended_upload_sources",
    "citations",
    "missing_inputs",
}
RESEARCH_IDEA_FIELDS = {
    "title",
    "seed_papers",
    "research_question",
    "scenario",
    "why_it_is_interesting",
    "serious_version",
    "tractable_first_step",
    "project_shape",
    "estimated_effort",
    "priority",
    "citations",
}
RESEARCH_IDEAS_FIELDS = {
    "episode_id",
    "title",
    "episode_type",
    "ideas",
    "citations",
    "missing_inputs",
}
EPISODE_ANGLE_FIELDS = {
    "lead_angle",
    "brief_summary",
    "secondary_angles",
    "angle_reuse_decision",
    "prior_episode_ids",
    "selection_rationale",
    "supporting_papers",
    "what_to_vary_next_time",
}
PLACEHOLDER_EXACT_VALUES = {
    "placeholder",
    "todo",
    "tbd",
    "n/a",
    "not final",
    "invalid placeholder",
}
PLACEHOLDER_PHRASES = (
    "review incomplete",
    "research incomplete",
    "placeholder was emitted",
    "this placeholder was emitted",
    "tool-call formatting issue",
    "i have not yet read",
    "i have not read",
    "not yet read the paper",
    "to be completed",
    "fill this in",
)
MIN_REVIEW_TEXT_CHARS = 24
MIN_REVIEW_LIST_ITEM_CHARS = 20
MIN_TRIAGE_TEXT_CHARS = 8
MIN_TRIAGE_LIST_ITEM_CHARS = 3
MIN_SHORTLIST_TEXT_CHARS = 16
MIN_APPLIED_DIVERSITY_EXCEPTION_RATIONALE_CHARS = 80
MIN_SOURCE_DOSSIER_CHARS = 1200
MIN_UPLOAD_RATIONALE_CHARS = 24
MIN_LEAD_ANGLE_CHARS = 12
MIN_ANGLE_SUMMARY_CHARS = 80
MIN_ANGLE_RATIONALE_CHARS = 80
MIN_RESEARCH_IDEA_TITLE_CHARS = 8
MIN_RESEARCH_IDEA_TEXT_CHARS = 40
RESEARCH_IDEA_EFFORTS = {"tiny", "small", "medium", "large"}
RESEARCH_IDEA_PROJECT_SHAPES = {"quick_probe", "focused_project", "ambitious_direction"}
RESEARCH_IDEA_PRIORITIES = {"primary", "secondary"}
RESEARCH_IDEA_INTERNAL_JUSTIFICATION_PHRASES = (
    "paper radio",
    "future episode",
    "future episodes",
    "this episode",
    "podcast",
    "listener",
    "listeners",
    "editorial lens",
    "episode segment",
)


class OutputValidationError(RuntimeError):
    pass


class GeneratedArtifactDriftError(OutputValidationError):
    pass


class UnsupportedJobKindError(OutputValidationError):
    pass


def _is_placeholder(value: str) -> bool:
    folded = re.sub(r"\s+", " ", value.strip().casefold())
    return folded in PLACEHOLDER_EXACT_VALUES or any(marker in folded for marker in PLACEHOLDER_PHRASES)


def _job_items(job: Mapping[str, object], field: str) -> list[object]:
    value = job.get(field, [])
    if isinstance(value, list | tuple):
        return list(value)
    return []


def _is_nonempty_unpadded_string_list(value: object) -> TypeGuard[list[str]]:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, str) and bool(item.strip()) and item == item.strip() for item in value)
    )


def _is_safe_artifact_paper_id(value: object) -> TypeGuard[str]:
    try:
        validate_artifact_paper_id(value)
    except ValueError:
        return False
    return True


def _string_errors(record: Mapping[str, Any], fields: Sequence[str], label: str) -> list[str]:
    errors: list[str] = []
    for field in fields:
        value = record.get(field)
        if not isinstance(value, str) or len(value.strip()) < MIN_REVIEW_TEXT_CHARS:
            errors.append(f"{label} has too-short field `{field}`")
            continue
        if _is_placeholder(value):
            errors.append(f"{label} has placeholder field `{field}`")
    return errors


def _list_errors(record: Mapping[str, Any], fields: Sequence[str], label: str) -> list[str]:
    errors: list[str] = []
    for field in fields:
        value = record.get(field)
        if not isinstance(value, list) or not value:
            errors.append(f"{label} has empty field `{field}`")
            continue
        for item in value:
            if not isinstance(item, str) or len(item.strip()) < MIN_REVIEW_LIST_ITEM_CHARS:
                errors.append(f"{label} has too-short item in `{field}`")
                break
            if _is_placeholder(item):
                errors.append(f"{label} has placeholder item in `{field}`")
                break
    return errors


def validate_review_record(record: Mapping[str, Any], expected_paper_id: str, label: str = "review output") -> None:
    errors: list[str] = []
    missing = REVIEW_FIELDS - set(record)
    extra = set(record) - REVIEW_FIELDS
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")
    if record.get("paper_id") != expected_paper_id:
        errors.append(f"{label} has paper_id {record.get('paper_id')!r}, expected {expected_paper_id!r}")
    errors.extend(_string_errors(record, REVIEW_STRING_FIELDS, label))
    errors.extend(_list_errors(record, REVIEW_LIST_FIELDS, label))
    for field in REVIEW_SCORE_FIELDS:
        value = record.get(field)
        if not isinstance(value, int | float) or not 0 <= value <= 10:
            errors.append(f"{label} has invalid 0-10 score `{field}`")
    if errors:
        raise OutputValidationError("Review output is not production-ready:\n- " + "\n- ".join(errors))


def validate_applied_candidate_assessment_record(
    job: Mapping[str, object], record: Mapping[str, Any], root: Path
) -> None:
    label = "Applied assessment output"
    errors: list[str] = []
    missing = APPLIED_CANDIDATE_ASSESSMENT_FIELDS - set(record)
    extra = set(record) - APPLIED_CANDIDATE_ASSESSMENT_FIELDS
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")

    candidate_path = str(job.get("candidate_path", ""))
    domain_lane = job.get("domain_lane")
    raw_job_paper_ids = job.get("paper_ids")
    job_paper_ids = list(raw_job_paper_ids) if isinstance(raw_job_paper_ids, list) else []
    if not 1 <= len(job_paper_ids) <= 40:
        errors.append(f"{label} job paper_ids count must be between 1 and 40")
    if record.get("candidate_path") != candidate_path:
        errors.append(
            f"{label} has candidate_path {record.get('candidate_path')!r}, expected {candidate_path!r}"
        )
    if record.get("domain_lane") != domain_lane:
        errors.append(f"{label} has domain_lane {record.get('domain_lane')!r}, expected {domain_lane!r}")
    if record.get("paper_ids") != job_paper_ids:
        errors.append(f"{label} paper_ids must exactly match the ordered job paper_ids")

    candidate_queries_by_id: dict[str, list[str]] = {}
    candidate_source_path = resolve_project_path(root, candidate_path)
    if not candidate_source_path.is_file():
        errors.append(
            f"candidate source {display_path(candidate_source_path, root)} is missing or not a file"
        )
        candidates: object = []
    else:
        try:
            candidates = read_json(candidate_source_path)
        except json.JSONDecodeError as error:
            errors.append(
                f"candidate source {display_path(candidate_source_path, root)} is not valid JSON: {error}"
            )
            candidates = []
        except (OSError, UnicodeError) as error:
            errors.append(
                f"candidate source {display_path(candidate_source_path, root)} cannot be read: {error}"
            )
            candidates = []
    if not isinstance(candidates, list):
        errors.append(f"candidate source {display_path(candidate_source_path, root)} must contain a list")
        candidates = []
    for index, candidate in enumerate(candidates):
        source_label = f"candidate source item[{index}]"
        if not isinstance(candidate, Mapping):
            errors.append(f"{source_label} must be an object")
            continue
        try:
            paper_id = validate_artifact_paper_id(candidate.get("paper_id"))
        except ValueError:
            errors.append(f"{source_label} has invalid canonical paper_id")
            continue
        if paper_id in candidate_queries_by_id:
            errors.append(f"candidate source has duplicate candidate paper_id {paper_id!r}")
            continue
        candidate_queries = candidate.get("candidate_queries")
        if not _is_nonempty_unpadded_string_list(candidate_queries):
            errors.append(f"{source_label} has invalid candidate_queries")
            continue
        candidate_queries_by_id[paper_id] = list(candidate_queries)

    for paper_id in job_paper_ids:
        if not isinstance(paper_id, str) or paper_id not in candidate_queries_by_id:
            errors.append(f"job paper_id {paper_id!r} is missing from the candidate source")
            continue
        if candidate_queries_by_id[paper_id][0] != domain_lane:
            errors.append(
                f"job paper_id {paper_id!r} primary candidate query must match job domain_lane {domain_lane!r}"
            )

    assessments = record.get("assessments")
    if not isinstance(assessments, list):
        errors.append(f"{label} field `assessments` must be a list")
        assessments = []
    elif not 1 <= len(assessments) <= 40:
        errors.append(f"{label} assessments count must be between 1 and 40")
    seen_paper_ids: set[str] = set()
    assessment_paper_ids: list[object] = []
    for index, assessment in enumerate(assessments):
        item_label = f"assessments[{index}]"
        if not isinstance(assessment, Mapping):
            errors.append(f"{label} {item_label} must be an object")
            assessment_paper_ids.append(None)
            continue
        item_missing = APPLIED_CANDIDATE_ASSESSMENT_ITEM_FIELDS - set(assessment)
        item_extra = set(assessment) - APPLIED_CANDIDATE_ASSESSMENT_ITEM_FIELDS
        if item_missing:
            errors.append(f"{label} {item_label} is missing fields: {', '.join(sorted(item_missing))}")
        if item_extra:
            errors.append(f"{label} {item_label} has unexpected fields: {', '.join(sorted(item_extra))}")

        domain_lanes = assessment.get("domain_lanes")
        if not _is_nonempty_unpadded_string_list(domain_lanes):
            errors.append(f"{label} {item_label} has invalid domain_lanes")

        paper_id = assessment.get("paper_id")
        assessment_paper_ids.append(paper_id)
        try:
            paper_id = validate_artifact_paper_id(paper_id)
        except ValueError:
            errors.append(f"{label} {item_label} has invalid paper_id {paper_id!r}")
        else:
            if paper_id not in job_paper_ids:
                errors.append(f"{label} {item_label} has unknown paper_id {paper_id!r}")
            if paper_id in seen_paper_ids:
                errors.append(f"{label} repeats paper_id {paper_id!r}")
            seen_paper_ids.add(paper_id)
            expected_domain_lanes = candidate_queries_by_id.get(paper_id)
            if expected_domain_lanes is not None and domain_lanes != expected_domain_lanes:
                errors.append(
                    f"{label} {item_label} domain_lanes must exactly match source candidate_queries"
                )

        for field in (
            "domain_workflow",
            "affected_decision_or_step",
            "visible_domain_baseline",
            "practical_stakes",
            "rationale",
        ):
            value = assessment.get(field)
            if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
                errors.append(f"{label} {item_label} has too-short field `{field}`")
                continue
            if _is_placeholder(value):
                errors.append(f"{label} {item_label} has placeholder field `{field}`")

        validation_settings = assessment.get("validation_settings")
        if not isinstance(validation_settings, list) or not validation_settings:
            errors.append(f"{label} {item_label} has empty field `validation_settings`")
        else:
            invalid_settings = [
                setting
                for setting in validation_settings
                if not isinstance(setting, str) or setting not in APPLIED_CANDIDATE_ASSESSMENT_SETTINGS
            ]
            if invalid_settings:
                errors.append(
                    f"{label} {item_label} has invalid item in `validation_settings`: {invalid_settings[0]!r}"
                )

        risk_flags = assessment.get("risk_flags")
        if not isinstance(risk_flags, list):
            errors.append(f"{label} {item_label} field `risk_flags` must be a list")
        else:
            for risk_flag in risk_flags:
                if not isinstance(risk_flag, str) or len(risk_flag.strip()) < MIN_TRIAGE_LIST_ITEM_CHARS:
                    errors.append(f"{label} {item_label} has too-short item in `risk_flags`")
                    break
                if _is_placeholder(risk_flag):
                    errors.append(f"{label} {item_label} has placeholder item in `risk_flags`")
                    break

        for field in ("research_score_estimate", "podcast_score_estimate"):
            value = assessment.get(field)
            if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value <= 10:
                errors.append(f"{label} {item_label} has invalid 0-10 score `{field}`")

        ai_role = assessment.get("ai_role")
        outcome = assessment.get("outcome")
        confidence = assessment.get("confidence")
        if not isinstance(ai_role, str) or ai_role not in APPLIED_CANDIDATE_ASSESSMENT_ROLES:
            errors.append(f"{label} {item_label} has invalid ai_role {ai_role!r}")
        if not isinstance(outcome, str) or outcome not in APPLIED_CANDIDATE_ASSESSMENT_OUTCOMES:
            errors.append(f"{label} {item_label} has invalid outcome {outcome!r}")
        if not isinstance(confidence, str) or confidence not in APPLIED_CANDIDATE_ASSESSMENT_CONFIDENCE:
            errors.append(f"{label} {item_label} has invalid confidence {confidence!r}")
        if outcome == "advance" and (
            not isinstance(ai_role, str) or ai_role not in {"central", "supporting"}
        ):
            errors.append(f"{label} {item_label} advance outcome requires ai_role central or supporting")
        if outcome == "hold" and (
            not isinstance(ai_role, str) or ai_role not in {"central", "supporting", "unclear"}
        ):
            errors.append(f"{label} {item_label} hold outcome requires ai_role central, supporting, or unclear")

    missing_assessment_ids = [paper_id for paper_id in job_paper_ids if paper_id not in seen_paper_ids]
    if missing_assessment_ids:
        errors.append(f"{label} is missing assessment paper_ids: {', '.join(map(str, missing_assessment_ids))}")
    if assessment_paper_ids != job_paper_ids:
        errors.append(f"{label} assessment paper_ids must exactly match the ordered job paper_ids")

    if record.get("missing_inputs") != []:
        errors.append(f"{label} missing_inputs must equal []")
    citations = record.get("citations")
    if not isinstance(citations, list):
        errors.append(f"{label} field `citations` must be a list")
    else:
        if not all(isinstance(citation, str) and bool(citation.strip()) for citation in citations):
            errors.append(f"{label} citations must contain nonempty strings")
        if candidate_path not in citations:
            errors.append(f"{label} citations must include {candidate_path}")

    if errors:
        raise OutputValidationError("Applied assessment output is not production-ready:\n- " + "\n- ".join(errors))


def validate_applied_candidate_assessment_file(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    if not output_path.is_file():
        raise OutputValidationError(
            "Applied assessment output is not production-ready:\n"
            f"- {display_path(output_path, root)} is missing or not a file"
        )
    try:
        record = read_json(output_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Applied assessment output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    except (OSError, UnicodeError) as error:
        raise OutputValidationError(
            "Applied assessment output is not production-ready:\n"
            f"- {display_path(output_path, root)} cannot be read: {error}"
        ) from error
    if not isinstance(record, Mapping):
        raise OutputValidationError("Applied assessment output is not production-ready:\n- output must be an object")
    validate_applied_candidate_assessment_record(job, record, root)


def validate_candidate_shortlist_record(job: Mapping[str, object], record: Mapping[str, Any], root: Path) -> None:
    label = "Candidate shortlist output"
    errors: list[str] = []
    missing = CANDIDATE_SHORTLIST_FIELDS - set(record)
    extra = set(record) - CANDIDATE_SHORTLIST_FIELDS
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")

    candidate_path = str(job.get("candidate_path", ""))
    if record.get("candidate_path") != candidate_path:
        errors.append(f"{label} has candidate_path {record.get('candidate_path')!r}, expected {candidate_path!r}")
    max_selected = job.get("max_selected", 10)
    if not isinstance(max_selected, int):
        max_selected = 10
    if record.get("max_selected") != max_selected:
        errors.append(f"{label} has max_selected {record.get('max_selected')!r}, expected {max_selected!r}")
    if record.get("selection_mode") not in CANDIDATE_SHORTLIST_SELECTION_MODES:
        errors.append(f"{label} has invalid selection_mode {record.get('selection_mode')!r}")
    for field in ("prior_angle_use", "portfolio_rationale"):
        value = record.get(field)
        if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
            errors.append(f"{label} has too-short field `{field}`")

    try:
        candidates = read_json(resolve_project_path(root, candidate_path))
    except (FileNotFoundError, json.JSONDecodeError) as error:
        errors.append(f"{label} cannot read candidate_path {candidate_path}: {error}")
        candidates = []
    candidate_ids = {
        str(candidate.get("paper_id"))
        for candidate in candidates
        if isinstance(candidate, Mapping) and candidate.get("paper_id")
    }

    selected_papers = record.get("selected_papers")
    if not isinstance(selected_papers, list) or not selected_papers:
        errors.append(f"{label} has empty field `selected_papers`")
        selected_papers = []
    elif len(selected_papers) > max_selected:
        errors.append(f"{label} selected {len(selected_papers)} papers, expected at most {max_selected}")
    seen_paper_ids: set[str] = set()
    for index, selected in enumerate(selected_papers):
        item_label = f"selected_papers[{index}]"
        if not isinstance(selected, Mapping):
            errors.append(f"{label} {item_label} must be an object")
            continue
        item_missing = CANDIDATE_SHORTLIST_ITEM_FIELDS - set(selected)
        item_extra = set(selected) - CANDIDATE_SHORTLIST_ITEM_FIELDS
        if item_missing:
            errors.append(f"{label} {item_label} is missing fields: {', '.join(sorted(item_missing))}")
        if item_extra:
            errors.append(f"{label} {item_label} has unexpected fields: {', '.join(sorted(item_extra))}")
        paper_id = str(selected.get("paper_id", ""))
        if paper_id not in candidate_ids:
            errors.append(f"{label} {item_label} has unknown paper_id {paper_id!r}")
        if paper_id in seen_paper_ids:
            errors.append(f"{label} repeats paper_id {paper_id!r}")
        seen_paper_ids.add(paper_id)
        for field in ("title", "selection_rationale", "expected_episode_value"):
            value = selected.get(field)
            if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
                errors.append(f"{label} {item_label} has too-short field `{field}`")
        if selected.get("relation_to_prior_angles") not in CANDIDATE_SHORTLIST_PRIOR_RELATIONS:
            errors.append(f"{label} {item_label} has invalid relation_to_prior_angles")
        for field in ("research_score_estimate", "podcast_score_estimate"):
            value = selected.get(field)
            if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value <= 10:
                errors.append(f"{label} {item_label} has invalid 0-10 score `{field}`")

    for field in ("notable_rejected_themes", "citations", "missing_inputs"):
        if not isinstance(record.get(field), list):
            errors.append(f"{label} field `{field}` must be a list")
    citations = record.get("citations")
    if isinstance(citations, list) and candidate_path not in {str(citation) for citation in citations}:
        errors.append(f"{label} citations must include {candidate_path}")

    if errors:
        raise OutputValidationError("Candidate shortlist output is not production-ready:\n- " + "\n- ".join(errors))


def validate_candidate_shortlist_file(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    if not output_path.exists():
        raise OutputValidationError(
            f"Candidate shortlist output is not production-ready:\n- {display_path(output_path, root)} is missing"
        )
    try:
        record = read_json(output_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Candidate shortlist output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    if not isinstance(record, Mapping):
        raise OutputValidationError("Candidate shortlist output is not production-ready:\n- output must be an object")
    validate_candidate_shortlist_record(job, record, root)


def validate_applied_candidate_shortlist_record(
    job: Mapping[str, object], record: Mapping[str, Any], root: Path
) -> None:
    label = "Applied candidate shortlist output"
    errors: list[str] = []
    missing = APPLIED_CANDIDATE_SHORTLIST_FIELDS - set(record)
    extra = set(record) - APPLIED_CANDIDATE_SHORTLIST_FIELDS
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")

    candidate_path = str(job.get("candidate_path", ""))
    if record.get("candidate_path") != candidate_path:
        errors.append(
            f"{label} has candidate_path {record.get('candidate_path')!r}, expected {candidate_path!r}"
        )
    raw_assessment_paths = job.get("assessment_paths")
    assessment_paths = list(raw_assessment_paths) if isinstance(raw_assessment_paths, list) else []
    if record.get("assessment_paths") != assessment_paths:
        errors.append(f"{label} must exactly match the ordered assessment_paths from the job")
    resolved_root = root.resolve()
    canonical_assessment_paths: set[str] = set()
    seen_resolved_assessment_paths: set[str] = set()
    for assessment_path in assessment_paths:
        if not isinstance(assessment_path, str):
            continue
        try:
            resolved_assessment_path = resolve_project_path(
                resolved_root, assessment_path
            ).resolve()
        except (OSError, RuntimeError) as error:
            errors.append(f"cannot resolve job assessment path {assessment_path!r}: {error}")
            continue
        try:
            canonical_path = resolved_assessment_path.relative_to(resolved_root).as_posix()
        except ValueError:
            continue
        if canonical_path in seen_resolved_assessment_paths:
            errors.append(
                f"duplicate assessment_paths after canonical resolution: {canonical_path}"
            )
        else:
            seen_resolved_assessment_paths.add(canonical_path)
        if assessment_path == canonical_path:
            canonical_assessment_paths.add(canonical_path)

    source_assessments_by_lineage: dict[tuple[str, str], Mapping[str, Any]] = {}
    source_path_by_paper_id: dict[str, str] = {}
    loaded_assessment_paths: set[str] = set()
    for assessment_path in assessment_paths:
        if not isinstance(assessment_path, str) or assessment_path in loaded_assessment_paths:
            continue
        loaded_assessment_paths.add(assessment_path)
        if assessment_path not in canonical_assessment_paths:
            errors.append(f"assessment source path is not canonical project-relative: {assessment_path!r}")
            continue
        source_path = resolve_project_path(resolved_root, assessment_path)
        if not source_path.is_file():
            errors.append(f"assessment source {assessment_path} is missing or not a file")
            continue
        try:
            assessment_source: object = read_json(source_path)
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            errors.append(f"assessment source {assessment_path} cannot be read: {error}")
            continue
        if not isinstance(assessment_source, Mapping):
            errors.append(f"assessment source {assessment_path} must contain an object")
            continue
        source_rows = assessment_source.get("assessments")
        if not isinstance(source_rows, list):
            errors.append(f"assessment source {assessment_path} field `assessments` must be a list")
            continue
        seen_source_paper_ids: set[str] = set()
        for index, source_assessment in enumerate(source_rows):
            source_label = f"assessment source {assessment_path} assessments[{index}]"
            if not isinstance(source_assessment, Mapping):
                errors.append(f"{source_label} must be an object")
                continue
            source_paper_id_value = source_assessment.get("paper_id")
            try:
                source_paper_id = validate_artifact_paper_id(source_paper_id_value)
            except ValueError:
                errors.append(f"{source_label} has invalid canonical paper_id {source_paper_id_value!r}")
                continue
            if source_paper_id in seen_source_paper_ids:
                errors.append(f"assessment source {assessment_path} repeats paper_id {source_paper_id!r}")
                continue
            seen_source_paper_ids.add(source_paper_id)
            prior_source_path = source_path_by_paper_id.get(source_paper_id)
            if prior_source_path is not None and prior_source_path != assessment_path:
                errors.append(
                    f"source paper_id {source_paper_id!r} appears in multiple assessment files: "
                    f"{prior_source_path} and {assessment_path}"
                )
            else:
                source_path_by_paper_id[source_paper_id] = assessment_path
            source_assessments_by_lineage[(assessment_path, source_paper_id)] = source_assessment

    max_selected = job.get("max_selected")
    selection_limit = (
        max_selected
        if (
            not isinstance(max_selected, bool)
            and isinstance(max_selected, int)
            and 1 <= max_selected <= 10
        )
        else None
    )
    if selection_limit is None:
        errors.append(f"{label} job max_selected must be an integer from 1 to 10")
    record_max_selected = record.get("max_selected")
    if (
        isinstance(record_max_selected, bool)
        or not isinstance(record_max_selected, int)
        or not 1 <= record_max_selected <= 10
    ):
        errors.append(f"{label} record max_selected must be an integer from 1 to 10")
    if record_max_selected != max_selected:
        errors.append(
            f"{label} has max_selected {record_max_selected!r}, expected {max_selected!r}"
        )
    for field in ("prior_angle_use", "portfolio_rationale"):
        value = record.get(field)
        if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
            errors.append(f"{label} has too-short field `{field}`")
            continue
        if _is_placeholder(value):
            errors.append(f"{label} has placeholder field `{field}`")

    candidate_source_path = resolve_project_path(root, candidate_path)
    try:
        candidates: object = read_json(candidate_source_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        errors.append(
            f"candidate pool {display_path(candidate_source_path, root)} cannot be read: {error}"
        )
        candidates = []
    if not isinstance(candidates, list) or not candidates:
        errors.append(
            f"candidate pool {display_path(candidate_source_path, root)} must contain a nonempty list"
        )
        candidates = []

    candidates_by_id: dict[str, Mapping[str, Any]] = {}
    candidate_assessments_by_id: dict[str, Mapping[str, Any]] = {}
    primary_lanes_by_id: dict[str, str] = {}
    advance_primary_lanes: set[str] = set()
    for index, candidate in enumerate(candidates):
        source_label = f"candidate pool item[{index}]"
        if not isinstance(candidate, Mapping):
            errors.append(f"{source_label} must be an object")
            continue
        paper_id_value = candidate.get("paper_id")
        try:
            paper_id = validate_artifact_paper_id(paper_id_value)
        except ValueError:
            errors.append(f"{source_label} has invalid canonical paper_id {paper_id_value!r}")
            continue
        if paper_id in candidates_by_id:
            errors.append(f"candidate pool has duplicate paper_id {paper_id!r}")
            continue
        candidates_by_id[paper_id] = candidate

        applied_assessment_path = candidate.get("applied_assessment_path")
        candidate_lineage_path: str | None = None
        if not isinstance(applied_assessment_path, str) or not applied_assessment_path.strip():
            errors.append(f"{source_label} has invalid applied_assessment_path")
        else:
            try:
                resolved_applied_assessment_path = resolve_project_path(
                    resolved_root, applied_assessment_path
                ).resolve()
            except (OSError, RuntimeError) as error:
                errors.append(
                    f"cannot resolve candidate assessment path {applied_assessment_path!r}: {error}"
                )
                resolved_applied_assessment_path = None
            if resolved_applied_assessment_path is None:
                canonical_applied_assessment_path = ""
            else:
                try:
                    canonical_applied_assessment_path = (
                        resolved_applied_assessment_path.relative_to(resolved_root).as_posix()
                    )
                except ValueError:
                    canonical_applied_assessment_path = ""
            if (
                applied_assessment_path != canonical_applied_assessment_path
                or canonical_applied_assessment_path not in canonical_assessment_paths
            ):
                errors.append(
                    f"{source_label} has noncanonical or unlisted applied_assessment_path "
                    f"{applied_assessment_path!r}"
                )
            else:
                candidate_lineage_path = canonical_applied_assessment_path

        candidate_queries = candidate.get("candidate_queries")
        if not _is_nonempty_unpadded_string_list(candidate_queries):
            errors.append(f"{source_label} has invalid candidate_queries")
        else:
            primary_lanes_by_id[paper_id] = candidate_queries[0]

        assessment = candidate.get("applied_assessment")
        if not isinstance(assessment, Mapping):
            errors.append(f"{source_label} applied_assessment must be an object")
            continue
        candidate_assessments_by_id[paper_id] = assessment
        if assessment.get("paper_id") != paper_id:
            errors.append(
                f"{source_label} nested applied_assessment paper_id must equal outer candidate paper_id"
            )
        if candidate_lineage_path is not None:
            source_assessment = source_assessments_by_lineage.get(
                (candidate_lineage_path, paper_id)
            )
            if source_assessment is None:
                errors.append(
                    f"{source_label} lineage has no source assessment for paper_id {paper_id!r}"
                )
            else:
                try:
                    assessment_fingerprint = json.dumps(
                        assessment,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                    )
                    source_fingerprint = json.dumps(
                        source_assessment,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                    )
                except TypeError:
                    assessment_fingerprint = None
                    source_fingerprint = None
                if (
                    assessment_fingerprint is None
                    or source_fingerprint is None
                    or assessment_fingerprint != source_fingerprint
                ):
                    errors.append(
                        f"{source_label} nested applied_assessment does not match assessment source lineage"
                    )
        outcome = assessment.get("outcome")
        if not isinstance(outcome, str) or outcome not in {"advance", "hold"}:
            errors.append(f"{source_label} applied_assessment has invalid outcome {outcome!r}")
        domain_lanes = assessment.get("domain_lanes")
        if not _is_nonempty_unpadded_string_list(domain_lanes):
            errors.append(f"{source_label} applied_assessment has invalid domain_lanes")
        ai_role = assessment.get("ai_role")
        if not isinstance(ai_role, str) or ai_role not in APPLIED_CANDIDATE_ASSESSMENT_ROLES:
            errors.append(f"{source_label} applied_assessment has invalid ai_role {ai_role!r}")
        if outcome == "advance" and paper_id in primary_lanes_by_id:
            advance_primary_lanes.add(primary_lanes_by_id[paper_id])

    selected_papers = record.get("selected_papers")
    if not isinstance(selected_papers, list) or not selected_papers:
        errors.append(f"{label} field `selected_papers` must be a nonempty list")
        selected_papers = []
    elif selection_limit is not None and len(selected_papers) > selection_limit:
        errors.append(
            f"{label} selected {len(selected_papers)} papers, expected at most {selection_limit}"
        )

    seen_paper_ids: set[str] = set()
    selected_primary_lanes: set[str] = set()
    selected_primary_lane_counts: dict[str, int] = {}
    selected_advance_ids: set[str] = set()
    selected_advance_count = 0
    selected_hold_count = 0
    for index, selected in enumerate(selected_papers):
        item_label = f"selected_papers[{index}]"
        if not isinstance(selected, Mapping):
            errors.append(f"{label} {item_label} must be an object")
            continue
        item_missing = APPLIED_CANDIDATE_SHORTLIST_ITEM_FIELDS - set(selected)
        item_extra = set(selected) - APPLIED_CANDIDATE_SHORTLIST_ITEM_FIELDS
        if item_missing:
            errors.append(f"{label} {item_label} is missing fields: {', '.join(sorted(item_missing))}")
        if item_extra:
            errors.append(f"{label} {item_label} has unexpected fields: {', '.join(sorted(item_extra))}")

        paper_id_value = selected.get("paper_id")
        try:
            paper_id = validate_artifact_paper_id(paper_id_value)
        except ValueError:
            errors.append(f"{label} {item_label} has invalid canonical paper_id {paper_id_value!r}")
            continue
        if paper_id in seen_paper_ids:
            errors.append(f"{label} repeats paper_id {paper_id!r}")
        seen_paper_ids.add(paper_id)
        candidate = candidates_by_id.get(paper_id)
        if candidate is None:
            errors.append(f"{label} {item_label} has unknown paper_id {paper_id!r}")
            continue
        assessment = candidate_assessments_by_id.get(paper_id)
        if selected.get("title") != candidate.get("title"):
            errors.append(f"{label} {item_label} title must exactly match the candidate pool")
        for field in (
            "title",
            "applied_workflow_summary",
            "applied_evidence_rationale",
            "selection_rationale",
            "expected_episode_value",
        ):
            value = selected.get(field)
            if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
                errors.append(f"{label} {item_label} has too-short field `{field}`")
                continue
            if _is_placeholder(value):
                errors.append(f"{label} {item_label} has placeholder field `{field}`")
        for field in ("research_score_estimate", "podcast_score_estimate"):
            value = selected.get(field)
            if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value <= 10:
                errors.append(f"{label} {item_label} has invalid 0-10 score `{field}`")
        selected_ai_role = selected.get("ai_role")
        if (
            not isinstance(selected_ai_role, str)
            or selected_ai_role not in APPLIED_CANDIDATE_ASSESSMENT_ROLES
        ):
            errors.append(f"{label} {item_label} has invalid ai_role {selected_ai_role!r}")
        episode_role = selected.get("episode_role")
        if (
            not isinstance(episode_role, str)
            or episode_role not in APPLIED_CANDIDATE_SHORTLIST_EPISODE_ROLES
        ):
            errors.append(f"{label} {item_label} has invalid episode_role")
        if assessment is None:
            continue
        if selected.get("domain_lanes") != assessment.get("domain_lanes"):
            errors.append(
                f"{label} {item_label} domain_lanes must exactly match the nested applied_assessment"
            )
        if selected.get("ai_role") != assessment.get("ai_role"):
            errors.append(
                f"{label} {item_label} ai_role must exactly match the nested applied_assessment"
            )
        selected_outcome = assessment.get("outcome")
        if selected_outcome == "hold":
            selected_hold_count += 1
        elif selected_outcome == "advance":
            selected_advance_count += 1
            selected_advance_ids.add(paper_id)
        primary_lane = primary_lanes_by_id.get(paper_id)
        if primary_lane is not None:
            selected_primary_lanes.add(primary_lane)
            selected_primary_lane_counts[primary_lane] = (
                selected_primary_lane_counts.get(primary_lane, 0) + 1
            )

    if selected_hold_count > 2:
        errors.append(
            f"{label} selected {selected_hold_count} hold papers, expected at most 2"
        )
    if selected_advance_count <= selected_hold_count:
        errors.append(
            f"{label} must select strictly more advance papers than hold papers"
        )
    diversity_antecedent_active = (
        len(advance_primary_lanes) >= 3 and len(selected_papers) >= 3
    )
    underdiverse_selection = len(selected_primary_lanes) < 3
    diversity_exception = record.get("diversity_exception")
    exception_used: bool | None = None
    if not isinstance(diversity_exception, Mapping):
        errors.append(f"{label} diversity_exception must be an object")
    else:
        exception_missing = (
            APPLIED_CANDIDATE_SHORTLIST_DIVERSITY_EXCEPTION_FIELDS
            - set(diversity_exception)
        )
        exception_extra = (
            set(diversity_exception)
            - APPLIED_CANDIDATE_SHORTLIST_DIVERSITY_EXCEPTION_FIELDS
        )
        if exception_missing:
            errors.append(
                f"{label} diversity_exception is missing fields: "
                f"{', '.join(sorted(exception_missing))}"
            )
        if exception_extra:
            errors.append(
                f"{label} diversity_exception has unexpected fields: "
                f"{', '.join(sorted(exception_extra))}"
            )
        raw_exception_used = diversity_exception.get("used")
        if not isinstance(raw_exception_used, bool):
            errors.append(f"{label} diversity_exception used must be a boolean")
        else:
            exception_used = raw_exception_used

        if exception_used is False:
            unused_exception = {
                "used": False,
                "omitted_advance_lanes": [],
                "stronger_selected_paper_ids": [],
                "rationale": "",
            }
            if dict(diversity_exception) != unused_exception:
                errors.append(
                    f"{label} unused diversity_exception must equal "
                    f"{unused_exception!r}"
                )
        elif exception_used is True:
            if not diversity_antecedent_active or not underdiverse_selection:
                errors.append(
                    f"{label} diversity_exception may be used only when the diversity "
                    "antecedent is active and selection spans fewer than 3 primary lanes"
                )

            expected_omitted_lanes = sorted(
                advance_primary_lanes - selected_primary_lanes
            )
            omitted_lanes = diversity_exception.get("omitted_advance_lanes")
            if omitted_lanes != expected_omitted_lanes:
                errors.append(
                    f"{label} diversity_exception omitted_advance_lanes must exactly equal "
                    f"{expected_omitted_lanes!r}"
                )

            stronger_ids = diversity_exception.get("stronger_selected_paper_ids")
            if not isinstance(stronger_ids, list) or not stronger_ids:
                errors.append(
                    f"{label} diversity_exception stronger_selected_paper_ids must be a nonempty list"
                )
            elif not all(
                _is_safe_artifact_paper_id(paper_id) for paper_id in stronger_ids
            ):
                errors.append(
                    f"{label} diversity_exception stronger_selected_paper_ids must contain canonical strings"
                )
            else:
                if len(stronger_ids) != len(set(stronger_ids)):
                    errors.append(
                        f"{label} diversity_exception stronger_selected_paper_ids must contain unique paper IDs"
                    )
                if not set(stronger_ids).issubset(seen_paper_ids):
                    errors.append(
                        f"{label} diversity_exception stronger_selected_paper_ids must contain only selected paper IDs"
                    )
                displacement_candidate_ids = {
                    paper_id
                    for paper_id in selected_advance_ids
                    if (
                        (primary_lane := primary_lanes_by_id.get(paper_id))
                        is not None
                        and selected_primary_lane_counts.get(primary_lane, 0) > 1
                    )
                }
                if not set(stronger_ids).issubset(displacement_candidate_ids):
                    errors.append(
                        f"{label} diversity_exception stronger_selected_paper_ids must identify "
                        "selected advance papers from overrepresented primary lanes"
                    )
                if diversity_antecedent_active and underdiverse_selection:
                    required_displacement_count = 3 - len(selected_primary_lanes)
                    valid_displacement_ids = set(stronger_ids).intersection(
                        displacement_candidate_ids
                    )
                    if len(valid_displacement_ids) < required_displacement_count:
                        errors.append(
                            f"{label} diversity_exception must name at least "
                            f"{required_displacement_count} unique valid displacement papers "
                            "to restore 3 primary lanes"
                        )

            exception_rationale = diversity_exception.get("rationale")
            if (
                not isinstance(exception_rationale, str)
                or len(exception_rationale.strip())
                < MIN_APPLIED_DIVERSITY_EXCEPTION_RATIONALE_CHARS
            ):
                errors.append(
                    f"{label} diversity_exception rationale must contain at least "
                    f"{MIN_APPLIED_DIVERSITY_EXCEPTION_RATIONALE_CHARS} characters"
                )
            elif _is_placeholder(exception_rationale):
                errors.append(f"{label} diversity_exception has placeholder rationale")
            if isinstance(exception_rationale, str):
                for omitted_lane in expected_omitted_lanes:
                    if omitted_lane not in exception_rationale:
                        errors.append(
                            f"{label} diversity_exception rationale must mention omitted "
                            f"advance lane {omitted_lane!r}"
                        )
                if isinstance(stronger_ids, list):
                    for stronger_id in stronger_ids:
                        if (
                            isinstance(stronger_id, str)
                            and stronger_id not in exception_rationale
                        ):
                            errors.append(
                                f"{label} diversity_exception rationale must mention stronger "
                                f"selected paper_id {stronger_id!r}"
                            )

    if diversity_antecedent_active and underdiverse_selection and exception_used is not True:
        errors.append(
            f"{label} selected papers must span at least 3 primary lanes or use a valid diversity_exception"
        )

    notable_rejected_themes = record.get("notable_rejected_themes")
    if not isinstance(notable_rejected_themes, list):
        errors.append(f"{label} field `notable_rejected_themes` must be a list")
    else:
        for theme in notable_rejected_themes:
            if not isinstance(theme, str) or not theme.strip():
                errors.append(
                    f"{label} notable_rejected_themes must contain nonempty strings"
                )
                break
            if _is_placeholder(theme):
                errors.append(f"{label} has placeholder item in `notable_rejected_themes`")
                break

    citations = record.get("citations")
    if not isinstance(citations, list):
        errors.append(f"{label} field `citations` must be a list")
        citations = []
    elif not all(isinstance(citation, str) and bool(citation.strip()) for citation in citations):
        errors.append(f"{label} citations must contain nonempty strings")
    for required_path in (candidate_path, *assessment_paths):
        if required_path not in citations:
            errors.append(f"{label} citations must include {required_path}")
    if record.get("missing_inputs") != []:
        errors.append(f"{label} missing_inputs must equal []")

    if errors:
        raise OutputValidationError(
            "Applied candidate shortlist output is not production-ready:\n- " + "\n- ".join(errors)
        )


def validate_applied_candidate_shortlist_file(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    if not output_path.is_file():
        problem = "is missing" if not output_path.exists() else "is not a file"
        raise OutputValidationError(
            "Applied candidate shortlist output is not production-ready:\n"
            f"- {display_path(output_path, root)} {problem}"
        )
    try:
        record = read_json(output_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Applied candidate shortlist output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    except (OSError, UnicodeError) as error:
        raise OutputValidationError(
            "Applied candidate shortlist output is not production-ready:\n"
            f"- {display_path(output_path, root)} cannot be read: {error}"
        ) from error
    if not isinstance(record, Mapping):
        raise OutputValidationError(
            "Applied candidate shortlist output is not production-ready:\n- output must be an object"
        )
    validate_applied_candidate_shortlist_record(job, record, root)


def validate_episode_selection_record(job: Mapping[str, object], record: Mapping[str, Any]) -> None:
    label = "Episode selection output"
    errors: list[str] = []
    missing = EPISODE_SELECTION_FIELDS - set(record)
    extra = set(record) - EPISODE_SELECTION_FIELDS
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")
    for field in ("episode_id", "title", "episode_type"):
        expected = job.get(field)
        if expected is not None and record.get(field) != expected:
            errors.append(f"{label} has {field} {record.get(field)!r}, expected {expected!r}")
    max_selected = job.get("max_selected")
    if not isinstance(max_selected, int):
        max_selected = 10
    if record.get("max_selected") != max_selected:
        errors.append(f"{label} has max_selected {record.get('max_selected')!r}, expected {max_selected!r}")
    review_paths = [str(path) for path in _job_items(job, "review_paths")]
    if record.get("review_paths") != review_paths:
        errors.append(f"{label} review_paths must match the job review_paths")
    value = record.get("selection_rationale")
    if not isinstance(value, str) or len(value.strip()) < MIN_ANGLE_RATIONALE_CHARS:
        errors.append(f"{label} has too-short field `selection_rationale`")

    paper_ids = {str(paper_id) for paper_id in _job_items(job, "paper_ids")}
    selected_papers = record.get("selected_papers")
    selected_ids: set[str] = set()
    if not isinstance(selected_papers, list) or not selected_papers:
        errors.append(f"{label} has empty field `selected_papers`")
        selected_papers = []
    elif len(selected_papers) > max_selected:
        errors.append(f"{label} selected {len(selected_papers)} papers, expected at most {max_selected}")
    for index, selected in enumerate(selected_papers):
        item_label = f"selected_papers[{index}]"
        if not isinstance(selected, Mapping):
            errors.append(f"{label} {item_label} must be an object")
            continue
        item_missing = EPISODE_SELECTION_ITEM_FIELDS - set(selected)
        item_extra = set(selected) - EPISODE_SELECTION_ITEM_FIELDS
        if item_missing:
            errors.append(f"{label} {item_label} is missing fields: {', '.join(sorted(item_missing))}")
        if item_extra:
            errors.append(f"{label} {item_label} has unexpected fields: {', '.join(sorted(item_extra))}")
        paper_id = str(selected.get("paper_id", ""))
        if paper_id not in paper_ids:
            errors.append(f"{label} {item_label} has unknown paper_id {paper_id!r}")
        if paper_id in selected_ids:
            errors.append(f"{label} repeats selected paper_id {paper_id!r}")
        selected_ids.add(paper_id)
        if selected.get("episode_role") not in EPISODE_SELECTION_ROLES:
            errors.append(f"{label} {item_label} has invalid episode_role")
        rationale = selected.get("selection_rationale")
        if not isinstance(rationale, str) or len(rationale.strip()) < MIN_SHORTLIST_TEXT_CHARS:
            errors.append(f"{label} {item_label} has too-short field `selection_rationale`")
        for field in ("research_score", "podcast_score"):
            score = selected.get(field)
            if isinstance(score, bool) or not isinstance(score, int | float) or not 0 <= score <= 10:
                errors.append(f"{label} {item_label} has invalid 0-10 score `{field}`")

    rejected_papers = record.get("rejected_papers")
    rejected_ids: set[str] = set()
    if not isinstance(rejected_papers, list):
        errors.append(f"{label} field `rejected_papers` must be a list")
        rejected_papers = []
    for index, rejected in enumerate(rejected_papers):
        item_label = f"rejected_papers[{index}]"
        if not isinstance(rejected, Mapping):
            errors.append(f"{label} {item_label} must be an object")
            continue
        item_missing = EPISODE_SELECTION_REJECTED_FIELDS - set(rejected)
        item_extra = set(rejected) - EPISODE_SELECTION_REJECTED_FIELDS
        if item_missing:
            errors.append(f"{label} {item_label} is missing fields: {', '.join(sorted(item_missing))}")
        if item_extra:
            errors.append(f"{label} {item_label} has unexpected fields: {', '.join(sorted(item_extra))}")
        paper_id = str(rejected.get("paper_id", ""))
        if paper_id not in paper_ids:
            errors.append(f"{label} {item_label} has unknown paper_id {paper_id!r}")
        if paper_id in rejected_ids:
            errors.append(f"{label} repeats rejected paper_id {paper_id!r}")
        rejected_ids.add(paper_id)
        rationale = rejected.get("rejection_rationale")
        if not isinstance(rationale, str) or len(rationale.strip()) < MIN_SHORTLIST_TEXT_CHARS:
            errors.append(f"{label} {item_label} has too-short field `rejection_rationale`")
    if selected_ids & rejected_ids:
        errors.append(f"{label} cannot both select and reject the same paper")
    if selected_ids | rejected_ids != paper_ids:
        missing_decisions = sorted(paper_ids - (selected_ids | rejected_ids))
        errors.append(f"{label} must select or reject every reviewed paper: {', '.join(missing_decisions)}")

    missing_inputs = record.get("missing_inputs")
    if not isinstance(missing_inputs, list) or missing_inputs:
        errors.append(f"{label} must have missing_inputs == []")
    citations = record.get("citations")
    if not isinstance(citations, list) or not citations:
        errors.append(f"{label} must cite local review inputs")
    else:
        for review_path in review_paths:
            if review_path not in {str(citation) for citation in citations}:
                errors.append(f"{label} citations must include {review_path}")
    if errors:
        raise OutputValidationError("Episode selection output is not production-ready:\n- " + "\n- ".join(errors))


def validate_episode_selection_file(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    if not output_path.exists():
        raise OutputValidationError(
            f"Episode selection output is not production-ready:\n- {display_path(output_path, root)} is missing"
        )
    try:
        record = read_json(output_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Episode selection output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    if not isinstance(record, Mapping):
        raise OutputValidationError("Episode selection output is not production-ready:\n- output must be an object")
    validate_episode_selection_record(job, record)


def validate_review_file(root: Path, paper_id: str) -> None:
    path = root / "data" / "reviews" / f"{paper_id}.json"
    label = display_path(path, root)
    if not path.exists():
        raise OutputValidationError(f"Review output is not production-ready:\n- {label} is missing")
    try:
        record = read_json(path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            f"Review output is not production-ready:\n- {label} is not valid JSON: {error}"
        ) from error
    validate_review_record(record, paper_id, label)


def validate_source_dossier_record(
    job: Mapping[str, object], output: Mapping[str, Any], root: Path | None = None
) -> None:
    project_root = root or Path.cwd()
    errors: list[str] = []
    missing = SOURCE_DOSSIER_FIELDS - set(output)
    extra = set(output) - SOURCE_DOSSIER_FIELDS
    if missing:
        errors.append(f"source dossier output is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"source dossier output has unexpected fields: {', '.join(sorted(extra))}")
    for field in ("episode_id", "title", "episode_type"):
        expected = job.get(field)
        if expected is not None and output.get(field) != expected:
            errors.append(f"source dossier output has {field} {output.get(field)!r}, expected {expected!r}")
    episode_angle = output.get("episode_angle")
    paper_ids = {str(paper_id) for paper_id in _job_items(job, "paper_ids")}
    if not isinstance(episode_angle, Mapping):
        errors.append("source dossier output episode_angle must be an object")
    else:
        missing_angle_fields = EPISODE_ANGLE_FIELDS - set(episode_angle)
        extra_angle_fields = set(episode_angle) - EPISODE_ANGLE_FIELDS
        if missing_angle_fields:
            errors.append(
                "source dossier output episode_angle is missing fields: "
                + ", ".join(sorted(missing_angle_fields))
            )
        if extra_angle_fields:
            errors.append(
                "source dossier output episode_angle has unexpected fields: "
                + ", ".join(sorted(extra_angle_fields))
            )
        lead_angle = episode_angle.get("lead_angle")
        if not isinstance(lead_angle, str) or len(lead_angle.strip()) < MIN_LEAD_ANGLE_CHARS:
            errors.append("source dossier output episode_angle lead_angle is too short")
        elif _is_placeholder(lead_angle):
            errors.append("source dossier output episode_angle lead_angle contains placeholder text")
        brief_summary = episode_angle.get("brief_summary")
        if not isinstance(brief_summary, str) or len(brief_summary.strip()) < MIN_ANGLE_SUMMARY_CHARS:
            errors.append("source dossier output episode_angle brief_summary is too short")
        elif _is_placeholder(brief_summary):
            errors.append("source dossier output episode_angle brief_summary contains placeholder text")
        selection_rationale = episode_angle.get("selection_rationale")
        if not isinstance(selection_rationale, str) or len(selection_rationale.strip()) < MIN_ANGLE_RATIONALE_CHARS:
            errors.append("source dossier output episode_angle selection_rationale is too short")
        elif _is_placeholder(selection_rationale):
            errors.append("source dossier output episode_angle selection_rationale contains placeholder text")
        if episode_angle.get("angle_reuse_decision") not in ANGLE_REUSE_DECISIONS:
            errors.append("source dossier output episode_angle angle_reuse_decision is invalid")
        for field in ("secondary_angles", "prior_episode_ids", "supporting_papers", "what_to_vary_next_time"):
            value = episode_angle.get(field)
            if not isinstance(value, list):
                errors.append(f"source dossier output episode_angle {field} must be a list")
                continue
            for item in value:
                if not isinstance(item, str):
                    errors.append(f"source dossier output episode_angle {field} has too-short item")
                    break
                if field == "prior_episode_ids" and not item.strip():
                    errors.append("source dossier output episode_angle prior_episode_ids has blank item")
                    break
                if field not in {"prior_episode_ids", "supporting_papers"} and len(item.strip()) < 8:
                    errors.append(f"source dossier output episode_angle {field} has too-short item")
                    break
                if _is_placeholder(item):
                    errors.append(f"source dossier output episode_angle {field} contains placeholder text")
                    break
        prior_episode_ids = episode_angle.get("prior_episode_ids")
        if isinstance(prior_episode_ids, list):
            try:
                history_rows = angle_history_rows(job)
            except ValueError as error:
                errors.append(f"source dossier job {error}")
                history_rows = []
            history_ids = {
                str(row.get("episode_id", "")).strip()
                for row in history_rows
                if str(row.get("episode_id", "")).strip()
            }
            cited_ids = {str(item).strip() for item in prior_episode_ids if str(item).strip()}
            if history_ids and not cited_ids:
                errors.append(
                    "source dossier output episode_angle prior_episode_ids must reference supplied history"
                )
            unknown_ids = sorted(cited_ids - history_ids)
            if unknown_ids:
                errors.append(
                    "source dossier output episode_angle has unknown prior episode_ids: "
                    + ", ".join(unknown_ids)
                )
        supporting_papers = episode_angle.get("supporting_papers")
        if isinstance(supporting_papers, list):
            if not supporting_papers:
                errors.append("source dossier output episode_angle supporting_papers must not be empty")
            unknown_supporting_papers = sorted(
                str(paper_id) for paper_id in supporting_papers if str(paper_id) not in paper_ids
            )
            if unknown_supporting_papers:
                errors.append(
                    "source dossier output episode_angle supporting_papers has unknown paper_ids: "
                    + ", ".join(unknown_supporting_papers)
                )
        what_to_vary_next_time = episode_angle.get("what_to_vary_next_time")
        if isinstance(what_to_vary_next_time, list) and not what_to_vary_next_time:
            errors.append("source dossier output episode_angle what_to_vary_next_time must not be empty")
    missing_inputs = output.get("missing_inputs")
    if not isinstance(missing_inputs, list) or missing_inputs:
        errors.append("source dossier output must have missing_inputs == []")
    recommended_upload_sources = output.get("recommended_upload_sources")
    if not isinstance(recommended_upload_sources, list):
        errors.append("source dossier output recommended_upload_sources must be a list")
    elif len(recommended_upload_sources) > 2:
        errors.append("source dossier output recommended_upload_sources must contain at most two sources")
    else:
        seen_upload_papers: set[str] = set()
        for index, source in enumerate(recommended_upload_sources):
            label = f"recommended_upload_sources[{index}]"
            if not isinstance(source, Mapping):
                errors.append(f"source dossier output {label} must be an object")
                continue
            allowed_fields = {"paper_id", "source_path", "source_type", "rationale"}
            missing_fields = allowed_fields - set(source)
            extra_fields = set(source) - allowed_fields
            if missing_fields:
                errors.append(f"source dossier output {label} is missing fields: {', '.join(sorted(missing_fields))}")
            if extra_fields:
                errors.append(f"source dossier output {label} has unexpected fields: {', '.join(sorted(extra_fields))}")
            paper_id = str(source.get("paper_id", ""))
            source_path = str(source.get("source_path", ""))
            source_type = source.get("source_type")
            rationale = source.get("rationale")
            if paper_id not in paper_ids:
                errors.append(f"source dossier output {label} has unknown paper_id {paper_id!r}")
            if paper_id in seen_upload_papers:
                errors.append(f"source dossier output {label} duplicates paper_id {paper_id!r}")
            seen_upload_papers.add(paper_id)
            expected_pdf_path = paper_pdf_relpath(paper_id)
            expected_markdown_path = paper_markdown_relpath(paper_id)
            if source_type == "paper_pdf":
                expected_path = expected_pdf_path
            elif source_type == "paper_markdown":
                expected_path = expected_markdown_path
            else:
                expected_path = ""
                errors.append(f"source dossier output {label} has invalid source_type {source_type!r}")
            if expected_path and source_path != expected_path:
                errors.append(f"source dossier output {label} source_path must be {expected_path!r}")
            if expected_path and not resolve_project_path(project_root, expected_path).exists():
                errors.append(f"source dossier output {label} source_path does not exist: {expected_path}")
            if not isinstance(rationale, str) or len(rationale.strip()) < MIN_UPLOAD_RATIONALE_CHARS:
                errors.append(f"source dossier output {label} rationale is too short")
            elif _is_placeholder(rationale):
                errors.append(f"source dossier output {label} rationale contains placeholder text")
    citations = output.get("citations")
    if not isinstance(citations, list) or not citations:
        errors.append("source dossier output must cite local review inputs")
    else:
        for review_path in _job_items(job, "review_paths"):
            if str(review_path) not in citations:
                errors.append(f"source dossier output does not cite {review_path}")
    dossier = output.get("research_dossier_markdown")
    if not isinstance(dossier, str) or len(dossier.strip()) < MIN_SOURCE_DOSSIER_CHARS:
        errors.append("source dossier output research_dossier_markdown is too short")
    elif _is_placeholder(dossier):
        errors.append("source dossier output research_dossier_markdown contains placeholder text")
    elif any(section not in dossier for section in SOURCE_DOSSIER_SECTIONS):
        errors.append("source dossier output is missing required NotebookLM dossier sections")
    if isinstance(dossier, str):
        for paper_id in _job_items(job, "paper_ids"):
            if str(paper_id) not in dossier:
                errors.append(f"source dossier output does not mention paper {paper_id}")
        folded_dossier = dossier.casefold()
        forbidden = ("speaker 1:", "speaker 2:", "\nhost:", "cold open:", "stage direction:")
        if folded_dossier.startswith("host:") or any(marker in folded_dossier for marker in forbidden):
            errors.append("source dossier output looks like narration or dialogue instead of source material")
    if errors:
        raise OutputValidationError("Source dossier output is not production-ready:\n- " + "\n- ".join(errors))


def validate_source_dossier_files(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    bundle_output_path = resolve_project_path(root, job["bundle_output_path"])
    if not output_path.exists():
        raise OutputValidationError(
            f"Source dossier output is not production-ready:\n- {display_path(output_path, root)} is missing"
        )
    if not bundle_output_path.exists():
        raise OutputValidationError(
            f"Source dossier output is not production-ready:\n- {display_path(bundle_output_path, root)} is missing"
        )
    try:
        output = read_json(output_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Source dossier output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    validate_source_dossier_record(job, output, root=root)
    dossier = output["research_dossier_markdown"]
    if bundle_output_path.read_text(encoding="utf-8") != dossier:
        raise GeneratedArtifactDriftError(
            "Source dossier output is not production-ready:\n"
            "- NotebookLM bundle differs from research_dossier_markdown; preserve or reconcile the manual edit"
        )
    angle_path = episode_angle_path(root, job)
    if not angle_path.exists():
        raise OutputValidationError(
            "Source dossier output is not production-ready:\n"
            f"- {display_path(angle_path, root)} is missing"
        )
    try:
        angle_record = read_json(angle_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Source dossier output is not production-ready:\n"
            f"- {display_path(angle_path, root)} is not valid JSON: {error}"
        ) from error
    expected_angle_record = build_episode_angle_record(root, job, output)
    if angle_record != expected_angle_record:
        raise GeneratedArtifactDriftError(
            "Source dossier output is not production-ready:\n"
            "- episode_angle.json differs from episode_angle; preserve or reconcile the manual edit"
        )
    try:
        validate_notebooklm_handoff(root, job)
    except RuntimeError as error:
        raise OutputValidationError(f"Source dossier output is not production-ready:\n- {error}") from error


def _research_idea_text_error(
    value: object,
    field: str,
    label: str,
    minimum: int = MIN_RESEARCH_IDEA_TEXT_CHARS,
) -> str | None:
    if not isinstance(value, str) or len(value.strip()) < minimum:
        return f"{label} has too-short field `{field}`"
    if _is_placeholder(value):
        return f"{label} has placeholder field `{field}`"
    return None


def _research_idea_citation_errors(value: object, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(value, list) or not value:
        return [f"{label} has empty field `citations`"]
    for item in value:
        if not isinstance(item, str) or len(item.strip()) < MIN_TRIAGE_LIST_ITEM_CHARS:
            errors.append(f"{label} has too-short item in `citations`")
            break
        if _is_placeholder(item):
            errors.append(f"{label} has placeholder item in `citations`")
            break
    return errors


def _research_idea_standalone_interest_error(value: object, label: str) -> str | None:
    if not isinstance(value, str):
        return None
    folded = re.sub(r"\s+", " ", value.casefold())
    for phrase in RESEARCH_IDEA_INTERNAL_JUSTIFICATION_PHRASES:
        if phrase in folded:
            return f"{label} justifies interest with internal episode framing"
    return None


def validate_research_ideas_record(
    job: Mapping[str, object], output: Mapping[str, Any], root: Path | None = None
) -> None:
    errors: list[str] = []
    missing = RESEARCH_IDEAS_FIELDS - set(output)
    extra = set(output) - RESEARCH_IDEAS_FIELDS
    if missing:
        errors.append(f"research ideas output is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"research ideas output has unexpected fields: {', '.join(sorted(extra))}")
    for field in ("episode_id", "title", "episode_type"):
        expected = job.get(field)
        if expected is not None and output.get(field) != expected:
            errors.append(f"research ideas output has {field} {output.get(field)!r}, expected {expected!r}")

    paper_ids = {str(paper_id) for paper_id in _job_items(job, "paper_ids")}
    ideas = output.get("ideas")
    if not isinstance(ideas, list) or not ideas:
        errors.append("research ideas output ideas must contain at least one idea")
    elif len(ideas) > 5:
        errors.append("research ideas output ideas must contain at most five ideas")
    else:
        for index, idea in enumerate(ideas):
            label = f"research ideas output ideas[{index}]"
            if not isinstance(idea, Mapping):
                errors.append(f"{label} must be an object")
                continue
            missing_fields = RESEARCH_IDEA_FIELDS - set(idea)
            extra_fields = set(idea) - RESEARCH_IDEA_FIELDS
            if missing_fields:
                errors.append(f"{label} is missing fields: {', '.join(sorted(missing_fields))}")
            if extra_fields:
                errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra_fields))}")
            for field, minimum in (
                ("title", MIN_RESEARCH_IDEA_TITLE_CHARS),
                ("research_question", MIN_RESEARCH_IDEA_TEXT_CHARS),
                ("scenario", MIN_RESEARCH_IDEA_TEXT_CHARS),
                ("why_it_is_interesting", MIN_RESEARCH_IDEA_TEXT_CHARS),
                ("serious_version", MIN_RESEARCH_IDEA_TEXT_CHARS),
                ("tractable_first_step", MIN_RESEARCH_IDEA_TEXT_CHARS),
            ):
                error = _research_idea_text_error(idea.get(field), field, label, minimum)
                if error:
                    errors.append(error)
            standalone_error = _research_idea_standalone_interest_error(idea.get("why_it_is_interesting"), label)
            if standalone_error:
                errors.append(standalone_error)
            seed_papers = idea.get("seed_papers")
            if not isinstance(seed_papers, list) or not seed_papers:
                errors.append(f"{label} has empty field `seed_papers`")
            else:
                unknown_seed_papers = sorted(
                    str(paper_id) for paper_id in seed_papers if str(paper_id) not in paper_ids
                )
                if unknown_seed_papers:
                    errors.append(f"{label} has unknown seed_papers: {', '.join(unknown_seed_papers)}")
            if idea.get("estimated_effort") not in RESEARCH_IDEA_EFFORTS:
                errors.append(f"{label} has invalid estimated_effort {idea.get('estimated_effort')!r}")
            if idea.get("project_shape") not in RESEARCH_IDEA_PROJECT_SHAPES:
                errors.append(f"{label} has invalid project_shape {idea.get('project_shape')!r}")
            if idea.get("priority") not in RESEARCH_IDEA_PRIORITIES:
                errors.append(f"{label} has invalid priority {idea.get('priority')!r}")
            errors.extend(_research_idea_citation_errors(idea.get("citations"), label))

    missing_inputs = output.get("missing_inputs")
    if not isinstance(missing_inputs, list) or missing_inputs:
        errors.append("research ideas output must have missing_inputs == []")
    citations = output.get("citations")
    if not isinstance(citations, list) or not citations:
        errors.append("research ideas output must cite local source dossier inputs")
    else:
        required_citations = [
            str(job.get("bundle_output_path", "")),
            *[str(path) for path in _job_items(job, "review_paths")],
        ]
        for citation in required_citations:
            if citation and citation not in citations:
                errors.append(f"research ideas output does not cite {citation}")
    if errors:
        raise OutputValidationError("Research ideas output is not production-ready:\n- " + "\n- ".join(errors))


def validate_research_ideas_files(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    markdown_path = research_ideas_markdown_path_for_job(root, job)
    if not output_path.exists():
        raise OutputValidationError(
            f"Research ideas output is not production-ready:\n- {display_path(output_path, root)} is missing"
        )
    if not markdown_path.exists():
        raise OutputValidationError(
            f"Research ideas output is not production-ready:\n- {display_path(markdown_path, root)} is missing"
        )
    try:
        output = read_json(output_path)
    except json.JSONDecodeError as error:
        raise OutputValidationError(
            "Research ideas output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    if not isinstance(output, Mapping):
        raise OutputValidationError(
            "Research ideas output is not production-ready:\n"
            f"- {display_path(output_path, root)} must contain an object"
        )
    validate_research_ideas_record(job, output, root=root)


def validate_job_output(root: Path, job: Mapping[str, object]) -> None:
    kind = str(job.get("kind", ""))
    if kind == "applied_candidate_assessment":
        validate_applied_candidate_assessment_file(root, job)
    elif kind == "applied_candidate_shortlist":
        validate_applied_candidate_shortlist_file(root, job)
    elif kind == "candidate_shortlist":
        validate_candidate_shortlist_file(root, job)
    elif kind == "episode_selection":
        validate_episode_selection_file(root, job)
    elif kind == "review":
        validate_review_file(root, str(job["paper_id"]))
    elif kind == "source_dossier":
        validate_source_dossier_files(root, job)
    elif kind == "memory_card_selection":
        try:
            validate_memory_card_selection_file(root, job)
        except MemoryCardSelectionError as error:
            raise OutputValidationError(str(error)) from error
    elif kind == "research_ideas":
        validate_research_ideas_files(root, job)
    elif kind == "promote_memory":
        output_path = resolve_project_path(root, job["output_path"])
        if not output_path.exists():
            raise OutputValidationError(
                f"Memory update output is not production-ready:\n- {display_path(output_path, root)} is missing"
            )
        try:
            output = read_json(output_path)
        except json.JSONDecodeError as error:
            raise OutputValidationError(
                "Memory update output is not production-ready:\n"
                f"- {display_path(output_path, root)} is not valid JSON: {error}"
            ) from error
        try:
            validate_memory_update_record(job, output, root=root)
        except MemoryValidationError as error:
            raise OutputValidationError(str(error)) from error
    else:
        raise UnsupportedJobKindError(f"Unsupported job kind for output validation: {kind!r}")
