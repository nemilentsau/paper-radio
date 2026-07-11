# Applied-Domain Discovery and Triage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Discover the complete non-AI domain universe, assess every paper for substantive AI use, and spend the ten-paper review budget only on an explicitly validated applied-domain portfolio.

**Architecture:** Keep the existing YAML-backed arXiv discovery and downstream review pipeline. Add two contract-backed agent boundaries between discovery and review: deterministic abstract-level applied assessments over every candidate, followed by an applied editorial shortlist over an enriched `advance`/`hold` pool. Frontier runs continue through the current generic enrichment and shortlist path.

**Tech Stack:** Python 3.12, `uv`, standard-library `unittest`, JSON/JSONL, YAML discovery presets, headless Codex/Claude job contracts, Ruff, and Pyright.

**Design:** `docs/superpowers/specs/2026-07-11-applied-domain-discovery-and-triage-design.md`

---

## File Structure

### New files

- `paper_radio/discovery/applied_assessment.py` — deterministic assessment job planning, assessment loading, and qualified-pool construction.
- `paper_radio/discovery/applied_shortlist.py` — applied shortlist job planning and selected-paper loading.
- `paper_radio/prompts/applied_triage.py` — complete-abstract assessment prompt and structured applied-shortlist prompt.
- `tests/test_applied_triage.py` — assessment batching, prompt inputs, pool construction, shortlist planning, and filesystem idempotence.
- `agent_jobs/schemas/applied-candidate-assessment.schema.json` — generated assessment output contract.
- `agent_jobs/schemas/applied-candidate-shortlist.schema.json` — generated applied-shortlist output contract.

### Modified files

- `config/discovery_presets.yaml` — remove AI/ML category groups from applied discovery queries.
- `paper_radio/contracts/schemas.py` — define the two new structured output schemas.
- `paper_radio/agents/contracts.py` — register both new job kinds on `gpt-5.6-sol` with high reasoning.
- `paper_radio/agents/jobs.py` — document the generated manifests.
- `paper_radio/prompts/__init__.py` — route both new job kinds to their prompt builders.
- `paper_radio/validation/outputs.py` — validate assessment completeness, applied relevance consistency, pool membership, hold limits, and primary-lane diversity.
- `paper_radio/episodes/daily.py` — branch applied runs through assessment, pool, enrichment, and applied shortlisting.
- `tests/test_discovery_presets.py` — prove domain-only discovery, complete pagination, and retained lane metadata.
- `tests/test_agent_jobs.py` — prove contract registration, schema generation, and stable prompt data contracts.
- `tests/test_agent_runner.py` — prove substantive-output validation and clean-home command construction for both new job kinds.
- `tests/test_daily_run.py` — prove applied stage ordering, frontier non-regression, failure gates, `--fresh`, and resumption.
- `README.md` — document the production applied funnel and exact-date canary.
- `docs/applied-domain-plan.md` — replace the obsolete cross-list description with the implemented two-stage triage decision.

Generated manifests remain ignored. Schema paths must continue to come from `paper_radio.agents.contracts`.

---

### Task 1: Make Applied Discovery Domain-only

**Files:**
- Modify: `config/discovery_presets.yaml:14-76`
- Modify: `tests/test_discovery_presets.py:40-270`

- [ ] **Step 1: Write failing tests for configured domain-only queries and merged lane metadata**

Add to `DiscoveryPresetsTest`:

```python
def test_applied_queries_use_one_non_ai_domain_group_each(self):
    preset = load_discovery_presets(Path.cwd())["applied"]

    self.assertEqual(len(preset.queries), 10)
    self.assertTrue(all(len(query.category_groups) == 1 for query in preset.queries))
    flattened = {category for query in preset.queries for category in query.category_groups[0]}
    self.assertNotIn("cs.LG", flattened)
    self.assertNotIn("cs.CL", flattened)
    self.assertNotIn("cs.AI", flattened)
    self.assertNotIn("stat.ML", flattened)

def test_applied_discovery_keeps_every_matching_domain_lane_without_ai_crosslist(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        preset = DiscoveryPreset(
            name="applied",
            output_name="arxiv_applied_domain",
            default_episode_slug="02_applied_domain_ml_roundup",
            default_episode_type="applied_domain_ml_roundup",
            default_title_template="Applied-domain ML roundup for {run_date}",
            min_candidates=1,
            queries=(
                DiscoveryQuery("bio_medicine", "Bio", (("q-bio.QM",),)),
                DiscoveryQuery("scientific_discovery", "Science", (("q-bio.QM",),)),
            ),
        )
        responses = [
            atom_with_categories("2607.11111", "2026-07-09T01:00:00Z", ["q-bio.QM"]),
            EMPTY_ATOM,
            atom_with_categories("2607.11111", "2026-07-09T01:00:00Z", ["q-bio.QM"]),
            EMPTY_ATOM,
        ]
        with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=responses):
            paths = fetch_candidates_for_preset(
                root,
                preset,
                run_date="2026-07-11",
                candidate_date="2026-07-09",
                page_size=100,
                processed_paper_ids=set(),
            )

        candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

    self.assertEqual(len(candidates), 1)
    self.assertEqual(candidates[0]["categories"], ["q-bio.QM"])
    self.assertEqual(candidates[0]["candidate_queries"], ["bio_medicine", "scientific_discovery"])
    self.assertEqual(candidates[0]["source_query_category_groups"], [["q-bio.QM"]])
```

- [ ] **Step 2: Run the focused discovery tests and verify failure**

Run:

```bash
uv run python -m unittest tests.test_discovery_presets -v
```

Expected: `test_applied_queries_use_one_non_ai_domain_group_each` fails because the applied YAML still includes AI/ML groups.

- [ ] **Step 3: Remove the second category group from every applied query**

Change the applied YAML to this exact query shape:

```yaml
    queries:
      - name: bio_medicine
        label: Bio, medicine, and clinical workflows
        category_groups:
          - [q-bio.QM, q-bio.GN, q-bio.NC]
      - name: clinical_translational
        label: Clinical translation, medical imaging, and biomedical workflows
        category_groups:
          - [q-bio.TO, q-bio.CB, q-bio.MN, physics.med-ph]
      - name: chemistry_materials
        label: Chemistry and materials workflows
        category_groups:
          - [physics.chem-ph, cond-mat.mtrl-sci]
      - name: earth_climate_weather
        label: Earth, climate, and weather systems
        category_groups:
          - [physics.ao-ph, physics.geo-ph, astro-ph.EP]
      - name: finance_modeling
        label: Finance and economic modeling workflows
        category_groups:
          - [q-fin.CP, q-fin.EC, q-fin.GN, q-fin.PM, q-fin.RM, econ.EM]
      - name: remote_sensing_geospatial
        label: Remote sensing and geospatial workflows
        category_groups:
          - [eess.IV, eess.SP, physics.geo-ph]
      - name: robotics_autonomy
        label: Robotics, autonomy, and control workflows
        category_groups:
          - [cs.RO, eess.SY]
      - name: scientific_discovery
        label: Scientific literature and discovery workflows
        category_groups:
          - [q-bio.QM, physics.chem-ph, cond-mat.mtrl-sci, astro-ph.CO, physics.comp-ph]
      - name: security_software_operations
        label: Security, software, and infrastructure operations
        category_groups:
          - [cs.CR, cs.SE, cs.DC]
      - name: social_policy_human_systems
        label: Social, policy, education, and human-system workflows
        category_groups:
          - [cs.CY, cs.HC, econ.GN, stat.AP, physics.soc-ph]
```

Do not change `_query_search`, `_paper_matches_query`, pagination, date fallback, or the unbounded production default.

- [ ] **Step 4: Run discovery tests**

Run:

```bash
uv run python -m unittest tests.test_discovery_presets tests.test_arxiv -v
```

Expected: all discovery and pagination tests pass.

- [ ] **Step 5: Commit**

```bash
git add config/discovery_presets.yaml tests/test_discovery_presets.py
git commit -m "Broaden applied discovery to domain categories"
```

---

### Task 2: Add Applied Assessment and Shortlist Contracts

**Files:**
- Modify: `paper_radio/contracts/schemas.py:1-75`
- Modify: `paper_radio/agents/contracts.py:1-75`
- Modify: `paper_radio/agents/jobs.py:33-50`
- Modify: `tests/test_agent_jobs.py:12-145`
- Modify: `tests/test_agent_runner.py:185-240`
- Create after generation: `agent_jobs/schemas/applied-candidate-assessment.schema.json`
- Create after generation: `agent_jobs/schemas/applied-candidate-shortlist.schema.json`

- [ ] **Step 1: Write failing contract tests**

Extend `test_contract_registry_maps_kinds_to_schema_paths_and_objects` and `test_codex_contracts_pin_full_model_and_reasoning_levels`:

```python
self.assertEqual(
    schema_path_for_kind("applied_candidate_assessment"),
    "agent_jobs/schemas/applied-candidate-assessment.schema.json",
)
self.assertEqual(
    schema_path_for_kind("applied_candidate_shortlist"),
    "agent_jobs/schemas/applied-candidate-shortlist.schema.json",
)
self.assertEqual(contracts["applied_candidate_assessment"].codex_reasoning_effort, "high")
self.assertEqual(contracts["applied_candidate_shortlist"].codex_reasoning_effort, "high")
```

Add schema boundary assertions:

```python
assessment_schema = schema_for_kind("applied_candidate_assessment")
shortlist_schema = schema_for_kind("applied_candidate_shortlist")
self.assertEqual(assessment_schema["properties"]["assessments"]["maxItems"], 40)
self.assertEqual(
    assessment_schema["properties"]["assessments"]["items"]["properties"]["ai_role"]["enum"],
    ["central", "supporting", "incidental", "none", "unclear"],
)
self.assertEqual(
    assessment_schema["properties"]["assessments"]["items"]["properties"]["outcome"]["enum"],
    ["advance", "hold", "drop"],
)
self.assertEqual(shortlist_schema["properties"]["selected_papers"]["maxItems"], 10)
```

In `test_build_codex_command_isolates_every_codex_job_kind`, loop over both new kinds and assert the canonical prefix, model, and high reasoning:

```python
for kind in ("applied_candidate_assessment", "applied_candidate_shortlist"):
    command = build_codex_command(
        {"kind": kind, "output_path": f"data/triage/{kind}.json"},
        "Return structured JSON.",
    )
    self.assertEqual(command[:4], ["codex", "exec", "--ephemeral", "--ignore-user-config"])
    self.assertIn("gpt-5.6-sol", command)
    self.assertIn('model_reasoning_effort="high"', command)
```

- [ ] **Step 2: Run contract tests and verify failure**

Run:

```bash
uv run python -m unittest tests.test_agent_jobs tests.test_agent_runner.AgentRunnerTest.test_build_codex_command_isolates_every_codex_job_kind -v
```

Expected: failures report unsupported job kinds.

- [ ] **Step 3: Define the two schemas**

Add these constants before `CANDIDATE_SHORTLIST_SCHEMA` in `paper_radio/contracts/schemas.py`:

