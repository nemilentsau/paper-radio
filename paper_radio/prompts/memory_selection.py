from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import schema_path_for_kind
from paper_radio.memory.selection import job_card_paths, render_memory_card_index
from paper_radio.prompts.common import embedded_review_inputs, prompt_text


def build_memory_card_selection_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    paper_ids = "\n".join(f"- {prompt_text(paper_id)}" for paper_id in job.get("paper_ids", []))
    review_paths = "\n".join(f"- {prompt_text(path)}" for path in job.get("review_paths", []))
    embedded_reviews = embedded_review_inputs(job, root)
    if root is None:
        card_index = "[]"
    else:
        card_index = render_memory_card_index(root, job_card_paths(job))
    return f"""Choose which durable Paper Radio memory cards should guide this episode.

Job ID: {job["job_id"]}
Episode ID: {job["episode_id"]}
Title: {job["title"]}
Episode type: {job.get("episode_type", "unknown")}
Output path: {job["output_path"]}
Required schema: {schema_path_for_kind(job["kind"])}

Papers:
{paper_ids}

Review inputs to read:
{review_paths}

Embedded review JSON inputs:

{embedded_reviews}

Compact durable card index:

{card_index}

Task:
- Select only memory cards whose reusable review lens clearly applies to the current reviewed papers.
- Use card_id and card_path exactly as shown in the compact card index.
- Prefer selecting zero cards over forcing a weak analogy.
- Select at most five cards.
- Put plausible but non-applicable cards in rejected_cards with a concrete reason.
- Use missing_lens_candidates only for reusable review lenses that are absent from the index; do not invent new tags
  or treat these candidates as durable cards.
- Memory cards are framing guidance, not evidence. The current review records remain controlling.

Return only JSON matching the schema. Citations must include every review input path and every selected card path.
Set missing_inputs to [] when the embedded review JSON inputs and compact card index are present.
"""
