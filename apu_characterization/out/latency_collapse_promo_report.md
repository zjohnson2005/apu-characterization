> **DEBUG ONLY (scripted mock LLM, NOT publishable).** Synthetic lognormal LLM sleeps (sigma fixed at 0.6); no live API. Never quote these numbers as CPU shares or production latency.

# Latency-collapse sweep (mock, instr_mode=throttle)

Arm: mock-latency-sweep, seeded lognormal LLM (sigma 0.6), throttle instrumentation (9.6 percent residual tax at c=100 vs stripped), audit-gated, n=5

Fixed task suite (14-task main pool, remote search, mixed profile), llm-scale swept so the nominal median LLM latency covers ~4000 -> 20 ms. Per-thread schedstat bookkeeping is off under stripped (and end-of-session only under throttle); the c=100 observer-effect tax was ~93% under full mode and ~9.6% under throttle vs stripped (state in captions).

- median LLM latency (nominal) = 1800 ms x llm-scale (profiles pin `llm_median_s = 1.8` for most tasks; per-call sleep is `lognormvariate(log(median), 0.6)`, so the mean is ~1.20x the median).
- turn-transition p50/p99 = `llm_response_to_tool_entry` wall latency; the mock LLM sleep is excluded (harness-on-critical-path metric).
- LLM calls/session ~= turn transitions + 1 (final response has no tool).
- **process CPU/turn** = batch host CPU / total LLM calls (includes tool bodies, upper bound on the software floor).
- **harness_strict/turn** = (ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION) / total LLM calls (timer-booked harness only, lower bound; TOOL_COMPUTE excluded).
- share of turn cycle = cpu_per_turn / (LLM median wait + cpu_per_turn).
- audit column = per-(scale,c) cells passing the residual-provenance audit gate, over seeds (n_pass/n_seeds).
- **Crossover X is reported as a range** [strict, process], not a single number, because whole-process CPU overstates pure harness cost. The crossover headline is computed from c=1 cells only (see the limitation below).

**Category-attribution limitation (Track A decision):** Per-session category attribution is reliable at c=1. At c>1, overlapping session clocks produce a structural batch-level reconcile gap that inflates residual (observed: 3/5 seeds at the 4000ms/c=10 cell, 15.6-17.6% vs the 15% gate). This is not fixed by rerunning. Category-level claims (per-stage ms/turn, harness_strict/process bands) are therefore drawn from c=1 only; c=10 is used for wall-axis metrics (p99, throughput) which do not require category attribution.

## c = 1 (sessions = workers = 1)

| LLM median ms | scale | n | audit | throughput (sess/min) | wall s/sess | host CPU ms/sess | turn p50 ms | turn p99 ms | turns/s/sess | process ms/turn | process share | strict ms/turn | strict share | TOOL % |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 4000 | 2.2222 | 5 | 5/5 | 1.64 | 29.75 | 96.0 | 4.46 | 5.32 | 0.174 | 16.00 | 0.4% | 6.97 | 0.2% | 15.0 |
| 1000 | 0.5556 | 5 | 5/5 | 6.34 | 8.00 | 71.5 | 4.17 | 4.42 | 0.635 | 11.92 | 1.2% | 5.96 | 0.6% | 14.6 |
| 300 | 0.1667 | 5 | 5/5 | 19.06 | 2.71 | 70.8 | 4.29 | 4.91 | 1.914 | 11.79 | 3.8% | 6.33 | 2.1% | 17.9 |
| 250 | 0.1389 | 5 | 5/5 | 22.30 | 2.33 | 65.4 | 4.22 | 4.85 | 2.241 | 10.89 | 4.2% | 6.17 | 2.4% | 14.6 |
| 100 | 0.0556 | 5 | 5/5 | 45.64 | 1.06 | 61.4 | 2.04 | 3.64 | 4.590 | 10.23 | 9.3% | 4.12 | 4.0% | 18.6 |
| 50 | 0.0278 | 5 | 5/5 | 67.26 | 0.88 | 74.2 | 4.08 | 5.22 | 5.270 | 12.37 | 19.8% | 6.85 | 12.0% | 21.2 |
| 20 | 0.0111 | 5 | 5/5 | 101.44 | 0.58 | 63.9 | 2.88 | 3.37 | 6.410 | 10.64 | 34.8% | 4.61 | 18.8% | 21.1 |