```python
APPLIED_CANDIDATE_ASSESSMENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidate_path": {"type": "string"},
        "domain_lane": {"type": "string"},
        "paper_ids": {"type": "array", "minItems": 1, "maxItems": 40, "items": {"type": "string"}},
        "assessments": {
            "type": "array",
            "minItems": 1,
            "maxItems": 40,
            "items": {
                "type": "object",
                "properties": {
                    "paper_id": {"type": "string"},
                    "domain_lanes": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "ai_role": {
                        "type": "string",
                        "enum": ["central", "supporting", "incidental", "none", "unclear"],
                    },
                    "domain_workflow": {"type": "string"},
                    "affected_decision_or_step": {"type": "string"},
                    "visible_domain_baseline": {"type": "string"},
                    "validation_settings": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "string",
                            "enum": [
                                "prospective", "retrospective", "field", "human_adjudicated",
                                "simulation", "benchmark", "mixed", "unclear",
                            ],
                        },
                    },
                    "practical_stakes": {"type": "string"},
                    "risk_flags": {"type": "array", "items": {"type": "string"}},
                    "research_score_estimate": {"type": "number", "minimum": 0, "maximum": 10},
                    "podcast_score_estimate": {"type": "number", "minimum": 0, "maximum": 10},
                    "outcome": {"type": "string", "enum": ["advance", "hold", "drop"]},
                    "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
                    "rationale": {"type": "string"},
                },
                "required": [
                    "paper_id", "domain_lanes", "ai_role", "domain_workflow",
                    "affected_decision_or_step", "visible_domain_baseline",
                    "validation_settings", "practical_stakes", "risk_flags",
                    "research_score_estimate", "podcast_score_estimate", "outcome",
                    "confidence", "rationale",
                ],
                "additionalProperties": False,
            },
        },
        "citations": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "missing_inputs": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "candidate_path", "domain_lane", "paper_ids", "assessments", "citations", "missing_inputs",
    ],
    "additionalProperties": False,
}

APPLIED_CANDIDATE_SHORTLIST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidate_path": {"type": "string"},
        "assessment_paths": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "max_selected": {"type": "integer"},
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
                    "domain_lanes": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "ai_role": {
                        "type": "string",
                        "enum": ["central", "supporting", "incidental", "none", "unclear"],
                    },
                    "applied_workflow_summary": {"type": "string"},
                    "applied_evidence_rationale": {"type": "string"},
                    "research_score_estimate": {"type": "number", "minimum": 0, "maximum": 10},
                    "podcast_score_estimate": {"type": "number", "minimum": 0, "maximum": 10},
                    "selection_rationale": {"type": "string"},
                    "expected_episode_value": {"type": "string"},
                    "episode_role": {
                        "type": "string",
                        "enum": ["anchor", "comparison", "critique", "supporting"],
                    },
                },
                "required": [
                    "paper_id", "title", "domain_lanes", "ai_role",
                    "applied_workflow_summary", "applied_evidence_rationale",
                    "research_score_estimate", "podcast_score_estimate",
                    "selection_rationale", "expected_episode_value", "episode_role",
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
        "candidate_path", "assessment_paths", "max_selected", "prior_angle_use",
        "selected_papers", "portfolio_rationale", "notable_rejected_themes",
        "citations", "missing_inputs",
    ],
    "additionalProperties": False,
}
```

- [ ] **Step 4: Register both contracts and generated manifest names**

Import both schema constants in `paper_radio/agents/contracts.py` and add before `candidate_shortlist`:

```python
JobContract(
    kind="applied_candidate_assessment",
    manifest_name="applied-candidate-assessments.jsonl",
    schema_name="applied-candidate-assessment.schema.json",
    schema=APPLIED_CANDIDATE_ASSESSMENT_SCHEMA,
    prompt_contract="applied_candidate_assessment_v1",
    codex_model=CODEX_MODEL,
    codex_reasoning_effort="high",
),
JobContract(
    kind="applied_candidate_shortlist",
    manifest_name="applied-candidate-shortlists.jsonl",
    schema_name="applied-candidate-shortlist.schema.json",
    schema=APPLIED_CANDIDATE_SHORTLIST_SCHEMA,
    prompt_contract="applied_candidate_shortlist_v1",
    codex_model=CODEX_MODEL,
    codex_reasoning_effort="high",
),
```

Add the corresponding manifest descriptions to `JOBS_README`.

- [ ] **Step 5: Generate schemas and run tests**

Run:

```bash
uv run python -m paper_radio.cli init
uv run python -m unittest tests.test_agent_jobs tests.test_agent_runner.AgentRunnerTest.test_build_codex_command_isolates_every_codex_job_kind -v
```

Expected: both schemas are generated, all focused tests pass, and generated manifest rows contain no `schema_path`.

- [ ] **Step 6: Commit**

```bash
git add paper_radio/contracts/schemas.py paper_radio/agents/contracts.py paper_radio/agents/jobs.py \
  agent_jobs/README.md agent_jobs/schemas/applied-candidate-assessment.schema.json \
  agent_jobs/schemas/applied-candidate-shortlist.schema.json tests/test_agent_jobs.py tests/test_agent_runner.py
git commit -m "Add applied triage agent contracts"
```

---

### Task 3: Plan Deterministic Assessment Jobs and Build Their Prompt

**Files:**
- Create: `paper_radio/discovery/applied_assessment.py`
- Create: `paper_radio/prompts/applied_triage.py`
- Modify: `paper_radio/prompts/__init__.py:1-30`
- Create: `tests/test_applied_triage.py`
- Modify: `tests/test_agent_jobs.py:290-360`

- [ ] **Step 1: Write failing batching boundary tests**

Create `tests/test_applied_triage.py` with these reusable fixtures, then add the test class:

```python
def write_candidates(
    root: Path,
    rows: list[tuple[str, list[str]]],
    *,
    abstracts: dict[str, str] | None = None,
) -> Path:
    path = root / "data/candidates/2026-07-11/arxiv_applied_domain.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            [
                {
                    "paper_id": paper_id,
                    "source": "arxiv",
                    "source_id": paper_id.removeprefix("arxiv-"),
                    "title": f"Applied paper {paper_id}",
                    "authors": ["Ada Lovelace"],
                    "abstract": (abstracts or {}).get(paper_id, f"Complete abstract for {paper_id}"),
                    "published_at": "2026-07-10T00:00:00Z",
                    "updated_at": "2026-07-10T00:00:00Z",
                    "categories": ["q-bio.QM"],
                    "pdf_url": f"https://arxiv.org/pdf/{paper_id.removeprefix('arxiv-')}",
                    "abs_url": f"https://arxiv.org/abs/{paper_id.removeprefix('arxiv-')}",
                    "source_types": ["arxiv_applied_domain"],
                    "status": "candidate",
                    "candidate_queries": lanes,
                    "candidate_query_labels": [lane.replace("_", " ").title() for lane in lanes],
                    "candidate_submitted_date": "2026-07-09",
                }
                for paper_id, lanes in rows
            ],
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    return path

def substantive_assessment(paper_id: str, lanes: list[str], outcome: str) -> dict[str, object]:
    return {
        "paper_id": paper_id,
        "domain_lanes": lanes,
        "ai_role": "central" if outcome == "advance" else ("unclear" if outcome == "hold" else "none"),
        "domain_workflow": "A domain expert uses the model inside a concrete evidence-review workflow.",
        "affected_decision_or_step": "The output changes which evidence receives expert attention.",
        "visible_domain_baseline": "The abstract identifies an existing expert or prior-system baseline.",
        "validation_settings": ["retrospective"],
        "practical_stakes": "A wrong result could waste expert time or distort a consequential decision.",
        "risk_flags": ["retrospective validation"],
        "research_score_estimate": 7.0,
        "podcast_score_estimate": 7.0,
        "outcome": outcome,
        "confidence": "medium",
        "rationale": "The metadata supports this applied relevance outcome without using prestige as a gate.",
    }

class AppliedAssessmentPlanningTest(unittest.TestCase):
    def test_jobs_partition_every_candidate_at_40_without_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = write_candidates(
                root,
                [(f"arxiv-2607.{index:05d}", ["bio_medicine"]) for index in range(41)],
            )

            plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")

            self.assertEqual([len(plan.paper_ids) for plan in plans], [40, 1])
            self.assertEqual(len({paper_id for plan in plans for paper_id in plan.paper_ids}), 41)
            self.assertEqual(plans[0].output_path, (
                "data/triage/applied-assessments/2026-07-11/"
                "arxiv_applied_domain/bio_medicine-0001.json"
            ))
            self.assertEqual(plans[1].output_path, (
                "data/triage/applied-assessments/2026-07-11/"
                "arxiv_applied_domain/bio_medicine-0002.json"
            ))

    def test_jobs_group_by_primary_lane_and_preserve_all_lanes_in_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = write_candidates(
                root,
                [
                    ("arxiv-2607.00002", ["scientific_discovery"]),
                    ("arxiv-2607.00001", ["bio_medicine", "scientific_discovery"]),
                ],
                abstracts={"arxiv-2607.00001": "A" * 900},
            )
            plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")
            job = find_job(
                manifest_path_for_kind(root, "applied_candidate_assessment"),
                plans[0].job_id,
            )

            prompt = build_job_prompt(job, root=root)

        self.assertIn("arxiv-2607.00001", prompt)
        self.assertIn("bio_medicine", prompt)
        self.assertIn("scientific_discovery", prompt)
        self.assertIn("A" * 900, prompt)
        self.assertNotIn("arxiv-2607.00002", prompt)
```

Also cover the input boundaries required by the repository testing discipline:

```python
def test_no_candidates_produces_no_assessment_jobs(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path = write_candidates(root, [])
        self.assertEqual(
            write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11"),
            [],
        )

def test_exactly_40_candidates_produces_one_job(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path = write_candidates(
            root,
            [(f"arxiv-2607.{index:05d}", ["bio_medicine"]) for index in range(40)],
        )
        plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")
        self.assertEqual(len(plans), 1)
        self.assertEqual(len(plans[0].paper_ids), 40)

def test_candidate_without_domain_lane_is_rejected(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path = write_candidates(root, [("arxiv-2607.00001", [])])
        with self.assertRaisesRegex(ValueError, "has no domain lane"):
            write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")
```

- [ ] **Step 2: Run the tests and verify import failures**

Run:

```bash
uv run python -m unittest tests.test_applied_triage -v
```

Expected: import failures for `paper_radio.discovery.applied_assessment`.

- [ ] **Step 3: Implement deterministic planning**

Create `paper_radio/discovery/applied_assessment.py` with these public types and functions:

