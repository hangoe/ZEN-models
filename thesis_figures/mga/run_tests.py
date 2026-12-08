"""Convergence and computational effort of the MGA runs (thesis Fig. A7, A8, table data).

The runs are listed in runs/mga_runs.csv (run_id, Euler job IDs, settings): V = calibration
runs with the earlier model version, Z = calibration runs with the first version of
ZEN-Europe, T = runs with ZEN-Europe as used in the thesis. The figures show T runs only,
grouped by the one setting that differs (EFFECTS); a paired effect is drawn only when both
runs exist. The tables keep all runs.

  convergence   (a) all T runs (CI lines only, log x axis), (b)-(i) one panel per effect:
                95 % CI lower bound of the share of well-explored directions (solid, left
                axis) and implied tolerance (dashed, right log axis) over the number of
                evaluations. The implied tolerance is the smallest tolerance_explore the
                sampled directions would already meet. One legend with all runs and the
                line styles below the panels, no legends in the panels.
  effort        one row per effect: evaluations until stop, median solve time per batch
                round, elapsed job time, peak memory and CPU efficiency (from sacct,
                slurm_usage.json; hatched time bar = sum of the solve rounds only, a lower
                bound, where no sacct record exists).
  tables        mga_run_tests_results.csv (results per run) and
                single_model_runs_resources.csv (Euler resources of single cost-optimal
                solves of the earlier model version, 1/3/10/20 time steps per year).

slurm_usage.json files are written by prep/import_slurm_usage.py from a sacct dump.
"""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from zen_garden_plugins.mga.polytope_io import load_polytope

from ..paths import MGA_RESULTS_DIR, MGA_RUNS_CSV, REPO_ROOT, SINGLE_SOLVE_USAGE_DIR, TABLES_DIR
from ..style import (
    ETH_BLUE,
    ETH_BRONZE,
    ETH_GREEN,
    ETH_GREY,
    ETH_PETROL,
    ETH_PURPLE,
    ETH_RED,
    REPORT_WIDTH,
    eth_tint,
    save_figure,
)

GREY = ETH_GREY


def load_runs() -> dict[str, dict]:
    """run_id -> row of runs/mga_runs.csv (empty cells as None)."""
    table = pd.read_csv(MGA_RUNS_CSV, dtype=str, keep_default_na=False)
    runs = {}
    for row in table.to_dict("records"):
        row = {k: (v if v != "" else None) for k, v in row.items()}
        row["thesis"] = row["role"] == "thesis"
        # completed job last, failed or cancelled attempts before it
        row["jobs"] = tuple(row["other_jobs"].split(";") if row["other_jobs"] else ()) + \
            ((row["job_id"],) if row["job_id"] else ())
        runs[row["run_id"]] = row
    return runs


RUNS = load_runs()

# Effect groups: (tag, panel title, [(run_id, legend text)]). T runs only; the title names
# what is held fixed, the legend only the setting that differs. All runs: 1 ts per year,
# tolerance 0.1, cost slack 1 %, batch 16, 7 axes, own normalisation, unless stated.
EFFECTS: list[tuple[str, str, list[tuple[str, str]]]] = [
    ("tolerance", "Tolerance",
     [("T2", "tol 0.1"), ("T3", "tol 0.01")]),
    ("dimensions", "Number of axes",
     [("T2", "7 axes"), ("T7", "9 axes (+ EV share)"), ("T11", "13 axes (+ EV, 3 years)")]),
    ("cost_slack_tol001", "Cost slack (tol 0.01)",
     [("T3", "slack 1%"), ("T5", "slack 0.2%")]),
    ("cost_slack_tol01", "Cost slack (tol 0.1)",
     [("T2", "slack 1%"), ("T4", "slack 0.2%")]),
    ("cost_slack_5ts", "Cost slack (5 ts per year)",
     [("T1", "slack 1%"), ("T0", "slack 0.2%")]),
    ("normalisation", "Normalisation",
     [("T5", "own bounds"), ("T6", "bounds of T3")]),
    ("batch", "Batch size",
     [("T2", "batch 16"), ("T8", "batch 4")]),
    ("time_resolution", "Time series resolution",
     [("T2", "1 ts per year"), ("T1", "5 ts per year")]),
]
PAIRED_EFFECTS = {tag for tag, _, members in EFFECTS if len(members) == 2}

