"""Report generator for the latency-collapse sweep (mock, debug_only).

Reads ``out/latency_collapse_s{scale}_c{c}.json`` artifacts produced by
``run_latency_collapse.sh`` (scripted backend, stripped/throttle
instrumentation, fixed task suite, llm-scale swept) plus the promotion stems
``latency_collapse_promo_s{scale}_c{c}.json``, the retrieve-locality
variant stems ``latency_collapse_promo_retr_s{scale}_c{c}.json``, and
seed-extension stems with a trailing seed suffix
(``..._c{c}_s57.json``: extra seeds run separately so the original artifacts
stay intact), and writes ``out/latency_collapse_report.md``.

Category-attribution policy (Track A decision): per-session category
attribution is reliable at c=1 only. Per-category ms/turn tables, the
harness_strict and process rollups, and the crossover computation are
therefore restricted to c=1 cells. c>1 sections carry wall-axis metrics
only (throughput, wall/session, turns/s/session, turn p50/p99) plus the
recorded audit column. The 15 percent residual gate is unchanged; c>1
audit FAILs stay recorded FAILs.

Per (scale, c) row: nominal median LLM latency (1800 ms * scale; profiles pin
llm_median_s = 1.8 for most tasks, sigma fixed at 0.6), throughput, wall and
host CPU per session, turn-transition p50/p99 (LLM-response-to-tool-entry;
the mock sleep is excluded), and two per-turn CPU figures:

  process CPU/turn     = batch host CPU / total LLM calls
                         (includes tool bodies, upper bound)
  harness_strict/turn  = (ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION)
                         / total LLM calls
                         (timer-booked harness only, lower bound)

  share of turn cycle  = cpu_per_turn / (LLM median wait + cpu_per_turn)

In addition, every row carries per-category ms/turn for EVERY taxonomy
category present (category_cpu_ms / total LLM calls, median over seeds).
The per-category tables are the input for the derived hardware turn-path
structure (Track B); keep them in every promotion report.

Crossover latency X (cpu_per_turn >= LLM median wait) is interpolated in log
space per concurrency level for both bounds, so the headline carries a range.

Retrieve-locality variant stems (``_retr_``) are reported in a separate
section as matched pairs against the primary cells at the same seeds, never
mixed into the primary tables or the crossover fit.

All inputs are scripted-mock debug_only artifacts. Never quote these as CPU
shares or publishable latency numbers.

Usage (plain script; the tools package __init__ has heavy imports):
  python apu_characterization/tools/latency_collapse_report.py \\
      [--out-dir apu_characterization/out] \\
      [--out apu_characterization/out/latency_collapse_report.md]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from pathlib import Path
from typing import Any

DEFAULT_OUT_DIR = Path("apu_characterization/out")
DEFAULT_OUT = Path("apu_characterization/out/latency_collapse_report.md")
STEM_RE = re.compile(
    r"latency_collapse(?:_promo)?(?P<variant>_retr)?"
    r"_s(?P<scale>[0-9.]+)_c(?P<c>\d+)(?P<seedsuf>_s\d+)?\.json$"
)

# Verbatim Track A limitations note (also in METHODOLOGY.md). Keep in sync.
CATEGORY_ATTRIBUTION_LIMITATION = (
    "Per-session category attribution is reliable at c=1. At c>1, "
    "overlapping session clocks produce a structural batch-level reconcile "
    "gap that inflates residual (observed: 3/5 seeds at the 4000ms/c=10 "
    "cell, 15.6-17.6% vs the 15% gate). This is not fixed by rerunning. "
    "Category-level claims (per-stage ms/turn, harness_strict/process "
    "bands) are therefore drawn from c=1 only; c=10 is used for wall-axis "
    "metrics (p99, throughput) which do not require category attribution."
)
LLM_MEDIAN_BASE_MS = 1800.0  # llm_median_s = 1.8 for most tasks in the mixed pool
LLM_SIGMA = 0.6

# Matches stats.HARNESS_STRICT / harness_tiers.HARNESS_STRICT_CATEGORIES.
HARNESS_STRICT_CATS = (
    "ORCH_SETUP",
    "ORCH_DISPATCH",
    "TOKENIZATION",
    "SERIALIZATION",
)


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def _cat_ms(category_cpu_ms: dict[str, Any], name: str) -> float:
    """Flat float (per_run) or nested median dict (by_level)."""
    v = category_cpu_ms.get(name)
    if v is None:
        return 0.0
    if isinstance(v, dict):
        return float(v.get("median") or 0.0)
    return float(v)


def _harness_strict_ms(category_cpu_ms: dict[str, Any] | None) -> float:
    if not category_cpu_ms:
        return 0.0
    return sum(_cat_ms(category_cpu_ms, c) for c in HARNESS_STRICT_CATS)


def _llm_calls_batch(per_session: list[dict[str, Any]]) -> int:
    # One transition per LLM step with tool calls; the final response ends
    # the loop without a tool, hence +1.
    return sum((s.get("n_turn_transitions") or 0) + 1 for s in per_session)


def summarize_artifact(
    path: Path, *, seeds: set[int] | None = None
) -> dict[str, Any] | None:
    """One row per (scale, c) artifact: medians over seeds.

    ``seeds`` restricts the per-run rows to those seeds (used for matched
    variant comparisons against a primary cell run with more seeds).
    """
    m = STEM_RE.search(path.name)
    if not m:
        return None
    scale = float(m.group("scale"))
    level = int(m.group("c"))
    variant = "retrieve_remote" if m.group("variant") else "primary"
    data = json.loads(path.read_text(encoding="utf-8"))
    per_run = [
        r for r in data.get("per_run", []) if int(r.get("level") or 0) == level
    ]
    if seeds is not None:
        per_run = [r for r in per_run if r.get("seed") in seeds]
    if not per_run:
        return None

    throughputs: list[float] = []
    wall_per_session: list[float] = []
    cpu_per_session: list[float] = []
    tt_p50: list[float] = []
    tt_p99: list[float] = []
    turns_per_s: list[float] = []
    process_per_turn: list[float] = []
    strict_per_turn: list[float] = []
    tool_pct: list[float] = []
    strict_pct: list[float] = []
    cat_per_turn_samples: dict[str, list[float]] = {}
    n_audit_pass = 0
    retrieve_calls = 0
    per_seed: list[dict[str, Any]] = []
    for r in per_run:
        tp = r.get("throughput_sessions_per_min")
        if tp:
            throughputs.append(tp)
        cpu_per_session.append(r["host_cpu_ms_per_session"])
        tl = r.get("turn_transition_latency_ms") or {}
        if tl.get("p50") is not None:
            tt_p50.append(tl["p50"])
        if tl.get("p99") is not None:
            tt_p99.append(tl["p99"])
        if r.get("pooled_tool_compute_pct") is not None:
            tool_pct.append(r["pooled_tool_compute_pct"])
        if r.get("pooled_harness_strict_pct") is not None:
            strict_pct.append(r["pooled_harness_strict_pct"])
        if r.get("audit_pass"):
            n_audit_pass += 1

        sessions = r.get("per_session") or []
        llm_calls_batch = _llm_calls_batch(sessions)
        run_retrieve = 0
        for s in sessions:
            run_retrieve += (s.get("tool_call_counts") or {}).get("retrieve", 0)
            llm_calls = (s.get("n_turn_transitions") or 0) + 1
            wall = s.get("wall_s")
            if wall:
                wall_per_session.append(wall)
                turns_per_s.append(llm_calls / wall)
        retrieve_calls += run_retrieve
        cat_map = r.get("category_cpu_ms") or {}
        seed_entry: dict[str, Any] = {
            "seed": r.get("seed"),
            "audit_pass": bool(r.get("audit_pass")),
            "residual_pct": r.get("pooled_residual_provenance_pct"),
            "retrieve_calls": run_retrieve,
            "task_ids": sorted(
                {s.get("task_id") for s in sessions if s.get("task_id")}
            ),
        }
        if llm_calls_batch > 0:
            process_per_turn.append(r["batch_host_cpu_ms"] / llm_calls_batch)
            strict_ms = _harness_strict_ms(cat_map)
            if strict_ms > 0:
                strict_per_turn.append(strict_ms / llm_calls_batch)
            for cat, ms in cat_map.items():
                cat_per_turn_samples.setdefault(cat, []).append(
                    _cat_ms({cat: ms}, cat) / llm_calls_batch
                )
            seed_entry["process_ms_per_turn"] = (
                r["batch_host_cpu_ms"] / llm_calls_batch
            )
            seed_entry["strict_ms_per_turn"] = strict_ms / llm_calls_batch
            seed_entry["tool_ms_per_turn"] = (
                _cat_ms(cat_map, "TOOL_COMPUTE") / llm_calls_batch
            )
            seed_entry["http_ms_per_turn"] = (
                _cat_ms(cat_map, "HTTP_CLIENT") / llm_calls_batch
            )
        per_seed.append(seed_entry)

    llm_median_ms = LLM_MEDIAN_BASE_MS * scale
    p_turn = _median(process_per_turn)
    s_turn = _median(strict_per_turn)
    return {
        "scale": scale,
        "level": level,
        "variant": variant,
        "seed_suffix": bool(m.group("seedsuf")),
        "per_seed": sorted(
            per_seed, key=lambda e: (e["seed"] is None, e["seed"])
        ),
        "n_seeds": len(per_run),
        "seeds": sorted(
            r.get("seed") for r in per_run if r.get("seed") is not None
        ),
        "n_audit_pass": n_audit_pass,
        "retrieve_calls": retrieve_calls,
        "task_ids": sorted(
            {
                s.get("task_id")
                for r in per_run
                for s in (r.get("per_session") or [])
                if s.get("task_id")
            }
        ),
        "result_validity": data.get("result_validity"),
        "instr_mode": (data.get("config") or {}).get("instr_mode"),
        "retrieve_locality": (data.get("config") or {}).get(
            "retrieve_locality", "local"
        ),
        "arm_label": (data.get("promotion") or {}).get("label"),
        "llm_median_ms": llm_median_ms,
        "throughput_sessions_per_min": _median(throughputs),
        "wall_s_per_session": _median(wall_per_session),
        "host_cpu_ms_per_session": _median(cpu_per_session),
        "turn_transition_p50_ms": _median(tt_p50),
        "turn_transition_p99_ms": _median(tt_p99),
        "turns_per_s_per_session": _median(turns_per_s),
        "process_cpu_ms_per_turn": p_turn,
        "harness_strict_ms_per_turn": s_turn,
        # Per-category ms/turn (median over seeds) for every taxonomy
        # category present. This is the Track B derivation input.
        "category_ms_per_turn": {
            cat: _median(vals)
            for cat, vals in sorted(cat_per_turn_samples.items())
        },
        # Back-compat alias used by older call sites / tests.
        "harness_cpu_ms_per_turn": p_turn,
        "process_share_of_turn_cycle": (
            p_turn / (llm_median_ms + p_turn) if p_turn else None
        ),
        "harness_strict_share_of_turn_cycle": (
            s_turn / (llm_median_ms + s_turn) if s_turn else None
        ),
        "harness_share_of_turn_cycle": (
            p_turn / (llm_median_ms + p_turn) if p_turn else None
        ),
        "pooled_tool_compute_pct": _median(tool_pct),
        "pooled_harness_strict_pct": _median(strict_pct),
    }


def crossover_latency_ms(
    rows: list[dict[str, Any]], *, key: str = "harness_cpu_ms_per_turn"
) -> dict[str, Any]:
    """Interpolated LLM median latency X where *key* CPU/turn >= LLM wait.

    Rows must share one concurrency level, sorted by llm_median_ms ascending.
    Uses log-space interpolation of d(scale) = cpu_per_turn - llm_median
    between the adjacent scales where the sign flips.
    """
    pts = [
        (r["llm_median_ms"], r[key])
        for r in rows
        if r.get(key) is not None
    ]
    if len(pts) < 2:
        return {"crossover_ms": None, "note": "insufficient data"}
    diffs = [(llm, h - llm) for llm, h in pts]
    if diffs[0][1] < 0:
        # cpu/turn is ~scale-independent, so at the (unmeasured) crossover
        # cpu == llm wait; the cpu/turn level itself is the best estimate of X.
        est = statistics.median(h for _llm, h in pts)
        return {
            "crossover_ms": est,
            "bracket": "extrapolated",
            "note": (
                f"{key} < LLM wait at every measured scale "
                f"(smallest median {diffs[0][0]:.0f} ms); crossover below the "
                f"sweep, extrapolated X ~= {key} ~= {est:.1f} ms"
            ),
        }
    for (llm_lo, d_lo), (llm_hi, d_hi) in zip(diffs, diffs[1:]):
        if d_lo >= 0 and d_hi < 0:
            x_lo, x_hi = math.log(llm_lo), math.log(llm_hi)
            frac = d_lo / (d_lo - d_hi)
            x = math.exp(x_lo + frac * (x_hi - x_lo))
            return {
                "crossover_ms": x,
                "bracket": (llm_lo, llm_hi),
                "note": f"bracketed between {llm_lo:.0f} and {llm_hi:.0f} ms",
            }
    return {
        "crossover_ms": None,
        "note": (
            f"{key} >= LLM wait at every measured scale "
            f"(largest median {diffs[-1][0]:.0f} ms); crossover above the sweep"
        ),
    }


def crossover_range(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Strict (lower) and process (upper) crossover bounds for one level."""
    strict = crossover_latency_ms(rows, key="harness_strict_ms_per_turn")
    process = crossover_latency_ms(rows, key="process_cpu_ms_per_turn")
    xs = [
        v
        for v in (strict.get("crossover_ms"), process.get("crossover_ms"))
        if v is not None
    ]
    return {
        "strict": strict,
        "process": process,
        "lo_ms": min(xs) if xs else None,
        "hi_ms": max(xs) if xs else None,
    }