```python
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.io import read_json, upsert_jsonl_by_key
from paper_radio.core.paths import project_relative, resolve_project_path

APPLIED_ASSESSMENT_BATCH_SIZE = 40

@dataclass(frozen=True)
class AppliedAssessmentPlan:
    job_id: str
    output_path: str
    primary_domain_lane: str
    paper_ids: tuple[str, ...]

def candidate_domain_lanes(candidate: Mapping[str, object]) -> tuple[str, ...]:
    value = candidate.get("candidate_queries")
    if not isinstance(value, list | tuple):
        raise ValueError(f"Applied candidate {candidate.get('paper_id')!r} has no candidate_queries")
    lanes = tuple(dict.fromkeys(str(item) for item in value if str(item)))
    if not lanes:
        raise ValueError(f"Applied candidate {candidate.get('paper_id')!r} has no domain lane")
    return lanes

def _lane_slug(lane: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", lane.casefold()).strip("_")
    if not slug:
        raise ValueError("Applied domain lane cannot produce an empty slug")
    return slug

def write_applied_assessment_job_manifests(
    root: Path,
    candidate_path: Path,
    *,
    run_date: str,
    batch_size: int = APPLIED_ASSESSMENT_BATCH_SIZE,
) -> list[AppliedAssessmentPlan]:
    if batch_size <= 0 or batch_size > APPLIED_ASSESSMENT_BATCH_SIZE:
        raise ValueError(f"batch_size must be between 1 and {APPLIED_ASSESSMENT_BATCH_SIZE}")
    resolved = resolve_project_path(root, candidate_path)
    loaded = read_json(resolved)
    if not isinstance(loaded, list):
        raise ValueError(f"Expected candidate list in {resolved}")
    grouped: dict[str, list[str]] = defaultdict(list)
    seen: set[str] = set()
    for candidate in loaded:
        if not isinstance(candidate, Mapping):
            raise ValueError(f"Expected candidate object in {resolved}")
        paper_id = str(candidate.get("paper_id", ""))
        if not paper_id or paper_id in seen:
            raise ValueError(f"Applied candidate IDs must be non-empty and unique: {paper_id!r}")
        seen.add(paper_id)
        grouped[candidate_domain_lanes(candidate)[0]].append(paper_id)
    relative_candidate_path = project_relative(root, resolved)
    source = resolved.stem
    plans: list[AppliedAssessmentPlan] = []
    rows: list[dict[str, Any]] = []
    for lane in sorted(grouped):
        paper_ids = sorted(grouped[lane])
        for offset in range(0, len(paper_ids), batch_size):
            chunk_index = offset // batch_size + 1
            chunk = tuple(paper_ids[offset : offset + batch_size])
            slug = _lane_slug(lane)
            output_path = (
                f"data/triage/applied-assessments/{run_date}/{source}/"
                f"{slug}-{chunk_index:04d}.json"
            )
            job_id = f"applied-assessment-{run_date}-{source}-{slug}-{chunk_index:04d}"
            plan = AppliedAssessmentPlan(job_id, output_path, lane, chunk)
            plans.append(plan)
            rows.append(
                {
                    "job_id": job_id,
                    "kind": "applied_candidate_assessment",
                    "candidate_path": relative_candidate_path,
                    "input_paths": [relative_candidate_path],
                    "output_path": output_path,
                    "domain_lane": lane,
                    "paper_ids": list(chunk),
                    "candidate_count": len(chunk),
                }
            )
    upsert_jsonl_by_key(manifest_path_for_kind(root, "applied_candidate_assessment"), rows)
    return plans
```

- [ ] **Step 4: Implement the complete-abstract assessment prompt and route it**

In `paper_radio/prompts/applied_triage.py`, define a compact field allowlist that does not truncate `abstract`, filter by `job["paper_ids"]`, and serialize candidates in job order:

```python
ASSESSMENT_INPUT_FIELDS = (
    "paper_id", "title", "abstract", "authors", "categories",
    "candidate_queries", "candidate_query_labels", "candidate_submitted_date",
)

def build_applied_candidate_assessment_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    candidate_path = str(job["candidate_path"])
    loaded = read_json(resolve_project_path(root or Path.cwd(), candidate_path))
    candidates_by_id = {
        str(candidate["paper_id"]): {
            field: candidate[field] for field in ASSESSMENT_INPUT_FIELDS if field in candidate
        }
        for candidate in loaded
        if isinstance(candidate, dict) and candidate.get("paper_id")
    }
    paper_ids = [str(paper_id) for paper_id in job.get("paper_ids", [])]
    embedded = [candidates_by_id[paper_id] for paper_id in paper_ids]
    return f"""Assess every supplied paper for substantive AI use in a non-AI domain workflow.

Job ID: {job["job_id"]}
Candidate path: {candidate_path}
Domain lane: {job["domain_lane"]}
Paper IDs: {json.dumps(paper_ids)}
Output path: {job["output_path"]}
Required schema: {schema_path_for_kind(job["kind"])}

Use only the embedded metadata. Assess every paper exactly once. An AI category is evidence, not a gate.
Advance only central or substantively supporting AI in a concrete domain workflow. Hold genuine abstract-level
uncertainty. Drop absent/incidental AI and generic methodology with superficial domain framing. Scores are preliminary.
Return missing_inputs as an empty list and cite {candidate_path}.

Embedded candidates:
{json.dumps(embedded, indent=2, ensure_ascii=False)}

Return only JSON matching the schema.
"""
```

Import and dispatch this builder in `paper_radio/prompts/__init__.py` when `kind == "applied_candidate_assessment"`.

- [ ] **Step 5: Run batching and prompt tests**

Run:

```bash
uv run python -m unittest tests.test_applied_triage tests.test_agent_jobs -v
```

Expected: all tests pass; the 900-character abstract is embedded intact and unrelated candidates are absent.

- [ ] **Step 6: Commit**

```bash
git add paper_radio/discovery/applied_assessment.py paper_radio/prompts/applied_triage.py \
  paper_radio/prompts/__init__.py tests/test_applied_triage.py tests/test_agent_jobs.py
git commit -m "Plan complete applied assessment batches"
```

---

### Task 4: Validate Assessment Completeness and Substance

**Files:**
- Modify: `paper_radio/validation/outputs.py:1-360,848-884`
- Modify: `tests/test_agent_runner.py:840-1020`

- [ ] **Step 1: Add a valid assessment fixture and failing validation tests**

Add a helper in `tests/test_agent_runner.py`:

```python
def substantive_applied_assessment(paper_id: str, lanes: list[str], outcome: str = "advance") -> dict[str, object]:
    return {
        "paper_id": paper_id,
        "domain_lanes": lanes,
        "ai_role": "central" if outcome == "advance" else "unclear",
        "domain_workflow": "A clinician uses the model to prioritize radiology cases for expert review.",
        "affected_decision_or_step": "The model changes which study receives expert attention first.",
        "visible_domain_baseline": "The abstract compares against the existing manual triage workflow.",
        "validation_settings": ["retrospective", "human_adjudicated"],
        "practical_stakes": "A poor ranking could delay review of an urgent clinical case.",
        "risk_flags": ["retrospective validation", "possible site shift"],
        "research_score_estimate": 7.0,
        "podcast_score_estimate": 7.5,
        "outcome": outcome,
        "confidence": "medium",
        "rationale": "The abstract describes substantive AI use and a concrete expert workflow.",
    }

def write_applied_assessment_validation_fixture(
    root: Path,
) -> tuple[dict[str, object], Path, dict[str, object]]:
    candidate_relpath = "data/candidates/2026-07-11/arxiv_applied_domain.json"
    candidate_path = root / candidate_relpath
    candidate_path.parent.mkdir(parents=True)
    candidate_path.write_text(
        json.dumps(
            [{
                "paper_id": "arxiv-2607.00001",
                "title": "Clinical AI triage",
                "abstract": "A clinical model prioritizes studies for expert review.",
                "candidate_queries": ["bio_medicine"],
            }]
        ),
        encoding="utf-8",
    )
    job: dict[str, object] = {
        "kind": "applied_candidate_assessment",
        "candidate_path": candidate_relpath,
        "domain_lane": "bio_medicine",
        "paper_ids": ["arxiv-2607.00001"],
        "output_path": (
            "data/triage/applied-assessments/2026-07-11/"
            "arxiv_applied_domain/bio_medicine-0001.json"
        ),
    }
    output: dict[str, object] = {
        "candidate_path": candidate_relpath,
        "domain_lane": "bio_medicine",
        "paper_ids": ["arxiv-2607.00001"],
        "assessments": [substantive_applied_assessment("arxiv-2607.00001", ["bio_medicine"])],
        "citations": [candidate_relpath],
        "missing_inputs": [],
    }
    output_path = root / str(job["output_path"])
    output_path.parent.mkdir(parents=True)
    output_path.write_text(json.dumps(output), encoding="utf-8")
    return job, output_path, output
```

Add tests for these non-equivalent failure classes:

```python
def _assert_applied_assessment_invalid(self, mutate, message: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        job, output_path, output = write_applied_assessment_validation_fixture(root)
        mutate(output)
        output_path.write_text(json.dumps(output), encoding="utf-8")
        with self.assertRaisesRegex(OutputValidationError, message):
            validate_job_output(root, job)

def test_validate_job_output_accepts_complete_applied_assessment(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        job, output_path, _output = write_applied_assessment_validation_fixture(root)
        validate_job_output(root, job)
        self.assertTrue(output_path.exists())

def test_validate_job_output_rejects_missing_assessment_id(self):
    self._assert_applied_assessment_invalid(
        lambda output: output.update({"assessments": []}),
        "cover every job paper exactly once",
    )

def test_validate_job_output_rejects_unknown_or_duplicate_assessment_id(self):
    def unknown(output):
        output["assessments"][0]["paper_id"] = "arxiv-unknown"
    self._assert_applied_assessment_invalid(unknown, "unknown paper_id")

    def duplicate(output):
        output["assessments"].append(dict(output["assessments"][0]))
    self._assert_applied_assessment_invalid(duplicate, "repeats paper_id")

def test_validate_job_output_rejects_domain_lane_drift(self):
    def mutate(output):
        output["assessments"][0]["domain_lanes"] = ["finance_modeling"]
    self._assert_applied_assessment_invalid(mutate, "domain_lanes must match")

def test_validate_job_output_rejects_placeholder_assessment_text(self):
    def mutate(output):
        output["assessments"][0]["rationale"] = "TODO"
    self._assert_applied_assessment_invalid(mutate, "placeholder field `rationale`")

def test_validate_job_output_rejects_advance_with_incidental_ai(self):
    def mutate(output):
        output["assessments"][0]["ai_role"] = "incidental"
    self._assert_applied_assessment_invalid(mutate, "advance requires central or supporting AI")

def test_validate_job_output_rejects_hold_with_no_ai(self):
    def mutate(output):
        output["assessments"][0]["outcome"] = "hold"
        output["assessments"][0]["ai_role"] = "none"
    self._assert_applied_assessment_invalid(mutate, "hold requires plausible AI involvement")

def test_validate_job_output_rejects_nonempty_missing_inputs(self):
    self._assert_applied_assessment_invalid(
        lambda output: output.update({"missing_inputs": ["abstract"]}),
        "missing_inputs must equal",
    )
```

Each test should write a real candidate batch, manifest row, and output file, call `validate_job_output`, and assert either the durable success or the specific `OutputValidationError` message. Do not assert that a mock was called.

- [ ] **Step 2: Run the validation tests and verify unsupported-kind failure**

Run:

```bash
uv run python -m unittest tests.test_agent_runner -k applied_assessment -v
```

Expected: the valid record fails with `Unsupported job kind for output validation`.

- [ ] **Step 3: Add assessment field sets and record validation**

In `paper_radio/validation/outputs.py`, define exact root/item fields and enums matching the schema. Implement:

