import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.memory.cards import memory_cards_dir, parse_card_frontmatter, slugify_tag

MAX_CARD_INDEX_SUMMARY_CHARS = 420
MEMORY_SELECTION_CONFIDENCES = {"low", "medium", "high"}
MEMORY_CARD_SELECTION_FIELDS = {
    "episode_id",
    "title",
    "episode_type",
    "selected_cards",
    "rejected_cards",
    "missing_lens_candidates",
    "citations",
    "missing_inputs",
}
MEMORY_CARD_SELECTION_SELECTED_FIELDS = {"card_id", "card_path", "reason", "confidence"}
MEMORY_CARD_SELECTION_REJECTED_FIELDS = {"card_id", "card_path", "reason"}
MEMORY_CARD_SELECTION_MISSING_LENS_FIELDS = {"proposed_label", "reason"}
MIN_MEMORY_SELECTION_REASON_CHARS = 24


class MemoryCardSelectionError(RuntimeError):
    pass


@dataclass(frozen=True)
class MemoryCardIndexEntry:
    card_id: str
    card_path: str
    card_type: str
    tags: list[str]
    aliases: list[str]
    one_line: str
    use_when: list[str]
    do_not_use_when: list[str]
    review_questions: list[str]

    def to_prompt_dict(self) -> dict[str, object]:
        return {
            "card_id": self.card_id,
            "card_path": self.card_path,
            "type": self.card_type,
            "tags": self.tags,
            "aliases": self.aliases,
            "one_line": self.one_line,
            "use_when": self.use_when,
            "do_not_use_when": self.do_not_use_when,
            "review_questions": self.review_questions,
        }


def memory_card_selection_path_for_job(root: Path, job: Mapping[str, object]) -> Path | None:
    selection_path = job.get("memory_card_selection_path")
    if not selection_path:
        return None
    return resolve_project_path(root, selection_path)


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list | tuple):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _object_list(value: object) -> list[object]:
    if not isinstance(value, list | tuple):
        return []
    return list(value)


def _section(markdown: str, heading: str) -> str:
    match = re.search(rf"^{re.escape(heading)}\s*$", markdown, flags=re.MULTILINE)
    if not match:
        return ""
    start = match.end()
    next_heading = re.search(r"^##\s+", markdown[start:], flags=re.MULTILINE)
    end = start + next_heading.start() if next_heading else len(markdown)
    return markdown[start:end].strip()


def _first_sentence(text: str, max_chars: int = MAX_CARD_INDEX_SUMMARY_CHARS) -> str:
    compact = " ".join(text.split())
    if not compact:
        return ""
    sentence_match = re.search(r"(?<=[.!?])\s+", compact)
    summary = compact[: sentence_match.start()].strip() if sentence_match else compact
    if len(summary) <= max_chars:
        return summary
    return summary[:max_chars].rsplit(" ", 1)[0].rstrip() + "..."


def _frontmatter_text(frontmatter: Mapping[str, Any], key: str) -> str:
    value = frontmatter.get(key)
    return str(value).strip() if isinstance(value, str) else ""


def _frontmatter_list(frontmatter: Mapping[str, Any], key: str) -> list[str]:
    return _string_list(frontmatter.get(key))


def _index_entry_from_card(root: Path, path: Path) -> MemoryCardIndexEntry:
    text = path.read_text(encoding="utf-8")
    frontmatter = parse_card_frontmatter(text)
    relative_path = display_path(path, root)
    card_type = str(frontmatter.get("type") or path.parent.name)
    card_id = str(frontmatter.get("id") or path.stem)
    reusable = _section(text, "## Reusable Framing")
    one_line = _frontmatter_text(frontmatter, "one_line") or _first_sentence(reusable or text)
    use_when = _frontmatter_list(frontmatter, "use_when")
    if not use_when and one_line:
        use_when = [one_line]
    do_not_use_when = _frontmatter_list(frontmatter, "do_not_use_when")
    review_questions = _frontmatter_list(frontmatter, "review_questions")
    if not review_questions and reusable:
        review_questions = [_first_sentence(reusable)]
    return MemoryCardIndexEntry(
        card_id=slugify_tag(card_id),
        card_path=relative_path,
        card_type=card_type,
        tags=[slugify_tag(tag) for tag in _frontmatter_list(frontmatter, "tags")],
        aliases=_frontmatter_list(frontmatter, "aliases"),
        one_line=one_line,
        use_when=use_when,
        do_not_use_when=do_not_use_when,
        review_questions=review_questions,
    )


