# Applied-Domain Discovery and Triage

## Production Decision

The applied lane discovers papers from non-AI domain categories first, then
uses complete abstracts to decide whether AI has a substantive role in the
domain workflow. An arXiv AI/ML cross-list is evidence, not an admission rule.

The implemented production order is:

```text
domain-only submitted-date discovery
-> complete abstract assessment for every candidate
-> advance/hold pool
-> affiliation/venue/popularity enrichment
-> applied editorial shortlist (maximum 10)
-> isolated PDF reviews
-> review-backed episode selection and dossier
```

This changes only the applied preset. The generic frontier discovery,
enrichment, candidate-shortlist, review, selection, and dossier path is
unchanged.

## Why This Boundary Exists

The old applied query required both a domain category and an AI/ML category.
That excluded substantive applications submitted only to medicine, biology,
chemistry, materials, climate, finance, robotics, security, or other domain
categories. Removing the cross-list gate makes discovery lossless for the
configured domain portfolio, but it also makes the candidate universe noisier.

The abstract assessment is the explicit relevance boundary. It runs before
affiliation, venue, and popularity enrichment so prestige does not decide
whether a paper actually uses AI. Only papers with an `advance` or `hold`
assessment consume enrichment and shortlist capacity. Full PDF review remains
the evidence boundary for final research and podcast scores.

## Stage 1: Complete Domain Discovery

The applied preset queries ten domain lanes from
`config/discovery_presets.yaml`:

1. bio, medicine, and clinical workflows;
2. clinical translation, medical imaging, and biomedical workflows;
3. chemistry and materials;
4. earth, climate, and weather;
5. finance and economic modeling;
6. remote sensing and geospatial work;
7. robotics, autonomy, and control;
8. scientific discovery;
9. security, software, and infrastructure operations; and
10. social, policy, education, and human systems.

Production discovery exhausts the submitted-date window for every configured
query. It deduplicates by normalized paper ID while preserving every matching
lane in `candidate_queries`. `--page-size` controls arXiv request pagination;
it does not change the semantic candidate universe. Candidate, shortlist,
review, or episode limits must never be used as discovery caps.

Production resolves one exact submitted-at interval from the arXiv
`--listing-date` and never falls back to another announcement batch.
`--candidate-date` remains available only on `candidate-preset` for an explicit
diagnostic submitted-date window; it does not define production or episode
identity.

## Stage 2: Assess Every Complete Abstract

Every unique candidate is assessed from its full title, abstract, authors,
categories, and domain-lane metadata. Candidates are assigned a deterministic
primary lane while retaining all matched lanes. Each lane is sorted by paper
ID and partitioned into jobs containing at most 40 candidates.

**Forty is an agent-context partition, not a production candidate cap.** A run
cannot build the pool until every candidate appears exactly once across all
validated assessment outputs.

Each assessment records:

- the role of AI: `central`, `supporting`, `incidental`, `none`, or `unclear`;
- the domain workflow and the affected decision or step;
- the visible domain baseline and validation setting;
- practical stakes and risk flags;
- separate preliminary research and podcast score estimates;
- confidence, rationale, and an `advance`, `hold`, or `drop` outcome.

Outcomes mean:

- `advance`: AI is central or substantively supporting a real workflow, with
  enough abstract evidence to justify further inspection;
- `hold`: substantive use is plausible but cannot be resolved from the
  abstract alone; and
- `drop`: AI is absent or incidental, or the paper is generic methodology with
  superficial domain framing.

Assessment outputs are validated for schema, completeness, exact paper and
lane lineage, duplicate or unknown IDs, placeholders, and substantive fields.
Missing, invalid, truncated, or incomplete assessment output stops the run.

## Stage 3: Build the Qualified Pool

The pool joins each `advance` and `hold` assessment to the unchanged original
candidate record. `drop` papers never enter the pool, but remain auditable in
the immutable candidate batch and assessment artifacts. They are not silently
deleted and are never used to fill a numerical target.

The run stops if the completed assessment set contains no `advance` paper.
`hold` papers cannot form an episode by themselves. Rebuilding an unchanged
pool is idempotent and preserves existing enrichment fields; a changed
assessment rebuilds the base pool atomically without corrupting a prior valid
artifact.

## Stage 4: Enrich Only Qualified Candidates

The existing affiliation, trusted-organization, venue, and Hugging Face
enrichment operates on the `advance`/`hold` pool. This avoids spending network
and parsing work on candidates already judged irrelevant.

Institution and venue are quality priors, not admission gates. Hugging Face
attention is a popularity signal, not a research-quality signal. Missing or
failed enrichment stays visible and is not treated as negative evidence.

## Stage 5: Select the Applied Review Portfolio

