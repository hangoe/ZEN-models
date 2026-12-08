"""Precision of the near-optimal space found by every T run, at one cost cut (thesis Fig. A9).

One radar with the six design spokes of Fig. 7 (heat electrification, CO2 storage
utilisation and imported biomass in 2034 / 2050), all at the same absolute cost cut
(CUT_PERCENT above each run's own C*; T0 and T1 have their own C* because of their 5 time steps).
Each spoke holds one thin bar per run, in the run colours of Fig. A7/A8: light = outer
approximation, dark = hull of the solved designs. A run is precise where the two agree.
Fixed physical scales as in Fig. 7: both spokes of a metric run from 0 to its larger (2050)
physical maximum, written at the rim between them; rings at 0-100 %. The run IDs are written
at the rim of the first spoke (Heat 2034).

The cut is +0.01 % above C*: 5 % of the slack of the 0.2 %-slack runs (T0, T4, T5, T6) and
1 % of the slack of the 1 %-slack runs, the tightest cut every run can show. Runs whose
folder is not on disk (e.g. T11 while it is running) are left out.
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

from ..paths import MGA_RESULTS_DIR
from ..style import ETH_GREY, REPORT_WIDTH, save_figure
from .limit_radar import INK, METRIC_COLOR, MUTED, NAME, R_ORIGIN, RING_TEXTS, SIZE, max_label
from .polytope import (
    METRICS,
    RUN_FOLDERS,
    RUN_TOLERANCE,
    YEARS,
    cost_limit_ranges,
    extra_cost_bn,
    load_run_polytope,
    physical_max,
    radar_max,
)
from .run_tests import RUN_COLOR, RUN_NOTE

CUT_PERCENT = 0.01  # % above C*
RUN_ORDER = ["T0", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T11"]  # clockwise within a spoke
SPOKES = [(m, y) for m in METRICS for y in YEARS]
STEP = 2 * np.pi / len(SPOKES)
THETA = {spoke: i * STEP for i, spoke in enumerate(SPOKES)}
SECTOR = 0.82  # share of a spoke's sector filled by its run bars
OUTER_ALPHA = 0.35
RINGS = 4  # radial grid rings


def load_cut(run_id: str) -> dict | None:
    """{"inner"/"outer": {spoke: (lo, hi)}} at the cut, plus the cost slack; None if not on disk."""
    if not (MGA_RESULTS_DIR / RUN_FOLDERS[run_id]).exists():
        print(f"  {run_id}: not on disk, skipping")
        return None
    poly = load_run_polytope(run_id)
    idx = {name: i for i, name in enumerate(poly.names)}
    fraction = CUT_PERCENT / 100 / poly.epsilon  # of the run's own slack
    result = cost_limit_ranges(poly, idx, fraction)
    top = {metric: radar_max(poly, metric) for metric in METRICS}  # physical
    span = {(m, y): top[m] if m == "biomass" else 100 * top[m] / physical_max(poly, m, y) for m, y in SPOKES}
    return {**result, "epsilon": poly.epsilon, "c_star": poly.c_star, "top": top, "span": span}


def label(run_id: str, epsilon: float) -> str:
    note = f", {RUN_NOTE[run_id]}" if run_id in RUN_NOTE else ""
    return f"{run_id}: tol {RUN_TOLERANCE[run_id]}, slack {100 * epsilon:g}%{note}"


def style(ax, r_max: float) -> None:
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_rorigin(-R_ORIGIN * r_max)
    ax.set_ylim(0, r_max)
    ax.set_xticks([THETA[s] - STEP / 2 for s in SPOKES])  # grid lines between the spokes
    ax.set_xticklabels([])
    ax.set_yticks(np.linspace(0, r_max, RINGS + 1))
    ax.set_yticklabels([])
    ax.grid(color="#CCCCCC", linewidth=0.5)
    for ring in ("polar", "inner"):
        ax.spines[ring].set_color("#BBBBBB")
        ax.spines[ring].set_linewidth(0.6)


LABELLED_SPOKE = ("heat", 2034)  # spoke whose bars carry the run IDs
RUN_ID_R = 1.04  # radius where the run IDs start
LABELLED_SPOKE_R = 1.42  # its spoke name sits outside the run IDs


def spoke_labels(ax, r_max: float) -> None:
    for spoke in SPOKES:
        metric, year = spoke
        r = LABELLED_SPOKE_R if spoke == LABELLED_SPOKE else 1.2
        ax.text(THETA[spoke], r_max * r, f"{NAME[metric]}\n{year}", ha="center", va="center",
                fontsize=SIZE["value"] - 0.5, color=METRIC_COLOR[metric], linespacing=0.95)


def ring_labels(ax, r_max: float, texts: list[str]) -> None:
    """Ring values along the grid line between the last and the first spoke."""
    theta = 2 * np.pi - STEP / 2
    for r, text in zip(np.linspace(0, r_max, len(texts)), texts):
        ax.text(theta, r, text, ha="center", va="center", fontsize=SIZE["value"] - 2, color=MUTED, zorder=7,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.2))


def max_labels(ax, r_max: float, top: dict) -> None:
    """Physical maximum of each metric at the rim, on the grid line between its two spokes."""
    for metric in METRICS:
        ax.text(THETA[metric, YEARS[0]] + STEP / 2, r_max, max_label(top[metric], metric), ha="center",
                va="center", fontsize=SIZE["value"] - 2, color=METRIC_COLOR[metric], zorder=7,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.2))


def run_thetas(n: int) -> tuple[list[float], float]:
    """Angular offsets of the n run bars within a spoke's sector, and their width."""
    width = SECTOR * STEP / n
    return [(k - (n - 1) / 2) * width for k in range(n)], width


