# Concurrency sweep — comprehensive CPU / I/O report

Generated: 2026-07-09T00:09:49.338046+00:00
Source: `concurrency_sweep.json` (2026-07-08T20:50:19.399389+00:00)
Validity: **publishable** | audit pass: **True**

## 1. Scope and denominators

- Platform: `Linux-6.18.33.2-microsoft-standard-WSL2-x86_64-with-glibc2.43`
- Backend: `openai` | model: `gpt-4o-mini`
- Search locality: `remote` | instr_version: 3
- Levels run: `[5, 10, 25, 50]` | seeds/level: `[0, 1, 2]` (n=3)
- c=1 row: ingested v3.1 replication anchor (10 sessions, sequential, n=5 seeds)
- Each batch: **c concurrent agents**, one task per agent, sampled with replacement from 14-task pool
- Sessions analyzed in sweep runs: **270**
- **N_max = 25** | saturation at c=50: throughput 18.36 sessions/min did not increase vs previous level (36.34 sessions/min); host util low — rate-limit / external-bound (not CPU saturation)

**CPU denominators:** per-session tables use **instrumented CPU** (sum of category timers tagged to that session).
Batch-level rows (§2–3) use **batch process CPU** / sessions (non-overlapping basis at c>1).

**I/O denominators:** `llm_io` = CLIENT_HTTP wall time; `remote_tool_io` = HTTP_CLIENT wall time (mock search/retrieve);
`cpu_pct_of_wall` = host process CPU ms / session wall. These are different axes — LLM/remote I/O % can exceed 100% when
tool-pool waits overlap the session clock (documented audit footnote, not double-counted in CPU tables).

## 2. CPU vs I/O vs wall — by concurrency level

Per-session medians pooled over all tasks and seeds at each level (from sweep runs only; excludes c=1 anchor).

| c | n sess | wall s/sess | host CPU ms/sess | CPU % of wall | LLM I/O % wall | remote I/O % wall | throughput sess/min |
|--:|-------:|------------:|-----------------:|--------------:|---------------:|------------------:|--------------------:|
| 5 | 15 | 6.8 [4.6–8.5] | 121.0 [55.8–996.8] | 1.5 [1.1–10.5] | 90.7 [89.5–97.0] | 99.0 [97.5–106.3] | 11.8 |
| 10 | 30 | 7.2 [5.7–8.1] | 119.4 [70.4–194.3] | 1.6 [1.1–2.2] | 98.1 [95.9–98.6] | 98.7 [98.3–99.8] | 36.3 |
| 25 | 75 | 7.8 [5.3–11.5] | 149.7 [88.2–273.8] | 1.7 [1.1–3.9] | 94.4 [88.2–98.2] | 98.4 [96.0–103.4] | 37.8 |
| 50 | 150 | 7.8 [6.1–14.8] | 154.1 [103.2–272.9] | 1.6 [1.2–2.8] | 92.3 [59.4–97.5] | 98.8 [97.9–101.9] | 18.4 |

Batch-level (includes c=1 anchor where available):

| c | n seeds | batch wall s | batch host CPU ms | CPU ms/sess | CPU % of batch wall | TOOL % | ORCH % | FW % | POOL % | util % med |
|--:|--------:|-------------:|------------------:|------------:|--------------------:|-------:|-------:|-----:|-------:|-----------:|
| 1 | 5 | 173.5 | 2067 | 206.7 | 1.19 | 20.5 | 29.5 | 9.9 | 14.4 | 0.0 |
| 5 | 3 | 25.5 | 1349 | 269.8 | 5.30 | 17.3 | 8.6 | 19.4 | 13.8 | 0.7 |
| 10 | 3 | 16.5 | 1960 | 196.0 | 11.87 | 27.6 | 12.7 | 20.2 | 24.4 | 0.9 |
| 25 | 3 | 39.7 | 4712 | 188.5 | 11.87 | 14.0 | 7.5 | 35.1 | 19.5 | 1.4 |
| 50 | 3 | 163.4 | 13828 | 276.6 | 8.46 | 12.9 | 9.2 | 43.1 | 16.1 | 0.9 |

**Reading the I/O row:** At every sweep level, sessions spend **~65–99% of wall** in LLM HTTP wait and **~5–140%** in remote-tool
HTTP wait (overlap allowed). Host CPU is only **~1–3% of wall** at c≥5 — the ladder is API-bound, not CPU-bound.

