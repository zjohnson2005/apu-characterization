# MODELED. Energy budget per agent turn (no direct power measurement)

> **MODELED, NOT MEASURED.** Every joule figure in this document is CPU-time multiplied by an assumed per-core power. RAPL is unavailable under WSL2: the availability probe found no intel-rapl domains under `/sys/class/powercap` (probe script `out/_run_c1_stripped_throttle_rapl.sh`, section 3; verdict "no intel-rapl domains under /sys/class/powercap (expected under WSL2)" recorded in the Jul 9 calibration run's terminal log). The CPU-time inputs are exploratory `debug_only` values (stripped instrumentation, n=3); the promotion run (throttle, n=5), currently in flight, will restate them. Replacement path at the end.

## What this is

This is the energy budget the turn-path structure must beat, not a comparison to built hardware. It answers: at measured CPU-seconds per turn, what does the software turn path cost in energy per turn on the machine that measured it, under stated power assumptions?

## Model

energy per turn = (measured CPU seconds per turn) x (assumed per-core active power)

### Measured CPU-time inputs (exploratory, debug_only, pending promotion restatement)

Both bounds from `out/latency_collapse_report.md` (c=1 table, medians over n=3 seeds, scale-invariant across the 4000 ms to 20 ms ladder):

- harness_strict: 4.5 - 8 ms/turn = 0.0045 - 0.008 CPU-s/turn (ORCH_SETUP + ORCH_DISPATCH + TOKENIZATION + SERIALIZATION only; lower bound, tool bodies and client stack excluded)
- process: 17 - 32 ms/turn = 0.017 - 0.032 CPU-s/turn (whole-process host CPU per LLM call; upper bound, includes tool bodies)

Dispatch granularity, from the per_run blocks of `out/latency_collapse_s2.2222_c1.json`, `out/latency_collapse_s0.1389_c1.json`, and `out/latency_collapse_s0.0111_c1.json`: `orch_dispatch_decisions` = 8 + 10 + 14 = 32 decisions per scale over 19 LLM calls, about 1.7 decisions/turn, at a measured 1.0 - 2.0 ms/decision (`orch_dispatch_us_per_decision`, 1042 - 2005 us across the nine runs).

### Power assumptions (sensitivity structure, SKU TDP not verified)

The measurement host CPU is an Intel Core Ultra 5 325 (`setup_ref.cpu_model` in the latency-collapse JSONs), exposing 8 cores to the WSL2 VM (`env.cores_logical` = `env.cores_physical` = 8, same files). The exact package power of this SKU is not verifiable from project knowledge, so the model presents sensitivity rows rather than a single number. Assumption structure, stated explicitly:

- Package power scenarios: 15 W (mobile-class floor), 28 W (mobile sustained), 65 W (desktop base) chosen as bracketing conventions, not SKU claims.
- Per-core derate: package power / 8 cores, i.e. uniform division under all-core activity. This understates single-active-core draw (boost) and overstates idle-adjacent draw; it is the simplest defensible allocation and is labeled as such.
- WSL2 core count is the VM's view, an additional reason these rows are scenarios, not measurements.

| Package (W) | Per-core (W) = pkg/8 |
|--:|--:|
| 15 | 1.875 |
| 28 | 3.5 |
| 65 | 8.125 |

## Modeled energy per turn

energy = CPU-s/turn x per-core W. Example arithmetic for one cell: 0.008 s x 3.5 W = 0.028 J = 28 mJ.

| Per-core power | strict low (4.5 ms) | strict high (8 ms) | process low (17 ms) | process high (32 ms) |
|--:|--:|--:|--:|--:|
| 1.875 W | 8.4 mJ | 15.0 mJ | 31.9 mJ | 60.0 mJ |
| 3.5 W | 15.8 mJ | 28.0 mJ | 59.5 mJ | 112.0 mJ |
| 8.125 W | 36.6 mJ | 65.0 mJ | 138.1 mJ | 260.0 mJ |

Headline (modeled): the software turn path costs on the order of 8 - 65 mJ/turn on the strict lower bound and 32 - 260 mJ/turn on the process upper bound, depending on the power row. Per dispatch decision (1.0 - 2.0 ms/decision measured, per-run artifacts above): 1.9 - 16.3 mJ/decision across the same power rows (0.001 s x 1.875 W to 0.002 s x 8.125 W).

This is the budget the structure must beat: the same per-turn functions (decode/parse, validation, tokenization/context update, dispatch, envelope, completion, assembly, per `out/turn_path_structure.md`) delivered for well under the strict-band figure per turn, with the margin surviving the promotion-run restatement.

## Fleet-scale arithmetic

At 1e9 turns/day (a fleet-scale assumption, not a measurement):

- CPU time: 1e9 turns x 0.008 s/turn (strict high) = 8.0e6 CPU-s/day; divided by 86400 s/day = 93 cores continuously busy doing nothing but turn-path work. On the process upper bound: 1e9 x 0.032 = 3.2e7 CPU-s/day = 370 cores.
- Energy: 8.0e6 CPU-s x 3.5 W = 28 MJ/day = 7.8 kWh/day (strict high, mid power row); 3.2e7 CPU-s x 8.125 W = 260 MJ/day = 72.2 kWh/day (process high, high power row), i.e. roughly 2.8 - 26 MWh/year across those two corners, for serving-path overhead alone, model inference excluded.

## Replacement path

Bare-metal RAPL on a native Linux host (no WSL2 virtualization layer) replaces this entire model with measured package and per-domain energy counters; it is queued in METHODOLOGY.md open items. Until then every number above is modeled and the promotion run only tightens the CPU-time factor, not the power factor.

## Source ledger

| Number | Source |
|---|---|
| 4.5-8 ms/turn strict, 17-32 ms/turn process | `out/latency_collapse_report.md` (exploratory, debug_only, n=3) |
| 1.7 decisions/turn, 1.0-2.0 ms/decision | per_run blocks of `out/latency_collapse_s2.2222_c1.json`, `out/latency_collapse_s0.1389_c1.json`, `out/latency_collapse_s0.0111_c1.json` |
| CPU model, 8 cores | `setup_ref` / `env` blocks of the same latency-collapse JSONs |
| RAPL unavailability | probe in `out/_run_c1_stripped_throttle_rapl.sh` (section 3), verdict logged in the Jul 9 calibration terminal output |
| 15/28/65 W rows, per-core derate, 1e9 turns/day | stated assumptions, not measurements |
