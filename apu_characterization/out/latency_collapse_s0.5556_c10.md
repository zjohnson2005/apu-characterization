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
- Seeds per level: `[0, 1, 2]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 10 | 3 | 154.1 [136.8-162.3] | 40.22 [27.01-43.49] | 2.0 [1.5-3.2] | 52.1 [42.1-55.1] | 20.6 [18.4-24.8] | 24.9 [22.6-29.7] | 28.0 [26.2-33.0] | 5.5 [5.1-5.9] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.332 -> N_max counterfactual 13.3
- k_broad = 1.390 -> N_max counterfactual 13.9
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=0: batch (workers=10): residual-provenance 271.7 ms (17.6% of batch host 1541.0 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=0: batch: RESIDUAL_UNATTRIBUTED category 271.7 ms (17.6% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch (workers=10): residual-provenance 356.8 ms (29.8% of batch host 1195.7 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch: RESIDUAL_UNATTRIBUTED category 356.8 ms (29.8% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=2: batch (workers=10): residual-provenance 338.1 ms (19.8% of batch host 1706.0 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=2: batch: RESIDUAL_UNATTRIBUTED category 338.1 ms (19.8% of batch host) exceeds 15% gate

Full data: `latency_collapse_s0.5556_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2 --levels 10 --search-locality remote --llm-scale 0.5556 --stem latency_collapse_s0.5556_c10 --no-anchor --instr-mode stripped --allow-dirty`
