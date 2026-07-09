# Open questions (tail-latency / fan-out collaborators)

Plain-language backlog for someone building a Claude Code (or other framework)
adapter around the same audit and turn-path questions.

## 1. FO-01 residual (~7.9%)

On the publishable v3 replication, FO-01 (9-way search fan-out in one LLM turn)
shows median residual ~7.9% of host CPU (per-session values ~6.6-10.7%, all
under the 15% gate). Leading hypothesis: instrumentation overhead under
fan-out (short-lived executor/HTTP threads finishing after the last sample
burst), consistent with the observer-effect finding at high concurrency in the
mock arm (full-mode schedstat bookkeeping dominating on-CPU samples). An
independent measurement on a different agent framework, with the same residual
invariant, would be strong evidence either way.

## 2. Concurrency / THREADPOOL scaling

Unresolved. Live OpenAI ladder blocked on API rate-limit around c=25-50 while
host util stayed ~2%. That is not an active parallel effort for host-bound
N_max; mock saturation / instr_mode work is the substitute track and remains
`debug_only` for CPU-share headlines.

## 3. Best headline finding (verify before citing)

From `out/latency_collapse_promo_report.md` (mock, throttle, n=5, still
`debug_only` - state the mock caveat in every caption):

- Fixed per-turn software/harness cost is roughly scale-invariant across a
  ~200x LLM-latency sweep at c=1.
- **harness_strict** (ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION):
  about **4.1-7.0 ms/turn** across scales (table medians).
- **Primary process band** (local retrieve): **10.2-16.0 ms/turn**.
- **Corrected process band** (remote retrieve substitution): **4.2-11.9 ms/turn**.
- **Crossover X range** (cpu/turn >= LLM median wait, c=1): **6.2-11.8 ms**
  (strict lower ~6.2, process upper ~11.8).

Negligible at multi-second API latencies; dominant as model response time drops
toward tens of ms. Do not quote these as production CPU shares - the LLM is a
seeded sleep; use them as harness-floor / crossover evidence for THIS instrument
under the stated promotion class in `VERIFIABLE_DATA.md`.
