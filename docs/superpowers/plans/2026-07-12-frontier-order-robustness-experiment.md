# Frontier Candidate-Order Robustness Experiment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and run a reproducible two-arm experiment that measures whether shuffling the frozen July 9 frontier candidate batch materially changes Paper Radio's shortlist, reviews, final episode, editorial angle, and agent usage.

**Architecture:** A pure input module owns candidate and context fingerprints; an orchestration module creates and runs isolated Git worktrees; an artifact module validates/indexes each completed arm; and a comparison module calculates deterministic metrics, validates human adjudication, classifies the result, and renders durable reports. A thin experiment CLI and repository script connect these units without changing the production `daily-run` or ordered episode runner.

**Tech Stack:** Python 3.12 standard library (`argparse`, `dataclasses`, `hashlib`, `json`, `pathlib`, `random`, `selectors`, `statistics`, `subprocess`), existing Paper Radio CLI/contracts, `unittest`, `uv`, Ruff, Pyright.

---

## File structure

- Create `paper_radio/experiments/__init__.py`: package boundary only.
- Create `paper_radio/experiments/order_inputs.py`: immutable experiment constants, candidate validation/fingerprints, seeded permutation, and editorial-context hashing.
- Create `paper_radio/experiments/order_harness.py`: experiment manifest, safe detached-worktree preparation, serial arm execution, streamed logs, and failure-state persistence.
- Create `paper_radio/experiments/order_artifacts.py`: strict arm artifact and usage validation plus `artifact-index.json` generation.
- Create `paper_radio/experiments/order_comparison.py`: shortlist/review/episode/editorial/usage metrics, adjudication, classification, and deterministic JSON/Markdown rendering.
- Create `paper_radio/experiments/order_cli.py`: argument parsing and orchestration only.
- Create `scripts/run_order_robustness_experiment`: repository entry point through `uv`.
- Create `tests/test_order_inputs.py`: candidate, hashing, and context equivalence classes.
- Create `tests/test_order_harness.py`: worktree/preflight/execution/failure state tests.
- Create `tests/test_order_artifacts.py`: complete, missing, stale, and invalid arm artifact tests.
- Create `tests/test_order_comparison.py`: metrics, thresholds, adjudication, and idempotent rendering tests.
- Create `tests/test_order_cli.py`: fake two-arm end-to-end smoke and argument/path tests.
- Modify `README.md`: concise experiment invocation, artifact location, and non-production warning.

The weekend weekly missed-paper review is not part of this plan.

### Task 1: Freeze candidate identity and deterministic ordering

**Files:**
- Create: `paper_radio/experiments/__init__.py`
- Create: `paper_radio/experiments/order_inputs.py`
- Create: `tests/test_order_inputs.py`

- [ ] **Step 1: Write failing candidate fingerprint tests**

Create `tests/test_order_inputs.py` with temporary JSON fixtures that exercise:

```python
class OrderInputsTest(unittest.TestCase):
    def test_control_is_byte_exact_and_seeded_treatment_preserves_membership(self) -> None:
        source_rows = [
            {"paper_id": "paper-c", "title": "C"},
            {"paper_id": "paper-a", "title": "A"},
            {"paper_id": "paper-b", "title": "B"},
        ]
        source = self._write_source(source_rows)
        control = self.root / "control.json"
        treatment = self.root / "treatment.json"

        result = prepare_candidate_arms(source, control, treatment, seed=20260712)

        self.assertEqual(control.read_bytes(), source.read_bytes())
        self.assertEqual(result.control.canonical_hash, result.treatment.canonical_hash)
        self.assertNotEqual(result.control.ordered_id_hash, result.treatment.ordered_id_hash)
        self.assertEqual(
            sorted(row["paper_id"] for row in read_json(treatment)),
            ["paper-a", "paper-b", "paper-c"],
        )

    def test_duplicate_or_missing_paper_ids_fail_without_writing_destinations(self) -> None:
        for rows in (
            [{"paper_id": "paper-a"}, {"paper_id": "paper-a"}],
            [{"paper_id": "paper-a"}, {"title": "missing"}],
            [{"paper_id": "paper-a"}, "not-an-object"],
        ):
            with self.subTest(rows=rows):
                source = self._write_source(rows)
                with self.assertRaises(ValueError):
                    prepare_candidate_arms(
                        source,
                        self.root / "control.json",
                        self.root / "treatment.json",
                        seed=20260712,
                    )
                self.assertFalse((self.root / "control.json").exists())
                self.assertFalse((self.root / "treatment.json").exists())
```

