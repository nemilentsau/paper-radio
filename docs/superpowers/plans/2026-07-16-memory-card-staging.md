# Memory Card Staging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every current durable memory card visible to the next production episode without requiring `git add` or a commit.

**Architecture:** Add one shared enumerator for the controlled memory-card layout. `daily-run` will explicitly copy those paths into the publication transaction before staged episode planning, while the existing tracked-only default seed continues to exclude unrelated local files.

**Tech Stack:** Python 3.12, pathlib, unittest, uv, Ruff, Pyright.

---

### Task 1: Prove the production visibility failure

**Files:**
- Test: `tests/test_daily_run.py`

- [ ] **Step 1: Add a failing high-level regression**

Create a valid untracked card at `data/memory/cards/red-flag/from-prior-episode.md` and an unrelated untracked
file at `data/memory/private-notes.md`. Run the transactional daily fixture and inspect the staged
`memory_card_selection` manifest. Assert that `candidate_card_paths` contains the prior-episode card and that
the private note does not exist in staging.

- [ ] **Step 2: Run the focused test and verify RED**

Run: `uv run python -m unittest tests.test_daily_run.DailyRunTest.test_next_episode_stages_untracked_published_memory_card -v`

Expected: FAIL because the current transaction copies only paths returned by `git ls-files`.

### Task 2: Explicitly stage the current memory-card collection

**Files:**
- Modify: `paper_radio/memory/cards.py`
- Modify: `paper_radio/episodes/planning.py`
- Modify: `paper_radio/episodes/daily.py`
- Test: `tests/test_daily_run.py`

- [ ] **Step 1: Add the shared card-path enumerator**

Add `memory_card_paths(root: Path) -> list[Path]` in `paper_radio.memory.cards`. It returns sorted
project-relative paths matching `data/memory/cards/*/*.md`, or an empty list when the directory is absent.

- [ ] **Step 2: Use the shared enumerator in episode planning**

Replace the private glob in `_candidate_card_paths` with `memory_card_paths(root)` and serialize the returned
paths with `.as_posix()`.

- [ ] **Step 3: Copy cards into publication staging before selection**

In `run_daily`, immediately after constructing `EpisodePublicationTransaction`, call
`transaction.copy_inputs(memory_card_paths(root))`. This occurs before `_ensure_episode_selection` and
`_assemble_staged_episode`, so every downstream job sees the same card collection.

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `uv run python -m unittest tests.test_daily_run.DailyRunTest.test_next_episode_stages_untracked_published_memory_card tests.test_audit_capsule.AuditCapsuleTest.test_publication_transaction_preserves_logical_layout_and_only_seeds_tracked_default_inputs -v`

Expected: both tests pass. The explicit card is present; unrelated untracked inputs remain absent.

### Task 3: Verify and integrate

**Files:**
- Verify all modified source, tests, design, and plan files.

- [ ] **Step 1: Run repository gates**

Run: `uv run ruff check .`

Expected: exit 0.

Run: `uv run pyright`

Expected: zero errors.

Run: `uv run python -m unittest discover -s tests -v`

Expected: all tests pass.

- [ ] **Step 2: Request code review**

Review the branch against the design, focusing on state visibility, path safety, unrelated untracked-file
exclusion, and whether the regression exercises `run_daily` rather than only a helper.

- [ ] **Step 3: Integrate locally**

Commit the design, plan, implementation, and tests on `codex/memory-card-staging`, then fast-forward `main`
without staging or overwriting the live generated episode artifacts.

- [ ] **Step 4: Reconcile current duplicate state**

After the code fix is on `main`, consolidate the 2026-07-14 evidence into the earlier
`claim-property-identification-gap.md` card, remove the duplicate `claim-identification-gap.md`, update the
episode memory-update artifact consistently, and re-run episode validation before committing generated state.
