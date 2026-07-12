from pathlib import Path
from typing import Any

from paper_radio.prompts.applied_triage import (
    build_applied_candidate_assessment_prompt,
    build_applied_candidate_shortlist_prompt,
)
from paper_radio.prompts.episode_selection import build_episode_selection_prompt
from paper_radio.prompts.memory import build_promote_memory_prompt
from paper_radio.prompts.memory_selection import build_memory_card_selection_prompt
from paper_radio.prompts.research_ideas import build_research_ideas_prompt
from paper_radio.prompts.review import build_review_prompt
from paper_radio.prompts.shortlist import build_candidate_shortlist_prompt
from paper_radio.prompts.source_dossier import build_source_dossier_prompt


def build_job_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    kind = str(job.get("kind", ""))
    if kind == "applied_candidate_assessment":
        return build_applied_candidate_assessment_prompt(job, root=root)
    if kind == "applied_candidate_shortlist":
        return build_applied_candidate_shortlist_prompt(job, root=root)
    if kind == "source_dossier":
        return build_source_dossier_prompt(job, root=root)
    if kind == "promote_memory":
        return build_promote_memory_prompt(job, root=root)
    if kind == "memory_card_selection":
        return build_memory_card_selection_prompt(job, root=root)
    if kind == "research_ideas":
        return build_research_ideas_prompt(job, root=root)
    if kind == "review":
        return build_review_prompt(job)
    if kind == "candidate_shortlist":
        return build_candidate_shortlist_prompt(job, root=root)
    if kind == "episode_selection":
        return build_episode_selection_prompt(job, root=root)
    raise ValueError(f"Unsupported job kind: {kind}")
