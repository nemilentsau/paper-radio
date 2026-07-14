from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import schema_path_for_kind
from paper_radio.episodes.angles import angle_history_rows, render_angle_history_context
from paper_radio.memory.context import build_memory_context
from paper_radio.prompts.common import embedded_review_inputs, prompt_text


def build_source_dossier_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    paper_ids = "\n".join(f"- {prompt_text(paper_id)}" for paper_id in job.get("paper_ids", []))
    review_paths = "\n".join(f"- {prompt_text(path)}" for path in job.get("review_paths", []))
    embedded_reviews = embedded_review_inputs(job, root)
    angle_history_context = render_angle_history_context(angle_history_rows(job))
    memory_context = build_memory_context(root, job)
    return f"""Write one factual NotebookLM source dossier for a Paper Radio episode.

Job ID: {job["job_id"]}
Episode ID: {job["episode_id"]}
Title: {job["title"]}
Episode type: {job.get("episode_type", "unknown")}
Required schema: {schema_path_for_kind(job["kind"])}
NotebookLM dossier markdown output: {job["bundle_output_path"]}

Papers:
{paper_ids}

Review inputs to read:
{review_paths}

Embedded review JSON inputs:

{embedded_reviews}

Series angle history:

{angle_history_context}

Memory context for this episode:

{memory_context}

Use the memory context only as framing guidance. Current paper sources and current review records remain the evidence.
If no durable card matched, do not force a weak analogy.

Before writing the dossier, compare the current review records with the series angle history. Choose the most
honest, specific, and podcast-worthy lead angle for this batch. Reusing a prior lead angle is allowed when the
current papers genuinely deepen, update, sharpen, or resolve it. Do not invent novelty for its own sake, and do
not mechanically avoid an angle because it appeared before. Rotate only when the current batch offers a stronger
alternative than continuity.

Return an episode_angle object:
- lead_angle: one compact editorial frame for this episode.
- brief_summary: a short episode-summary paragraph around that angle.
- secondary_angles: recurring or supporting angles present in this batch.
- angle_reuse_decision: one of reuse, extend, rotate, or hybrid.
- prior_episode_ids: exact IDs from the supplied history that this angle reuses, extends, contrasts with, or
  intentionally rotates away from. When history exists, return at least one relevant ID. Use [] only when the
  history section explicitly says that no prior episode angle history exists.
- selection_rationale: why this lead angle is more honest than the alternatives for this batch.
- supporting_papers: paper IDs that most strongly support the selected angle.
- what_to_vary_next_time: compact guidance for future episode planning; this is not a ban on reuse.

NotebookLM will generate the conversational audio. Do not write dialogue, speaker names, stage directions,
banter, cold opens, finished narration, or host patter.

The research_dossier_markdown should be factual, compact, and opinionated. Use these top-level Markdown
sections in this order:
- ## Episode Metadata
- ## Why These Papers Are Grouped
- ## Concise Thesis
- ## Per-Paper Claim Versus Evidence
- ## Strongest Contributions
- ## Serious Weaknesses And Red Flags
- ## Missing Baselines And Ablations
- ## Comparison Axes
- ## Verdict For The Listener
- ## Source Notes And Local Input Paths

Also decide what original paper sources, if any, NotebookLM should receive in addition to
research_dossier.md. Return this decision in recommended_upload_sources:
- Choose zero, one, or two papers only.
- Recommend an original paper only when it is an anchor for a specific mechanism, result, or critique that
  would benefit from NotebookLM seeing the paper directly.
- Use source_type `paper_pdf` with source_path `data/papers/pdfs/<paper_id>.pdf` when the PDF is likely to
  import cleanly; otherwise use source_type `paper_markdown` with source_path `data/papers/<paper_id>.md`.
- The rationale must explain why that paper deserves upload budget.
- Do not recommend raw review JSON files for upload. The review JSONs are local provenance and compression
  inputs; if they contain important details, synthesize those details into research_dossier_markdown.
- Set missing_inputs to [] when the embedded review JSON inputs above are present. Do not claim review files
  are unavailable after reading the embedded JSON.
- Include every review input path listed above in citations exactly as written.

Return only JSON matching the schema. The local runner writes research_dossier_markdown to the
NotebookLM dossier markdown output path for upload.
"""