```python
def validate_applied_candidate_assessment_record(
    job: Mapping[str, object], record: Mapping[str, Any], root: Path
) -> None:
    errors: list[str] = []
    root_fields = {"candidate_path", "domain_lane", "paper_ids", "assessments", "citations", "missing_inputs"}
    item_fields = {
        "paper_id", "domain_lanes", "ai_role", "domain_workflow", "affected_decision_or_step",
        "visible_domain_baseline", "validation_settings", "practical_stakes", "risk_flags",
        "research_score_estimate", "podcast_score_estimate", "outcome", "confidence", "rationale",
    }
    missing_root = root_fields - set(record)
    extra_root = set(record) - root_fields
    if missing_root:
        errors.append(f"assessment is missing fields: {', '.join(sorted(missing_root))}")
    if extra_root:
        errors.append(f"assessment has unexpected fields: {', '.join(sorted(extra_root))}")
    candidate_path = str(job.get("candidate_path", ""))
    expected_ids = [str(item) for item in _job_items(job, "paper_ids")]
    if record.get("candidate_path") != candidate_path:
        errors.append("assessment candidate_path must match the job")
    if record.get("domain_lane") != job.get("domain_lane"):
        errors.append("assessment domain_lane must match the job")
    if record.get("paper_ids") != expected_ids:
        errors.append("assessment paper_ids must match the job in order")
    try:
        candidates = read_json(resolve_project_path(root, candidate_path))
    except (FileNotFoundError, json.JSONDecodeError) as error:
        errors.append(f"cannot read assessment candidate_path: {error}")
        candidates = []
    candidate_lanes = {
        str(candidate.get("paper_id")): [str(lane) for lane in candidate.get("candidate_queries", [])]
        for candidate in candidates
        if isinstance(candidate, Mapping) and candidate.get("paper_id")
    }
    assessments = record.get("assessments")
    if not isinstance(assessments, list):
        errors.append("assessments must be a list")
        assessments = []
    seen: set[str] = set()
    for index, assessment in enumerate(assessments):
        if not isinstance(assessment, Mapping):
            errors.append(f"assessments[{index}] must be an object")
            continue
        paper_id = str(assessment.get("paper_id", ""))
        if paper_id not in expected_ids:
            errors.append(f"assessments[{index}] has unknown paper_id {paper_id!r}")
        if paper_id in seen:
            errors.append(f"assessment repeats paper_id {paper_id!r}")
        seen.add(paper_id)
        if assessment.get("domain_lanes") != candidate_lanes.get(paper_id):
            errors.append(f"assessments[{index}] domain_lanes must match candidate metadata")
        missing_item = item_fields - set(assessment)
        extra_item = set(assessment) - item_fields
        if missing_item:
            errors.append(f"assessments[{index}] is missing fields: {', '.join(sorted(missing_item))}")
        if extra_item:
            errors.append(f"assessments[{index}] has unexpected fields: {', '.join(sorted(extra_item))}")
        for field in (
            "domain_workflow", "affected_decision_or_step", "visible_domain_baseline",
            "practical_stakes", "rationale",
        ):
            value = assessment.get(field)
            if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
                errors.append(f"assessments[{index}] has too-short field `{field}`")
            elif _is_placeholder(value):
                errors.append(f"assessments[{index}] has placeholder field `{field}`")
        settings = assessment.get("validation_settings")
        allowed_settings = {
            "prospective", "retrospective", "field", "human_adjudicated",
            "simulation", "benchmark", "mixed", "unclear",
        }
        if not isinstance(settings, list) or not settings or any(item not in allowed_settings for item in settings):
            errors.append(f"assessments[{index}] has invalid validation_settings")
        risk_flags = assessment.get("risk_flags")
        if not isinstance(risk_flags, list) or any(
            not isinstance(item, str)
            or len(item.strip()) < MIN_TRIAGE_LIST_ITEM_CHARS
            or _is_placeholder(item)
            for item in risk_flags
        ):
            errors.append(f"assessments[{index}] has invalid risk_flags")
        for field in ("research_score_estimate", "podcast_score_estimate"):
            score = assessment.get(field)
            if isinstance(score, bool) or not isinstance(score, int | float) or not 0 <= score <= 10:
                errors.append(f"assessments[{index}] has invalid 0-10 score `{field}`")
        role = assessment.get("ai_role")
        outcome = assessment.get("outcome")
        if role not in {"central", "supporting", "incidental", "none", "unclear"}:
            errors.append(f"assessments[{index}] has invalid ai_role")
        if outcome not in {"advance", "hold", "drop"}:
            errors.append(f"assessments[{index}] has invalid outcome")
        if assessment.get("confidence") not in {"low", "medium", "high"}:
            errors.append(f"assessments[{index}] has invalid confidence")
        if outcome == "advance" and role not in {"central", "supporting"}:
            errors.append(f"assessments[{index}] advance requires central or supporting AI")
        if outcome == "hold" and role not in {"central", "supporting", "unclear"}:
            errors.append(f"assessments[{index}] hold requires plausible AI involvement")
    if seen != set(expected_ids):
        errors.append("assessment output must cover every job paper exactly once")
    if record.get("missing_inputs") != []:
        errors.append("assessment missing_inputs must equal []")
    citations = record.get("citations")
    if not isinstance(citations, list) or candidate_path not in {str(item) for item in citations}:
        errors.append(f"assessment citations must include {candidate_path}")
    if errors:
        raise OutputValidationError("Applied assessment output is not production-ready:\n- " + "\n- ".join(errors))
```

Add `validate_applied_candidate_assessment_file` using the same missing-file, malformed-JSON, and object-shape pattern as `validate_candidate_shortlist_file`.

Route `kind == "applied_candidate_assessment"` in `validate_job_output` before the generic shortlist branch.

- [ ] **Step 4: Run assessment validation tests**

Run:

```bash
uv run python -m unittest tests.test_agent_runner -k applied_assessment -v
```

Expected: all valid, completeness, duplicate, lane, placeholder, role/outcome, and missing-input tests pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/validation/outputs.py tests/test_agent_runner.py
git commit -m "Validate applied candidate assessments"
```

---

### Task 5: Build a Resumable Qualified Applied Pool

**Files:**
- Modify: `paper_radio/discovery/applied_assessment.py`
- Modify: `tests/test_applied_triage.py`

- [ ] **Step 1: Write failing pool and idempotence tests**

Add tests for the four filesystem states required by the repository testing skill:

```python
def write_pool_inputs(root: Path, outcomes: list[str]) -> tuple[Path, Path, list[str]]:
    paper_ids = [f"arxiv-2607.{index:05d}" for index in range(1, len(outcomes) + 1)]
    candidate_path = write_candidates(
        root,
        [(paper_id, ["bio_medicine"]) for paper_id in paper_ids],
        abstracts={paper_id: f"Complete abstract for {paper_id}" for paper_id in paper_ids},
    )
    assessment_path = (
        root / "data/triage/applied-assessments/2026-07-11/"
        "arxiv_applied_domain/bio_medicine-0001.json"
    )
    assessment_path.parent.mkdir(parents=True)
    assessment_path.write_text(
        json.dumps(
            {
                "assessments": [
                    substantive_assessment(paper_id, ["bio_medicine"], outcome)
                    for paper_id, outcome in zip(paper_ids, outcomes, strict=True)
                ]
            }
        ),
        encoding="utf-8",
    )
    return candidate_path, assessment_path, paper_ids

