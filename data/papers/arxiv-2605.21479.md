# WikiVQABench: A Knowledge-Grounded Visual Question Answering Benchmark from Wikipedia and Wikidata

## Metadata
- Paper ID: arxiv-2605.21479
- Source: arxiv
- Source ID: 2605.21479
- Authors: Basel Shbita, Pengyuan Li, Anna Lisa Gentile
- Published: 2026-05-20T17:58:24Z
- Updated: 2026-05-20T17:58:24Z
- Categories: cs.CV, cs.AI
- Source signals: arxiv_recent
- Triage decision: queue_for_review
- Triage rationale: This looks like a useful benchmark contribution with careful human curation and a clear external-knowledge requirement, so it is worth review. It is not an obvious advance-to-review because the main contribution is dataset construction and evaluation, not a new model or a concrete deployed workflow.
- Research score estimate: 5.8
- Podcast score estimate: 6.5
- Local PDF path: data/papers/pdfs/arxiv-2605.21479.pdf
- Full text path: data/papers/fulltext/arxiv-2605.21479.txt
- Abstract URL: https://arxiv.org/abs/2605.21479
- PDF URL: https://arxiv.org/pdf/2605.21479

## Abstract
Visual Question Answering (VQA) benchmarks have largely emphasized perception-based tasks that can be solved from visual content alone. In contrast, many real-world scenarios require external knowledge that is not directly observable in the image to answer correctly. We introduce WikiVQABench, a human-curated knowledge-grounded VQA benchmark constructed by systematically combining Wikipedia images, their associated article captions, and structured knowledge from Wikidata. Our pipeline uses large language models (LLMs) to generate candidate multiple-choice image-question-answer sets. All generated instances are subsequently reviewed and curated by human annotators to ensure factual correctness, visual-text consistency, and that each question requires external knowledge in addition to visual evidence for correct resolution. WikiVQABench comprises a substantial collection of Wikipedia images with curated multiple-choice questions designed to benchmark knowledge-aware vision-language models (VLMs). Evaluation of fifteen VLMs (256M-90B parameters) reveals a wide performance range (24.7%-75.6% accuracy), demonstrating that the benchmark effectively discriminates model capabilities on knowledge-intensive reasoning. The dataset and benchmarking code are publicly available.