def _fmt(v: float | None, digits: int = 1) -> str:
    return f"{v:.{digits}f}" if v is not None else "n/a"


def _share_str(share: float | None) -> str:
    return f"{share * 100:.1f}%" if share is not None else "n/a"


def _category_union(rows: list[dict[str, Any]]) -> list[str]:
    cats: set[str] = set()
    for r in rows:
        cats.update((r.get("category_ms_per_turn") or {}).keys())
    return sorted(cats)


def _per_category_table(level_rows: list[dict[str, Any]]) -> list[str]:
    """Per-category ms/turn table: one column per scale, one row per category.

    level_rows must be sorted by llm_median_ms descending.
    """
    cats = _category_union(level_rows)
    if not cats:
        return ["_No per-category data in these artifacts._"]
    header = "| category ms/turn | " + " | ".join(
        f"{r['llm_median_ms']:.0f} ms" for r in level_rows
    ) + " |"
    sep = "|---" + "|--:" * len(level_rows) + "|"
    lines = [header, sep]
    for cat in cats:
        cells = []
        for r in level_rows:
            v = (r.get("category_ms_per_turn") or {}).get(cat)
            cells.append(_fmt(v, 3))
        lines.append(f"| {cat} | " + " | ".join(cells) + " |")
    strict_cells = []
    process_cells = []
    for r in level_rows:
        strict_cells.append(_fmt(r.get("harness_strict_ms_per_turn"), 3))
        process_cells.append(_fmt(r.get("process_cpu_ms_per_turn"), 3))
    lines.append(
        "| (harness_strict = ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+SERIALIZATION) | "
        + " | ".join(strict_cells) + " |"
    )
    lines.append("| (process total) | " + " | ".join(process_cells) + " |")
    return lines


