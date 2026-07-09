# Concurrency sweep report (c-ladder) [publishable]

## Denominators (apply to every row below)

- platform: `Linux-6.18.33.2-microsoft-standard-WSL2-x86_64-with-glibc2.43`
- backend: `openai`, model: gpt-4o-mini
- search locality: `remote` (payload: `locality_ablation`)
- task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3
- seeds per ladder level: `[0, 1, 2]`
- levels requested: `[5, 10, 25, 50, 100]`, completed: `[5, 10, 25, 50]`
- audit pass: **YES**, publishable_ok: **YES**

Level 1 is the ingested v3.1 replication anchor (10 sessions, workers=1, sequential, n=5 seeds); it is not rerun by the sweep.

## Headline results by level (median [IQR] over seeds)

| c | n seeds | sessions/batch | host CPU ms/session | throughput sess/min | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | GC ms/sess | residual ms/sess | source |
|--:|--------:|---------------:|--------------------:|--------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|-----------:|-----------------:|--------|
| 1 | 5 | 10 | 206.7 [160.7-220.7] | 3.46 [3.20-6.21] | n/a | 20.5 [17.1-27.3] | 29.5 [27.1-29.8] | 36.4 [34.0-43.7] | 71.7 [64.1-82.3] | n/a | n/a | n/a | v3.1 replication (ingested anchor) |
| 5 | 3 | 5 | 269.8 [255.5-641.0] | 11.78 [7.62-19.55] | 0.7 [0.6-2.6] | 17.3 [12.0-27.2] | 8.6 [5.1-19.5] | 17.7 [10.3-29.9] | 81.2 [73.1-82.4] | 61.5 [35.1-74.0] | 2.06 [1.03-9.30] | 0.00 [0.00-0.00] | sweep run |
| 10 | 3 | 10 | 196.0 [163.8-206.4] | 36.34 [22.35-37.43] | 0.9 [0.7-0.9] | 27.6 [20.0-29.6] | 12.7 [11.4-20.1] | 15.7 [14.5-28.6] | 69.9 [66.6-76.7] | 12.1 [11.4-50.8] | 0.01 [0.01-5.08] | 0.00 [0.00-0.00] | sweep run |
| 25 | 3 | 25 | 188.5 [158.8-424.3] | 37.80 [24.76-42.41] | 1.4 [1.4-2.8] | 14.0 [13.1-16.0] | 7.5 [5.3-9.2] | 14.8 [9.7-15.5] | 74.3 [72.9-80.6] | 54.0 [34.7-299.7] | 0.01 [0.00-3.53] | 0.00 [0.00-0.00] | sweep run |
| 50 | 3 | 50 | 276.6 [254.5-311.6] | 18.36 [16.89-19.30] | 0.9 [0.9-2.3] | 12.9 [12.3-13.1] | 9.2 [7.4-9.2] | 15.4 [12.5-15.9] | 84.5 [81.9-85.4] | 38.9 [38.7-44.0] | 2.33 [1.17-6.60] | 0.00 [0.00-0.00] | sweep run |

Denominator definitions: host CPU ms = sum(session process_time) over the batch; pooled % = category CPU / batch host CPU; util % = median of 1 s psutil samples over the batch window; throughput = sessions / (batch wall / 60).

## Fitted trends and monotonicity

- **host CPU ms per session:** fitted slope +4.675 ms/session per doubling of c; monotonic beyond IQR, with within-noise wiggles.
  - deviation: c=5 -> c=10: host_cpu_ms_per_session wiggled -73.77 (within previous level IQR 385.54)
  - deviation: c=10 -> c=25: host_cpu_ms_per_session wiggled -7.55 (within previous level IQR 42.65)
- **throughput:** fitted slope +4.399 sessions/min per doubling of c; NOT monotonic: at least one level breaks the trend beyond IQR, so no monotonic-scaling claim is made.
  - deviation: c=25 -> c=50: throughput_sessions_per_min moved -19.43 against the trend, beyond the previous level IQR (17.65)
- **harness strict share:** fitted slope -3.655 % of host CPU per doubling of c; NOT monotonic: at least one level breaks the trend beyond IQR, so no monotonic-scaling claim is made.
  - deviation: c=1 -> c=5: pooled_harness_strict_pct moved -18.73 against the trend, beyond the previous level IQR (9.71)
  - deviation: c=5 -> c=10: pooled_harness_strict_pct wiggled -2.05 (within previous level IQR 19.64)
  - deviation: c=10 -> c=25: pooled_harness_strict_pct wiggled -0.85 (within previous level IQR 14.11)
- **p99 turn-transition latency:** fitted slope -1.536 ms per doubling of c; NOT monotonic: at least one level breaks the trend beyond IQR, so no monotonic-scaling claim is made.
  - deviation: c=5 -> c=10: turn_transition_p99_ms moved -49.38 against the trend, beyond the previous level IQR (38.86)
  - deviation: c=25 -> c=50: turn_transition_p99_ms wiggled -15.07 (within previous level IQR 264.94)

## Saturation and capacity (B3)

Saturation criterion: median CPU utilization over the batch window > 85% (CPU-bound), or throughput (sessions/min) stops increasing vs the previous level. On `--backend openai` with low host util, a throughput stall is labeled **rate-limit / external-bound** — not CPU saturation.
- **tripped at level 50:** throughput 18.36 sessions/min did not increase vs previous level (36.34 sessions/min); host util low — rate-limit / external-bound (not CPU saturation)
- binding constraint: **rate_limit**
- **NOT quotable as CPU-bound N_max/k** — see caveat below; run the scripted mock-saturation arm for a host-CPU ceiling.
- N_max (measured): **25** (rate-limit plateau; do not cite as CPU N_max)
- harness_strict fraction at N_max: 14.8% -> k_strict = 1.174, N_max counterfactual = 29.3 *(analytical only; not CPU-bound)*
- harness_broad fraction at N_max: 74.3% -> k_broad = 3.890, N_max counterfactual = 97.2 *(analytical only; not CPU-bound)*
- host CPU ms/session measured 188.5, strict removed 160.6, broad removed 48.5
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)
- **caveat:** N_max / k are NOT quotable as CPU saturation: ladder stopped on throughput stall with low host util (rate-limit / external bound). Run the scripted mock-saturation arm for a CPU-bound N_max.

## Audit

- violations: 0, warnings: 150
- warn: concurrent batch (workers=5): per-session residual checks waived; batch-level gate on batch_process_cpu_ns applies
- warn: FO-01: remote-tool I/O % of wall is 135.6% (>100%) — HTTP_CLIENT wall includes mock search/retrieve waits concurrent with session clock; not an additive partition
- warn: SH-01: LLM I/O % of wall is 192.9% (>100%) — CLIENT_HTTP wall can overlap session clock; not an additive partition (see wall integrity table)
- warn: SH-01: remote-tool I/O % of wall is 227.8% (>100%) — HTTP_CLIENT wall includes mock search/retrieve waits concurrent with session clock; not an additive partition
- warn: Single-seed run (n=1); replication requires n≥5 seeds with medians and IQR before headline numbers are quotable
- ... and 145 more warnings

Source artifact: `concurrency_sweep.json` (generated 2026-07-08T20:50:19.399389+00:00)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend openai --profile mixed --seeds 0,1,2 --levels 5,10,25,50,100 --search-locality remote --allow-dirty`
