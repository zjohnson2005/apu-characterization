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
| 10 | 3 | 125.8 [101.8-134.5] | 10.29 [9.97-11.55] | 0.3 [0.2-0.3] | 39.2 [35.4-43.8] | 25.0 [22.7-26.3] | 30.2 [27.8-31.9] | 33.6 [31.7-35.5] | 7.8 [6.6-9.7] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.433 -> N_max counterfactual 14.3
- k_broad = 1.507 -> N_max counterfactual 15.1
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=0: batch (workers=10): residual-provenance 169.4 ms (21.8% of batch host 777.4 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=0: batch: RESIDUAL_UNATTRIBUTED category 169.4 ms (21.8% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch (workers=10): residual-provenance 391.8 ms (31.1% of batch host 1258.1 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=1: batch: RESIDUAL_UNATTRIBUTED category 391.8 ms (31.1% of batch host) exceeds 15% gate
- **VIOLATION:** workers=10 seed=2: batch (workers=10): residual-provenance 388.2 ms (27.1% of batch host 1432.1 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=2: batch: RESIDUAL_UNATTRIBUTED category 388.2 ms (27.1% of batch host) exceeds 15% gate

Full data: `latency_collapse_s2.2222_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2 --levels 10 --search-locality remote --llm-scale 2.2222 --stem latency_collapse_s2.2222_c10 --no-anchor --instr-mode stripped --allow-dirty`
