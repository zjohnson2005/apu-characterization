> **DEBUG ONLY — NOT VALID EXPERIMENTAL DATA.** This artifact used a mock, scripted, or synthetic decision path (no live OpenAI agent). Use only to verify instrumentation and invariants. Do not cite in papers, slides, or findings. See VERIFIABLE_DATA.md.

# Concurrency sweep (c-ladder, remote search)

- audit pass: **YES**
- publishable_ok: **YES**
- platform: `linux`

## Configuration

- Backend: `scripted`
- Profile: `mixed` (payload: `locality_ablation`)
- Search locality: `remote`
- Levels (c = concurrent sessions = workers): `[1]`
- Levels completed: `[1]`
- Seeds per level: `[0, 1, 2, 3, 4]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 1 | 5 | 65.4 [18.2-129.0] | 22.30 [6.46-79.07] | 5.0 [3.7-6.0] | 14.6 [4.4-22.3] | 48.3 [32.7-62.4] | 61.9 [56.5-67.5] | 85.4 [77.7-95.6] | 4.8 [4.8-5.3] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **1**
- k_strict = 2.626 -> N_max counterfactual 2.6
- k_broad = 6.843 -> N_max counterfactual 6.8
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)


Full data: `latency_collapse_promo_s0.1389_c1.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2,3,4 --levels 1 --search-locality remote --llm-scale 0.1389 --stem latency_collapse_promo_s0.1389_c1 --no-anchor --instr-mode throttle --allow-dirty`
