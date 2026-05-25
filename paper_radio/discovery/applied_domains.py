from collections.abc import Sequence
from typing import Any

from paper_radio.discovery.arxiv import ArxivQuerySpec

APPLIED_DOMAIN_PRESETS: dict[str, dict[str, Any]] = {
    "bio_medicine": {
        "label": "Bio, medicine, and clinical workflows",
        "domain_categories": ("q-bio.QM", "q-bio.GN", "q-bio.NC"),
        "ai_categories": ("cs.LG", "cs.CL", "cs.AI", "cs.CV", "stat.ML"),
    },
    "clinical_translational": {
        "label": "Clinical translation, medical imaging, and biomedical workflows",
        "domain_categories": ("q-bio.TO", "q-bio.CB", "q-bio.MN", "physics.med-ph"),
        "ai_categories": ("cs.LG", "cs.CL", "cs.AI", "cs.CV", "stat.ML"),
    },
    "chemistry_materials": {
        "label": "Chemistry and materials workflows",
        "domain_categories": ("physics.chem-ph", "cond-mat.mtrl-sci"),
        "ai_categories": ("cs.LG", "cs.AI", "stat.ML"),
    },
    "earth_climate_weather": {
        "label": "Earth, climate, and weather systems",
        "domain_categories": ("physics.ao-ph", "physics.geo-ph", "astro-ph.EP"),
        "ai_categories": ("cs.LG", "cs.AI", "cs.CV", "stat.ML"),
    },
    "finance_modeling": {
        "label": "Finance and economic modeling workflows",
        "domain_categories": ("q-fin.CP", "q-fin.EC", "q-fin.GN", "q-fin.PM", "q-fin.RM", "econ.EM"),
        "ai_categories": ("cs.LG", "cs.AI", "stat.ML"),
    },
    "remote_sensing_geospatial": {
        "label": "Remote sensing and geospatial workflows",
        "domain_categories": ("eess.IV", "eess.SP", "physics.geo-ph"),
        "ai_categories": ("cs.LG", "cs.CV", "cs.AI", "stat.ML"),
    },
    "robotics_autonomy": {
        "label": "Robotics, autonomy, and control workflows",
        "domain_categories": ("cs.RO", "eess.SY"),
        "ai_categories": ("cs.LG", "cs.AI", "cs.CV", "stat.ML"),
    },
    "scientific_discovery": {
        "label": "Scientific literature and discovery workflows",
        "domain_categories": ("q-bio.QM", "physics.chem-ph", "cond-mat.mtrl-sci", "astro-ph.CO", "physics.comp-ph"),
        "ai_categories": ("cs.LG", "cs.CL", "cs.AI", "cs.DL", "cs.IR", "stat.ML"),
    },
    "security_software_operations": {
        "label": "Security, software, and infrastructure operations",
        "domain_categories": ("cs.CR", "cs.SE", "cs.DC"),
        "ai_categories": ("cs.LG", "cs.CL", "cs.AI", "stat.ML"),
    },
    "social_policy_human_systems": {
        "label": "Social, policy, education, and human-system workflows",
        "domain_categories": ("cs.CY", "cs.HC", "econ.GN", "stat.AP", "physics.soc-ph"),
        "ai_categories": ("cs.LG", "cs.CL", "cs.AI", "stat.ML"),
    },
}

DEFAULT_APPLIED_DOMAIN_PRESETS = tuple(APPLIED_DOMAIN_PRESETS)


def _cat_or(categories: Sequence[str]) -> str:
    return "(" + " OR ".join(f"cat:{category}" for category in categories) + ")"


def applied_domain_query_specs(
    preset_names: Sequence[str] | None,
    *,
    run_date: str,
    candidate_date: str | None,
    keep_results: int,
) -> list[ArxivQuerySpec]:
    specs: list[ArxivQuerySpec] = []
    for name in preset_names or DEFAULT_APPLIED_DOMAIN_PRESETS:
        try:
            preset = APPLIED_DOMAIN_PRESETS[name]
        except KeyError as error:
            choices = ", ".join(sorted(APPLIED_DOMAIN_PRESETS))
            raise ValueError(f"Unknown applied-domain preset {name!r}. Expected one of: {choices}") from error
        domain_categories = tuple(preset["domain_categories"])
        ai_categories = tuple(preset["ai_categories"])
        all_categories = [*domain_categories, *ai_categories]
        metadata: dict[str, Any] = {
            "candidate_run_date": run_date,
            "applied_domain": name,
            "applied_domain_label": preset["label"],
            "applied_domain_presets": [name],
            "applied_domain_labels": [preset["label"]],
            "applied_domain_selection_policy": "category_pull_for_candidate_shortlist",
            "source_query_categories": list(all_categories),
            "source_query_domain_categories": list(domain_categories),
            "source_query_ai_categories": list(ai_categories),
        }
        metadata_lines = [
            f"- Applied query presets: {name}",
            f"- Applied query labels: {preset['label']}",
            "- Applied selection policy: category_pull_for_candidate_shortlist",
            f"- Source domain categories: {', '.join(domain_categories)}",
            f"- Source AI/ML categories: {', '.join(ai_categories)}",
            f"- Source query categories: {', '.join(all_categories)}",
        ]
        if candidate_date:
            metadata["candidate_target_date"] = candidate_date
            metadata_lines.append(f"- Candidate target date: {candidate_date}")
        specs.append(
            ArxivQuerySpec(
                search_query=f"{_cat_or(domain_categories)} AND {_cat_or(ai_categories)}",
                source_type="arxiv_applied_domain",
                source_types=("arxiv_applied_domain", f"applied_domain:{name}"),
                metadata=metadata,
                metadata_lines=tuple(metadata_lines),
                required_category_groups=(domain_categories, ai_categories),
                keep_results=keep_results,
            )
        )
    return specs
