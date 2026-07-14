# Episode Selection History Boundary Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make episode paper selection depend only on current full reviews and enforce valid prior-episode lineage during source-dossier generation.

**Architecture:** Remove series history from the episode-selection prompt while retaining current review inputs and qualitative portfolio criteria. Keep full history in the source-dossier prompt, then validate `prior_episode_ids` against the recent-history records available to that job.

**Tech Stack:** Python 3.12, unittest, `uv`, Ruff, Pyright

---

### Task 1: Isolate Current-Batch Episode Selection

**Files:**
- Modify: `tests/test_agent_jobs.py`
- Modify: `paper_radio/prompts/episode_selection.py`

- [ ] **Step 1: Write the failing prompt-boundary test**

Add a test that writes one current review plus a prior angle whose lead and summary contain sentinels, builds an `episode_selection` prompt through `build_job_prompt`, and verifies that the review crosses the boundary while angle history does not.

```python
def test_episode_selection_prompt_uses_current_reviews_without_angle_history(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        review_path = root / "data/reviews/arxiv-2604.01694.json"
        review_path.parent.mkdir(parents=True)
        review_path.write_text(
            json.dumps({"paper_id": "arxiv-2604.01694", "one_line_claim": "Current review evidence sentinel"}),
            encoding="utf-8",
        )
        history_path = root / "data/series/episode_angles.jsonl"
        history_path.parent.mkdir(parents=True)
        history_path.write_text(
            json.dumps(
                {
                    "episode_id": "episode-2026-05-10-01",
                    "episode_path": "episodes/2026-05-10/01_prior",
                    "lead_angle": "Prior angle sentinel",
                    "brief_summary": "Prior summary sentinel",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        job = {
            "job_id": "episode-2026-05-12-01-selection",
            "kind": "episode_selection",
            "episode_id": "episode-2026-05-12-01",
            "title": "Current review portfolio",
            "episode_type": "frontier_ml_roundup",
            "paper_ids": ["arxiv-2604.01694"],
            "review_paths": ["data/reviews/arxiv-2604.01694.json"],
            "output_path": "episodes/2026-05-12/01_current/episode_selection.json",
            "max_selected": 1,
        }
        prompt = build_job_prompt(job, root=root)

    self.assertIn("Current review evidence sentinel", prompt)
    self.assertNotIn("Prior angle sentinel", prompt)
    self.assertNotIn("Prior summary sentinel", prompt)
```

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```bash
uv run python -m unittest tests.test_agent_jobs.AgentJobsTest.test_episode_selection_prompt_uses_current_reviews_without_angle_history -v
```

Expected: FAIL because `build_episode_selection_prompt` currently embeds `build_angle_history_context`.

- [ ] **Step 3: Remove history and encode current-distribution criteria**

Delete the `build_angle_history_context` import and history rendering from `paper_radio/prompts/episode_selection.py`. Replace the old history guidance with criteria requiring standalone value, marginal contribution within the current batch, a useful role, current-batch redundancy analysis, and a concrete review-grounded rejection reason. State that there is no inherited target count and that the final angle belongs to the dossier stage.

- [ ] **Step 4: Run the focused test and verify GREEN**

Run the command from Step 2. Expected: PASS.

### Task 2: Enforce Source-Dossier Episode Lineage

**Files:**
- Modify: `tests/test_notebooklm_handoff.py`
- Modify: `paper_radio/validation/outputs.py`
- Modify: `paper_radio/prompts/source_dossier.py`

- [ ] **Step 1: Add failing lineage validation tests**

Add this helper to write a prior angle row under `data/series/episode_angles.jsonl`, then cover the missing, unknown, and valid historical-ID classes.

