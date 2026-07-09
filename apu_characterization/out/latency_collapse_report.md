> **DEBUG ONLY — scripted mock LLM, NOT publishable.** Synthetic lognormal LLM sleeps (sigma fixed at 0.6); no live API. Never quote these numbers as CPU shares or production latency.

# Latency-collapse sweep (mock, instr_mode=stripped)

Fixed task suite (14-task main pool, remote search, mixed profile), llm-scale swept so the nominal median LLM latency covers ~4000 -> 20 ms. Per-thread schedstat bookkeeping is off under stripped (and end-of-session only under throttle); the c=100 observer-effect tax was ~93% under full mode.

- median LLM latency (nominal) = 1800 ms x llm-scale (profiles pin `llm_median_s = 1.8` for most tasks; per-call sleep is `lognormvariate(log(median), 0.6)`, so the mean is ~1.20x the median).
- turn-transition p50/p99 = `llm_response_to_tool_entry` wall latency; the mock LLM sleep is excluded (harness-on-critical-path metric).
- LLM calls/session ~= turn transitions + 1 (final response has no tool).
- **process CPU/turn** = batch host CPU / total LLM calls (includes tool bodies — upper bound on the software floor).
- **harness_strict/turn** = (ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION) / total LLM calls (timer-booked harness only — lower bound; TOOL_COMPUTE excluded).
- share of turn cycle = cpu_per_turn / (LLM median wait + cpu_per_turn).
- **Crossover X is reported as a range** [strict, process], not a single number, because whole-process CPU overstates pure harness cost.

## c = 1 (sessions = workers = 1)

| LLM median ms | scale | n | throughput (sess/min) | wall s/sess | host CPU ms/sess | turn p50 ms | turn p99 ms | turns/s/sess | process ms/turn | process share | strict ms/turn | strict share | TOOL % |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 4000 | 2.2222 | 3 | 1.35 | 36.60 | 136.3 | 3.86 | 6.28 | 0.167 | 27.25 | 0.7% | 7.10 | 0.2% | 20.9 |
| 1000 | 0.5556 | 3 | 3.73 | 9.48 | 158.9 | 4.24 | 7.45 | 0.627 | 31.78 | 3.1% | 7.82 | 0.8% | 23.0 |
| 250 | 0.1389 | 3 | 12.17 | 2.67 | 84.4 | 3.54 | 3.91 | 2.248 | 16.88 | 6.3% | 6.06 | 2.4% | 27.7 |
| 100 | 0.0556 | 3 | 23.29 | 1.31 | 114.8 | 2.36 | 4.30 | 4.161 | 22.97 | 18.7% | 5.46 | 5.2% | 27.9 |
| 50 | 0.0278 | 3 | 20.66 | 0.87 | 103.5 | 3.78 | 4.37 | 5.860 | 20.70 | 29.3% | 5.78 | 10.4% | 25.0 |
| 20 | 0.0111 | 3 | 26.34 | 0.66 | 104.0 | 2.36 | 2.50 | 7.574 | 20.80 | 51.0% | 4.56 | 18.6% | 33.4 |

- **Crossover X range (cpu/turn >= LLM median wait): 5.9–20.5 ms**
  - harness_strict (lower): 5.9 ms — harness_strict_ms_per_turn < LLM wait at every measured scale (smallest median 20 ms); crossover below the sweep, extrapolated X ~= harness_strict_ms_per_turn ~= 5.9 ms
  - process CPU (upper): 20.5 ms — bracketed between 20 and 50 ms

## c = 10 (sessions = workers = 10)