## 3. Total CPU category breakdown — by concurrency level

Pooled share of batch host CPU (medians from sweep artifact `by_level`).

| c | TOOL % | ORCH % | FRAMEWORK % | THREADPOOL % | TOKEN+SER % | CLIENT CPU % | GC % | RESIDUAL % | strict harness % | broad harness % |
|--:|-------:|-------:|------------:|-------------:|------------:|-------------:|-----:|-----------:|-----------------:|----------------:|
| 1 | 20.5 | 29.5 | 9.9 | 14.4 | 5.4 | 5.3 | 0.6 | 0.7 | 36.4 | 71.7 |
| 5 | 17.3 | 8.6 | 19.4 | 13.8 | 9.1 | 3.1 | 0.8 | 0.0 | 17.7 | 81.2 |
| 10 | 27.6 | 12.7 | 20.2 | 24.4 | 3.0 | 8.4 | 0.0 | 1.6 | 15.7 | 69.9 |
| 25 | 14.0 | 7.5 | 35.1 | 19.5 | 5.1 | 9.3 | 0.0 | 7.8 | 14.8 | 74.3 |
| 50 | 12.9 | 9.2 | 43.1 | 16.1 | 5.3 | 7.2 | 0.8 | 2.6 | 15.4 | 84.5 |

Trend: ORCH share **falls** from c=1→parallel; **FRAMEWORK+THREADPOOL rises** to ~54% at c=25 and ~59% at c=50.
TOOL share is **task-mix dependent** at the batch level (12–28% across levels).

### 3b. Absolute CPU ms per session (composition shift in ms, not just %)

Derived: `(batch_host_cpu_ms × category %) / sessions_per_batch` using level medians.

| c | host CPU ms/sess | TOOL ms | ORCH ms | FRAMEWORK ms | THREADPOOL ms | **FW+POOL ms** | FW+POOL % |
|--:|-----------------:|--------:|--------:|-------------:|--------------:|---------------:|----------:|
| 1 | 206.7 | 42.4 | 61.0 | 20.4 | 29.8 | **50.2** | 24.3 |
| 5 | 269.8 | 46.8 | 23.1 | 52.3 | 37.1 | **89.5** | 33.2 |
| 10 | 196.0 | 54.1 | 24.9 | 39.6 | 47.8 | **87.4** | 44.6 |
| 25 | 188.5 | 26.4 | 14.1 | 66.1 | 36.7 | **102.8** | 54.5 |
| 50 | 276.6 | 35.6 | 25.4 | 119.1 | 44.5 | **163.6** | 59.2 |

**Contention signature:** FW+POOL ms/session rises **~50 → ~164 ms** (c=1→c=50, ~3.3×) while total CPU/session
grows **~207 → ~277 ms** (~1.3×). Harness machinery cost grows faster than aggregate CPU — the superlinear
coordination tax the APU story targets.

**c=5 caveat:** seed 0 batch wall was **86 s** (throughput 3.5/min); seeds 1–2 were **11–25 s** (~27–12/min).
Level medians are seed-skewed at c=5; prefer c=10+ for throughput quotes or rerun c=5 with outlier dropped.

## 4. Per-task CPU breakdown (all levels pooled)

Median over individual sessions (270 total). Sorted by host CPU ms.

