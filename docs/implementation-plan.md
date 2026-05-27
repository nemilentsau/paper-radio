# Paper Radio Implementation Plan

## Goal

Turn Paper Radio from a daily arXiv-to-NotebookLM pipeline into a memory-aware research audio system.

For the package layout cleanup specifically, see [Paper Radio Refactor Plan](refactor-plan.md).

The plan is intentionally staged. The first compounding layer now exists: daily runs can write episode memory notes, select durable cards through an explicit pre-dossier job, update those cards after the dossier is produced, and run an applied-domain arXiv lane. The next step is not to build every source connector or a complex database. The next step is to inspect more applied-domain runs and tune the selection criteria before widening sources again.

## Current Status

Implemented and exercised:

1. Daily arXiv candidate discovery for core ML categories.
2. Metadata shortlisting into a 10-paper review set.
3. PDF and full-text fetching for shortlisted papers.
4. Headless review jobs with schema-shaped review records.
5. Review-backed episode selection.
6. Ordered production runner via `scripts/run_episode`.
7. Source-dossier generation for NotebookLM.
8. NotebookLM bundle generation with `research_dossier.md` and `HANDOFF.md`.
9. Per-episode `memory_note.md` artifacts.
10. Promoted durable memory cards under `data/memory/cards/`.
11. Prompt-time memory context from explicit durable-card selection plus recent dossiers.
12. Validation for reviews, source dossiers, NotebookLM handoffs, and memory updates.
13. Episode-level audit commands for completed artifacts.
14. Explicit repeat-paper policy when an episode intentionally reuses a paper.
15. Post-audio review templates so published episodes can feed quality lessons back into future runs.
16. Contract registry for headless jobs: schema source objects live in code, generated schemas are emitted from the registry, and generated job rows no longer carry `schema_path`.

The 2026-05-19 and 2026-05-20 runs proved the memory loop:

- 2026-05-19 created the initial `active-evidence-acquisition` durable card.
- 2026-05-20 retrieved that card while building the dossier.
- ClinSeekAgent extended the same memory frame from embodied/visual evidence acquisition into clinical evidence-seeking agents.
- The promote-memory job updated the card in place with the new evidence and preserved provenance.

Small production lesson from the 2026-05-20 run: validation should reject real scratch outputs without banning legitimate technical terms. The review placeholder guard was tightened after a false positive on a substantive review phrase. A later consolidation pass added `validate-episode`, `audit-episodes`, applied-domain `daily-run` source selection, repeat-paper policy metadata, and `audio_review.json` scaffolds.

Production watch item from 2026-05-21: an attempted broad applied-domain candidate pull timed out against arXiv, and an immediate smaller retry hit HTTP 429 rate limiting. Treat this as an observed operational limit, not yet a design mandate. If it repeats across later runs, add polite backoff/retry behavior, lower documented applied-domain page sizes and per-query caps, and prefer reusing cached candidate batches or known paper IDs instead of retrying the arXiv API immediately.

## Phase 1: Stabilize The Current Daily Run

Keep the existing production path as the backbone:

1. Pull arXiv candidates.
2. Triage candidates.
3. Fetch full text for selected papers.
4. Generate review records.
5. Build the episode dossier.
6. Prepare NotebookLM handoff.

Near-term improvements:

- make reruns less fragile when headless review jobs hang
- keep generated artifacts organized under dated episode folders
- preserve the distinction between research score and podcast score
- keep NotebookLM as the renderer, not the research brain
- keep validator checks strict enough to catch scratch outputs, but narrow enough to avoid rejecting substantive critique

Status: mostly done. Continue hardening only when real runs expose failure modes. The main remaining stabilization work is operational, not architectural: listen to generated audio, fill `audio_review.json`, and let that feedback change prompts or source-selection policy only when patterns repeat.

## Phase 2: Add Promoted Memory

Add a small memory layer before expanding the funnel, but do not create a giant pile of notes.

Status: implemented as the current lightweight memory system. Future work here should be refinement, not a rewrite.

The useful pattern from `landscape_of_consciousness` is not its exact capsule system. That project is bounded and course-like; Paper Radio is open-ended. The transferable lesson is:

**memory should be curated compression, not an ever-growing context document.**

Memory lives in three layers, with explicit artifacts for each:

1. **Raw archive** — already exists. Paper records, review records, dossiers, full text, and PDFs under `data/` and `episodes/`. Plus a new per-episode `memory_note.md` written at the end of every run. Append-only. Never rewritten.

