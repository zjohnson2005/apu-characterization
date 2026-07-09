# Concurrency sweep report (c-ladder) [debug_only]

## Denominators (apply to every row below)

- platform: `Linux-6.18.33.2-microsoft-standard-WSL2-x86_64-with-glibc2.43`
- backend: `scripted`, model: scripted (synthetic LLM, debug only)
- search locality: `remote` (payload: `locality_ablation`)
- task sampling: with replacement from the 14-task main pool (mixed suite minus AH-01, MX-01), rng random.Random(f'sweep-{c}-{s}')
- instr_version: 3
- seeds per ladder level: `[0, 1, 2]`
- levels requested: `[25, 50, 100, 200, 400]`, completed: `[25, 50]`
- audit pass: **YES**, publishable_ok: **YES**

Level 1 is the ingested v3.1 replication anchor (10 sessions, workers=1, sequential, n=5 seeds); it is not rerun by the sweep.

## Headline results by level (median [IQR] over seeds)

| c | n seeds | sessions/batch | host CPU ms/session | throughput sess/min | util % | TOOL % | ORCH % | harness strict % | harness broad % | p99 turn ms | GC ms/sess | residual ms/sess | source |
|--:|--------:|---------------:|--------------------:|--------------------:|-------:|-------:|-------:|-----------------:|----------------:|------------:|-----------:|-----------------:|--------|
| 25 | 3 | 25 | 409.7 [326.7-512.3] | 191.81 [113.30-232.18] | 12.9 [9.4-17.9] | 4.9 [4.3-6.2] | 3.9 [3.7-4.9] | 4.7 [4.5-5.8] | 97.3 [95.5-97.5] | 432.1 [381.1-450.8] | 0.00 [0.00-0.83] | 0.00 [0.00-0.00] | sweep run |
| 50 | 3 | 50 | 840.7 [777.9-964.1] | 132.07 [117.10-141.49] | 24.0 [23.9-24.1] | 1.9 [1.6-2.3] | 1.5 [1.4-1.5] | 2.0 [1.8-2.0] | 98.5 [98.2-98.9] | 1126.0 [1064.9-1334.6] | 0.65 [0.33-0.91] | 0.00 [0.00-0.00] | sweep run |

Denominator definitions: host CPU ms = sum(session process_time) over the batch; pooled % = category CPU / batch host CPU; util % = median of 1 s psutil samples over the batch window; throughput = sessions / (batch wall / 60).

## Fitted trends and monotonicity

- **host CPU ms per session:** fitted slope +431.056 ms/session per doubling of c; monotonic across measured levels.
- **throughput:** fitted slope -59.741 sessions/min per doubling of c; monotonic beyond IQR, with within-noise wiggles.
  - deviation: c=25 -> c=50: throughput_sessions_per_min wiggled -59.74 (within previous level IQR 118.88)
- **harness strict share:** fitted slope -2.734 % of host CPU per doubling of c; NOT monotonic: at least one level breaks the trend beyond IQR, so no monotonic-scaling claim is made.
  - deviation: c=25 -> c=50: pooled_harness_strict_pct moved -2.73 against the trend, beyond the previous level IQR (1.30)
- **p99 turn-transition latency:** fitted slope +693.848 ms per doubling of c; monotonic across measured levels.

## Saturation and capacity (B3)

Saturation criterion: median CPU utilization over the batch window > 85% (CPU-bound), or throughput (sessions/min) stops increasing vs the previous level. On `--backend openai` with low host util, a throughput stall is labeled **rate-limit / external-bound** — not CPU saturation.
- **tripped at level 50:** throughput 132.07 sessions/min did not increase vs previous level (191.81 sessions/min); host util 12.9% — coordination / soft saturation (not CPU-bound; re-run with --saturate-on-cpu-only to continue toward util >85%)
- binding constraint: **coordination_soft**
- **NOT quotable as CPU-bound N_max/k** — see caveat below; run the scripted mock-saturation arm for a host-CPU ceiling.
- N_max (measured): **25** (rate-limit plateau; do not cite as CPU N_max)
- harness_strict fraction at N_max: 4.7% -> k_strict = 1.049, N_max counterfactual = 26.2 *(analytical only; not CPU-bound)*
- harness_broad fraction at N_max: 97.3% -> k_broad = 37.663, N_max counterfactual = 941.6 *(analytical only; not CPU-bound)*
- host CPU ms/session measured 409.7, strict removed 390.4, broad removed 10.9
- formula: k = 1 / (1 - f), f = pooled harness fraction of host CPU at N_max; N_max_counterfactual = N_max_measured * k (applied to CPU-bound headroom)
- **caveat:** N_max / k are NOT quotable as CPU saturation: throughput collapsed while host util stayed at ~12.9% (<85%). Soft coordination saturation. Re-run mock arm with --saturate-on-cpu-only and denser levels (50..500) to reach a true CPU peg.

## Audit

- violations: 0, warnings: 7
- warn: concurrent batch (workers=25): per-session residual checks waived; batch-level gate on batch_process_cpu_ns applies
- warn: FO-01: remote-tool I/O % of wall is 203.8% (>100%) — HTTP_CLIENT wall includes mock search/retrieve waits concurrent with session clock; not an additive partition
- warn: FO-01: remote-tool I/O % of wall is 133.4% (>100%) — HTTP_CLIENT wall includes mock search/retrieve waits concurrent with session clock; not an additive partition
- warn: SH-01: remote-tool I/O % of wall is 255.4% (>100%) — HTTP_CLIENT wall includes mock search/retrieve waits concurrent with session clock; not an additive partition
- warn: FO-01: remote-tool I/O % of wall is 223.9% (>100%) — HTTP_CLIENT wall includes mock search/retrieve waits concurrent with session clock; not an additive partition
- ... and 2 more warnings

Source artifact: `concurrency_sweep.json` (generated 2026-07-09T00:04:27.030904+00:00)
Reproduce: `python -m apu_characterization.experiments.concurrency_sweep --backend scripted --profile mixed --seeds 0,1,2 --levels 25,50,100,200,400 --search-locality remote --llm-scale 0.01 --stem concurrency_sweep_mock --no-anchor --allow-dirty`