```python
def write_prior_angle(root: Path, episode_id: str) -> None:
    path = root / "data/series/episode_angles.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "episode_id": episode_id,
                "episode_type": "paper_roundup",
                "episode_path": "episodes/2026-05-10/01_prior",
                "lead_angle": "Prior interface angle",
                "brief_summary": "Prior episode summary retained for dossier framing.",
                "secondary_angles": [],
                "angle_reuse_decision": "rotate",
                "prior_episode_ids": [],
                "what_to_vary_next_time": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )

def test_source_dossier_requires_prior_episode_id_when_history_exists(self):
    write_prior_angle(root, "episode-2026-05-10-01")
    with self.assertRaisesRegex(OutputValidationError, "prior_episode_ids must reference supplied history"):
        validate_source_dossier_record(job, output, root=root)

def test_source_dossier_rejects_unknown_prior_episode_id(self):
    write_prior_angle(root, "episode-2026-05-10-01")
    output["episode_angle"]["prior_episode_ids"] = ["episode-unknown"]
    with self.assertRaisesRegex(OutputValidationError, "unknown prior episode_ids"):
        validate_source_dossier_record(job, output, root=root)

def test_source_dossier_accepts_known_prior_episode_id(self):
    write_prior_angle(root, "episode-2026-05-10-01")
    output["episode_angle"]["prior_episode_ids"] = ["episode-2026-05-10-01"]
    validate_source_dossier_record(job, output, root=root)
```

Keep the existing no-history coverage with `prior_episode_ids == []` as the empty-history boundary.

- [ ] **Step 2: Run the lineage tests and verify RED**

Run:

```bash
uv run python -m unittest tests.test_notebooklm_handoff.NotebookLMHandoffTest -v
```

Expected: the new missing-history-reference and unknown-ID cases fail because validation currently checks only list shape.

- [ ] **Step 3: Implement structural lineage validation**

Import `load_recent_episode_angles` beside the existing angle helpers. In `validate_source_dossier_record`, derive supplied history IDs and enforce nonempty known references whenever history exists.

```python
history_ids = {
    str(row.get("episode_id", "")).strip()
    for row in load_recent_episode_angles(project_root, job)
    if str(row.get("episode_id", "")).strip()
}
prior_episode_ids = episode_angle.get("prior_episode_ids")
if isinstance(prior_episode_ids, list):
    cited_ids = {str(item).strip() for item in prior_episode_ids if str(item).strip()}
    if history_ids and not cited_ids:
        errors.append("source dossier output episode_angle prior_episode_ids must reference supplied history")
    unknown_ids = sorted(cited_ids - history_ids)
    if unknown_ids:
        errors.append(
            "source dossier output episode_angle has unknown prior episode_ids: "
            + ", ".join(unknown_ids)
        )
```

Update the source-dossier prompt so `[]` is reserved for an explicitly empty history and rotations cite the prior frame they rotate away from.

- [ ] **Step 4: Run the lineage tests and verify GREEN**

Run the command from Step 2. Expected: PASS.

### Task 3: Verify Contract Integration

**Files:**
- Modify: `docs/superpowers/plans/2026-07-14-episode-selection-history-boundary.md`

- [ ] **Step 1: Run focused prompt and lineage suites**

```bash
uv run python -m unittest tests.test_agent_jobs tests.test_notebooklm_handoff -v
```

Expected: all tests pass.

- [ ] **Step 2: Run repository quality gates**

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: Ruff exits cleanly, Pyright reports zero errors, and the complete unittest suite passes.

- [ ] **Step 3: Review the diff and preserve unrelated episode changes**

```bash
git diff --check
git status --short
git diff -- paper_radio/prompts/episode_selection.py paper_radio/prompts/source_dossier.py paper_radio/validation/outputs.py tests/test_agent_jobs.py tests/test_notebooklm_handoff.py
```

Confirm that generated episode and memory files already present in the worktree were not modified by this implementation.

- [ ] **Step 4: Commit only the contract implementation and plan**

```bash
git add docs/superpowers/plans/2026-07-14-episode-selection-history-boundary.md paper_radio/prompts/episode_selection.py paper_radio/prompts/source_dossier.py paper_radio/validation/outputs.py tests/test_agent_jobs.py tests/test_notebooklm_handoff.py
git commit -m "fix: isolate episode selection from angle history"
```