Add boundary tests for an empty list, one record, a non-list root, an unexpected source SHA, and canonical hash mutation. Add a context-tree test where a changed byte, added file, removed file, and symlink each produce either a different hash or a validation error.

- [ ] **Step 2: Run the tests and verify red**

Run:

```bash
uv run python -m unittest tests.test_order_inputs -v
```

Expected: import failure because `paper_radio.experiments.order_inputs` does not exist.

- [ ] **Step 3: Implement immutable input contracts**

Create `paper_radio/experiments/order_inputs.py` with these public types and functions:

```python
EXPECTED_SOURCE_SHA256 = "4c1ae385862806a1142c612bf5627e63914de93ed42e8fd9a7bea608b5b51771"
EXPECTED_CANONICAL_SHA256 = "0f20edf1e868e6a239f3ed8f48226ca449a8f192adf8a36c21890a547e703182"
EXPECTED_CANDIDATE_COUNT = 201
SHUFFLE_SEED = 20260712
EXPECTED_PYTHON_VERSION = (3, 12, 12)
CONTEXT_PATHS = (
    Path("episodes"),
    Path("data/series/episode_angles.jsonl"),
    Path("data/memory"),
)

@dataclass(frozen=True)
class CandidateFingerprint:
    count: int
    source_sha256: str
    canonical_hash: str
    ordered_id_hash: str
    first_paper_ids: tuple[str, ...]

@dataclass(frozen=True)
class CandidateArmFingerprints:
    control: CandidateFingerprint
    treatment: CandidateFingerprint
```

Implement the exact public functions `sha256_file(path: Path) -> str`,
`load_candidate_records(path: Path) -> list[dict[str, object]]`,
`candidate_fingerprint(path: Path) -> CandidateFingerprint`,
`validate_frozen_source(path: Path) -> CandidateFingerprint`,
`prepare_candidate_arms(source: Path, control_path: Path, treatment_path: Path,
*, seed: int = SHUFFLE_SEED) -> CandidateArmFingerprints`, and
`hash_context_tree(root: Path, paths: tuple[Path, ...] = CONTEXT_PATHS) -> str`.

Implementation requirements:

- canonical bytes are `json.dumps(sorted(records, key=paper_id), ensure_ascii=False, separators=(",", ":")) + "\n"`;
- ordered-ID bytes use the same compact JSON-plus-newline rule;
- reject booleans, empty/non-string IDs, duplicates, non-object records, and non-list roots;
- write the control with `shutil.copyfile` only after all source validation passes;
- write the treatment atomically after `random.Random(seed).shuffle(records)`;
- verify the treatment's canonical hash equals the control and its ordered hash differs when count exceeds one;
- reject symlinks while hashing editorial context; and
- include relative file names and file hashes in the context digest so path changes are observable.

- [ ] **Step 4: Verify the real frozen fixture**

Add a test guarded by existence of the local ignored fixture:

```python
fixture = PROJECT_ROOT / "data/candidates/2026-07-10/arxiv.json"
if fixture.exists():
    fingerprint = validate_frozen_source(fixture)
    self.assertEqual(fingerprint.count, 201)
    self.assertEqual(fingerprint.source_sha256, EXPECTED_SOURCE_SHA256)
    self.assertEqual(fingerprint.canonical_hash, EXPECTED_CANONICAL_SHA256)
```

Also assert that the first ten treatment IDs for CPython 3.12.12 are:

```python
[
    "arxiv-2607.08243",
    "arxiv-2607.08368",
    "arxiv-2607.08711",
    "arxiv-2607.08009",
    "arxiv-2607.08162",
    "arxiv-2607.08319",
    "arxiv-2607.08540",
    "arxiv-2607.08541",
    "arxiv-2607.08746",
    "arxiv-2607.08590",
]
```

- [ ] **Step 5: Run focused and static checks**

Run:

```bash
uv run python -m unittest tests.test_order_inputs -v
uv run ruff check paper_radio/experiments/order_inputs.py tests/test_order_inputs.py
uv run pyright
```

Expected: all focused tests pass, Ruff clean, Pyright zero errors.

- [ ] **Step 6: Commit input freezing**

```bash
git add paper_radio/experiments/__init__.py paper_radio/experiments/order_inputs.py tests/test_order_inputs.py
git commit -m "Add reproducible order experiment inputs"
```

### Task 2: Prepare clean detached experiment arms

**Files:**
- Create: `paper_radio/experiments/order_harness.py`
- Create: `tests/test_order_harness.py`

- [ ] **Step 1: Write failing worktree and preflight tests**

Use temporary repositories and an injected command runner whose durable side effects emulate `git worktree add`, `git restore`, and `uv sync`. Assert final files rather than mock invocation counts.

Required behaviors:

