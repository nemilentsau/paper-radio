import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any

from paper_radio.experiments.order_artifacts import ArmArtifactIndex
from paper_radio.experiments.order_inputs import sha256_file

HISTORICAL_SHORTLIST = Path("data/triage/shortlists/2026-07-10/arxiv.json")
HISTORICAL_EPISODE = Path("episodes/2026-07-10/01_frontier_ml_roundup")
_ADJUDICATION_FIELDS = {
    "control_vs_historical_major_reversal_paper_ids",
    "control_vs_shuffled_major_reversal_paper_ids",
    "control_vs_historical_same_dossier_argument",
    "control_vs_shuffled_same_dossier_argument",
    "notes",
}
_SCORE_FIELDS = ("research_score", "podcast_score", "overclaim_score")
_TEXT_FIELDS = ("one_line_claim", "strongest_point", "weakest_point", "verdict")
_LIST_FIELDS = ("positive_signals", "red_flags", "missing_baselines", "missing_ablations")


@dataclass(frozen=True)
class HumanAdjudication:
    control_vs_historical_major_reversal_paper_ids: tuple[str, ...]
    control_vs_shuffled_major_reversal_paper_ids: tuple[str, ...]
    control_vs_historical_same_dossier_argument: bool
    control_vs_shuffled_same_dossier_argument: bool
    notes: str

    def to_dict(self) -> dict[str, object]:
        return {
            "control_vs_historical_major_reversal_paper_ids": list(
                self.control_vs_historical_major_reversal_paper_ids
            ),
            "control_vs_shuffled_major_reversal_paper_ids": list(
                self.control_vs_shuffled_major_reversal_paper_ids
            ),
            "control_vs_historical_same_dossier_argument": self.control_vs_historical_same_dossier_argument,
            "control_vs_shuffled_same_dossier_argument": self.control_vs_shuffled_same_dossier_argument,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class HistoricalReference:
    shortlist_paper_ids: tuple[str, ...]
    episode_paper_ids: tuple[str, ...]
    review_paths: dict[str, str]
    source_hashes: dict[str, dict[str, str]]
    episode_roles: dict[str, str]
    episode_angle_path: str
    dossier_path: str


def set_metrics(left: list[str], right: list[str]) -> dict[str, object]:
    left_set = set(left)
    right_set = set(right)
    intersection = sorted(left_set & right_set)
    union = sorted(left_set | right_set)
    return {
        "left_count": len(left_set),
        "right_count": len(right_set),
        "intersection": intersection,
        "union": union,
        "left_only": sorted(left_set - right_set),
        "right_only": sorted(right_set - left_set),
        "overlap_count": len(intersection),
        "jaccard": len(intersection) / len(union) if union else 1.0,
        "exact_match": left_set == right_set,
    }


def position_metrics(left: list[str], right: list[str]) -> list[dict[str, object]]:
    left_positions = {paper_id: index for index, paper_id in enumerate(left)}
    right_positions = {paper_id: index for index, paper_id in enumerate(right)}
    return [
        {
            "paper_id": paper_id,
            "left_position": left_positions[paper_id],
            "right_position": right_positions[paper_id],
            "absolute_delta": abs(left_positions[paper_id] - right_positions[paper_id]),
        }
        for paper_id in sorted(set(left_positions) & set(right_positions))
    ]


def _read_object(path: Path, label: str) -> dict[str, Any]:
    try:
        loaded: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"{label} is not readable JSON: {error}") from error
    if not isinstance(loaded, dict):
        raise ValueError(f"{label} must be a JSON object")
    return loaded


def _selected_ids(record: dict[str, Any], label: str) -> tuple[str, ...]:
    selected = record.get("selected_papers")
    if not isinstance(selected, list) or not selected:
        raise ValueError(f"{label} selected_papers must be a nonempty list")
    paper_ids: list[str] = []
    for item in selected:
        if not isinstance(item, dict) or not isinstance(item.get("paper_id"), str):
            raise ValueError(f"{label} selected_papers must contain paper_id objects")
        paper_ids.append(str(item["paper_id"]))
    return tuple(paper_ids)