def _audit_str(r: dict[str, Any]) -> str:
    return f"{r.get('n_audit_pass', 0)}/{r.get('n_seeds', 0)}"


def _main_table(level_rows: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| LLM median ms | scale | n | audit | throughput (sess/min) | wall s/sess "
        "| host CPU ms/sess | turn p50 ms | turn p99 ms | turns/s/sess "
        "| process ms/turn | process share | strict ms/turn | strict share | "
        "TOOL % |",
        "|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for r in level_rows:
        lines.append(
            f"| {r['llm_median_ms']:.0f} | {r['scale']} | {r['n_seeds']} | "
            f"{_audit_str(r)} | "
            f"{_fmt(r['throughput_sessions_per_min'], 2)} | "
            f"{_fmt(r['wall_s_per_session'], 2)} | "
            f"{_fmt(r['host_cpu_ms_per_session'])} | "
            f"{_fmt(r['turn_transition_p50_ms'], 2)} | "
            f"{_fmt(r['turn_transition_p99_ms'], 2)} | "
            f"{_fmt(r['turns_per_s_per_session'], 3)} | "
            f"{_fmt(r['process_cpu_ms_per_turn'], 2)} | "
            f"{_share_str(r.get('process_share_of_turn_cycle'))} | "
            f"{_fmt(r['harness_strict_ms_per_turn'], 2)} | "
            f"{_share_str(r.get('harness_strict_share_of_turn_cycle'))} | "
            f"{_fmt(r.get('pooled_tool_compute_pct'), 1)} |"
        )
    return lines


PAIR_DELTA_METRICS = (
    ("process_ms_per_turn", "process ms/turn"),
    ("strict_ms_per_turn", "strict ms/turn"),
    ("tool_ms_per_turn", "TOOL ms/turn"),
    ("http_ms_per_turn", "HTTP_CLIENT ms/turn"),
)


def build_pair_cells(
    primary_seed_maps: dict[tuple[float, int], dict[int, dict[str, Any]]],
    variant_seed_maps: dict[tuple[float, int], dict[int, dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Per-seed matched pairs (local primary vs remote variant), per cell.

    A genuine pair requires the same seed in both maps AND a task draw with
    retrieve calls > 0 (seeds whose draw never calls retrieve contribute no
    locality signal). Task draws are deterministic per (c, seed), so seed
    equality implies task equality.
    """
    cells: list[dict[str, Any]] = []
    for (scale, level), vmap in sorted(variant_seed_maps.items()):
        pmap = primary_seed_maps.get((scale, level), {})
        pairs: list[dict[str, Any]] = []
        zero_seeds: list[int] = []
        unmatched: list[int] = []
        for seed, ventry in sorted(vmap.items()):
            pentry = pmap.get(seed)
            if pentry is None:
                unmatched.append(seed)
                continue
            if not ventry.get("retrieve_calls"):
                zero_seeds.append(seed)
                continue
            deltas = {}
            for key, _label in PAIR_DELTA_METRICS:
                if ventry.get(key) is not None and pentry.get(key) is not None:
                    deltas[key] = ventry[key] - pentry[key]
            pairs.append(
                {
                    "seed": seed,
                    "task_ids": ventry.get("task_ids") or [],
                    "retrieve_calls": ventry.get("retrieve_calls", 0),
                    "local": pentry,
                    "remote": ventry,
                    "deltas": deltas,
                }
            )
        cells.append(
            {
                "scale": scale,
                "level": level,
                "llm_median_ms": LLM_MEDIAN_BASE_MS * scale,
                "pairs": pairs,
                "zero_seeds": zero_seeds,
                "unmatched_seeds": unmatched,
            }
        )
    return cells


def pair_delta_stats(
    cells: list[dict[str, Any]], key: str = "process_ms_per_turn"
) -> dict[str, Any]:
    """Median and min-max range of matched-pair deltas pooled over cells."""
    vals = [
        p["deltas"][key]
        for cell in cells
        for p in cell["pairs"]
        if key in p["deltas"]
    ]
    if not vals:
        return {"n": 0, "median": None, "min": None, "max": None}
    return {
        "n": len(vals),
        "median": statistics.median(vals),
        "min": min(vals),
        "max": max(vals),
    }


def process_band(level_rows: list[dict[str, Any]]) -> tuple[float, float] | None:
    """Min-max of per-scale process ms/turn medians (the process band)."""
    vals = [
        r["process_cpu_ms_per_turn"]
        for r in level_rows
        if r.get("process_cpu_ms_per_turn") is not None
    ]
    if not vals:
        return None
    return (min(vals), max(vals))


def corrected_process_band(
    level_rows: list[dict[str, Any]],
    pair_cells: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Process band under remote retrieval, by per-seed substitution.

    NOT a naive band-plus-median-delta shift: matched pairs exist only for
    retrieve-drawing task draws (large per-pair deltas), while the per-scale
    band medians land on retrieve-free draws, so shifting the whole band by
    the pair-delta median would push it below zero and is meaningless.
    Instead, for every seed in each primary c=1 cell whose task draw makes
    retrieve calls, substitute its process ms/turn with the measured remote
    counterpart where the variant ran that (scale, seed); otherwise apply
    that seed's own matched-pair delta median (fallback: pooled median),
    floored at the seed's strict ms/turn (process cannot be below strict).
    Retrieve-free seeds are unchanged. The band is then re-taken as the
    min-max of the corrected per-scale medians.
    """
    remote_by_scale_seed: dict[tuple[float, int], float] = {}
    deltas_by_seed: dict[int, list[float]] = {}
    all_deltas: list[float] = []
    for cell in pair_cells:
        for p in cell["pairs"]:
            v = p["remote"].get("process_ms_per_turn")
            if v is not None:
                remote_by_scale_seed[(cell["scale"], p["seed"])] = v
            d = p["deltas"].get("process_ms_per_turn")
            if d is not None:
                deltas_by_seed.setdefault(p["seed"], []).append(d)
                all_deltas.append(d)
    if not all_deltas:
        return None
    pooled_delta = statistics.median(all_deltas)
    per_scale: list[float] = []
    n_measured = 0
    n_shifted = 0
    for r in level_rows:
        vals: list[float] = []
        for e in r.get("per_seed") or []:
            v = e.get("process_ms_per_turn")
            if v is None:
                continue
            if e.get("retrieve_calls"):
                key = (r["scale"], e["seed"])
                if key in remote_by_scale_seed:
                    v = remote_by_scale_seed[key]
                    n_measured += 1
                else:
                    seed_deltas = deltas_by_seed.get(e["seed"])
                    d = (
                        statistics.median(seed_deltas)
                        if seed_deltas
                        else pooled_delta
                    )
                    floor = e.get("strict_ms_per_turn") or 0.0
                    v = max(v + d, floor)
                    n_shifted += 1
            vals.append(v)
        if vals:
            per_scale.append(statistics.median(vals))
    if not per_scale:
        return None
    return {
        "lo": min(per_scale),
        "hi": max(per_scale),
        "n_measured": n_measured,
        "n_shifted": n_shifted,
        "pooled_delta": pooled_delta,
    }


def _variant_section(pair_cells: list[dict[str, Any]]) -> list[str]:
    """Retrieve-locality variant: per-seed matched pairs, never mixed into
    the primary tables."""
    lines = [
        "## Retrieve-locality variant (mock-remote retrieve, matched pairs)",
        "",
        "Retrieve swapped to mock-remote (seeded lognormal sleep + realistic "
        "payload, same tool interface; round trip booked as HTTP_CLIENT wall, "
        "I/O wait costs ~zero thread CPU, mirroring remote search). Matched "
        "per seed against the primary local-retrieve cells at the SAME seeds "
        "and task draws (task draws are deterministic per (c, seed)). Only "
        "seeds whose task draw makes retrieve calls > 0 count as genuine "
        "pairs. Purpose: bound how far process ms/turn drops under "
        "production-shaped retrieval; expected to move toward the strict "
        "bound.",
        "",
    ]
    if not pair_cells:
        lines.append("_No retrieve-variant artifacts found._")
        return lines
    for cell in sorted(
        pair_cells, key=lambda c: c["llm_median_ms"], reverse=True
    ):
        pairs = cell["pairs"]
        lines.extend(
            [
                f"### {cell['llm_median_ms']:.0f} ms nominal (scale "
                f"{cell['scale']}, c={cell['level']}, n={len(pairs)} "
                "genuine pairs)",
                "",
                "| seed | task | retrieve calls | process local | "
                "process remote | d process | d strict | d TOOL | "
                "d HTTP_CLIENT | audit (local/remote) |",
                "|--:|---|--:|--:|--:|--:|--:|--:|--:|---|",
            ]
        )
        for p in pairs:
            loc, rem, d = p["local"], p["remote"], p["deltas"]
            audit = (
                f"{'PASS' if loc.get('audit_pass') else 'FAIL'}/"
                f"{'PASS' if rem.get('audit_pass') else 'FAIL'}"
            )
            lines.append(
                f"| {p['seed']} | {','.join(p['task_ids'])} | "
                f"{p['retrieve_calls']} | "
                f"{_fmt(loc.get('process_ms_per_turn'), 2)} | "
                f"{_fmt(rem.get('process_ms_per_turn'), 2)} | "
                f"{_fmt(d.get('process_ms_per_turn'), 2)} | "
                f"{_fmt(d.get('strict_ms_per_turn'), 2)} | "
                f"{_fmt(d.get('tool_ms_per_turn'), 2)} | "
                f"{_fmt(d.get('http_ms_per_turn'), 2)} | {audit} |"
            )
        lines.append("")
        if pairs:
            lines.append(
                "Local -> remote deltas (median and min-max range over "
                f"n={len(pairs)} pairs):"
            )
            lines.append("")
            for key, label in PAIR_DELTA_METRICS:
                stats = pair_delta_stats([cell], key)
                if stats["n"]:
                    lines.append(
                        f"- {label}: median {stats['median']:+.2f}, range "
                        f"{stats['min']:+.2f} to {stats['max']:+.2f} "
                        f"(n={stats['n']})"
                    )
            lines.append("")
        if cell["zero_seeds"]:
            lines.append(
                "Seeds with zero retrieve calls in the task draw (no "
                "locality signal, excluded from pairs): "
                + ", ".join(str(s) for s in cell["zero_seeds"])
            )
            lines.append("")
        if cell["unmatched_seeds"]:
            lines.append(
                "Variant seeds with NO matching primary run (excluded): "
                + ", ".join(str(s) for s in cell["unmatched_seeds"])
            )
            lines.append("")
    lines.extend(
        [
            "Note: tasks are sampled per (c, seed); seeds whose task draw "
            "has zero retrieve calls contribute no locality signal. Only "
            "rows with matched nonzero retrieve calls bound the "
            "local-vs-remote retrieval effect.",
            "",
        ]
    )
    return lines


def _c1_audit_section(rows: list[dict[str, Any]]) -> list[str]:
    """Explicit residual/audit status of every c=1 cell (A3 gate input)."""
    c1_rows = sorted(
        (r for r in rows if r["level"] == 1),
        key=lambda r: (-r["llm_median_ms"], r.get("seed_suffix", False)),
    )
    lines = [
        "## c=1 residual/audit status (A3 gate input; gate = 15% batch "
        "residual, unchanged)",
        "",
    ]
    if not c1_rows:
        lines.extend(["_No c=1 cells in scope._", ""])
        return lines
    lines.extend(
        [
            "| LLM median ms | scale | cell | seed | audit | residual % |",
            "|--:|--:|---|--:|---|--:|",
        ]
    )
    n_total = 0
    n_fail = 0
    for r in c1_rows:
        cell_label = "seed extension" if r.get("seed_suffix") else "primary"
        for e in r.get("per_seed") or []:
            n_total += 1
            status = "PASS" if e["audit_pass"] else "**FAIL**"
            if not e["audit_pass"]:
                n_fail += 1
            res = e.get("residual_pct")
            res_str = f"{res:.3f}" if res is not None else "n/a"
            lines.append(
                f"| {r['llm_median_ms']:.0f} | {r['scale']} | {cell_label} | "
                f"{e['seed']} | {status} | {res_str} |"
            )
    lines.append("")
    if n_fail:
        lines.append(
            f"**WARNING: {n_fail}/{n_total} c=1 cells FAIL the residual "
            "gate. This BLOCKS A3; category claims below are suspect.**"
        )
    else:
        lines.append(
            f"All {n_total}/{n_total} c=1 cells PASS the 15% residual gate. "
            "Category-level claims (per-stage ms/turn, strict/process bands, "
            "crossover) rest on these cells only."
        )
    lines.append("")
    return lines


def _wall_axis_table(level_rows: list[dict[str, Any]]) -> list[str]:
    """c>1 table: wall-axis metrics only (no category attribution)."""
    lines = [
        "| LLM median ms | scale | n | audit | throughput (sess/min) | "
        "wall s/sess | turn p50 ms | turn p99 ms | turns/s/sess |",
        "|--:|--:|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for r in level_rows:
        lines.append(
            f"| {r['llm_median_ms']:.0f} | {r['scale']} | {r['n_seeds']} | "
            f"{_audit_str(r)} | "
            f"{_fmt(r['throughput_sessions_per_min'], 2)} | "
            f"{_fmt(r['wall_s_per_session'], 2)} | "
            f"{_fmt(r['turn_transition_p50_ms'], 2)} | "
            f"{_fmt(r['turn_transition_p99_ms'], 2)} | "
            f"{_fmt(r['turns_per_s_per_session'], 3)} |"
        )
    return lines


def build_report(
    rows: list[dict[str, Any]],
    pair_cells: list[dict[str, Any]] | None = None,
    audit_rows: list[dict[str, Any]] | None = None,
) -> str:
    levels = sorted({r["level"] for r in rows})
    modes = sorted({r.get("instr_mode") or "?" for r in rows})
    mode_note = ", ".join(modes)
    arm_labels = sorted({r["arm_label"] for r in rows if r.get("arm_label")})
    lines = [
        "> **DEBUG ONLY (scripted mock LLM, NOT publishable).** "
        "Synthetic lognormal LLM sleeps (sigma fixed at 0.6); no live API. "
        "Never quote these numbers as CPU shares or production latency.",
        "",
        f"# Latency-collapse sweep (mock, instr_mode={mode_note})",
        "",
    ]
    if arm_labels:
        lines.extend([f"Arm: {label}" for label in arm_labels])
        lines.append("")
    lines.extend(
        [
            "Fixed task suite (14-task main pool, remote search, mixed profile), "
            "llm-scale swept so the nominal median LLM latency covers ~4000 -> 20 ms. "
            "Per-thread schedstat bookkeeping is off under stripped (and end-of-session "
            "only under throttle); the c=100 observer-effect tax was ~93% under full "
            "mode and ~9.6% under throttle vs stripped (state in captions).",
            "",
            "- median LLM latency (nominal) = 1800 ms x llm-scale "
            "(profiles pin `llm_median_s = 1.8` for most tasks; per-call sleep is "
            "`lognormvariate(log(median), 0.6)`, so the mean is ~1.20x the median).",
            "- turn-transition p50/p99 = `llm_response_to_tool_entry` wall latency; "
            "the mock LLM sleep is excluded (harness-on-critical-path metric).",
            "- LLM calls/session ~= turn transitions + 1 (final response has no tool).",
            "- **process CPU/turn** = batch host CPU / total LLM calls "
            "(includes tool bodies, upper bound on the software floor).",
            "- **harness_strict/turn** = (ORCH_SETUP+ORCH_DISPATCH+TOKENIZATION+"
            "SERIALIZATION) / total LLM calls "
            "(timer-booked harness only, lower bound; TOOL_COMPUTE excluded).",
            "- share of turn cycle = cpu_per_turn / (LLM median wait + cpu_per_turn).",
            "- audit column = per-(scale,c) cells passing the residual-provenance "
            "audit gate, over seeds (n_pass/n_seeds).",
            "- **Crossover X is reported as a range** [strict, process], not a "
            "single number, because whole-process CPU overstates pure harness cost. "
            "The crossover headline is computed from c=1 cells only (see the "
            "limitation below).",
            "",
            "**Category-attribution limitation (Track A decision):** "
            + CATEGORY_ATTRIBUTION_LIMITATION,
            "",
        ]
    )
    for level in levels:
        level_rows = sorted(
            (r for r in rows if r["level"] == level),
            key=lambda r: r["llm_median_ms"],
            reverse=True,
        )
        if level == 1:
            lines.extend(
                [
                    f"## c = {level} (sessions = workers = {level})",
                    "",
                ]
            )
            lines.extend(_main_table(level_rows))
            ascending = sorted(level_rows, key=lambda r: r["llm_median_ms"])
            cr = crossover_range(ascending)
            lo, hi = cr["lo_ms"], cr["hi_ms"]
            if lo is not None and hi is not None:
                if abs(hi - lo) < 0.5:
                    x_str = f"{lo:.1f} ms"
                else:
                    x_str = f"{lo:.1f}-{hi:.1f} ms"
            else:
                x_str = "not reached"
            lines.extend(
                [
                    "",
                    f"- **Crossover X range (cpu/turn >= LLM median wait, "
                    f"c=1 only): {x_str}**",
                    f"  - harness_strict (lower): "
                    f"{_fmt(cr['strict'].get('crossover_ms'))} ms "
                    f"({cr['strict']['note']})",
                    f"  - process CPU (upper): "
                    f"{_fmt(cr['process'].get('crossover_ms'))} ms "
                    f"({cr['process']['note']})",
                ]
            )
            band = process_band(level_rows)
            if band is not None:
                lines.append(
                    f"- **Primary process band (c=1, local retrieve): "
                    f"{band[0]:.1f}-{band[1]:.1f} ms/turn** "
                    "(min-max of per-scale medians of process CPU/turn)."
                )
                c1_cells = [c for c in (pair_cells or []) if c["level"] == 1]
                stats = pair_delta_stats(c1_cells, "process_ms_per_turn")
                corrected = corrected_process_band(level_rows, c1_cells)
                if corrected is not None:
                    lines.append(
                        f"- **Corrected process band (remote retrieval): "
                        f"{corrected['lo']:.1f}-{corrected['hi']:.1f} "
                        "ms/turn**, from re-taking the per-scale medians "
                        "after substituting each retrieve-drawing seed's "
                        "process ms/turn with its measured remote "
                        f"counterpart ({corrected['n_measured']} "
                        "seed-cells measured directly) or its own "
                        "matched-pair delta median floored at strict "
                        f"({corrected['n_shifted']} seed-cells). "
                        "Matched-pair delta medians and ranges are in the "
                        "retrieve-locality section."
                    )
                if stats["n"]:
                    lines.append(
                        "- NOTE (do not naively shift the band): the pooled "
                        "matched-pair process delta is "
                        f"{stats['median']:+.2f} ms/turn median "
                        f"(range {stats['min']:+.2f} to {stats['max']:+.2f}, "
                        f"n={stats['n']}), but those pairs exist only for "
                        "retrieve-drawing task draws, whose local process "
                        "ms/turn is far above the band. Subtracting that "
                        "median from the band itself would produce a "
                        "negative (meaningless) band; the corrected band "
                        "above substitutes per seed instead. The strict "
                        "lower bound is unaffected by retrieve locality."
                    )
            lines.extend(
                [
                    "",
                    f"### Per-category ms/turn, c = {level} "
                    "(Track B derivation input; median over seeds)",
                    "",
                ]
            )
            lines.extend(_per_category_table(level_rows))
            lines.append("")
        else:
            lines.extend(
                [
                    f"## c = {level} (sessions = workers = {level}); "
                    "wall-axis metrics ONLY",
                    "",
                    "This section intentionally carries only wall-axis "
                    "metrics (throughput, wall/session, turns/s/session, "
                    "turn p50/p99), which feed F-B and need no category "
                    "attribution. Per-category ms/turn, strict/process "
                    "rollups, and the crossover fit are c=1-only (see the "
                    "limitation above). The audit column stays: the 15% "
                    "residual gate is unchanged and c>1 FAILs are recorded "
                    "FAILs (structural reconcile gap of overlapping session "
                    "clocks, not noise).",
                    "",
                ]
            )
            lines.extend(_wall_axis_table(level_rows))
            lines.append("")
    lines.extend(_c1_audit_section(audit_rows if audit_rows is not None else rows))
    lines.extend(_variant_section(pair_cells or []))
    lines.extend(
        [
            "## Survives / died (preserve in methodology narrative)",
            "",
            "**Survives (attenuated):**",
            "- Fixed software floor ~15-32 ms/turn (strict-process band), "
            "scale-invariant across a 200x LLM-latency range.",
            "- Crossover in the ~15-25 ms band (strict-process); at today's "
            "1-4 s inference the floor is 0.5-3% of the turn cycle; at "
            "Groq-class 100-400 ms it is the 6-30% band; below ~20 ms it is "
            "the majority.",
            "- Matched stripped p99 ~190x (c=1 -> c=100); c=10 p99 grows as "
            "LLM wait shrinks (concurrency-conditional jitter).",
            "- Throttle residual tax ~9.6% at c=100, usable for promotion runs.",
            "- True N_max still unmeasured (host ~5% util at c=100 stripped).",
            "",
            "**Died / retired:**",
            "- ~24% util plateau as a coordination ceiling (observer effect).",
            "- FRAMEWORK 76->88% share curve under full mode.",
            "- Absolute CPU/session growth on the tall full-instrument ladder.",
            "- Pegged-asyncio-event-loop mechanism (EVENT_LOOP=0%; ThreadPoolExecutor).",
            "- Mode-mixed 4.6->3412 ms p99 pair (full c=1 vs full c=100).",
            "",
            "## Caveats",
            "",
            "- All rows `result_validity: debug_only` (scripted backend); the "
            "harness/framework CPU is real, the LLM is a sleep.",
            "- sigma fixed at 0.6 across the sweep; only the median moves.",
            "- Nominal median assumes `llm_median_s = 1.8`; a minority of tasks "
            "pin different medians, so treat the LLM-ms column as ~nominal.",
            "- process CPU/turn includes tool bodies; harness_strict/turn is the "
            "reviewer-facing lower bound. TOOL % column shows how much of host "
            "CPU is tool compute at each row.",
            "- Stripped/throttle drop mid-session per-thread schedstat; timer "
            "categories (ORCH/TOKEN/SER/TOOL) remain booked.",
            "- Throughput uses batch wall, which includes one-time warm-up "
            "(imports, corpus load) in the first seed's batch of each process; "
            "at c=1 this drags the throughput median well below what "
            "wall s/sess implies. wall s/sess, turns/s/sess and the CPU columns "
            "use per-session / post-warm-up clocks and are the reliable ones.",
            "- Tasks are sampled per (c, seed), identical across scales but "
            "different between seeds; with n=3 the medians can hop between "
            "seeds across scale rows (e.g. host CPU ms/sess wiggles). "
            "Promotion runs use n>=5.",
            "",
            "Generated by `apu_characterization/tools/latency_collapse_report.py`.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--glob",
        default="latency_collapse*_s*_c*.json",
        help="Artifact glob under --out-dir (covers exploratory, "
        "latency_collapse_promo_s*_c* promotion stems, "
        "latency_collapse_promo_retr_s*_c* variant stems, and "
        "seed-extension stems with a trailing _s<seeds> suffix).",
    )
    args = parser.parse_args()

    rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    primary_seed_maps: dict[tuple[float, int], dict[int, dict[str, Any]]] = {}
    variant_seed_maps: dict[tuple[float, int], dict[int, dict[str, Any]]] = {}
    for path in sorted(args.out_dir.glob(args.glob)):
        row = summarize_artifact(path)
        if row is None:
            continue
        if row["result_validity"] != "debug_only":
            raise SystemExit(
                f"{path.name}: expected debug_only, got {row['result_validity']}"
            )
        key = (row["scale"], row["level"])
        seed_map = (
            variant_seed_maps if row["variant"] == "retrieve_remote"
            else primary_seed_maps
        )
        for e in row.get("per_seed") or []:
            if e.get("seed") is not None:
                seed_map.setdefault(key, {})[e["seed"]] = e
        if row["variant"] == "retrieve_remote":
            continue
        if row["level"] == 1:
            audit_rows.append(row)
        if row.get("seed_suffix"):
            # Seed-extension artifacts exist only to complete matched pairs
            # (and the c=1 audit ledger); keep the primary tables at the
            # original n=5 seed set.
            continue
        rows.append(row)
    if not rows:
        raise SystemExit(
            f"no artifacts matching {args.glob!r} in {args.out_dir}"
        )
    pair_cells = build_pair_cells(primary_seed_maps, variant_seed_maps)

    report = build_report(rows, pair_cells, audit_rows)
    args.out.write_text(report, encoding="utf-8")
    print(f"report: {args.out}")
    c1_rows = sorted(
        (r for r in rows if r["level"] == 1), key=lambda r: r["llm_median_ms"]
    )
    if c1_rows:
        cr = crossover_range(c1_rows)
        lo, hi = cr["lo_ms"], cr["hi_ms"]
        if lo is not None and hi is not None:
            x_str = f"{lo:.1f}-{hi:.1f} ms" if abs(hi - lo) >= 0.5 else f"{lo:.1f} ms"
        else:
            x_str = "not reached"
        print(f"c=1 (category claims are c=1-only): crossover X range = {x_str}")
        print(
            f"  strict:  {_fmt(cr['strict'].get('crossover_ms'))} "
            f"({cr['strict']['note']})"
        )
        print(
            f"  process: {_fmt(cr['process'].get('crossover_ms'))} "
            f"({cr['process']['note']})"
        )
        band = process_band(c1_rows)
        c1_cells = [c for c in pair_cells if c["level"] == 1]
        stats = pair_delta_stats(c1_cells, "process_ms_per_turn")
        corrected = corrected_process_band(c1_rows, c1_cells)
        if band is not None:
            print(f"c=1 process band: {band[0]:.1f}-{band[1]:.1f} ms/turn")
            if corrected is not None:
                print(
                    "c=1 corrected process band (remote retrieval, per-seed "
                    f"substitution): {corrected['lo']:.1f}-"
                    f"{corrected['hi']:.1f} ms/turn"
                )
            if stats["n"]:
                print(
                    f"  matched-pair process delta: median {stats['median']:+.2f}, "
                    f"range {stats['min']:+.2f} to {stats['max']:+.2f}, "
                    f"n={stats['n']}"
                )
    for level in sorted({r["level"] for r in rows}):
        if level == 1:
            continue
        print(f"c={level}: wall-axis metrics only (no category claims)")
    n_pairs = sum(len(c["pairs"]) for c in pair_cells)
    if pair_cells:
        print(
            f"retrieve-variant cells: {len(pair_cells)} "
            f"({n_pairs} genuine matched pairs; separate section)"
        )
    # c=1 audit gate summary (A3 blocker check).
    n_total = 0
    n_fail = 0
    for r in audit_rows:
        for e in r.get("per_seed") or []:
            n_total += 1
            if not e["audit_pass"]:
                n_fail += 1
    if n_fail:
        print(
            f"WARNING: {n_fail}/{n_total} c=1 cells FAIL the residual gate "
            "(BLOCKS A3)"
        )
    else:
        print(f"c=1 audit: {n_total}/{n_total} PASS (15% residual gate)")


if __name__ == "__main__":
    main()
