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
| 10 | 5 | 133.8 [123.4-146.0] | 12.52 [10.29-12.80] | 0.3 [0.3-0.4] | 34.3 [31.0-37.8] | 18.0 [17.4-18.9] | 23.0 [22.9-24.5] | 48.7 [48.6-53.4] | 6.1 [5.8-6.4] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.299 -> N_max counterfactual 13.0
- k_broad = 1.950 -> N_max counterfactual 19.5
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=1: batch (workers=10): residual-provenance 210.7 ms (17.1% of batch host 1234.2 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch: RESIDUAL_UNATTRIBUTED category 210.7 ms (17.1% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=3: batch (workers=10): residual-provenance 266.3 ms (17.6% of batch host 1511.1 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=3: batch: RESIDUAL_UNATTRIBUTED category 266.3 ms (17.6% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=4: batch (workers=10): residual-provenance 140.0 ms (15.6% of batch host 898.3 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=4: batch: RESIDUAL_UNATTRIBUTED category 140.0 ms (15.6% of batch host) exceeds 15% gate

Full data: `latency_collapse_promo_s2.2222_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2,3,4 --levels 10 --search-locality remote --llm-scale 2.2222 --stem latency_collapse_promo_s2.2222_c10 --no-anchor --instr-mode throttle --allow-dirty`
