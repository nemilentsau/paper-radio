# Frontier Candidate-Order Robustness Comparison

Classification: `inconclusive`

## Shortlist stability

- Control vs shuffled: overlap 5; Jaccard 0.3333333333333333; exact False
- Control vs historical: overlap 7; Jaccard 0.5384615384615384; exact False

## Final episode stability

- Control vs shuffled: overlap 4; Jaccard 0.4; exact False
- Control vs historical: overlap 6; Jaccard 0.8571428571428571; exact False

## Review stability

- Median research-score delta: 0.5
- Median podcast-score delta: 0.09999999999999964
- source-confounded papers: none

### arxiv-2607.08066

Control verdict: A compelling stress-test idea and strong discussion paper, but not yet clean evidence that CoT visibility itself causes persuasion or that model-diverse fact-checking is robust in deployment. Cover it with emphasis on the prompt confound, repeated-attempt baseline mismatch, and gap between textual approval and real agent action.

Shuffled verdict: A provocative, worthwhile stress test and strong Paper Radio topic, but evidence for a deployment-ready 'model-diverse fact-checking' mitigation is premature. Treat the 9.5-point result as a finding about monitor-aware persuasive scratchpads in a synthetic approval game, then replicate with hidden natural traces, executable actions, domain experts or deterministic controls, and task-clustered statistics.

### arxiv-2607.08256

Control verdict: A sharp workshop-scale audit of circular ASR-based TTS evaluation, with a useful recommendation to triangulate evaluators. The ranking reversal is credible within this benchmark, but the paper does not establish a general lineage-bias mechanism or real perceptual improvement. The unexplained p-value inconsistency, absence of human ground truth, possible training-data overlap, and single-backbone/test-set design keep the research evidence moderate. It is strong Paper Radio material because the core confound is easy to explain, broadly relevant to model-as-judge evaluation, and invites a concrete replication with human transcripts and disjoint ASR lineages.

Shuffled verdict: A sharp and reproducible evaluation warning with strong podcast value, but only a moderate research result. The controlled candidate-pool study convincingly shows that ASR-judged BoN conclusions are evaluator-dependent; it does not yet prove a lineage mechanism or genuine end-user accuracy gains. Replicate with human content labels, disjoint ASR training lineages, multiple TTS systems, repeated seeds, and direct corrected tests before treating the ensemble as a default production rule.

### arxiv-2607.08535

Control verdict: A useful, statistically aware audit paper with a strong correlated-jury result and an excellent practical message, but broader than its evidence on judge upgrades. Worth covering for the measurement-instrument framing and the irony that its dramatic debate result demonstrates its own auditability critique; treat the scaling-versus-release conclusion as a panel-specific observation, not a law.

Shuffled verdict: Good measurement-audit paper and excellent discussion material, but not yet strong evidence for its headline comparison of upgrade paths. The correlated-jury result and audit checklist are worth retaining; the MiniMax-vs-Qwen interpretation should be presented as descriptive, and the debate numbers as a cautionary failure case rather than a performance result. A replication with logged debate traces, stronger baselines, contamination checks, and a formal interaction/equivalence analysis could materially upgrade the contribution.

### arxiv-2607.08733

Control verdict: Interesting negative result, weak mechanism. Treat the OLMo collapse as a compelling phenomenon to replicate, not as evidence that Super Weight coordinates are inherently untrainable or that layer-wide coordination is the unique explanation. For Paper Radio, it is strong critique material because the empirical effect is vivid and the gap between evidence and theory is unusually teachable.

Shuffled verdict: A provocative and useful negative result, but not yet evidence that Super Weights are intrinsically untrainable or that layer-wide low-rank structure is the causal solution. The robust observation is narrower: with this single AdamW recipe, selected high-impact OLMo coordinates are dangerously unstable. The paper is strong podcast material because its controls, unexplained LoRA discrepancies, proxy-identification failure, and ambitious theory make a concrete case study in the gap between parameter salience, optimization, and causality. Replicate with optimizer sweeps, matched budgets, clean validation, and multi-seed random/structured sparse baselines before accepting the design prescription.

### arxiv-2607.08757

Control verdict: Strong theoretical paper with a memorable and relevant negative result, plus a useful conditional remedy. The core fixed-field theorem is the contribution to trust; the neural-architecture extension should be proof-checked, and the toy stress experiment should not be treated as evidence of real-world incidence. Excellent Paper Radio material because it clarifies why good average score metrics can coexist with catastrophic tail numerics and invites a sharp discussion of solver design versus clipping.