def _manifest_ids(record: dict[str, Any]) -> tuple[str, ...]:
    value = record.get("paper_ids")
    if not isinstance(value, list) or not value or not all(isinstance(item, str) for item in value):
        raise ValueError("historical manifest paper_ids must be a nonempty string list")
    return tuple(str(item) for item in value)


def _role_map(path: Path) -> dict[str, str]:
    record = _read_object(path, "episode selection")
    selected = record.get("selected_papers")
    if not isinstance(selected, list):
        return {}
    roles: dict[str, str] = {}
    for item in selected:
        if isinstance(item, dict) and isinstance(item.get("paper_id"), str):
            roles[str(item["paper_id"])] = str(item.get("episode_role") or "")
    return roles


def load_historical_reference(root: Path) -> HistoricalReference:
    shortlist = _read_object(root / HISTORICAL_SHORTLIST, "historical shortlist")
    shortlist_ids = _selected_ids(shortlist, "historical shortlist")
    episode_root = root / HISTORICAL_EPISODE
    manifest = _read_object(episode_root / "manifest.json", "historical episode manifest")
    episode_ids = _manifest_ids(manifest)
    angle_path = episode_root / "episode_angle.json"
    dossier_path = episode_root / "notebooklm_bundle/research_dossier.md"
    if not angle_path.is_file() or not dossier_path.is_file():
        raise ValueError("historical angle and dossier must exist")
    selection_path = episode_root / "episode_selection.json"
    roles = _role_map(selection_path) if selection_path.is_file() else {}
    review_paths: dict[str, str] = {}
    source_hashes: dict[str, dict[str, str]] = {}
    for paper_id in shortlist_ids:
        review = root / "data/reviews" / f"{paper_id}.json"
        if review.is_file():
            review_paths[paper_id] = review.relative_to(root).as_posix()
        pdf = root / "data/papers/pdfs" / f"{paper_id}.pdf"
        fulltext = root / "data/papers/fulltext" / f"{paper_id}.txt"
        if pdf.is_file() and fulltext.is_file():
            source_hashes[paper_id] = {"pdf": sha256_file(pdf), "fulltext": sha256_file(fulltext)}
    return HistoricalReference(
        shortlist_paper_ids=shortlist_ids,
        episode_paper_ids=episode_ids,
        review_paths=review_paths,
        source_hashes=source_hashes,
        episode_roles=roles,
        episode_angle_path=angle_path.relative_to(root).as_posix(),
        dossier_path=dossier_path.relative_to(root).as_posix(),
    )


def _normalized(value: object) -> str:
    return " ".join(str(value or "").split())


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if isinstance(item, str)]


