# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-26-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-26
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: Hidden compute and state are the claim
- Reuse decision: hybrid
- Brief summary: This frontier roundup is about papers whose headline gains depend on offstage machinery: structured simulator state, self-generated replay, repeated shared layers, offline sleep passes, differentiable decision layers, structured review labels, and hardware datapath assumptions. The credible papers make that hidden state or compute explicit and test where it helps. The weaker claims undercount the cost, brittleness, or external validity of moving work out of the apparent model step.
- Selection rationale: A straight reuse of the prior evaluation-infrastructure frame would fit MOBILEGYM and the code-review labeling paper, but it would understate the architecture-heavy center of this batch. The stronger common pattern is where the paper relocates work: into simulator JSON state, replay distributions, recurrent loops, fast weights, convex decision objectives, schema-shaped review artifacts, or specialized arithmetic. That frame includes evaluation infrastructure while also explaining the replay, LoopMDM, sleep, and quantization papers without forcing them into a scoreboard story.

## Papers

- `arxiv-2605.26114`
- `arxiv-2605.26097`
- `arxiv-2605.26106`
- `arxiv-2605.26099`
- `arxiv-2605.26093`
- `arxiv-2605.26100`
- `arxiv-2605.26092`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.26114.pdf`
- `data/papers/pdfs/arxiv-2605.26099.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.26114.pdf` (arxiv-2605.26114, paper_pdf): MOBILEGYM is the best anchor for the episode's state-accounting theme: structured hidden simulator state supports reset, forked rollout, deterministic judging, side-effect detection, RL rewards, and a selective sim-to-real study. NotebookLM would benefit from the original details on the benchmark, AnswerSheet protocol, real-device subset, and high-risk task discussion.
- `data/papers/pdfs/arxiv-2605.26099.pdf` (arxiv-2605.26099, paper_pdf): The sleep paper is the clearest mechanism paper for hidden compute: it moves recurrent work into offline consolidation before cache eviction while claiming single-pass wake-time prediction. The original paper should help NotebookLM preserve the distinction between token budget, compute budget, hard eviction, sliding windows, and synthetic GSM-Infinite validation.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.26114`: `data/papers/pdfs/arxiv-2605.26114.pdf` or `data/papers/arxiv-2605.26114.md`
- `arxiv-2605.26097`: `data/papers/pdfs/arxiv-2605.26097.pdf` or `data/papers/arxiv-2605.26097.md`
- `arxiv-2605.26106`: `data/papers/pdfs/arxiv-2605.26106.pdf` or `data/papers/arxiv-2605.26106.md`
- `arxiv-2605.26099`: `data/papers/pdfs/arxiv-2605.26099.pdf` or `data/papers/arxiv-2605.26099.md`
- `arxiv-2605.26093`: `data/papers/pdfs/arxiv-2605.26093.pdf` or `data/papers/arxiv-2605.26093.md`
- `arxiv-2605.26100`: `data/papers/pdfs/arxiv-2605.26100.pdf` or `data/papers/arxiv-2605.26100.md`
- `arxiv-2605.26092`: `data/papers/pdfs/arxiv-2605.26092.pdf` or `data/papers/arxiv-2605.26092.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-26/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2605.26114.json`
- `data/reviews/arxiv-2605.26097.json`
- `data/reviews/arxiv-2605.26106.json`
- `data/reviews/arxiv-2605.26099.json`
- `data/reviews/arxiv-2605.26093.json`
- `data/reviews/arxiv-2605.26100.json`
- `data/reviews/arxiv-2605.26092.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Hidden compute and state are the claim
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
