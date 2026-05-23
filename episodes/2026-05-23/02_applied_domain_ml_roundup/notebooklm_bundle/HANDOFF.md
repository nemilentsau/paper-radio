# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-23-02-applied-domain-ml-roundup
- Title: Paper Radio - Applied-domain ML Roundup - 2026-05-23
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: Triage signals before expensive materials decisions
- Reuse decision: extend
- Brief summary: This batch narrows the recurring applied-ML handoff theme to materials and energy workflows where a cheap model signal changes a costly scientific action: fabricating perovskite additives, alarming on battery degradation, or rerunning target MLIP enhanced sampling. The papers are strongest when they make those decisions concrete and weakest where the domain baseline, false-positive calibration, or target-simulation validation is too thin to justify operational trust.
- Selection rationale: The tempting generic angle would be another proxy-gap episode, but this batch is more specific: every paper is a materials or energy triage system sitting immediately before a scarce experimental, diagnostic, or simulation budget. That makes the expensive-decision framing more honest than a method-centered angle about LLMs, causal features, or reweighting, because the three methods differ while the decision pressure is shared.

## Papers

- `arxiv-2605.20242`
- `arxiv-2605.17334`
- `arxiv-2605.15630`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.20242.pdf`
- `data/papers/pdfs/arxiv-2605.17334.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.20242.pdf` (arxiv-2605.20242, paper_pdf): LEAP is the concrete experimental anchor for the episode: the original paper contains the device-fabrication loop, PCE statistics, shortlist ranks, and characterization figures that ground the critique of attribution and expert-in-the-loop validation.
- `data/papers/pdfs/arxiv-2605.17334.pdf` (arxiv-2605.17334, paper_pdf): CausalHealth deserves upload budget because the alarm-timing tables, detector families, rolling-normalizer caveats, and EIS comparison are central to judging whether the causal-health signal is deployable or only retrospective triage.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.20242`: `data/papers/pdfs/arxiv-2605.20242.pdf` or `data/papers/arxiv-2605.20242.md`
- `arxiv-2605.17334`: `data/papers/pdfs/arxiv-2605.17334.pdf` or `data/papers/arxiv-2605.17334.md`
- `arxiv-2605.15630`: `data/papers/pdfs/arxiv-2605.15630.pdf` or `data/papers/arxiv-2605.15630.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-23/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2605.20242.json`
- `data/reviews/arxiv-2605.17334.json`
- `data/reviews/arxiv-2605.15630.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Triage signals before expensive materials decisions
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
