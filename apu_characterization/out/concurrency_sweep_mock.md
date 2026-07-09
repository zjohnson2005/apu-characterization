> **DEBUG ONLY — NOT VALID EXPERIMENTAL DATA.** This artifact used a mock, scripted, or synthetic decision path (no live OpenAI agent). Use only to verify instrumentation and invariants. Do not cite in papers, slides, or findings. See VERIFIABLE_DATA.md.

# Concurrency sweep (c-ladder, remote search)

- audit pass: **YES**
- publishable_ok: **YES**
- platform: `linux`

## Configuration

- Backend: `scripted`
- Profile: `mixed` (payload: `locality_ablation`)
- Search locality: `remote`
- Levels (c = concurrent sessions = workers): `[25, 50, 100, 200, 400]`
- Levels completed: `[25, 50]`
- Seeds per level: `[0, 1, 2]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 25 | 3 | 409.7 [326.7-512.3] | 191.81 [113.30-232.18] | 12.9 [9.4-17.9] | 4.9 [4.3-6.2] | 3.9 [3.7-4.9] | 4.7 [4.5-5.8] | 97.3 [95.5-97.5] | 432.1 [381.1-450.8] | sweep run |
| 50 | 3 | 840.7 [777.9-964.1] | 132.07 [117.10-141.49] | 24.0 [23.9-24.1] | 1.9 [1.6-2.3] | 1.5 [1.4-1.5] | 2.0 [1.8-2.0] | 98.5 [98.2-98.9] | 1126.0 [1064.9-1334.6] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** level 50: throughput 132.07 sessions/min did not increase vs previous level (191.81 sessions/min)
- N_max (measured): **25**
- k_strict = 1.049 -> N_max counterfactual 26.2
- k_broad = 37.663 -> N_max counterfactual 941.6
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)


Full data: `concurrency_sweep_mock.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2 --levels 25,50,100,200,400 --search-locality remote --llm-scale 0.01 --stem concurrency_sweep_mock --no-anchor --allow-dirty`
