# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-25-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-25
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: Domain arbiters before applied ML trust
- Reuse decision: hybrid
- Brief summary: This applied roundup is about the thing that gets to say whether an applied ML system is actually useful, safe, private, or scientific. The strongest papers put the model under a hard external arbiter: a Rocq kernel, Tamarin proof checker, adversarial prompt inversion, or objective human decision outcome. The weaker deployment claims appear when a proxy is allowed to stand in for the real arbiter: lab-emulated wind power instead of live grid and network operations, BAC phase AUROC instead of calibrated road intervention, generated rationales instead of clinical evidence, latent alignment instead of weather physics.
- Selection rationale: A generic decision-accounting angle would fit, but it would miss what is distinctive in this batch: several papers have unusually strong arbiters, while others are valuable precisely because the missing arbiter is visible. The batch is not only about naming the operational decision; it is about whether the evidence is judged by the right domain authority, such as a proof kernel, security adversary, SLO, breathalyzer, SCID label, calibrated human outcome, or physical weather diagnostic.

## Papers

- `arxiv-2605.23109`
- `arxiv-2605.23348`
- `arxiv-2605.23643`
- `arxiv-2605.23663`
- `arxiv-2605.23867`
- `arxiv-2605.23158`
- `arxiv-2605.23148`
- `arxiv-2605.23778`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.23109.pdf`
- `data/papers/pdfs/arxiv-2605.23348.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.23109.pdf` (arxiv-2605.23109, paper_pdf): IDS is the best anchor paper for the episode angle because the mechanism depends on proof-state feedback, audit gates, no admitted assumptions, extraction, and benchmark execution. NotebookLM would benefit from the original artifact details and tables rather than only the compressed review.
- `data/papers/pdfs/arxiv-2605.23348.pdf` (arxiv-2605.23348, paper_pdf): XWind is the strongest contrast case: a concrete systems prototype whose claim depends on physical power, serving telemetry, latency, fallback, network, and economics. The original paper should help NotebookLM preserve the infrastructure details and not reduce the critique to a generic green-AI caveat.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.23109`: `data/papers/pdfs/arxiv-2605.23109.pdf` or `data/papers/arxiv-2605.23109.md`
- `arxiv-2605.23348`: `data/papers/pdfs/arxiv-2605.23348.pdf` or `data/papers/arxiv-2605.23348.md`
- `arxiv-2605.23643`: `data/papers/pdfs/arxiv-2605.23643.pdf` or `data/papers/arxiv-2605.23643.md`
- `arxiv-2605.23663`: `data/papers/pdfs/arxiv-2605.23663.pdf` or `data/papers/arxiv-2605.23663.md`
- `arxiv-2605.23867`: `data/papers/pdfs/arxiv-2605.23867.pdf` or `data/papers/arxiv-2605.23867.md`
- `arxiv-2605.23158`: `data/papers/pdfs/arxiv-2605.23158.pdf` or `data/papers/arxiv-2605.23158.md`
- `arxiv-2605.23148`: `data/papers/pdfs/arxiv-2605.23148.pdf` or `data/papers/arxiv-2605.23148.md`
- `arxiv-2605.23778`: `data/papers/pdfs/arxiv-2605.23778.pdf` or `data/papers/arxiv-2605.23778.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-25/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2605.23109.json`
- `data/reviews/arxiv-2605.23348.json`
- `data/reviews/arxiv-2605.23643.json`
- `data/reviews/arxiv-2605.23663.json`
- `data/reviews/arxiv-2605.23867.json`
- `data/reviews/arxiv-2605.23158.json`
- `data/reviews/arxiv-2605.23148.json`
- `data/reviews/arxiv-2605.23778.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Domain arbiters before applied ML trust
Respect this editorial continuity decision: hybrid
Preserve critique, uncertainty, and paper-to-paper comparisons.
Discuss both research quality and podcast value.
If one or two original paper sources are also uploaded, use them only to sharpen details about those anchor papers.
Do not invent paper details beyond the source dossier.
Do not turn the notes into a debate format.
Do not add stage directions, host banter, or scripted dialogue from outside the source material.
```

## Operator Checklist

- Upload exactly the files listed in Recommended NotebookLM Upload Set.
- Choose Deep Dive.
- Choose Long.
- Paste the custom prompt above.
- Confirm NotebookLM is generating conversation from source material, not from a performed script.