- **Crossover X range (cpu/turn >= LLM median wait, c=1 only): 6.2-11.8 ms**
  - harness_strict (lower): 6.2 ms (harness_strict_ms_per_turn < LLM wait at every measured scale (smallest median 20 ms); crossover below the sweep, extrapolated X ~= harness_strict_ms_per_turn ~= 6.2 ms)
  - process CPU (upper): 11.8 ms (process_cpu_ms_per_turn < LLM wait at every measured scale (smallest median 20 ms); crossover below the sweep, extrapolated X ~= process_cpu_ms_per_turn ~= 11.8 ms)
- **Primary process band (c=1, local retrieve): 10.2-16.0 ms/turn** (min-max of per-scale medians of process CPU/turn).
- **Corrected process band (remote retrieval): 4.2-11.9 ms/turn**, from re-taking the per-scale medians after substituting each retrieve-drawing seed's process ms/turn with its measured remote counterpart (2 seed-cells measured directly) or its own matched-pair delta median floored at strict (5 seed-cells). Matched-pair delta medians and ranges are in the retrieve-locality section.
- NOTE (do not naively shift the band): the pooled matched-pair process delta is -87.14 ms/turn median (range -115.81 to -9.28, n=6), but those pairs exist only for retrieve-drawing task draws, whose local process ms/turn is far above the band. Subtracting that median from the band itself would produce a negative (meaningless) band; the corrected band above substitutes per seed instead. The strict lower bound is unaffected by retrieve locality.

### Per-category ms/turn, c = 1 (Track B derivation input; median over seeds)

| category ms/turn | 4000 ms | 1000 ms | 300 ms | 250 ms | 100 ms | 50 ms | 20 ms |
|---|--:|--:|--:|--:|--:|--:|--:|
| FRAMEWORK | 2.812 | 2.759 | 3.101 | 2.990 | 2.562 | 3.058 | 2.694 |
| GC | 0.002 | 0.002 | 0.001 | 0.001 | 0.001 | 0.003 | 0.001 |
| HTTP_CLIENT | 0.060 | 0.051 | 0.080 | 0.063 | 0.043 | 0.056 | 0.062 |
| ORCH_DISPATCH | 3.290 | 2.926 | 2.613 | 2.583 | 1.843 | 2.610 | 1.864 |
| ORCH_SETUP | 3.855 | 3.512 | 2.958 | 4.415 | 2.043 | 2.488 | 2.329 |
| RESIDUAL_UNATTRIBUTED | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| SERIALIZATION | 0.025 | 0.024 | 0.022 | 0.020 | 0.015 | 0.026 | 0.023 |
| THREADPOOL | 2.471 | 0.629 | 0.463 | 0.139 | 0.108 | 0.220 | 0.114 |
| TOKENIZATION | 1.033 | 0.975 | 1.108 | 0.870 | 0.548 | 0.899 | 0.568 |
| TOOL_COMPUTE | 3.363 | 3.156 | 3.812 | 3.672 | 4.592 | 4.308 | 4.081 |
| (harness_strict = ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION) | 6.974 | 5.961 | 6.334 | 6.168 | 4.118 | 6.846 | 4.613 |
| (process total) | 15.997 | 11.918 | 11.795 | 10.895 | 10.226 | 12.369 | 10.642 |

## c = 10 (sessions = workers = 10); wall-axis metrics ONLY

This section intentionally carries only wall-axis metrics (throughput, wall/session, turns/s/session, turn p50/p99), which feed F-B and need no category attribution. Per-category ms/turn, strict/process rollups, and the crossover fit are c=1-only (see the limitation above). The audit column stays: the 15% residual gate is unchanged and c>1 FAILs are recorded FAILs (structural reconcile gap of overlapping session clocks, not noise).

| LLM median ms | scale | n | audit | throughput (sess/min) | wall s/sess | turn p50 ms | turn p99 ms | turns/s/sess |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 4000 | 2.2222 | 5 | 2/5 | 12.52 | 23.33 | 3.91 | 6.08 | 0.272 |
| 1000 | 0.5556 | 5 | 3/5 | 46.42 | 6.15 | 4.23 | 8.90 | 1.046 |
| 300 | 0.1667 | 5 | 3/5 | 93.58 | 2.11 | 3.97 | 9.93 | 2.920 |
| 250 | 0.1389 | 5 | 3/5 | 101.40 | 1.80 | 3.94 | 7.47 | 3.343 |
| 100 | 0.0556 | 5 | 3/5 | 134.06 | 0.99 | 3.98 | 11.25 | 6.161 |
| 50 | 0.0278 | 5 | 4/5 | 147.63 | 0.68 | 4.08 | 22.21 | 8.787 |
| 20 | 0.0111 | 5 | 4/5 | 156.39 | 0.58 | 3.87 | 27.11 | 9.709 |

