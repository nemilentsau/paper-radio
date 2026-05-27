import re
from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path

from paper_radio.core.paths import resolve_project_path
from paper_radio.memory.selection import selected_memory_cards

MAX_MEMORY_CONTEXT_CHARS = 8000
RECENT_DOSSIER_LIMIT = 2
RECENT_DOSSIER_DAYS = 14


def _safe_read(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _body_without_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        parts = text.split("---\n", 2)
        if len(parts) == 3:
            return parts[2].strip()
    return text.strip()


def _extract_section(markdown: str, heading: str, max_chars: int = 900) -> str:
    pattern = re.compile(rf"^{re.escape(heading)}\s*$", re.MULTILINE)
    match = pattern.search(markdown)
    if not match:
        return ""
    start = match.end()
    next_heading = re.search(r"^##\s+", markdown[start:], re.MULTILINE)
    end = start + next_heading.start() if next_heading else len(markdown)
    return markdown[start:end].strip()[:max_chars].strip()


def _episode_date_from_path(path: Path) -> date | None:
    parts = path.parts
    for part in parts:
        try:
            return date.fromisoformat(part)
        except ValueError:
            continue
    return None


def _current_episode_date(job: Mapping[str, object]) -> date | None:
    for key in ("bundle_output_path", "episode_manifest_path", "output_path"):
        value = job.get(key)
        if value:
            parsed = _episode_date_from_path(Path(str(value)))
            if parsed:
                return parsed
    return None


def _recent_dossiers(root: Path, job: Mapping[str, object]) -> list[str]:
    current_bundle = resolve_project_path(root, job.get("bundle_output_path", ""))
    current_date = _current_episode_date(job)
    if current_date is None:
        current_date = date.today()
    earliest = current_date - timedelta(days=RECENT_DOSSIER_DAYS)
    blocks: list[tuple[date, str]] = []
    for path in sorted((root / "episodes").glob("*/*/notebooklm_bundle/research_dossier.md")):
        if path.resolve() == current_bundle.resolve():
            continue
        episode_date = _episode_date_from_path(path)
        if episode_date is None or episode_date < earliest or episode_date > current_date:
            continue
        markdown = _safe_read(path)
        thesis = _extract_section(markdown, "## Concise Thesis")
        verdict = _extract_section(markdown, "## Verdict For The Listener")
        if not thesis and not verdict:
            continue
        rel = path.relative_to(root).as_posix()
        blocks.append((episode_date, f"### {rel}\n\nConcise Thesis:\n{thesis}\n\nVerdict:\n{verdict}".strip()))
    blocks.sort(key=lambda item: item[0], reverse=True)
    return [block for _, block in blocks[:RECENT_DOSSIER_LIMIT]]


def build_memory_context(
    root: Path | None,
    job: Mapping[str, object],
    max_chars: int = MAX_MEMORY_CONTEXT_CHARS,
) -> str:
    if root is None:
        return "No project root was provided, so no prior memory was retrieved."
    selected_cards = selected_memory_cards(root, job)
    lines: list[str] = [
        "Memory is framing guidance, not evidence. Current paper sources and review records remain controlling.",
        "",
        "## Selected Durable Cards",
    ]
    if not selected_cards:
        lines.append("No durable memory cards were selected for this episode.")
    else:
        for selection, path, text in selected_cards:
            relative_path = path.relative_to(root).as_posix()
            reason = str(selection.get("reason", "")).strip()
            confidence = str(selection.get("confidence", "")).strip()
            lines.append(f"### {relative_path} (confidence: {confidence or 'unknown'})")
            if reason:
                lines.append(f"Selection reason: {reason}")
            lines.append(_body_without_frontmatter(text)[:1600].strip())
    lines.extend(["", "## Recent Working Memory"])
    recent_blocks = _recent_dossiers(root, job)
    if not recent_blocks:
        lines.append("No recent prior episode dossiers were found in the last 14 days.")
    else:
        lines.extend(recent_blocks)
    context = "\n\n".join(lines).strip()
    if len(context) > max_chars:
        return context[:max_chars].rsplit("\n", 1)[0].strip() + "\n\n[Memory context truncated to budget.]"
    return context
