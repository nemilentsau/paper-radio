from typing import Any

TRIAGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "paper_id": {"type": "string"},
        "title": {"type": "string"},
        "core_claim": {"type": "string"},
        "triage_rationale": {"type": "string"},
        "topic_tags": {"type": "array", "items": {"type": "string"}},
        "likely_red_flags": {"type": "array", "items": {"type": "string"}},
        "research_score_estimate": {"type": "number"},
        "podcast_score_estimate": {"type": "number"},
        "decision": {
            "type": "string",
            "enum": ["advance_to_review", "queue_for_review", "skip"],
        },
    },
    "required": [
        "paper_id",
        "title",
        "core_claim",
        "triage_rationale",
        "topic_tags",
        "likely_red_flags",
        "research_score_estimate",
        "podcast_score_estimate",
        "decision",
    ],
    "additionalProperties": False,
}

REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "paper_id": {"type": "string"},
        "one_line_claim": {"type": "string"},
        "what_they_tested": {"type": "string"},
        "strongest_point": {"type": "string"},
        "weakest_point": {"type": "string"},
        "missing_baselines": {"type": "array", "items": {"type": "string"}},
        "missing_ablations": {"type": "array", "items": {"type": "string"}},
        "red_flags": {"type": "array", "items": {"type": "string"}},
        "positive_signals": {"type": "array", "items": {"type": "string"}},
        "research_score": {"type": "number"},
        "podcast_score": {"type": "number"},
        "overclaim_score": {"type": "number"},
        "replication_interest": {"type": "number"},
        "verdict": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "paper_id",
        "one_line_claim",
        "what_they_tested",
        "strongest_point",
        "weakest_point",
        "missing_baselines",
        "missing_ablations",
        "red_flags",
        "positive_signals",
        "research_score",
        "podcast_score",
        "overclaim_score",
        "replication_interest",
        "verdict",
        "citations",
    ],
    "additionalProperties": False,
}

SOURCE_DOSSIER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "episode_id": {"type": "string"},
        "title": {"type": "string"},
        "episode_type": {"type": "string"},
        "episode_angle": {
            "type": "object",
            "properties": {
                "lead_angle": {"type": "string"},
                "brief_summary": {"type": "string"},
                "secondary_angles": {"type": "array", "items": {"type": "string"}},
                "angle_reuse_decision": {
                    "type": "string",
                    "enum": ["reuse", "extend", "rotate", "hybrid"],
                },
                "prior_episode_ids": {"type": "array", "items": {"type": "string"}},
                "selection_rationale": {"type": "string"},
                "supporting_papers": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                "what_to_vary_next_time": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            },
            "required": [
                "lead_angle",
                "brief_summary",
                "secondary_angles",
                "angle_reuse_decision",
                "prior_episode_ids",
                "selection_rationale",
                "supporting_papers",
                "what_to_vary_next_time",
            ],
            "additionalProperties": False,
        },
        "research_dossier_markdown": {"type": "string"},
        "recommended_upload_sources": {
            "type": "array",
            "maxItems": 2,
            "items": {
                "type": "object",
                "properties": {
                    "paper_id": {"type": "string"},
                    "source_path": {"type": "string"},
                    "source_type": {
                        "type": "string",
                        "enum": ["paper_pdf", "paper_markdown"],
                    },
                    "rationale": {"type": "string"},
                },
                "required": ["paper_id", "source_path", "source_type", "rationale"],
                "additionalProperties": False,
            },
        },
        "citations": {"type": "array", "items": {"type": "string"}},
        "missing_inputs": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "episode_id",
        "title",
        "episode_type",
        "episode_angle",
        "research_dossier_markdown",
        "recommended_upload_sources",
        "citations",
        "missing_inputs",
    ],
    "additionalProperties": False,
}

RESEARCH_IDEAS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "episode_id": {"type": "string"},
        "title": {"type": "string"},
        "episode_type": {"type": "string"},
        "ideas": {
            "type": "array",
            "minItems": 1,
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "seed_papers": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "angle": {
                        "type": "string",
                        "description": "The non-obvious standalone take, bridge, or probe motivated by the paper.",
                    },
                    "concrete_followup": {
                        "type": "string",
                        "description": "A tiny-to-medium next action; not a rerun of the paper's missing baselines.",
                    },
                    "why_it_is_interesting": {
                        "type": "string",
                        "description": (
                            "Why this matters on its own as research or analysis, not because it helps an episode."
                        ),
                    },
                    "why_not_just_fixing_the_paper": {
                        "type": "string",
                        "description": "How the idea differs from doing the authors' methodological cleanup.",
                    },
                    "estimated_effort": {"type": "string", "enum": ["tiny", "small", "medium"]},
                    "priority": {"type": "string", "enum": ["primary", "secondary"]},
                    "citations": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                },
                "required": [
                    "title",
                    "seed_papers",
                    "angle",
                    "concrete_followup",
                    "why_it_is_interesting",
                    "why_not_just_fixing_the_paper",
                    "estimated_effort",
                    "priority",
                    "citations",
                ],
                "additionalProperties": False,
            },
        },
        "backlog_ideas": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "seed_papers": {"type": "array", "items": {"type": "string"}},
                    "why_deprioritized": {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "seed_papers", "why_deprioritized", "citations"],
                "additionalProperties": False,
            },
        },
        "citations": {"type": "array", "items": {"type": "string"}},
        "missing_inputs": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "episode_id",
        "title",
        "episode_type",
        "ideas",
        "backlog_ideas",
        "citations",
        "missing_inputs",
    ],
    "additionalProperties": False,
}

MEMORY_UPDATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "episode_id": {"type": "string"},
        "updates": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["create", "update"]},
                    "card_path": {"type": "string"},
                    "card_type": {
                        "type": "string",
                        "enum": ["benchmark", "domain", "lab", "method", "red-flag", "topic"],
                    },
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                    "updated_at": {"type": "string"},
                    "body_markdown": {"type": "string"},
                    "changelog_entry": {"type": "string"},
                },
                "required": [
                    "action",
                    "card_path",
                    "card_type",
                    "tags",
                    "aliases",
                    "evidence",
                    "updated_at",
                    "body_markdown",
                    "changelog_entry",
                ],
                "additionalProperties": False,
            },
        },
        "proposed_new_tags": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "tag": {"type": "string"},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                },
                "required": ["tag", "aliases", "rationale"],
                "additionalProperties": False,
            },
        },
        "no_update_reason": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "episode_id",
        "updates",
        "proposed_new_tags",
        "no_update_reason",
        "citations",
    ],
    "additionalProperties": False,
}
