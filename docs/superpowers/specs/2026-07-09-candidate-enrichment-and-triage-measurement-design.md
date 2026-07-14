# Candidate Enrichment and Triage Measurement

Date: 2026-07-09
Status: Phase 1 implemented; shadow data collection pending

## Problem

The production funnel selects ~10 papers for deep review from a full arXiv
submitted-date window using a single abstract-level LLM shortlist pass. Two
problems:

1. The trusted-org signal is dead at the source. `org_signals.py` matches
   affiliations against `config/trusted-orgs.json`, but it reads the Atom
   feed's `arxiv:affiliation` field, which authors almost never populate.
   Measured on real batches: 2026-05-19 had 1/10 papers with any affiliation
   string and 0 trusted-org matches; 2026-05-20 had 0/10. A fresh Google
   DeepMind paper (arXiv 2607.06856) was annotated with zero trusted orgs
   even though "Google DeepMind" appears nine times in its author block.
2. There is no measurement of shortlist quality. We cannot tell whether the
   funnel's real failure mode is precision (mediocre papers get deep review)
   or recall (strong papers never make the shortlist), so we cannot decide
   where to invest next (science-check gate vs wider shortlist).

## Empirical findings (probed 2026-07-09)

- arXiv Atom `arxiv:affiliation`: effectively always empty. Dead source.
- OpenAlex: ingests arXiv preprints ~1-5 days after submission but carries
  zero institution/affiliation data for preprints at any age (verified on
  papers 2 days to 18 months old). Author disambiguation for preprint-only
  authors is fragmentary. Not usable as an affiliation source.
- arXiv HTML (`arxiv.org/html/<id>v<n>`): available for 5/5 fresh papers
  probed. Affiliations sit in plain text in the LaTeXML author block between
  the document title and the abstract. Author emails are also present;
  email domains (`google.com`, `inf.ed.ac.uk`) are extractable.
- arXiv Atom `arxiv:comment`: currently dropped by the fetcher. Often
  contains venue acceptance ("Accepted at NeurIPS 2026") and code links.
- Hugging Face daily papers API
  (`https://huggingface.co/api/daily_papers?date=YYYY-MM-DD`): returns
  ~40 entries/day with `paper.id` = arXiv ID, `upvotes`, `githubRepo`,
  `githubStars`. Usable both as a candidate annotation and as retrospective
  ground truth for recall measurement.

## Goals

1. Populate affiliation and trusted-org signals for every candidate from the
   paper artifact itself (HTML author block, page-1 PDF fallback).
2. Add two cheap signals: venue acceptance from the arXiv comment field, and
   Hugging Face daily-papers appearance.
3. Persist all triage signals as durable per-candidate evidence records,
   following the evidence boundary in
   `docs/paper-relevance-filtering-strategy.md`.
4. Add a deterministic retrospective report that measures shortlist recall
   and precision proxies, so the precision-vs-recall question is answered
   with data after a few weeks of runs.

## Non-goals

- No hard filtering or ranking by organization. Trusted-org is a visible
  prior surfaced to the shortlist LLM, never a gate or sort key
  (`docs/idea.md` explicitly names lab-prestige bias as a bias to keep
  visible, not to optimize for).
- No productionization of the science-check, title-gate, or abstract-bucket
  experiments. They stay lab tools until the measurement says which is
  needed.
- No OpenAlex integration (dead for preprint affiliations). It may return
  later for citation tracking of older papers in memory.
- No lab-blog source streams.
- No changes to review, dossier, memory, or NotebookLM stages.

## Design

### Architectural note

The paper-processing plan says the candidate batch is the boundary between
network fetch and local processing, and that no PDFs are fetched during
triage. This design adds one deliberate, bounded exception: an enrichment
stage between the candidate pull and the shortlist that fetches author-block
data only (HTML page or first PDF page), never full text, through the
existing arXiv rate limiter. Full-text fetching remains post-shortlist only.

### 1. Affiliation enrichment

New module `paper_radio/discovery/enrichment.py`.

Per candidate:

