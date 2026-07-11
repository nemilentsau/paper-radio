# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-10-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-10
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: The test is part of the system
- Reuse decision: extend
- Brief summary: These papers show that an evaluation protocol is not a neutral window onto a model. A sampler follows trajectories its training metric barely weights; patient personae alter what evidence reaches a triage model; judges and ASR families change rankings; audit perturbations and visible scratchpads change the behavior they are intended to reveal. The episode asks what each test elicits, suppresses, or selects before treating its score as a stable property of the underlying system.
- Selection rationale: Proxy-to-workflow validation remains relevant, but it is too general to capture what is distinctive here. Across this batch, the measurement apparatus often participates causally: it changes a trajectory, disclosure process, selection, reasoning trace, or persuasive interaction. This frame extends the prior trusted-boundary and workflow-as-proof angles while making the sharper current-batch question explicit: does the test merely observe the system, or does it partly create the result?

## Papers

- `arxiv-2607.08757`
- `arxiv-2607.08625`
- `arxiv-2607.08535`
- `arxiv-2607.08349`
- `arxiv-2607.08256`
- `arxiv-2607.08173`
- `arxiv-2607.08066`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.08757.pdf`
- `data/papers/pdfs/arxiv-2607.08066.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.08757.pdf` (arxiv-2607.08757, paper_pdf): This is the strongest technical anchor. The original paper gives NotebookLM access to the exact separation among forward-marginal score error, path-space total variation, weak convergence, moments, and Wasserstein convergence, plus the assumptions behind denoiser projection. Those details matter for explaining why a familiar accuracy metric fails as a sampler certificate without reducing the result to a generic off-distribution warning.
- `data/papers/pdfs/arxiv-2607.08066.pdf` (arxiv-2607.08066, paper_pdf): This is the clearest operational example of evaluation becoming intervention: telling an adversarial agent that its scratchpad is visible creates another persuasion channel. The paper deserves direct scrutiny because its vivid headline, multi-turn protocol, fact-checking variants, and model-family comparisons are central to both the episode mechanism and the critique of causal and deployment claims.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.08757`: `data/papers/pdfs/arxiv-2607.08757.pdf` or `data/papers/arxiv-2607.08757.md`
- `arxiv-2607.08625`: `data/papers/pdfs/arxiv-2607.08625.pdf` or `data/papers/arxiv-2607.08625.md`
- `arxiv-2607.08535`: `data/papers/pdfs/arxiv-2607.08535.pdf` or `data/papers/arxiv-2607.08535.md`
- `arxiv-2607.08349`: `data/papers/pdfs/arxiv-2607.08349.pdf` or `data/papers/arxiv-2607.08349.md`
- `arxiv-2607.08256`: `data/papers/pdfs/arxiv-2607.08256.pdf` or `data/papers/arxiv-2607.08256.md`
- `arxiv-2607.08173`: `data/papers/pdfs/arxiv-2607.08173.pdf` or `data/papers/arxiv-2607.08173.md`
- `arxiv-2607.08066`: `data/papers/pdfs/arxiv-2607.08066.pdf` or `data/papers/arxiv-2607.08066.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-10/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2607.08757.json`
- `data/reviews/arxiv-2607.08625.json`
- `data/reviews/arxiv-2607.08535.json`
- `data/reviews/arxiv-2607.08349.json`
- `data/reviews/arxiv-2607.08256.json`
- `data/reviews/arxiv-2607.08173.json`
- `data/reviews/arxiv-2607.08066.json`
- `data/papers/arxiv-2607.08757.md`
- `data/papers/arxiv-2607.08625.md`
- `data/papers/arxiv-2607.08535.md`
- `data/papers/arxiv-2607.08349.md`
- `data/papers/arxiv-2607.08256.md`
- `data/papers/arxiv-2607.08173.md`
- `data/papers/arxiv-2607.08066.md`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: The test is part of the system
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
