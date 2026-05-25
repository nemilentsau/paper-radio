## Episode Metadata
- Episode ID: episode-2026-05-25-02-applied-domain-ml-roundup
- Episode type: applied_domain_ml_roundup
- Title: Applied-domain ML roundup for 2026-05-25
- Job ID: episode-2026-05-25-02-applied-domain-ml-roundup-dossier
- NotebookLM dossier output path: episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md
- Papers covered: arxiv-2605.23109, arxiv-2605.23348, arxiv-2605.23643, arxiv-2605.23663, arxiv-2605.23867, arxiv-2605.23158, arxiv-2605.23148, arxiv-2605.23778

## Why These Papers Are Grouped
These papers sit in different applied domains, but they share the same evaluation question: what outside the model gets to decide whether the system is trustworthy? The formal-methods papers have unusually hard arbiters in Rocq and Tamarin. The split-inference paper uses an adversary as the arbiter of privacy. The wind-inference paper needs power, network, cost, and latency operations to arbitrate deployment value. The smartwatch, clinical-screening, and explanation papers need calibrated decisions under false positives, false negatives, and human reliance. The AI-weather paper needs physical process diagnostics, not only representation alignment.

## Concise Thesis
The strongest throughline is domain arbiters before applied ML trust. An applied model claim becomes much more credible when the paper says exactly what external system judges success: a proof kernel, a checked protocol proof, an inversion attack, a breathalyzer label, a SCID reference diagnosis, a human accuracy outcome, or a tail-latency SLO. The risk is treating a proxy as if it were the arbiter. AUROC is not a road-safety policy. A generated clinical rationale is not transcript evidence. A lab wind trace is not grid deployment. Latent alignment is not weather physics.

## Per-Paper Claim Versus Evidence
- arxiv-2605.23109: IDS claims LLM agents can synthesize verified distributed key-value-store implementations by co-designing code and proofs under Rocq feedback. Evidence is strong inside the formal setup: all seven evaluated consistency specs, final Qed proofs, audit checks, extraction, and cluster benchmarks. The caveat is that the hardest real step, writing the right formal specification, is assumed.
- arxiv-2605.23348: XWind argues that LLM inference clusters can be co-located at wind farms and kept usable with a cross-site router plus site-local power controller. Evidence includes a 64-GPU A100 vLLM testbed, real wind traces scaled to three sites, Azure-derived request lengths, and useful ablations. The deployment claim outruns the experiment because forecasts are oracle, network effects are ignored, and no battery, grid fallback, or field operation is tested.
- arxiv-2605.23643: The Tamarin paper claims that a stateless proof-search API plus MCTS/RL can reduce manual security-protocol proof effort. Evidence is meaningful across 16 protocol case studies with final proofs checked through Tamarin, including strong gains on WPA2 and 5G cases. The weakness is attribution: API engineering, broader search, heuristic rank bias, reward shaping, timeouts, helper lemmas, and tuning are not cleanly separated from learning.
- arxiv-2605.23663: The smartwatch paper claims wrist motion plus HRV-derived arousal can detect alcohol-impaired driving on a real closed track, with LOSO AUROC around 0.88 for any alcohol and 0.86 above 0.05 g/dL in the macro treatment setting. Evidence is unusually concrete for wearable intoxication work: controlled dosing, police-grade breathalyzer labels, real vehicle, placebo and reference arms. The real decision problem remains unsolved: early, calibrated, low-false-alarm intervention on public roads.
- arxiv-2605.23867: The explanation paper finds that LLM narrative explanations did not improve human accuracy or confidence calibration over a bare AI prediction, but did increase reliance and may reduce discernment when the AI is wrong. Evidence comes from a preregistered Prolific experiment with 320 participants across Census and student-performance classification tasks. The caveat is that these are low-stakes toy decisions with post hoc GPT rationales, no human-alone baseline, and no faithful model explanation.
- arxiv-2605.23158: The split-inference paper claims that intermediate LLM activations can leak prompts almost completely, and that PriPert directional perturbations help more than random noise or naive sparsification. The attack evidence is the strongest part: ActInv is simple, white-box, fast, and reaches near-perfect reconstruction on many Qwen3 and Falcon3 settings. The defense evidence is less settled because semantic leakage, sensitive entity recovery, adaptive attacks, and task-grounded utility are under-tested.
- arxiv-2605.23148: The clinical NLP paper claims zero-shot LLMs can screen SCID-labeled stress-interview narratives for anxiety, depression, PTSD, and any current mental health disorder, but false negatives often arise when symptom evidence is discounted by coping, support, or preserved functioning. The SCID reference labels are a real strength. The main caution is that the evidence-weighting analysis is based on GPT-4.1 Mini rationales rather than independent transcript annotations, and domain baselines such as PHQ-9, GAD-7, PCL-5, clinician review, or supervised clinical NLP are missing.
- arxiv-2605.23778: The AI-weather paper hypothesizes that neural weather models may share a learned physical description resembling interacting particles and gradient flow toward a free-energy minimum. Evidence includes RMSE correlation analysis, CKA/CKNNA latent comparisons between GraphCast variants and Aurora, and spectral-centroid diagnostics. The paper is best treated as a provocative research program, not evidence that AI weather models have learned new physical laws.

