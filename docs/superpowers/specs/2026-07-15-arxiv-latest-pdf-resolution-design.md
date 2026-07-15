# arXiv Latest PDF Resolution Design

## Problem

Production discovery currently normalizes an arXiv Atom entry such as `2607.10203v1` to the stable source ID
`2607.10203` and also discards the version from `pdf_url`. The unversioned canonical PDF alias normally serves
the latest paper, but it can fail independently of the exact version URL. On the 2026-07-14 Frontier run,
`https://arxiv.org/pdf/2607.10203` returned HTTP 500 while `https://arxiv.org/pdf/2607.10203v1` returned HTTP 200.
The pipeline stopped before review because abstract-only review is correctly forbidden.

## Contract

- Atom parsing keeps the normalized `source_id` and repository-safe `paper_id`, but stores the exact latest
  version from the Atom entry in `pdf_url`.
- Source fetching tries the paper record's declared URL first.
- If that URL fails for an arXiv paper, source fetching resolves the current exact version through the arXiv
  ID API and tries that canonical versioned URL.
- If the canonical versioned host fails, source fetching tries the same exact version on the official
  `export.arxiv.org` mirror.
- A legacy unversioned record may use the unversioned export mirror only when exact-version resolution itself
  is unavailable. Both aliases mean latest; the pipeline must never silently choose a known older version.
- After a successful fetch, the paper record stores the successful URL together with its local PDF and
  extracted-fulltext paths. This makes the exact resolved source reproducible when metadata resolution worked.
- If every candidate fails, source fetching raises one production error and writes neither a PDF nor full text.

## Scope

Only arXiv PDF URL resolution and source fetching change. Candidate membership, enrichment, shortlist,
review, episode selection, and dossier prompts remain unchanged. The interrupted daily run resumes from its
existing enriched candidate batch and validated shortlist after the fix reaches `main`.

## Tests

- Atom parsing preserves `v2` in the PDF URL while continuing to normalize `source_id`.
- Primary URL success remains a one-fetch path.
- A failed legacy alias resolves and fetches the exact latest version, then persists that URL.
- A failed exact canonical URL retries the official export mirror for the same version.
- Total download failure leaves no full-text artifact.

