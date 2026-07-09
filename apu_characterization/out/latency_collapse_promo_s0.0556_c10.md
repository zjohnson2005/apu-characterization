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
| 10 | 5 | 125.2 [119.9-150.2] | 134.06 [132.00-154.12] | 2.5 [1.9-3.9] | 33.0 [32.6-41.8] | 22.2 [19.8-22.6] | 27.5 [24.7-28.2] | 52.5 [46.3-53.3] | 11.3 [10.0-25.8] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.379 -> N_max counterfactual 13.8
- k_broad = 2.107 -> N_max counterfactual 21.1
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=1: SW-01 (agent_4): category CPU sum 49.7 ms exceeds instrumented 19.1 ms (slack 15.6 ms)
- **VIOLATION:** workers=10 seed=3: RE-01 (agent_5): category CPU sum 50.2 ms exceeds instrumented 19.2 ms (slack 15.6 ms)

Full data: `latency_collapse_promo_s0.0556_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2,3,4 --levels 10 --search-locality remote --llm-scale 0.0556 --stem latency_collapse_promo_s0.0556_c10 --no-anchor --instr-mode throttle --allow-dirty`
