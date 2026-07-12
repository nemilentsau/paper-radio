import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from paper_radio.agents.contracts import schema_for_kind
from paper_radio.agents.runner import (
    build_claude_command,
    build_codex_command,
    check_agent_available,
    run_job,
)
from paper_radio.agents.usage import AgentUsageRecorder, activate_agent_usage
from paper_radio.validation.outputs import (
    GeneratedArtifactDriftError,
    OutputValidationError,
    UnsupportedJobKindError,
    validate_job_output,
)

SUBSTANTIVE_DOSSIER = """## Episode Metadata

- Episode ID: episode-2026-05-12-01
- Papers: arxiv-2604.01694, arxiv-2604.09999

## Why These Papers Are Grouped

These papers are grouped because they test whether small adaptation changes can create useful gains.
The grouping is evidence-focused and highlights the common risk of overclaiming narrow experiments.

## Concise Thesis

The episode thesis is that PEFT claims need careful budget matching, stronger baselines, and direct ablations.

## Per-Paper Claim Versus Evidence

- arxiv-2604.01694: The claim is grounded in an ablation over singular directions and narrow task evidence.
- arxiv-2604.09999: The claim is useful but needs stronger comparisons before broad deployment claims.

## Strongest Contributions

- The reviews identify concrete experiments rather than relying on abstract-only summaries.
- The episode can compare evidence maturity across both papers.

## Serious Weaknesses And Red Flags

- The papers rely on narrow benchmarks and do not fully pin down variance.
- Some deployment claims require stronger baselines.

## Missing Baselines And Ablations

- Full fine-tuning and common PEFT baselines under matched compute.
- Seed variance and task-family sensitivity.

## Comparison Axes

- Evidence maturity.
- Budget matching.
- Replication value.

## Verdict For The Listener

These are useful but incomplete papers. The listener should ask which baseline was matched and what evidence
would change the conclusion.

## Source Notes And Local Input Paths

- data/reviews/arxiv-2604.01694.json
- data/reviews/arxiv-2604.09999.json
"""

ANGLE = {
    "lead_angle": "Budget-matched PEFT evidence",
    "brief_summary": (
        "This episode frames the papers around whether compact adaptation claims survive fair baselines, "
        "direct ablations, and evidence that reaches the knowledge-update decision."
    ),
    "secondary_angles": ["baseline freshness", "claim versus evidence"],
    "angle_reuse_decision": "rotate",
    "prior_episode_ids": [],
    "selection_rationale": (
        "The current reviews support a baseline-centered frame more strongly than a generic proxy critique, "
        "because both papers hinge on whether the comparison budget and ablations justify the conclusion."
    ),
    "supporting_papers": ["arxiv-2604.01694", "arxiv-2604.09999"],
    "what_to_vary_next_time": ["Do not force PEFT baseline framing unless the next batch is also comparison-driven."],
}


def substantive_review(paper_id: str) -> dict[str, object]:
    return {
        "paper_id": paper_id,
        "one_line_claim": "The method improves parameter-efficient adaptation by selecting stable update directions.",
        "what_they_tested": "The authors compare the method on three language tasks under matched parameter budgets.",
        "strongest_point": "A direct rank ablation ties the reported gains to the proposed selection mechanism.",
        "weakest_point": "The evaluation uses one model family and does not report variation across random seeds.",
        "missing_baselines": [
            "A matched-compute full fine-tuning baseline would calibrate the claimed efficiency gain."
        ],
        "missing_ablations": [
            "A seed-level stability ablation would show whether selected directions are reproducible."
        ],
        "red_flags": ["Several broad deployment claims extend beyond the narrow benchmark and model coverage."],
        "positive_signals": [
            "The paper reports task-level results and a mechanism-specific ablation with clear budgets."
        ],
        "research_score": 7.0,
        "podcast_score": 6.5,
        "overclaim_score": 5.0,
        "replication_interest": 7.5,
        "verdict": "The mechanism is worth following, but broader claims need stronger baselines and repeated trials.",
        "citations": [
            f"data/papers/{paper_id}.md",
            f"data/papers/fulltext/{paper_id}.txt",
        ],
    }


def write_review_job(
    root: Path,
    paper_id: str = "arxiv-2604.01694",
) -> tuple[Path, dict[str, object]]:
    metadata_path = root / "data" / "papers" / f"{paper_id}.md"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(
        f"# Stable Direction Adaptation\n\nPaper ID: {paper_id}\n\nA parameter-efficient learning study.\n",
        encoding="utf-8",
    )
    fulltext_path = root / "data" / "papers" / "fulltext" / f"{paper_id}.txt"
    fulltext_path.parent.mkdir(parents=True, exist_ok=True)
    fulltext_path.write_text(
        (
            "The paper studies parameter-efficient adaptation by selecting stable singular directions. "
            "Experiments compare the proposed method with low-rank adaptation and full fine-tuning under "
            "matched parameter budgets across three language understanding tasks. The primary tables report "
            "accuracy, training cost, and sensitivity to update rank. A mechanism ablation replaces selected "
            "directions with random directions and observes lower accuracy, supporting the central explanation. "
            "The evaluation is limited to one model family and one training recipe. It reports aggregate task "
            "scores without seed-level intervals, so the stability of small gains remains uncertain. The paper "
            "argues that the method generalizes broadly, although no vision models, larger language models, or "
            "deployment settings are tested. A matched-compute full fine-tuning comparison is included for one "
            "task but not the complete benchmark suite. The appendix documents hyperparameters, update ranks, "
            "and preprocessing choices in enough detail to support an independent replication. "
        )
        * 2
        + "\n",
        encoding="utf-8",
    )
    schema_path = root / "agent_jobs" / "schemas" / "review-record.schema.json"
    schema_path.parent.mkdir(parents=True, exist_ok=True)
    schema_path.write_text(json.dumps(schema_for_kind("review")), encoding="utf-8")
    manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    job: dict[str, object] = {
        "job_id": f"review-{paper_id}",
        "kind": "review",
        "paper_id": paper_id,
        "input_paths": [
            f"data/papers/{paper_id}.md",
            f"data/papers/fulltext/{paper_id}.txt",
        ],
        "output_path": f"data/reviews/{paper_id}.json",
    }
    manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
    return manifest_path, job


def substantive_applied_assessment() -> dict[str, object]:
    return {
        "candidate_path": "data/candidates/2026-07-11/arxiv_applied_domain.json",
        "domain_lane": "bio_medicine",
        "paper_ids": ["paper-a", "paper-b"],
        "assessments": [
            {
                "paper_id": "paper-a",
                "domain_lanes": ["bio_medicine", "scientific_discovery"],
                "ai_role": "central",
                "domain_workflow": "Clinical teams use the model to prioritize pathology cases for review.",
                "affected_decision_or_step": "The model changes which pathology cases a specialist reviews first.",
                "visible_domain_baseline": "The abstract compares against specialist-guided risk ranking.",
                "validation_settings": ["retrospective", "human_adjudicated"],
                "practical_stakes": "Incorrect rankings could delay review of high-risk patient samples.",
                "risk_flags": ["Evaluation comes from a single hospital cohort."],
                "research_score_estimate": 7.0,
                "podcast_score_estimate": 8.0,
                "outcome": "advance",
                "confidence": "high",
                "rationale": "AI directly changes a clinical workflow and is evaluated against a visible baseline.",
            },
            {
                "paper_id": "paper-b",
                "domain_lanes": ["bio_medicine"],
                "ai_role": "supporting",
                "domain_workflow": "Researchers use the system to annotate candidate molecular interactions.",
                "affected_decision_or_step": (
                    "The annotations guide which molecular interactions receive follow-up assays."
                ),
                "visible_domain_baseline": "The abstract reports comparison with manual annotation by domain experts.",
                "validation_settings": ["prospective"],
                "practical_stakes": "Weak annotations could waste scarce laboratory validation capacity.",
                "risk_flags": [],
                "research_score_estimate": 6.5,
                "podcast_score_estimate": 6.0,
                "outcome": "hold",
                "confidence": "medium",
                "rationale": "The applied workflow is credible, but the abstract leaves deployment evidence uncertain.",
            },
        ],
        "citations": ["data/candidates/2026-07-11/arxiv_applied_domain.json"],
        "missing_inputs": [],
    }


def write_applied_assessment_case(
    root: Path,
    *,
    record: dict[str, object] | None = None,
    candidates: object | None = None,
    write_output: bool = True,
) -> tuple[dict[str, object], Path, Path]:
    candidate_relpath = "data/candidates/2026-07-11/arxiv_applied_domain.json"
    output_relpath = "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio_medicine-0001.json"
    candidate_path = root / candidate_relpath
    output_path = root / output_relpath
    candidate_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if candidates is None:
        candidates = [
            {
                "paper_id": "paper-a",
                "candidate_queries": ["bio_medicine", "scientific_discovery"],
            },
            {"paper_id": "paper-b", "candidate_queries": ["bio_medicine"]},
        ]
    candidate_path.write_text(json.dumps(candidates), encoding="utf-8")
    if write_output:
        output_record = record if record is not None else substantive_applied_assessment()
        output_path.write_text(json.dumps(output_record), encoding="utf-8")
    job: dict[str, object] = {
        "kind": "applied_candidate_assessment",
        "candidate_path": candidate_relpath,
        "domain_lane": "bio_medicine",
        "paper_ids": ["paper-a", "paper-b"],
        "output_path": output_relpath,
    }
    return job, candidate_path, output_path


APPLIED_SHORTLIST_ASSESSMENT_PATHS = [
    "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/robotics-0001.json",
    "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio-medicine-0001.json",
]


def applied_shortlist_candidate(
    paper_id: str,
    title: str,
    primary_lane: str,
    *,
    outcome: str = "advance",
    domain_lanes: list[str] | None = None,
    ai_role: str = "central",
) -> dict[str, object]:
    lanes = domain_lanes if domain_lanes is not None else [primary_lane]
    assessment_path = (
        APPLIED_SHORTLIST_ASSESSMENT_PATHS[1]
        if primary_lane == "bio_medicine"
        else APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
    )
    return {
        "paper_id": paper_id,
        "title": title,
        "candidate_queries": [primary_lane, *[lane for lane in lanes if lane != primary_lane]],
        "applied_assessment_path": assessment_path,
        "applied_assessment": {
            "paper_id": paper_id,
            "domain_lanes": lanes,
            "ai_role": ai_role,
            "domain_workflow": "Domain specialists use the system to prioritize cases for review.",
            "affected_decision_or_step": "The system changes which consequential case is reviewed first.",
            "visible_domain_baseline": "The study compares against specialist-guided prioritization.",
            "validation_settings": ["field", "human_adjudicated"],
            "practical_stakes": "Incorrect prioritization could waste scarce operational capacity.",
            "risk_flags": [],
            "research_score_estimate": 7.0,
            "podcast_score_estimate": 8.0,
            "outcome": outcome,
            "confidence": "high",
            "rationale": "The workflow and its applied evidence are concrete enough for editorial review.",
        },
    }


def applied_shortlist_candidates(
    *specs: tuple[str, str, str, str],
) -> list[dict[str, object]]:
    candidates = [
        applied_shortlist_candidate(
            paper_id,
            f"Substantive applied evidence for {paper_id}",
            primary_lane,
            outcome=outcome,
            ai_role=ai_role,
        )
        for paper_id, primary_lane, outcome, ai_role in specs
    ]
    for index, candidate in enumerate(candidates):
        candidate["applied_assessment_path"] = APPLIED_SHORTLIST_ASSESSMENT_PATHS[index % 2]
    return candidates


