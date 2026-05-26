# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-26-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-26
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: The workflow is the unit of proof
- Reuse decision: extend
- Brief summary: This applied-domain roundup is about whether the paper tests the same unit that the real workflow will act on. The strongest papers make the operational handoff visible: lung-pathology triage thresholds and reader behavior, legal grading disagreement, prediction-market positions, CTI evidence spans, and edge-device data movement. The weaker claims appear when a proxy is asked to stand in for the real decision: one-step PDE error for scientific simulation, static PE evasion for live malware defense, offline EEG team simulation for operational human-AI teaming, or visible reasoning traces for actual calibration.
- Selection rationale: The batch is too varied for a single model-capability story. What unifies it is the handoff from ML output to domain action: diagnosis, grading, trading interpretation, ATT&CK mapping, simulation, malware defense, target classification, reasoning assistance, and edge inference. This extends the recent domain-arbiter and decision-accounting frames, but the sharper current emphasis is that the validation unit must match the workflow unit. Some papers have real external checks, but many stop at a proxy that is easier than the operational decision.

## Papers

- `arxiv-2605.25878`
- `arxiv-2605.25652`
- `arxiv-2605.26074`
- `arxiv-2605.25836`
- `arxiv-2605.25949`
- `arxiv-2605.25937`
- `arxiv-2605.25868`
- `arxiv-2605.25856`
- `arxiv-2605.25682`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.25878.pdf`
- `data/papers/pdfs/arxiv-2605.25652.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.25878.pdf` (arxiv-2605.25878, paper_pdf): PulmoFoundation is the strongest clinical anchor for the episode: it has the richest evidence stack, including large-scale pathology data, prospective observational validation, operating thresholds, and a randomized reader study with automation-bias analysis. NotebookLM would benefit from seeing the original tables and cohort details directly.
- `data/papers/pdfs/arxiv-2605.25652.pdf` (arxiv-2605.25652, paper_pdf): The Thai bar-exam grading paper supplies the cleanest conceptual mechanism for the episode: high LLM agreement can erase legitimate expert disagreement. The original paper likely contains the contested-cell details, rubric language, and model-panel patterns that will make the audio discussion more precise.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.25878`: `data/papers/pdfs/arxiv-2605.25878.pdf` or `data/papers/arxiv-2605.25878.md`
- `arxiv-2605.25652`: `data/papers/pdfs/arxiv-2605.25652.pdf` or `data/papers/arxiv-2605.25652.md`
- `arxiv-2605.26074`: `data/papers/pdfs/arxiv-2605.26074.pdf` or `data/papers/arxiv-2605.26074.md`
- `arxiv-2605.25836`: `data/papers/pdfs/arxiv-2605.25836.pdf` or `data/papers/arxiv-2605.25836.md`
- `arxiv-2605.25949`: `data/papers/pdfs/arxiv-2605.25949.pdf` or `data/papers/arxiv-2605.25949.md`
- `arxiv-2605.25937`: `data/papers/pdfs/arxiv-2605.25937.pdf` or `data/papers/arxiv-2605.25937.md`
- `arxiv-2605.25868`: `data/papers/pdfs/arxiv-2605.25868.pdf` or `data/papers/arxiv-2605.25868.md`
- `arxiv-2605.25856`: `data/papers/pdfs/arxiv-2605.25856.pdf` or `data/papers/arxiv-2605.25856.md`
- `arxiv-2605.25682`: `data/papers/pdfs/arxiv-2605.25682.pdf` or `data/papers/arxiv-2605.25682.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-26/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2605.25878.json`
- `data/reviews/arxiv-2605.25652.json`
- `data/reviews/arxiv-2605.26074.json`
- `data/reviews/arxiv-2605.25836.json`
- `data/reviews/arxiv-2605.25949.json`
- `data/reviews/arxiv-2605.25937.json`
- `data/reviews/arxiv-2605.25868.json`
- `data/reviews/arxiv-2605.25856.json`
- `data/reviews/arxiv-2605.25682.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: The workflow is the unit of proof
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
