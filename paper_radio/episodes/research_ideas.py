from collections.abc import Mapping
from pathlib import Path
from typing import Any

from paper_radio.core.paths import resolve_project_path


def research_ideas_markdown_path_for_job(root: Path, job: Mapping[str, object]) -> Path:
    explicit_path = job.get("research_ideas_markdown_path")
    if explicit_path:
        return resolve_project_path(root, explicit_path)
    output_path = resolve_project_path(root, job["output_path"])
    return output_path.with_suffix(".md")


def _string_items(value: object) -> list[str]:
    if not isinstance(value, list | tuple):
        return []
    return [str(item) for item in value if str(item)]


def render_research_ideas_markdown(job: Mapping[str, object], output: Mapping[str, Any]) -> str:
    ideas = output.get("ideas", [])
    if not isinstance(ideas, list):
        ideas = []
    backlog_ideas = output.get("backlog_ideas", [])
    if not isinstance(backlog_ideas, list):
        backlog_ideas = []
    lines = [
        "# Research Ideas",
        "",
        "## Episode",
        "",
        f"- Episode ID: {output.get('episode_id', job.get('episode_id', ''))}",
        f"- Title: {output.get('title', job.get('title', ''))}",
        f"- Episode type: {output.get('episode_type', job.get('episode_type', 'unknown'))}",
        "",
        "## Small Follow-Up Ideas",
        "",
    ]
    for index, item in enumerate(ideas, start=1):
        if not isinstance(item, Mapping):
            continue
        seed_papers = ", ".join(f"`{paper_id}`" for paper_id in _string_items(item.get("seed_papers", [])))
        citations = "\n".join(f"  - `{citation}`" for citation in _string_items(item.get("citations", [])))
        lines.extend(
            [
                f"### {index}. {item.get('title', 'Untitled idea')}",
                "",
                f"- Seed papers: {seed_papers}",
                f"- Priority: {item.get('priority', '')}",
                f"- Estimated effort: {item.get('estimated_effort', '')}",
                f"- Angle: {item.get('angle', '')}",
                f"- Concrete follow-up: {item.get('concrete_followup', '')}",
                f"- Why it is interesting: {item.get('why_it_is_interesting', '')}",
                f"- Not just fixing the paper: {item.get('why_not_just_fixing_the_paper', '')}",
                "- Citations:",
                citations or "  - No citations recorded.",
                "",
            ]
        )
    if backlog_ideas:
        lines.extend(["## Backlog Ideas", ""])
        for index, item in enumerate(backlog_ideas, start=1):
            if not isinstance(item, Mapping):
                continue
            seed_papers = ", ".join(f"`{paper_id}`" for paper_id in _string_items(item.get("seed_papers", [])))
            citations = "\n".join(f"  - `{citation}`" for citation in _string_items(item.get("citations", [])))
            lines.extend(
                [
                    f"### {index}. {item.get('title', 'Untitled backlog idea')}",
                    "",
                    f"- Seed papers: {seed_papers}",
                    f"- Why deprioritized: {item.get('why_deprioritized', '')}",
                    "- Citations:",
                    citations or "  - No citations recorded.",
                    "",
                ]
            )
    top_level_citations = "\n".join(f"- `{citation}`" for citation in _string_items(output.get("citations", [])))
    lines.extend(["## Local Provenance", "", top_level_citations or "- No citations recorded.", ""])
    return "\n".join(lines)


def write_research_ideas_generated_artifacts(
    root: Path,
    job: Mapping[str, object],
    output: Mapping[str, Any],
) -> bool:
    if str(job.get("kind", "")) != "research_ideas":
        return False
    markdown_path = research_ideas_markdown_path_for_job(root, job)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown = render_research_ideas_markdown(job, output)
    if markdown_path.exists() and markdown_path.read_text(encoding="utf-8") == markdown:
        return True
    markdown_path.write_text(markdown, encoding="utf-8")
    return True
