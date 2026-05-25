# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-22-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-22
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: Hidden interfaces around frontier ML systems
- Reuse decision: hybrid
- Brief summary: This episode rotates from a generic proxy-gap lead toward the interfaces where frontier claims now succeed or fail: retrieval, citations, KV caches, recurrent state, self-rewriting harnesses, reward vectors, tokenizers, and elasticities.
- Selection rationale: The proxy-gap theme remains present, but the more specific and fresh lead is that failure surfaces have moved into interfaces around the model. A hybrid decision preserves continuity without making the series sound stuck.

## Papers

- `arxiv-2605.22785`
- `arxiv-2605.22786`
- `arxiv-2605.22791`
- `arxiv-2605.22794`
- `arxiv-2605.22795`
- `arxiv-2605.22800`
- `arxiv-2605.22814`
- `arxiv-2605.22817`
- `arxiv-2605.22820`
- `arxiv-2605.22821`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.22785.pdf`
- `data/papers/pdfs/arxiv-2605.22817.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.22785.pdf` (arxiv-2605.22785, paper_pdf): This is the strongest episode anchor for a broad audience: the paper directly concerns production chatbots as news intermediaries, with cross-lingual current-news retrieval, citation behavior, false-premise failures, and a concrete Hindi retrieval gap that NotebookLM can mine for examples and table details.
- `data/papers/pdfs/arxiv-2605.22817.pdf` (arxiv-2605.22817, paper_pdf): This is the clearest frontier-ML methods anchor: VPO ties RL post-training to verifier/search-era model use, and the original paper would help NotebookLM preserve the exact vector-reward objective, baseline distinctions, pass@k versus pass@1 tradeoff, and LiveCodeBench/OpenEvolve caveats.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.22785`: `data/papers/pdfs/arxiv-2605.22785.pdf` or `data/papers/arxiv-2605.22785.md`
- `arxiv-2605.22786`: `data/papers/pdfs/arxiv-2605.22786.pdf` or `data/papers/arxiv-2605.22786.md`
- `arxiv-2605.22791`: `data/papers/pdfs/arxiv-2605.22791.pdf` or `data/papers/arxiv-2605.22791.md`
- `arxiv-2605.22794`: `data/papers/pdfs/arxiv-2605.22794.pdf` or `data/papers/arxiv-2605.22794.md`
- `arxiv-2605.22795`: `data/papers/pdfs/arxiv-2605.22795.pdf` or `data/papers/arxiv-2605.22795.md`
- `arxiv-2605.22800`: `data/papers/pdfs/arxiv-2605.22800.pdf` or `data/papers/arxiv-2605.22800.md`
- `arxiv-2605.22814`: `data/papers/pdfs/arxiv-2605.22814.pdf` or `data/papers/arxiv-2605.22814.md`
- `arxiv-2605.22817`: `data/papers/pdfs/arxiv-2605.22817.pdf` or `data/papers/arxiv-2605.22817.md`
- `arxiv-2605.22820`: `data/papers/pdfs/arxiv-2605.22820.pdf` or `data/papers/arxiv-2605.22820.md`
- `arxiv-2605.22821`: `data/papers/pdfs/arxiv-2605.22821.pdf` or `data/papers/arxiv-2605.22821.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-22/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2605.22785.json`
- `data/reviews/arxiv-2605.22786.json`
- `data/reviews/arxiv-2605.22791.json`
- `data/reviews/arxiv-2605.22794.json`
- `data/reviews/arxiv-2605.22795.json`
- `data/reviews/arxiv-2605.22800.json`
- `data/reviews/arxiv-2605.22814.json`
- `data/reviews/arxiv-2605.22817.json`
- `data/reviews/arxiv-2605.22820.json`
- `data/reviews/arxiv-2605.22821.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Hidden interfaces around frontier ML systems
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
