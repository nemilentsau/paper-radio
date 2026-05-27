from typing import Any

CANDIDATE_SHORTLIST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidate_path": {"type": "string"},
        "max_selected": {"type": "integer"},
        "selection_mode": {
            "type": "string",
            "enum": ["independent", "extends_prior_angle", "contrasts_prior_angle", "hybrid"],
        },
        "prior_angle_use": {"type": "string"},
        "selected_papers": {
            "type": "array",
            "minItems": 1,
            "maxItems": 10,
            "items": {
                "type": "object",
                "properties": {
                    "paper_id": {"type": "string"},
                    "title": {"type": "string"},
                    "selection_rationale": {"type": "string"},
                    "expected_episode_value": {"type": "string"},
                    "relation_to_prior_angles": {
                        "type": "string",
                        "enum": ["independent", "extends", "contrasts", "reuses", "unclear"],
                    },
                    "research_score_estimate": {"type": "number"},
                    "podcast_score_estimate": {"type": "number"},
                },
                "required": [
                    "paper_id",
                    "title",
                    "selection_rationale",
                    "expected_episode_value",
                    "relation_to_prior_angles",
                    "research_score_estimate",
                    "podcast_score_estimate",
                ],
                "additionalProperties": False,
            },
        },
        "portfolio_rationale": {"type": "string"},
        "notable_rejected_themes": {"type": "array", "items": {"type": "string"}},
        "citations": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "missing_inputs": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "candidate_path",
        "max_selected",
        "selection_mode",
        "prior_angle_use",
        "selected_papers",
        "portfolio_rationale",
        "notable_rejected_themes",
        "citations",
        "missing_inputs",
    ],
    "additionalProperties": False,
}

EPISODE_SELECTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "episode_id": {"type": "string"},
        "title": {"type": "string"},
        "episode_type": {"type": "string"},
        "review_paths": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "max_selected": {"type": "integer"},
        "selection_rationale": {"type": "string"},
        "selected_papers": {
            "type": "array",
            "minItems": 1,
            "maxItems": 10,
            "items": {
                "type": "object",
                "properties": {
                    "paper_id": {"type": "string"},
                    "episode_role": {
                        "type": "string",
                        "enum": ["anchor", "supporting", "contrast"],
                    },
                    "selection_rationale": {"type": "string"},
                    "research_score": {"type": "number"},
                    "podcast_score": {"type": "number"},
                },
                "required": [
                    "paper_id",
                    "episode_role",
                    "selection_rationale",
                    "research_score",
                    "podcast_score",
                ],
                "additionalProperties": False,
            },
        },
        "rejected_papers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "paper_id": {"type": "string"},
                    "rejection_rationale": {"type": "string"},
                },
                "required": ["paper_id", "rejection_rationale"],
                "additionalProperties": False,
            },
        },
        "citations": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "missing_inputs": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "episode_id",
        "title",
        "episode_type",
        "review_paths",
        "max_selected",
        "selection_rationale",
        "selected_papers",
        "rejected_papers",
        "citations",
        "missing_inputs",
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

MEMORY_CARD_SELECTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "episode_id": {"type": "string"},
        "title": {"type": "string"},
        "episode_type": {"type": "string"},
        "selected_cards": {
            "type": "array",
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "string"},
                    "card_path": {"type": "string"},
                    "reason": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
                },
                "required": ["card_id", "card_path", "reason", "confidence"],
                "additionalProperties": False,
            },
        },
        "rejected_cards": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "string"},
                    "card_path": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["card_id", "card_path", "reason"],
                "additionalProperties": False,
            },
        },
        "missing_lens_candidates": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "proposed_label": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["proposed_label", "reason"],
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
        "selected_cards",
        "rejected_cards",
        "missing_lens_candidates",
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
                    "research_question": {
                        "type": "string",
                        "description": "The standalone question or hypothesis motivated by the episode material.",
                    },
                    "scenario": {
                        "type": "string",
                        "description": "The concrete setting, artifact, deployment context, or toy world for the idea.",
                    },
                    "why_it_is_interesting": {
                        "type": "string",
                        "description": (
                            "Why this matters on its own as research or analysis, not because it helps an episode."
                        ),
                    },
                    "serious_version": {
                        "type": "string",
                        "description": (
                            "The full valuable version of the idea, even when it is a larger project."
                        ),
                    },
                    "tractable_first_step": {
                        "type": "string",
                        "description": (
                            "A first slice that makes progress without reducing the idea to a toy-only result."
                        ),
                    },
                    "project_shape": {
                        "type": "string",
                        "enum": ["quick_probe", "focused_project", "ambitious_direction"],
                    },
                    "estimated_effort": {"type": "string", "enum": ["tiny", "small", "medium", "large"]},
                    "priority": {"type": "string", "enum": ["primary", "secondary"]},
                    "citations": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                },
                "required": [
                    "title",
                    "seed_papers",
                    "research_question",
                    "scenario",
                    "why_it_is_interesting",
                    "serious_version",
                    "tractable_first_step",
                    "project_shape",
                    "estimated_effort",
                    "priority",
                    "citations",
                ],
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
                    "one_line": {"type": "string"},
                    "use_when": {"type": "array", "items": {"type": "string"}},
                    "do_not_use_when": {"type": "array", "items": {"type": "string"}},
                    "review_questions": {"type": "array", "items": {"type": "string"}},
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
                    "one_line",
                    "use_when",
                    "do_not_use_when",
                    "review_questions",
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