Shuffled verdict: Strong theory paper and excellent critique/discussion material, but the practical ML evidence is deliberately synthetic. Feature it as a warning about what score MSE and weak convergence fail to certify—not as evidence that production diffusion samplers commonly explode—and emphasize that the proposed projection guarantee relies on known bounded support.

## Editorial stability

- control_vs_treatment lead angle: A check is only as trustworthy as its independence | The arbiter is part of the result
- control_vs_historical lead angle: A check is only as trustworthy as its independence | The test is part of the system

## Usage

```json
{
  "control": {
    "call_count": 16,
    "captured_usage_call_count": 16,
    "elapsed_seconds_by_stage": {
      "candidate_shortlist": 48.854419874958694,
      "episode_selection": 52.91184241697192,
      "memory_card_selection": 26.462869874900207,
      "promote_memory": 44.02766279107891,
      "research_ideas": 129.1207747501321,
      "review": 1294.0983997080475,
      "source_dossier": 125.10506091592833
    },
    "elapsed_seconds_total": 1720.5810303320177,
    "executed_call_count": 16,
    "failed_call_count": 0,
    "jobs": [
      {
        "agent": "codex",
        "elapsed_seconds": 48.854419874958694,
        "job_id": "candidate-shortlist-2026-07-10-arxiv",
        "kind": "candidate_shortlist",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "candidate_shortlist",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 89107,
          "output_tokens": 2146,
          "reasoning_output_tokens": 321
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 138.02926262514666,
        "job_id": "review-arxiv-2607.08757",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 159232,
          "input_tokens": 214787,
          "output_tokens": 4641,
          "reasoning_output_tokens": 870
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 119.77041454194114,
        "job_id": "review-arxiv-2607.08733",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 171520,
          "input_tokens": 230291,
          "output_tokens": 5331,
          "reasoning_output_tokens": 733
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 110.7485844581388,
        "job_id": "review-arxiv-2607.08700",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 109312,
          "input_tokens": 159962,
          "output_tokens": 4621,
          "reasoning_output_tokens": 836
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 93.47662808280438,
        "job_id": "review-arxiv-2607.08535",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 76800,
          "input_tokens": 126690,
          "output_tokens": 3763,
          "reasoning_output_tokens": 399
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 109.68476679199375,
        "job_id": "review-arxiv-2607.08522",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 91136,
          "input_tokens": 138278,
          "output_tokens": 4890,
          "reasoning_output_tokens": 843
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 140.75599175016396,
        "job_id": "review-arxiv-2607.08349",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 187648,
          "input_tokens": 240787,
          "output_tokens": 5564,
          "reasoning_output_tokens": 1191
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 104.97226879093796,
        "job_id": "review-arxiv-2607.08256",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 74752,
          "input_tokens": 122050,
          "output_tokens": 4680,
          "reasoning_output_tokens": 919
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 245.43053870787844,
        "job_id": "review-arxiv-2607.08173",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 699136,
          "input_tokens": 750984,
          "output_tokens": 10552,
          "reasoning_output_tokens": 1385
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 117.55465704202652,
        "job_id": "review-arxiv-2607.08066",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 209152,
          "input_tokens": 262057,
          "output_tokens": 5502,
          "reasoning_output_tokens": 829
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 113.67528691701591,
        "job_id": "review-arxiv-2607.08029",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 110592,
          "input_tokens": 161009,
          "output_tokens": 5112,
          "reasoning_output_tokens": 1171
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 52.91184241697192,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-selection",
        "kind": "episode_selection",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "episode_selection",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 27619,
          "output_tokens": 1936,
          "reasoning_output_tokens": 626
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 26.462869874900207,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-memory-card-selection",
        "kind": "memory_card_selection",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "memory_card_selection",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 22068,
          "output_tokens": 1073,
          "reasoning_output_tokens": 429
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 125.10506091592833,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-dossier",
        "kind": "source_dossier",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "source_dossier",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 49752,
          "output_tokens": 5865,
          "reasoning_output_tokens": 573
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 129.1207747501321,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-research-ideas",
        "kind": "research_ideas",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "research_ideas",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 36608,
          "input_tokens": 108832,
          "output_tokens": 4912,
          "reasoning_output_tokens": 2280
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 44.02766279107891,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-promote-memory",
        "kind": "promote_memory",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T181837.602850Z-2d5263643446",
        "stage": "promote_memory",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 23394,
          "output_tokens": 1296,
          "reasoning_output_tokens": 294
        },
        "usage_status": "captured"
      }
    ],
    "missing_usage_call_count": 0,
    "reused_call_count": 0,
    "run_id": "20260712T181837.602850Z-2d5263643446",
    "summary_path": "logs/agent-runs/20260712T181837.602850Z-2d5263643446/summary.json",
    "token_usage_by_stage": {
      "candidate_shortlist": {
        "cached_input_tokens": 0,
        "input_tokens": 89107,
        "output_tokens": 2146,
        "reasoning_output_tokens": 321
      },
      "episode_selection": {
        "cached_input_tokens": 0,
        "input_tokens": 27619,
        "output_tokens": 1936,
        "reasoning_output_tokens": 626
      },
      "memory_card_selection": {
        "cached_input_tokens": 0,
        "input_tokens": 22068,
        "output_tokens": 1073,
        "reasoning_output_tokens": 429
      },
      "promote_memory": {
        "cached_input_tokens": 0,
        "input_tokens": 23394,
        "output_tokens": 1296,
        "reasoning_output_tokens": 294
      },
      "research_ideas": {
        "cached_input_tokens": 36608,
        "input_tokens": 108832,
        "output_tokens": 4912,
        "reasoning_output_tokens": 2280
      },
      "review": {
        "cached_input_tokens": 1889280,
        "input_tokens": 2406895,
        "output_tokens": 54656,
        "reasoning_output_tokens": 9176
      },
      "source_dossier": {
        "cached_input_tokens": 0,
        "input_tokens": 49752,
        "output_tokens": 5865,
        "reasoning_output_tokens": 573
      }
    },
    "token_usage_totals": {
      "cached_input_tokens": 1925888,
      "input_tokens": 2727667,
      "output_tokens": 71884,
      "reasoning_output_tokens": 13699
    },
    "usage_log_path": "logs/agent-runs/20260712T181837.602850Z-2d5263643446/usage.jsonl"
  },
  "treatment": {
    "call_count": 16,
    "captured_usage_call_count": 16,
    "elapsed_seconds_by_stage": {
      "candidate_shortlist": 69.33645833400078,
      "episode_selection": 72.02384183299728,
      "memory_card_selection": 32.14728583395481,
      "promote_memory": 46.63902000011876,
      "research_ideas": 135.09716283413582,
      "review": 1283.2838399992324,
      "source_dossier": 172.95128891710192
    },
    "elapsed_seconds_total": 1811.4788977515418,
    "executed_call_count": 16,
    "failed_call_count": 0,
    "jobs": [
      {
        "agent": "codex",
        "elapsed_seconds": 69.33645833400078,
        "job_id": "candidate-shortlist-2026-07-10-arxiv",
        "kind": "candidate_shortlist",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "candidate_shortlist",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 89147,
          "output_tokens": 2251,
          "reasoning_output_tokens": 441
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 161.70506795798428,
        "job_id": "review-arxiv-2607.08757",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 258560,
          "input_tokens": 301981,
          "output_tokens": 6703,
          "reasoning_output_tokens": 852
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 137.5594912499655,
        "job_id": "review-arxiv-2607.08733",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 198912,
          "input_tokens": 268709,
          "output_tokens": 5781,
          "reasoning_output_tokens": 1028
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 120.57299870811403,
        "job_id": "review-arxiv-2607.08535",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 75776,
          "input_tokens": 126433,
          "output_tokens": 4928,
          "reasoning_output_tokens": 804
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 109.13621195801534,
        "job_id": "review-arxiv-2607.08256",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 81664,
          "input_tokens": 99941,
          "output_tokens": 3964,
          "reasoning_output_tokens": 353
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 138.80925808288157,
        "job_id": "review-arxiv-2607.08625",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 307712,
          "input_tokens": 376224,
          "output_tokens": 5219,
          "reasoning_output_tokens": 537
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 117.20677079213783,
        "job_id": "review-arxiv-2607.08066",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 120320,
          "input_tokens": 155899,
          "output_tokens": 4424,
          "reasoning_output_tokens": 821
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 126.30077295796946,
        "job_id": "review-arxiv-2607.08077",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 285952,
          "input_tokens": 328078,
          "output_tokens": 5067,
          "reasoning_output_tokens": 583
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 133.0113777089864,
        "job_id": "review-arxiv-2607.08233",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 272896,
          "input_tokens": 328296,
          "output_tokens": 5541,
          "reasoning_output_tokens": 1011
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 131.99000033317134,
        "job_id": "review-arxiv-2607.08734",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 266240,
          "input_tokens": 305422,
          "output_tokens": 5264,
          "reasoning_output_tokens": 732
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 106.99189025000669,
        "job_id": "review-arxiv-2607.08003",
        "kind": "review",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "review",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 145664,
          "input_tokens": 184469,
          "output_tokens": 4123,
          "reasoning_output_tokens": 461
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 72.02384183299728,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-selection",
        "kind": "episode_selection",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "episode_selection",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 57499,
          "output_tokens": 2743,
          "reasoning_output_tokens": 717
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 32.14728583395481,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-memory-card-selection",
        "kind": "memory_card_selection",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "memory_card_selection",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 24320,
          "input_tokens": 50396,
          "output_tokens": 1084,
          "reasoning_output_tokens": 333
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 172.95128891710192,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-dossier",
        "kind": "source_dossier",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "source_dossier",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 26368,
          "input_tokens": 55864,
          "output_tokens": 7580,
          "reasoning_output_tokens": 540
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 135.09716283413582,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-research-ideas",
        "kind": "research_ideas",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "research_ideas",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 75473,
          "output_tokens": 4502,
          "reasoning_output_tokens": 2102
        },
        "usage_status": "captured"
      },
      {
        "agent": "codex",
        "elapsed_seconds": 46.63902000011876,
        "job_id": "episode-2026-07-10-01-frontier-ml-roundup-promote-memory",
        "kind": "promote_memory",
        "model": "gpt-5.6-sol",
        "returncode": 0,
        "run_id": "20260712T184722.226778Z-fc50fb84d95c",
        "stage": "promote_memory",
        "status": "executed",
        "usage": {
          "cached_input_tokens": 0,
          "input_tokens": 25625,
          "output_tokens": 1806,
          "reasoning_output_tokens": 374
        },
        "usage_status": "captured"
      }
    ],
    "missing_usage_call_count": 0,
    "reused_call_count": 0,
    "run_id": "20260712T184722.226778Z-fc50fb84d95c",
    "summary_path": "logs/agent-runs/20260712T184722.226778Z-fc50fb84d95c/summary.json",
    "token_usage_by_stage": {
      "candidate_shortlist": {
        "cached_input_tokens": 0,
        "input_tokens": 89147,
        "output_tokens": 2251,
        "reasoning_output_tokens": 441
      },
      "episode_selection": {
        "cached_input_tokens": 0,
        "input_tokens": 57499,
        "output_tokens": 2743,
        "reasoning_output_tokens": 717
      },
      "memory_card_selection": {
        "cached_input_tokens": 24320,
        "input_tokens": 50396,
        "output_tokens": 1084,
        "reasoning_output_tokens": 333
      },
      "promote_memory": {
        "cached_input_tokens": 0,
        "input_tokens": 25625,
        "output_tokens": 1806,
        "reasoning_output_tokens": 374
      },
      "research_ideas": {
        "cached_input_tokens": 0,
        "input_tokens": 75473,
        "output_tokens": 4502,
        "reasoning_output_tokens": 2102
      },
      "review": {
        "cached_input_tokens": 2013696,
        "input_tokens": 2475452,
        "output_tokens": 51014,
        "reasoning_output_tokens": 7182
      },
      "source_dossier": {
        "cached_input_tokens": 26368,
        "input_tokens": 55864,
        "output_tokens": 7580,
        "reasoning_output_tokens": 540
      }
    },
    "token_usage_totals": {
      "cached_input_tokens": 2064384,
      "input_tokens": 2829456,
      "output_tokens": 70980,
      "reasoning_output_tokens": 11689
    },
    "usage_log_path": "logs/agent-runs/20260712T184722.226778Z-fc50fb84d95c/usage.jsonl"
  }
}
```

## Human review

- Control vs historical reversals: []
- Control vs shuffled reversals: []
- Control vs historical same dossier argument: True
- Control vs shuffled same dossier argument: True

All paired verdicts preserve the same recommendation direction: strong or promising papers remain qualified recommendations, and weaker papers remain critique or replication candidates. The historical, control, and shuffled dossiers also retain the same central argument that evaluation depends on the independence and validity of the checker or arbiter. The control nevertheless recovers only 7 of 10 historical shortlist papers, below the preregistered 8-paper baseline threshold, so the large shuffled shortlist and episode differences cannot be attributed specifically to candidate order.