0. If the Atom feed already supplied affiliations for this paper (rare),
   mark `affiliation_source: "atom"` and skip the fetch entirely.
1. Fetch `https://arxiv.org/html/<arxiv-id>v<version>` using the version
   from the candidate's Atom id (default `v1`), through the existing arXiv
   rate limiter (3s min interval) and configurable timeout.
2. Extract the author block: plain text between the LaTeXML document title
   and the abstract (LaTeXML markup varies; the extractor must handle at
   least the `ltx_authors`/`ltx_personname` interleaved style and the
   `ltx_role_affiliation` style, plus an email scan over the document head
   as backstop). Cap the retained excerpt at 1000 characters.
3. On HTML 404 (PDF-only submissions or LaTeXML failures): download the PDF
   (URL already on the record) and extract page 1 text only via `pypdf`.
4. If both fail: record `affiliation_source: "none"` and continue. Never
   block the run on a single paper.
5. Extract email domains from the author block
   (regex `[\w.+-]+@([\w.-]+\.\w+)`).
6. Match orgs two ways, both against `config/trusted-orgs.json`:
   - existing casefold alias substring match over the author-block text
     (reuses `match_trusted_orgs`);
   - new email-domain suffix match (`cs.stanford.edu` matches
     `stanford.edu`; `notstanford.edu` does not — match on dot-boundary
     suffix).
7. Write results back into the candidate batch JSON and mirror them into
   the evidence record (below).

`PaperRecord` gains optional, additive fields (defaults keep old records
valid):

- `comment: str = ""` — raw arXiv comment field (also captured at fetch
  time for new pulls).
- `affiliation_source: str = ""` — one of `""` (not enriched), `"atom"`,
  `"html"`, `"pdf_page1"`, `"none"`.
- `email_domains: tuple[str, ...] = ()`
- `venue_acceptance: str = ""` — normalized, e.g. `"NeurIPS 2026"`; empty
  when no acceptance is claimed.
- `hf_daily_date: str = ""`, `hf_daily_upvotes: int | None = None`,
  `hf_github_stars: int | None = None`

Atom affiliation strings remain in the existing `author_affiliations` field.
For HTML and PDF fallbacks, trusted-organization matching runs directly over
the bounded raw author-block excerpt and extracted email domains; the excerpt
is stored in the evidence record only, keeping paper records lean while
preserving the source used for each match.

### 2. Trusted-orgs config extension

`config/trusted-orgs.json` entries gain an optional `email_domains` list:

```json
{
  "name": "Google (DeepMind / Research)",
  "aliases": ["Google DeepMind", "DeepMind", "Google Research", "Google"],
  "email_domains": ["google.com", "deepmind.com"]
}
```

Expand the list from 10 to roughly 30 entries. Proposed additions (edit
freely; this list is an editorial prior, not ground truth):

- Industry: NVIDIA (`nvidia.com`), Apple (`apple.com`), Amazon
  (`amazon.com`), Mistral AI (`mistral.ai`), Cohere (`cohere.com`),
  DeepSeek (`deepseek.com`), Alibaba/Qwen (`alibaba-inc.com`), ByteDance
  Seed (`bytedance.com`), xAI (`x.ai`), Hugging Face (`huggingface.co`).
- Academic: Oxford (`ox.ac.uk`), Cambridge (`cam.ac.uk`), ETH Zurich
  (`ethz.ch`), EPFL (`epfl.ch`), Mila / Université de Montréal
  (`mila.quebec`, `umontreal.ca`), Tsinghua (`tsinghua.edu.cn`), Peking
  (`pku.edu.cn`), Princeton (`princeton.edu`), NYU (`nyu.edu`), University
  of Washington (`washington.edu`), UIUC (`illinois.edu`), Toronto / Vector
  (`utoronto.ca`, `vectorinstitute.ai`), Cornell (`cornell.edu`), Harvard
  (`harvard.edu`), Caltech (`caltech.edu`), KAIST (`kaist.ac.kr`), NUS
  (`nus.edu.sg`), Max Planck Society (`mpg.de`).
