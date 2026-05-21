# Velocityformer: Broken-Symmetry-Matched Equivariant Graph Transformers for Cosmological Velocity Reconstruction

## Metadata
- Paper ID: arxiv-2605.21483
- Source: arxiv
- Source ID: 2605.21483
- Authors: Tilman Tröster, David Mirkovic, Veronika Oehl, Arne Thomsen
- Published: 2026-05-20T17:59:05Z
- Updated: 2026-05-20T17:59:05Z
- Categories: astro-ph.CO, cs.LG
- Source signals: arxiv_recent
- Triage decision: advance_to_review
- Triage rationale: This is a concrete scientific ML application with a clear downstream workflow: reconstructing galaxy velocities to improve kSZ inference. The abstract reports substantive baseline comparisons, data efficiency, and zero-shot generalization claims that make it worth a full review.
- Research score estimate: 8.0
- Podcast score estimate: 7.0
- Local PDF path: data/papers/pdfs/arxiv-2605.21483.pdf
- Full text path: data/papers/fulltext/arxiv-2605.21483.txt
- Abstract URL: https://arxiv.org/abs/2605.21483
- PDF URL: https://arxiv.org/pdf/2605.21483

## Abstract
Precise measurement of the kinematic Sunyaev-Zel'dovich (kSZ) effect - a probe of the large-scale distribution of baryonic matter, a key observable for cosmological inference - requires accurate reconstruction of galaxy velocities from spectroscopic surveys. The signal-to-noise ratio (SNR) of kSZ measurements scales directly with the correlation coefficient $r$ between reconstructed and true velocities. We introduce Velocityformer, an equivariant graph transformer architecture designed to match the specific symmetry of the observational data. While the underlying physics is equivariant with respect to translations and rotations, observational effects break this symmetry due to the preferred line-of-sight direction. Matching the model's inductive bias to the data's broken symmetry consistently improves performance across all model sizes and training volumes, with Velocityformer improving $r$ by 35% over the standard linear theory baseline and outperforming ML baselines at every data volume. By matching the model's inductive bias to the data and conditioning on the physics-based long-wavelength solution, Velocityformer is highly data-efficient, training to high accuracy on as few as 4 low-fidelity simulations, and generalises zero-shot across input geometry, cosmological parameters, and galaxy sample. On high-fidelity simulated galaxy catalogues, this yields a 30% improvement in $r$ over the physical baseline, directly translating to the same SNR gain on observational data.