## c=1 residual/audit status (A3 gate input; gate = 15% batch residual, unchanged)

| LLM median ms | scale | cell | seed | audit | residual % |
|--:|--:|---|--:|---|--:|
| 4000 | 2.2222 | primary | 0 | PASS | 0.000 |
| 4000 | 2.2222 | primary | 1 | PASS | 0.000 |
| 4000 | 2.2222 | primary | 2 | PASS | 0.364 |
| 4000 | 2.2222 | primary | 3 | PASS | 0.000 |
| 4000 | 2.2222 | primary | 4 | PASS | 0.000 |
| 1000 | 0.5556 | primary | 0 | PASS | 0.000 |
| 1000 | 0.5556 | primary | 1 | PASS | 5.235 |
| 1000 | 0.5556 | primary | 2 | PASS | 0.027 |
| 1000 | 0.5556 | primary | 3 | PASS | 0.000 |
| 1000 | 0.5556 | primary | 4 | PASS | 0.000 |
| 1000 | 0.5556 | seed extension | 5 | PASS | 0.000 |
| 1000 | 0.5556 | seed extension | 7 | PASS | 7.100 |
| 300 | 0.1667 | primary | 0 | PASS | 0.000 |
| 300 | 0.1667 | primary | 1 | PASS | 0.000 |
| 300 | 0.1667 | primary | 2 | PASS | 1.830 |
| 300 | 0.1667 | primary | 3 | PASS | 0.000 |
| 300 | 0.1667 | primary | 4 | PASS | 0.000 |
| 250 | 0.1389 | primary | 0 | PASS | 0.000 |
| 250 | 0.1389 | primary | 1 | PASS | 0.000 |
| 250 | 0.1389 | primary | 2 | PASS | 0.246 |
| 250 | 0.1389 | primary | 3 | PASS | 0.000 |
| 250 | 0.1389 | primary | 4 | PASS | 0.000 |
| 100 | 0.0556 | primary | 0 | PASS | 0.192 |
| 100 | 0.0556 | primary | 1 | PASS | 5.827 |
| 100 | 0.0556 | primary | 2 | PASS | 0.000 |
| 100 | 0.0556 | primary | 3 | PASS | 0.000 |
| 100 | 0.0556 | primary | 4 | PASS | 0.000 |
| 50 | 0.0278 | primary | 0 | PASS | 0.000 |
| 50 | 0.0278 | primary | 1 | PASS | 0.000 |
| 50 | 0.0278 | primary | 2 | PASS | 0.292 |
| 50 | 0.0278 | primary | 3 | PASS | 0.000 |
| 50 | 0.0278 | primary | 4 | PASS | 0.000 |
| 50 | 0.0278 | seed extension | 5 | PASS | 0.000 |
| 50 | 0.0278 | seed extension | 7 | PASS | 3.655 |
| 20 | 0.0111 | primary | 0 | PASS | 0.000 |
| 20 | 0.0111 | primary | 1 | PASS | 2.541 |
| 20 | 0.0111 | primary | 2 | PASS | 0.000 |
| 20 | 0.0111 | primary | 3 | PASS | 0.000 |
| 20 | 0.0111 | primary | 4 | PASS | 0.000 |

All 39/39 c=1 cells PASS the 15% residual gate. Category-level claims (per-stage ms/turn, strict/process bands, crossover) rest on these cells only.

## Retrieve-locality variant (mock-remote retrieve, matched pairs)

Retrieve swapped to mock-remote (seeded lognormal sleep + realistic payload, same tool interface; round trip booked as HTTP_CLIENT wall, I/O wait costs ~zero thread CPU, mirroring remote search). Matched per seed against the primary local-retrieve cells at the SAME seeds and task draws (task draws are deterministic per (c, seed)). Only seeds whose task draw makes retrieve calls > 0 count as genuine pairs. Purpose: bound how far process ms/turn drops under production-shaped retrieval; expected to move toward the strict bound.

### 1000 ms nominal (scale 0.5556, c=1, n=3 genuine pairs)

| seed | task | retrieve calls | process local | process remote | d process | d strict | d TOOL | d HTTP_CLIENT | audit (local/remote) |
|--:|---|--:|--:|--:|--:|--:|--:|--:|---|
| 2 | RH-02 | 6 | 128.21 | 12.40 | -115.81 | 0.72 | -111.70 | 0.19 | PASS/PASS |
| 5 | LH-02 | 4 | 91.12 | 17.81 | -73.31 | 3.89 | -73.96 | 0.11 | PASS/PASS |
| 7 | LH-01 | 12 | 20.15 | 10.87 | -9.28 | 1.15 | -10.85 | 0.20 | PASS/PASS |

