# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-14-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-14
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: The dividing line in this batch is whether a paper intervenes on its suspected mechanism or merely names that mechanism from an association.
- Reuse decision: hybrid
- Brief summary: These ten papers repeatedly move from a measured pattern to a named mechanism: inaccessible knowledge, administrative-cutoff leakage, supervision-induced depth inversion, verifier-driven selection, metric gameability, runtime advantage, sparsification benefits, deficient information seeking, memory-induced sycophancy, or tone-mediated engagement. The most credible results intervene on the proposed cause while holding plausible alternatives fixed. Where that intervention is absent, the observation may remain important, but the mechanism is not identified. The episode uses the strongest controlled studies as a standard for evaluating the more ambitious causal stories.
- Selection rationale: The prior episode emphasized missing counterfactuals behind strong labels, while the applied-domain episode emphasized the gap between workflow influence and better decisions. Both remain relevant, but this batch offers a sharper synthesis: nearly every paper advances a mechanistic explanation, and several contain unusually revealing interventions or conspicuous missing interventions. This frame preserves the real findings without treating synthetic prevalence, proxy utility, or causal attribution as interchangeable. It is more specific to the current batch than using either the general mechanism–prevalence gap or proxy-to-workflow ladder alone.

## Papers

- `arxiv-2607.11020`
- `arxiv-2607.10466`
- `arxiv-2607.10203`
- `arxiv-2607.11022`
- `arxiv-2607.11969`
- `arxiv-2607.11368`
- `arxiv-2607.11997`
- `arxiv-2607.10275`
- `arxiv-2607.10526`
- `arxiv-2607.11749`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-14/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.11020.pdf`
- `data/papers/pdfs/arxiv-2607.10526.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.11020.pdf` (arxiv-2607.11020, paper_pdf): This is the strongest positive anchor for the episode’s intervention standard. Its factorial design, crossed-interference experiments, contextual-recovery probes, and disclosed nulls let NotebookLM inspect both the evidence for access interference and the remaining gap between statement likelihood and preserved semantic knowledge.
- `data/papers/pdfs/arxiv-2607.10526.pdf` (arxiv-2607.10526, paper_pdf): This is the clearest negative anchor for causal identification. The original benchmark details, persist/query prompts, commit surfaces, and showcased queries are important for understanding why the committed-versus-session-only contrast is informative yet observational and vulnerable to query-level sycophancy.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.11020`: `data/papers/pdfs/arxiv-2607.11020.pdf` or `data/papers/arxiv-2607.11020.md`
- `arxiv-2607.10466`: `data/papers/pdfs/arxiv-2607.10466.pdf` or `data/papers/arxiv-2607.10466.md`
- `arxiv-2607.10203`: `data/papers/pdfs/arxiv-2607.10203.pdf` or `data/papers/arxiv-2607.10203.md`
- `arxiv-2607.11022`: `data/papers/pdfs/arxiv-2607.11022.pdf` or `data/papers/arxiv-2607.11022.md`
- `arxiv-2607.11969`: `data/papers/pdfs/arxiv-2607.11969.pdf` or `data/papers/arxiv-2607.11969.md`
- `arxiv-2607.11368`: `data/papers/pdfs/arxiv-2607.11368.pdf` or `data/papers/arxiv-2607.11368.md`
- `arxiv-2607.11997`: `data/papers/pdfs/arxiv-2607.11997.pdf` or `data/papers/arxiv-2607.11997.md`
- `arxiv-2607.10275`: `data/papers/pdfs/arxiv-2607.10275.pdf` or `data/papers/arxiv-2607.10275.md`
- `arxiv-2607.10526`: `data/papers/pdfs/arxiv-2607.10526.pdf` or `data/papers/arxiv-2607.10526.md`
- `arxiv-2607.11749`: `data/papers/pdfs/arxiv-2607.11749.pdf` or `data/papers/arxiv-2607.11749.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-14/01_frontier_ml_roundup/script.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11020.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10466.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10203.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11022.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11969.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11368.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11997.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10275.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10526.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11749.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: The dividing line in this batch is whether a paper intervenes on its suspected mechanism or merely names that mechanism from an association.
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