# One colour per run, the same in every figure. T0 (the main run) black, T2 (the reference
# in most panels) a light shade of T4's red (T4 = T2 with slack 0.2 %), the others one ETH
# colour each.
RUN_COLOR: dict[str, str] = {
    "T0": "#000000", "T2": eth_tint(ETH_RED, 0.45), "T3": ETH_BLUE, "T5": ETH_PETROL, "T4": ETH_RED, "T6": ETH_BRONZE,
    "T1": ETH_GREY, "T7": ETH_GREEN, "T11": eth_tint(ETH_GREEN, 0.45), "T8": ETH_PURPLE,
}
assert len(set(RUN_COLOR.values())) == len(RUN_COLOR), "run colours must be unique"

# What sets a run apart from the T2/T3/T5 family (legends of Fig. A7 and the radars).
RUN_NOTE = {"T0": "5 ts per year, main run", "T1": "5 ts per year", "T6": "T3's normalisation", "T7": "9 axes incl. EV share",
            "T11": "13 axes incl. EV, 3 years", "T8": "batch 4"}


def run_text(run_id: str) -> str:
    """Legend text: run ID, tolerance, cost slack and what else sets the run apart."""
    run = RUNS[run_id]
    note = f", {RUN_NOTE[run_id]}" if run_id in RUN_NOTE else ""
    return f"{run_id}: tol {float(run['tolerance_explore']):g}, slack {100 * float(run['cost_slack']):g}%{note}"


def mem_kb(text: str) -> float:
    return float(text[:-1]) * {"K": 1, "M": 1024, "G": 1024 ** 2, "T": 1024 ** 3}[text[-1].upper()]


def usage_metrics(usage: dict) -> dict:
    return {
        "elapsed_hours": usage["elapsed_seconds"] / 3600,
        "max_rss_gib": usage["max_rss_kb"] / 1024 ** 2,
        "mem_efficiency_pct": 100 * usage["max_rss_kb"] / mem_kb(usage["req_mem"]),
        "cpu_efficiency_pct": 100 * usage["total_cpu_seconds"] / (usage["elapsed_seconds"] * usage["alloc_cpus"]),
    }


def load_run(run_id: str) -> dict | None:
    """Polytope, per-iteration history and sacct usage of one run (None if not on disk)."""
    run = RUNS[run_id]
    run_dir = MGA_RESULTS_DIR / run["folder"] if run["folder"] else None
    summaries = sorted(run_dir.glob("*_batch_summary")) if run_dir and run_dir.exists() else []
    poly_files = sorted(summaries[0].glob("polytope*.npz")) if summaries else []
    if not poly_files:
        print(f"  {run_id}: not on disk ({run['status']}), skipping")
        return None
    poly = load_polytope(poly_files[0])
    diagnostics = pd.read_csv(summaries[0] / "diagnostics.csv")
    batch_size = int(poly.run["batch_size"])
    n_initial = sum(1 for origin in poly.point_origin if origin != "iterate")
    implied = diagnostics.get("implied_threshold_for_tolerance", pd.Series(np.nan, index=diagnostics.index))
    history = pd.DataFrame({
        "n_queries": n_initial + diagnostics["iteration"].astype(int) * batch_size,
        "ci_lower": diagnostics["ci_lower"].astype(float),
        "round_seconds": diagnostics["wall_time_seconds"].astype(float),
        "implied": implied.astype(float),
    })
    usage_file = run_dir / "slurm_usage.json"
    return {"poly": poly, "history": history,
            "usage": json.loads(usage_file.read_text()) if usage_file.exists() else None}


