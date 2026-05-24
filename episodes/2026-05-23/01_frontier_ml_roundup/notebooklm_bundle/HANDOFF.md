# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-23-01-frontier-ml-roundup
- Title: Paper Radio - Frontier ML Roundup - 2026-05-23
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: External arbiters behind frontier claims
- Reuse decision: hybrid
- Brief summary: This batch is about frontier systems whose impressive claims become credible only through external scaffolding: motion-capture state for drones, population wearable labels and clinician rubrics for health, Lean verification for math, and LLM judges for political neutrality. The scaffolds are not incidental details; they define what counts as success, which caveats matter, and where the claims can fail outside the paper.
- Selection rationale: A generic proxy-gap lead would be true, but it would blur what makes this batch specific. Each paper asks the model to operate in a consequential domain, and each paper depends on an external authority channel: global state, retrospective health labels, a formal verifier, or synthetic political judges. That is a sharper frame than a leaderboard or a broad benchmark critique, while still extending the prior hidden-interface and handoff-validation themes.

## Papers

- `arxiv-2605.22748`
- `arxiv-2605.22759`
- `arxiv-2605.22763`
- `arxiv-2605.22771`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.22748.pdf`
- `data/papers/pdfs/arxiv-2605.22763.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.22748.pdf` (arxiv-2605.22748, paper_pdf): This is the most vivid anchor paper for the episode: the direct paper is useful for NotebookLM to inspect the racing setup, league training mechanism, human comparison, downwash details, and motion-capture/offboard-inference caveats.
- `data/papers/pdfs/arxiv-2605.22763.pdf` (arxiv-2605.22763, paper_pdf): This paper anchors the external-arbiter theme most cleanly because Lean verification is both the strength and the limitation. Uploading it helps preserve the exact agent architecture, SafeVerify safeguards, cost framing, and formalization caveats.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.22748`: `data/papers/pdfs/arxiv-2605.22748.pdf` or `data/papers/arxiv-2605.22748.md`
- `arxiv-2605.22759`: `data/papers/pdfs/arxiv-2605.22759.pdf` or `data/papers/arxiv-2605.22759.md`
- `arxiv-2605.22763`: `data/papers/pdfs/arxiv-2605.22763.pdf` or `data/papers/arxiv-2605.22763.md`
- `arxiv-2605.22771`: `data/papers/pdfs/arxiv-2605.22771.pdf` or `data/papers/arxiv-2605.22771.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-23/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2605.22748.json`
- `data/reviews/arxiv-2605.22759.json`
- `data/reviews/arxiv-2605.22763.json`
- `data/reviews/arxiv-2605.22771.json`
- `data/papers/arxiv-2605.22748.md`
- `data/papers/arxiv-2605.22759.md`
- `data/papers/arxiv-2605.22763.md`
- `data/papers/arxiv-2605.22771.md`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: External arbiters behind frontier claims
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