```python
class OrderHarnessPreparationTest(unittest.TestCase):
    def test_both_arms_restore_identical_pre_episode_context(self) -> None:
        config = self._config()
        prepared = prepare_experiment_arms(config, run_command=self._fake_git_and_uv)

        self.assertEqual(prepared.control.context_hash, prepared.treatment.context_hash)
        self.assertTrue((prepared.control.root / "episodes/2026-07-09/01_frontier_ml_roundup").is_dir())
        self.assertFalse((prepared.control.root / "episodes/2026-07-10/01_frontier_ml_roundup").exists())
        self.assertEqual(
            prepared.control.candidate.canonical_hash,
            prepared.treatment.candidate.canonical_hash,
        )

    def test_existing_arm_or_generated_output_fails_before_candidate_copy(self) -> None:
        for relative_path in PREEXISTING_OUTPUT_PATHS:
            with self.subTest(relative_path=relative_path):
                config = self._config_with_existing(relative_path)
                with self.assertRaises(ExperimentPreflightError):
                    prepare_experiment_arms(config, run_command=self._fake_git_and_uv)
                self.assertFalse(config.control_candidate_path.exists())
```

Cover paths outside the repository `.worktrees` directory, output roots outside `logs/experiments`, wrong CPython version, missing July 9 context, retained July 10 episode, unequal context hashes, worktree command failure, and a second preparation attempt.

- [ ] **Step 2: Verify red**

Run:

```bash
uv run python -m unittest tests.test_order_harness.OrderHarnessPreparationTest -v
```

Expected: import failure because `order_harness.py` is absent.

- [ ] **Step 3: Implement configuration and durable state**

Define these public contracts in `order_harness.py`:

```python
PRE_EPISODE_CONTEXT_COMMIT = "e950fe35a79b53ba90bab8c26e9fe17f3fe90b77"
EXPERIMENT_ID = "2026-07-12-frontier-order-robustness"
RUN_DATE = "2026-07-10"
EPISODE_PATH = Path("episodes/2026-07-10/01_frontier_ml_roundup")
PREEXISTING_OUTPUT_PATHS = (
    Path("agent_jobs/manifests"),
    Path("agent_jobs/schemas"),
    Path("data/papers"),
    Path("data/reviews"),
    Path("data/triage/shortlists/2026-07-10/arxiv.json"),
    Path("logs/agent-runs"),
    EPISODE_PATH,
)

@dataclass(frozen=True)
class ExperimentConfig:
    repository_root: Path
    harness_root: Path
    harness_commit: str
    historical_root: Path
    candidate_source: Path
    experiment_id: str = EXPERIMENT_ID
    context_commit: str = PRE_EPISODE_CONTEXT_COMMIT
    seed: int = SHUFFLE_SEED

    @property
    def experiment_root(self) -> Path:
        return self.harness_root / "logs" / "experiments" / self.experiment_id

    @property
    def control_root(self) -> Path:
        return self.repository_root / ".worktrees" / f"{self.experiment_id}-control"

    @property
    def treatment_root(self) -> Path:
        return self.repository_root / ".worktrees" / f"{self.experiment_id}-shuffled-{self.seed}"

    @property
    def control_candidate_path(self) -> Path:
        return self.control_root / "data" / "candidates" / RUN_DATE / "arxiv.json"

    @property
    def treatment_candidate_path(self) -> Path:
        return self.treatment_root / "data" / "candidates" / RUN_DATE / "arxiv.json"

@dataclass(frozen=True)
class PreparedArm:
    name: str
    root: Path
    candidate_path: Path
    candidate: CandidateFingerprint
    context_hash: str

@dataclass(frozen=True)
class PreparedExperiment:
    config: ExperimentConfig
    experiment_root: Path
    control: PreparedArm
    treatment: PreparedArm
```

Define `ExperimentPreflightError` as a direct `RuntimeError` subclass and use
it for every pre-model-call contract violation.

Create `_write_json_atomic(path, payload)` using a same-directory temporary file, `flush`, `os.fsync`, and `Path.replace`. Initialize `experiment.json` before creating arms, update it after every preparation transition, and leave `status: preparation_failed` plus the error text if any command fails.

Define `CommandRunner` as a callable protocol accepting `command: list[str]`
and keyword-only `cwd: Path`, returning
`subprocess.CompletedProcess[str]`. The default runner uses `check=True`, text
mode, and captured output for short Git/setup commands.

- [ ] **Step 4: Implement safe worktree preparation**

`prepare_experiment_arms` must:

