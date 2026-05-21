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
        "research_dossier_markdown",
        "recommended_upload_sources",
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