def _score(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def compare_reviews(
    left_root: Path,
    left_index: ArmArtifactIndex,
    right_root: Path,
    right_index: ArmArtifactIndex,
) -> dict[str, object]:
    shared_ids = sorted(set(left_index.reviewed_paper_ids) & set(right_index.reviewed_paper_ids))
    source_confounded: list[str] = []
    papers: list[dict[str, object]] = []
    score_deltas: dict[str, list[float]] = {field: [] for field in _SCORE_FIELDS}
    for paper_id in shared_ids:
        left_source = left_index.source_hashes.get(paper_id)
        right_source = right_index.source_hashes.get(paper_id)
        source_match = bool(left_source) and left_source == right_source
        if not source_match:
            source_confounded.append(paper_id)
        left_review = _read_object(left_root / left_index.review_paths[paper_id], f"left review {paper_id}")
        right_review = _read_object(right_root / right_index.review_paths[paper_id], f"right review {paper_id}")
        scores: dict[str, object] = {}
        for field in _SCORE_FIELDS:
            left_score = _score(left_review.get(field))
            right_score = _score(right_review.get(field))
            delta = abs(left_score - right_score) if left_score is not None and right_score is not None else None
            scores[field] = {"left": left_score, "right": right_score, "absolute_delta": delta}
            if source_match and delta is not None:
                score_deltas[field].append(delta)
        texts: dict[str, object] = {}
        for field in _TEXT_FIELDS:
            left_text = str(left_review.get(field) or "")
            right_text = str(right_review.get(field) or "")
            texts[field] = {
                "left": left_text,
                "right": right_text,
                "exact_match": left_text == right_text,
                "normalized_match": _normalized(left_text) == _normalized(right_text),
            }
        lists: dict[str, object] = {}
        for field in _LIST_FIELDS:
            left_values = set(_string_list(left_review.get(field)))
            right_values = set(_string_list(right_review.get(field)))
            lists[field] = {
                "left": sorted(left_values),
                "right": sorted(right_values),
                "added": sorted(right_values - left_values),
                "removed": sorted(left_values - right_values),
                "exact_match": left_values == right_values,
            }
        papers.append(
            {
                "paper_id": paper_id,
                "source_match": source_match,
                "scores": scores,
                "replication_interest": {
                    "left": left_review.get("replication_interest"),
                    "right": right_review.get("replication_interest"),
                    "exact_match": left_review.get("replication_interest")
                    == right_review.get("replication_interest"),
                },
                "texts": texts,
                "lists": lists,
            }
        )
    return {
        "shared_paper_ids": shared_ids,
        "source_confounded_paper_ids": source_confounded,
        "median_abs_research_score_delta": median(score_deltas["research_score"])
        if score_deltas["research_score"]
        else None,
        "median_abs_podcast_score_delta": median(score_deltas["podcast_score"])
        if score_deltas["podcast_score"]
        else None,
        "median_abs_overclaim_score_delta": median(score_deltas["overclaim_score"])
        if score_deltas["overclaim_score"]
        else None,
        "papers": papers,
    }


def _historical_index(root: Path, reference: HistoricalReference) -> ArmArtifactIndex:
    return ArmArtifactIndex(
        arm_name="historical",
        arm_root=str(root.resolve()),
        valid=True,
        invalid_reasons=(),
        shortlist_paper_ids=reference.shortlist_paper_ids,
        reviewed_paper_ids=tuple(sorted(reference.review_paths)),
        episode_paper_ids=reference.episode_paper_ids,
        file_hashes={},
        source_hashes=reference.source_hashes,
        review_paths=reference.review_paths,
        usage={},
    )


def _pair_text(left: object, right: object) -> dict[str, object]:
    left_text = str(left or "")
    right_text = str(right or "")
    return {
        "left": left_text,
        "right": right_text,
        "exact_match": left_text == right_text,
        "normalized_match": _normalized(left_text) == _normalized(right_text),
    }


def _pair_list(left: object, right: object) -> dict[str, object]:
    left_values = set(_string_list(left))
    right_values = set(_string_list(right))
    return {
        "left": sorted(left_values),
        "right": sorted(right_values),
        "added": sorted(right_values - left_values),
        "removed": sorted(left_values - right_values),
        "exact_match": left_values == right_values,
    }


def _markdown_sections(path: Path) -> dict[str, dict[str, object]]:
    sections: dict[str, list[str]] = {"preamble": []}
    current = "preamble"
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.startswith("## "):
            current = _normalized(line.removeprefix("## "))
            sections.setdefault(current, [])
        sections[current].append(line)
    return {
        name: {
            "sha256": hashlib.sha256("".join(lines).encode()).hexdigest(),
            "characters": len("".join(lines)),
        }
        for name, lines in sorted(sections.items())
    }


def _editorial_comparison(
    left_root: Path,
    left_angle_path: Path,
    left_dossier_path: Path,
    right_root: Path,
    right_angle_path: Path,
    right_dossier_path: Path,
) -> dict[str, object]:
    left_angle = _read_object(left_root / left_angle_path, "left episode angle")
    right_angle = _read_object(right_root / right_angle_path, "right episode angle")
    return {
        "lead_angle": _pair_text(left_angle.get("lead_angle"), right_angle.get("lead_angle")),
        "supporting_papers": _pair_list(
            left_angle.get("supporting_papers"), right_angle.get("supporting_papers")
        ),
        "angle_reuse_decision": _pair_text(
            left_angle.get("angle_reuse_decision"), right_angle.get("angle_reuse_decision")
        ),
        "prior_episode_ids": _pair_list(left_angle.get("prior_episode_ids"), right_angle.get("prior_episode_ids")),
        "secondary_angles": _pair_list(left_angle.get("secondary_angles"), right_angle.get("secondary_angles")),
        "brief_summary": _pair_text(left_angle.get("brief_summary"), right_angle.get("brief_summary")),
        "selection_rationale": _pair_text(
            left_angle.get("selection_rationale"), right_angle.get("selection_rationale")
        ),
        "what_to_vary_next_time": _pair_list(
            left_angle.get("what_to_vary_next_time"), right_angle.get("what_to_vary_next_time")
        ),
        "dossier_sections": {
            "left": _markdown_sections(left_root / left_dossier_path),
            "right": _markdown_sections(right_root / right_dossier_path),
        },
    }


def _episode_roles(left: dict[str, str], right: dict[str, str]) -> dict[str, object]:
    shared = sorted(set(left) & set(right))
    rows = [
        {
            "paper_id": paper_id,
            "left": left[paper_id],
            "right": right[paper_id],
            "exact_match": left[paper_id] == right[paper_id],
        }
        for paper_id in shared
    ]
    return {"shared_paper_ids": shared, "agreement_count": sum(bool(row["exact_match"]) for row in rows), "rows": rows}


def build_comparison(
    control_root: Path,
    control_index: ArmArtifactIndex,
    treatment_root: Path,
    treatment_index: ArmArtifactIndex,
    historical_root: Path,
) -> dict[str, object]:
    historical = load_historical_reference(historical_root)
    historical_index = _historical_index(historical_root, historical)
    control_treatment_reviews = compare_reviews(
        control_root, control_index, treatment_root, treatment_index
    )
    control_historical_reviews = compare_reviews(
        control_root, control_index, historical_root, historical_index
    )
    treatment_confounded = control_treatment_reviews["source_confounded_paper_ids"]
    historical_confounded = control_historical_reviews["source_confounded_paper_ids"]
    if not isinstance(treatment_confounded, list) or not isinstance(historical_confounded, list):
        raise AssertionError("review comparison source confounds must be lists")
    confounds = [
        f"control_vs_treatment source mismatch: {paper_id}"
        for paper_id in treatment_confounded
    ]
    confounds.extend(
        f"control_vs_historical source mismatch: {paper_id}"
        for paper_id in historical_confounded
    )
    episode_relative = Path("episodes/2026-07-10/01_frontier_ml_roundup")
    control_roles = _role_map(control_root / episode_relative / "episode_selection.json")
    treatment_roles = _role_map(treatment_root / episode_relative / "episode_selection.json")
    historical_angle = Path(historical.episode_angle_path)
    historical_dossier = Path(historical.dossier_path)
    control_angle = episode_relative / "episode_angle.json"
    control_dossier = episode_relative / "notebooklm_bundle/research_dossier.md"
    return {
        "valid": control_index.valid and treatment_index.valid,
        "invalid_reasons": {
            "control": list(control_index.invalid_reasons),
            "treatment": list(treatment_index.invalid_reasons),
        },
        "comparison_confounds": confounds,
        "shortlist": {
            "control_vs_treatment": set_metrics(
                list(control_index.shortlist_paper_ids), list(treatment_index.shortlist_paper_ids)
            ),
            "control_vs_historical": set_metrics(
                list(control_index.shortlist_paper_ids), list(historical.shortlist_paper_ids)
            ),
            "control_vs_treatment_positions": position_metrics(
                list(control_index.shortlist_paper_ids), list(treatment_index.shortlist_paper_ids)
            ),
            "control_vs_historical_positions": position_metrics(
                list(control_index.shortlist_paper_ids), list(historical.shortlist_paper_ids)
            ),
        },
        "reviews": {
            "control_vs_treatment": control_treatment_reviews,
            "control_vs_historical": control_historical_reviews,
        },
        "episode": {
            "control_vs_treatment": set_metrics(
                list(control_index.episode_paper_ids), list(treatment_index.episode_paper_ids)
            ),
            "control_vs_historical": set_metrics(
                list(control_index.episode_paper_ids), list(historical.episode_paper_ids)
            ),
            "control_vs_treatment_roles": _episode_roles(control_roles, treatment_roles),
            "control_vs_historical_roles": _episode_roles(control_roles, historical.episode_roles),
        },
        "editorial": {
            "control_vs_treatment": _editorial_comparison(
                control_root,
                control_angle,
                control_dossier,
                treatment_root,
                control_angle,
                control_dossier,
            ),
            "control_vs_historical": _editorial_comparison(
                control_root,
                control_angle,
                control_dossier,
                historical_root,
                historical_angle,
                historical_dossier,
            ),
        },
        "usage": {
            "control": json.loads(json.dumps(control_index.usage)),
            "treatment": json.loads(json.dumps(treatment_index.usage)),
        },
    }


def _adjudication_ids(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f"{field} must be a list of nonempty paper IDs")
    normalized = tuple(str(item).strip() for item in value)
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"{field} must not contain duplicate paper IDs")
    return normalized