| task | archetype | n | CPU ms | TOOL % | ORCH % | FW % | POOL % | FW+POOL % | TOKEN+SER % | CLIENT CPU % |
|------|-----------|--:|-------:|-------:|-------:|-----:|-------:|----------:|------------:|-------------:|
| LH-01 | long_horizon | 16 | 682.6 [80.5–842.3] | 26.3 [23.1–36.6] | 7.8 [2.5–15.5] | 39.4 [17.1–45.1] | 7.5 [3.6–31.8] | 52.8 [43.6–59.4] | 3.2 [2.1–7.8] | 7.2 [2.7–9.1] |
| CN-01 | chain | 18 | 411.9 [209.5–1121.3] | 6.7 [1.1–8.8] | 7.2 [5.3–10.5] | 55.7 [48.1–61.2] | 6.2 [5.4–8.4] | 63.8 [54.7–70.0] | 5.8 [3.3–12.5] | 12.6 [8.2–18.0] |
| RH-01 | rag_heavy | 23 | 350.2 [285.4–415.7] | 36.2 [33.4–41.2] | 3.2 [2.1–4.3] | 21.9 [17.0–28.1] | 32.1 [27.9–33.0] | 54.1 [47.7–57.8] | 2.5 [1.4–4.5] | 1.8 [1.5–3.0] |
| SO-01 | structured_output | 11 | 270.8 [170.2–341.7] | 1.5 [0.8–1.8] | 7.4 [3.9–13.6] | 56.1 [50.9–69.4] | 6.5 [5.4–10.1] | 62.6 [58.7–80.3] | 10.2 [6.9–14.0] | 10.1 [7.4–13.6] |
| SW-01 | swarm | 14 | 189.3 [162.9–214.4] | 31.4 [27.8–33.9] | 5.2 [4.0–6.2] | 30.5 [21.6–36.1] | 22.1 [19.1–32.4] | 54.7 [52.5–58.5] | 2.6 [1.9–3.5] | 3.7 [2.9–6.7] |
| FO-01 | fanout | 24 | 171.3 [124.0–266.8] | 0.0 [0.0–0.0] | 9.0 [4.5–10.9] | 41.8 [38.0–49.6] | 29.0 [21.4–37.4] | 74.3 [68.0–80.2] | 6.0 [4.4–7.7] | 6.5 [4.2–10.8] |
| RH-02 | rag_heavy | 21 | 166.3 [155.0–212.6] | 32.5 [28.6–37.4] | 7.8 [5.1–12.5] | 21.0 [18.3–34.2] | 24.0 [20.5–26.7] | 47.1 [40.6–58.7] | 2.6 [1.8–3.5] | 5.6 [2.8–7.5] |
| RE-01 | reasoning_heavy | 17 | 149.7 [102.5–227.3] | 2.2 [1.7–3.0] | 14.0 [8.1–24.0] | 42.2 [32.7–53.5] | 14.4 [9.3–21.2] | 65.1 [46.8–74.5] | 7.3 [5.8–8.2] | 9.7 [7.6–11.5] |
| CH-02 | code_heavy | 20 | 129.9 [88.4–148.0] | 4.0 [1.8–16.2] | 8.7 [5.3–13.7] | 46.8 [33.9–56.9] | 21.4 [18.1–28.7] | 71.4 [61.7–76.7] | 3.1 [2.3–4.6] | 7.1 [5.9–10.3] |
| RE-02 | reasoning_heavy | 14 | 106.6 [80.2–543.4] | 22.6 [0.0–31.0] | 10.5 [3.4–19.3] | 43.6 [24.8–55.7] | 12.2 [7.9–16.0] | 56.4 [41.1–70.7] | 3.6 [1.2–4.2] | 9.4 [3.9–14.1] |
| SH-01 | search_heavy | 35 | 104.0 [90.9–148.2] | 0.0 [0.0–0.0] | 11.4 [7.4–14.5] | 57.8 [43.5–63.4] | 14.8 [12.2–17.8] | 73.2 [64.3–78.5] | 4.7 [2.8–6.2] | 9.2 [6.8–12.7] |
| SH-02 | search_heavy | 12 | 101.0 [84.0–145.0] | 0.0 [0.0–0.0] | 12.1 [6.5–16.0] | 52.7 [44.2–62.7] | 21.3 [12.1–26.6] | 72.4 [69.2–79.8] | 4.8 [4.2–6.4] | 7.7 [6.8–13.4] |
| CH-01 | code_heavy | 27 | 87.2 [66.1–113.7] | 2.5 [1.6–3.1] | 14.4 [11.1–22.7] | 50.4 [40.2–53.8] | 17.5 [13.4–20.5] | 68.6 [58.4–73.4] | 3.8 [3.1–4.5] | 9.3 [6.7–14.4] |
| LH-02 | long_horizon | 18 | 44.1 [30.4–56.7] | 0.0 [0.0–0.0] | 23.0 [18.8–27.0] | 66.4 [53.7–69.1] | 0.0 [0.0–0.0] | 66.4 [53.7–69.1] | 2.1 [1.7–2.6] | 6.9 [5.3–17.4] |

**Two CPU profiles:**
- **Search/LLM-heavy** (FO-01, SH-*, LH-02, CH-*): TOOL ≈ 0–4%, FW+POOL ≈ 65–75%
- **Tool-heavy** (RH-*, SW-01, RE-02, LH-01): TOOL ≈ 22–36%, FW+POOL ≈ 47–57%

