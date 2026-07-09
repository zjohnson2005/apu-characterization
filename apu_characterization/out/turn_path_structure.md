> **EXPLORATORY / DEBUG_ONLY BASIS.** Every latency-collapse number below comes from the stripped-instrumentation exploratory sweep (scripted mock LLM, n=3 seeds, `result_validity: debug_only`). A promotion run (throttle instrumentation, n=5, audit gates) is in flight; all per-turn and per-stage numbers in this document will be restated from that artifact before any advisor-facing or paper use. Live-agent composition numbers cited from `out/replication_remote_search_v3.md` are publishable (v3.1, n=5, audit PASS) subject to VERIFIABLE_DATA.md caveats.

# The agent turn-path structure: derivation from measurement

This document derives the structure of the per-turn agent serving path (stream decode/parse -> validation -> tokenization/context update -> dispatch decision -> tool-call envelope -> completion handling -> next-turn assembly) as a single pipeline, with every stage justified by a measured cost share. Hardware is the shape the data draws; no implementation is proposed here.

## 1. What the structure must absorb

### 1.1 Measured per-category cost per turn

Source artifacts: `out/latency_collapse_s2.2222_c1.json` (nominal LLM median 4000 ms), `out/latency_collapse_s0.1389_c1.json` (250 ms), `out/latency_collapse_s0.0111_c1.json` (20 ms). Each contains three runs (seeds 0, 1, 2 -> tasks CH-01, CH-02, RH-02, identical across scales) with per-run `category_cpu_ms` and per-session `n_turn_transitions`.

Arithmetic: LLM calls per run = n_turn_transitions + 1 (final response has no tool), so per scale the pool is (4+1) + (5+1) + (7+1) = 19 LLM calls. Pooled ms/turn per category = sum of the three per-run `category_cpu_ms` values / 19.

| Category (ms/turn, pooled over 3 runs) | 4000 ms LLM | 250 ms LLM | 20 ms LLM |
|---|--:|--:|--:|
| ORCH_SETUP | 3.63 | 1.75 | 2.97 |
| ORCH_DISPATCH | 3.32 | 2.73 | 1.93 |
| TOKENIZATION | 2.71 | 2.28 | 2.50 |
| SERIALIZATION | 0.052 | 0.021 | 0.017 |
| harness_strict subtotal | 9.71 | 6.78 | 7.42 |
| FRAMEWORK | 2.04 | 1.55 | 2.17 |
| HTTP_CLIENT | 0.024 | 0.008 | 0.008 |
| GC | 0.0015 | 0.0005 | 0.0007 |
| TOOL_COMPUTE | 45.3 | 36.0 | 26.2 |

Cross-check against the report medians: `out/latency_collapse_report.md` computes per-run strict ms/turn and takes the median over seeds, giving 7.10 / 6.06 / 4.56 at the same three scales. The pooled values above run higher because pooling weights seed 0 (CH-01, a tokenization- and setup-heavy run) by its CPU rather than suppressing it as an off-median seed. Both views are reported; the promotion run (n=5) will settle which is representative.

Scale-invariance: the strict subtotal moves only 6.8 to 9.7 ms/turn while nominal LLM latency moves 200x (4000 ms to 20 ms). Per-turn harness cost is a property of the turn path, not of the model behind it. (`out/latency_collapse_report.md` states the same as a 4.5-8 ms/turn strict band and 17-32 ms/turn process band across the full six-scale ladder.)

Dispatch decision granularity, same files: `orch_dispatch_decisions` = 8, 10, 14 per run (constant across scales), so 32 decisions / 19 LLM calls = about 1.7 decisions per turn, at a measured `orch_dispatch_us_per_decision` of roughly 1.0-2.0 ms/decision (1042-2005 us across the nine runs).

### 1.2 Mapping taxonomy categories to turn-path stages