def load_adjudication(path: Path) -> HumanAdjudication:
    record = _read_object(path, "adjudication")
    actual_fields = set(record)
    if actual_fields != _ADJUDICATION_FIELDS:
        raise ValueError(
            f"adjudication fields must exactly equal {sorted(_ADJUDICATION_FIELDS)}, got {sorted(actual_fields)}"
        )
    for field in (
        "control_vs_historical_same_dossier_argument",
        "control_vs_shuffled_same_dossier_argument",
    ):
        if not isinstance(record[field], bool):
            raise ValueError(f"{field} must be a boolean")
    notes = str(record["notes"])
    if len("".join(notes.split())) < 20:
        raise ValueError("adjudication notes must contain at least 20 non-whitespace characters")
    return HumanAdjudication(
        control_vs_historical_major_reversal_paper_ids=_adjudication_ids(
            record["control_vs_historical_major_reversal_paper_ids"],
            "control_vs_historical_major_reversal_paper_ids",
        ),
        control_vs_shuffled_major_reversal_paper_ids=_adjudication_ids(
            record["control_vs_shuffled_major_reversal_paper_ids"],
            "control_vs_shuffled_major_reversal_paper_ids",
        ),
        control_vs_historical_same_dossier_argument=record[
            "control_vs_historical_same_dossier_argument"
        ],
        control_vs_shuffled_same_dossier_argument=record[
            "control_vs_shuffled_same_dossier_argument"
        ],
        notes=notes,
    )