def load_all() -> dict:
    return {run_id: data for run_id in RUNS if (data := load_run(run_id)) is not None}


def present_members(tag: str, members: list[tuple[str, str]], loaded: dict) -> list[tuple[str, str]]:
    """Members on disk; for paired effects only complete pairs."""
    if tag not in PAIRED_EFFECTS:
        return [(k, t) for k, t in members if k in loaded]
    pairs = [members[i:i + 2] for i in range(0, len(members), 2)]
    return [m for pair in pairs if all(k in loaded for k, _ in pair) for m in pair]


def _convergence_panel(ax, title: str, present: list[str], loaded: dict, overview: bool = False) -> None:
    """CI lower bound (solid, left) and implied tolerance (dashed, right log axis) of `present`.
    overview: CI lines only, on a log x axis (the runs span 175 to 15,000 evaluations)."""
    ax.set_title(title, loc="left")
    ax_r = None if overview else ax.twinx()
    for run_id in present:
        data = loaded[run_id]
        h = data["history"]
        z = 4 if run_id == "T0" else 3 if run_id == "T2" else 2  # main run, then T2 (the reference) on top
        ax.plot(h["n_queries"], h["ci_lower"], color=RUN_COLOR[run_id], lw=1.2, zorder=z)
        ax.axhline(float(data["poly"].convergence_threshold), color=GREY, ls="--", lw=0.6)
        if ax_r is not None:
            if h["implied"].notna().any():
                ax_r.plot(h["n_queries"], h["implied"], color=RUN_COLOR[run_id], lw=1.0, ls="--", zorder=z)
            ax_r.axhline(float(data["poly"].run["tolerance_explore"]), color=GREY, ls=":", lw=0.6)
    ax.set_ylim(-0.03, 1.03)
    ax.grid(alpha=0.3, lw=0.5)
    ax.set_xlabel("number of evaluations" + (" (log)" if overview else ""), fontsize=8)
    if overview:
        ax.set_xscale("log")
    else:
        ax_r.spines["right"].set_visible(True)
        ax_r.set_yscale("log")
        ax_r.set_ylim(0.005, 2)
    return ax_r