2. **Recent working memory** — a *view* over the archive, not a new artifact. The dossier job reads bounded sections from recent `research_dossier.md` files, such as `Concise Thesis`, `Verdict For The Listener`, and source notes from the last 14 days. No summarizer job, no separate file to maintain.

3. **Promoted durable memory** — typed cards under `data/memory/cards/<type>/<slug>.md`. Rewritten in place. Small enough to present in a compact selection index without RAG.

Most daily observations should stay in the archive. Only a few should be promoted.

Card types:

- topic cards
- benchmark cards
- recurring-red-flag cards
- lab/source cards
- domain cards
- model-family or method-family cards

Each card body stays short, probably 300-700 words. When new evidence arrives, rewrite the body in place rather than appending another unbounded note. Provenance is preserved via append-only frontmatter and changelog (see schema below).

### Card schema

Every card file has YAML frontmatter:

```
---
id: card-benchmark-mmlu
type: benchmark        # topic | benchmark | red-flag | lab | domain | method
tags: [mmlu, evals]
aliases: ["Massive Multitask Language Understanding"]
evidence: [ep-2026-05-19, ep-2026-05-21]   # append-only
updated_at: 2026-05-19
---

<body, 300-700 words, rewritten in place>

## Changelog
- 2026-05-19: initial card from ep-2026-05-19
- 2026-05-21: amended re: contamination concerns (ep-2026-05-21)
```

The body is allowed to drift as the LLM rewrites it. `evidence` and `Changelog` are append-only in intent so provenance survives rewrites; validation should check that existing evidence and changelog entries were preserved.

The frontmatter is also the upgrade path to embeddings: when the compact card index stops being good enough, batch-embed card bodies and store vectors alongside. The schema does not change; only the index does.

### Tag vocabulary

A hand-curated `data/memory/vocab.json` lists canonical tags and aliases. The promote-memory job is required to map every new tag to an existing canonical tag or explicitly propose a new one. This keeps the compact card index useful without embeddings.

### Promotion is its own job

After every episode, run a `promote-memory` job (same headless-agent runner as review/dossier). It can: create a new card, amend an existing card in place, or no-op. Promotion criteria are in "Memory Guardrails" below.

The job should produce a structured proposed update first, then write the card only after validation. Durable memory is too important to let a bad model run smear a card silently.

Status: implemented. The runner creates and validates a structured memory-update record, then applies accepted card updates.

### Memory notes vs cards

Memory notes are per-episode artifacts in the raw archive, one per episode, never rewritten. Cards are topic-keyed and rewritten over time. They are not the same thing.

### Concurrency

Episodes run serially through `scripts/run_episode`. Cards are mutated in place under that assumption. Do not parallelize episode runs without revisiting this.

## Phase 3: Make Future Dossiers Memory-Aware

Before generating a new episode dossier, run a memory-card-selection job over the episode reviews and a compact durable-card index. The source-dossier job then receives only the selected durable cards plus recent working-memory items.

The selection job can select zero cards, and should prefer zero over a weak analogy. Working memory is still the last 14 days of dossier headers, read directly off disk.

For a normal episode, include at most:

- 1-2 topic or method cards
- 0-1 benchmark card
- 0-1 red-flag card
- 0-1 lab/source card
- 0-2 recent episode capsules (working memory)

Hard token budget for the memory block: ~2k tokens. Drop oldest-amended cards first if over.

### When nothing applies

If no cards clearly apply, the selection output should select zero cards and the dossier prompt should say that no durable memory cards were selected. This is how we avoid self-confirming bias on new topics.

Important rule:

**memory is framing guidance, not evidence.**

Current paper sources and current review records remain the factual evidence for the episode. Memory can say "we have seen this pattern before" or "this benchmark has a prior warning," but it should not prove claims about the current paper.

Success criterion:

- today's dossier can say, "This resembles a prior pattern we saw before," without relying on the model's memory.
- the prompt stays small even after a month of daily runs.
- an empty memory block is valid and tested.

Status: implemented for explicit card selection and recent working memory. The next few runs should tell us whether selected cards are too narrow, too eager, or about right.

Current watch item: the selection job indexes the first 50 sorted card files. That is fine with the current three-card library, and we should test the memory workflow before adding a more robust retrieval layer. Revisit this before the card set approaches 50 cards or if an applicable card is skipped because it falls outside the indexed prefix.