| LLM median ms | scale | n | throughput (sess/min) | wall s/sess | host CPU ms/sess | turn p50 ms | turn p99 ms | turns/s/sess | process ms/turn | process share | strict ms/turn | strict share | TOOL % |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 4000 | 2.2222 | 3 | 10.29 | 24.61 | 125.8 | 3.83 | 7.81 | 0.270 | 19.62 | 0.5% | 5.93 | 0.1% | 39.2 |
| 1000 | 0.5556 | 3 | 40.22 | 6.48 | 154.1 | 3.74 | 5.46 | 1.003 | 23.37 | 2.3% | 6.36 | 0.6% | 52.1 |
| 250 | 0.1389 | 3 | 102.55 | 1.88 | 120.9 | 3.43 | 13.69 | 2.902 | 18.59 | 6.9% | 5.55 | 2.2% | 43.7 |
| 100 | 0.0556 | 3 | 133.61 | 0.95 | 179.1 | 2.67 | 19.27 | 4.574 | 27.55 | 21.6% | 5.47 | 5.2% | 61.1 |
| 50 | 0.0278 | 3 | 146.41 | 0.74 | 153.2 | 2.66 | 15.32 | 6.452 | 20.98 | 29.5% | 5.16 | 9.3% | 53.8 |
| 20 | 0.0111 | 3 | 159.99 | 0.53 | 150.6 | 2.10 | 26.32 | 7.388 | 20.63 | 50.8% | 4.30 | 17.7% | 66.0 |

- **Crossover X range (cpu/turn >= LLM median wait): 5.5–20.4 ms**
  - harness_strict (lower): 5.5 ms — harness_strict_ms_per_turn < LLM wait at every measured scale (smallest median 20 ms); crossover below the sweep, extrapolated X ~= harness_strict_ms_per_turn ~= 5.5 ms
  - process CPU (upper): 20.4 ms — bracketed between 20 and 50 ms

## Survives / died (preserve in methodology narrative)

**Survives (attenuated):**
- Fixed software floor, scale-invariant: ~4.5–8 ms/turn harness_strict and ~17–32 ms/turn process (tool-inclusive) across a 200× LLM-latency range.
- Crossover range ~6–20 ms (strict–process); at today's 1–4 s inference even process share is 0.5–3%; Groq-class 100–400 ms is where process share enters the teens–thirties; harness_strict majority only below ~10 ms.
- Matched stripped p99 ~190× (c=1 → c=100); c=10 p99 grows as LLM wait shrinks (concurrency-conditional jitter).
- Throttle residual tax ~9.6% at c=100 — usable for promotion runs.
- True N_max still unmeasured (host ~5% util at c=100 stripped).

**Died / retired:**
- ~24% util plateau as a coordination ceiling (observer effect).
- FRAMEWORK 76→88% share curve under full mode.
- Absolute CPU/session growth on the tall full-instrument ladder.
- Pegged-asyncio-event-loop mechanism (EVENT_LOOP=0%; ThreadPoolExecutor).
- Mode-mixed 4.6→3412 ms p99 pair (full c=1 vs full c=100).

## Caveats

- All rows `result_validity: debug_only` (scripted backend); the harness/framework CPU is real, the LLM is a sleep.
- sigma fixed at 0.6 across the sweep; only the median moves.
- Nominal median assumes `llm_median_s = 1.8`; a minority of tasks pin different medians, so treat the LLM-ms column as ~nominal.
- process CPU/turn includes tool bodies; harness_strict/turn is the reviewer-facing lower bound. TOOL % column shows how much of host CPU is tool compute at each row.
- Stripped/throttle drop mid-session per-thread schedstat; timer categories (ORCH/TOKEN/SER/TOOL) remain booked.
- Throughput uses batch wall, which includes one-time warm-up (imports, corpus load) in the first seed's batch of each process; at c=1 this drags the throughput median well below what wall s/sess implies. wall s/sess, turns/s/sess and the CPU columns use per-session / post-warm-up clocks and are the reliable ones.
- Tasks are sampled per (c, seed) — identical across scales, but different between seeds; with n=3 the medians can hop between seeds across scale rows (e.g. host CPU ms/sess wiggles). Promotion runs use n≥5.

Generated by `apu_characterization/tools/latency_collapse_report.py`.
