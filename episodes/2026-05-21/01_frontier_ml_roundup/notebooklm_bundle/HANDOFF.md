# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-21-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-21
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: Inspectable mechanisms that still stop before real decisions
- Reuse decision: extend
- Brief summary: This frontier episode rewards papers that expose mechanisms such as JIT web-agent planning, deep-research scoring, equilibrium reasoning, transfer scaling, and equivariant reconstruction, then asks what real decision remains unvalidated.
- Selection rationale: The current papers are strongest when they make mechanisms inspectable, but the reviews repeatedly flag the same gap between inspectable proxy behavior and real workflow decisions. Extending the prior angle is warranted.

## Papers

- `arxiv-2605.21470`
- `arxiv-2605.21475`
- `arxiv-2605.21479`
- `arxiv-2605.21481`
- `arxiv-2605.21482`
- `arxiv-2605.21483`
- `arxiv-2605.21485`
- `arxiv-2605.21486`
- `arxiv-2605.21488`
- `arxiv-2605.21489`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.21470.pdf`
- `data/papers/pdfs/arxiv-2605.21482.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.21470.pdf` (arxiv-2605.21470, paper_pdf): This is the strongest episode anchor for agentic systems: the core mechanism depends on protocol-checked tool manifests, JIT planning, cached traces, and latency-aware scheduling. NotebookLM would benefit from seeing the original tables and task details directly because the critique turns on warm-cache assumptions, side-effecting web tasks, and asymmetry against CUA/RPA baselines.
- `data/papers/pdfs/arxiv-2605.21482.pdf` (arxiv-2605.21482, paper_pdf): DeepWeb-Bench is the best anchor for the evaluation theme. Its cell-level scoring, provenance labels, source-reconciliation cases, and grader protocol are central to the episode's argument about deep research agents failing in derivation and calibration even when they retrieve evidence.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.21470`: `data/papers/pdfs/arxiv-2605.21470.pdf` or `data/papers/arxiv-2605.21470.md`
- `arxiv-2605.21475`: `data/papers/pdfs/arxiv-2605.21475.pdf` or `data/papers/arxiv-2605.21475.md`
- `arxiv-2605.21479`: `data/papers/pdfs/arxiv-2605.21479.pdf` or `data/papers/arxiv-2605.21479.md`
- `arxiv-2605.21481`: `data/papers/pdfs/arxiv-2605.21481.pdf` or `data/papers/arxiv-2605.21481.md`
- `arxiv-2605.21482`: `data/papers/pdfs/arxiv-2605.21482.pdf` or `data/papers/arxiv-2605.21482.md`
- `arxiv-2605.21483`: `data/papers/pdfs/arxiv-2605.21483.pdf` or `data/papers/arxiv-2605.21483.md`
- `arxiv-2605.21485`: `data/papers/pdfs/arxiv-2605.21485.pdf` or `data/papers/arxiv-2605.21485.md`
- `arxiv-2605.21486`: `data/papers/pdfs/arxiv-2605.21486.pdf` or `data/papers/arxiv-2605.21486.md`
- `arxiv-2605.21488`: `data/papers/pdfs/arxiv-2605.21488.pdf` or `data/papers/arxiv-2605.21488.md`
- `arxiv-2605.21489`: `data/papers/pdfs/arxiv-2605.21489.pdf` or `data/papers/arxiv-2605.21489.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-21/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2605.21470.json`
- `data/reviews/arxiv-2605.21475.json`
- `data/reviews/arxiv-2605.21479.json`
- `data/reviews/arxiv-2605.21481.json`
- `data/reviews/arxiv-2605.21482.json`
- `data/reviews/arxiv-2605.21483.json`
- `data/reviews/arxiv-2605.21485.json`
- `data/reviews/arxiv-2605.21486.json`
- `data/reviews/arxiv-2605.21488.json`
- `data/reviews/arxiv-2605.21489.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Inspectable mechanisms that still stop before real decisions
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