The applied shortlist consumes the enriched pool, validated assessment files,
and compact prior episode-angle history. It selects no more than ten papers for
isolated PDF review.

The validated portfolio rules are:

- select primarily from `advance`;
- admit at most two `hold` papers, and only for real uncertainty, exploration,
  contrast, or critique value;
- keep a strict `advance` majority: selected `advance` papers must outnumber
  selected `hold` papers;
- never select a `drop` paper or an ID outside the qualified pool;
- when at least three lanes contain advances and at least three papers are
  selected, preserve at least three primary lanes unless doing so would
  displace clearly stronger applied work;
- make any stronger-work diversity exception explicit and auditable in the
  shortlist rather than silently collapsing the portfolio to fewer lanes;
- keep research quality and podcast value separate; and
- select fewer than ten rather than spend review budget on irrelevant work.

The validator checks maximum selection size, hold count, pool membership,
primary-lane diversity or an explicit stronger-work exception, structured
applied evidence, and exact pool/assessment lineage. Prompt prose is not the
only enforcement boundary.

Every shortlist therefore includes a required `diversity_exception` object.
The ordinary state is exactly `used: false` with empty omitted-lane and
stronger-paper lists plus an empty rationale. A used exception is accepted only
when the diversity rule applies and the selection spans fewer than three
primary lanes; it must name the exact omitted advance lanes, identify the
selected `advance` papers from an overrepresented lane whose stronger evidence
would be displaced. It must name one valid stronger paper for every replacement
needed to restore three selected primary lanes, and provide a rationale of at
least 80 characters that mentions every omitted lane and stronger selected
paper ID verbatim.

## Stage 6: Preserve Review-Backed Production

Only shortlisted papers are staged, fetched, and reviewed. Each PDF review
runs in its existing isolated workspace with only the declared paper inputs and
review schema. The full reviews, not the abstract estimates, determine the
research and podcast scores used by episode selection.

The ordered downstream runner is unchanged:

1. validate every required isolated review;
2. select durable memory cards;
3. create one factual episode source dossier;
4. prepare the NotebookLM research dossier and handoff;
5. run research-idea and memory-promotion jobs unless dossier-only mode was
   requested.

NotebookLM remains the final audio renderer. The dossier contains factual
source material, critique, and citations rather than dialogue or host banter.

## Artifacts and Resumption

Applied runs create these local, schema-shaped artifacts:

```text
data/candidates/<listing-date>/arxiv_applied_domain.json
data/triage/applied-assessments/<listing-date>/arxiv_applied_domain/<lane>-<chunk>.json
data/triage/applied-pools/<listing-date>/arxiv_applied_domain.json
data/triage/shortlists/<listing-date>/arxiv_applied_domain.json
data/reviews/<paper-id>.json
episodes/<listing-date>/02_applied_domain_ml_roundup/
```

Assessment job IDs, chunk paths, pool paths, and shortlist paths are
deterministic. A normal rerun reuses valid assessment and shortlist outputs.
Pool reconstruction preserves enrichment when its base candidate and
assessment lineage is unchanged. A failed job leaves prior valid artifacts
available for resumption.

`--fresh` removes only owned ignored artifacts derived from that listing-date
namespace:
candidate batch, assessment outputs, pool, shortlist, staged sources, reviews,
and staging state. It never deletes or replaces an already-published episode.
Generated candidate batches, triage records, runtime reviews, job manifests,
PDFs, full text, and `script.json` remain untracked.

## Production Command

Use `daily-run`; do not assemble an episode through low-level `run-job` calls.
For the arXiv listing dated July 10, 2026:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-14 \
  --listing-date 2026-07-10 \
  --preset applied \
  --episode-slug 02_applied_domain_ml_roundup \
  --title "Applied-domain ML roundup for 2026-07-10" \
  --episode-type applied_domain_ml_roundup \
  --agent codex \
  --fresh
```

Do not pass `--max-candidates-per-query` or any other candidate-universe cap in
production. Stop before downstream review when discovery produces an
implausibly small universe, assessment coverage is incomplete, the pool has no
advance papers, shortlist validation fails, or Codex isolation is violated.

Monitor candidate and assessment counts, outcome counts, qualified-pool size,
selected lanes and hold count, enrichment failures, clean-home behavior,
runtime and token use, review validation, and final dossier completion.

## Deferred Scope

This implementation does not add PubMed, OpenAlex, Semantic Scholar, ChemRxiv,
Hugging Face discovery, lab blogs, embeddings, or a 24-paper PDF science-check
funnel. Those sources and deeper pre-review checks should be evaluated only
after the domain-only arXiv funnel has produced enough real episodes to expose
its remaining recall and quality errors.