def convergence(name: str) -> None:
    """(a) all T runs, (b)-(i) one effect each; one legend with all runs below the panels (3 panels per row)."""
    loaded = load_all()
    all_t = sorted((run_id for run_id in RUN_COLOR if run_id in loaded), key=lambda r: int(r[1:]))  # T1, T2, ...
    panels = [("(a) All test runs", all_t, True)]
    for idx, (tag, title, members) in enumerate(EFFECTS):
        present = [k for k, _ in present_members(tag, members, loaded)]
        missing = [k for k, _ in members if k not in loaded]
        panels.append((f"({chr(98 + idx)}) {title}", present if len(present) >= 2 else [], False, missing))
    n_cols = 3
    n_panel_rows = -(-len(panels) // n_cols)
    legend_h = 0.75
    row_h = 1.75  # figure + caption must fit on one page (text height 703 pt)
    fig = plt.figure(figsize=(REPORT_WIDTH, row_h * n_panel_rows + legend_h))
    grid = fig.add_gridspec(n_panel_rows + 1, n_cols, height_ratios=[1] * n_panel_rows + [legend_h / row_h])
    slots = [(r, c) for r in range(n_panel_rows) for c in range(n_cols)]  # legend in the last grid row
    for i, panel in enumerate(panels):
        title, present, overview = panel[:3]
        ax = fig.add_subplot(grid[slots[i]])
        ax_r = _convergence_panel(ax, title, present, loaded, overview)
        ax.title.set_fontsize(8)
        ax.tick_params(labelsize=6.5)
        if not present:
            ax.text(0.5, 0.5, f"{', '.join(panel[3])}\nnot available yet", transform=ax.transAxes,
                    ha="center", va="center", color=GREY, fontsize=7)
            ax.set_xticks([])
        left, right = slots[i][1] == 0, slots[i][1] == n_cols - 1
        ax.set_ylabel("well-explored directions" if left else "", fontsize=7.5)
        if not left and not overview:  # same left scale in every panel: values in the first column only
            ax.set_yticklabels([])
        if ax_r is not None:
            ax_r.tick_params(labelsize=6.5)
            ax_r.set_ylabel("implied tolerance" if right else "", fontsize=7.5)
            if not right:  # same right scale in every panel: values in the last column only
                ax_r.set_yticklabels([], minor=True)
                ax_r.set_yticklabels([])
    for slot in slots[len(panels):]:
        fig.add_subplot(grid[slot]).axis("off")

    legend_ax = fig.add_subplot(grid[n_panel_rows, :])
    legend_ax.axis("off")
    run_handles = [plt.Line2D([0], [0], color=RUN_COLOR[k], lw=2.0, label=run_text(k)) for k in all_t]
    style_handles = [
        plt.Line2D([0], [0], color="black", lw=1.2, label="95% CI lower bound of well-explored directions (left)"),
        plt.Line2D([0], [0], color="black", lw=1.0, ls="--", label="implied tolerance (right, log)"),
        plt.Line2D([0], [0], color=GREY, lw=0.6, ls="--", label="convergence target"),
        plt.Line2D([0], [0], color=GREY, lw=0.6, ls=":", label="tolerance_explore of the run"),
    ]
    legend_ax.legend(handles=run_handles + style_handles, loc="center", bbox_to_anchor=(0.5, 0.3), ncol=2, fontsize=6.8, frameon=False,
                     handlelength=1.8, columnspacing=1.5, labelspacing=0.3)
    fig.tight_layout(h_pad=0.6, w_pad=0.4)
    save_figure(fig, name, dpi=200)


def run_metrics(data: dict) -> dict:
    h, usage = data["history"], data["usage"]
    m = {"evaluations": len(data["poly"].X), "round_seconds": float(h["round_seconds"].median()),
         "hours": h["round_seconds"].sum() / 3600, "hours_from_sacct": False,
         "max_rss_gib": np.nan, "cpu_efficiency_pct": np.nan}
    if usage:
        u = usage_metrics(usage)
        m.update(hours=u["elapsed_hours"], hours_from_sacct=True,
                 max_rss_gib=u["max_rss_gib"], cpu_efficiency_pct=u["cpu_efficiency_pct"])
    return m


def effort(name: str) -> None:
    loaded = load_all()
    groups = [(title, present) for tag, title, members in EFFECTS
              if len(present := present_members(tag, members, loaded)) >= 2]
    heights = [len(present) for _, present in groups]
    fig, axes = plt.subplots(len(groups), 5, figsize=(REPORT_WIDTH, 0.32 * sum(heights) + 1.7),
                             gridspec_kw={"height_ratios": heights}, sharex="col", squeeze=False)
    columns = [("evaluations", "evaluations\nuntil stop", "{:,.0f}", True),
               ("round_seconds", "solve time per\nbatch round [s]", "{:,.0f}", True),
               ("hours", "elapsed job\ntime [h]", "{:,.1f}", True),
               ("max_rss_gib", "peak memory\n[GiB]", "{:,.0f}", False),
               ("cpu_efficiency_pct", "CPU\nefficiency [%]", "{:.0f}", False)]
    any_lower_bound = False
    for row, (title, present) in enumerate(groups):
        for col, (metric, x_label, fmt, log_x) in enumerate(columns):
            ax = axes[row, col]
            for i, (run_id, _) in enumerate(present):
                m = run_metrics(loaded[run_id])
                value = m[metric]
                if np.isnan(value):
                    ax.text(0.02, i, "n/a", va="center", fontsize=6, color=GREY,
                            transform=ax.get_yaxis_transform())
                    continue
                lower_bound = metric == "hours" and not m["hours_from_sacct"]
                any_lower_bound |= lower_bound
                ax.barh(i, value, color=RUN_COLOR[run_id], height=0.7,
                        hatch="////" if lower_bound else None,
                        edgecolor="black" if RUNS[run_id]["thesis"] else "none", linewidth=0.6)
                ax.text(value, i, " " + fmt.format(value), va="center", fontsize=6)
            if log_x:
                ax.set_xscale("log")
            ax.set_yticks(np.arange(len(present)))
            ax.set_yticklabels([f"{r}: {t}" for r, t in present] if col == 0 else [], fontsize=6.5)
            ax.set_ylim(len(present) - 0.5, -0.5)
            ax.tick_params(axis="x", labelsize=6.5)
            ax.grid(alpha=0.3, axis="x", lw=0.5)
            if col == 0:
                ax.set_title(f"({chr(97 + row)}) {title}", loc="left", fontsize=8.5)
            if row == len(groups) - 1:
                ax.set_xlabel(x_label, fontsize=7.5)
    for col, (*_, log_x) in enumerate(columns):
        lo, hi = axes[0, col].get_xlim()
        if log_x:
            axes[0, col].set_xlim(lo, hi * 6)
        else:
            axes[0, col].set_xlim(0, 125 if columns[col][0] == "cpu_efficiency_pct" else hi * 1.35)
    fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=0.6, w_pad=0.2)
    if any_lower_bound:
        handles = [Patch(facecolor="white", edgecolor=GREY, hatch="////",
                         label="no sacct: solve-round time only (lower bound)")]
        fig.legend(handles=handles, loc="lower center", ncol=1, fontsize=7)
    save_figure(fig, name, dpi=200)


