from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import schema_path_for_kind
from paper_radio.prompts.common import embedded_review_inputs, prompt_text


def build_episode_selection_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    paper_ids = "\n".join(f"- {prompt_text(paper_id)}" for paper_id in job.get("paper_ids", []))
    review_paths = "\n".join(f"- {prompt_text(path)}" for path in job.get("review_paths", []))
    embedded_reviews = embedded_review_inputs(job, root)
    return f"""Select the final papers for one Paper Radio episode using full review records.

Job ID: {job["job_id"]}
Episode ID: {job["episode_id"]}
Title: {job["title"]}
Episode type: {job.get("episode_type", "unknown")}
Required schema: {schema_path_for_kind(job["kind"])}
Output path: {job["output_path"]}
Max selected papers: {job["max_selected"]}

Candidate papers already reviewed:
{paper_ids}

Review inputs to read:
{review_paths}

Embedded review JSON inputs:

{embedded_reviews}

Use only the current embedded review records to decide the paper set. Evaluate every reviewed paper before
deciding how many to select; there is no inherited target episode size. Let the count emerge from the current
distribution of standalone research, critique, comparison, and listener value.

Select a paper when it has standalone value or adds a distinct mechanism, evidence type, domain, counterexample,
or useful contrast relative to the other current papers. Select fewer than max_selected only when a paper is
unusable on its own, redundant with a stronger current paper, or adds more explanatory cost than listener value.
A weak paper remains eligible when its failure is analytically useful. Do not reject a paper merely to create a
narrower theme; the source-dossier stage owns the final episode angle.

For each selected paper, set episode_role to:
- anchor: central to the episode's main claim or listener value.
- supporting: useful evidence, mechanism, or comparison.
- contrast: useful because it sharpens a critique or boundary against stronger papers.

Use rejected_papers for reviewed papers that should not be in the final dossier, with concrete review-grounded
reasons.

Set review_paths to the complete ordered "Review inputs to read" list above, including both selected and rejected
papers, exactly as written. Set missing_inputs to [] when the embedded review JSON inputs above are present.
Include every selected and rejected review path in citations exactly as written.

Return only JSON matching the schema.
"""