def test_pool_keeps_advance_and_hold_and_preserves_original_candidate_records(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path, assessment_path, paper_ids = write_pool_inputs(root, ["advance", "hold", "drop"])
        summary = build_applied_candidate_pool(
            root, candidate_path, [assessment_path], run_date="2026-07-11"
        )
        pool = json.loads(summary.pool_path.read_text(encoding="utf-8"))
        self.assertEqual([row["paper_id"] for row in pool], paper_ids[:2])
        self.assertEqual(pool[0]["abstract"], f"Complete abstract for {paper_ids[0]}")
        self.assertEqual(pool[0]["applied_assessment"]["outcome"], "advance")
        self.assertEqual(summary.counts, {"advance": 1, "hold": 1, "drop": 1})

def test_pool_rejects_assessment_coverage_gap_before_writing_output(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path, assessment_path, _paper_ids = write_pool_inputs(root, ["advance", "hold"])
        output = json.loads(assessment_path.read_text(encoding="utf-8"))
        output["assessments"].pop()
        assessment_path.write_text(json.dumps(output), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "coverage mismatch"):
            build_applied_candidate_pool(root, candidate_path, [assessment_path], run_date="2026-07-11")
        self.assertFalse(
            (root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json").exists()
        )

def test_pool_rejects_all_hold_or_drop_without_writing_output(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path, assessment_path, _paper_ids = write_pool_inputs(root, ["hold", "drop"])
        with self.assertRaisesRegex(RuntimeError, "no advance candidates"):
            build_applied_candidate_pool(root, candidate_path, [assessment_path], run_date="2026-07-11")

def test_pool_second_run_preserves_existing_enrichment_when_inputs_are_unchanged(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path, assessment_path, _paper_ids = write_pool_inputs(root, ["advance"])
        summary = build_applied_candidate_pool(root, candidate_path, [assessment_path], run_date="2026-07-11")
        pool = json.loads(summary.pool_path.read_text(encoding="utf-8"))
        pool[0]["affiliation_source"] = "html"
        summary.pool_path.write_text(json.dumps(pool), encoding="utf-8")
        build_applied_candidate_pool(root, candidate_path, [assessment_path], run_date="2026-07-11")
        persisted = json.loads(summary.pool_path.read_text(encoding="utf-8"))
        self.assertEqual(persisted[0]["affiliation_source"], "html")

def test_pool_rebuilds_when_an_assessment_outcome_changes(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path, assessment_path, paper_ids = write_pool_inputs(root, ["advance", "hold"])
        summary = build_applied_candidate_pool(root, candidate_path, [assessment_path], run_date="2026-07-11")
        output = json.loads(assessment_path.read_text(encoding="utf-8"))
        output["assessments"][1]["outcome"] = "drop"
        assessment_path.write_text(json.dumps(output), encoding="utf-8")
        build_applied_candidate_pool(root, candidate_path, [assessment_path], run_date="2026-07-11")
        rebuilt = json.loads(summary.pool_path.read_text(encoding="utf-8"))
        self.assertEqual([row["paper_id"] for row in rebuilt], [paper_ids[0]])
```

The happy-path assertion must inspect the written JSON rather than a mock:

```python
pool = json.loads(summary.pool_path.read_text(encoding="utf-8"))
self.assertEqual([row["paper_id"] for row in pool], [advance_id, hold_id])
self.assertEqual(pool[0]["abstract"], original_abstract)
self.assertEqual(pool[0]["applied_assessment"]["outcome"], "advance")
self.assertEqual(pool[0]["applied_assessment_path"], assessment_path)
self.assertEqual(summary.counts, {"advance": 1, "hold": 1, "drop": 1})
```

The second-run test should add `affiliation_source: "html"` to the pool, call the builder again with unchanged inputs, and assert the field remains. The stale-output test should change `hold` to `drop`, rebuild, and assert the candidate disappears.

- [ ] **Step 2: Run tests and verify missing implementation**

Run:

```bash
uv run python -m unittest tests.test_applied_triage -k pool -v
```

Expected: failures report missing `build_applied_candidate_pool`.

- [ ] **Step 3: Implement complete coverage merge and base-subset idempotence**

Add to `paper_radio/discovery/applied_assessment.py`:

```python
@dataclass(frozen=True)
class AppliedPoolSummary:
    pool_path: Path
    assessment_paths: tuple[str, ...]
    counts: dict[str, int]

def _pool_path(root: Path, run_date: str, source: str) -> Path:
    return root / "data" / "triage" / "applied-pools" / run_date / f"{source}.json"

POOL_ENRICHMENT_FIELDS = {
    "author_affiliations", "affiliation_source", "email_domains", "trusted_orgs",
    "venue_acceptance", "hf_daily_date", "hf_daily_upvotes", "hf_github_stars",
}

def _existing_pool_matches_base(existing: object, expected: list[dict[str, Any]]) -> bool:
    if not isinstance(existing, list) or len(existing) != len(expected):
        return False
    for actual, base in zip(existing, expected, strict=True):
        if not isinstance(actual, Mapping):
            return False
        if any(
            actual.get(key) != value
            for key, value in base.items()
            if key not in POOL_ENRICHMENT_FIELDS
        ):
            return False
    return True

def build_applied_candidate_pool(
    root: Path,
    candidate_path: Path,
    assessment_paths: list[Path],
    *,
    run_date: str,
) -> AppliedPoolSummary:
    resolved_candidate_path = resolve_project_path(root, candidate_path)
    candidates = read_json(resolved_candidate_path)
    if not isinstance(candidates, list):
        raise ValueError(f"Expected candidate list in {resolved_candidate_path}")
    candidates_by_id = {
        str(candidate["paper_id"]): dict(candidate)
        for candidate in candidates
        if isinstance(candidate, Mapping) and candidate.get("paper_id")
    }
    assessments_by_id: dict[str, tuple[dict[str, Any], str]] = {}
    relative_assessment_paths: list[str] = []
    for assessment_path in assessment_paths:
        resolved = resolve_project_path(root, assessment_path)
        relative = project_relative(root, resolved)
        relative_assessment_paths.append(relative)
        output = read_json(resolved)
        for assessment in output.get("assessments", []):
            paper_id = str(assessment.get("paper_id", ""))
            if paper_id in assessments_by_id:
                raise ValueError(f"Duplicate applied assessment for {paper_id}")
            assessments_by_id[paper_id] = (dict(assessment), relative)
    expected_ids = set(candidates_by_id)
    if set(assessments_by_id) != expected_ids:
        missing = sorted(expected_ids - set(assessments_by_id))
        unknown = sorted(set(assessments_by_id) - expected_ids)
        raise ValueError(f"Applied assessment coverage mismatch; missing={missing}, unknown={unknown}")
    counts = {outcome: 0 for outcome in ("advance", "hold", "drop")}
    expected_pool: list[dict[str, Any]] = []
    for candidate in candidates:
        paper_id = str(candidate["paper_id"])
        assessment, relative_path = assessments_by_id[paper_id]
        outcome = str(assessment["outcome"])
        counts[outcome] += 1
        if outcome in {"advance", "hold"}:
            expected_pool.append(
                {
                    **dict(candidate),
                    "applied_assessment_path": relative_path,
                    "applied_assessment": assessment,
                }
            )
    if counts["advance"] == 0:
        raise RuntimeError("Applied assessment produced no advance candidates")
    output_path = _pool_path(root, run_date, resolved_candidate_path.stem)
    if output_path.exists():
        existing = read_json(output_path)
        if _existing_pool_matches_base(existing, expected_pool):
            return AppliedPoolSummary(output_path, tuple(relative_assessment_paths), counts)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(expected_pool, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return AppliedPoolSummary(output_path, tuple(relative_assessment_paths), counts)
```

Import `json` and `project_relative`. Validate duplicate candidate IDs before building the mapping; do not silently let a dictionary overwrite them.

- [ ] **Step 4: Run pool tests twice**

Run:

```bash
uv run python -m unittest tests.test_applied_triage -k pool -v
uv run python -m unittest tests.test_applied_triage -k pool -v
```

Expected: both runs pass; the explicit second-run test proves persisted enrichment is not erased.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/applied_assessment.py tests/test_applied_triage.py
git commit -m "Build resumable applied candidate pools"
```

---

### Task 6: Plan the Applied Editorial Shortlist and Build Its Prompt

**Files:**
- Create: `paper_radio/discovery/applied_shortlist.py`
- Modify: `paper_radio/prompts/applied_triage.py`
- Modify: `paper_radio/prompts/__init__.py`
- Modify: `tests/test_applied_triage.py`
- Modify: `tests/test_agent_jobs.py`

- [ ] **Step 1: Write failing manifest and prompt data-contract tests**

Add:

```python
def write_enriched_pool_fixture(root: Path) -> tuple[Path, list[str]]:
    candidate_path, assessment_path, paper_ids = write_pool_inputs(root, ["advance"])
    summary = build_applied_candidate_pool(
        root, candidate_path, [assessment_path], run_date="2026-07-11"
    )
    pool = json.loads(summary.pool_path.read_text(encoding="utf-8"))
    pool[0].update(
        {
            "trusted_orgs": ["University of Oxford"],
            "affiliation_source": "html",
            "venue_acceptance": "Nature",
            "hf_daily_upvotes": 12,
        }
    )
    summary.pool_path.write_text(json.dumps(pool), encoding="utf-8")
    return summary.pool_path, [assessment_path.relative_to(root).as_posix()]

def test_applied_shortlist_manifest_declares_pool_assessments_and_angle_history(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pool_path, assessment_paths = write_enriched_pool_fixture(root)

        plan = write_applied_shortlist_job_manifest(
            root,
            pool_path,
            assessment_paths,
            max_selected=10,
            episode_type="applied_domain_ml_roundup",
        )
        job = find_job(manifest_path_for_kind(root, "applied_candidate_shortlist"), plan.job_id)

    self.assertEqual(job["candidate_path"], "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json")
    self.assertEqual(job["assessment_paths"], assessment_paths)
    self.assertEqual(
        job["input_paths"],
        [job["candidate_path"], *assessment_paths, "data/series/episode_angles.jsonl"],
    )
    self.assertEqual(plan.output_path, "data/triage/shortlists/2026-07-11/arxiv_applied_domain.json")

def test_applied_shortlist_prompt_embeds_assessment_and_enrichment_not_pdf_urls(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pool_path, assessment_paths = write_enriched_pool_fixture(root)
        angle_path = root / "data/series/episode_angles.jsonl"
        angle_path.parent.mkdir(parents=True)
        angle_path.write_text("", encoding="utf-8")
        plan = write_applied_shortlist_job_manifest(root, pool_path, assessment_paths)
        job = find_job(manifest_path_for_kind(root, "applied_candidate_shortlist"), plan.job_id)
        prompt = build_job_prompt(job, root=root)

        self.assertIn('"outcome": "advance"', prompt)
        self.assertIn('"domain_workflow"', prompt)
        self.assertIn('"trusted_orgs": [', prompt)
        self.assertIn('"venue_acceptance"', prompt)
        self.assertIn('"hf_daily_upvotes"', prompt)
        self.assertNotIn("pdf_url", prompt)
```

The prompt test asserts stable embedded fields and paths, not exact prose.

- [ ] **Step 2: Run focused tests and verify missing module/functions**

Run:

```bash
uv run python -m unittest tests.test_applied_triage tests.test_agent_jobs -k applied_shortlist -v
```

Expected: import or missing-function failures.

- [ ] **Step 3: Implement applied shortlist manifest planning**

Create `paper_radio/discovery/applied_shortlist.py`:

```python
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.io import read_json, upsert_jsonl_by_key
from paper_radio.core.paths import project_relative, resolve_project_path
from paper_radio.discovery.shortlist import DEFAULT_SHORTLIST_LIMIT, read_candidate_shortlist_paper_ids

@dataclass(frozen=True)
class AppliedShortlistPlan:
    job_id: str
    output_path: str

def write_applied_shortlist_job_manifest(
    root: Path,
    pool_path: Path,
    assessment_paths: list[str],
    *,
    max_selected: int = DEFAULT_SHORTLIST_LIMIT,
    episode_type: str = "applied_domain_ml_roundup",
) -> AppliedShortlistPlan:
    if max_selected < 1 or max_selected > DEFAULT_SHORTLIST_LIMIT:
        raise ValueError(f"max_selected must be between 1 and {DEFAULT_SHORTLIST_LIMIT}")
    resolved = resolve_project_path(root, pool_path)
    candidates = read_json(resolved)
    if not isinstance(candidates, list) or not candidates:
        raise ValueError(f"Expected non-empty applied pool in {resolved}")
    run_date = resolved.parent.name
    source = resolved.stem
    relative_pool = project_relative(root, resolved)
    output_path = f"data/triage/shortlists/{run_date}/{source}.json"
    job_id = f"applied-candidate-shortlist-{run_date}-{source}"
    job: dict[str, Any] = {
        "job_id": job_id,
        "kind": "applied_candidate_shortlist",
        "candidate_path": relative_pool,
        "assessment_paths": list(assessment_paths),
        "input_paths": [relative_pool, *assessment_paths, "data/series/episode_angles.jsonl"],
        "output_path": output_path,
        "max_selected": max_selected,
        "episode_type": episode_type,
        "candidate_count": len(candidates),
    }
    upsert_jsonl_by_key(manifest_path_for_kind(root, "applied_candidate_shortlist"), [job])
    return AppliedShortlistPlan(job_id, output_path)

read_applied_shortlist_paper_ids = read_candidate_shortlist_paper_ids
```

- [ ] **Step 4: Implement and route the applied shortlist prompt**

Add `build_applied_candidate_shortlist_prompt` to `paper_radio/prompts/applied_triage.py`. Embed only:

```python
APPLIED_SHORTLIST_INPUT_FIELDS = (
    "paper_id", "title", "authors", "categories", "candidate_queries",
    "candidate_query_labels", "trusted_orgs", "affiliation_source",
    "venue_acceptance", "hf_daily_upvotes", "applied_assessment_path",
    "applied_assessment",
)

def build_applied_candidate_shortlist_prompt(job: dict[str, Any], root: Path | None = None) -> str:
    project_root = root or Path.cwd()
    candidate_path = str(job["candidate_path"])
    loaded = read_json(resolve_project_path(project_root, candidate_path))
    embedded = [
        {field: candidate[field] for field in APPLIED_SHORTLIST_INPUT_FIELDS if field in candidate}
        for candidate in loaded
        if isinstance(candidate, dict)
    ]
    assessment_paths = [str(path) for path in job.get("assessment_paths", [])]
    angle_history = build_angle_history_context(project_root, job)
    return f"""Choose the applied-domain papers that deserve isolated full review.

Job ID: {job["job_id"]}
Qualified pool: {candidate_path}
Assessment paths: {json.dumps(assessment_paths)}
Output path: {job["output_path"]}
Maximum selected: {job.get("max_selected", 10)}
Required schema: {schema_path_for_kind(job["kind"])}

Use only the embedded pool and prior angle history. Draw primarily from advance candidates. Select at most two
hold candidates for genuine uncertainty, exploration, contrast, or critique value. When advance candidates span
three or more primary domain lanes and at least three papers are selected, preserve three primary lanes. Treat
organization and venue as priors, never gates, and popularity as attention rather than quality. Keep research and
podcast estimates separate. Select fewer than ten instead of filler. Return missing_inputs as an empty list and cite
the pool plus every assessment path.

Series angle history:
{angle_history}

Embedded qualified candidates:
{json.dumps(embedded, indent=2, ensure_ascii=False)}

Return only JSON matching the schema.
"""
```

Route `kind == "applied_candidate_shortlist"` in `paper_radio/prompts/__init__.py`.

- [ ] **Step 5: Run tests**

Run:

```bash
uv run python -m unittest tests.test_applied_triage tests.test_agent_jobs -v
```

Expected: all assessment and shortlist planning/prompt tests pass.

- [ ] **Step 6: Commit**

```bash
git add paper_radio/discovery/applied_shortlist.py paper_radio/prompts/applied_triage.py \
  paper_radio/prompts/__init__.py tests/test_applied_triage.py tests/test_agent_jobs.py
git commit -m "Plan applied editorial shortlists"
```

---

### Task 7: Validate Applied Shortlist Membership, Holds, and Diversity

**Files:**
- Modify: `paper_radio/validation/outputs.py`
- Modify: `tests/test_agent_runner.py`

- [ ] **Step 1: Write failing applied-shortlist validation tests**

Add a valid fixture whose pool has four `advance` papers from three primary lanes and one `hold`. Add these tests:

```python
def applied_pool_candidate(paper_id: str, lane: str, outcome: str) -> dict[str, object]:
    assessment = substantive_applied_assessment(paper_id, [lane], outcome)
    return {
        "paper_id": paper_id,
        "title": f"Applied paper {paper_id}",
        "candidate_queries": [lane],
        "applied_assessment_path": f"data/triage/applied-assessments/2026-07-11/arxiv/{lane}-0001.json",
        "applied_assessment": assessment,
    }

def selected_applied_paper(candidate: dict[str, object]) -> dict[str, object]:
    assessment = candidate["applied_assessment"]
    return {
        "paper_id": candidate["paper_id"],
        "title": candidate["title"],
        "domain_lanes": assessment["domain_lanes"],
        "ai_role": assessment["ai_role"],
        "applied_workflow_summary": "The model supports a concrete expert workflow and consequential step.",
        "applied_evidence_rationale": "The abstract exposes the workflow, comparison, and validation setting.",
        "research_score_estimate": 7.0,
        "podcast_score_estimate": 7.0,
        "selection_rationale": "This candidate adds strong applied evidence and portfolio contrast.",
        "expected_episode_value": "The paper supports a source-grounded comparison after full review.",
        "episode_role": "comparison",
    }

def write_applied_shortlist_validation_fixture(
    root: Path,
    *,
    advance_lanes: tuple[str, ...] = ("bio_medicine", "finance_modeling", "chemistry_materials", "bio_medicine"),
) -> tuple[dict[str, object], Path, dict[str, object], list[dict[str, object]]]:
    advances = [
        applied_pool_candidate(f"arxiv-2607.{index:05d}", lane, "advance")
        for index, lane in enumerate(advance_lanes, start=1)
    ]
    holds = [
        applied_pool_candidate(f"arxiv-2607.{index:05d}", "social_policy_human_systems", "hold")
        for index in range(20, 23)
    ]
    pool = [*advances, *holds]
    candidate_relpath = "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json"
    candidate_path = root / candidate_relpath
    candidate_path.parent.mkdir(parents=True)
    candidate_path.write_text(json.dumps(pool), encoding="utf-8")
    assessment_paths = sorted({str(candidate["applied_assessment_path"]) for candidate in pool})
    job: dict[str, object] = {
        "kind": "applied_candidate_shortlist",
        "candidate_path": candidate_relpath,
        "assessment_paths": assessment_paths,
        "max_selected": 10,
        "output_path": "data/triage/shortlists/2026-07-11/arxiv_applied_domain.json",
    }
    output: dict[str, object] = {
        "candidate_path": candidate_relpath,
        "assessment_paths": assessment_paths,
        "max_selected": 10,
        "prior_angle_use": "Prior angles informed contrast but did not force reuse.",
        "selected_papers": [selected_applied_paper(candidate) for candidate in advances[:3]],
        "portfolio_rationale": "The portfolio preserves strong applied evidence across three primary lanes.",
        "notable_rejected_themes": [],
        "citations": [candidate_relpath, *assessment_paths],
        "missing_inputs": [],
    }
    output_path = root / str(job["output_path"])
    output_path.parent.mkdir(parents=True)
    output_path.write_text(json.dumps(output), encoding="utf-8")
    return job, output_path, output, pool

def _assert_applied_shortlist_invalid(self, mutate, message: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        job, output_path, output, pool = write_applied_shortlist_validation_fixture(root)
        mutate(output, pool)
        output_path.write_text(json.dumps(output), encoding="utf-8")
        with self.assertRaisesRegex(OutputValidationError, message):
            validate_job_output(root, job)

def test_validate_job_output_accepts_applied_shortlist_with_three_primary_lanes(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        job, output_path, _output, _pool = write_applied_shortlist_validation_fixture(root)
        validate_job_output(root, job)
        self.assertTrue(output_path.exists())

def test_validate_job_output_rejects_unknown_applied_pool_id(self):
    def mutate(output, _pool):
        output["selected_papers"][0]["paper_id"] = "arxiv-unknown"
    self._assert_applied_shortlist_invalid(mutate, "unknown paper_id")

def test_validate_job_output_rejects_more_than_two_hold_papers(self):
    def mutate(output, pool):
        output["selected_papers"] = [selected_applied_paper(candidate) for candidate in pool[-3:]]
    self._assert_applied_shortlist_invalid(mutate, "at most two hold")

def test_validate_job_output_rejects_fewer_than_three_primary_lanes_when_available(self):
    def mutate(output, pool):
        output["selected_papers"] = [
            selected_applied_paper(pool[0]),
            selected_applied_paper(pool[3]),
            selected_applied_paper(pool[4]),
        ]
    self._assert_applied_shortlist_invalid(mutate, "three primary domain lanes")

def test_validate_job_output_allows_fewer_than_three_lanes_when_pool_has_only_two(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        job, output_path, output, pool = write_applied_shortlist_validation_fixture(
            root, advance_lanes=("bio_medicine", "finance_modeling", "bio_medicine")
        )
        output["selected_papers"] = [selected_applied_paper(candidate) for candidate in pool[:3]]
        output_path.write_text(json.dumps(output), encoding="utf-8")
        validate_job_output(root, job)

def test_validate_job_output_rejects_ai_role_or_domain_lane_drift(self):
    def mutate(output, _pool):
        output["selected_papers"][0]["ai_role"] = "none"
        output["selected_papers"][1]["domain_lanes"] = ["security_software_operations"]
    self._assert_applied_shortlist_invalid(mutate, "must match assessment")

def test_validate_job_output_rejects_missing_assessment_citations(self):
    def mutate(output, _pool):
        output["citations"] = [output["candidate_path"]]
    self._assert_applied_shortlist_invalid(mutate, "citations must include")

def test_validate_job_output_rejects_placeholder_applied_rationale(self):
    def mutate(output, _pool):
        output["selected_papers"][0]["applied_evidence_rationale"] = "TODO"
    self._assert_applied_shortlist_invalid(mutate, "placeholder")
```

Use pool files with nested `applied_assessment` records. The diversity tests must count `candidate_queries[0]`, not multiple lanes attached to one paper.

- [ ] **Step 2: Run and verify unsupported-kind failure**

Run:

```bash
uv run python -m unittest tests.test_agent_runner -k applied_shortlist -v
```

Expected: the valid shortlist fails because `applied_candidate_shortlist` is not routed in output validation.

- [ ] **Step 3: Implement exact applied-shortlist validation**

Add exact root and item field sets matching the schema. Implement `validate_applied_candidate_shortlist_record` with these durable checks:

```python
root_fields = {
    "candidate_path", "assessment_paths", "max_selected", "prior_angle_use",
    "selected_papers", "portfolio_rationale", "notable_rejected_themes",
    "citations", "missing_inputs",
}
item_fields = {
    "paper_id", "title", "domain_lanes", "ai_role", "applied_workflow_summary",
    "applied_evidence_rationale", "research_score_estimate", "podcast_score_estimate",
    "selection_rationale", "expected_episode_value", "episode_role",
}
missing_root = root_fields - set(record)
extra_root = set(record) - root_fields
if missing_root:
    errors.append(f"applied shortlist is missing fields: {', '.join(sorted(missing_root))}")
if extra_root:
    errors.append(f"applied shortlist has unexpected fields: {', '.join(sorted(extra_root))}")
candidate_path = str(job.get("candidate_path", ""))
assessment_paths = [str(path) for path in _job_items(job, "assessment_paths")]
max_selected = job.get("max_selected", 10)
if record.get("candidate_path") != candidate_path:
    errors.append("applied shortlist candidate_path must match the job")
if record.get("assessment_paths") != assessment_paths:
    errors.append("applied shortlist assessment_paths must match the job")
if record.get("max_selected") != max_selected:
    errors.append("applied shortlist max_selected must match the job")
pool = read_json(resolve_project_path(root, candidate_path))
pool_by_id = {str(candidate["paper_id"]): candidate for candidate in pool}
advance_primary_lanes = {
    str(candidate["candidate_queries"][0])
    for candidate in pool
    if candidate.get("applied_assessment", {}).get("outcome") == "advance"
}
selected_papers = record.get("selected_papers")
if not isinstance(selected_papers, list) or not selected_papers:
    errors.append("applied shortlist selected_papers must be a non-empty list")
    selected_papers = []
elif not isinstance(max_selected, int) or len(selected_papers) > max_selected:
    errors.append(f"applied shortlist selected more than {max_selected} papers")
selected_primary_lanes: set[str] = set()
selected_ids: set[str] = set()
hold_count = 0
for selected in selected_papers:
    missing_item = item_fields - set(selected)
    extra_item = set(selected) - item_fields
    if missing_item:
        errors.append(f"selected paper is missing fields: {', '.join(sorted(missing_item))}")
    if extra_item:
        errors.append(f"selected paper has unexpected fields: {', '.join(sorted(extra_item))}")
    paper_id = str(selected.get("paper_id", ""))
    if paper_id in selected_ids:
        errors.append(f"applied shortlist repeats paper_id {paper_id!r}")
    selected_ids.add(paper_id)
    candidate = pool_by_id.get(paper_id)
    if candidate is None:
        errors.append(f"selected paper has unknown paper_id {paper_id!r}")
        continue
    assessment = candidate.get("applied_assessment", {})
    if assessment.get("outcome") == "hold":
        hold_count += 1
    if selected.get("domain_lanes") != assessment.get("domain_lanes"):
        errors.append(f"selected paper {paper_id} domain_lanes must match assessment")
    if selected.get("ai_role") != assessment.get("ai_role"):
        errors.append(f"selected paper {paper_id} ai_role must match assessment")
    for field in (
        "title", "applied_workflow_summary", "applied_evidence_rationale",
        "selection_rationale", "expected_episode_value",
    ):
        value = selected.get(field)
        if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS:
            errors.append(f"selected paper {paper_id} has too-short field `{field}`")
        elif _is_placeholder(value):
            errors.append(f"selected paper {paper_id} has placeholder field `{field}`")
    if selected.get("episode_role") not in {"anchor", "comparison", "critique", "supporting"}:
        errors.append(f"selected paper {paper_id} has invalid episode_role")
    for field in ("research_score_estimate", "podcast_score_estimate"):
        score = selected.get(field)
        if isinstance(score, bool) or not isinstance(score, int | float) or not 0 <= score <= 10:
            errors.append(f"selected paper {paper_id} has invalid 0-10 score `{field}`")
    selected_primary_lanes.add(str(candidate["candidate_queries"][0]))
if hold_count > 2:
    errors.append("applied shortlist may select at most two hold candidates")
if len(advance_primary_lanes) >= 3 and len(selected_papers) >= 3 and len(selected_primary_lanes) < 3:
    errors.append("applied shortlist must preserve three primary domain lanes when available")
for field in ("prior_angle_use", "portfolio_rationale"):
    value = record.get(field)
    if not isinstance(value, str) or len(value.strip()) < MIN_SHORTLIST_TEXT_CHARS or _is_placeholder(value):
        errors.append(f"applied shortlist has invalid field `{field}`")
if not isinstance(record.get("notable_rejected_themes"), list):
    errors.append("applied shortlist notable_rejected_themes must be a list")
if record.get("missing_inputs") != []:
    errors.append("applied shortlist missing_inputs must equal []")
citations = record.get("citations")
required_citations = {candidate_path, *assessment_paths}
if not isinstance(citations, list) or not required_citations.issubset({str(item) for item in citations}):
    errors.append("applied shortlist citations must include pool and every assessment path")
```

Add `validate_applied_candidate_shortlist_file` and route it in `validate_job_output`.

- [ ] **Step 4: Run applied validation and full runner tests**

Run:

```bash
uv run python -m unittest tests.test_agent_runner -k applied_shortlist -v
uv run python -m unittest tests.test_agent_runner -v
```

Expected: all runner and output validation tests pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/validation/outputs.py tests/test_agent_runner.py
git commit -m "Validate applied editorial shortlists"
```

---

### Task 8: Route Applied Daily Runs Through Both Triage Stages

**Files:**
- Modify: `paper_radio/episodes/daily.py:1-440`
- Modify: `tests/test_daily_run.py:1-770`

- [ ] **Step 1: Replace the old applied integration expectation with the new ordered outcome test**

Add these helpers to `DailyRunTest` so the tests write real schema-shaped inputs and outputs:

```python
def write_applied_candidates(self, root: Path, run_date: str, *, count: int) -> Path:
    paper_ids = [f"arxiv-2607.{index:05d}" for index in range(count)]
    path = self.write_candidates(root, run_date, paper_ids, source="arxiv_applied_domain")
    rows = json.loads(path.read_text(encoding="utf-8"))
    lanes = ("bio_medicine", "finance_modeling", "chemistry_materials")
    for index, row in enumerate(rows):
        row["abstract"] = f"Complete applied workflow abstract for {row['paper_id']}"
        row["candidate_queries"] = [lanes[index % len(lanes)]]
        row["candidate_query_labels"] = [lanes[index % len(lanes)].replace("_", " ").title()]
        row["candidate_submitted_date"] = "2026-07-09"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path

def write_applied_assessment_record(
    self,
    root: Path,
    candidate_path: Path,
    plan: AppliedAssessmentPlan,
    *,
    outcome: str,
) -> None:
    candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
    by_id = {row["paper_id"]: row for row in candidates}
    assessments = []
    for paper_id in plan.paper_ids:
        lanes = by_id[paper_id]["candidate_queries"]
        assessments.append(
            {
                "paper_id": paper_id,
                "domain_lanes": lanes,
                "ai_role": "central" if outcome == "advance" else "unclear",
                "domain_workflow": "A domain expert uses the model inside a concrete evidence workflow.",
                "affected_decision_or_step": "The model changes which evidence receives expert attention.",
                "visible_domain_baseline": "The abstract names an expert or prior-system comparison.",
                "validation_settings": ["retrospective"],
                "practical_stakes": "A wrong result could distort a consequential domain decision.",
                "risk_flags": ["retrospective validation"],
                "research_score_estimate": 7.0,
                "podcast_score_estimate": 7.0,
                "outcome": outcome,
                "confidence": "medium",
                "rationale": "The abstract supports the assigned applied relevance outcome.",
            }
        )
    relative_candidate_path = candidate_path.relative_to(root).as_posix()
    output_path = root / plan.output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(
            {
                "candidate_path": relative_candidate_path,
                "domain_lane": plan.primary_domain_lane,
                "paper_ids": list(plan.paper_ids),
                "assessments": assessments,
                "citations": [relative_candidate_path],
                "missing_inputs": [],
            }
        ),
        encoding="utf-8",
    )
```

Update the applied happy-path test so its fake runner writes assessment shards, then the applied shortlist, then reviews. Assert on durable event ordering:

```python
self.assertEqual(
    events,
    [
        "assessment:bio_medicine-0001",
        "assessment:scientific_discovery-0001",
        "pool",
        "enrichment",
        "applied_shortlist",
        *[f"review:{paper_id}" for paper_id in shortlisted_ids],
        "episode_selection",
        "episode_runner",
    ],
)
self.assertEqual(report.candidate_path, full_candidate_path)
self.assertEqual(report.applied_pool_path, pool_path)
self.assertEqual(report.applied_pool_counts, {"advance": 8, "hold": 2, "drop": 10})
self.assertEqual(report.applied_assessment_jobs_run, 2)
```

Add independent tests for:

```python
def test_applied_run_stops_before_enrichment_when_assessment_has_no_advance(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path = self.write_candidates(
            root,
            "2026-07-11",
            [f"arxiv-2607.{index:05d}" for index in range(10)],
            source="arxiv_applied_domain",
        )
        with (
            patch(
                "paper_radio.episodes.daily._ensure_applied_pool",
                side_effect=RuntimeError("Applied assessment produced no advance candidates"),
            ),
            patch(
                "paper_radio.episodes.daily.enrich_candidate_batch",
                side_effect=AssertionError("must not enrich"),
            ),
            self.assertRaisesRegex(RuntimeError, "no advance candidates"),
        ):
            run_daily(
                root=root,
                run_date="2026-07-11",
                candidate_path=candidate_path,
                preset_name="applied",
                skip_enrichment=False,
            )
        self.assertFalse((root / "data/triage/evidence/2026-07-11/arxiv_applied_domain.json").exists())

def test_applied_run_resumes_valid_assessments_without_rerunning_jobs(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        candidate_path = self.write_applied_candidates(root, "2026-07-11", count=10)
        plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")
        for plan in plans:
            self.write_applied_assessment_record(root, candidate_path, plan, outcome="advance")
        with patch("paper_radio.episodes.daily.run_job", side_effect=AssertionError("must resume")):
            summary, resumed_plans, jobs_run = _ensure_applied_pool(
                root, candidate_path, "2026-07-11", "codex", fresh=False
            )
        self.assertEqual([plan.job_id for plan in resumed_plans], [plan.job_id for plan in plans])
        self.assertEqual(jobs_run, 0)
        self.assertEqual(len(json.loads(summary.pool_path.read_text(encoding="utf-8"))), 10)

def test_applied_fresh_run_removes_stale_assessment_pool_and_shortlist_outputs(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        stale_paths = [
            root / "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio-0001.json",
            root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json",
            root / "data/triage/shortlists/2026-07-11/arxiv_applied_domain.json",
            root / "data/triage/evidence/2026-07-11/arxiv_applied_domain.json",
        ]
        for path in stale_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", encoding="utf-8")
        self.write_applied_candidates(root, "2026-07-11", count=10)

        def stop_after_cleanup(*_args, **_kwargs):
            self.assertTrue(all(not path.exists() for path in stale_paths))
            raise RuntimeError("cleanup observed")

        with (
            patch("paper_radio.episodes.daily.fetch_candidates_for_preset", side_effect=stop_after_cleanup),
            self.assertRaisesRegex(RuntimeError, "cleanup observed"),
        ):
            run_daily(root=root, run_date="2026-07-11", preset_name="applied", fresh=True)

def test_applied_run_never_enriches_dropped_candidates(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        full_path = self.write_applied_candidates(root, "2026-07-11", count=10)
        pool_path = root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json"
        pool_path.parent.mkdir(parents=True)
        retained = json.loads(full_path.read_text(encoding="utf-8"))[:3]
        pool_path.write_text(json.dumps(retained), encoding="utf-8")
        summary = AppliedPoolSummary(
            pool_path=pool_path,
            assessment_paths=("data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio-0001.json",),
            counts={"advance": 2, "hold": 1, "drop": 7},
        )

        def inspect_enrichment(_root, actual_path, **_kwargs):
            self.assertEqual(actual_path, pool_path)
            self.assertEqual(len(json.loads(actual_path.read_text(encoding="utf-8"))), 3)
            raise RuntimeError("pool-only enrichment observed")

        with (
            patch("paper_radio.episodes.daily._ensure_applied_pool", return_value=(summary, [], 0)),
            patch("paper_radio.episodes.daily.enrich_candidate_batch", side_effect=inspect_enrichment),
            self.assertRaisesRegex(RuntimeError, "pool-only enrichment observed"),
        ):
            run_daily(
                root=root,
                run_date="2026-07-11",
                candidate_path=full_path,
                preset_name="applied",
            )

def test_frontier_run_keeps_enrichment_then_generic_shortlist_order(self):
    # Retain and rename the existing `test_run_daily_enriches_candidate_batch_before_shortlisting`;
    # its durable `events == ["enrich", "shortlist"]` assertion is the frontier regression contract.
    self.test_run_daily_enriches_candidate_batch_before_shortlisting()
```

Assert on files, returned report values, and raised validation errors. Do not assert only that mocks were called.

- [ ] **Step 2: Run daily tests and verify old applied ordering fails**

Run:

```bash
uv run python -m unittest tests.test_daily_run -v
```

Expected: applied tests fail because `run_daily` still enriches the full candidate batch and runs `candidate_shortlist` directly.

- [ ] **Step 3: Extend `DailyRunReport` with applied lineage**

Add fields and JSON rendering:

```python
applied_assessment_job_ids: list[str]
applied_assessment_paths: list[Path]
applied_assessment_jobs_run: int
applied_pool_path: Path | None
applied_pool_counts: dict[str, int]
```

Frontier reports use empty lists, zero, `None`, and `{}`.

- [ ] **Step 4: Add applied assessment and shortlist ensure helpers**

Import the new modules and add:

```python
def _ensure_applied_pool(
    root: Path,
    candidate_path: Path,
    run_date: str,
    agent: str,
    fresh: bool,
) -> tuple[AppliedPoolSummary, list[AppliedAssessmentPlan], int]:
    plans = write_applied_assessment_job_manifests(root, candidate_path, run_date=run_date)
    if not plans:
        raise RuntimeError(f"No applied assessment jobs were planned for daily run {run_date}")
    jobs_run = 0
    for plan in plans:
        output_path = resolve_project_path(root, plan.output_path)
        jobs_run += int(
            _ensure_agent_output(
                root=root,
                manifest_kind="applied_candidate_assessment",
                job_id=plan.job_id,
                output_path=output_path,
                agent=agent,
                fresh=fresh,
            )
        )
    summary = build_applied_candidate_pool(
        root,
        candidate_path,
        [resolve_project_path(root, plan.output_path) for plan in plans],
        run_date=run_date,
    )
    return summary, plans, jobs_run

def _ensure_applied_shortlist(
    root: Path,
    pool: AppliedPoolSummary,
    episode_type: str,
    agent: str,
    fresh: bool,
) -> tuple[str, Path, bool, list[str]]:
    plan = write_applied_shortlist_job_manifest(
        root,
        pool.pool_path,
        list(pool.assessment_paths),
        episode_type=episode_type,
    )
    output_path = resolve_project_path(root, plan.output_path)
    ran = _ensure_agent_output(
        root=root,
        manifest_kind="applied_candidate_shortlist",
        job_id=plan.job_id,
        output_path=output_path,
        agent=agent,
        fresh=fresh,
    )
    return plan.job_id, output_path, ran, read_applied_shortlist_paper_ids(output_path)
```

- [ ] **Step 5: Add precise applied `--fresh` cleanup**

Before fetching a fresh applied candidate batch, remove:

```python
root / "data" / "triage" / "applied-assessments" / run_date / preset.output_name
root / "data" / "triage" / "applied-pools" / run_date / f"{preset.output_name}.json"
root / "data" / "triage" / "shortlists" / run_date / f"{preset.output_name}.json"
root / "data" / "triage" / "evidence" / run_date / f"{preset.output_name}.json"
```

Read IDs from the pre-existing applied candidate batch before deleting it and pass those IDs through `_remove_candidate_artifacts`; after fetching, preserve the existing cleanup of current candidate IDs. This covers missing, already-clean, stale, and partial-run states without touching frontier artifacts.

- [ ] **Step 6: Branch applied and frontier orchestration**

Replace the single enrichment/shortlist block with:

```python
if preset.name == "applied":
    pool, assessment_plans, assessment_jobs_run = _ensure_applied_pool(
        root, resolved_candidate_path, run_date, agent, fresh
    )
    triage_candidate_path = pool.pool_path
    if not skip_enrichment:
        enrich_candidate_batch(root, triage_candidate_path, fresh=fresh, include_hf=True)
    shortlist_result = _ensure_applied_shortlist(
        root, pool, selected_episode_type, agent, fresh
    )
else:
    pool = None
    assessment_plans = []
    assessment_jobs_run = 0
    triage_candidate_path = resolved_candidate_path
    if not skip_enrichment:
        enrich_candidate_batch(root, triage_candidate_path, fresh=fresh, include_hf=True)
    shortlist_result = _ensure_candidate_shortlist(
        root, triage_candidate_path, selected_episode_type, agent, fresh
    )
```

Use `triage_candidate_path` for `_stage_shortlisted_candidates_for_review`. Keep `report.candidate_path` as the immutable full discovery universe and populate the new applied fields from `pool` and `assessment_plans`.

- [ ] **Step 7: Run daily tests and regression suites**

Run:

```bash
uv run python -m unittest tests.test_daily_run -v
uv run python -m unittest tests.test_discovery_presets tests.test_enrichment tests.test_agent_runner -v
```

Expected: applied ordering, failure, resumption, cleanup, and dropped-paper tests pass; frontier ordering remains unchanged.

- [ ] **Step 8: Commit**

```bash
git add paper_radio/episodes/daily.py tests/test_daily_run.py
git commit -m "Route applied runs through explicit triage"
```

---

### Task 9: Update Documentation, Regenerate Contracts, and Run the Full Quality Gate

**Files:**
- Modify: `README.md:95-175,228-245`
- Modify: `docs/applied-domain-plan.md:20-180`
- Modify: `agent_jobs/README.md`
- Regenerate: `agent_jobs/schemas/*.schema.json`
- Verify: all production files and tests

- [ ] **Step 1: Replace obsolete cross-list documentation**

Document this exact production order in both README and the applied-domain plan:

```text
domain-only submitted-date discovery
-> complete abstract assessment for every candidate
-> advance/hold pool
-> affiliation/venue/popularity enrichment
-> applied editorial shortlist (maximum 10)
-> isolated PDF reviews
-> review-backed episode selection and dossier
```

State explicitly that 40 is an assessment job partition, not a production candidate cap; `drop` candidates remain auditable; at most two `hold` papers may enter review; and the generic frontier path is unchanged.

- [ ] **Step 2: Regenerate deterministic job artifacts**

Run:

```bash
uv run python -m paper_radio.cli init
git diff -- agent_jobs/README.md agent_jobs/schemas/
```

Expected: only the documented README additions and the two new deterministic schemas differ.

- [ ] **Step 3: Run focused applied tests**

Run:

```bash
uv run python -m unittest \
  tests.test_applied_triage \
  tests.test_discovery_presets \
  tests.test_agent_jobs \
  tests.test_agent_runner \
  tests.test_daily_run -v
```

Expected: zero failures and zero errors.

- [ ] **Step 4: Run the repository quality gate**

Run exactly:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: Ruff exits 0, Pyright reports 0 errors, and the complete test suite reports `OK`.

- [ ] **Step 5: Run a realistic local fake-tree smoke twice**

Use the test helper or a temporary tree containing 41 candidates across at least three lanes, valid assessment outputs with `advance`/`hold`/`drop`, and an enriched existing pool. Run pool construction twice and validate the applied shortlist on disk.

Expected: the second run is byte-stable except for deliberately added enrichment fields, no dropped candidate appears in the pool, and all outputs validate.

- [ ] **Step 6: Inspect the complete diff against the approved design**

Run:

```bash
git diff --check
git status --short
git diff --stat main...HEAD
git diff main...HEAD -- config paper_radio tests README.md docs agent_jobs/schemas agent_jobs/README.md
```

Confirm all nine acceptance criteria in the design have a corresponding implementation and test. Confirm no PDFs, fulltext, candidate batches, triage outputs, reviews, job manifests, or `script.json` are staged.

- [ ] **Step 7: Commit**

```bash
git add README.md docs/applied-domain-plan.md agent_jobs/README.md agent_jobs/schemas/
git commit -m "Document applied-domain triage production flow"
```

---

### Task 10: Run and Monitor the Uncapped July 9 Applied Canary

**Files:**
- Generate locally only: `data/candidates/2026-07-11/`
- Generate locally only: `data/triage/`
- Generate locally only: `data/papers/`, `data/reviews/`, `agent_jobs/manifests/`
- Generate shareable episode artifacts: `episodes/2026-07-11/02_applied_domain_ml_roundup/`

- [ ] **Step 1: Verify the branch and clean operational state**

Run:

```bash
git status --short
find "${TMPDIR:-/tmp}" -maxdepth 1 -type d -name 'paper-radio-codex-home-*' -print
```

Expected: the worktree is clean and no stale isolated Codex home exists.

- [ ] **Step 2: Start exactly one uncapped exact-date production run**

Run:

```bash
/usr/bin/time -lp uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-11 \
  --candidate-date 2026-07-09 \
  --preset applied \
  --agent codex \
  --fresh
```

Do not pass `--max-candidates-per-query`, `--episode-paper-limit`, or any smoke-test cap.

- [ ] **Step 3: Inspect discovery before allowing assessment to continue**

As soon as the candidate JSON exists, inspect:

```bash
uv run python - <<'PY'
import json
from collections import Counter
from pathlib import Path

path = Path("data/candidates/2026-07-11/arxiv_applied_domain.json")
rows = json.loads(path.read_text())
print("candidate_count", len(rows))
print("submitted_dates", Counter(row["candidate_submitted_date"] for row in rows))
print("domain_lanes", Counter(lane for row in rows for lane in row["candidate_queries"]))
print("without_ai_crosslist", sum(
    not ({"cs.LG", "cs.CL", "cs.AI", "stat.ML"} & set(row.get("categories", [])))
    for row in rows
))
PY
```

Expected: one exact submitted date (`2026-07-09`), a non-tiny universe, and candidates without AI-category cross-lists. If the universe is tiny, stop before agent work and inspect pagination/query output.

- [ ] **Step 4: Monitor every assessment boundary**

During the run, verify:

```bash
find "${TMPDIR:-/tmp}" -maxdepth 1 -type d -name 'paper-radio-codex-home-*' -print
find data/triage/applied-assessments/2026-07-11/arxiv_applied_domain -type f | sort
```

For every completed assessment file, validate that counts match manifest `paper_ids`, no placeholder output exists, and valid files survive into the next job. There must be exactly one temporary Codex home while one Codex job is active, containing only the isolated `.codex` runtime state rooted from the auth-only bootstrap. Stop if global skills or unrelated repository files are read.

- [ ] **Step 5: Inspect triage yield before PDF review**

Run:

```bash
uv run python - <<'PY'
import json
from collections import Counter
from pathlib import Path

assessment_dir = Path("data/triage/applied-assessments/2026-07-11/arxiv_applied_domain")
assessments = [
    assessment
    for path in sorted(assessment_dir.glob("*.json"))
    for assessment in json.loads(path.read_text())["assessments"]
]
pool = json.loads(Path("data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json").read_text())
shortlist = json.loads(Path("data/triage/shortlists/2026-07-11/arxiv_applied_domain.json").read_text())
print("assessed", len(assessments))
print("outcomes", Counter(row["outcome"] for row in assessments))
print("ai_roles", Counter(row["ai_role"] for row in assessments))
print("pool", len(pool))
print("selected", len(shortlist["selected_papers"]))
print("selected_primary_lanes", Counter(
    row["domain_lanes"][0] for row in shortlist["selected_papers"]
))
print("selected_holds", sum(
    next(candidate for candidate in pool if candidate["paper_id"] == row["paper_id"])
    ["applied_assessment"]["outcome"] == "hold"
    for row in shortlist["selected_papers"]
))
PY
```

Expected: assessed count equals full candidate count, pool count equals `advance + hold`, at least one advance exists, selected count is at most ten, hold count is at most two, and three primary lanes appear when three advance lanes are available.

- [ ] **Step 6: Let the ordered run finish and verify isolation cleanup**

After completion, run:

```bash
find "${TMPDIR:-/tmp}" -maxdepth 1 -type d -name 'paper-radio-codex-home-*' -print
uv run python -m paper_radio.cli validate-episode \
  --episode-path episodes/2026-07-11/02_applied_domain_ml_roundup
git status --short
```

Expected: no temporary Codex homes remain, the episode validates, and only allowed shareable episode/durable-memory artifacts are candidates for Git. Generated candidates, assessments, pools, shortlists, reviews, manifests, PDFs, fulltext, `script.json`, and NotebookLM audio remain untracked/ignored.

- [ ] **Step 7: Record the canary outcome without committing generated research artifacts**

Report candidate count, assessment jobs, outcome distribution, pool size, selected papers/domains, review count, runtime, token accounting shown by Codex, isolation observations, and any stopped safety gate. Do not describe an incomplete or stopped run as successful.