1. require both arm paths under `<repository-root>/.worktrees/`;
2. require the experiment output under `<harness-root>/logs/experiments/`;
3. refuse existing arm paths or registered worktrees;
4. run `git worktree add --detach <arm-path> <harness-commit>`;
5. run `git restore --source=<context-commit> --staged --worktree -- episodes data/memory data/series/episode_angles.jsonl` inside each arm;
6. confirm July 9 exists and July 10/11 target episodes do not;
7. confirm all `PREEXISTING_OUTPUT_PATHS` are absent;
8. run `uv sync --extra dev` in each arm;
9. require CPython 3.12.12 through `uv run python --version`;
10. copy control/treatment candidates only after all earlier checks pass; and
11. require equal context and canonical-candidate hashes.

Record the exact command arrays and return statuses in `experiment.json`, but never environment variables, auth paths, or prompt content.
The harness never removes an arm worktree automatically. Success and failure
both preserve it until the operator explicitly performs cleanup after the
comparison is complete.

- [ ] **Step 5: Run focused tests and a temporary real-Git smoke**

Run:

```bash
uv run python -m unittest tests.test_order_harness.OrderHarnessPreparationTest -v
uv run ruff check paper_radio/experiments/order_harness.py tests/test_order_harness.py
uv run pyright
```

Then add a test that initializes a temporary Git repository with the three context paths, creates a real detached worktree through the injected default runner, restores an older context commit, verifies hashes, and removes the temporary worktree in test cleanup.

- [ ] **Step 6: Commit arm preparation**

```bash
git add paper_radio/experiments/order_harness.py tests/test_order_harness.py
git commit -m "Prepare isolated order experiment arms"
```

### Task 3: Execute arms serially with durable accounting state

**Files:**
- Modify: `paper_radio/experiments/order_harness.py`
- Modify: `tests/test_order_harness.py`

- [ ] **Step 1: Write failing execution-state tests**

Add tests with an injected process runner that writes realistic CLI JSON and usage files. Cover:

- control completes before treatment starts;
- treatment never starts when control returns nonzero;
- stdout/stderr are durable on success and failure;
- the stderr usage locator is forwarded and retained;
- partial `experiment.json` survives a raised exception;
- a second clean run is refused rather than silently resumed; and
- the production command has exactly one uncapped `daily-run`, `--skip-enrichment`, and no `--fresh` or `--max-candidates-per-query`.

Assert the recorded command and state in `experiment.json`, not that a fake function was called.

```python
def test_control_failure_is_durable_and_prevents_treatment(self) -> None:
    prepared = self._prepared_experiment()
    result = run_prepared_experiment(prepared, run_process=self._control_failure)

    state = read_json(prepared.experiment_root / "experiment.json")
    self.assertEqual(result.status, "control_failed")
    self.assertEqual(state["arms"]["control"]["returncode"], 9)
    self.assertEqual(state["arms"]["treatment"]["status"], "not_started")
    self.assertTrue((prepared.experiment_root / "control/stderr.log").exists())
```

- [ ] **Step 2: Verify red**

Run:

```bash
uv run python -m unittest tests.test_order_harness.OrderHarnessExecutionTest -v
```

Expected: failures because arm execution contracts are absent.

- [ ] **Step 3: Implement streamed subprocess execution**

Add:

```python
@dataclass(frozen=True)
class ArmExecutionResult:
    name: str
    status: str
    returncode: int
    stdout_path: Path
    stderr_path: Path
    cli_result: dict[str, object] | None

@dataclass(frozen=True)
class ExperimentExecutionResult:
    status: str
    control: ArmExecutionResult
    treatment: ArmExecutionResult | None
```

Implement the exact public functions `daily_run_command(arm: PreparedArm) ->
list[str]`, `run_streamed_process(command: list[str], *, cwd: Path,
stdout_path: Path, stderr_path: Path) -> int`, and
`run_prepared_experiment(prepared: PreparedExperiment, *, run_process:
ProcessRunner = run_streamed_process) -> ExperimentExecutionResult`.

Use `subprocess.Popen` with stdout/stderr pipes and `selectors.DefaultSelector` to tee lines to the terminal and log files without deadlock. Never print the child command because future commands may gain sensitive arguments. Parse stdout as one JSON object after return code zero; reject missing/non-object `agent_usage`.

Define `ProcessRunner` as a callable protocol with the same exact parameters as
`run_streamed_process`. This keeps fake process execution injectable without
making artifact tests depend on subprocess mocks.

The command must be:

```python
[
    "uv", "run", "python", "-m", "paper_radio.cli", "daily-run",
    "--run-date", "2026-07-10",
    "--preset", "frontier",
    "--candidate-path", "data/candidates/2026-07-10/arxiv.json",
    "--episode-slug", "01_frontier_ml_roundup",
    "--title", "Frontier ML roundup for 2026-07-10",
    "--episode-type", "frontier_ml_roundup",
    "--agent", "codex",
    "--skip-enrichment",
]
```

