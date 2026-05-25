# Cleanup Plan

## Delete Global Review Job Manifest State

Status: mark for deletion/replacement.

Current problem:

- `agent_jobs/manifests/reviews.jsonl` is a global generated manifest keyed only by job kind.
- Completed frontier review jobs remain in the same file that future applied runs would append to.
- This makes unrelated papers look like they belong to the current run and turns resume state into workspace clutter.
- After review outputs exist, downstream episode selection and dossier generation use `data/reviews/<paper-id>.json`, not the global review manifest.

Why this should go:

- Review jobs are episode/run-scoped operational state, not durable project state.
- A global append/upsert manifest is too easy to misread and too easy to leave stale rows in after cleanup.
- The only remaining use after reviews are complete is rerunning missing or invalid review jobs, which should be scoped to the episode being resumed.

Target shape:

- Replace `agent_jobs/manifests/reviews.jsonl` with episode-scoped or run-scoped review manifests.
- Keep review outputs in `data/reviews/<paper-id>.json`.
- Let `run_episode` rebuild the exact review job rows for the episode from its manifest and paper records when needed.
- Delete stale review-job rows as a concept; completed review outputs are the durable resume point.

Non-goal:

- Do not delete existing `data/reviews/*.json` outputs. Those are evidence inputs for episode selection and dossiers.