def _comparison_group(comparison: dict[str, object], category: str, pairing: str) -> dict[str, Any]:
    category_value = comparison.get(category)
    if not isinstance(category_value, dict) or not isinstance(category_value.get(pairing), dict):
        raise ValueError(f"comparison is missing {category}.{pairing}")
    group = category_value[pairing]
    assert isinstance(group, dict)
    return group


def _validate_adjudication_ids(
    comparison: dict[str, object], adjudication: HumanAdjudication
) -> None:
    pairings = (
        (
            "control_vs_historical",
            adjudication.control_vs_historical_major_reversal_paper_ids,
        ),
        (
            "control_vs_treatment",
            adjudication.control_vs_shuffled_major_reversal_paper_ids,
        ),
    )
    for pairing, paper_ids in pairings:
        group = _comparison_group(comparison, "reviews", pairing)
        shared = set(str(item) for item in group.get("shared_paper_ids", []))
        unknown = sorted(set(paper_ids) - shared)
        if unknown:
            raise ValueError(f"adjudication {pairing} contains unknown paper IDs: {', '.join(unknown)}")


def _stable_pair(comparison: dict[str, object], pairing: str, reversals: tuple[str, ...]) -> bool:
    shortlist = _comparison_group(comparison, "shortlist", pairing)
    episode = _comparison_group(comparison, "episode", pairing)
    reviews = _comparison_group(comparison, "reviews", pairing)
    research_delta = reviews.get("median_abs_research_score_delta")
    podcast_delta = reviews.get("median_abs_podcast_score_delta")
    return (
        int(shortlist.get("overlap_count", 0)) >= 8
        and int(episode.get("overlap_count", 0)) >= 6
        and isinstance(research_delta, int | float)
        and not isinstance(research_delta, bool)
        and float(research_delta) <= 0.5
        and isinstance(podcast_delta, int | float)
        and not isinstance(podcast_delta, bool)
        and float(podcast_delta) <= 0.5
        and not _has_multiple_large_score_moves(reviews)
        and not reversals
    )


