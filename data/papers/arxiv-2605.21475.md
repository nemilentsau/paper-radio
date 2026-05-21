# Is Fixing Schema Graphs Necessary? Full-Resolution Graph Structure Learning for Relational Deep Learning

## Metadata
- Paper ID: arxiv-2605.21475
- Source: arxiv
- Source ID: 2605.21475
- Authors: Yi Huang, Qingyun Sun, Jia Li, Xingcheng Fu, Jianxin Li
- Published: 2026-05-20T17:56:09Z
- Updated: 2026-05-20T17:56:09Z
- Categories: cs.LG
- Source signals: arxiv_recent
- Triage decision: queue_for_review
- Triage rationale: This looks like a solid methods paper for relational deep learning, with a concrete modeling contribution and a domain-specific constraint, but the abstract is still mostly about architecture and benchmark gains rather than a clearly validated real-world workflow. It is worth review for technical novelty, but not strong enough from the abstract alone to advance immediately.
- Research score estimate: 6.6
- Podcast score estimate: 5.2
- Local PDF path: data/papers/pdfs/arxiv-2605.21475.pdf
- Full text path: data/papers/fulltext/arxiv-2605.21475.txt
- Abstract URL: https://arxiv.org/abs/2605.21475
- PDF URL: https://arxiv.org/pdf/2605.21475

## Abstract
Relational prediction tasks are fundamental in many real-world applications, where data are naturally stored in relational databases (RDBs). Relational Deep Learning (RDL) addresses this problem by modeling RDBs as graphs and applying graph neural networks (GNNs) for end-to-end learning. However, the full-resolution property is commonly adopted as a design principle in graph construction for RDBs to preserve relational semantics, which leads most existing methods to rely on fixed graph structures. In this paper, we propose FROG, a Full-Resolution and Optimizable Graph Structure Learning} framework for RDL that formulates relational structure learning as a learnable table role modeling problem, allowing tables to contribute as nodes and edges in message passing. We further design role-driven message passing mechanisms to capture relational semantics, enabling joint optimization of graph structure and GNN representations. To ensure semantic consistency, we introduce functional dependency constraints that regularize representations across table and entity levels. Extensive experiments demonstrate that our method outperforms existing approaches and reveal how table roles impact downstream tasks, offering new insights into graph construction for RDL