Update `experiment.json` atomically at `running`, `control_completed`, `control_failed`, `treatment_completed`, `treatment_failed`, and `completed` transitions.

- [ ] **Step 4: Verify execution tests and integration regressions**

Run:

```bash
uv run python -m unittest tests.test_order_harness tests.test_cli tests.test_daily_run tests.test_episode_runner -v
uv run ruff check paper_radio/experiments/order_harness.py tests/test_order_harness.py
uv run pyright
```

Expected: all pass with existing core runner return types unchanged.

- [ ] **Step 5: Commit execution state machine**

```bash
git add paper_radio/experiments/order_harness.py tests/test_order_harness.py
git commit -m "Run order experiment arms serially"
```

### Task 4: Validate and index complete arm artifacts

**Files:**
- Create: `paper_radio/experiments/order_artifacts.py`
- Create: `tests/test_order_artifacts.py`

- [ ] **Step 1: Write failing complete/missing/stale artifact tests**

Build one realistic temporary arm fixture with shortlist, ten review/source records, episode selection, manifest, angle, dossier, research ideas, memory outputs, usage JSONL, summary, and raw event logs.

Test these filesystem states explicitly:

- complete output indexes successfully;
- missing required output fails;
- second indexing with unchanged bytes is identical;
- changed review or source bytes refresh the hash;
- PDF/fulltext mismatch between shared arm fixtures is labeled later, not hidden;
- failed/reused/missing usage invalidates the arm;
- `model != gpt-5.6-sol` invalidates the arm;
- missing raw event log invalidates the arm; and
- output symlinks or paths escaping the arm fail closed.

```python
def test_complete_arm_index_is_deterministic_and_usage_valid(self) -> None:
    arm = self._complete_arm()
    first = build_artifact_index("control", arm, cli_result=self._cli_result())
    second = build_artifact_index("control", arm, cli_result=self._cli_result())

    self.assertEqual(first.to_dict(), second.to_dict())
    self.assertTrue(first.valid)
    self.assertEqual(len(first.shortlist_paper_ids), 10)
    self.assertEqual(first.usage["reused_call_count"], 0)
    self.assertEqual(first.usage["missing_usage_call_count"], 0)
```

- [ ] **Step 2: Verify red**

Run:

```bash
uv run python -m unittest tests.test_order_artifacts -v
```

Expected: import failure because `order_artifacts.py` does not exist.

- [ ] **Step 3: Implement the strict artifact index**

Create:

```python
@dataclass(frozen=True)
class ArmArtifactIndex:
    arm_name: str
    arm_root: str
    valid: bool
    invalid_reasons: tuple[str, ...]
    shortlist_paper_ids: tuple[str, ...]
    reviewed_paper_ids: tuple[str, ...]
    episode_paper_ids: tuple[str, ...]
    file_hashes: dict[str, str]
    source_hashes: dict[str, dict[str, str]]
    review_paths: dict[str, str]
    usage: dict[str, object]
```

Give `ArmArtifactIndex` a `to_dict(self) -> dict[str, object]` method that
serializes tuples as JSON lists and dictionaries in sorted-key order. Implement
`build_artifact_index(arm_name: str, arm_root: Path, *, cli_result:
dict[str, object]) -> ArmArtifactIndex` and `write_artifact_index(path: Path,
index: ArmArtifactIndex) -> None`. `order_artifacts.py` must not import
`order_harness.py`; this one-way dependency lets the harness import artifact
validation without a cycle.

Read shortlist IDs from `data/triage/shortlists/2026-07-10/arxiv.json`, reviewed IDs from durable review files, and final IDs from the episode manifest. Require these episode artifacts:

```python
(
    "episode_selection.json",
    "manifest.json",
    "memory_card_selection.json",
    "script.json",
    "episode_angle.json",
    "notebooklm_bundle/research_dossier.md",
    "notebooklm_bundle/HANDOFF.md",
    "research_ideas.json",
    "research_ideas.md",
    "memory_note.md",
    "memory_update.json",
)
```

Resolve usage paths relative to the arm root, load every `usage.jsonl` row, and require executed/captured Codex rows with `gpt-5.6-sol`, return code zero, and existing raw stdout/stderr paths. Preserve raw token maps; do not recompute `total_tokens` or add cached input to another counter.

- [ ] **Step 4: Integrate indexing after each arm**