- Existing 10 entries gain domains: OpenAI (`openai.com`), Anthropic
  (`anthropic.com`), Meta AI (`meta.com`, `fb.com`), Microsoft Research
  (`microsoft.com`), AI2 (`allenai.org`), Stanford (`stanford.edu`), MIT
  (`mit.edu`), Berkeley (`berkeley.edu`), CMU (`cmu.edu`); the two Google
  entries merge into one as above.

### 3. Venue acceptance from the comment field

- `discovery/arxiv.py` captures `arxiv:comment` into `PaperRecord.comment`.
- `parse_venue_acceptance(comment) -> str` in `enrichment.py`: deterministic
  regex over a known-venue list (NeurIPS, ICML, ICLR, ACL, EMNLP, NAACL,
  CVPR, ICCV, ECCV, AAAI, IJCAI, COLM, TMLR, JMLR, TACL, KDD, WWW, SIGIR,
  CHI, RSS, CoRL, ICRA, IROS, Nature, Science) combined with acceptance
  markers (accepted, to appear, camera-ready, oral, spotlight, poster,
  published in/at). "Submitted to X" and "under review" are explicitly NOT
  acceptance. Returns the normalized venue string or `""`.
- Code-link presence (github.com / gitlab.com / huggingface.co URL in
  comment or abstract) is recorded in the evidence row.

### 4. Hugging Face daily-papers cross-reference

New module `paper_radio/discovery/hf_daily.py`:

- `fetch_hf_daily(date) -> dict[str, HFDailyEntry]` — one GET per date,
  keyed by version-stripped arXiv ID; entry carries upvotes, github repo,
  github stars. Every fetched day is cached as a snapshot at
  `data/triage/hf_daily/<date>.json` (generated artifact, not committed);
  cached dates are never refetched.
- Enrichment queries the candidate submitted-date window dates plus the run
  date and annotates matching candidates.
- API failure (network, schema drift) logs a warning and leaves annotations
  empty; it never fails the run.

The compact shortlist prompt line gains the new signals with explicit
framing per the domain rules: trusted orgs and venue acceptance as quality
priors, HF appearance labeled as a popularity signal, not a quality signal.

### 5. Evidence records

Enrichment writes `data/triage/evidence/<batch-identity-date>/<source>.json`
(generated artifact, not committed). For production, the batch identity date is
the arXiv listing date; the record retains the historical `run_date` field name:

```json
{
  "run_date": "2026-07-09",
  "source": "arxiv",
  "candidate_path": "data/candidates/2026-07-09/arxiv.json",
  "candidates": [
    {
      "paper_id": "arxiv-2607.06856",
      "affiliation_source": "html",
      "author_block_excerpt": "Michael King Google DeepMind ...",
      "extracted_affiliations": [],
      "email_domains": ["google.com"],
      "trusted_orgs": ["Google (DeepMind / Research)"],
      "registry_version": "2026-07-09-v1",
      "organization_topic_groups": ["frontier_ml"],
      "comment": "...",
      "venue_acceptance": "",
      "code_link": true,
      "hf_daily": {"date": "2026-07-08", "upvotes": 79, "github_stars": 1200},
      "enrichment_error": ""
    }
  ]
}
```

The evidence file records signals only and contains no wall-clock timestamp,
so unchanged inputs produce byte-identical output. Shortlist and review
outcomes are joined at read time by the report command; the evidence file is
not mutated afterward.

### 6. Retrospective triage report

New deterministic command (no LLM):

```bash
uv run python -m paper_radio.cli triage-report --since 2026-07-09 [--until DATE] [--source arxiv]
```

Joins candidates, evidence, shortlists (`data/triage/shortlists/`), and review
records across the date range and writes a markdown
report to `data/triage/reports/<since>__<until>__<source>.md` (generated artifact,
not committed) plus a stdout summary. Metrics:

- Coverage: candidates/day, enrichment coverage by `affiliation_source`,
  trusted-org hit counts, venue-accepted counts, HF-daily hit counts
  (candidates appearing on HF daily within +3 days of submission).
