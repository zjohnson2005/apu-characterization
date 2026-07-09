> **DEBUG ONLY — NOT VALID EXPERIMENTAL DATA.** This artifact used a mock, scripted, or synthetic decision path (no live OpenAI agent). Use only to verify instrumentation and invariants. Do not cite in papers, slides, or findings. See VERIFIABLE_DATA.md.

# Concurrency sweep (c-ladder, remote search)

- audit pass: **YES**
- publishable_ok: **YES**
- platform: `linux`

## Configuration

- Backend: `scripted`
- Profile: `mixed` (payload: `locality_ablation`)
- Search locality: `remote`
- Levels (c = concurrent sessions = workers): `[2, 3]`
- Levels completed: `[2, 3]`
- Seeds per level: `[0]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 2 | 1 (n=1!) | 983.1 [983.1-983.1] | 2.78 [2.78-2.78] | 4.0 [4.0-4.0] | 73.9 [73.9-73.9] | 3.6 [3.6-3.6] | 8.5 [8.5-8.5] | 26.3 [26.3-26.3] | 15.7 [15.7-15.7] | sweep run |
| 3 | 1 (n=1!) | 144.1 [144.1-144.1] | 202.14 [202.14-202.14] | n/a | 37.6 [37.6-37.6] | 7.3 [7.3-7.3] | 14.7 [14.7-14.7] | 63.8 [63.8-63.8] | 8.2 [8.2-8.2] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** not reached within the ladder
- N_max (measured): **3**
- k_strict = 1.172 -> N_max counterfactual 3.5
- k_broad = 2.763 -> N_max counterfactual 8.3
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)


Full data: `concurrency_sweep_mock_smoke.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0 --levels 2,3 --search-locality remote --llm-scale 0.01 --stem concurrency_sweep_mock_smoke --no-anchor --allow-dirty`
