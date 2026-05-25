# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-25-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-25
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: Evaluation infrastructure is the frontier system
- Reuse decision: hybrid
- Brief summary: This frontier roundup is about ML systems that look impressive until the evaluator asks what outside the model is doing the hard work. PushBench needs verifier-visible ledgers and finalization guards. FASTKERNELS needs production interfaces, captured tensors, and distributed harnesses. CRE needs position-disaggregated long-context tests. The leaderboard, bias, distillation, cybersecurity, and LLM-judge papers all make the same pressure visible from different sides: frontier claims become credible only when the benchmark, budget, judge, proof gate, or aggregation rule is treated as part of the system rather than a neutral scoreboard.
- Selection rationale: The batch is less about one new model mechanism than about evaluation machinery becoming the substantive claim. A pure 'mechanisms before workflow trust' reprise would miss that several papers are benchmark, scoring, or audit papers, not architecture papers. A pure 'external arbiters' reprise would fit PushBench, cybersecurity, and LLM judges, but not mean-win-rate robustness, long-context position tests, or pretraining distillation as cleanly. The honest unifying frame is that the evaluator's infrastructure now defines what the system can safely claim.

## Papers

- `arxiv-2605.23574`
- `arxiv-2605.23215`
- `arxiv-2605.23170`
- `arxiv-2605.23628`
- `arxiv-2605.23825`
- `arxiv-2605.23243`
- `arxiv-2605.23857`
- `arxiv-2605.23362`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.23574.pdf`
- `data/papers/pdfs/arxiv-2605.23215.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.23574.pdf` (arxiv-2605.23574, paper_pdf): PushBench is the cleanest anchor for the episode's lead angle: its verifier-visible accepted set, duplicate handling, remaining count, and finalization guard make the evaluation infrastructure concrete rather than rhetorical. NotebookLM would benefit from the original paper's formal QGP definitions, controller diagrams, and failure-mode tables.
- `data/papers/pdfs/arxiv-2605.23215.pdf` (arxiv-2605.23215, paper_pdf): FASTKERNELS deserves upload budget because it supplies the strongest systems-benchmark contrast: toy kernel wins versus production interfaces, captured data-dependent tensors, multi-GPU collectives, and end-to-end serving baselines. The original tables and hierarchy details would help NotebookLM keep the critique grounded.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.23574`: `data/papers/pdfs/arxiv-2605.23574.pdf` or `data/papers/arxiv-2605.23574.md`
- `arxiv-2605.23215`: `data/papers/pdfs/arxiv-2605.23215.pdf` or `data/papers/arxiv-2605.23215.md`
- `arxiv-2605.23170`: `data/papers/pdfs/arxiv-2605.23170.pdf` or `data/papers/arxiv-2605.23170.md`
- `arxiv-2605.23628`: `data/papers/pdfs/arxiv-2605.23628.pdf` or `data/papers/arxiv-2605.23628.md`
- `arxiv-2605.23825`: `data/papers/pdfs/arxiv-2605.23825.pdf` or `data/papers/arxiv-2605.23825.md`
- `arxiv-2605.23243`: `data/papers/pdfs/arxiv-2605.23243.pdf` or `data/papers/arxiv-2605.23243.md`
- `arxiv-2605.23857`: `data/papers/pdfs/arxiv-2605.23857.pdf` or `data/papers/arxiv-2605.23857.md`
- `arxiv-2605.23362`: `data/papers/pdfs/arxiv-2605.23362.pdf` or `data/papers/arxiv-2605.23362.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-25/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2605.23574.json`
- `data/reviews/arxiv-2605.23215.json`
- `data/reviews/arxiv-2605.23170.json`
- `data/reviews/arxiv-2605.23628.json`
- `data/reviews/arxiv-2605.23825.json`
- `data/reviews/arxiv-2605.23243.json`
- `data/reviews/arxiv-2605.23857.json`
- `data/reviews/arxiv-2605.23362.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Evaluation infrastructure is the frontier system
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