Modify `run_prepared_experiment` so a zero-return arm is not marked complete until its index is written and valid. An invalid control prevents treatment. An invalid treatment ends with `treatment_invalid`. Persist the index path and invalid reasons in `experiment.json`.

- [ ] **Step 5: Run focused and regression tests**

```bash
uv run python -m unittest tests.test_order_artifacts tests.test_order_harness -v
uv run ruff check paper_radio/experiments/order_artifacts.py tests/test_order_artifacts.py
uv run pyright
```

- [ ] **Step 6: Commit indexing**

```bash
git add paper_radio/experiments/order_artifacts.py paper_radio/experiments/order_harness.py tests/test_order_artifacts.py tests/test_order_harness.py
git commit -m "Validate order experiment artifacts"
```

### Task 5: Compare arms and classify only after adjudication

**Files:**
- Create: `paper_radio/experiments/order_comparison.py`
- Create: `tests/test_order_comparison.py`

- [ ] **Step 1: Write failing metric and threshold tests**

Use tiny artifact fixtures with explicit IDs and scores. Cover:

- set equality, intersection, union, Jaccard, and position deltas;
- score medians at exactly 0.5 and immediately above 0.5;
- overlap boundaries 8/10 versus 7/10 and 6/7 versus 5/7;
- exact recovery precedence;
- invalid precedence over every other state;
- control-history instability producing inconclusive;
- pending human review before adjudication;
- strict adjudication missing/extra/type errors;
- one human major reversal producing material sensitivity;
- source-confounded shared review exclusion from grade medians;
- token maps copied without cached-token double counting; and
- deterministic JSON/Markdown bytes on a second render.

```python
def test_thresholds_are_exhaustive_after_human_review(self) -> None:
    stable = self._comparison(shortlist_overlap=8, episode_overlap=6, median_delta=0.5)
    sensitive = self._comparison(shortlist_overlap=8, episode_overlap=6, median_delta=0.51)
    adjudication = self._adjudication()

    self.assertEqual(classify_experiment(stable, adjudication), "operationally_stable")
    self.assertEqual(classify_experiment(sensitive, adjudication), "materially_order_sensitive")

def test_missing_adjudication_withholds_final_claim(self) -> None:
    comparison = self._comparison(shortlist_overlap=10, episode_overlap=7, median_delta=0.0)
    self.assertEqual(classify_experiment(comparison, None), "pending_human_review")
```

- [ ] **Step 2: Verify red**

Run:

```bash
uv run python -m unittest tests.test_order_comparison -v
```

Expected: import failure because `order_comparison.py` is absent.

- [ ] **Step 3: Implement pure comparison functions**

Expose:

```python
@dataclass(frozen=True)
class HumanAdjudication:
    control_vs_historical_major_reversal_paper_ids: tuple[str, ...]
    control_vs_shuffled_major_reversal_paper_ids: tuple[str, ...]
    control_vs_historical_same_dossier_argument: bool
    control_vs_shuffled_same_dossier_argument: bool
    notes: str

@dataclass(frozen=True)
class HistoricalReference:
    shortlist_paper_ids: tuple[str, ...]
    episode_paper_ids: tuple[str, ...]
    review_paths: dict[str, str]
    episode_angle_path: str
    dossier_path: str
```

Implement the exact public functions:

- `set_metrics(left: list[str], right: list[str]) -> dict[str, object]`;
- `position_metrics(left: list[str], right: list[str]) -> list[dict[str, object]]`;
- `compare_reviews(left_root: Path, left_index: ArmArtifactIndex, right_root:
  Path, right_index: ArmArtifactIndex) -> dict[str, object]`;
- `load_historical_reference(root: Path) -> HistoricalReference`;
- `build_comparison(control_root: Path, control_index: ArmArtifactIndex,
  treatment_root: Path, treatment_index: ArmArtifactIndex, historical_root:
  Path) -> dict[str, object]`;
- `load_adjudication(path: Path) -> HumanAdjudication`;
- `classify_experiment(comparison: dict[str, object], adjudication:
  HumanAdjudication | None) -> str`;
- `render_comparison_markdown(comparison: dict[str, object], adjudication:
  HumanAdjudication | None) -> str`; and
- `write_comparison_outputs(output_dir: Path, comparison: dict[str, object],
  adjudication: HumanAdjudication | None) -> tuple[Path, Path]`.

Normalize prose by collapsing whitespace only. Preserve exact text beside normalized equality flags. List set additions/removals in sorted paper-ID order. Exclude shared reviews with mismatched PDF/fulltext hashes from score medians and mark them `source_confounded`.

`load_historical_reference` reads only the approved historical shortlist,
reviews, episode manifest, episode angle, and dossier paths. Missing historical
review files are reported and excluded from score medians; missing shortlist,
manifest, angle, or dossier is a comparison error.

