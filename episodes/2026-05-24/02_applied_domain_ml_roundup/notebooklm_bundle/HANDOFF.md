# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-24-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-24
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: Decision accounting before domain ML trust
- Reuse decision: extend
- Brief summary: This batch extends the recent applied-ML handoff theme, but the sharper frame is decision accounting. The materials-agent paper, cancer drug-response paper, and SaaS risk-modeling paper all become more credible when the authors name the operational decision, the unit of comparison, and the failure cost. They become weaker when a better proxy score, cleaner representation, or elegant framework is treated as enough for deployment trust before the real decision variables are validated.
- Selection rationale: A generic proxy-workflow angle would fit, but it would understate what makes this batch distinctive. Each paper is about an applied decision whose accounting unit changes the claim: formula descriptors must be judged by materials-screening utility, drug-response models by within-drug ranking and pilot-measurement cost, and SaaS caps by aggregate loss, reserve adequacy, and churn. That is more honest than framing the batch as just better domain models or just another expensive-handoff roundup.

## Papers

- `arxiv-2605.14671`
- `arxiv-2605.20885`
- `arxiv-2605.16699`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.20885.pdf`
- `data/papers/pdfs/arxiv-2605.14671.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.20885.pdf` (arxiv-2605.20885, paper_pdf): Best anchor paper for the episode: its metric critique, drug-mean oracle, per-drug ranking frame, replicate ceiling, MoA training contrast, and prior-leakage audit are specific mechanisms NotebookLM can use directly.
- `data/papers/pdfs/arxiv-2605.14671.pdf` (arxiv-2605.14671, paper_pdf): Useful second upload because the agentic descriptor-design workflow, generated descriptor families, search trajectory, and fixed-random-forest protocol are concrete enough to benefit from direct paper context.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.14671`: `data/papers/pdfs/arxiv-2605.14671.pdf` or `data/papers/arxiv-2605.14671.md`
- `arxiv-2605.20885`: `data/papers/pdfs/arxiv-2605.20885.pdf` or `data/papers/arxiv-2605.20885.md`
- `arxiv-2605.16699`: `data/papers/pdfs/arxiv-2605.16699.pdf` or `data/papers/arxiv-2605.16699.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-24/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2605.14671.json`
- `data/reviews/arxiv-2605.20885.json`
- `data/reviews/arxiv-2605.16699.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Decision accounting before domain ML trust
Respect this editorial continuity decision: extend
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
