# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-13-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-13
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: This batch’s headline adjectives—undetectable, unrecoverable, preserved, new, blind, essential, and robust—are stronger than the counterfactuals used to identify them.
- Reuse decision: rotate
- Brief summary: All seven papers contain a real result, but the strongest word in each headline depends on a comparison the experiment does not fully supply. The backdoor theorem establishes asymptotic distributional closeness without a concrete finite-size stealth estimate; coding-agent lock-in is observed non-recovery rather than counterfactual irrecoverability; frozen robot-policy weights do not preserve unrelated behavior; a reward-hacking metric does not require that RL created the failure; clinical evaluator blindness is asserted without running the named evaluators; the video-generation objective is confounded with model scale and pretraining; and the misalignment study discovers that response length changes its apparent reversal. The episode treats these not as reasons to discard the results, but as instructions to separate an observed effect from the stronger property used to name it.
- Selection rationale: The previous frontier episode centered the gap between a clean diagnostic and deployment, while the applied episode followed evidence from workflow influence toward decision quality. Those lenses still apply, especially to the backdoor and clinical RAG papers, but they are not the most specific common structure here. Across this batch, the first unresolved issue is internal to the experiment: definitions and controls do not consistently distinguish the named phenomenon from a weaker alternative explanation. A counterfactual-identification frame preserves the papers’ strongest observations while pinpointing why their broader labels outrun the evidence.

## Papers

- `arxiv-2607.09532`
- `arxiv-2607.09510`
- `arxiv-2607.08877`
- `arxiv-2607.09492`
- `arxiv-2607.09349`
- `arxiv-2607.09024`
- `arxiv-2607.09053`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-13/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.09532.pdf`
- `data/papers/pdfs/arxiv-2607.09492.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.09532.pdf` (arxiv-2607.09532, paper_pdf): This is the episode’s strongest technical anchor. NotebookLM would benefit from direct access to the theorem statements, threat-model definitions, asymptotic distributional bounds, and empirical appendix so it can keep full-model white-box indistinguishability separate from the unmeasured finite-size stealth of the Fashion-MNIST demonstration.
- `data/papers/pdfs/arxiv-2607.09492.pdf` (arxiv-2607.09492, paper_pdf): The central critique turns on the precise definition of Newly Rewarded Failure Rate and on a verifier comparison that also changes domains. Direct access to the equations, tables, and protocol is useful for explaining why reward concentration among failing outputs is not equivalent to proving that RL created new failures.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.09532`: `data/papers/pdfs/arxiv-2607.09532.pdf` or `data/papers/arxiv-2607.09532.md`
- `arxiv-2607.09510`: `data/papers/pdfs/arxiv-2607.09510.pdf` or `data/papers/arxiv-2607.09510.md`
- `arxiv-2607.08877`: `data/papers/pdfs/arxiv-2607.08877.pdf` or `data/papers/arxiv-2607.08877.md`
- `arxiv-2607.09492`: `data/papers/pdfs/arxiv-2607.09492.pdf` or `data/papers/arxiv-2607.09492.md`
- `arxiv-2607.09349`: `data/papers/pdfs/arxiv-2607.09349.pdf` or `data/papers/arxiv-2607.09349.md`
- `arxiv-2607.09024`: `data/papers/pdfs/arxiv-2607.09024.pdf` or `data/papers/arxiv-2607.09024.md`
- `arxiv-2607.09053`: `data/papers/pdfs/arxiv-2607.09053.pdf` or `data/papers/arxiv-2607.09053.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-13/01_frontier_ml_roundup/script.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09532.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09510.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08877.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09492.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09349.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09024.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09053.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: This batch’s headline adjectives—undetectable, unrecoverable, preserved, new, blind, essential, and robust—are stronger than the counterfactuals used to identify them.
Respect this editorial continuity decision: rotate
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