def substantive_applied_shortlist(
    candidates: list[dict[str, object]],
    *,
    selected_ids: list[str] | None = None,
    max_selected: int = 3,
) -> dict[str, object]:
    candidates_by_id = {candidate["paper_id"]: candidate for candidate in candidates}
    chosen_ids = selected_ids if selected_ids is not None else list(candidates_by_id)[:max_selected]
    selected_papers: list[dict[str, object]] = []
    for paper_id in chosen_ids:
        candidate = candidates_by_id[paper_id]
        assessment = candidate["applied_assessment"]
        assert isinstance(assessment, dict)
        selected_papers.append(
            {
                "paper_id": paper_id,
                "title": candidate["title"],
                "domain_lanes": assessment["domain_lanes"],
                "ai_role": assessment["ai_role"],
                "applied_workflow_summary": (
                    "Domain specialists use the system to prioritize consequential cases for review."
                ),
                "applied_evidence_rationale": (
                    "The study compares the workflow decision against a visible domain baseline."
                ),
                "research_score_estimate": 7.0,
                "podcast_score_estimate": 8.0,
                "selection_rationale": (
                    "The paper offers concrete applied evidence and a distinct workflow for comparison."
                ),
                "expected_episode_value": (
                    "It supports a grounded discussion of how evidence changes operational decisions."
                ),
                "episode_role": "anchor" if not selected_papers else "comparison",
            }
        )
    return {
        "candidate_path": "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json",
        "assessment_paths": list(APPLIED_SHORTLIST_ASSESSMENT_PATHS),
        "max_selected": max_selected,
        "prior_angle_use": ("Prior episode angles were checked to avoid repeating the same workflow comparison."),
        "selected_papers": selected_papers,
        "diversity_exception": {
            "used": False,
            "omitted_advance_lanes": [],
            "stronger_selected_paper_ids": [],
            "rationale": "",
        },
        "portfolio_rationale": (
            "The portfolio spans distinct primary domains while retaining strong applied evidence."
        ),
        "notable_rejected_themes": [],
        "citations": [
            "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json",
            *APPLIED_SHORTLIST_ASSESSMENT_PATHS,
        ],
        "missing_inputs": [],
    }


def default_applied_shortlist_candidates() -> list[dict[str, object]]:
    return applied_shortlist_candidates(
        ("paper-robotics", "robotics", "advance", "central"),
        ("paper-medicine", "bio_medicine", "advance", "supporting"),
        ("paper-climate", "climate_energy", "advance", "central"),
    )


def write_applied_shortlist_case(
    root: Path,
    *,
    candidates: object | None = None,
    record: dict[str, object] | None = None,
    max_selected: object = 3,
    write_output: bool = True,
) -> tuple[dict[str, object], Path, Path]:
    candidate_relpath = "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json"
    output_relpath = "data/triage/shortlists/2026-07-11/arxiv_applied_domain.json"
    candidate_path = root / candidate_relpath
    output_path = root / output_relpath
    candidate_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pool = default_applied_shortlist_candidates() if candidates is None else candidates
    candidate_path.write_text(json.dumps(pool), encoding="utf-8")
    assessment_rows: dict[str, list[dict[str, object]]] = {path: [] for path in APPLIED_SHORTLIST_ASSESSMENT_PATHS}
    if isinstance(pool, list):
        for candidate in pool:
            if not isinstance(candidate, dict):
                continue
            assessment_path = candidate.get("applied_assessment_path")
            assessment = candidate.get("applied_assessment")
            if isinstance(assessment_path, str) and isinstance(assessment, dict):
                if assessment_path in assessment_rows:
                    assessment_rows[assessment_path].append(deepcopy(assessment))
    for assessment_relpath in APPLIED_SHORTLIST_ASSESSMENT_PATHS:
        assessment_path = root / assessment_relpath
        assessment_path.parent.mkdir(parents=True, exist_ok=True)
        rows = assessment_rows[assessment_relpath]
        assessment_path.write_text(
            json.dumps(
                {
                    "candidate_path": candidate_relpath,
                    "domain_lane": "mixed",
                    "paper_ids": [row["paper_id"] for row in rows],
                    "assessments": rows,
                    "citations": [candidate_relpath],
                    "missing_inputs": [],
                }
            ),
            encoding="utf-8",
        )
    if write_output:
        output_record = (
            record if record is not None else substantive_applied_shortlist(default_applied_shortlist_candidates())
        )
        output_path.write_text(json.dumps(output_record), encoding="utf-8")
    job: dict[str, object] = {
        "kind": "applied_candidate_shortlist",
        "candidate_path": candidate_relpath,
        "assessment_paths": list(APPLIED_SHORTLIST_ASSESSMENT_PATHS),
        "output_path": output_relpath,
        "max_selected": max_selected,
    }
    return job, candidate_path, output_path