## Strongest Contributions
- The two proof papers show the cleanest applied-domain arbiter: final artifacts are checked by Rocq or Tamarin rather than trusted because the agent sounds convincing.
- IDS is especially strong because proof failures shape implementation design, and the audit step catches vacuity risks such as a put guard that could satisfy a theorem by doing nothing.
- XWind contributes a concrete systems decomposition: local power-constrained reconfiguration plus regional request routing using queue depth, KV-cache pressure, token latency, node count, and GPU frequency.
- The smartwatch study is a credible feasibility study because it leaves the simulator, controls alcohol administration, and evaluates unseen-driver generalization.
- The explanation paper measures objective human decision quality and reliance, not only perceived trust or explanation preference.
- The split-inference attack is a valuable warning: hiding raw text is not the same as hiding information if the server sees rich activations.
- The clinical-screening paper has a clinically meaningful error story: models can notice symptoms and still decline to flag risk when the narrative also contains functioning, coping, or support.
- The weather paper asks the right operational question for AI forecasting: if these models enter daily forecasts and climate storylines, what sort of physical object are they and how would extrapolation be audited?

## Serious Weaknesses And Red Flags
- Formal verification success is bounded by the specification. IDS proves refinement to expert-written Rocq specs; it does not prove the spec captures production networking, crash recovery, reconfiguration, retries, or deployment requirements.
- Tamarin automation results are promising, but the neural RL contribution is under-identified. A non-neural MCTS or API-based graph-search baseline could plausibly explain much of the gain.
- XWind moves from a 64-GPU lab emulation to very broad wind-farm deployment opportunity claims. Oracle forecasts, ignored network latency, synthetic arrivals, and no fallback policy are central gaps.
- The smartwatch detector predicts BAC-phase labels, not unsafe driving, crash risk, lane deviation, braking errors, or instructor intervention. Overlapping windows and fixed intoxication order also weaken uncertainty and deployment interpretation.
- LLM explanations in the HCI paper are plausible rationales, not faithful explanations of a known trained classifier. The Census examples using race, sex, and birthplace as income evidence are a serious warning about narrative explanations legitimizing protected-attribute reasoning.
- PriPert privacy claims rely heavily on exact-token reconstruction metrics and LLM-as-judge utility. A lower ROUGE score does not guarantee that diagnoses, names, medications, or semantic secrets are hidden.
- The clinical LLM paper reports modest MCC values, lacks validated screener baselines, and analyzes evidence through the same model's generated rationale. That is not enough for clinical triage trust.
- The weather paper repeatedly uses language that can sound explanatory even though the central gradient-flow/free-energy idea is not directly shown. Shared ERA5 training, shared targets, seasonal structure, and similar smoothing could explain the diagnostics.

