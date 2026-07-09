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
| 10 | 3 | 153.2 [129.3-155.6] | 146.41 [83.40-164.81] | 1.1 [1.0-3.0] | 53.8 [44.9-57.3] | 17.5 [15.9-21.1] | 24.1 [22.0-28.0] | 26.3 [25.0-30.6] | 15.3 [14.5-21.2] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.318 -> N_max counterfactual 13.2
- k_broad = 1.357 -> N_max counterfactual 13.6
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=0: batch (workers=10): residual-provenance 247.3 ms (15.7% of batch host 1579.9 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=0: batch: RESIDUAL_UNATTRIBUTED category 247.3 ms (15.7% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch (workers=10): residual-provenance 308.0 ms (29.2% of batch host 1054.6 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch: RESIDUAL_UNATTRIBUTED category 308.0 ms (29.2% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=2: batch (workers=10): residual-provenance 303.8 ms (19.8% of batch host 1531.5 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=2: batch: RESIDUAL_UNATTRIBUTED category 303.8 ms (19.8% of batch host) exceeds 15% gate

Full data: `latency_collapse_s0.0278_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2 --levels 10 --search-locality remote --llm-scale 0.0278 --stem latency_collapse_s0.0278_c10 --no-anchor --instr-mode stripped --allow-dirty`