Operational note: existing episode directories created before memory-card-selection jobs need `plan-episode` rerun before production resumes, so their generated manifests include the memory-card-selection job and the source-dossier dependency on `memory_card_selection.json`.

## Phase 4: Add Applied-Domain LLM Use Cases

Before adding Hugging Face, lab blogs, or a multi-source portfolio selector, add one focused source lane for applied-domain ML/foundation-model papers.

Detailed plan: [Applied Domain LLM Plan](applied-domain-plan.md).

Reason:

- It expands the intellectual surface without changing the whole ingestion architecture.
- It tests the most interesting product direction: LLMs as instruments inside real domain workflows.
- It can reuse the current arXiv candidate, shortlist, fetch, review, review-backed selection, dossier, and memory machinery.
- It avoids mixing popularity/lab-prestige signals into selection before we have domain criteria.

First version: arXiv-only category pulls followed by candidate shortlisting and review-backed episode selection.

Status: first slice implemented and then collapsed into the shared preset path.
`candidate-preset --preset applied` fetches the applied metadata batch through
the same D-1/D-2/D-3 submitted-date fallback used by `--preset frontier`. The
applied preset keeps its ten category-bounded queries in
`config/discovery_presets.yaml`; each query uses Boolean `AND` between a non-AI
domain category group and an AI/ML category group. It does not hard-filter
abstracts with keyword rules. `daily-run --preset applied` then uses the same
candidate shortlist, source fetch, review, review-backed episode selection, and
dossier machinery as frontier runs.

Target episode type:

- `applied_domain_ml_roundup`

Target paper count:

- still 10 reviewed papers maximum
- discover more candidates shallowly, but only deeply review the selected episode set

Initial domain buckets:

- bio/medicine: `q-bio.*`, `cs.CL`, `cs.AI`, `stat.ML`
- chemistry/materials: `physics.chem-ph`, `cond-mat.mtrl-sci`, `cs.LG`, `stat.ML`
- finance modeling: `q-fin.*`, `econ.*`, `stat.ML`, `cs.AI`
- scientific literature/discovery: `cs.CL`, `cs.AI`, `cs.IR`, `stat.ML`, `q-bio.QM`

The current implementation exposes two top-level discovery presets:
`frontier` and `applied`.

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-05-21 \
  --preset applied \
  --episode-slug 02_applied_domain_ml_roundup \
  --episode-type applied_domain_ml_roundup \
  --agent codex
```

The explicit candidate command is:

```bash
uv run python -m paper_radio.cli candidate-preset \
  --preset applied \
  --page-size 100 \
  --max-candidates-per-query 100 \
  --run-date 2026-05-21