def build_memory_card_index(root: Path, card_paths: list[object] | None = None) -> list[MemoryCardIndexEntry]:
    if card_paths is None:
        cards_root = memory_cards_dir(root)
        paths = sorted(cards_root.glob("*/*.md")) if cards_root.exists() else []
    else:
        paths = [resolve_project_path(root, path) for path in card_paths]
    entries: list[MemoryCardIndexEntry] = []
    for path in paths:
        if path.is_file():
            entries.append(_index_entry_from_card(root, path))
    entries.sort(key=lambda entry: (entry.card_type, entry.card_id))
    return entries


def job_card_paths(job: Mapping[str, object]) -> list[object]:
    value = job.get("candidate_card_paths", [])
    if not isinstance(value, list | tuple):
        return []
    return list(value)


def render_memory_card_index(root: Path, card_paths: list[object] | None = None) -> str:
    entries = [entry.to_prompt_dict() for entry in build_memory_card_index(root, card_paths)]
    if not entries:
        return "[]"
    return json.dumps(entries, indent=2, ensure_ascii=False)


def selected_memory_cards(root: Path, job: Mapping[str, object]) -> list[tuple[dict[str, Any], Path, str]]:
    selection_path = memory_card_selection_path_for_job(root, job)
    if selection_path is None or not selection_path.exists():
        return []
    record = read_json(selection_path)
    if not isinstance(record, Mapping):
        return []
    selected = record.get("selected_cards")
    if not isinstance(selected, list):
        return []
    cards: list[tuple[dict[str, Any], Path, str]] = []
    seen: set[str] = set()
    for raw in selected:
        if not isinstance(raw, Mapping):
            continue
        card_path = str(raw.get("card_path", ""))
        if not card_path or card_path in seen:
            continue
        resolved = resolve_project_path(root, card_path)
        if not resolved.is_file():
            continue
        seen.add(card_path)
        cards.append((dict(raw), resolved, resolved.read_text(encoding="utf-8")))
    return cards


def _shape_errors(
    value: object,
    *,
    fields: set[str],
    label: str,
) -> list[str]:
    if not isinstance(value, Mapping):
        return [f"{label} must be an object"]
    errors: list[str] = []
    missing = fields - set(value)
    extra = set(value) - fields
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")
    return errors