| Turn-path stage | Taxonomy categories | Measured ms/turn (range across the 3 scales, pooled) |
|---|---|--:|
| Stream decode/parse + tool-call envelope | SERIALIZATION, HTTP_CLIENT (client parse where present) | 0.02 - 0.08 |
| Validation + next-turn assembly | ORCH_SETUP slice, FRAMEWORK | 3.30 - 5.80 |
| Tokenization / context update | TOKENIZATION | 2.28 - 2.71 |
| Dispatch decision + completion handling | ORCH_DISPATCH | 1.93 - 3.32 |

Every stage in the pipeline carries a measured number; no stage is postulated without one.

Where the mapping is approximate, stated explicitly:

- ORCH_SETUP is not internally split between validation and next-turn assembly; the current timers book it as one region. A sub-timer split is a targeted follow-up; the promotion run will tighten the aggregate but not the split.
- Decode/parse is under-represented under the scripted backend: there is no live HTTP stream, so SERIALIZATION + HTTP_CLIENT here capture envelope handling only. In the live v3.1 run the client-stack cost is visible as the harness_broad minus harness_strict gap, 71.7 - 36.4 = 35.3 percentage points of host CPU (`out/replication_remote_search_v3.md`), which contains HTTP_CLIENT, PROMPT_ASSEMBLY, CONTEXT_MGMT, and LOGGING. The promotion run plus the live c=50 tax check (deferred queue) sharpen this stage's number.
- FRAMEWORK is diffuse by construction (LangGraph internals, thread handoff) and is assigned to the assembly stage as the closest functional home; this is the weakest single assignment in the table.
- n=3 with per-seed task sampling means single-seed outliers move the pooled numbers (seed 0 CH-01 tokenization is the visible case); promotion runs use n=5.

## 2. Why software cannot absorb it

**Diffusion.** In the publishable v3.1 c=1 composition (`out/replication_remote_search_v3.md`), harness_strict is 36.4 percent [IQR 34.0-43.7] of host CPU and harness_broad is 71.7 percent [64.1-82.3]. The 35.3-point gap between them lives in client libraries, prompt assembly, context management, and logging; per-task detail shows the same spread (CH-01: ORCH_setup 38.9 percent, ORCH_dispatch 16.2 percent, THREADPOOL 14.3 percent, LLM_HTTP_CPU 10.0 percent, `out/replication_remote_search_v3_per_task.md`). No single application-owned function owns this cost; there is no hot loop to rewrite.

**Scale-invariance.** Per-turn cost is flat across a 200x model-latency range (section 1.1; `out/latency_collapse_report.md`). The cost is per-message fixed work, so faster models do not dilute it; they expose it. As inference latency falls, the same milliseconds become a growing share of the turn cycle (0.2 percent strict share at 4000 ms; 18.6 percent at 20 ms, c=1 table in the report).

**Precedent from the layer below.** The deep learning literature documents the same cost class one layer down: framework overhead that stays fixed per invocation while accelerators speed up the math, so the framework share of latency grows as hardware improves. Fernandez, Kahn, Na, Bisk, and Strubell, "The Framework Tax: Disparities Between Inference Efficiency in NLP Research and Deployment" (EMNLP 2023) name and measure this effect for DL inference stacks. This is a motivation citation from the literature, not a repo artifact. That cost class was not fixed by optimizing any one framework; it moved into compiled runtimes and dedicated serving paths.

**Pre-empting "just optimize LangGraph."** Three measured reasons this does not close the gap: (a) the majority of the broad-band cost sits outside LangGraph proper, in the client stack and interpreter services (diffusion numbers above); (b) the strict band is already the lower bound with tool bodies and client stack excluded, and it alone reaches 18.6 percent of the turn cycle at 20 ms inference (`out/latency_collapse_report.md`); (c) the framework-tax precedent shows point-optimizing one framework leaves the per-message fixed-work class intact, because the class is a property of general-purpose software stacks handling per-message control flow, not of any single library's inefficiency.

## 3. What performance the structure must deliver (derived, not chosen)

The software floor, exploratory: harness_strict 4.5-8 ms/turn (`out/latency_collapse_report.md`). Target regime: sub-10 ms inference.