def _has_multiple_large_score_moves(reviews: dict[str, Any]) -> bool:
    moved_paper_ids: set[str] = set()
    papers = reviews.get("papers")
    if not isinstance(papers, list):
        return False
    for paper in papers:
        if not isinstance(paper, dict) or not isinstance(paper.get("paper_id"), str):
            continue
        scores = paper.get("scores")
        if not isinstance(scores, dict):
            continue
        for field in ("research_score", "podcast_score"):
            score = scores.get(field)
            delta = score.get("absolute_delta") if isinstance(score, dict) else None
            if isinstance(delta, int | float) and not isinstance(delta, bool) and float(delta) > 1.0:
                moved_paper_ids.add(str(paper["paper_id"]))
                break
    return len(moved_paper_ids) >= 2


def classify_experiment(
    comparison: dict[str, object],
    adjudication: HumanAdjudication | None,
) -> str:
    if comparison.get("valid") is not True:
        return "invalid"
    if adjudication is None:
        return "pending_human_review"
    _validate_adjudication_ids(comparison, adjudication)
    confounds = comparison.get("comparison_confounds")
    if isinstance(confounds, list) and confounds:
        return "inconclusive"
    if not _stable_pair(
        comparison,
        "control_vs_historical",
        adjudication.control_vs_historical_major_reversal_paper_ids,
    ):
        return "inconclusive"
    shortlist = _comparison_group(comparison, "shortlist", "control_vs_treatment")
    episode = _comparison_group(comparison, "episode", "control_vs_treatment")
    if shortlist.get("exact_match") is True and episode.get("exact_match") is True:
        return "exact_recovery"
    if _stable_pair(
        comparison,
        "control_vs_treatment",
        adjudication.control_vs_shuffled_major_reversal_paper_ids,
    ):
        return "operationally_stable"
    return "materially_order_sensitive"


def _markdown_metric(label: str, group: dict[str, Any]) -> str:
    return (
        f"- {label}: overlap {group.get('overlap_count')}; "
        f"Jaccard {group.get('jaccard', 'not available')}; exact {group.get('exact_match')}"
    )