def validate_memory_card_selection_record(
    job: Mapping[str, object],
    output: Mapping[str, Any],
    root: Path,
) -> None:
    errors: list[str] = []
    missing = MEMORY_CARD_SELECTION_FIELDS - set(output)
    extra = set(output) - MEMORY_CARD_SELECTION_FIELDS
    if missing:
        errors.append(f"memory card selection output is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"memory card selection output has unexpected fields: {', '.join(sorted(extra))}")
    for field in ("episode_id", "title", "episode_type"):
        expected = job.get(field)
        if expected is not None and output.get(field) != expected:
            errors.append(f"memory card selection output has {field} {output.get(field)!r}, expected {expected!r}")

    known_cards = {
        entry.card_path: entry
        for entry in build_memory_card_index(root, job_card_paths(job))
    }
    selected = output.get("selected_cards")
    selected_paths: set[str] = set()
    if not isinstance(selected, list):
        errors.append("memory card selection output selected_cards must be a list")
        selected = []
    elif len(selected) > 5:
        errors.append("memory card selection output selected_cards may contain at most five cards")
    for index, item in enumerate(selected):
        label = f"selected_cards[{index}]"
        errors.extend(_shape_errors(item, fields=MEMORY_CARD_SELECTION_SELECTED_FIELDS, label=label))
        if not isinstance(item, Mapping):
            continue
        card_path = str(item.get("card_path", ""))
        card_id = str(item.get("card_id", ""))
        entry = known_cards.get(card_path)
        if entry is None:
            errors.append(f"{label} has unknown card_path {card_path!r}")
        elif entry.card_id != slugify_tag(card_id):
            errors.append(f"{label} card_id {card_id!r} does not match {card_path!r}")
        if card_path in selected_paths:
            errors.append(f"memory card selection output repeats selected card_path {card_path!r}")
        selected_paths.add(card_path)
        if item.get("confidence") not in MEMORY_SELECTION_CONFIDENCES:
            errors.append(f"{label} has invalid confidence {item.get('confidence')!r}")
        reason = item.get("reason")
        if not isinstance(reason, str) or len(reason.strip()) < MIN_MEMORY_SELECTION_REASON_CHARS:
            errors.append(f"{label} reason is too short")

    rejected = output.get("rejected_cards")
    rejected_paths: set[str] = set()
    if not isinstance(rejected, list):
        errors.append("memory card selection output rejected_cards must be a list")
        rejected = []
    for index, item in enumerate(rejected):
        label = f"rejected_cards[{index}]"
        errors.extend(_shape_errors(item, fields=MEMORY_CARD_SELECTION_REJECTED_FIELDS, label=label))
        if not isinstance(item, Mapping):
            continue
        card_path = str(item.get("card_path", ""))
        card_id = str(item.get("card_id", ""))
        entry = known_cards.get(card_path)
        if entry is None:
            errors.append(f"{label} has unknown card_path {card_path!r}")
        elif entry.card_id != slugify_tag(card_id):
            errors.append(f"{label} card_id {card_id!r} does not match {card_path!r}")
        if card_path in rejected_paths:
            errors.append(f"memory card selection output repeats rejected card_path {card_path!r}")
        rejected_paths.add(card_path)
        reason = item.get("reason")
        if not isinstance(reason, str) or len(reason.strip()) < MIN_MEMORY_SELECTION_REASON_CHARS:
            errors.append(f"{label} reason is too short")
    overlap = selected_paths & rejected_paths
    if overlap:
        errors.append(f"memory card selection output both selects and rejects: {', '.join(sorted(overlap))}")

    missing_lenses = output.get("missing_lens_candidates")
    if not isinstance(missing_lenses, list):
        errors.append("memory card selection output missing_lens_candidates must be a list")
        missing_lenses = []
    elif len(missing_lenses) > 3:
        errors.append("memory card selection output missing_lens_candidates may contain at most three items")
    for index, item in enumerate(missing_lenses):
        label = f"missing_lens_candidates[{index}]"
        errors.extend(_shape_errors(item, fields=MEMORY_CARD_SELECTION_MISSING_LENS_FIELDS, label=label))
        if not isinstance(item, Mapping):
            continue
        for field in ("proposed_label", "reason"):
            value = item.get(field)
            if not isinstance(value, str) or len(value.strip()) < MIN_MEMORY_SELECTION_REASON_CHARS:
                errors.append(f"{label} {field} is too short")

    missing_inputs = output.get("missing_inputs")
    if not isinstance(missing_inputs, list) or missing_inputs:
        errors.append("memory card selection output must have missing_inputs == []")
    citations = output.get("citations")
    if not isinstance(citations, list):
        errors.append("memory card selection output citations must be a list")
        citations = []
    citation_text = {str(citation) for citation in citations}
    for review_path in _object_list(job.get("review_paths", [])):
        if str(review_path) not in citation_text:
            errors.append(f"memory card selection output citations must include {review_path}")
    for card_path in selected_paths:
        if card_path not in citation_text:
            errors.append(f"memory card selection output citations must include selected card {card_path}")
    if errors:
        raise MemoryCardSelectionError(
            "Memory card selection output is not production-ready:\n- " + "\n- ".join(errors)
        )


def validate_memory_card_selection_file(root: Path, job: Mapping[str, object]) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    if not output_path.exists():
        raise MemoryCardSelectionError(
            f"Memory card selection output is not production-ready:\n- {display_path(output_path, root)} is missing"
        )
    try:
        output = read_json(output_path)
    except json.JSONDecodeError as error:
        raise MemoryCardSelectionError(
            "Memory card selection output is not production-ready:\n"
            f"- {display_path(output_path, root)} is not valid JSON: {error}"
        ) from error
    if not isinstance(output, Mapping):
        raise MemoryCardSelectionError(
            "Memory card selection output is not production-ready:\n- output must be an object"
        )
    validate_memory_card_selection_record(job, output, root)
