from typing import Any

from paper_radio.agents.contracts import schema_path_for_kind
from paper_radio.prompts.common import prompt_text


def build_review_prompt(job: dict[str, Any]) -> str:
    input_paths = "\n".join(f"- {prompt_text(path)}" for path in job.get("input_paths", []))
    instructions = (
        "The Paper inputs to read list above is exhaustive. Do not inspect parent directories, other reviews, "
        "episode artifacts, memory cards, or repository history. Score research quality separately from podcast "
        "value. A weak paper may still have podcast value when it is analytically useful, entertaining to critique, "
        "or valuable for comparison.\n\n"
        "If this is an applied-domain paper, explicitly address the domain workflow, implied user, affected decision "
        "or scientific step, domain baseline, expert or prior-system comparison, validation setting, leakage risk, "
        "and the failure mode that would matter in real use.\n\n"
        "Return only JSON matching the schema. Keep the review compact, skeptical, concrete, and source-grounded."
    )
    return f"""Critically review one ML paper for Paper Radio.

Job ID: {job["job_id"]}
Paper ID: {job["paper_id"]}
Output path: {job["output_path"]}
Required schema: {schema_path_for_kind(job["kind"])}

Paper inputs to read:
{input_paths}

{instructions}
"""
