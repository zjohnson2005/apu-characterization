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
| 10 | 5 | 121.8 [111.8-121.9] | 156.39 [156.27-199.54] | 1.9 [1.5-4.5] | 33.4 [31.3-42.1] | 26.1 [22.3-27.3] | 32.0 [27.3-32.5] | 53.6 [46.7-55.3] | 27.1 [24.2-42.9] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **10**
- k_strict = 1.471 -> N_max counterfactual 14.7
- k_broad = 2.153 -> N_max counterfactual 21.5
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=10 seed=3: batch (workers=10): residual-provenance 184.1 ms (15.1% of batch host 1217.7 ms) exceeds 15% gate
- **VIOLATION:** workers=10 seed=3: batch: RESIDUAL_UNATTRIBUTED category 184.1 ms (15.1% of batch host) exceeds 15% gate

Full data: `latency_collapse_promo_s0.0111_c10.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2,3,4 --levels 10 --search-locality remote --llm-scale 0.0111 --stem latency_collapse_promo_s0.0111_c10 --no-anchor --instr-mode throttle --allow-dirty`