def full_circle(ax) -> None:
    """Polar axes autoscale the angle to the data; keep the whole circle."""
    ax.set_thetalim(0, 2 * np.pi)


def run_id_label(ax, theta: float, run_id: str) -> None:
    """Run ID just outside the rim, reading outwards along the bar."""
    angle = 90 - np.degrees(theta)  # polar: 0 at north, clockwise -> text angle from east
    flip = not -90 <= angle <= 90
    ax.text(theta, RUN_ID_R, run_id, rotation=angle + (180 if flip else 0), rotation_mode="anchor",
            ha="right" if flip else "left", va="center", fontsize=SIZE["value"] - 1.5,
            color=RUN_COLOR[run_id], fontweight="bold")


def precision_radar(name: str) -> None:
    runs = {rid: data for rid in RUN_ORDER if (data := load_cut(rid)) is not None}
    offsets, width = run_thetas(len(runs))
    fig, ax = plt.subplots(figsize=(REPORT_WIDTH, 4.8), subplot_kw={"projection": "polar"})
    fig.subplots_adjust(left=0.2, right=0.8, top=0.80, bottom=0.27)

    style(ax, 1.0)
    for (rid, data), offset in zip(runs.items(), offsets):
        color = RUN_COLOR[rid]
        for spoke in SPOKES:
            theta = (THETA[spoke] + offset) % (2 * np.pi)
            s = data["span"][spoke]
            (olo, ohi), (ilo, ihi) = data["outer"][spoke], data["inner"][spoke]
            ax.bar(theta, max((ohi - olo) / s, 0.01), bottom=olo / s, width=0.92 * width, color=color,
                   alpha=OUTER_ALPHA, linewidth=0, zorder=3)
            ax.bar(theta, max((ihi - ilo) / s, 0.01), bottom=ilo / s, width=0.5 * width, color=color,
                   linewidth=0, zorder=4)
            if spoke == LABELLED_SPOKE:
                run_id_label(ax, theta, rid)
    full_circle(ax)
    spoke_labels(ax, 1.0)
    ring_labels(ax, 1.0, RING_TEXTS)
    tops = {rid: data["top"] for rid, data in runs.items()}
    top = next(iter(tops.values()))
    assert all(np.allclose(list(t.values()), list(top.values())) for t in tops.values()), tops
    max_labels(ax, 1.0, top)
    bn = sorted({round(extra_cost_bn(CUT_PERCENT, data["c_star"]), 1) for data in runs.values()})
    bn_text = f"{bn[0]:g}" if len(bn) == 1 else f"{bn[0]:g}-{bn[-1]:g}"
    fig.text(0.5, 0.985, f"Near-optimal ranges at cost $\\leq$ +{CUT_PERCENT:g}% above $C^*$ (+{bn_text} bn EUR)",
             ha="center", va="top",
             fontsize=SIZE["title"] - 1, fontweight="bold", color=INK)

    run_handles = [Patch(facecolor=RUN_COLOR[rid], label=label(rid, data["epsilon"])) for rid, data in runs.items()]
    key_handles = [Patch(facecolor=ETH_GREY, alpha=OUTER_ALPHA, label="outer approximation (light)"),
                   Patch(facecolor=ETH_GREY, label="hull of solved designs (dark)")]
    fig.legend(handles=run_handles + key_handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=2,
               fontsize=SIZE["legend"] - 1.5, frameon=False, handlelength=1.1, handletextpad=0.5,
               columnspacing=1.2, labelspacing=0.35)
    save_figure(fig, name, dpi=200)