- Recall proxies: for each signal group (trusted-org, venue-accepted,
  HF-daily), the fraction shortlisted, with an explicit list of misses
  (paper id, title, signals) for human inspection. For the HF-daily group,
  the report fetches and caches any missing HF daily snapshots in the
  +3-day window itself (enrichment can only see HF data up to the run
  date; later appearances are joined at report time from the snapshots).
- Precision proxies: for shortlisted papers with completed reviews, the
  distribution of review `research_score` / `podcast_score` / `verdict`,
  and the count of low-verdict reviews (wasted deep-review effort).

Missing inputs (days without shortlists or reviews) are reported as gaps,
not errors.

### 7. Pipeline placement and CLI

- `daily-run` gains an enrichment step between candidate fetch and
  shortlist-job creation, plus a `--skip-enrichment` flag.
- Standalone command for backfills and reruns:
  `uv run python -m paper_radio.cli enrich-candidates --run-date DATE
  [--source arxiv] [--fresh] [--skip-hf]`
- Idempotence: candidates with a non-empty `affiliation_source` are skipped
  unless `--fresh`. Candidate JSON writes remain idempotent.
- On arXiv HTTP 429: stop cleanly with the same operator message pattern as
  the fetcher; a rerun resumes from unenriched candidates.
- Cost envelope: one HTML (or PDF) request per candidate at the existing 3s
  spacing — roughly 25 minutes for a 500-paper frontier day, once per day.

### 8. Job contracts

No new LLM job kinds. The `candidate_shortlist` contract is unchanged in
shape; only its prompt's compact candidate lines gain the new fields.
Evidence and report files are plain generated artifacts with paths owned by
the records layer, consistent with existing candidate/shortlist path
handling.

## Error handling summary

| Failure | Behavior |
| --- | --- |
| HTML 404 | Fall back to page-1 PDF extraction |
| PDF also unavailable/unparseable | `affiliation_source: "none"`, error noted in evidence row, continue |
| arXiv 429 | Stop cleanly, resumable rerun |
| HF API failure | Leave HF annotations empty and continue |
| Comment field absent | `comment: ""`, no venue signal |
| Old candidate JSON without new fields | Defaults apply; records remain loadable |

## Testing

Per the repo testing skill (`uv run python -m unittest discover -s tests -v`;
no network in tests; assert on written files and return values, not mock
call counts):

- Author-block extractor: fixture HTML files captured from the 2026-07-09
  probes covering the interleaved `ltx_personname` style, the
  `ltx_role_affiliation` style, and a no-author-block page; email-domain
  extraction boundaries.
- Domain suffix matching: `cs.stanford.edu` → Stanford; `notstanford.edu`
  → no match; case folding.
- Venue parser: "Accepted as oral at ICML 2026" → `ICML 2026`;
  "Submitted to NeurIPS 2026" → `""`; "under review" → `""`;
  "To appear in TMLR" → `TMLR`; empty comment → `""`.
- Enrichment idempotence: second run over an enriched batch performs no
  fetches and leaves files byte-identical; `--fresh` re-enriches.
- Fallback path: stubbed fetcher returning 404 HTML + valid PDF page-1
  bytes yields `affiliation_source: "pdf_page1"` and correct fields in both
  candidate JSON and evidence JSON.
- HF join: version-stripping (`2607.06856v2` → `2607.06856`), missing date,
  malformed API payload.
- Report: synthetic candidates/evidence/shortlists/reviews spanning covered
  and gap days; assert computed recall/precision tables and gap reporting.

Quality gate before completion: `uv run ruff check .`, `uv run pyright`,
full unittest suite.

## Rollout and decision gate

1. Land enrichment + evidence records + report command.
2. Run daily production with enrichment for ~2 weeks.
3. Run `triage-report` over the accumulated window.
4. Decision gate: if recall misses dominate (strong-signal papers not
   shortlisted), invest in shortlist capacity/bucketing; if precision misses
   dominate (shortlisted papers scoring poorly in review), productionize the
   one-paper science check as a mid-tier gate. That decision gets its own
   design.