def render_comparison_markdown(
    comparison: dict[str, object],
    adjudication: HumanAdjudication | None,
) -> str:
    classification = classify_experiment(comparison, adjudication)
    shortlist_treatment = _comparison_group(comparison, "shortlist", "control_vs_treatment")
    shortlist_history = _comparison_group(comparison, "shortlist", "control_vs_historical")
    episode_treatment = _comparison_group(comparison, "episode", "control_vs_treatment")
    episode_history = _comparison_group(comparison, "episode", "control_vs_historical")
    reviews = _comparison_group(comparison, "reviews", "control_vs_treatment")
    lines = [
        "# Frontier Candidate-Order Robustness Comparison",
        "",
        f"Classification: `{classification}`",
        "",
        "## Shortlist stability",
        "",
        _markdown_metric("Control vs shuffled", shortlist_treatment),
        _markdown_metric("Control vs historical", shortlist_history),
        "",
        "## Final episode stability",
        "",
        _markdown_metric("Control vs shuffled", episode_treatment),
        _markdown_metric("Control vs historical", episode_history),
        "",
        "## Review stability",
        "",
        f"- Median research-score delta: {reviews.get('median_abs_research_score_delta')}",
        f"- Median podcast-score delta: {reviews.get('median_abs_podcast_score_delta')}",
        "- source-confounded papers: "
        + (", ".join(str(item) for item in reviews.get("source_confounded_paper_ids", [])) or "none"),
        "",
    ]
    for paper in reviews.get("papers", []):
        if not isinstance(paper, dict):
            continue
        texts = paper.get("texts")
        verdict = texts.get("verdict") if isinstance(texts, dict) else None
        lines.extend([f"### {paper.get('paper_id')}", ""])
        if isinstance(verdict, dict):
            lines.extend(
                [
                    f"Control verdict: {verdict.get('left', '')}",
                    "",
                    f"Shuffled verdict: {verdict.get('right', '')}",
                    "",
                ]
            )
    lines.extend(["## Editorial stability", ""])
    editorial = comparison.get("editorial")
    if isinstance(editorial, dict):
        for pairing in ("control_vs_treatment", "control_vs_historical"):
            group = editorial.get(pairing)
            if isinstance(group, dict) and isinstance(group.get("lead_angle"), dict):
                angle = group["lead_angle"]
                lines.append(f"- {pairing} lead angle: {angle.get('left')} | {angle.get('right')}")
    lines.extend(
        [
            "",
            "## Usage",
            "",
            "```json",
            json.dumps(comparison.get("usage", {}), indent=2, sort_keys=True),
            "```",
            "",
        ]
    )
    if adjudication is None:
        lines.extend(["## Human review", "", "Pending. No final stability claim is made.", ""])
    else:
        lines.extend(
            [
                "## Human review",
                "",
                "- Control vs historical reversals: "
                f"{list(adjudication.control_vs_historical_major_reversal_paper_ids)}",
                f"- Control vs shuffled reversals: {list(adjudication.control_vs_shuffled_major_reversal_paper_ids)}",
                "- Control vs historical same dossier argument: "
                f"{adjudication.control_vs_historical_same_dossier_argument}",
                "- Control vs shuffled same dossier argument: "
                f"{adjudication.control_vs_shuffled_same_dossier_argument}",
                "",
                adjudication.notes,
                "",
            ]
        )
    return "\n".join(lines)


def _replace_path(source: Path, destination: Path) -> None:
    source.replace(destination)


def write_output_pair_atomic(
    output_dir: Path,
    contents: Mapping[str, bytes],
    *,
    replace: Callable[[Path, Path], None] = _replace_path,
) -> None:
    required_names = {"comparison.json", "comparison.md"}
    if set(contents) != required_names:
        raise ValueError(f"comparison output names must exactly equal {sorted(required_names)}")
    parent = output_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    if output_dir.is_symlink() or (output_dir.exists() and not output_dir.is_dir()):
        raise ValueError("comparison output path must be a directory, not a file or symlink")
    staging = Path(tempfile.mkdtemp(dir=parent, prefix=f".{output_dir.name}.staging-"))
    backup = Path(tempfile.mkdtemp(dir=parent, prefix=f".{output_dir.name}.backup-"))
    backup.rmdir()
    moved_existing = False
    try:
        for name in sorted(contents):
            path = staging / name
            with path.open("wb") as handle:
                handle.write(contents[name])
                handle.flush()
                os.fsync(handle.fileno())
        if output_dir.exists():
            replace(output_dir, backup)
            moved_existing = True
        try:
            replace(staging, output_dir)
        except Exception:
            if moved_existing:
                replace(backup, output_dir)
                moved_existing = False
            raise
        if moved_existing:
            shutil.rmtree(backup)
            moved_existing = False
    finally:
        if staging.exists():
            shutil.rmtree(staging)
        if backup.exists() and not moved_existing:
            shutil.rmtree(backup)


def write_comparison_outputs(
    output_dir: Path,
    comparison: dict[str, object],
    adjudication: HumanAdjudication | None,
) -> tuple[Path, Path]:
    classification = classify_experiment(comparison, adjudication)
    payload = json.loads(json.dumps(comparison))
    payload["classification"] = classification
    payload["adjudication"] = adjudication.to_dict() if adjudication is not None else None
    json_bytes = (
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode()
    markdown_bytes = render_comparison_markdown(comparison, adjudication).encode()
    write_output_pair_atomic(
        output_dir,
        {"comparison.json": json_bytes, "comparison.md": markdown_bytes},
    )
    return output_dir / "comparison.json", output_dir / "comparison.md"
