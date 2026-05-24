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
    return f"""Suggest research ideas inspired by one Paper Radio episode.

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

Read the dossier and reviews as raw material for research taste, not as a to-do list for repairing the
papers. Look for ideas that would still be interesting if the original paper disappeared from the room.
Good ideas can be quick probes, focused projects, or ambitious directions.

Do not exile ambitious ideas. If the high-value question is "does this sparse-attention idea survive inside a
real serving stack?" or "do authoring controls create false confidence for real users?", keep it as a main
idea. Mark it as large or ambitious, then give a tractable first step. The first step is an entry point, not a
reason to shrink the idea into something bland.

Use the episode material as a launchpad. A strong idea may:
- move from a paper result into a deployment setting, user workflow, policy process, engineering stack, or
  social institution;
- turn a paper's hidden assumption into a scenario where the assumption has consequences;
- ask what would happen if the paper's mechanism became a product default, governance rule, interface control,
  scientific instrument, or operational dependency;
- connect two papers through a shared pressure point without merely summarizing either one.

Avoid filler ideas that only annotate claims, relabel missing baselines, rerun ablations, expand a benchmark,
or perform the authors' methodological cleanup. Those can be useful only when they open a bigger question
about deployment, incentives, interfaces, measurement, policy, or scientific practice.

Avoid internal justifications. Do not say an idea is interesting because it helps Paper Radio, future episodes,
listeners, podcast framing, or editorial language. Say why it matters as research, analysis, design, policy,
evaluation, or conceptual work.

For each primary idea:
- title: memorable but specific.
- seed_papers: paper IDs from this episode that motivate the idea.
- research_question: the standalone question or hypothesis.
- scenario: the concrete setting, artifact, deployment context, or toy world where the idea becomes real.
- why_it_is_interesting: why this matters as a standalone research or analysis idea, not because it helps an episode.
- serious_version: the full valuable version of the idea, even if it is larger than a quick follow-up.
- tractable_first_step: the first slice to try without pretending the big version is unimportant.
- project_shape: quick_probe, focused_project, or ambitious_direction.
- estimated_effort: tiny, small, medium, or large.
- priority: primary or secondary.
- citations: local paths from the dossier or review inputs that support the idea.

Top-level citations must include `{bundle_output_path}` and every review input path used.
Set missing_inputs to [] when the dossier and embedded reviews above are present.
Return only JSON matching the schema.
"""