## 5. Per-task CPU breakdown — by concurrency level

| task | c=5 CPU ms (TOOL%/FW+POOL%) | c=10 CPU ms (TOOL%/FW+POOL%) | c=25 CPU ms (TOOL%/FW+POOL%) | c=50 CPU ms (TOOL%/FW+POOL%) |
|------|---:|---:|---:|---:|
| CH-01 | — | 109 (2%/60%) | 61 (2%/65%) | 98 (2%/70%) |
| CH-02 | 56 (2%/74%) | — | 128 (16%/71%) | 139 (6%/71%) |
| CN-01 | 783 (6%/24%) | — | 544 (8%/65%) | 276 (4%/64%) |
| FO-01 | 157 (0%/65%) | 132 (0%/70%) | 153 (0%/76%) | 215 (0%/75%) |
| LH-01 | 997 (50%/46%) | 72 (32%/32%) | 369 (29%/42%) | 736 (24%/56%) |
| LH-02 | 819 (0%/81%) | 30 (0%/45%) | 42 (0%/49%) | 48 (0%/67%) |
| RE-01 | — | 136 (2%/50%) | 150 (3%/66%) | 156 (2%/69%) |
| RE-02 | 851 (44%/39%) | 91 (24%/37%) | 1181 (3%/77%) | 131 (22%/57%) |
| RH-01 | — | 300 (46%/44%) | 357 (38%/49%) | 350 (35%/55%) |
| RH-02 | — | 162 (34%/41%) | 161 (41%/47%) | 205 (30%/58%) |
| SH-01 | 77 (0%/71%) | 60 (0%/60%) | 97 (0%/70%) | 106 (0%/75%) |
| SH-02 | 227 (0%/32%) | 107 (0%/50%) | 78 (0%/71%) | 104 (0%/77%) |
| SO-01 | — | — | 225 (1%/62%) | 351 (2%/65%) |
| SW-01 | — | 192 (28%/39%) | 193 (33%/54%) | 189 (30%/56%) |

## 6. Per-task CPU vs I/O (wall axis) — all levels pooled

| task | n | wall s | CPU ms | CPU % wall | LLM I/O % wall | remote I/O % wall |
|------|--:|-------:|-------:|-----------:|---------------:|------------------:|
| SO-01 | 11 | 24.0 [20.7–27.1] | 270.8 [170.2–341.7] | 0.9 [0.7–1.4] | 95.0 [94.4–99.2] | 99.2 [95.1–99.3] |
| CN-01 | 18 | 22.7 [7.1–38.3] | 411.9 [209.5–1121.3] | 2.9 [1.0–4.0] | 57.6 [25.8–96.1] | 97.9 [96.9–99.1] |
| RE-01 | 17 | 13.0 [9.6–15.6] | 149.7 [102.5–227.3] | 1.1 [1.0–1.5] | 98.1 [88.9–98.6] | 98.9 [98.6–99.1] |
| LH-01 | 16 | 10.3 [5.7–24.1] | 682.6 [80.5–842.3] | 2.4 [1.5–4.2] | 95.4 [80.7–98.1] | 97.7 [96.2–98.7] |
| FO-01 | 24 | 9.2 [8.2–12.8] | 171.3 [124.0–266.8] | 1.6 [1.4–2.3] | 89.1 [74.7–90.7] | 128.7 [119.4–133.9] |
| SH-01 | 35 | 7.8 [7.1–11.2] | 104.0 [90.9–148.2] | 1.2 [1.0–1.5] | 91.1 [88.7–93.4] | 105.2 [103.2–108.1] |
| RH-02 | 21 | 7.7 [7.0–11.3] | 166.3 [155.0–212.6] | 2.2 [1.6–2.5] | 98.2 [80.7–98.6] | 98.5 [98.2–98.9] |
| SH-02 | 12 | 7.3 [6.6–11.3] | 101.0 [84.0–145.0] | 1.3 [1.2–1.6] | 89.7 [55.7–92.1] | 111.7 [106.4–114.7] |
| RH-01 | 23 | 7.3 [6.4–10.2] | 350.2 [285.4–415.7] | 4.3 [3.9–5.7] | 97.3 [95.4–97.8] | 97.7 [96.9–98.0] |
| RE-02 | 14 | 6.3 [5.5–8.9] | 106.6 [80.2–543.4] | 1.6 [1.1–6.7] | 93.2 [66.0–98.4] | 98.5 [97.8–99.7] |
| SW-01 | 14 | 6.0 [5.2–7.1] | 189.3 [162.9–214.4] | 3.0 [2.4–3.9] | 97.6 [96.4–98.0] | 98.0 [97.2–98.2] |
| LH-02 | 18 | 5.2 [4.3–5.5] | 44.1 [30.4–56.7] | 0.8 [0.6–1.1] | 98.8 [97.8–99.2] | 99.0 [98.7–99.3] |
| CH-01 | 27 | 4.5 [3.9–7.3] | 87.2 [66.1–113.7] | 1.8 [1.4–2.2] | 97.7 [83.8–98.1] | 98.2 [97.9–98.5] |
| CH-02 | 20 | 4.2 [3.9–6.5] | 129.9 [88.4–148.0] | 2.7 [1.4–3.7] | 89.9 [67.9–95.8] | 97.5 [96.3–98.5] |

