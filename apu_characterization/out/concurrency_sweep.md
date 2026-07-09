> **Publishable run.** Live OpenAI API agent decisions (`--backend openai`), real open-source tool bodies, audit PASS, Linux-resolution platform (or replication n≥5). Numbers may be used in research outputs subject to denominators and deployment caveats in VERIFIABLE_DATA.md and ATTRIBUTION.md.

# Concurrency sweep (c-ladder, remote search)

- audit pass: **YES**
- publishable_ok: **YES**
- platform: `linux`

## Configuration

- Backend: `openai`
- Profile: `mixed` (payload: `locality_ablation`)
- Search locality: `remote`
- Levels (c = concurrent sessions = workers): `[5, 10, 25, 50, 100]`
- Levels completed: `[5, 10, 25, 50]`
- Seeds per level: `[0, 1, 2]`
- Task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3

**Anchor note:** level 1 is ingested from the v3.1 replication (10 sessions, workers=1, sequential; n=5 seeds), not rerun. Marked `source: v3.1 replication (ingested anchor)`.

## Results by level (median [IQR] over seeds)

| c | n | host CPU ms/session | throughput (sess/min) | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | source |
|--:|--:|--------------------:|----------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|--------|
| 1 | 5 | 206.7 [160.7-220.7] | 3.46 [3.20-6.21] | n/a | 20.5 [17.1-27.3] | 29.5 [27.1-29.8] | 36.4 [34.0-43.7] | 71.7 [64.1-82.3] | n/a | v3.1 replication (ingested anchor) |
| 5 | 3 | 269.8 [255.5-641.0] | 11.78 [7.62-19.55] | 0.7 [0.6-2.6] | 17.3 [12.0-27.2] | 8.6 [5.1-19.5] | 17.7 [10.3-29.9] | 81.2 [73.1-82.4] | 61.5 [35.1-74.0] | sweep run |
| 10 | 3 | 196.0 [163.8-206.4] | 36.34 [22.35-37.43] | 0.9 [0.7-0.9] | 27.6 [20.0-29.6] | 12.7 [11.4-20.1] | 15.7 [14.5-28.6] | 69.9 [66.6-76.7] | 12.1 [11.4-50.8] | sweep run |
| 25 | 3 | 188.5 [158.8-424.3] | 37.80 [24.76-42.41] | 1.4 [1.4-2.8] | 14.0 [13.1-16.0] | 7.5 [5.3-9.2] | 14.8 [9.7-15.5] | 74.3 [72.9-80.6] | 54.0 [34.7-299.7] | sweep run |
| 50 | 3 | 276.6 [254.5-311.6] | 18.36 [16.89-19.30] | 0.9 [0.9-2.3] | 12.9 [12.3-13.1] | 9.2 [7.4-9.2] | 15.4 [12.5-15.9] | 84.5 [81.9-85.4] | 38.9 [38.7-44.0] | sweep run |

Denominators: c=1 host CPU ms/session = batch host / 10 (sequential sessions); c>1 = batch process_time delta / c (not sum of overlapping session clocks). Pooled % = category CPU / batch host CPU. util % = 1 s psutil samples over the batch window.

## Saturation and capacity (B3)

- **saturation:** level 50: throughput 18.36 sessions/min did not increase vs previous level (36.34 sessions/min)
- N_max (measured): **25**
- k_strict = 1.174 -> N_max counterfactual 29.3
- k_broad = 3.890 -> N_max counterfactual 97.2
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)


Full data: `concurrency_sweep.json`
Report: `concurrency_sweep_report.md` (tools/sweep_report.py)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend openai --profile mixed --seeds 0,1,2 --levels 5,10,25,50,100 --search-locality remote --allow-dirty`
