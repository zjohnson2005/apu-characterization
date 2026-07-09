"""A3 figures for the latency-collapse PROMOTION sweep (mock, debug_only).

Reads ONLY the promotion artifacts
``out/latency_collapse_promo*_s{scale}_c{c}.json`` (primary, retrieve-locality
variant, and seed-extension stems) through
``latency_collapse_report.summarize_artifact``; nothing is re-parsed from raw
JSON by hand and nothing is hand-typed. Writes PNG files to
``out/figures_latency_collapse/``.

Category-based content is c=1 only (Track A decision); c=10 contributes
wall-axis metrics (turn p99) to F-B only.

Figures:
  F-A f_a_harness_share_vs_llm.png   harness share of the turn cycle vs LLM
      median (c=1): strict share, process share, corrected process share
      (remote retrieval, per-seed substitution), extrapolation model curves,
      the strict-process crossover band, a 50 percent reference line, and
      deployment-regime spans on the x-axis.
  F-B f_b_p99_vs_llm.png             p99 turn-transition latency vs LLM
      median at c=1 and c=10 (wall-axis, allowed from c=10), with the
      model-median diagonal y = x and the point where the c=10 p99 curve
      crosses above it.
  F-C f_c_per_category_ms_per_turn.png  per-category ms/turn vs LLM median
      (c=1 only): ORCH_SETUP, ORCH_DISPATCH, TOKENIZATION, SERIALIZATION,
      FRAMEWORK, plus TOOL_COMPUTE dashed and de-emphasized (out of scope).
      Scale-invariance figure; Track B derivation input.

Usage (plain script; the tools package __init__ has heavy imports):
  python apu_characterization/tools/latency_collapse_figures.py \\
      [--out-dir apu_characterization/out] \\
      [--fig-dir apu_characterization/out/figures_latency_collapse]
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
import textwrap
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import latency_collapse_report as lcr  # noqa: E402

DEFAULT_OUT_DIR = Path("apu_characterization/out")
DEFAULT_FIG_DIR = Path("apu_characterization/out/figures_latency_collapse")
PROMO_GLOB = "latency_collapse_promo*_s*_c*.json"

# Deployment regimes annotated on the x-axis (LLM median wait, ms).
REGIMES = (
    ("local-NPU\n0.01-0.05 s", 10, 50, "tab:purple"),
    ("Groq\n0.1-0.3 s", 100, 300, "tab:green"),
    ("fast API\n0.3-1 s", 300, 1000, "tab:orange"),
    ("frontier API\n1-4 s", 1000, 4000, "tab:red"),
)

FC_SOLID_CATS = (
    "ORCH_SETUP",
    "ORCH_DISPATCH",
    "TOKENIZATION",
    "SERIALIZATION",
    "FRAMEWORK",
)


def load_promotion_rows(
    out_dir: Path, glob: str = PROMO_GLOB
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """(primary rows, c=1 audit rows incl. seed extensions, pair cells).

    Mirrors the loading logic of latency_collapse_report.main(): promotion
    stems only, seed-extension rows feed the audit ledger and the matched
    pairs but stay out of the primary tables, retrieve-variant rows feed the
    pairs only.
    """
    rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    primary_seed_maps: dict[tuple[float, int], dict[int, dict[str, Any]]] = {}
    variant_seed_maps: dict[tuple[float, int], dict[int, dict[str, Any]]] = {}
    for path in sorted(out_dir.glob(glob)):
        row = lcr.summarize_artifact(path)
        if row is None:
            continue
        if row["result_validity"] != "debug_only":
            raise SystemExit(
                f"{path.name}: expected debug_only, got {row['result_validity']}"
            )
        key = (row["scale"], row["level"])
        seed_map = (
            variant_seed_maps
            if row["variant"] == "retrieve_remote"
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
            continue
        rows.append(row)
    if not rows:
        raise SystemExit(f"no artifacts matching {glob!r} in {out_dir}")
    pair_cells = lcr.build_pair_cells(primary_seed_maps, variant_seed_maps)
    return rows, audit_rows, pair_cells


def corrected_per_scale(
    level_rows: list[dict[str, Any]],
    pair_cells: list[dict[str, Any]],
) -> list[tuple[float, float]]:
    """Per-scale corrected process ms/turn (remote retrieval).

    Same per-seed substitution as latency_collapse_report.
    corrected_process_band (measured remote counterpart where available,
    otherwise the seed's own matched-pair delta median floored at strict),
    but returns the per-scale medians as (llm_median_ms, corrected_ms)
    instead of collapsing to a band. Consistency with the band function is
    asserted by the caller.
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
        return []
    pooled_delta = statistics.median(all_deltas)
    out: list[tuple[float, float]] = []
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
                else:
                    seed_deltas = deltas_by_seed.get(e["seed"])
                    d = (
                        statistics.median(seed_deltas)
                        if seed_deltas
                        else pooled_delta
                    )
                    floor = e.get("strict_ms_per_turn") or 0.0
                    v = max(v + d, floor)
            vals.append(v)
        if vals:
            out.append((r["llm_median_ms"], statistics.median(vals)))
    return sorted(out)


def _arm_label(rows: list[dict[str, Any]]) -> str:
    labels = sorted({r["arm_label"] for r in rows if r.get("arm_label")})
    if len(labels) != 1:
        raise SystemExit(f"expected one promotion arm label, got {labels}")
    return labels[0]


def _caption(arm_label: str, extra: str = "") -> str:
    text = (
        f"Arm: {arm_label}. Platform: WSL2 (Linux). n=5 seeds per primary "
        "cell (n=3 matched retrieve pairs). Mock LLM: seeded lognormal "
        "sleep, sigma 0.6. Validity: debug_only, mock latency-collapse "
        "promotion class; never quote as production CPU share or latency."
    )
    if extra:
        text += " " + extra
    return "\n".join(textwrap.wrap(text, width=130))


def _finish(fig: Any, ax_or_none: Any, caption: str, path: Path) -> Path:
    fig.text(0.01, 0.01, caption, fontsize=6.5, va="bottom")
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _regime_spans(ax: Any, y_frac: float = 0.97) -> None:
    for name, lo, hi, color in REGIMES:
        ax.axvspan(lo, hi, color=color, alpha=0.07, zorder=0)
        ax.text(
            math.sqrt(lo * hi),
            y_frac,
            name,
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="top",
            fontsize=7,
            color=color,
        )


def fig_f_a(
    c1_rows: list[dict[str, Any]],
    pair_cells: list[dict[str, Any]],
    arm_label: str,
    fig_dir: Path,
) -> Path:
    rows = sorted(c1_rows, key=lambda r: r["llm_median_ms"])
    xs = [r["llm_median_ms"] for r in rows]
    strict_pct = [
        100.0 * r["harness_strict_share_of_turn_cycle"] for r in rows
    ]
    process_pct = [100.0 * r["process_share_of_turn_cycle"] for r in rows]

    c1_cells = [c for c in pair_cells if c["level"] == 1]
    corr = corrected_per_scale(rows, c1_cells)
    band = lcr.corrected_process_band(rows, c1_cells)
    if corr and band is not None:
        lo = min(v for _x, v in corr)
        hi = max(v for _x, v in corr)
        if abs(lo - band["lo"]) > 1e-9 or abs(hi - band["hi"]) > 1e-9:
            raise SystemExit(
                "corrected_per_scale disagrees with corrected_process_band"
            )

    cross = lcr.crossover_range(rows)
    x_lo, x_hi = cross["lo_ms"], cross["hi_ms"]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(
        xs,
        process_pct,
        marker="o",
        color="tab:blue",
        label="process share (upper bound, tool-inclusive)",
    )
    ax.plot(
        xs,
        strict_pct,
        marker="s",
        color="tab:cyan",
        label="harness_strict share (lower bound)",
    )
    if corr:
        cxs = [x for x, _v in corr]
        cys = [100.0 * v / (x + v) for x, v in corr]
        ax.plot(
            cxs,
            cys,
            marker="^",
            color="tab:blue",
            linestyle="-.",
            alpha=0.8,
            label="corrected process share (remote retrieval)",
        )

    # Extrapolation model: cpu/turn is ~scale-invariant, so
    # share(x) = b / (x + b) with b = the extrapolated crossover estimate
    # (the median cpu/turn over the sweep, from crossover_latency_ms).
    x_model = [1.5 * (1.25**i) for i in range(40)]
    for key, est, color in (
        ("process", cross["process"].get("crossover_ms"), "tab:blue"),
        ("strict", cross["strict"].get("crossover_ms"), "tab:cyan"),
    ):
        if est is None:
            continue
        y_model = [100.0 * est / (x + est) for x in x_model]
        ax.plot(
            x_model,
            y_model,
            linestyle=":",
            color=color,
            alpha=0.6,
            label=f"{key} extrapolation model, share = b/(x+b), b = {est:.1f} ms",
        )

    if x_lo is not None and x_hi is not None:
        ax.axvspan(
            x_lo,
            x_hi,
            color="tab:gray",
            alpha=0.25,
            label=f"crossover band {x_lo:.1f}-{x_hi:.1f} ms (extrapolated)",
        )
    ax.axhline(50.0, color="black", linestyle="--", linewidth=0.8, alpha=0.6)
    ax.text(
        4500,
        50.0,
        "50% of turn cycle",
        fontsize=7,
        va="bottom",
        ha="right",
    )
    _regime_spans(ax)

    ax.set_xscale("log")
    ax.set_xlim(2, 6000)
    ax.set_ylim(0, 100)
    ax.set_xlabel("LLM median wait per call (ms, nominal, log scale)")
    ax.set_ylabel("harness share of turn cycle (%)")
    ax.set_title(
        "F-A: harness share of turn cycle vs LLM median wait "
        "(c=1, promotion arm)"
    )
    ax.legend(fontsize=7, loc="center left")
    caption = _caption(
        arm_label,
        "share = ms_per_turn / (LLM median wait + ms_per_turn); "
        "markers = measured c=1 cells (medians over seeds), dotted = "
        "extrapolation below the 20 ms sweep floor.",
    )
    return _finish(fig, ax, caption, fig_dir / "f_a_harness_share_vs_llm.png")


def _diag_crossing(
    pts: list[tuple[float, float]]
) -> tuple[float, float] | None:
    """Log-log interpolated x where p99 rises above y = x (descending x)."""
    pts = sorted(pts)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d0 = math.log(y0) - math.log(x0)
        d1 = math.log(y1) - math.log(x1)
        if d0 >= 0 and d1 < 0:
            frac = d0 / (d0 - d1)
            lx = math.log(x0) + frac * (math.log(x1) - math.log(x0))
            return (math.exp(lx), math.exp(lx))
    return None


def fig_f_b(
    rows: list[dict[str, Any]], arm_label: str, fig_dir: Path
) -> Path:
    fig, ax = plt.subplots(figsize=(10, 6))
    crossing = None
    for level, color, marker in ((1, "tab:blue", "o"), (10, "tab:red", "s")):
        pts = sorted(
            (r["llm_median_ms"], r["turn_transition_p99_ms"])
            for r in rows
            if r["level"] == level
            and r.get("turn_transition_p99_ms") is not None
        )
        if not pts:
            continue
        ax.plot(
            [p[0] for p in pts],
            [p[1] for p in pts],
            marker=marker,
            color=color,
            label=f"c={level} turn-transition p99",
        )
        if level == 10:
            crossing = _diag_crossing(pts)

    lims = (5, 6000)
    ax.plot(
        lims,
        lims,
        linestyle="--",
        color="black",
        alpha=0.5,
        label="model-median diagonal (p99 = LLM median)",
    )
    if crossing is not None:
        ax.plot(
            crossing[0],
            crossing[1],
            marker="X",
            color="tab:red",
            markersize=10,
            linestyle="none",
            label=(
                f"c=10 p99 exceeds LLM median below ~{crossing[0]:.0f} ms"
            ),
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(*lims)
    ax.set_xlabel("LLM median wait per call (ms, nominal, log scale)")
    ax.set_ylabel("turn-transition p99 (ms, log scale)")
    ax.set_title(
        "F-B: p99 turn-transition latency vs LLM median wait (c=1 and c=10)"
    )
    ax.legend(fontsize=7, loc="upper left")
    caption = _caption(
        arm_label,
        "turn transition = llm_response_to_tool_entry wall latency, mock "
        "LLM sleep excluded. c=10 contributes wall-axis metrics only; the "
        "c=10 category-attribution audit limitation does not apply to wall "
        "metrics.",
    )
    return _finish(fig, ax, caption, fig_dir / "f_b_p99_vs_llm.png")


def fig_f_c(
    c1_rows: list[dict[str, Any]], arm_label: str, fig_dir: Path
) -> Path:
    rows = sorted(c1_rows, key=lambda r: r["llm_median_ms"])
    xs = [r["llm_median_ms"] for r in rows]
    fig, ax = plt.subplots(figsize=(10, 6))
    for cat in FC_SOLID_CATS:
        ys = [
            (r.get("category_ms_per_turn") or {}).get(cat) for r in rows
        ]
        ax.plot(
            xs,
            [y if y is not None else float("nan") for y in ys],
            marker="o",
            label=cat,
        )
    tool_ys = [
        (r.get("category_ms_per_turn") or {}).get("TOOL_COMPUTE")
        for r in rows
    ]
    ax.plot(
        xs,
        [y if y is not None else float("nan") for y in tool_ys],
        marker="x",
        linestyle="--",
        color="tab:gray",
        alpha=0.6,
        label="TOOL_COMPUTE (out of scope, dashed)",
    )
    ax.set_xscale("log")
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{x:.0f}" for x in xs])
    ax.set_xlabel("LLM median wait per call (ms, nominal, log scale)")
    ax.set_ylabel("category CPU ms per turn (batch category CPU / LLM calls)")
    ax.set_title(
        "F-C: per-category ms/turn vs LLM median wait "
        "(c=1 only; scale-invariance / Track B input)"
    )
    ax.legend(fontsize=7)
    caption = _caption(
        arm_label,
        "ms/turn = batch category CPU / total LLM calls, median over seeds; "
        "c=1 only per the category-attribution decision.",
    )
    return _finish(
        fig, ax, caption, fig_dir / "f_c_per_category_ms_per_turn.png"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        "--fig-dir", type=Path, default=DEFAULT_FIG_DIR, dest="fig_dir"
    )
    args = parser.parse_args()

    rows, _audit_rows, pair_cells = load_promotion_rows(args.out_dir)
    c1_rows = [r for r in rows if r["level"] == 1]
    arm_label = _arm_label(rows)

    args.fig_dir.mkdir(parents=True, exist_ok=True)
    written = [
        fig_f_a(c1_rows, pair_cells, arm_label, args.fig_dir),
        fig_f_b(rows, arm_label, args.fig_dir),
        fig_f_c(c1_rows, arm_label, args.fig_dir),
    ]
    for p in written:
        print(f"wrote: {p}")


if __name__ == "__main__":
    main()