Every task is **I/O-dominated on wall** (LLM wait typically 88–99% of session wall).
**CPU % of wall** = instrumented session CPU ms / session wall (typically **~1–5%**; matches §2).
Remote I/O % can exceed 100% when search HTTP overlaps session clock (audit footnote).

## 7. Per-task CPU vs I/O — by concurrency level

| task | c=5 (CPU%wall / LLM%wall / remote%wall) | c=10 (CPU%wall / LLM%wall / remote%wall) | c=25 (CPU%wall / LLM%wall / remote%wall) | c=50 (CPU%wall / LLM%wall / remote%wall) |
|------|---:|---:|---:|---:|
| CH-01 | — | 1.8 / 98 / 98 | 1.4 / 98 / 98 | 2.0 / 97 / 98 |
| CH-02 | 1.3 / 91 / 99 | — | 3.5 / 88 / 96 | 2.9 / 89 / 97 |
| CN-01 | 3.3 / 97 / 98 | — | 5.1 / 95 / 96 | 1.5 / 48 / 99 |
| FO-01 | 1.8 / 90 / 134 | 1.5 / 91 / 134 | 1.7 / 88 / 128 | 1.5 / 86 / 128 |
| LH-01 | 10.5 / 94 / 94 | 1.3 / 98 / 99 | 1.9 / 90 / 98 | 2.9 / 95 / 97 |
| LH-02 | 15.3 / 98 / 98 | 0.6 / 99 / 99 | 0.9 / 99 / 99 | 0.8 / 99 / 99 |
| RE-01 | — | 1.2 / 99 / 99 | 1.1 / 98 / 99 | 1.2 / 93 / 99 |
| RE-02 | 10.5 / 83 / 83 | 1.6 / 98 / 98 | 13.3 / 88 / 98 | 1.6 / 85 / 99 |
| RH-01 | — | 3.9 / 98 / 98 | 5.7 / 95 / 96 | 4.3 / 98 / 98 |
| RH-02 | — | 2.2 / 98 / 99 | 2.4 / 98 / 98 | 1.9 / 92 / 99 |
| SH-01 | 1.0 / 90 / 106 | 0.9 / 91 / 109 | 1.3 / 92 / 105 | 1.2 / 91 / 105 |
| SH-02 | 3.4 / 84 / 106 | 1.3 / 93 / 114 | 1.4 / 87 / 117 | 1.3 / 90 / 109 |
| SO-01 | — | — | 1.0 / 97 / 98 | 0.9 / 73 / 99 |
| SW-01 | — | 3.5 / 97 / 97 | 4.1 / 97 / 97 | 2.9 / 98 / 98 |

## 7b. QoS: p99 turn-transition latency vs concurrency

From `by_level.turn_transition_p99_ms` (median [IQR] over seeds). Tail inflation
before the rate-limit ceiling is a QoS argument that does not require CPU saturation.

| c | p99 turn ms | p50 turn ms | throughput sess/min | util % |
|--:|------------:|------------:|--------------------:|-------:|
| 1 | n/a | n/a | 3.5 | n/a |
| 5 | 61.5 [35.1–74.0] | 9.4 [6.6–13.5] | 11.8 | 0.7 |
| 10 | 12.1 [11.4–50.8] | 6.2 [5.9–7.8] | 36.3 | 0.9 |
| 25 | 54.0 [34.7–299.7] | 6.7 [6.1–6.9] | 37.8 | 1.4 |
| 50 | 38.9 [38.7–44.0] | 6.9 [6.8–8.1] | 18.4 | 0.9 |

