> **DEBUG ONLY (scripted mock LLM, NOT publishable-OpenAI).** Synthetic lognormal LLM sleeps (sigma fixed at 0.6); no live API. Quotable only under the mock_latency_sweep_promotion class with the mock caveat in every caption. Never quote as production CPU shares.

# Latency-collapse promotion (Track A)

## Header / definitions

- **Arm label:** mock-latency-sweep, seeded lognormal LLM (sigma 0.6), throttle instrumentation (9.6 percent residual tax at c=100 vs stripped), audit-gated, n=5
- **Validity class:** `result_validity=debug_only` + promotion class `mock_latency_sweep_promotion`
- **Instrumentation:** throttle (9.6 percent residual tax at c=100 vs stripped; stated in every figure caption)
- **Platform:** linux / WSL2
- **Replication:** n=5 seeds on primary cells; retrieve matched pairs n=3 genuine pairs per anchor
- **LLM median (nominal):** 1800 ms x llm-scale (profiles pin `llm_median_s = 1.8` for most tasks; per-call sleep is `lognormvariate(log(median), 0.6)`)
- **process CPU/turn:** batch host CPU / total LLM calls (includes tool bodies; upper bound)
- **harness_strict/turn:** (ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION) / total LLM calls (timer-booked harness only; lower bound)
- **share of turn cycle:** cpu_per_turn / (LLM median wait + cpu_per_turn)
- **Category-attribution policy:** per-session category attribution is reliable at c=1 only. At c>1, overlapping session clocks produce a structural batch-level reconcile gap that inflates residual (observed: 3/5 seeds at the 4000ms/c=10 cell, 15.6-17.6% vs the 15% gate). Category-level claims are c=1 only; c=10 is wall-axis only (p99, throughput). The 15% residual gate is unchanged; c>1 FAILs stay recorded FAILs.

## c=1 results (category claims, bands, crossover)

| LLM median ms | scale | n | audit | process ms/turn | process share | strict ms/turn | strict share | turn p99 ms | TOOL % |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 4000 | 2.2222 | 5 | 5/5 | 16.00 | 0.4% | 6.97 | 0.2% | 5.32 | 15.0 |
| 1000 | 0.5556 | 5 | 5/5 | 11.92 | 1.2% | 5.96 | 0.6% | 4.42 | 14.6 |
| 300 | 0.1667 | 5 | 5/5 | 11.79 | 3.8% | 6.33 | 2.1% | 4.91 | 17.9 |
| 250 | 0.1389 | 5 | 5/5 | 10.89 | 4.2% | 6.17 | 2.4% | 4.85 | 14.6 |
| 100 | 0.0556 | 5 | 5/5 | 10.23 | 9.3% | 4.12 | 4.0% | 3.64 | 18.6 |
| 50 | 0.0278 | 5 | 5/5 | 12.37 | 19.8% | 6.85 | 12.0% | 5.22 | 21.2 |
| 20 | 0.0111 | 5 | 5/5 | 10.64 | 34.8% | 4.61 | 18.8% | 3.37 | 21.1 |

- **Crossover X range (c=1 only): 6.2-11.8 ms**
  - harness_strict (lower): 6.2 ms (harness_strict_ms_per_turn < LLM wait at every measured scale (smallest median 20 ms); crossover below the sweep, extrapolated X ~= harness_strict_ms_per_turn ~= 6.2 ms)
  - process CPU (upper): 11.8 ms (process_cpu_ms_per_turn < LLM wait at every measured scale (smallest median 20 ms); crossover below the sweep, extrapolated X ~= process_cpu_ms_per_turn ~= 11.8 ms)
- Both bounds are **extrapolations below the 20 ms sweep floor** (cpu/turn < LLM wait at every measured scale).
- **Primary process band (c=1, local retrieve): 10.2-16.0 ms/turn** (min-max of per-scale medians).
- **Corrected process band (remote retrieval): 4.2-11.9 ms/turn**, via per-seed substitution (2 seed-cells measured directly, 5 seed-cells shifted by matched-pair delta floored at strict). Not a naive band-plus-median-delta shift (that would go negative).
- Pooled matched-pair process delta (retrieve-drawing seeds only): median -87.14 ms/turn (range -115.81 to -9.28, n=6).

## c=10 wall-axis metrics (no category claims)

Throughput, wall/session, turns/s/session, and turn p50/p99 only. Audit column retained; FAILs are structural reconcile gaps, not noise, and are not widened past 15%.

| LLM median ms | scale | n | audit | throughput (sess/min) | wall s/sess | turn p50 ms | turn p99 ms | turns/s/sess |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 4000 | 2.2222 | 5 | 2/5 | 12.52 | 23.33 | 3.91 | 6.08 | 0.272 |
| 1000 | 0.5556 | 5 | 3/5 | 46.42 | 6.15 | 4.23 | 8.90 | 1.046 |
| 300 | 0.1667 | 5 | 3/5 | 93.58 | 2.11 | 3.97 | 9.93 | 2.920 |
| 250 | 0.1389 | 5 | 3/5 | 101.40 | 1.80 | 3.94 | 7.47 | 3.343 |
| 100 | 0.0556 | 5 | 3/5 | 134.06 | 0.99 | 3.98 | 11.25 | 6.161 |
| 50 | 0.0278 | 5 | 4/5 | 147.63 | 0.68 | 4.08 | 22.21 | 8.787 |
| 20 | 0.0111 | 5 | 4/5 | 156.39 | 0.58 | 3.87 | 27.11 | 9.709 |

- c=10 turn-transition p99 range across scales: 6.08 to 27.11 ms.

## Retrieve-locality matched pairs (n=3 per anchor)