Local -> remote deltas (median and min-max range over n=3 pairs):

- process ms/turn: median -73.31, range -115.81 to -9.28 (n=3)
- strict ms/turn: median +1.15, range +0.72 to +3.89 (n=3)
- TOOL ms/turn: median -73.96, range -111.70 to -10.85 (n=3)
- HTTP_CLIENT ms/turn: median +0.19, range +0.11 to +0.20 (n=3)

Seeds with zero retrieve calls in the task draw (no locality signal, excluded from pairs): 0, 1

### 50 ms nominal (scale 0.0278, c=1, n=3 genuine pairs)

| seed | task | retrieve calls | process local | process remote | d process | d strict | d TOOL | d HTTP_CLIENT | audit (local/remote) |
|--:|---|--:|--:|--:|--:|--:|--:|--:|---|
| 2 | RH-02 | 6 | 117.68 | 6.44 | -111.25 | -3.50 | -102.12 | 0.11 | PASS/PASS |
| 5 | LH-02 | 4 | 119.33 | 18.37 | -100.96 | 0.15 | -95.41 | 0.14 | PASS/PASS |
| 7 | LH-01 | 12 | 22.95 | 10.89 | -12.06 | -0.03 | -12.85 | 0.21 | PASS/PASS |

Local -> remote deltas (median and min-max range over n=3 pairs):

- process ms/turn: median -100.96, range -111.25 to -12.06 (n=3)
- strict ms/turn: median -0.03, range -3.50 to +0.15 (n=3)
- TOOL ms/turn: median -95.41, range -102.12 to -12.85 (n=3)
- HTTP_CLIENT ms/turn: median +0.14, range +0.11 to +0.21 (n=3)

Seeds with zero retrieve calls in the task draw (no locality signal, excluded from pairs): 0, 1

Note: tasks are sampled per (c, seed); seeds whose task draw has zero retrieve calls contribute no locality signal. Only rows with matched nonzero retrieve calls bound the local-vs-remote retrieval effect.

## Survives / died (preserve in methodology narrative)

**Survives (attenuated):**
- Fixed software floor ~15-32 ms/turn (strict-process band), scale-invariant across a 200x LLM-latency range.
- Crossover in the ~15-25 ms band (strict-process); at today's 1-4 s inference the floor is 0.5-3% of the turn cycle; at Groq-class 100-400 ms it is the 6-30% band; below ~20 ms it is the majority.
- Matched stripped p99 ~190x (c=1 -> c=100); c=10 p99 grows as LLM wait shrinks (concurrency-conditional jitter).
- Throttle residual tax ~9.6% at c=100, usable for promotion runs.
- True N_max still unmeasured (host ~5% util at c=100 stripped).

**Died / retired:**
- ~24% util plateau as a coordination ceiling (observer effect).
- FRAMEWORK 76->88% share curve under full mode.
- Absolute CPU/session growth on the tall full-instrument ladder.
- Pegged-asyncio-event-loop mechanism (EVENT_LOOP=0%; ThreadPoolExecutor).
- Mode-mixed 4.6->3412 ms p99 pair (full c=1 vs full c=100).

## Caveats

- All rows `result_validity: debug_only` (scripted backend); the harness/framework CPU is real, the LLM is a sleep.
- sigma fixed at 0.6 across the sweep; only the median moves.
- Nominal median assumes `llm_median_s = 1.8`; a minority of tasks pin different medians, so treat the LLM-ms column as ~nominal.
- process CPU/turn includes tool bodies; harness_strict/turn is the reviewer-facing lower bound. TOOL % column shows how much of host CPU is tool compute at each row.
- Stripped/throttle drop mid-session per-thread schedstat; timer categories (ORCH/TOKEN/SER/TOOL) remain booked.
- Throughput uses batch wall, which includes one-time warm-up (imports, corpus load) in the first seed's batch of each process; at c=1 this drags the throughput median well below what wall s/sess implies. wall s/sess, turns/s/sess and the CPU columns use per-session / post-warm-up clocks and are the reliable ones.
- Tasks are sampled per (c, seed), identical across scales but different between seeds; with n=3 the medians can hop between seeds across scale rows (e.g. host CPU ms/sess wiggles). Promotion runs use n>=5.

Generated by `apu_characterization/tools/latency_collapse_report.py`.