If p99 rises sharply while util stays <5%, coordination / queueing (not CPU peg) is
already degrading QoS — cite alongside the composition-shift curve.

## 8. Capacity boundary — rate limit vs CPU saturation

**What the sweep measured:** OpenAI live API, single org key, gpt-4o-mini, WSL2 8-logical-core host.

| Signal | Observation | Interpretation |
|--------|-------------|----------------|
| Throughput | ~37–38 sess/min at c=10 **and** c=25; **18/min** at c=50 | Provider rate-limit plateau, not host CPU |
| Host CPU % of wall | **~1.5–2%** per-session; batch util **<2%** median | Host never stressed |
| Binding | **rate_limit** | **Not a CPU-bound N_max** |

**Honest headline:** At c≤50 on a single API key, the binding constraint is **provider rate limits**;
host CPU utilization never exceeded ~2% of wall. N_max=25 and harness-uplift factor **k** from the B3
formula **must not** be quoted as measured CPU saturation — k assumes CPU-bound headroom at N_max.

### 8a. Analytical CPU ceiling (extrapolation, not measured)

Assumptions: 8 logical cores, 85% target utilization, ~**190 ms** batch host CPU/session (c=25 median),
sessions overlap on wall (~7.8 s). Rough capacity:

```
CPU budget ≈ 8 × 0.85 × 1000 ms/s = 6800 ms/s
Per session CPU demand ≈ 190 ms / 7.8 s wall ≈ 24 ms/s equivalent
N_cpu_bound ≈ 6800 / 190 × (7.8s overlap factor) → order **~280–350 concurrent sessions**
```

Rate limit plateau at **~25 concurrent** → CPU ceiling is **~10–14× higher** than where the API stopped the ladder.
FW+POOL ms/session still climbing at c=50, so the true CPU-bound ceiling is **below** this naive extrapolation
(composition shift makes per-session CPU superlinear).

### 8b. Mock CPU-saturation arm (next experiment)

```bash
# WSL — no OPENAI_API_KEY required; result_validity=debug_only
bash apu_characterization/run_sweep_mock_saturation.sh
# or: .\apu_characterization\run_sweep_mock_saturation.ps1
```

Scripted LLM (seeded wall sleeps), levels 50,100,150,200,300,400,500 with
`--saturate-on-cpu-only` (stops only when host util >85%). Artifact:
`out/concurrency_sweep_mock.json`. **Not publishable** for CPU-share headlines.

First mock pass (c=25→50) hit **coordination soft saturation** at util ~13–24%
(throughput fell 192→132 sess/min; FW share 72%→82%; p99 432→1126 ms) — useful QoS
signal, **not** a CPU-bound N_max. Re-run with the updated driver to climb past soft
collapse into a host peg.

### 8c. APU thesis framing (quotable now vs later)

**Quotable now:** composition-shift curve (§3–3b, F1); per-task two-cluster CPU structure (§4–7);
~1.5–2% CPU-of-wall; API rate-limit as deployment-realism finding for metered consumers; p99 QoS (§7b);
mock soft-saturation (throughput collapse + FW growth at util ≪85%) as a coordination-tax preview.

**Wait for mock arm (cpu-only):** measured CPU-bound N_max, measured k, "host CPU saturated at c=X".

**Reframe:** APU case is not "your laptop is out of CPU today on OpenAI" — it is "coordination
(FRAMEWORK+THREADPOOL) is the component whose **share and absolute ms grow with concurrency**, software
cannot shrink it, and unmetered serving stacks (no external TPM shield) will hit it at ~10–14× higher
concurrency than this sweep reached."

## 9. Figures

- `out/figures/f1_category_share_vs_c.png` — category CPU share vs c
- `out/figures/f3_throughput_vs_c.png` — throughput vs c
- `out/figures/f4_turn_transition_p99_vs_c.png` — turn latency vs c

## 10. Reproduce

```bash
python -m apu_characterization.experiments.concurrency_sweep --backend openai --profile mixed --seeds 0,1,2 --levels 5,10,25,50,100 --search-locality remote --allow-dirty
python apu_characterization/tools/sweep_comprehensive_report.py
```