## Missing Baselines And Ablations
- Human and expert baselines are thin across the batch: proof engineers for IDS, Tamarin experts using the new API, clinicians or trained raters for transcript screening, driving instructors or vehicle telemetry for intoxication, and domain experts for Census or student decisions.
- Domain-standard alternatives are often absent: validated mental-health screeners, breathalyzers and ignition interlocks, carbon-aware routing across existing data centers, conventional SRE overflow policies, private-inference cryptography, faithful XAI, calibrated uncertainty, and conventional NWP process diagnostics.
- The most important ablations are workflow ablations, not just model ablations. XWind needs forecast error, network latency, batteries, fallback, site count, and bursty workloads. Smartwatch detection needs cold-start normalization, time/order baselines, non-overlapping windows, and non-alcohol negative states. Clinical screening needs threshold calibration, prompt variants, transcript-based evidence extraction, and abstention.
- The formal-methods papers need causal decomposition: IDS should ablate spec scaffolding, audit checks, parallel workspace count, feedback granularity, design heuristics, and backend models. Tamarin should separate learning from graph search, heuristic rank bias, reward shaping, value versus policy, timeout logic, and helper lemma retention.
- The privacy paper needs defense-aware inversion, semantic reconstruction, sensitive-entity recall, multi-query/session attacks, and realistic edge-device overhead.
- The weather paper needs negative-control neural models, direct gradient-flow diagnostics, held-out regimes, extreme-event tests, and comparisons to known meteorological process diagnostics.

## Comparison Axes
| Axis | Stronger evidence in this batch | Main unresolved gap |
| --- | --- | --- |
| Hard external arbiter | Rocq Qed, Tamarin checkProof, ActInv adversary | Specification correctness, adaptive security, and human workflow cost |
| Proxy-to-workflow validity | BAC labels, SCID labels, P99 latency, human accuracy | Calibrated action policies, false alarms, false negatives, field operation |
| Domain baseline quality | Some strong internal baselines for IDS, XWind, Tamarin | Missing expert, production, validated clinical, and prior-system baselines |
| Generalization | LOSO driving, multiple Tamarin protocols, multiple LLM architectures for inversion | New sites, new hardware, new protocols, new cohorts, new climates, real deployment |
| Mechanism attribution | Proof-feedback trajectories, KV-cache telemetry, modality ablations | Too many bundled system components and too few clean ablations |
| Safety failure mode | Vacuous proofs, wrong AI reliance, prompt reconstruction, clinical false negatives | Governance, escalation, fallback, and cost-sensitive thresholds are mostly future work |

## Verdict For The Listener
This is a strong applied-domain roundup if the episode keeps asking one question: what is the domain arbiter, and is it actually present in the validation?

The best opener is IDS, because it gives the clean positive case. An agent does not merely claim a distributed implementation is correct; a Rocq kernel, audit gate, extraction step, and benchmark harness constrain the claim. Tamarin is the companion case: proof automation becomes credible when final proof trees are checked, even if the RL attribution remains murky.

The middle segment should contrast hard arbiters with incomplete deployment arbiters. XWind has an exciting physical-infrastructure idea, but its real arbiter is not only P99 latency in a lab trace; it is forecast error, network behavior, fallback, economics, and operations. Split inference has the inverse lesson: privacy should be judged by what an attacker can recover, not by whether raw text is transmitted.

The human and clinical papers make the consequential-decision segment. Smartwatch intoxication detection, mental-health transcript screening, and persuasive AI explanations are all plausible aids, but the deployment risks sit in thresholds, false negatives, false positives, overreliance, subgroup behavior, and institutional use. These papers are valuable because they show the shape of the failure, not because they close the workflow.

The weather paper is the speculative closer. It is worth discussing because AI weather models are entering real forecast practice, but the physical-language claim should stay conditional. Representation alignment and spectral trends are clues, not a replacement for process diagnostics, perturbation tests, extremes, and out-of-distribution climate validation.

The episode's practical takeaway is that applied ML evidence improves when the paper names the external judge and makes that judge difficult to fool. The more consequential the domain, the less acceptable it is to let a convenient proxy impersonate the real decision.

## Source Notes And Local Input Paths
This dossier is synthesized from the embedded review JSON inputs and the listed local review paths. It is factual source material for NotebookLM, not a dialogue script.

Review inputs:
- data/reviews/arxiv-2605.23109.json
- data/reviews/arxiv-2605.23348.json
- data/reviews/arxiv-2605.23643.json
- data/reviews/arxiv-2605.23663.json
- data/reviews/arxiv-2605.23867.json
- data/reviews/arxiv-2605.23158.json
- data/reviews/arxiv-2605.23148.json
- data/reviews/arxiv-2605.23778.json

Recommended optional original-paper uploads for NotebookLM are arxiv-2605.23109 and arxiv-2605.23348 because they anchor the proof-verifier and physical-infrastructure sides of the episode angle.