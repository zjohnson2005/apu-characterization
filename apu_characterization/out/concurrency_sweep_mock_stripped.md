> **DEBUG ONLY — NOT VALID EXPERIMENTAL DATA.** This artifact used a mock, scripted, or synthetic decision path (no live OpenAI agent). Use only to verify instrumentation and invariants. Do not cite in papers, slides, or findings. See VERIFIABLE_DATA.md.

# Concurrency sweep (c-ladder, remote search)

- audit pass: **NO**
- publishable_ok: **NO**
- platform: `linux`

## Configuration

- Backend: `scripted`
- Profile: `mixed` (payload: `locality_ablation`)
- Search locality: `remote`
- Levels (c = concurrent sessions = workers): `[100]`
- Levels completed: `[100]`
- Seeds per level: `[0]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 100 | 1 (n=1!) | 86.2 [86.2-86.2] | 136.32 [136.32-136.32] | 4.9 [4.9-4.9] | 44.3 [44.3-44.3] | 23.6 [23.6-23.6] | 28.6 [28.6-28.6] | 31.2 [31.2-31.2] | 639.4 [639.4-639.4] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **100**
- k_strict = 1.400 -> N_max counterfactual 140.0
- k_broad = 1.454 -> N_max counterfactual 145.4
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)

- **VIOLATION:** workers=100 seed=0: batch (workers=100): residual-provenance 2091.8 ms (24.3% of batch host 8621.4 ms) exceeds 15% gate
- **VIOLATION:** workers=100 seed=0: batch: RESIDUAL_UNATTRIBUTED category 2091.8 ms (24.3% of batch host) exceeds 15% gate

Full data: `concurrency_sweep_mock_stripped.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0 --levels 100 --search-locality remote --llm-scale 0.01 --stem concurrency_sweep_mock_stripped --no-anchor --instr-mode stripped --allow-dirty`
