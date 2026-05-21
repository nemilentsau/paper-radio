# EvoStruct: Bridging Evolutionary and Structural Priors for Antibody CDR Design via Protein Language Model Adaptation

## Metadata
- Paper ID: arxiv-2605.21485
- Source: arxiv
- Source ID: 2605.21485
- Authors: Mansoor Ahmed, Sujin Lee, Umar Khayaz, Murray Patterson
- Published: 2026-05-20T17:59:16Z
- Updated: 2026-05-20T17:59:16Z
- Categories: cs.LG
- Source signals: arxiv_recent
- Triage decision: advance_to_review
- Triage rationale: This looks like a substantive applied ML paper with a concrete scientific workflow: antibody CDR design, structural priors, and comparison against established design baselines. It is worth review because the abstract reports specific gains on recovery, diversity, and binding-pair correlation, though the evidence appears benchmark-centered and limited to one dataset.
- Research score estimate: 7.4
- Podcast score estimate: 6.8
- Local PDF path: data/papers/pdfs/arxiv-2605.21485.pdf
- Full text path: data/papers/fulltext/arxiv-2605.21485.txt
- Abstract URL: https://arxiv.org/abs/2605.21485
- PDF URL: https://arxiv.org/pdf/2605.21485

## Abstract
Equivariant graph neural network (GNN) methods for antibody complementarity-determining region (CDR) design achieve the highest sequence recovery but suffer from severe vocabulary collapse. The current best GNN methods over-predict very few amino acids, such as tyrosine and glycine, while ignoring functionally important residues. We trace this failure to GNN encoders learning amino acid distributions de novo from limited structural data, discarding substitution patterns encoded in evolutionary databases. To resolve this, we propose EvoStruct, which bridges a frozen protein language model (PLM) with 3D structural context from an E(3)-equivariant GNN via a cross-attention adapter. Unlike prior PLM-structure adapters for general protein design, EvoStruct targets the vocabulary collapse problem specific to CDR design through progressive PLM unfreezing and R-Drop consistency regularization. On the CHIMERA-Bench dataset, EvoStruct achieves the highest amino acid recovery and lowest perplexity among several antibody design methods, improving sequence recovery by 16% and reducing perplexity by 43% relative to the best GNN baselines, while recovering 2.3x greater amino acid diversity and the highest binding-pair correlation with ground truth.
