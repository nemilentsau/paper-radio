from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import schema_path_for_kind
from paper_radio.prompts.common import embedded_file, embedded_review_inputs, prompt_text


def build_research_ideas_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    paper_ids = "\n".join(f"- {prompt_text(paper_id)}" for paper_id in job.get("paper_ids", []))
    review_paths = "\n".join(f"- {prompt_text(path)}" for path in job.get("review_paths", []))
    source_output_path = prompt_text(job.get("source_output_path", ""))
    bundle_output_path = prompt_text(job["bundle_output_path"])
    research_ideas_markdown_path = prompt_text(job["research_ideas_markdown_path"])
    source_output = embedded_file(source_output_path, root) if source_output_path else ""
    source_dossier = embedded_file(bundle_output_path, root)
    embedded_reviews = embedded_review_inputs(job, root)
    return f"""Suggest small research follow-up ideas for one Paper Radio episode.

Job ID: {job["job_id"]}
Episode ID: {job["episode_id"]}
Title: {job["title"]}
Episode type: {job.get("episode_type", "unknown")}
Required schema: {schema_path_for_kind(job["kind"])}
Research ideas markdown sidecar: {research_ideas_markdown_path}

Papers:
{paper_ids}

Review inputs:
{review_paths}

Source dossier JSON:

{source_output}

NotebookLM research dossier:

{source_dossier}

Embedded review JSON inputs:

{embedded_reviews}

Write small, interesting, non-obvious follow-ups a curious researcher or lightweight research agent could pursue.
Prioritize sharp takes, toy probes, audits, taxonomies, conceptual bridges, dataset-reading exercises, and
one-to-three day experiments. The ideas should be independently interesting outside Paper Radio. It is fine
if a future episode can use an idea, but do not justify the idea by saying it helps Paper Radio, listeners,
future episodes, podcast framing, or editorial language.

Do not make the main ideas about fixing the papers' missing baselines, running their ablations, expanding
their benchmark, or doing the authors' methodological cleanup for them. You may mention those gaps only as
launch points for a different angle.

Example of the desired shape, not a reusable label: for a paper on medical LLM ethics value profiles,
"LLM philosophy-to-policy" means a compact follow-up that asks how abstract ethics values become concrete
institutional policy defaults. A small next step could be: pick three clinical governance contexts, map which
value trade-off becomes the default recommendation rule in each, and identify where model rigidity would
change policy. That is good because it makes a conceptual bridge legible and testable; it is not good merely
because it would make an episode segment easier.

Prefer ideas like that: compact, legible, useful on their own, and not just "rerun the paper with better
baselines." If an idea is genuinely interesting but would turn into a months-long project, put it in
backlog_ideas and explain why it is deprioritized.

For each primary idea:
- title: memorable but specific.
- seed_papers: paper IDs from this episode that motivate the idea.
- angle: the non-trivial take or bridge.
- concrete_followup: the small thing to actually do next.
- why_it_is_interesting: why this matters as a standalone research or analysis idea, not because it helps an episode.
- why_not_just_fixing_the_paper: explain how this differs from patching the original paper's methods.
- estimated_effort: tiny, small, or medium.
- priority: primary or secondary.
- citations: local paths from the dossier or review inputs that support the idea.

Top-level citations must include `{bundle_output_path}` and every review input path used.
Set missing_inputs to [] when the dossier and embedded reviews above are present.
Return only JSON matching the schema.
"""
