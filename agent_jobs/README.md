# Paper Radio Agent Jobs

This generated directory holds the contracts for headless Codex or Claude Code runs.

- `manifests/candidate-shortlists.jsonl`: batch jobs that choose the most promising metadata candidates
- `manifests/applied-candidate-assessments.jsonl`: lane-specific jobs that assess applied-domain candidates
- `manifests/applied-candidate-shortlists.jsonl`: jobs that choose applied candidates from structured assessments
- `manifests/episode-selections.jsonl`: review-backed jobs that choose final episode papers
- `manifests/reviews.jsonl`: full paper review jobs
- `manifests/memory-card-selections.jsonl`: jobs that choose which durable memory lenses apply
- `manifests/source-dossiers.jsonl`: episode-level NotebookLM source dossier jobs
- `manifests/research-ideas.jsonl`: small, episode-level follow-up idea jobs
- `manifests/memory-updates.jsonl`: post-dossier durable memory promotion jobs
- `schemas/*.schema.json`: generated structured output contracts passed to headless agents

The `manifests/` files are local regenerated work queues and are intentionally
ignored by Git. The schema files are deterministic generated contracts and stay
reviewable. Generated job rows should not carry schema paths; runners derive
them from `paper_radio.agents.contracts`.

Use `scripts/run_episode` for production episode runs so review readiness is checked before a source dossier is created.