def write_tables() -> None:
    """mga_run_tests_results.csv (settings stay in runs/mga_runs.csv) and
    single_model_runs_resources.csv, in figures/tables/."""
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for run_id, data in load_all().items():
        poly, h, usage = data["poly"], data["history"], data["usage"]
        row = {"run_id": run_id, "iterations": poly.run.get("iterations_done"), "evaluations": len(poly.X),
               "final_ci_lower": round(float(h["ci_lower"].iloc[-1]), 3),
               "median_round_seconds": round(float(h["round_seconds"].median()), 1),
               "solve_round_hours": round(h["round_seconds"].sum() / 3600, 2)}
        if usage:
            u = usage_metrics(usage)
            row.update({
                "elapsed_hours": round(u["elapsed_hours"], 2), "cpus": usage["alloc_cpus"],
                "req_mem": usage["req_mem"], "max_rss_gib": round(u["max_rss_gib"], 1),
                "mem_efficiency_pct": round(u["mem_efficiency_pct"], 1),
                "cpu_efficiency_pct": round(u["cpu_efficiency_pct"], 1),
                "failed_attempts": len(usage.get("attempts", [])),
            })
        rows.append(row)
    path = TABLES_DIR / "mga_run_tests_results.csv"
    pd.DataFrame(rows).convert_dtypes().to_csv(path, index=False)
    print(f"  wrote {path.relative_to(REPO_ROOT)}")

    rows = []
    for usage_file in sorted(SINGLE_SOLVE_USAGE_DIR.glob("*/slurm_usage*.json")):
        usage = json.loads(usage_file.read_text())
        ts = int(usage_file.parent.name.rsplit("_", 1)[1].removesuffix("ts"))
        u = usage_metrics(usage)
        rows.append({"ts_per_year": ts, "job_id": usage["job_id"], "cpus": usage["alloc_cpus"],
                     "req_mem": usage["req_mem"], "elapsed_minutes": round(usage["elapsed_seconds"] / 60, 1),
                     "max_rss_gib": round(u["max_rss_gib"], 1),
                     "mem_efficiency_pct": round(u["mem_efficiency_pct"], 1),
                     "cpu_efficiency_pct": round(u["cpu_efficiency_pct"], 1)})
    table = pd.DataFrame(rows).sort_values(["ts_per_year", "cpus"], ascending=[True, False])
    path = TABLES_DIR / "single_model_runs_resources.csv"
    table.to_csv(path, index=False)
    print(f"  wrote {path.relative_to(REPO_ROOT)}")