Share arithmetic: share of turn cycle = cpu / (LLM wait + cpu). For the tax to return to sub-10 percent at a 10 ms model latency: cpu / (10 + cpu) <= 0.10 gives cpu <= 1.11 ms/turn. Round down to a 1.0 ms/turn total budget. Against the measured strict band this is a 4.5x to 8x reduction; delivering "well under" 1 ms (for example 0.5 ms, tax about 4.8 percent) requires 9x to 16x. If the FRAMEWORK cost the structure also absorbs is included (pooled mean 1.92 ms/turn, section 1.1), the effective floor is about 9.9 ms/turn pooled mean and the required reduction is about 10x to the 1.0 ms budget.

Per-stage budgets, scaled from the measured strict composition (pooled means across the three scales: ORCH_SETUP 2.78, ORCH_DISPATCH 2.66, TOKENIZATION 2.50, SERIALIZATION 0.03; total 7.97 ms/turn; shares 34.9 / 33.4 / 31.3 / 0.4 percent):

| Stage | Measured (pooled mean ms/turn) | Share of strict | Budget at 1.0 ms total | Required reduction |
|---|--:|--:|--:|--:|
| Validation + next-turn assembly (ORCH_SETUP slice) | 2.78 | 34.9% | 0.35 ms | 8.0x |
| Dispatch decision + completion handling (ORCH_DISPATCH) | 2.66 | 33.4% | 0.33 ms | 8.1x |
| Tokenization / context update (TOKENIZATION) | 2.50 | 31.3% | 0.31 ms | 8.1x |
| Decode/parse + envelope (SERIALIZATION) | 0.03 | 0.4% | 0.01 ms | within budget |

FRAMEWORK's 1.92 ms/turn must either be absorbed into the fixed-path assembly stage within its 0.35 ms budget or eliminated by the fixed-shape execution model itself; it gets no separate budget because it corresponds to no separate function.

## 4. Required operating properties, each from a measurement

**Fixed-shape per-message work.** The per-category regularity across a 200x latency range (section 1.1 table; F-C input) shows each turn performs the same bounded set of operations regardless of model speed or task seed; decision count per turn is likewise stable (1.7 decisions/turn, section 1.1). The structure can therefore be a fixed pipeline over fixed-shape messages rather than a general interpreter.

**Per-session state at concurrency.** Sessions are independent and all mutable state is keyed by session: at c=100 the host ran 100 concurrent sessions at 86.2 ms host CPU/session with 4.9 percent median utilization (`out/concurrency_sweep_mock_stripped.md` / `.json`), and at c=10 per-turn strict cost is unchanged from c=1 (5.16-6.36 vs 4.56-7.82 ms/turn, `out/latency_collapse_report.md`). Capacity is bounded by session-state handling and coordination, not by per-session arithmetic; the structure needs session-indexed state, not shared state.

**Tail determinism as a first-class property.** The matched stripped pair: turn-transition p99 is 3.4 ms at c=1 (`out/concurrency_sweep_mock_c1_anchor_stripped.json`, report table in the `.md`) versus 639.4 ms at c=100 (`out/concurrency_sweep_mock_stripped.json`), a ratio of 639.4 / 3.4 = 188, about 190x, while median utilization stays under 5 percent. And at c=10 the p99 rises as model latency falls: 26.32 ms p99 at the 20 ms nominal median (p50 2.10 ms), so the harness tail alone exceeds the model's median wait (`out/latency_collapse_report.md`, c=10 table). Jitter, not mean cost, degrades first. A structure that meets section 3's budgets on average but not at p99 fails exactly where the software fails; fixed-latency staging is therefore derived from the data, not assumed.

## 5. What is out of scope, by measurement

TOOL_COMPUTE (26.2-45.3 ms/turn pooled here, 20.9-33.4 percent of host CPU across c=1 scales, section 1.1 files and `out/latency_collapse_report.md`) is deployment-dependent application compute, not turn-path work: the search-locality ablation precedent showed it moves off-host with tool placement (remote vs local arms, VERIFIABLE_DATA.md), and the A2 retrieve-variant run in flight will quantify the remaining on-host share. The structure carries tool-call envelopes; it does not execute tool bodies.