```

Both presets write under the run date and use an explicit output name from the
YAML config, so frontier writes `data/candidates/<run-date>/arxiv.json` and
applied writes `data/candidates/<run-date>/arxiv_applied_domain.json`.

Candidate batches are source-agnostically filtered against prior episode
manifests before being written. A paper already used in any previous episode
should not appear in a fresh CS or applied candidate batch; intentional repeats
belong in explicit episode manifest repeat policy, not discovery output.

Operational note: the first broad applied-domain fetch observed on 2026-05-21
timed out and an immediate retry triggered arXiv HTTP 429. Treat this as
persistent enough to be policy: do not hammer the API after a timeout or 429,
keep Export API requests serialized and at least three seconds apart, use
conservative `--page-size` and `--max-candidates-per-query` values, and make cached candidate batches or known arXiv
IDs the normal retry path.

Current presets:

- `bio_medicine`
- `clinical_translational`
- `chemistry_materials`
- `earth_climate_weather`
- `finance_modeling`
- `remote_sensing_geospatial`
- `robotics_autonomy`
- `scientific_discovery`
- `security_software_operations`
- `social_policy_human_systems`

The current behavior is:

1. Pull the configured preset's arXiv metadata for D-1, then D-2 and D-3 if needed.
2. Keep the full metadata candidate batch for candidate shortlisting.
3. Add candidate metadata such as `candidate_preset`, `candidate_queries`, and source query categories.
4. Shortlist candidates with domain-use-case criteria.
5. Fetch and review the shortlisted papers.
6. Select the final episode set from the completed reviews.
7. Run the existing production pipeline unchanged after selection.

Review prompt additions for this lane:

- Identify the real domain workflow, not just the ML method.
- Separate ML novelty from domain value.
- Ask whether the domain validation is meaningful to domain experts.
- Watch for "we prompted GPT" demos with no operational validation.
- Track whether the LLM is acting as a search/retrieval assistant, planner, simulator interface, decision-support tool, extraction system, or multimodal perception component.
- Keep domain-specific failure modes visible: clinical safety, wet-lab validation, physical realism, market backtesting leakage, regulatory constraints, security threat models, etc.

Memory implications:

- Promote durable cards only when an applied-domain pattern is reusable.
- Likely new card types/tags will include domain workflows and recurring applied red flags.
- Do not let applied papers become token variety; domain evidence quality matters.

## Phase 5: Widen Candidate Discovery

Only after the applied-domain arXiv lane works, add more source lanes.

Priority order:

1. Hugging Face trending papers
2. major lab research blogs
3. broader non-arXiv domain indexes
4. later: PubMed, Europe PMC, OpenAlex, ChemRxiv, SSRN, or other domain indexes

Important rule:

- expand shallow discovery, not deep review
- parse many abstracts if useful
- fully review only a small shortlist

## Phase 6: Add Portfolio Selection

Once multiple source lanes exist, select candidates by portfolio rather than one global ranking.

Example daily mix:

- core ML arXiv
- HF or lab-salience item
- domain-application item
- memory-followup item
- wildcard

This reduces sampling bias without pretending the feed is unbiased.

## Phase 7: Improve Episode Planning

Move from one default episode to multiple candidate episode shapes.

Episode types:

- anchor
- flawed but interesting
- comparison cluster
- lab dispatch
- applied frontier
- recurring pathology

The system should suggest several episode candidates, then produce one by default unless asked for more.

## Phase 8: Weekly And Monthly Memory Products

Once the durable memory layer has enough history, generate higher-level episodes:

- weekly digest
- top credible papers
- top overclaimed papers
- recurring benchmark problems
- topic trajectory notes
- applied-domain watchlist

This is where Paper Radio becomes more than a daily feed.

## Memory Guardrails

Avoid these failure modes:

- dumping every paper note into future prompts
- treating early impressions as permanent truth
- letting memory turn into self-confirming bias
- overbuilding embeddings/vector search before we know the shape of the data
- promoting trivia that will never matter again

Promotion criteria:

- the point is likely reusable across future papers
- the point describes a claim family, benchmark, method, lab/source behavior, or domain workflow
- the point changes how we should evaluate future work
- the point is short enough to be carried forward without crowding out current evidence

### Pruning (deferred)

Depromotion is deferred until the card set exceeds ~50 cards. Below that threshold, hand-pruning is cheaper than a janitor job. Revisit when the threshold is crossed.

When pruning does come online, depromotion criteria:

- no related papers appear after several weeks
- the point was too paper-specific
- later evidence reverses it
- a broader card now covers it better

## Memory Quality Gates

Before a memory update is accepted, check:

- card frontmatter parses cleanly
- `type` is one of the allowed card types
- tags map to `data/memory/vocab.json`
- existing `evidence` entries are preserved
- existing changelog entries are preserved
- new evidence points to an existing episode or review artifact
- card body stays roughly within the target length
- card body distinguishes current evidence from prior framing
- no card is injected into a dossier when the selection job selects zero cards
- the final memory block stays under the token budget

These checks can begin as ordinary Python validation, not a database or RAG system.

## Current Recommendation

Build in this order:

1. Done: per-episode `memory_note.md` writer.
2. Done: card schema + `data/memory/` directory + `vocab.json`.
3. Done: `promote-memory` headless job wired into the episode runner after dossier generation.
4. Done: memory-card-selection job with compact card index plus recent working memory.
5. Done: selected cards + working memory injected into the source-dossier prompt, with memory as framing rather than evidence.
6. Done: applied-domain ML arXiv preset and `daily-run --preset applied`.
7. Next: run and inspect more applied-domain episodes, then tune presets and review prompts from observed selection misses.
8. Then: HF ingest, lab blogs, broader domain indexes, portfolio selection, weekly digest.

The next real milestone:

**A small set of applied-domain ML episodes runs through the existing production pipeline, still reviewing only about 10 papers each, with selection errors and domain-validation failures fed back into presets, shortlist guidance, and review prompts.**

That is the smallest step that changes the system from "frontier ML recent papers" to "frontier ML plus practical domain use cases" without prematurely building a multi-source discovery platform.