class AgentRunnerTest(unittest.TestCase):
    def setUp(self):
        self.codex_user_home = tempfile.TemporaryDirectory()
        self.addCleanup(self.codex_user_home.cleanup)
        source_home = Path(self.codex_user_home.name)
        source_codex_home = source_home / ".codex"
        source_codex_home.mkdir()
        (source_codex_home / "auth.json").write_text("{}\n", encoding="utf-8")
        self.environment_patch = patch.dict(
            os.environ,
            {"HOME": str(source_home), "CODEX_HOME": str(source_codex_home)},
        )
        self.environment_patch.start()
        self.addCleanup(self.environment_patch.stop)

    def _usage_records(self, recorder: AgentUsageRecorder) -> list[dict[str, object]]:
        return [
            json.loads(line)
            for line in recorder.usage_log_path.read_text(encoding="utf-8").splitlines()
        ]

    def assert_applied_assessment_rejected(
        self,
        record: dict[str, object],
        expected_error: str,
        *,
        candidates: object | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_assessment_case(root, record=record, candidates=candidates)
            with self.assertRaisesRegex(OutputValidationError, expected_error):
                validate_job_output(root, job)

    def assert_applied_shortlist_rejected(
        self,
        record: dict[str, object],
        expected_error: str,
        *,
        candidates: object | None = None,
        max_selected: object = 3,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_shortlist_case(
                root,
                candidates=candidates,
                record=record,
                max_selected=max_selected,
            )
            with self.assertRaisesRegex(OutputValidationError, expected_error):
                validate_job_output(root, job)

    def assert_applied_shortlist_accepted(
        self,
        *,
        record: dict[str, object] | None = None,
        candidates: list[dict[str, object]] | None = None,
        max_selected: int = 3,
    ) -> None:
        pool = candidates if candidates is not None else default_applied_shortlist_candidates()
        output = record if record is not None else substantive_applied_shortlist(pool, max_selected=max_selected)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_shortlist_case(
                root,
                candidates=pool,
                record=output,
                max_selected=max_selected,
            )
            validate_job_output(root, job)

    def test_build_codex_command_uses_exec_schema_and_output_file(self):
        job = {
            "kind": "review",
            "output_path": "data/reviews/2604.01694.json",
        }
        prompt = "Review the paper and return JSON."

        command = build_codex_command(job, prompt)

        self.assertEqual(
            command[:5],
            ["codex", "exec", "--ephemeral", "--ignore-user-config", "--json"],
        )
        self.assertIn("--sandbox", command)
        self.assertIn("workspace-write", command)
        self.assertIn("--output-schema", command)
        self.assertIn("agent_jobs/schemas/review-record.schema.json", command)
        self.assertIn("-o", command)
        self.assertIn("data/reviews/2604.01694.json", command)
        self.assertIn("--ignore-user-config", command)
        self.assertIn("--ephemeral", command)
        self.assertIn("--skip-git-repo-check", command)
        self.assertEqual(command[-1], prompt)

    def test_codex_job_persists_structured_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_assessment_case(root, write_output=False)
            job["job_id"] = "assess-bio-medicine-0001"
            manifest_path = root / "agent_jobs/manifests/applied-candidate-assessments.jsonl"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)
            usage = {"input_tokens": 31, "cached_input_tokens": 7, "output_tokens": 11}

            def fake_codex(command, **kwargs):
                self.assertEqual(kwargs["cwd"], root)
                self.assertTrue(kwargs["text"])
                self.assertTrue(kwargs["capture_output"])
                self.assertFalse(kwargs["check"])
                output_path.write_text(json.dumps(substantive_applied_assessment()), encoding="utf-8")
                stdout = json.dumps({"type": "turn.completed", "usage": usage}) + "\n"
                return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="codex warning\n")

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch(
                    "paper_radio.agents.runner.run_codex_command",
                    side_effect=fake_codex,
                ):
                    with activate_agent_usage(recorder):
                        command = run_job(
                            manifest_path,
                            str(job["job_id"]),
                            "codex",
                            root=root,
                        )

            records = self._usage_records(recorder)
            self.assertIn("--json", command)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["usage_status"], "captured")
            self.assertEqual(records[0]["usage"], usage)
            self.assertEqual(records[0]["returncode"], 0)
            self.assertGreaterEqual(float(str(records[0]["elapsed_seconds"])), 0.0)
            self.assertEqual(records[0]["model"], "gpt-5.6-sol")
            self.assertEqual(recorder.summary.token_usage_totals, usage)
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "codex warning\n",
            )

    def test_isolated_review_persists_structured_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            recorder = AgentUsageRecorder(root)
            usage = {"input_tokens": 43, "output_tokens": 13}
            staged_roots: list[Path] = []

            def fake_codex(command, **kwargs):
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                self.assertNotEqual(staged_root, root)
                self.assertTrue(kwargs["text"])
                self.assertTrue(kwargs["capture_output"])
                self.assertFalse(kwargs["check"])
                output_path = staged_root / str(job["output_path"])
                output_path.write_text(
                    json.dumps(substantive_review(str(job["paper_id"]))),
                    encoding="utf-8",
                )
                stdout = json.dumps({"type": "turn.completed", "usage": usage}) + "\n"
                return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr=None)

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch(
                    "paper_radio.agents.runner.run_codex_command",
                    side_effect=fake_codex,
                ):
                    with activate_agent_usage(recorder):
                        run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            records = self._usage_records(recorder)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["usage"], usage)
            self.assertEqual(records[0]["manifest_path"], manifest_path.relative_to(root).as_posix())
            self.assertTrue((root / str(records[0]["raw_stdout_path"])).is_file())
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "",
            )
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    def test_codex_job_records_missing_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_assessment_case(root, write_output=False)
            job["job_id"] = "assess-bio-medicine-missing-usage"
            manifest_path = root / "agent_jobs/manifests/applied-candidate-assessments.jsonl"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)

            def fake_codex(command, **kwargs):
                output_path.write_text(json.dumps(substantive_applied_assessment()), encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, stdout=None, stderr=None)

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch(
                    "paper_radio.agents.runner.run_codex_command",
                    side_effect=fake_codex,
                ):
                    with activate_agent_usage(recorder):
                        run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            records = self._usage_records(recorder)
            self.assertEqual(records[0]["usage_status"], "missing")
            self.assertEqual(recorder.summary.missing_usage_call_count, 1)
            self.assertEqual(
                (root / str(records[0]["raw_stdout_path"])).read_text(encoding="utf-8"),
                "",
            )
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "",
            )

    def test_codex_failure_is_recorded_before_reraising(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            recorder = AgentUsageRecorder(root)
            failed = subprocess.CompletedProcess(
                ["codex", "exec"],
                9,
                stdout="not-json\n",
                stderr="agent failed\n",
            )

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch("paper_radio.agents.runner.run_codex_command", return_value=failed):
                    with activate_agent_usage(recorder):
                        with self.assertRaises(subprocess.CalledProcessError) as raised:
                            run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertEqual(raised.exception.returncode, 9)
            records = self._usage_records(recorder)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "subprocess_failed")
            self.assertEqual(records[0]["returncode"], 9)
            self.assertEqual(records[0]["usage_status"], "missing")
            self.assertEqual(recorder.summary.failed_call_count, 1)
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "agent failed\n",
            )

    def test_direct_called_process_error_is_recorded_before_reraising(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            recorder = AgentUsageRecorder(root)
            error = subprocess.CalledProcessError(
                17,
                ["codex", "exec"],
                output="partial stdout\n",
                stderr=None,
            )

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch("paper_radio.agents.runner.run_codex_command", side_effect=error):
                    with activate_agent_usage(recorder):
                        with self.assertRaises(subprocess.CalledProcessError) as raised:
                            run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertIs(raised.exception, error)
            records = self._usage_records(recorder)
            self.assertEqual(records[0]["status"], "subprocess_failed")
            self.assertEqual(
                (root / str(records[0]["raw_stdout_path"])).read_text(encoding="utf-8"),
                "partial stdout\n",
            )
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "",
            )

    def test_claude_job_persists_not_available_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_assessment_case(root, write_output=False)
            job["job_id"] = "assess-bio-medicine-claude"
            manifest_path = root / "agent_jobs/manifests/applied-candidate-assessments.jsonl"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)
            stdout = json.dumps({"structured_output": substantive_applied_assessment()})

            def fake_claude(command, **kwargs):
                self.assertEqual(kwargs["cwd"], root)
                self.assertTrue(kwargs["text"])
                self.assertTrue(kwargs["capture_output"])
                self.assertFalse(kwargs["check"])
                return subprocess.CompletedProcess(
                    command,
                    0,
                    stdout=stdout,
                    stderr="claude warning\n",
                )

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch("paper_radio.agents.runner.subprocess.run", side_effect=fake_claude):
                    with activate_agent_usage(recorder):
                        run_job(manifest_path, str(job["job_id"]), "claude", root=root)

            records = self._usage_records(recorder)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "executed")
            self.assertEqual(records[0]["agent"], "claude")
            self.assertIsNone(records[0]["model"])
            self.assertEqual(records[0]["usage_status"], "not_available")
            self.assertEqual(records[0]["usage"], {})
            self.assertEqual(recorder.summary.token_usage_totals, {})
            self.assertEqual(recorder.summary.captured_usage_call_count, 0)
            self.assertEqual(recorder.summary.missing_usage_call_count, 0)
            self.assertEqual(
                (root / str(records[0]["raw_stdout_path"])).read_text(encoding="utf-8"),
                stdout,
            )
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "claude warning\n",
            )
            validate_job_output(root, job)

    def test_isolated_claude_review_persists_not_available_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            recorder = AgentUsageRecorder(root)
            stdout = json.dumps({"result": substantive_review(str(job["paper_id"]))})
            staged_roots: list[Path] = []

            def fake_claude(command, **kwargs):
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                self.assertNotEqual(staged_root, root)
                self.assertTrue(kwargs["text"])
                self.assertTrue(kwargs["capture_output"])
                self.assertFalse(kwargs["check"])
                return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch("paper_radio.agents.runner.subprocess.run", side_effect=fake_claude):
                    with activate_agent_usage(recorder):
                        run_job(manifest_path, str(job["job_id"]), "claude", root=root)

            records = self._usage_records(recorder)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["usage_status"], "not_available")
            self.assertEqual(records[0]["usage"], {})
            self.assertEqual(
                (root / str(records[0]["raw_stdout_path"])).read_text(encoding="utf-8"),
                stdout,
            )
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())
            validate_job_output(root, job)

    def test_claude_failure_is_recorded_before_reraising(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_assessment_case(root, write_output=False)
            job["job_id"] = "assess-bio-medicine-claude-failure"
            manifest_path = root / "agent_jobs/manifests/applied-candidate-assessments.jsonl"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)
            failed = subprocess.CompletedProcess(
                ["claude", "-p"],
                12,
                stdout="partial claude output\n",
                stderr="claude failed\n",
            )

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch("paper_radio.agents.runner.subprocess.run", return_value=failed):
                    with activate_agent_usage(recorder):
                        with self.assertRaises(subprocess.CalledProcessError) as raised:
                            run_job(manifest_path, str(job["job_id"]), "claude", root=root)

            self.assertEqual(raised.exception.returncode, 12)
            records = self._usage_records(recorder)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "subprocess_failed")
            self.assertEqual(records[0]["usage_status"], "not_available")
            self.assertEqual(records[0]["usage"], {})
            self.assertEqual(recorder.summary.failed_call_count, 1)
            self.assertEqual(recorder.summary.token_usage_totals, {})
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "claude failed\n",
            )

    def test_isolated_claude_direct_failure_is_recorded_before_reraising(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            recorder = AgentUsageRecorder(root)
            error = subprocess.CalledProcessError(
                14,
                ["claude", "-p"],
                output="partial isolated output\n",
                stderr="isolated claude failed\n",
            )

            with patch("paper_radio.agents.runner.check_agent_available"):
                with patch("paper_radio.agents.runner.subprocess.run", side_effect=error):
                    with activate_agent_usage(recorder):
                        with self.assertRaises(subprocess.CalledProcessError) as raised:
                            run_job(manifest_path, str(job["job_id"]), "claude", root=root)

            self.assertIs(raised.exception, error)
            records = self._usage_records(recorder)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "subprocess_failed")
            self.assertEqual(records[0]["returncode"], 14)
            self.assertEqual(records[0]["usage_status"], "not_available")
            self.assertEqual(
                (root / str(records[0]["raw_stdout_path"])).read_text(encoding="utf-8"),
                "partial isolated output\n",
            )
            self.assertEqual(
                (root / str(records[0]["raw_stderr_path"])).read_text(encoding="utf-8"),
                "isolated claude failed\n",
            )
            self.assertFalse((root / str(job["output_path"])).exists())

    def test_build_codex_command_isolates_every_codex_job_kind(self):
        for kind in ("applied_candidate_assessment", "applied_candidate_shortlist"):
            with self.subTest(kind=kind):
                command = build_codex_command(
                    {
                        "kind": kind,
                        "output_path": f"data/triage/{kind}.json",
                    },
                    "Triage applied-domain candidates.",
                )

                self.assertEqual(command[:4], ["codex", "exec", "--ephemeral", "--ignore-user-config"])
                self.assertIn("--model", command)
                self.assertIn("gpt-5.6-sol", command)
                self.assertIn('model_reasoning_effort="high"', command)

    def test_build_codex_command_pins_high_reasoning_for_review_jobs(self):
        job = {
            "kind": "review",
            "output_path": "data/reviews/arxiv-2604.01694.json",
        }
        prompt = "Review the paper."

        command = build_codex_command(job, prompt)

        self.assertIn("--model", command)
        self.assertIn("gpt-5.6-sol", command)
        self.assertIn('model_reasoning_effort="high"', command)

    def test_build_codex_command_pins_xhigh_reasoning_for_research_ideas(self):
        job = {
            "kind": "research_ideas",
            "output_path": "episodes/2026-05-12/01_peft/research_ideas.json",
        }
        prompt = "Suggest research ideas."

        command = build_codex_command(job, prompt)

        self.assertIn("--model", command)
        self.assertIn("gpt-5.6-sol", command)
        self.assertIn('model_reasoning_effort="xhigh"', command)
        self.assertNotIn("--skip-git-repo-check", command)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_codex_job_creates_output_parent_before_running_agent(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "candidate-shortlists.jsonl"
            manifest_path.parent.mkdir(parents=True)
            candidate_path = root / "data" / "candidates" / "2026-05-25" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            candidate_path.write_text(
                json.dumps(
                    [
                        {
                            "paper_id": "arxiv-2604.01694",
                            "title": "A Useful Machine Learning Paper",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            output_path = root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json"
            job = {
                "job_id": "candidate-shortlist-2026-05-25-arxiv",
                "kind": "candidate_shortlist",
                "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            isolated_homes: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.130.0", stderr="")
                self.assertEqual(Path(kwargs["cwd"]), root)
                self.assertTrue(output_path.parent.exists())
                isolated_home = Path(kwargs["env"]["HOME"])
                isolated_codex_home = Path(kwargs["env"]["CODEX_HOME"])
                isolated_homes.append(isolated_home)
                self.assertNotEqual(isolated_home, Path(os.environ["HOME"]))
                self.assertEqual(isolated_codex_home, isolated_home / ".codex")
                self.assertEqual([path.name for path in isolated_codex_home.iterdir()], ["auth.json"])
                output_path.write_text(
                    json.dumps(
                        {
                            "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                            "max_selected": 10,
                            "selection_mode": "independent",
                            "prior_angle_use": "Prior angles were checked but did not drive this shortlist.",
                            "selected_papers": [
                                {
                                    "paper_id": "arxiv-2604.01694",
                                    "title": "A Useful Machine Learning Paper",
                                    "selection_rationale": "The candidate has a concrete claim worth full review.",
                                    "expected_episode_value": "It can anchor an episode comparison after review.",
                                    "relation_to_prior_angles": "independent",
                                    "research_score_estimate": 6.5,
                                    "podcast_score_estimate": 6.0,
                                }
                            ],
                            "portfolio_rationale": "The shortlist chooses the strongest non-redundant candidate.",
                            "notable_rejected_themes": [],
                            "citations": ["data/candidates/2026-05-25/arxiv.json"],
                            "missing_inputs": [],
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            run_job(manifest_path, "candidate-shortlist-2026-05-25-arxiv", "codex", root=root)

            self.assertTrue(output_path.exists())
            output = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(output["selected_papers"][0]["paper_id"], "arxiv-2604.01694")
            self.assertEqual(len(isolated_homes), 1)
            self.assertFalse(isolated_homes[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_codex_review_job_uses_isolated_workspace_and_publishes_valid_output(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            unrelated_review = root / "data" / "reviews" / "arxiv-prior.json"
            unrelated_review.parent.mkdir(parents=True, exist_ok=True)
            unrelated_review.write_text(json.dumps(substantive_review("arxiv-prior")), encoding="utf-8")
            staged_roots: list[Path] = []
            isolated_homes: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.130.0", stderr="")
                self.assertIn("--skip-git-repo-check", command)
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                self.assertNotEqual(staged_root, root)
                isolated_home = Path(kwargs["env"]["HOME"])
                isolated_codex_home = Path(kwargs["env"]["CODEX_HOME"])
                isolated_homes.append(isolated_home)
                self.assertNotEqual(isolated_home, Path(os.environ["HOME"]))
                self.assertEqual(isolated_codex_home, isolated_home / ".codex")
                self.assertEqual([path.name for path in isolated_codex_home.iterdir()], ["auth.json"])
                input_paths = job["input_paths"]
                if not isinstance(input_paths, list):
                    self.fail("review job input_paths must be a list")
                for input_path in input_paths:
                    self.assertTrue((staged_root / str(input_path)).is_file())
                self.assertTrue((staged_root / "agent_jobs/schemas/review-record.schema.json").is_file())
                self.assertFalse((staged_root / "data/reviews/arxiv-prior.json").exists())
                output_path = staged_root / str(job["output_path"])
                output_path.write_text(json.dumps(substantive_review(str(job["paper_id"]))), encoding="utf-8")
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            validate_job_output(root, job)
            output = json.loads((root / str(job["output_path"])).read_text(encoding="utf-8"))
            self.assertEqual(output["paper_id"], job["paper_id"])
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())
            self.assertEqual(len(isolated_homes), 1)
            self.assertFalse(isolated_homes[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_codex_subprocess_failure_preserves_canonical_review(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            canonical_output = root / str(job["output_path"])
            canonical_output.parent.mkdir(parents=True, exist_ok=True)
            canonical_output.write_text(
                json.dumps(substantive_review(str(job["paper_id"])), indent=2) + "\n",
                encoding="utf-8",
            )
            original_bytes = canonical_output.read_bytes()
            staged_roots: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(
                        args=command,
                        returncode=0,
                        stdout="codex 0.130.0",
                        stderr="",
                    )
                staged_roots.append(Path(kwargs["cwd"]))
                raise subprocess.CalledProcessError(returncode=1, cmd=command)

            run.side_effect = fake_run

            with self.assertRaises(subprocess.CalledProcessError):
                run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertEqual(canonical_output.read_bytes(), original_bytes)
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_malformed_codex_review_output_preserves_canonical_review(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            canonical_output = root / str(job["output_path"])
            canonical_output.parent.mkdir(parents=True, exist_ok=True)
            canonical_output.write_text(
                json.dumps(substantive_review(str(job["paper_id"])), indent=2) + "\n",
                encoding="utf-8",
            )
            original_bytes = canonical_output.read_bytes()
            staged_roots: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(
                        args=command,
                        returncode=0,
                        stdout="codex 0.130.0",
                        stderr="",
                    )
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                (staged_root / str(job["output_path"])).write_text(
                    "{not valid json",
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            with self.assertRaises(OutputValidationError):
                run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertEqual(canonical_output.read_bytes(), original_bytes)
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_schema_invalid_codex_review_output_preserves_canonical_review(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            canonical_output = root / str(job["output_path"])
            canonical_output.parent.mkdir(parents=True, exist_ok=True)
            canonical_output.write_text(
                json.dumps(substantive_review(str(job["paper_id"])), indent=2) + "\n",
                encoding="utf-8",
            )
            original_bytes = canonical_output.read_bytes()
            staged_roots: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(
                        args=command,
                        returncode=0,
                        stdout="codex 0.130.0",
                        stderr="",
                    )
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                staged_review = substantive_review(str(job["paper_id"]))
                del staged_review["citations"]
                (staged_root / str(job["output_path"])).write_text(
                    json.dumps(staged_review),
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            with self.assertRaisesRegex(OutputValidationError, "missing fields: citations"):
                run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertEqual(canonical_output.read_bytes(), original_bytes)
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_placeholder_codex_review_output_preserves_canonical_review(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            canonical_output = root / str(job["output_path"])
            canonical_output.parent.mkdir(parents=True, exist_ok=True)
            canonical_output.write_text(
                json.dumps(substantive_review(str(job["paper_id"])), indent=2) + "\n",
                encoding="utf-8",
            )
            original_bytes = canonical_output.read_bytes()
            staged_roots: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(
                        args=command,
                        returncode=0,
                        stdout="codex 0.130.0",
                        stderr="",
                    )
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                staged_review = substantive_review(str(job["paper_id"]))
                staged_review["one_line_claim"] = "This placeholder was emitted"
                (staged_root / str(job["output_path"])).write_text(
                    json.dumps(staged_review),
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            with self.assertRaisesRegex(OutputValidationError, "placeholder field `one_line_claim`"):
                run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertEqual(canonical_output.read_bytes(), original_bytes)
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_wrong_paper_codex_review_output_preserves_canonical_review(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            canonical_output = root / str(job["output_path"])
            canonical_output.parent.mkdir(parents=True, exist_ok=True)
            canonical_output.write_text(
                json.dumps(substantive_review(str(job["paper_id"])), indent=2) + "\n",
                encoding="utf-8",
            )
            original_bytes = canonical_output.read_bytes()
            staged_roots: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(
                        args=command,
                        returncode=0,
                        stdout="codex 0.130.0",
                        stderr="",
                    )
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                (staged_root / str(job["output_path"])).write_text(
                    json.dumps(substantive_review("arxiv-wrong-paper")),
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            with self.assertRaises(OutputValidationError):
                run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            self.assertEqual(canonical_output.read_bytes(), original_bytes)
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_review_job_uses_isolated_workspace_and_publishes_valid_output(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path, job = write_review_job(root)
            staged_roots: list[Path] = []

            def fake_run(command, **kwargs):
                if command == ["claude", "--version"]:
                    return subprocess.CompletedProcess(args=command, returncode=0, stdout="2.1.138", stderr="")
                staged_root = Path(kwargs["cwd"])
                staged_roots.append(staged_root)
                self.assertNotEqual(staged_root, root)
                return subprocess.CompletedProcess(
                    args=command,
                    returncode=0,
                    stdout=json.dumps({"result": substantive_review(str(job["paper_id"]))}),
                    stderr="",
                )

            run.side_effect = fake_run

            run_job(manifest_path, str(job["job_id"]), "claude", root=root)

            validate_job_output(root, job)
            output = json.loads((root / str(job["output_path"])).read_text(encoding="utf-8"))
            self.assertEqual(output["paper_id"], job["paper_id"])
            self.assertEqual(len(staged_roots), 1)
            self.assertFalse(staged_roots[0].exists())

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_review_job_rejects_noncanonical_output_path_before_agent_execution(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_id = "arxiv-2604.01694"
            manifest_path, job = write_review_job(root, paper_id)
            canonical_output = root / "data" / "reviews" / f"{paper_id}.json"
            canonical_output.parent.mkdir(parents=True, exist_ok=True)
            existing_review = json.dumps(substantive_review(paper_id)) + "\n"
            canonical_output.write_text(existing_review, encoding="utf-8")
            job["output_path"] = f"data/reviews/alternate-{paper_id}.json"
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.130.0", stderr="")
                staged_root = Path(kwargs["cwd"])
                for relative_path in (
                    f"data/reviews/{paper_id}.json",
                    str(job["output_path"]),
                ):
                    output_path = staged_root / relative_path
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path.write_text(json.dumps(substantive_review(paper_id)), encoding="utf-8")
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            with self.assertRaisesRegex(
                ValueError,
                f"review output_path must exactly equal 'data/reviews/{paper_id}.json'",
            ):
                run_job(manifest_path, str(job["job_id"]), "codex", root=root)

            run.assert_not_called()
            self.assertEqual(canonical_output.read_text(encoding="utf-8"), existing_review)
            self.assertFalse((root / str(job["output_path"])).exists())

    def test_build_claude_command_uses_print_mode_and_json_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schema = schema_for_kind("source_dossier")
            job = {"kind": "source_dossier"}
            prompt = "Write a factual NotebookLM source dossier."

            command = build_claude_command(job, prompt, root)

            self.assertEqual(command[:2], ["claude", "-p"])
            self.assertIn(prompt, command)
            self.assertNotIn("--bare", command)
            self.assertIn("--output-format", command)
            self.assertIn("json", command)
            self.assertIn("--json-schema", command)
            self.assertIn(json.dumps(schema, ensure_ascii=False), command)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_source_dossier_job_writes_json_and_notebooklm_bundle(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "source-dossiers.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            raw_structured_output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
                "recommended_upload_sources": [],
                "citations": [],
                "missing_inputs": [],
            }
            structured_output = {
                **raw_structured_output,
                "citations": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(
                    args=["claude", "-p"],
                    returncode=0,
                    stdout=json.dumps({"result": raw_structured_output}),
                    stderr="",
                ),
            ]

            run_job(manifest_path, "episode-2026-05-12-01-dossier", "claude", root=root)

            script_path = root / "episodes" / "2026-05-12" / "01_peft" / "script.json"
            dossier_path = root / "episodes" / "2026-05-12" / "01_peft" / "notebooklm_bundle" / "research_dossier.md"
            handoff_path = root / "episodes" / "2026-05-12" / "01_peft" / "notebooklm_bundle" / "HANDOFF.md"
            angle_path = root / "episodes" / "2026-05-12" / "01_peft" / "episode_angle.json"
            angle_index_path = root / "data" / "series" / "episode_angles.jsonl"
            schema_path = root / "agent_jobs" / "schemas" / "source-dossier.schema.json"
            self.assertEqual(json.loads(script_path.read_text(encoding="utf-8")), structured_output)
            self.assertEqual(dossier_path.read_text(encoding="utf-8"), structured_output["research_dossier_markdown"])
            angle_record = json.loads(angle_path.read_text(encoding="utf-8"))
            self.assertEqual(angle_record["lead_angle"], "Budget-matched PEFT evidence")
            self.assertIn("episode-2026-05-12-01", angle_index_path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(schema_path.read_text(encoding="utf-8")), schema_for_kind("source_dossier"))
            handoff = handoff_path.read_text(encoding="utf-8")
            self.assertIn("## Episode Angle", handoff)
            self.assertIn("Budget-matched PEFT evidence", handoff)
            self.assertIn("Deep Dive", handoff)
            self.assertIn("Long", handoff)
            self.assertIn("Do not choose Debate", handoff)
            self.assertIn("research_dossier.md", handoff)
            self.assertIn("data/reviews/arxiv-2604.01694.json", handoff)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_source_dossier_job_rejects_thin_dossier(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "source-dossiers.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            structured_output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": "Too thin.",
                "recommended_upload_sources": [],
                "citations": [],
                "missing_inputs": [],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(
                    args=["claude", "-p"],
                    returncode=0,
                    stdout=json.dumps({"result": structured_output}),
                    stderr="",
                ),
            ]

            with self.assertRaisesRegex(RuntimeError, "source dossier output"):
                run_job(manifest_path, "episode-2026-05-12-01-dossier", "claude", root=root)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_research_ideas_job_writes_json_and_markdown(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "research-ideas.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-research-ideas",
                "kind": "research_ideas",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "source_output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "output_path": "episodes/2026-05-12/01_peft/research_ideas.json",
                "research_ideas_markdown_path": "episodes/2026-05-12/01_peft/research_ideas.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            raw_output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "Small Research Follow-Ups For PEFT",
                "episode_type": "paper_roundup",
                "ideas": [
                    {
                        "title": "Budget pressure as a model-behavior diagnostic",
                        "seed_papers": ["arxiv-2604.01694"],
                        "research_question": (
                            "When does comparison budget language carry an adaptation paper's claim?"
                        ),
                        "scenario": "A review table that compares adaptation claims across several papers.",
                        "why_it_is_interesting": (
                            "It turns review critique into a compact diagnostic for comparing adaptation claims."
                        ),
                        "serious_version": ("Build a reusable claim-framing diagnostic across adaptation papers."),
                        "tractable_first_step": (
                            "Tag five prior claims by whether budget language carries the argument."
                        ),
                        "project_shape": "quick_probe",
                        "estimated_effort": "tiny",
                        "priority": "primary",
                        "citations": [
                            "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                            "data/reviews/arxiv-2604.01694.json",
                        ],
                    }
                ],
                "citations": [],
                "missing_inputs": [],
            }
            output = {
                **raw_output,
                "title": "PEFT papers with stale baselines",
                "citations": [
                    "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                    "data/reviews/arxiv-2604.01694.json",
                ],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(
                    args=["claude", "-p"],
                    returncode=0,
                    stdout=json.dumps({"result": raw_output}),
                ),
            ]

            run_job(manifest_path, "episode-2026-05-12-01-research-ideas", "claude", root=root)

            output_path = root / "episodes" / "2026-05-12" / "01_peft" / "research_ideas.json"
            markdown_path = root / "episodes" / "2026-05-12" / "01_peft" / "research_ideas.md"
            schema_path = root / "agent_jobs" / "schemas" / "research-ideas.schema.json"
            self.assertEqual(json.loads(output_path.read_text(encoding="utf-8")), output)
            self.assertIn("# Research Ideas", markdown_path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(schema_path.read_text(encoding="utf-8")), schema_for_kind("research_ideas"))

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_check_agent_available_reports_broken_cli_stderr(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["codex", "--version"],
            returncode=1,
            stdout="",
            stderr="spawn missing vendored binary ENOENT",
        )

        with self.assertRaisesRegex(RuntimeError, "codex CLI is not usable"):
            check_agent_available("codex")

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_review_job_rejects_manifest_without_full_text_source(self, run):
        run.side_effect = AssertionError("subprocess should not run when review sources are invalid")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(
                json.dumps(
                    {
                        "job_id": "review-arxiv-2605.10933",
                        "kind": "review",
                        "paper_id": "arxiv-2605.10933",
                        "input_paths": ["data/papers/arxiv-2605.10933.md"],
                        "output_path": "data/reviews/arxiv-2605.10933.json",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "full-text source"):
                run_job(manifest_path, "review-arxiv-2605.10933", "codex", root=root)

            self.assertFalse((root / "data" / "reviews" / "arxiv-2605.10933.json").exists())

    def test_validate_job_output_rejects_unknown_job_kind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(UnsupportedJobKindError, "Unsupported job kind"):
                validate_job_output(root, {"kind": "source_dossier ", "output_path": "missing.json"})

    def test_validate_job_output_accepts_substantive_applied_assessment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_assessment_case(root)

            validate_job_output(root, job)

            self.assertTrue(output_path.exists())
            self.assertEqual(json.loads(output_path.read_text(encoding="utf-8")), substantive_applied_assessment())

    def test_applied_assessment_rejects_missing_assessment_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"] = record["assessments"][:1]  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "missing assessment.*paper-b"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_unknown_assessment_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][1]["paper_id"] = "paper-unknown"  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "unknown paper_id 'paper-unknown'"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_duplicate_assessment_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][1]["paper_id"] = "paper-a"  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "repeats paper_id 'paper-a'"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_duplicate_source_candidate_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates = [
                {"paper_id": "paper-a", "candidate_queries": ["bio_medicine"]},
                {"paper_id": "paper-a", "candidate_queries": ["bio_medicine"]},
            ]
            job, _, _ = write_applied_assessment_case(root, candidates=candidates)

            with self.assertRaisesRegex(OutputValidationError, "duplicate candidate paper_id 'paper-a'"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_unsafe_source_paper_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, candidate_path, _ = write_applied_assessment_case(root)
            candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
            candidates[0]["paper_id"] = "../../../escaped-paper"
            candidate_path.write_text(json.dumps(candidates), encoding="utf-8")

            with self.assertRaisesRegex(OutputValidationError, "invalid canonical paper_id"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_domain_lane_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["domain_lanes"] = [  # type: ignore[index]
                "scientific_discovery",
                "bio_medicine",
            ]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "domain_lanes must exactly match"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_empty_and_whitespace_source_lanes_even_when_output_matches(self):
        cases = ([], ["   "])
        for lanes in cases:
            with self.subTest(lanes=lanes):
                record = substantive_applied_assessment()
                record["assessments"][0]["domain_lanes"] = lanes  # type: ignore[index]
                candidates = [
                    {"paper_id": "paper-a", "candidate_queries": lanes},
                    {"paper_id": "paper-b", "candidate_queries": ["bio_medicine"]},
                ]
                self.assert_applied_assessment_rejected(
                    record,
                    "invalid candidate_queries",
                    candidates=candidates,
                )

    def test_applied_assessment_rejects_invalid_output_domain_lane_items(self):
        cases = ([], ["   "], [7], [" bio_medicine"])
        for lanes in cases:
            with self.subTest(lanes=lanes):
                record = substantive_applied_assessment()
                record["assessments"][0]["domain_lanes"] = lanes  # type: ignore[index]
                self.assert_applied_assessment_rejected(record, "invalid domain_lanes")

    def test_applied_assessment_rejects_assessment_order_drift(self):
        record = substantive_applied_assessment()
        record["assessments"] = list(reversed(record["assessments"]))  # type: ignore[arg-type]

        self.assert_applied_assessment_rejected(record, "assessment paper_ids must exactly match")

    def test_applied_assessment_rejects_stale_job_primary_domain_lane(self):
        record = substantive_applied_assessment()
        record["assessments"][0]["domain_lanes"] = ["robotics", "scientific_discovery"]  # type: ignore[index]
        candidates = [
            {
                "paper_id": "paper-a",
                "candidate_queries": ["robotics", "scientific_discovery"],
            },
            {"paper_id": "paper-b", "candidate_queries": ["bio_medicine"]},
        ]

        self.assert_applied_assessment_rejected(
            record,
            "primary candidate query.*job domain_lane",
            candidates=candidates,
        )

    def test_applied_assessment_rejects_missing_root_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            del record["citations"]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "missing fields: citations"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_extra_root_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["summary"] = "unexpected"
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "unexpected fields: summary"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_missing_item_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            del record["assessments"][0]["rationale"]  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "missing fields: rationale"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_extra_item_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["notes"] = "unexpected"  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "unexpected fields: notes"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_placeholder_and_too_short_required_text(self):
        cases = (
            ("domain_workflow", "This placeholder was emitted for the workflow.", "placeholder"),
            ("practical_stakes", "brief", "too-short"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = substantive_applied_assessment()
                record["assessments"][0][field] = value  # type: ignore[index]
                job, _, output_path = write_applied_assessment_case(root, record=record)

                with self.assertRaisesRegex(OutputValidationError, rf"{expected} field `{field}`"):
                    validate_job_output(root, job)

    def test_applied_assessment_rejects_advance_with_incidental_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["ai_role"] = "incidental"  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "advance outcome requires ai_role"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_hold_with_no_ai_role(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][1]["ai_role"] = "none"  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "hold outcome requires ai_role"):
                validate_job_output(root, job)

    def test_applied_assessment_accepts_drop_with_central_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["outcome"] = "drop"  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            validate_job_output(root, job)

    def test_applied_assessment_accepts_score_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["research_score_estimate"] = 0  # type: ignore[index]
            record["assessments"][0]["podcast_score_estimate"] = 10  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            validate_job_output(root, job)

    def test_applied_assessment_rejects_invalid_scores(self):
        cases = (
            ("research_score_estimate", -0.1),
            ("podcast_score_estimate", 10.1),
            ("research_score_estimate", True),
        )
        for field, value in cases:
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = substantive_applied_assessment()
                record["assessments"][0][field] = value  # type: ignore[index]
                job, _, output_path = write_applied_assessment_case(root, record=record)

                with self.assertRaisesRegex(OutputValidationError, rf"invalid 0-10 score `{field}`"):
                    validate_job_output(root, job)

    def test_applied_assessment_rejects_empty_or_unknown_validation_settings(self):
        for settings, expected in (([], "empty field"), (["laboratory"], "invalid item in")):
            with self.subTest(settings=settings), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = substantive_applied_assessment()
                record["assessments"][0]["validation_settings"] = settings  # type: ignore[index]
                job, _, _ = write_applied_assessment_case(root, record=record)

                with self.assertRaisesRegex(OutputValidationError, rf"{expected} `validation_settings`"):
                    validate_job_output(root, job)

    def test_applied_assessment_accepts_empty_risk_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["risk_flags"] = []  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            validate_job_output(root, job)

    def test_applied_assessment_rejects_placeholder_risk_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["risk_flags"] = ["todo"]  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "placeholder item in `risk_flags`"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_nonempty_missing_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["missing_inputs"] = ["full text"]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "missing_inputs must equal"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_missing_candidate_citation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["citations"] = ["data/other.json"]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "citations must include"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_non_string_citation_item(self):
        record = substantive_applied_assessment()
        record["citations"] = [record["candidate_path"], 7]

        self.assert_applied_assessment_rejected(record, "citations must contain nonempty strings")

    def test_applied_assessment_rejects_record_job_identity_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["domain_lane"] = "robotics"
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "domain_lane.*expected 'bio_medicine'"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_candidate_path_and_ordered_paper_id_drift(self):
        cases = (
            ("candidate_path", "data/candidates/other.json", "candidate_path"),
            ("paper_ids", ["paper-b", "paper-a"], "ordered job paper_ids"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = substantive_applied_assessment()
                record[field] = value
                job, _, _ = write_applied_assessment_case(root, record=record)

                with self.assertRaisesRegex(OutputValidationError, expected):
                    validate_job_output(root, job)

    def test_applied_assessment_rejects_non_list_assessments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"] = {}
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "field `assessments` must be a list"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_invalid_role_outcome_and_confidence_enums(self):
        cases = (("ai_role", "primary"), ("outcome", "review"), ("confidence", "certain"))
        for field, value in cases:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = substantive_applied_assessment()
                record["assessments"][0][field] = value  # type: ignore[index]
                job, _, _ = write_applied_assessment_case(root, record=record)

                with self.assertRaisesRegex(OutputValidationError, rf"invalid {field}"):
                    validate_job_output(root, job)

    def test_applied_assessment_rejects_non_string_validation_setting_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = substantive_applied_assessment()
            record["assessments"][0]["validation_settings"] = [["benchmark"]]  # type: ignore[index]
            job, _, _ = write_applied_assessment_case(root, record=record)

            with self.assertRaisesRegex(OutputValidationError, "invalid item in `validation_settings`"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_missing_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_assessment_case(root, write_output=False)

            with self.assertRaisesRegex(OutputValidationError, "is missing"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_malformed_output_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_assessment_case(root)
            output_path.write_text("{broken", encoding="utf-8")

            with self.assertRaisesRegex(OutputValidationError, "not valid JSON"):
                validate_job_output(root, job)

    def test_applied_assessment_translates_directory_and_invalid_utf8_outputs(self):
        for invalid_kind in ("directory", "invalid-utf8"):
            with self.subTest(invalid_kind=invalid_kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, _, output_path = write_applied_assessment_case(root)
                output_path.unlink()
                if invalid_kind == "directory":
                    output_path.mkdir()
                else:
                    output_path.write_bytes(b"\xff\xfe")

                with self.assertRaisesRegex(OutputValidationError, "missing or not a file|cannot be read"):
                    validate_job_output(root, job)

    def test_applied_assessment_candidate_source_io_failures_are_validation_errors(self):
        for invalid_kind in ("directory", "invalid-utf8"):
            with self.subTest(invalid_kind=invalid_kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, candidate_path, _ = write_applied_assessment_case(root)
                candidate_path.unlink()
                if invalid_kind == "directory":
                    candidate_path.mkdir()
                else:
                    candidate_path.write_bytes(b"\xff\xfe")

                with self.assertRaisesRegex(OutputValidationError, "candidate source.*cannot be read|not a file"):
                    validate_job_output(root, job)

    def test_applied_assessment_enforces_runtime_batch_count(self):
        for count in (0, 41):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = substantive_applied_assessment()
                job, _, output_path = write_applied_assessment_case(root, record=record)
                job["paper_ids"] = [f"paper-{index}" for index in range(count)]
                record["paper_ids"] = list(job["paper_ids"])
                original_assessments = record["assessments"]
                if not isinstance(original_assessments, list) or not original_assessments:
                    raise AssertionError("test assessment fixture must be a nonempty list")
                if count == 0:
                    record["assessments"] = []
                else:
                    record["assessments"] = [deepcopy(original_assessments[0]) for _ in range(count)]
                output_path.write_text(json.dumps(record), encoding="utf-8")

                with self.assertRaisesRegex(OutputValidationError, "between 1 and 40"):
                    validate_job_output(root, job)

    def test_applied_assessment_rejects_non_object_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_assessment_case(root)
            output_path.write_text("[]", encoding="utf-8")

            with self.assertRaisesRegex(OutputValidationError, "output must be an object"):
                validate_job_output(root, job)

    def test_applied_assessment_rejects_unreadable_candidate_source(self):
        cases = ((None, "is missing"), ("{broken", "not valid JSON"), ("{}", "must contain a list"))
        for source, expected in cases:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, candidate_path, _ = write_applied_assessment_case(root)
                if source is None:
                    candidate_path.unlink()
                else:
                    candidate_path.write_text(source, encoding="utf-8")

                with self.assertRaisesRegex(OutputValidationError, expected):
                    validate_job_output(root, job)

    def test_applied_shortlist_accepts_three_advance_papers_from_three_primary_lanes(self):
        self.assert_applied_shortlist_accepted()

    def test_applied_shortlist_rejects_unknown_selected_paper_id(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["selected_papers"][0]["paper_id"] = "paper-unknown"  # type: ignore[index]

        self.assert_applied_shortlist_rejected(record, "unknown paper_id 'paper-unknown'")

    def test_applied_shortlist_rejects_duplicate_selected_paper_id(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates, max_selected=4)
        record["selected_papers"].append(deepcopy(record["selected_papers"][0]))  # type: ignore[union-attr,index]

        self.assert_applied_shortlist_rejected(
            record,
            "repeats paper_id 'paper-robotics'",
            max_selected=4,
        )

    def test_applied_shortlist_rejects_title_drift_from_pool(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["selected_papers"][0]["title"] = "A Different Substantive Paper Title"  # type: ignore[index]

        self.assert_applied_shortlist_rejected(record, "title must exactly match")

    def test_applied_shortlist_rejects_ai_role_drift_from_nested_assessment(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["selected_papers"][0]["ai_role"] = "supporting"  # type: ignore[index]

        self.assert_applied_shortlist_rejected(record, "ai_role must exactly match")

    def test_applied_shortlist_rejects_domain_lane_drift_from_nested_assessment(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["selected_papers"][0]["domain_lanes"] = ["robotics", "bio_medicine"]  # type: ignore[index]

        self.assert_applied_shortlist_rejected(record, "domain_lanes must exactly match")

    def test_applied_shortlist_rejects_three_hold_selections(self):
        candidates = applied_shortlist_candidates(
            *((f"paper-hold-{index}", "robotics", "hold", "unclear") for index in range(3))
        )
        record = substantive_applied_shortlist(candidates)

        self.assert_applied_shortlist_rejected(
            record,
            "selected 3 hold papers, expected at most 2",
            candidates=candidates,
        )

    def test_applied_shortlist_requires_three_selected_primary_lanes_when_available(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
                ("paper-science", "scientific_discovery", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
        )

        self.assert_applied_shortlist_rejected(
            record,
            "selected papers must span at least 3 primary lanes",
            candidates=candidates,
        )

    def test_applied_shortlist_accepts_auditable_stronger_work_diversity_exception(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
                ("paper-science", "scientific_discovery", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["climate_energy", "scientific_discovery"],
            "stronger_selected_paper_ids": ["paper-robotics", "paper-robotics-two"],
            "rationale": (
                "paper-robotics and paper-robotics-two have materially stronger workflow evidence than the "
                "omitted climate_energy and scientific_discovery work, so replacing either selected paper "
                "would weaken the episode's factual foundation."
            ),
        }

        self.assert_applied_shortlist_accepted(record=record, candidates=candidates)

    def test_applied_shortlist_rejects_missing_or_extra_diversity_exception_fields(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("rationale", None, "diversity_exception is missing fields: rationale"),
            ("notes", "extra", "diversity_exception has unexpected fields: notes"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                diversity_exception = record["diversity_exception"]
                assert isinstance(diversity_exception, dict)
                if value is None:
                    del diversity_exception[field]
                else:
                    diversity_exception[field] = value
                self.assert_applied_shortlist_rejected(record, expected)

    def test_applied_shortlist_rejects_unused_exception_for_underdiverse_selection(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
        )

        self.assert_applied_shortlist_rejected(
            record,
            "selected papers must span at least 3 primary lanes or use a valid diversity_exception",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_used_exception_when_unnecessary(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": [],
            "stronger_selected_paper_ids": ["paper-robotics"],
            "rationale": "The selected robotics paper has strong applied evidence for the episode.",
        }

        self.assert_applied_shortlist_rejected(
            record,
            (
                "diversity_exception may be used only when the diversity antecedent is active "
                "and selection spans fewer than 3 primary lanes"
            ),
        )

    def test_applied_shortlist_rejects_used_exception_when_antecedent_is_inactive(self):
        candidates = applied_shortlist_candidates(
            ("paper-robotics-a", "robotics", "advance", "central"),
            ("paper-robotics-b", "robotics", "advance", "central"),
            ("paper-medicine", "bio_medicine", "advance", "central"),
        )
        record = substantive_applied_shortlist(candidates)
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": [],
            "stronger_selected_paper_ids": ["paper-robotics-a"],
            "rationale": "The selected robotics paper has strong applied evidence for the episode.",
        }

        self.assert_applied_shortlist_rejected(
            record,
            "diversity_exception may be used only when the diversity antecedent is active",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_wrong_or_duplicate_omitted_advance_lanes(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
                ("paper-science", "scientific_discovery", "advance", "central"),
            ),
        ]
        for omitted_lanes in (
            [],
            ["climate_energy", "climate_energy"],
            ["scientific_discovery", "climate_energy"],
        ):
            with self.subTest(omitted_lanes=omitted_lanes):
                record = substantive_applied_shortlist(
                    candidates,
                    selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
                )
                record["diversity_exception"] = {
                    "used": True,
                    "omitted_advance_lanes": omitted_lanes,
                    "stronger_selected_paper_ids": ["paper-robotics"],
                    "rationale": (
                        "The selected robotics paper has materially stronger workflow evidence than omitted work."
                    ),
                }
                self.assert_applied_shortlist_rejected(
                    record,
                    "omitted_advance_lanes must exactly equal",
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_invalid_stronger_selected_paper_ids(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        cases = (
            ([], "must be a nonempty list"),
            (["paper-robotics", "paper-robotics"], "must contain unique paper IDs"),
            (["paper-unknown"], "must contain only selected paper IDs"),
            (["paper-climate"], "must contain only selected paper IDs"),
        )
        for stronger_ids, expected in cases:
            with self.subTest(stronger_ids=stronger_ids):
                record = substantive_applied_shortlist(
                    candidates,
                    selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
                )
                record["diversity_exception"] = {
                    "used": True,
                    "omitted_advance_lanes": ["climate_energy"],
                    "stronger_selected_paper_ids": stronger_ids,
                    "rationale": (
                        "The selected robotics paper has materially stronger workflow evidence than omitted work."
                    ),
                }
                self.assert_applied_shortlist_rejected(record, expected, candidates=candidates)

    def test_applied_shortlist_rejects_hold_as_stronger_displacement_paper(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-hold", "robotics", "hold", "supporting"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-hold", "paper-medicine"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["climate_energy"],
            "stronger_selected_paper_ids": ["paper-robotics-hold"],
            "rationale": (
                "paper-robotics-hold has stronger evidence than the omitted climate_energy work, and the "
                "comparison explains why this selected paper consumes the available editorial attention."
            ),
        }

        self.assert_applied_shortlist_rejected(
            record,
            "must identify selected advance papers from overrepresented primary lanes",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_singleton_lane_as_stronger_displacement_paper(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["climate_energy"],
            "stronger_selected_paper_ids": ["paper-medicine"],
            "rationale": (
                "paper-medicine has stronger evidence than the omitted climate_energy work, and the comparison "
                "explains why this selected paper consumes the available editorial attention."
            ),
        }

        self.assert_applied_shortlist_rejected(
            record,
            "must identify selected advance papers from overrepresented primary lanes",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_short_or_placeholder_exception_rationale(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        for rationale, expected in (
            ("These papers win.", "rationale must contain at least 80 characters"),
            (
                "This placeholder was emitted for paper-robotics instead of comparing its evidence with "
                "the omitted climate_energy lane in an auditable editorial decision.",
                "placeholder rationale",
            ),
        ):
            with self.subTest(rationale=rationale):
                record = substantive_applied_shortlist(
                    candidates,
                    selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
                )
                record["diversity_exception"] = {
                    "used": True,
                    "omitted_advance_lanes": ["climate_energy"],
                    "stronger_selected_paper_ids": ["paper-robotics"],
                    "rationale": rationale,
                }
                self.assert_applied_shortlist_rejected(record, expected, candidates=candidates)

    def test_applied_shortlist_rejects_exception_rationale_missing_lane_or_paper_linkage(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        cases = (
            (
                "paper-robotics has stronger operational evidence, so it should retain scarce editorial "
                "attention instead of the omitted domain work in this portfolio.",
                "must mention omitted advance lane 'climate_energy'",
            ),
            (
                "The selected robotics work has stronger operational evidence than climate_energy, so it "
                "should retain scarce editorial attention in this portfolio.",
                "must mention stronger selected paper_id 'paper-robotics'",
            ),
        )
        for rationale, expected in cases:
            with self.subTest(expected=expected):
                record = substantive_applied_shortlist(
                    candidates,
                    selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
                )
                record["diversity_exception"] = {
                    "used": True,
                    "omitted_advance_lanes": ["climate_energy"],
                    "stronger_selected_paper_ids": ["paper-robotics"],
                    "rationale": rationale,
                }
                self.assert_applied_shortlist_rejected(record, expected, candidates=candidates)

    def test_applied_shortlist_accepts_exception_rationale_at_80_character_boundary(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        prefix = "paper-robotics displaces climate_energy because its evidence is stronger: "
        rationale = prefix + ("x" * (80 - len(prefix)))
        self.assertEqual(len(rationale), 80)
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["climate_energy"],
            "stronger_selected_paper_ids": ["paper-robotics"],
            "rationale": rationale,
        }

        self.assert_applied_shortlist_accepted(record=record, candidates=candidates)

    def test_applied_shortlist_rejects_incomplete_multi_lane_displacement_evidence(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
                ("paper-robotics-three", "robotics", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-robotics-three"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["bio_medicine", "climate_energy"],
            "stronger_selected_paper_ids": ["paper-robotics"],
            "rationale": (
                "paper-robotics has stronger evidence than the omitted bio_medicine and climate_energy work, "
                "but this explanation names only one selected replacement candidate."
            ),
        }

        self.assert_applied_shortlist_rejected(
            record,
            "must name at least 2 unique valid displacement papers to restore 3 primary lanes",
            candidates=candidates,
        )

    def test_applied_shortlist_accepts_complete_multi_lane_displacement_evidence(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
                ("paper-robotics-three", "robotics", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-robotics-three"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["bio_medicine", "climate_energy"],
            "stronger_selected_paper_ids": ["paper-robotics", "paper-robotics-two"],
            "rationale": (
                "paper-robotics and paper-robotics-two each have stronger evidence than the omitted "
                "bio_medicine and climate_energy work, naming both papers that would be replaced to restore "
                "three primary lanes."
            ),
        }

        self.assert_applied_shortlist_accepted(record=record, candidates=candidates)

    def test_applied_shortlist_rejects_exception_rationale_below_80_character_boundary(self):
        candidates = [
            *default_applied_shortlist_candidates(),
            *applied_shortlist_candidates(
                ("paper-robotics-two", "robotics", "advance", "central"),
            ),
        ]
        prefix = "paper-robotics displaces climate_energy because its evidence is stronger: "
        rationale = prefix + ("x" * (79 - len(prefix)))
        self.assertEqual(len(rationale), 79)
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-robotics", "paper-robotics-two", "paper-medicine"],
        )
        record["diversity_exception"] = {
            "used": True,
            "omitted_advance_lanes": ["climate_energy"],
            "stronger_selected_paper_ids": ["paper-robotics"],
            "rationale": rationale,
        }

        self.assert_applied_shortlist_rejected(
            record,
            "rationale must contain at least 80 characters",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_selection_without_strict_advance_majority(self):
        cases = (
            applied_shortlist_candidates(
                ("paper-hold-a", "robotics", "hold", "supporting"),
                ("paper-hold-b", "bio_medicine", "hold", "unclear"),
            ),
            applied_shortlist_candidates(
                ("paper-advance", "robotics", "advance", "central"),
                ("paper-hold-a", "bio_medicine", "hold", "supporting"),
                ("paper-hold-b", "climate_energy", "hold", "unclear"),
            ),
        )
        for candidates in cases:
            with self.subTest(paper_ids=[candidate["paper_id"] for candidate in candidates]):
                record = substantive_applied_shortlist(candidates)
                self.assert_applied_shortlist_rejected(
                    record,
                    "must select strictly more advance papers than hold papers",
                    candidates=candidates,
                )

    def test_applied_shortlist_accepts_strict_advance_majority(self):
        cases = (
            applied_shortlist_candidates(
                ("paper-advance-a", "robotics", "advance", "central"),
                ("paper-advance-b", "bio_medicine", "advance", "supporting"),
                ("paper-hold", "climate_energy", "hold", "unclear"),
            ),
            applied_shortlist_candidates(
                ("paper-advance-a", "robotics", "advance", "central"),
                ("paper-advance-b", "bio_medicine", "advance", "supporting"),
                ("paper-advance-c", "climate_energy", "advance", "central"),
                ("paper-hold-a", "education", "hold", "unclear"),
                ("paper-hold-b", "scientific_discovery", "hold", "supporting"),
            ),
        )
        for candidates in cases:
            with self.subTest(paper_ids=[candidate["paper_id"] for candidate in candidates]):
                max_selected = len(candidates)
                record = substantive_applied_shortlist(candidates, max_selected=max_selected)
                self.assert_applied_shortlist_accepted(
                    record=record,
                    candidates=candidates,
                    max_selected=max_selected,
                )

    def test_applied_shortlist_requires_exact_unused_diversity_exception_state(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["diversity_exception"] = {
            "used": False,
            "omitted_advance_lanes": ["climate_energy"],
            "stronger_selected_paper_ids": [],
            "rationale": "",
        }

        self.assert_applied_shortlist_rejected(
            record,
            "unused diversity_exception must equal",
        )

    def test_applied_shortlist_accepts_three_papers_when_advance_pool_has_two_primary_lanes(self):
        candidates = applied_shortlist_candidates(
            ("paper-robotics-a", "robotics", "advance", "central"),
            ("paper-robotics-b", "robotics", "advance", "central"),
            ("paper-medicine", "bio_medicine", "advance", "central"),
        )
        record = substantive_applied_shortlist(candidates)

        self.assert_applied_shortlist_accepted(record=record, candidates=candidates)

    def test_applied_shortlist_counts_only_primary_lane_for_multi_lane_papers(self):
        candidates = [
            applied_shortlist_candidate(
                "paper-multilane",
                "Robotic Diagnostics across Clinical and Energy Systems",
                "robotics",
                domain_lanes=["robotics", "bio_medicine", "climate_energy"],
            ),
            *applied_shortlist_candidates(
                ("paper-robotics-b", "robotics", "advance", "central"),
                ("paper-robotics-c", "robotics", "advance", "central"),
                ("paper-medicine", "bio_medicine", "advance", "central"),
                ("paper-climate", "climate_energy", "advance", "central"),
            ),
        ]
        record = substantive_applied_shortlist(
            candidates,
            selected_ids=["paper-multilane", "paper-robotics-b", "paper-robotics-c"],
        )

        self.assert_applied_shortlist_rejected(
            record,
            "selected papers must span at least 3 primary lanes",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_root_field_schema_drift(self):
        candidates = default_applied_shortlist_candidates()
        cases = (("citations", None, "missing fields: citations"), ("summary", "extra", "unexpected fields: summary"))
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                if value is None:
                    del record[field]
                else:
                    record[field] = value
                self.assert_applied_shortlist_rejected(record, expected)

    def test_applied_shortlist_rejects_selected_item_field_schema_drift(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("applied_evidence_rationale", None, "missing fields: applied_evidence_rationale"),
            ("notes", "extra", "unexpected fields: notes"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                selected = record["selected_papers"][0]  # type: ignore[index]
                if value is None:
                    del selected[field]
                else:
                    selected[field] = value
                self.assert_applied_shortlist_rejected(record, expected)

    def test_applied_shortlist_rejects_record_job_lineage_drift(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("candidate_path", "data/triage/applied-pools/other.json", "candidate_path"),
            ("assessment_paths", list(reversed(APPLIED_SHORTLIST_ASSESSMENT_PATHS)), "ordered assessment_paths"),
            ("max_selected", 2, "max_selected"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                record[field] = value
                self.assert_applied_shortlist_rejected(record, expected)

    def test_applied_shortlist_rejects_empty_non_list_and_over_limit_selection(self):
        candidates = default_applied_shortlist_candidates()
        cases: tuple[tuple[object, str], ...] = (
            ([], "nonempty list"),
            ({}, "nonempty list"),
            (substantive_applied_shortlist(candidates)["selected_papers"], "expected at most 2"),
        )
        for selected, expected in cases:
            with self.subTest(selected=selected):
                record = substantive_applied_shortlist(candidates, max_selected=2)
                record["selected_papers"] = selected
                self.assert_applied_shortlist_rejected(record, expected, max_selected=2)

    def test_applied_shortlist_rejects_bool_and_out_of_range_job_maximum(self):
        candidates = default_applied_shortlist_candidates()
        for max_selected in (True, 0, 11):
            with self.subTest(max_selected=max_selected):
                record = substantive_applied_shortlist(candidates)
                record["max_selected"] = max_selected
                self.assert_applied_shortlist_rejected(
                    record,
                    "job max_selected must be an integer from 1 to 10",
                    max_selected=max_selected,
                )

    def test_applied_shortlist_rejects_noninteger_record_maximum_even_when_equal_to_job(self):
        candidates = default_applied_shortlist_candidates()
        for record_maximum, job_maximum in ((True, 1), (3.0, 3)):
            with self.subTest(record_maximum=record_maximum):
                record = substantive_applied_shortlist(
                    candidates,
                    selected_ids=["paper-robotics"],
                    max_selected=job_maximum,
                )
                record["max_selected"] = record_maximum
                self.assert_applied_shortlist_rejected(
                    record,
                    "record max_selected must be an integer from 1 to 10",
                    max_selected=job_maximum,
                )

    def test_applied_shortlist_rejects_malformed_pool_shapes_without_crashing(self):
        record = substantive_applied_shortlist(default_applied_shortlist_candidates())
        for candidates in ([], {}, ["paper-robotics"]):
            with self.subTest(candidates=candidates):
                self.assert_applied_shortlist_rejected(
                    record,
                    "candidate pool",
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_duplicate_or_noncanonical_pool_ids(self):
        base = default_applied_shortlist_candidates()
        cases = (
            [base[0], deepcopy(base[0])],
            [{**base[0], "paper_id": " paper-robotics"}],
            [{**base[0], "paper_id": ""}],
        )
        record = substantive_applied_shortlist(base)
        for candidates in cases:
            with self.subTest(candidates=candidates):
                self.assert_applied_shortlist_rejected(
                    record,
                    "paper_id",
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_malformed_candidate_queries_without_crashing(self):
        base = default_applied_shortlist_candidates()
        for value in (None, [], "robotics", [""], [7], [" robotics"]):
            with self.subTest(value=value):
                candidates = deepcopy(base)
                if value is None:
                    del candidates[0]["candidate_queries"]
                else:
                    candidates[0]["candidate_queries"] = value
                record = substantive_applied_shortlist(base)
                self.assert_applied_shortlist_rejected(
                    record,
                    "invalid candidate_queries",
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_malformed_nested_assessment_without_crashing(self):
        base = default_applied_shortlist_candidates()
        cases = (
            ("applied_assessment", [], "applied_assessment must be an object"),
            ("outcome", "drop", "invalid outcome"),
            ("outcome", [], "invalid outcome"),
            ("domain_lanes", [], "invalid domain_lanes"),
            ("ai_role", "primary", "invalid ai_role"),
            ("ai_role", [], "invalid ai_role"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                candidates = deepcopy(base)
                if field == "applied_assessment":
                    candidates[0][field] = value
                else:
                    assessment = candidates[0]["applied_assessment"]
                    assert isinstance(assessment, dict)
                    assessment[field] = value
                record = substantive_applied_shortlist(base)
                self.assert_applied_shortlist_rejected(
                    record,
                    expected,
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_nested_assessment_paper_id_mismatch(self):
        candidates = default_applied_shortlist_candidates()
        assessment = candidates[0]["applied_assessment"]
        assert isinstance(assessment, dict)
        assessment["paper_id"] = "paper-other"
        record = substantive_applied_shortlist(default_applied_shortlist_candidates())

        self.assert_applied_shortlist_rejected(
            record,
            "nested applied_assessment paper_id must equal outer candidate paper_id",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_noncanonical_or_unlisted_assessment_path(self):
        canonical_path = APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
        cases: tuple[object, ...] = (
            "data/triage/applied-assessments/unlisted.json",
            f" {canonical_path}",
            canonical_path.replace("/robotics-0001.json", "/../arxiv_applied_domain/robotics-0001.json"),
            "../outside-project.json",
            7,
        )
        for assessment_path in cases:
            with self.subTest(assessment_path=assessment_path):
                candidates = default_applied_shortlist_candidates()
                candidates[0]["applied_assessment_path"] = assessment_path
                record = substantive_applied_shortlist(default_applied_shortlist_candidates())
                self.assert_applied_shortlist_rejected(
                    record,
                    "applied_assessment_path",
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_missing_malformed_or_nonobject_assessment_source(self):
        cases = (("missing", None), ("malformed", "{broken"), ("nonobject", "[]"))
        for case, source in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, _, _ = write_applied_shortlist_case(root)
                assessment_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
                if source is None:
                    assessment_path.unlink()
                else:
                    assessment_path.write_text(source, encoding="utf-8")

                with self.assertRaisesRegex(OutputValidationError, "assessment source"):
                    validate_job_output(root, job)

    def test_applied_shortlist_rejects_unsafe_pool_and_selected_paper_ids(self):
        candidates = default_applied_shortlist_candidates()
        unsafe_candidates = deepcopy(candidates)
        unsafe_candidates[0]["paper_id"] = "../../../escaped-paper"
        self.assert_applied_shortlist_rejected(
            substantive_applied_shortlist(unsafe_candidates),
            "invalid canonical paper_id",
            candidates=unsafe_candidates,
        )

        record = substantive_applied_shortlist(candidates)
        record["selected_papers"][0]["paper_id"] = "../../../escaped-paper"  # type: ignore[index]
        self.assert_applied_shortlist_rejected(
            record,
            "invalid canonical paper_id",
            candidates=candidates,
        )

    def test_applied_shortlist_rejects_bad_assessment_source_rows(self):
        cases: tuple[object, ...] = (
            {"assessments": {}},
            {"assessments": ["not-an-object"]},
            {"assessments": [{"paper_id": ""}]},
        )
        for source in cases:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, _, _ = write_applied_shortlist_case(root)
                assessment_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
                assessment_path.write_text(json.dumps(source), encoding="utf-8")

                with self.assertRaisesRegex(OutputValidationError, "assessment source"):
                    validate_job_output(root, job)

    def test_applied_shortlist_rejects_missing_mismatched_or_duplicate_source_assessment(self):
        for case in ("missing", "mismatched", "duplicate"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, _, _ = write_applied_shortlist_case(root)
                assessment_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
                source = json.loads(assessment_path.read_text(encoding="utf-8"))
                rows = source["assessments"]
                if case == "missing":
                    source["assessments"] = rows[1:]
                elif case == "mismatched":
                    rows[0]["rationale"] = "A different source assessment rationale with enough detail."
                else:
                    rows.append(deepcopy(rows[0]))
                assessment_path.write_text(json.dumps(source), encoding="utf-8")

                with self.assertRaisesRegex(OutputValidationError, "assessment source|lineage"):
                    validate_job_output(root, job)

    def test_applied_shortlist_translates_symlink_loop_during_assessment_path_resolution(self):
        for case in ("job", "candidate"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, candidate_path, _ = write_applied_shortlist_case(root)
                if case == "job":
                    loop_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
                    loop_path.unlink()
                else:
                    loop_relpath = "data/triage/applied-assessments/loop.json"
                    loop_path = root / loop_relpath
                    loop_path.parent.mkdir(parents=True, exist_ok=True)
                    pool = json.loads(candidate_path.read_text(encoding="utf-8"))
                    pool[0]["applied_assessment_path"] = loop_relpath
                    candidate_path.write_text(json.dumps(pool), encoding="utf-8")
                loop_path.symlink_to(loop_path.name)

                with self.assertRaisesRegex(OutputValidationError, "cannot resolve.*assessment path"):
                    validate_job_output(root, job)

    def test_applied_shortlist_rejects_exact_or_canonical_duplicate_assessment_paths(self):
        canonical_path = APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
        alias_path = canonical_path.replace(
            "/robotics-0001.json",
            "/../arxiv_applied_domain/robotics-0001.json",
        )
        for duplicate_path in (canonical_path, alias_path):
            with self.subTest(duplicate_path=duplicate_path), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, _, output_path = write_applied_shortlist_case(root)
                job["assessment_paths"] = [canonical_path, duplicate_path]
                record = json.loads(output_path.read_text(encoding="utf-8"))
                record["assessment_paths"] = [canonical_path, duplicate_path]
                if duplicate_path not in record["citations"]:
                    record["citations"].append(duplicate_path)
                output_path.write_text(json.dumps(record), encoding="utf-8")

                with self.assertRaisesRegex(
                    OutputValidationError,
                    "duplicate assessment_paths after canonical resolution",
                ):
                    validate_job_output(root, job)

    def test_applied_shortlist_rejects_source_paper_id_repeated_across_assessment_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_shortlist_case(root)
            first_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
            second_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[1]
            first_source = json.loads(first_path.read_text(encoding="utf-8"))
            second_source = json.loads(second_path.read_text(encoding="utf-8"))
            second_source["assessments"].append(deepcopy(first_source["assessments"][0]))
            second_path.write_text(json.dumps(second_source), encoding="utf-8")

            with self.assertRaisesRegex(
                OutputValidationError,
                "source paper_id.*appears in multiple assessment files",
            ):
                validate_job_output(root, job)

    def test_applied_shortlist_lineage_comparison_is_json_type_sensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, candidate_path, _ = write_applied_shortlist_case(root)
            pool = json.loads(candidate_path.read_text(encoding="utf-8"))
            pool[0]["applied_assessment"]["research_score_estimate"] = 1
            candidate_path.write_text(json.dumps(pool), encoding="utf-8")
            assessment_path = root / APPLIED_SHORTLIST_ASSESSMENT_PATHS[0]
            source = json.loads(assessment_path.read_text(encoding="utf-8"))
            source["assessments"][0]["research_score_estimate"] = True
            assessment_path.write_text(json.dumps(source), encoding="utf-8")

            with self.assertRaisesRegex(
                OutputValidationError,
                "does not match assessment source lineage",
            ):
                validate_job_output(root, job)

    def test_applied_shortlist_rejects_non_mapping_selected_item(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["selected_papers"] = ["paper-robotics"]

        self.assert_applied_shortlist_rejected(record, r"selected_papers\[0\] must be an object")

    def test_applied_shortlist_rejects_short_and_placeholder_selected_text(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("applied_workflow_summary", "brief", "too-short"),
            ("applied_evidence_rationale", "This placeholder was emitted for evidence.", "placeholder"),
            ("selection_rationale", "brief", "too-short"),
            ("expected_episode_value", "todo", "too-short"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                record["selected_papers"][0][field] = value  # type: ignore[index]
                self.assert_applied_shortlist_rejected(
                    record,
                    rf"{expected} field `{field}`",
                )

    def test_applied_shortlist_rejects_short_or_placeholder_title_even_when_source_matches(self):
        for title, expected in (("brief", "too-short"), ("This placeholder was emitted", "placeholder")):
            with self.subTest(title=title):
                candidates = default_applied_shortlist_candidates()
                candidates[0]["title"] = title
                record = substantive_applied_shortlist(candidates)
                self.assert_applied_shortlist_rejected(
                    record,
                    rf"{expected} field `title`",
                    candidates=candidates,
                )

    def test_applied_shortlist_rejects_short_and_placeholder_portfolio_text(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("prior_angle_use", "brief", "too-short"),
            ("portfolio_rationale", "This placeholder was emitted for the portfolio.", "placeholder"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                record[field] = value
                self.assert_applied_shortlist_rejected(
                    record,
                    rf"{expected} field `{field}`",
                )

    def test_applied_shortlist_accepts_score_boundaries(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["selected_papers"][0]["research_score_estimate"] = 0  # type: ignore[index]
        record["selected_papers"][0]["podcast_score_estimate"] = 10  # type: ignore[index]

        self.assert_applied_shortlist_accepted(record=record)

    def test_applied_shortlist_rejects_bool_and_out_of_range_scores(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("research_score_estimate", True),
            ("research_score_estimate", -0.1),
            ("podcast_score_estimate", 10.1),
        )
        for field, value in cases:
            with self.subTest(field=field, value=value):
                record = substantive_applied_shortlist(candidates)
                record["selected_papers"][0][field] = value  # type: ignore[index]
                self.assert_applied_shortlist_rejected(
                    record,
                    rf"invalid 0-10 score `{field}`",
                )

    def test_applied_shortlist_rejects_invalid_ai_and_episode_role_enums(self):
        candidates = default_applied_shortlist_candidates()
        cases = (
            ("ai_role", "primary", "invalid ai_role"),
            ("ai_role", [], "invalid ai_role"),
            ("episode_role", "contrast", "invalid episode_role"),
            ("episode_role", [], "invalid episode_role"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                record = substantive_applied_shortlist(candidates)
                record["selected_papers"][0][field] = value  # type: ignore[index]
                self.assert_applied_shortlist_rejected(record, expected)

    def test_applied_shortlist_accepts_maximum_boundaries(self):
        candidates = default_applied_shortlist_candidates()
        for max_selected, selected_ids in (
            (1, ["paper-robotics"]),
            (10, ["paper-robotics", "paper-medicine", "paper-climate"]),
        ):
            with self.subTest(max_selected=max_selected):
                record = substantive_applied_shortlist(
                    candidates,
                    selected_ids=selected_ids,
                    max_selected=max_selected,
                )
                self.assert_applied_shortlist_accepted(
                    record=record,
                    max_selected=max_selected,
                )

    def test_applied_shortlist_rejects_missing_candidate_or_assessment_citations(self):
        candidates = default_applied_shortlist_candidates()
        required_paths = [
            "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json",
            *APPLIED_SHORTLIST_ASSESSMENT_PATHS,
        ]
        for missing_path in required_paths:
            with self.subTest(missing_path=missing_path):
                record = substantive_applied_shortlist(candidates)
                record["citations"] = [path for path in required_paths if path != missing_path]
                self.assert_applied_shortlist_rejected(
                    record,
                    rf"citations must include {missing_path}",
                )

    def test_applied_shortlist_rejects_non_string_or_empty_citation(self):
        candidates = default_applied_shortlist_candidates()
        for invalid_citation in (7, ""):
            with self.subTest(invalid_citation=invalid_citation):
                record = substantive_applied_shortlist(candidates)
                record["citations"].append(invalid_citation)  # type: ignore[union-attr]
                self.assert_applied_shortlist_rejected(
                    record,
                    "citations must contain nonempty strings",
                )

    def test_applied_shortlist_rejects_invalid_notable_rejected_theme(self):
        candidates = default_applied_shortlist_candidates()
        for themes in ({}, [""], [7], ["todo"]):
            with self.subTest(themes=themes):
                record = substantive_applied_shortlist(candidates)
                record["notable_rejected_themes"] = themes
                self.assert_applied_shortlist_rejected(
                    record,
                    "notable_rejected_themes",
                )

    def test_applied_shortlist_rejects_nonempty_missing_inputs(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["missing_inputs"] = ["assessment file"]

        self.assert_applied_shortlist_rejected(record, r"missing_inputs must equal \[\]")

    def test_applied_shortlist_aggregates_errors_under_production_ready_prefix(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        record["prior_angle_use"] = "brief"
        record["portfolio_rationale"] = "brief"

        self.assert_applied_shortlist_rejected(
            record,
            "(?s)Applied candidate shortlist output is not production-ready:.*prior_angle_use.*portfolio_rationale",
        )

    def test_applied_shortlist_rejects_missing_or_malformed_candidate_pool(self):
        candidates = default_applied_shortlist_candidates()
        record = substantive_applied_shortlist(candidates)
        for source, expected in ((None, "cannot be read"), ("{broken", "cannot be read")):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job, candidate_path, _ = write_applied_shortlist_case(root, record=record)
                if source is None:
                    candidate_path.unlink()
                else:
                    candidate_path.write_text(source, encoding="utf-8")

                with self.assertRaisesRegex(OutputValidationError, expected):
                    validate_job_output(root, job)

    def test_applied_shortlist_rejects_missing_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, _ = write_applied_shortlist_case(root, write_output=False)

            with self.assertRaisesRegex(OutputValidationError, "is missing"):
                validate_job_output(root, job)

    def test_applied_shortlist_rejects_malformed_output_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_shortlist_case(root)
            output_path.write_text("{broken", encoding="utf-8")

            with self.assertRaisesRegex(OutputValidationError, "not valid JSON"):
                validate_job_output(root, job)

    def test_applied_shortlist_rejects_non_object_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_shortlist_case(root)
            output_path.write_text("[]", encoding="utf-8")

            with self.assertRaisesRegex(OutputValidationError, "output must be an object"):
                validate_job_output(root, job)

    def test_applied_shortlist_translates_directory_output_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_shortlist_case(root)
            output_path.unlink()
            output_path.mkdir()

            with self.assertRaisesRegex(
                OutputValidationError,
                "(?s)Applied candidate shortlist output is not production-ready:.*not a file",
            ):
                validate_job_output(root, job)

    def test_applied_shortlist_translates_invalid_utf8_output_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, _, output_path = write_applied_shortlist_case(root)
            output_path.write_bytes(b"\xff\xfe\xfa")

            with self.assertRaisesRegex(
                OutputValidationError,
                "(?s)Applied candidate shortlist output is not production-ready:.*cannot be read",
            ):
                validate_job_output(root, job)

    def test_validate_job_output_accepts_candidate_shortlist_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data" / "candidates" / "2026-05-25" / "arxiv.json"
            output_path = root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            output_path.parent.mkdir(parents=True)
            candidate_path.write_text(
                json.dumps(
                    [
                        {
                            "paper_id": "arxiv-2605.23904",
                            "title": "SkillOpt: Executive Strategy for Self-Evolving Agent Skills",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            output_path.write_text(
                json.dumps(
                    {
                        "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                        "max_selected": 10,
                        "selection_mode": "independent",
                        "prior_angle_use": "Prior angles were considered as context, not as a required theme.",
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-2605.23904",
                                "title": "SkillOpt: Executive Strategy for Self-Evolving Agent Skills",
                                "selection_rationale": "The abstract makes a concrete optimization claim.",
                                "expected_episode_value": "It can anchor a useful discussion of agent skill training.",
                                "relation_to_prior_angles": "independent",
                                "research_score_estimate": 7.0,
                                "podcast_score_estimate": 8.0,
                            }
                        ],
                        "portfolio_rationale": (
                            "The shortlist starts with concrete claims and leaves room for contrast."
                        ),
                        "notable_rejected_themes": [],
                        "citations": ["data/candidates/2026-05-25/arxiv.json"],
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            validate_job_output(
                root,
                {
                    "kind": "candidate_shortlist",
                    "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                    "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
                    "max_selected": 10,
                },
            )

    def test_validate_job_output_rejects_candidate_shortlist_unknown_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data" / "candidates" / "2026-05-25" / "arxiv.json"
            output_path = root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            output_path.parent.mkdir(parents=True)
            candidate_path.write_text(json.dumps([{"paper_id": "arxiv-2605.23904"}]), encoding="utf-8")
            output_path.write_text(
                json.dumps(
                    {
                        "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                        "max_selected": 10,
                        "selection_mode": "independent",
                        "prior_angle_use": "Prior angles were considered as context, not as a required theme.",
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-unknown",
                                "title": "Unknown paper selected from nowhere",
                                "selection_rationale": "This should be rejected because the ID is absent.",
                                "expected_episode_value": "It cannot be reviewed from the candidate batch.",
                                "relation_to_prior_angles": "independent",
                                "research_score_estimate": 7.0,
                                "podcast_score_estimate": 8.0,
                            }
                        ],
                        "portfolio_rationale": "The shortlist contains an unknown candidate identifier.",
                        "notable_rejected_themes": [],
                        "citations": ["data/candidates/2026-05-25/arxiv.json"],
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "unknown paper_id"):
                validate_job_output(
                    root,
                    {
                        "kind": "candidate_shortlist",
                        "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                        "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
                        "max_selected": 10,
                    },
                )

    def test_validate_job_output_accepts_review_backed_episode_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_path = root / "episodes" / "2026-05-25" / "01_frontier_ml_roundup" / "episode_selection.json"
            output_path.parent.mkdir(parents=True)
            review_paths = ["data/reviews/arxiv-2605.23904.json", "data/reviews/arxiv-2605.23905.json"]
            output_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                        "title": "Daily frontier ML",
                        "episode_type": "frontier_ml_roundup",
                        "review_paths": review_paths,
                        "max_selected": 1,
                        "selection_rationale": (
                            "The selected paper is the stronger reviewed anchor; the other paper is less central "
                            "after comparing full review evidence."
                        ),
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-2605.23904",
                                "episode_role": "anchor",
                                "selection_rationale": "The review shows strong evidence and clear episode value.",
                                "research_score": 8.0,
                                "podcast_score": 8.5,
                            }
                        ],
                        "rejected_papers": [
                            {
                                "paper_id": "arxiv-2605.23905",
                                "rejection_rationale": "The review makes this one less central to the final episode.",
                            }
                        ],
                        "citations": review_paths,
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            validate_job_output(
                root,
                {
                    "kind": "episode_selection",
                    "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                    "title": "Daily frontier ML",
                    "episode_type": "frontier_ml_roundup",
                    "paper_ids": ["arxiv-2605.23904", "arxiv-2605.23905"],
                    "review_paths": review_paths,
                    "output_path": "episodes/2026-05-25/01_frontier_ml_roundup/episode_selection.json",
                    "max_selected": 1,
                },
            )

    def test_validate_job_output_rejects_episode_selection_without_every_reviewed_paper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_path = root / "episodes" / "2026-05-25" / "01_frontier_ml_roundup" / "episode_selection.json"
            output_path.parent.mkdir(parents=True)
            review_paths = ["data/reviews/arxiv-2605.23904.json", "data/reviews/arxiv-2605.23905.json"]
            output_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                        "title": "Daily frontier ML",
                        "episode_type": "frontier_ml_roundup",
                        "review_paths": review_paths,
                        "max_selected": 1,
                        "selection_rationale": (
                            "The selection rationale is long enough, but it forgets to make a decision for one "
                            "reviewed paper."
                        ),
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-2605.23904",
                                "episode_role": "anchor",
                                "selection_rationale": "The review shows strong evidence and clear episode value.",
                                "research_score": 8.0,
                                "podcast_score": 8.5,
                            }
                        ],
                        "rejected_papers": [],
                        "citations": review_paths,
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "select or reject every reviewed paper"):
                validate_job_output(
                    root,
                    {
                        "kind": "episode_selection",
                        "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                        "title": "Daily frontier ML",
                        "episode_type": "frontier_ml_roundup",
                        "paper_ids": ["arxiv-2605.23904", "arxiv-2605.23905"],
                        "review_paths": review_paths,
                        "output_path": "episodes/2026-05-25/01_frontier_ml_roundup/episode_selection.json",
                        "max_selected": 1,
                    },
                )

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_job_preserves_drifted_source_sidecars(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "source-dossiers.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
                "recommended_upload_sources": [],
                "citations": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
                "missing_inputs": [],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(args=["claude", "-p"], returncode=0, stdout=json.dumps({"result": output})),
            ]

            with patch(
                "paper_radio.agents.runner.validate_job_output",
                side_effect=GeneratedArtifactDriftError("manual drift"),
            ):
                with self.assertRaises(GeneratedArtifactDriftError):
                    run_job(manifest_path, "episode-2026-05-12-01-dossier", "claude", root=root)

            self.assertTrue((root / "episodes" / "2026-05-12" / "01_peft" / "script.json").exists())
            self.assertTrue(
                (root / "episodes" / "2026-05-12" / "01_peft" / "notebooklm_bundle" / "research_dossier.md").exists()
            )


if __name__ == "__main__":
    unittest.main()