## 6. Feasibility, one sentence

The dispatch stage already has a cycle-accurate prototype measuring 16.2 cycles per completion steady-state in RTL cosimulation (`per_transaction_cycles` in `orchestration_engine/characterization/out/phase2/cosim_stream.json`), well under the 0.33 ms stage budget of section 3.

## 7. Closing figure: pipeline silhouette

Figure spec: one horizontal pipeline, stages as blocks in turn order; each block annotated with its measured ms/turn (exploratory, to be restated from the promotion run) above and its derived budget below; TOOL_COMPUTE drawn outside the pipeline boundary as an off-path callout; a session-state store drawn under the pipeline, keyed by session id, touched by the assembly and context stages.

```mermaid
flowchart LR
    subgraph TURN_PATH [Turn path: measured ms/turn -> budget at 1.0 ms total]
        A["Stream decode/parse + envelope<br/>meas 0.02-0.08 -> budget 0.01"]
        B["Validation + next-turn assembly<br/>meas 3.30-5.80 -> budget 0.35"]
        C["Tokenization / context update<br/>meas 2.28-2.71 -> budget 0.31"]
        D["Dispatch decision + completion<br/>meas 1.93-3.32 -> budget 0.33"]
        A --> B --> C --> D
    end
    D -.->|next turn| A
    S[("Per-session state<br/>keyed by session id<br/>(c=100 sessions concurrent)")]
    B <-.-> S
    C <-.-> S
    T["TOOL_COMPUTE 26-45 ms/turn<br/>out of scope (off-path,<br/>deployment-dependent)"]
    D -.->|envelope only| T
```

ASCII equivalent for the paper figure draft:

```text
        +----------------+   +----------------+   +----------------+   +----------------+
 ---->  | decode/parse   |-->| validation +   |-->| tokenization / |-->| dispatch +     |----> (next turn)
        | + envelope     |   | next-turn asm  |   | context update |   | completion     |
        | 0.02-0.08 ms   |   | 3.30-5.80 ms   |   | 2.28-2.71 ms   |   | 1.93-3.32 ms   |
        | budget 0.01    |   | budget 0.35    |   | budget 0.31    |   | budget 0.33    |
        +----------------+   +--------+-------+   +--------+-------+   +-------+--------+
                                      |                    |                   |
                             +--------v--------------------v-------+           | envelope only
                             |  per-session state (session-keyed,  |           v
                             |  100 concurrent sessions measured)  |   [ TOOL_COMPUTE: off-path,
                             +-------------------------------------+     26-45 ms/turn, out of scope ]
```

## Source ledger

| Number | Source artifact |
|---|---|
| Per-category ms/turn, decisions/turn, us/decision | `out/latency_collapse_s2.2222_c1.json`, `out/latency_collapse_s0.1389_c1.json`, `out/latency_collapse_s0.0111_c1.json` (per_run blocks) |
| Strict band 4.5-8 ms/turn, process band 17-32 ms/turn, shares vs scale, c=10 table | `out/latency_collapse_report.md` |
| harness_strict 36.4%, harness_broad 71.7% (live, publishable) | `out/replication_remote_search_v3.md` |
| CH-01 per-task composition (THREADPOOL 14.3% etc.) | `out/replication_remote_search_v3_per_task.md` |
| p99 3.4 ms at c=1 (stripped) | `out/concurrency_sweep_mock_c1_anchor_stripped.json` / `.md` |
| p99 639.4 ms, 86.2 ms/session, util 4.9% at c=100 (stripped) | `out/concurrency_sweep_mock_stripped.json` / `.md` |
| 16.2 cycles per completion (cosim) | `cosim_stream.json`, full path cited once in section 6 |
| Framework-tax precedent | Fernandez et al., EMNLP 2023 (literature, not a repo artifact) |
