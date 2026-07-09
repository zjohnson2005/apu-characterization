> **DEBUG ONLY — NOT VALID EXPERIMENTAL DATA.** This artifact used a mock, scripted, or synthetic decision path (no live OpenAI agent). Use only to verify instrumentation and invariants. Do not cite in papers, slides, or findings. See VERIFIABLE_DATA.md.

# Concurrency sweep (c-ladder, remote search)

- audit pass: **NO**
- publishable_ok: **NO**
- platform: `linux`

## Configuration

- Backend: `scripted`
- Profile: `mixed` (payload: `locality_ablation`)
- Search locality: `remote`
- Levels (c = concurrent sessions = workers): `[10]`
- Levels completed: `[10]`
- Seeds per level: `[0, 1, 2, 3, 4]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 10 | 5 | 131.6 [124.4-140.2] | 93.58 [93.42-96.08] | 2.5 [1.9-3.4] | 32.9 [29.1-41.4] | 21.4 [18.8-22.5] | 26.9 [23.6-28.0] | 50.1 [46.7-54.7] | 9.9 [6.1-12.2] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.368 -> N_max counterfactual 13.7
- k_broad = 2.004 -> N_max counterfactual 20.0
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=1: batch (workers=10): residual-provenance 212.0 ms (17.0% of batch host 1243.9 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch: RESIDUAL_UNATTRIBUTED category 212.0 ms (17.0% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=3: batch (workers=10): residual-provenance 227.5 ms (16.2% of batch host 1401.8 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=3: batch: RESIDUAL_UNATTRIBUTED category 227.5 ms (16.2% of batch host) exceeds 15% gate

Full data: `latency_collapse_promo_s0.1667_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2,3,4 --levels 10 --search-locality remote --llm-scale 0.1667 --stem latency_collapse_promo_s0.1667_c10 --no-anchor --instr-mode throttle --allow-dirty`