`build_comparison` must include all approved metric groups:

- shortlist set metrics and per-shared-paper position deltas;
- review score deltas, exact/normalized prose equality, list additions and
  removals, paired verdicts, and source-confounding flags;
- final episode set metrics, role agreement, and transition additions/drops;
- lead-angle, supporting-paper, reuse-decision, prior-episode, secondary-angle,
  dossier-section hash/length, summary, rationale, and variation comparisons;
  and
- raw usage totals/by-stage, elapsed totals/by-stage, counts, and job models for
  both new arms.

The comparison layer copies token maps exactly. It never computes a synthetic
total and never adds `cached_input_tokens` into `input_tokens` or
`total_tokens`.

Apply precedence exactly:

```python
if not control_index.valid or not treatment_index.valid:
    return "invalid"
if adjudication is None:
    return "pending_human_review"
if control_vs_history_fails_stability_thresholds(comparison, adjudication):
    return "inconclusive"
if shortlist_exact and episode_exact:
    return "exact_recovery"
if all_operational_stability_thresholds_pass(comparison, adjudication):
    return "operationally_stable"
return "materially_order_sensitive"
```

- [ ] **Step 4: Implement strict adjudication and safe reporting**

Reject missing/extra fields, non-list IDs, duplicate/unknown paper IDs, non-boolean dossier judgments, and notes shorter than 20 non-whitespace characters. The Markdown report may contain review verdicts and comparison excerpts but must never contain candidate abstracts, PDF text, prompt text, raw event JSONL, or complete review JSON objects.

- [ ] **Step 5: Run focused checks**

```bash
uv run python -m unittest tests.test_order_comparison -v
uv run ruff check paper_radio/experiments/order_comparison.py tests/test_order_comparison.py
uv run pyright
```

- [ ] **Step 6: Commit comparison logic**

```bash
git add paper_radio/experiments/order_comparison.py tests/test_order_comparison.py
git commit -m "Compare order experiment outcomes"
```

### Task 6: Add the repeatable CLI, repository script, and fake smoke

**Files:**
- Create: `paper_radio/experiments/order_cli.py`
- Create: `scripts/run_order_robustness_experiment`
- Create: `tests/test_order_cli.py`
- Modify: `README.md`

- [ ] **Step 1: Write failing CLI and smoke tests**

Test parser requirements, path containment, default experiment ID/seed/context commit, refusal to overwrite an existing experiment, and fake end-to-end output.

The fake smoke must inject arm preparation/execution artifacts and assert:

```python
self.assertEqual(result["status"], "pending_human_review")
self.assertTrue((report_dir / "comparison.json").exists())
self.assertTrue((report_dir / "comparison.md").exists())
self.assertEqual(first_bytes, second_bytes)
self.assertNotIn("abstract", (report_dir / "comparison.md").read_text())
```

Add a second invocation with valid `adjudication.json` and assert final classification plus unchanged arm artifacts.

- [ ] **Step 2: Verify red**

```bash
uv run python -m unittest tests.test_order_cli -v
```

Expected: import failure because `order_cli.py` is absent.

- [ ] **Step 3: Implement CLI orchestration**

`order_cli.py` accepts:

```text
--candidate-source PATH       required absolute path
--historical-root PATH        required absolute path
--repository-root PATH        defaults from git common directory
--experiment-id TEXT          defaults to approved experiment ID
--seed INTEGER                defaults to 20260712
--context-commit SHA          defaults to e950fe35a79b53ba90bab8c26e9fe17f3fe90b77
--adjudication PATH           optional; rerenders without rerunning arms
--render-only                 forbids arm creation/execution
```

The normal path prepares arms, runs control then treatment, indexes artifacts, writes a pending-human-review comparison, and prints a compact JSON object containing experiment root, arm paths, usage-summary paths, comparison paths, and status. `--render-only --adjudication` loads existing indexes and writes the final classification without model calls.

Write canonical comparison outputs beneath the ignored experiment root first,
then copy the exact bytes to
`reports/experiments/2026-07-12-frontier-order-robustness/`. Both normal and
render-only paths update the two locations together; a copy failure leaves the
ignored canonical output intact and returns nonzero.

- [ ] **Step 4: Add the repository entry point**