Retrieve swapped to mock-remote (seeded lognormal sleep + realistic payload). Matched per seed against primary local-retrieve cells at the same seeds and task draws. Only seeds with retrieve calls > 0 count. Purpose: bound how far process ms/turn drops under production-shaped retrieval.

### 1000 ms (scale 0.5556, c=1, n=3 genuine pairs)

| seed | task | retrieve calls | process local | process remote | d process | audit (local/remote) |
|--:|---|--:|--:|--:|--:|---|
| 2 | RH-02 | 6 | 128.21 | 12.40 | -115.81 | PASS/PASS |
| 5 | LH-02 | 4 | 91.12 | 17.81 | -73.31 | PASS/PASS |
| 7 | LH-01 | 12 | 20.15 | 10.87 | -9.28 | PASS/PASS |

- process ms/turn delta: median -73.31, range -115.81 to -9.28 (n=3)

### 50 ms (scale 0.0278, c=1, n=3 genuine pairs)

| seed | task | retrieve calls | process local | process remote | d process | audit (local/remote) |
|--:|---|--:|--:|--:|--:|---|
| 2 | RH-02 | 6 | 117.68 | 6.44 | -111.25 | PASS/PASS |
| 5 | LH-02 | 4 | 119.33 | 18.37 | -100.96 | PASS/PASS |
| 7 | LH-01 | 12 | 22.95 | 10.89 | -12.06 | PASS/PASS |

- process ms/turn delta: median -100.96, range -111.25 to -12.06 (n=3)

### Corrected process band explanation

Matched pairs exist only for retrieve-drawing task draws, whose local process ms/turn sits far above the primary band medians (which land on retrieve-free draws). Subtracting the pooled pair-delta median from the band itself would produce a negative (meaningless) band. The corrected band re-takes per-scale medians after substituting each retrieve-drawing seed's process ms/turn with its measured remote counterpart or its own matched-pair delta (floored at strict). Retrieve-free seeds are unchanged. The strict lower bound is unaffected by retrieve locality.

## Figures

- **F-A** harness share vs LLM median (c=1): `apu_characterization/out/figures_latency_collapse/f_a_harness_share_vs_llm.png`
- **F-B** turn-transition p99 vs LLM median (c=1 and c=10): `apu_characterization/out/figures_latency_collapse/f_b_p99_vs_llm.png`
- **F-C** per-category ms/turn vs LLM median (c=1 only): `apu_characterization/out/figures_latency_collapse/f_c_per_category_ms_per_turn.png`

Caption denominators (all three): mock-latency-sweep promotion, throttle 9.6% residual tax, n=5 (n=3 retrieve), WSL2, seeded lognormal sigma 0.6, debug_only.

## Survives / died (from METHODOLOGY)

**Survives (attenuated):**
- Fixed software floor, scale-invariant: harness_strict and process bands across a 200x LLM-latency range (see c=1 table; corrected process band under remote retrieve).
- Crossover range (strict-process) extrapolated below the 20 ms sweep floor; invisible at frontier API latencies; material in the Groq-class band; majority only in the local-NPU / hybrid regime.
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

- All rows `result_validity: debug_only` (scripted backend); harness/framework CPU is real, the LLM is a sleep.
- sigma fixed at 0.6; only the median moves.
- process CPU/turn includes tool bodies; harness_strict/turn is the reviewer-facing lower bound.
- Crossover values below 20 ms are extrapolations, not in-band brackets.

## A4 Gate check (mock_latency_sweep_promotion)

Class scope (VERIFIABLE_DATA.md): quotable for harness-floor band, per-category composition, and crossover with the mock caveat in every caption. NOT quotable as production CPU shares, production latency, or as a substitute for `--backend openai` publishable characterization.

| # | Gate item | Status | Evidence |
|--:|---|---|---|
| 1 | Promotion run complete | PASS | latency_collapse_promo.state.json status='done', phase='complete' |
| 2 | Arm class mock_latency_sweep_promotion on artifacts | PASS | classes=['mock_latency_sweep_promotion']; labels present=True |
| 3 | result_validity=debug_only (not publishable-OpenAI) | PASS | all primary promo rows stamped debug_only; LLM is seeded sleep |
| 4 | n>=5 seeds at every primary cell | PASS | c=1 cells=7, c=10 cells=7; min n=5 |
| 5 | Throttle instrumentation; 9.6% residual tax restated | PASS | instr_modes=['throttle']; tax stated in header and figure captions |
| 6 | c=1 residual audit PASS (15% gate, category-claim basis) | PASS | 39/39 PASS (includes seed-extension ledger rows) |
| 7 | c=10 audit FAILs recorded (not widened; wall-axis only) | PASS | 0/7 cells fully PASS; 13 seed-level FAIL(s) retained; limitation note in this doc and METHODOLOGY.md (c10_lim_signal=True) |
| 8 | A2 retrieve matched pairs + corrected process band | PASS | genuine pairs=6; corrected band=4.2-11.9 ms/turn |
| 9 | Crossover from c=1 only (extrapolated below 20 ms floor) | PASS | X=6.2-11.8 ms; strict bracket='extrapolated'; process bracket='extrapolated' |
| 10 | Figures F-A, F-B, F-C written | PASS | fa=yes, fb=yes, fc=yes |
| 11 | Platform Linux/WSL2 | PASS | audit.platform values=['linux'] |

**Verdict: SATISFIED** for class `mock_latency_sweep_promotion` (quotable for band / composition / crossover with mock caveat; NOT publishable-OpenAI).

Generated by `apu_characterization/tools/latency_collapse_promoted_doc.py` from `summarize_artifact` rows.