Create executable `scripts/run_order_robustness_experiment`:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
exec uv run python -m paper_radio.experiments.order_cli "$@"
```

Add a README section linking the design and documenting the exact live command, the no-audio boundary, pending human review, and local ignored worktree/log locations.

- [ ] **Step 5: Run CLI/tooling tests and fake smoke**

```bash
uv run python -m unittest tests.test_order_cli tests.test_tooling_config -v
uv run ruff check paper_radio/experiments tests/test_order_cli.py
uv run pyright
```

Expected: fake smoke completes both arms deterministically without live Codex calls.

- [ ] **Step 6: Commit the runnable harness**

```bash
git add paper_radio/experiments/order_cli.py scripts/run_order_robustness_experiment tests/test_order_cli.py README.md
git commit -m "Add order robustness experiment runner"
```

### Task 7: Final implementation verification and independent review

**Files:**
- Verify all implementation files

- [ ] **Step 1: Inspect artifact boundaries**

```bash
git diff --check main...HEAD
git status --short --untracked-files=all
git ls-files | rg 'data/(candidates|papers|reviews|triage)|script.json|logs/agent-runs'
```

Expected: no generated experiment or production artifacts are tracked.

- [ ] **Step 2: Run the complete quality gate**

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: zero Ruff/Pyright errors and all tests pass.

- [ ] **Step 3: Run the fake end-to-end smoke twice**

Run the named fake smoke test twice and compare report bytes. Expected: identical `comparison.json` and `comparison.md`; no live agent calls.

- [ ] **Step 4: Request independent code review**

Review `main...HEAD` for unsafe worktree deletion, path escape, accidental candidate caps, enrichment drift, context contamination, arm parallelism, resume leakage, token double counting, prompt/fulltext leakage, and final claims before adjudication.

- [ ] **Step 5: Fix review findings and rerun the full gate**

Use TDD for every fix, then rerun Ruff, Pyright, and the full unittest suite.

### Task 8: Run and adjudicate the live experiment

**Files:**
- Create locally/ignored: `logs/experiments/2026-07-12-frontier-order-robustness/**`
- Create locally/ignored: detached control and shuffled worktrees
- Create after inspection: `reports/experiments/2026-07-12-frontier-order-robustness/comparison.json`
- Create after inspection: `reports/experiments/2026-07-12-frontier-order-robustness/comparison.md`

- [ ] **Step 1: Reconfirm frozen source and auth preconditions**

Verify the 201-row source, exact source hash, canonical hash, readable local Codex `auth.json`, clean harness branch, and absent live arm paths. Do not delete or overwrite an old experiment; choose a new experiment ID only after documenting why.

- [ ] **Step 2: Start the live serial run**

From the experiment-harness worktree run:

```bash
scripts/run_order_robustness_experiment \
  --candidate-source /Users/andreinemilentsau/Projects/paper-radio/data/candidates/2026-07-10/arxiv.json \
  --historical-root /Users/andreinemilentsau/Projects/paper-radio
```

Monitor the control's stderr locator and `summary.json`. Do not start or force the treatment manually. The harness starts treatment only after control process, artifact, usage, and isolation validation pass.

- [ ] **Step 3: Inspect completed arm validity before interpretation**

Confirm zero failed/reused/missing calls, all models `gpt-5.6-sol`, raw logs present, equal context/canonical hashes, different ordered hashes, and matching PDF/fulltext hashes for shared reviews. If invalid, stop; preserve artifacts and diagnose without claiming stability.

- [ ] **Step 4: Perform human adjudication**

Read the paired shared-paper verdicts and dossier summaries in pending `comparison.md`. Write strict `adjudication.json` with both reversal-paper lists, both same-argument booleans, and concise evidence-based notes. Do not read raw papers again unless the comparison exposes a source or factual conflict requiring diagnosis.

- [ ] **Step 5: Render the final comparison without rerunning arms**

```bash
scripts/run_order_robustness_experiment \
  --historical-root /Users/andreinemilentsau/Projects/paper-radio \
  --candidate-source /Users/andreinemilentsau/Projects/paper-radio/data/candidates/2026-07-10/arxiv.json \
  --render-only \
  --adjudication logs/experiments/2026-07-12-frontier-order-robustness/adjudication.json
```

Expected: final `comparison.json` and `comparison.md` with one exhaustive classification and no model calls.

- [ ] **Step 6: Review and commit only the shareable result**

Inspect the report for prohibited full text, raw review objects, prompts, auth paths, and raw event logs. Stage only the two comparison summaries if they are safe and useful. Leave candidates, PDFs, full text, reviews, manifests, `script.json`, arm worktrees, and logs ignored.

- [ ] **Step 7: Re-run the quality gate and hand off results**

Run Ruff, Pyright, and all tests after any report commit. Report shortlist/final overlap, grade deltas, human reversals, dossier judgment, classification, call counts, per-stage tokens, cached tokens, elapsed time, invalidity caveats, and the path to the durable comparison.
