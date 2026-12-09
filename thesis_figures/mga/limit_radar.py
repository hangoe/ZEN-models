"""Near-optimal ranges under additional limits as radar charts (thesis Fig. 7, A6).

One radar per limit scenario, after Pickering et al. (2022), Fig. 3B. Seven spokes: the
electrification share of industrial heat, CO2 storage utilisation and imported biomass in
2034 and 2050 (2050 in a lighter shade), and the total system cost. Radius 0 (inner
ring) / 1 (outer ring) = fixed physical scales, the same for all runs and for both years of a
metric: 0 to the larger (2050) physical maximum, i.e. all industrial heat electrified (TWh), the
CO2 storage limit (Mt) and the biomass import limit (summed hourly import availability, the hard
cap in the model, TWh); cost from C* to C* (1 + epsilon). Panel (a) labels the rings 0-100 % and
writes each metric's physical maximum at the rim between its two spokes.
Each spoke carries two ranges:

  wide light bar   outer approximation
  narrow dark bar  convex hull of the solved designs (inner approximation)

Limited spokes carry a coloured arc at their own limit instead (the range is the limit
itself), at least LIMIT_ARC thick. Main figures: (a) no limit, (b)/(c) heat electrification
at its maximum / minimum, (d)-(f) cost limited to 20 / 10 / 5 % of the cost slack (main run
T0, slack 0.2 %: +0.04 / +0.02 / +0.01 % above C*). Main run T0 only, Fig. A6 (CCS and
biomass limited in 2050 only): (a) no limit and legend, (b)-(e) CO2 storage and biomass at max / min.
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

from ..style import ETH_BLUE, ETH_GREEN, ETH_GREY, ETH_PURPLE, REPORT_WIDTH, eth_tint, save_figure
from .polytope import (
    AXIS_LIMITS,
    AXIS_PREFIX,
    COST_LIMITS,
    LATE_ONLY,
    LIMITED_UNIT,
    METRICS,
    YEARS,
    MgaRun,
    PHYSICAL_UNIT,
    extra_cost_bn,
    physical_band,
    physical_max,
    radar_max,
    to_display,
)

INK, MUTED = "#333333", "#6F6F6F"
GREY = ETH_GREY
METRIC_COLOR = {"heat": ETH_PURPLE, "ccs": ETH_BLUE, "biomass": ETH_GREEN}
SIZE = dict(title=9.5, value=7, legend=8)  # font sizes

SPOKES = [(m, y) for m in METRICS for y in YEARS] + ["cost"]  # clockwise from the top
N_SPOKES = len(SPOKES)
STEP = 2 * np.pi / N_SPOKES
THETA = {spoke: i * STEP for i, spoke in enumerate(SPOKES)}
LATE_TINT = 0.45  # 2050 spokes: lighter shade of the technology colour
NAME = {"heat": "Heat", "ccs": "CCS", "biomass": "Biomass", "cost": "Cost"}
SPOKE_LABEL = {s: f"{NAME[s[0]]}\n{s[1]}" for s in SPOKES if s != "cost"} | {"cost": "Cost"}
R_ORIGIN = 0.28  # radius of the empty centre, in units of the scaled range
OUTER_WIDTH, INNER_WIDTH = 0.5 * STEP, 0.2 * STEP
OUTER_ALPHA = 0.3
LIMIT_ARC = 0.03  # minimum thickness of the limit arc, in units of the scaled range (limits are 0.01 wide)
MIN_BAR = 0.03  # minimum radial bar length, in units of the scaled range
KEY_LIFT = 15  # points: room for the spoke labels above panel (a)

# Panel layouts, row by row ("legend" = the legend in that cell; without, legend below the grid).
MAIN_LAYOUT = [["free", ("heat", "A"), ("heat", "B")], [("cost", k) for k in ("20", "10", "5")]]
# Fig. A6: CCS and biomass limited in 2050 only.
APPENDIX_LAYOUT = [["free", "legend"], [("ccs", "A", LATE_ONLY), ("ccs", "B", LATE_ONLY)],
                   [("biomass", "A", LATE_ONLY), ("biomass", "B", LATE_ONLY)]]
# Presentation: Fig. 7 panels (a), (b), (c), (e), (f) side by side (no 20 % cost limit).
PRESI_LAYOUT = [["free", ("heat", "A"), ("heat", "B"), ("cost", "10"), ("cost", "5")]]


def spoke_color(spoke) -> str:
    if spoke == "cost":
        return INK
    metric, year = spoke
    color = METRIC_COLOR[metric]
    return eth_tint(color, LATE_TINT) if year != YEARS[0] else color


class Scale:
    """Scaled radius per spoke, on fixed physical scales shared by all runs: 0 to the metric's
    physical maximum in its larger year (radar_max), in display units (heat and CCS in % of the
    spoke's own year, biomass in TWh); cost from C* to C* (1 + epsilon)."""

    def __init__(self, run: MgaRun):
        self.span = {"cost": (0.0, 100 * run.poly.epsilon)}
        self.top = {metric: radar_max(run.poly, metric) for metric in METRICS}  # physical
        for metric, year in SPOKES[:-1]:
            top = self.top[metric]
            if metric != "biomass":  # shares: % of this year's maximum
                top = 100 * top / physical_max(run.poly, metric, year)
            self.span[metric, year] = (0.0, top)

    def __call__(self, spoke, value: float, clip: bool = True) -> float:
        lo, hi = self.span[spoke]
        r = (value - lo) / (hi - lo) if hi > lo else 1.0
        return float(np.clip(r, 0.0, 1.0)) if clip else float(r)


def limited_years(scenario) -> tuple:
    """Years a metric limit applies to: both, or those given as the third element."""
    return scenario[2] if len(scenario) == 3 else YEARS


def limited_spokes(scenario) -> list:
    if scenario == "free":
        return []
    return ["cost"] if scenario[0] == "cost" else [(scenario[0], y) for y in limited_years(scenario)]


def style_radar(ax) -> None:
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_rorigin(-R_ORIGIN)
    ax.set_ylim(0, 1)
    ax.set_xticks([THETA[s] for s in SPOKES])
    ax.set_xticklabels([])
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels([])
    ax.grid(color="#CCCCCC", linewidth=0.5)
    for ring in ("polar", "inner"):
        ax.spines[ring].set_color("#BBBBBB")
        ax.spines[ring].set_linewidth(0.6)
    ax.tick_params(pad=1)


def radar_title(ax, title: str, subtitle: str = "", lift: float = 0) -> None:
    """lift: extra space (points) above the radar, e.g. for the spoke labels of the key panel."""
    ax.set_title(title, fontsize=SIZE["title"] - 1, fontweight="bold", color=INK, pad=(13 if subtitle else 6) + lift)
    if subtitle:
        ax.annotate(subtitle, (0.5, 1.0), xycoords="axes fraction", xytext=(0, 4 + lift), textcoords="offset points",
                    ha="center", va="bottom", fontsize=SIZE["value"], color=MUTED)


def _radial_span(scale, spoke, span) -> tuple[float, float]:
    """(bottom, height) of a radial bar, at least MIN_BAR long."""
    lo, hi = (scale(spoke, v) for v in span)
    height = max(hi - lo, MIN_BAR)
    return min(lo, 1 - height), height


def draw_limit_arc(ax, scenario, scale: Scale, result) -> None:
    """One coloured arc per limited spoke, at that spoke's own limit (the limit band is set per
    year on the axis's own range, so 2034 and 2050 sit at different radii)."""
    for spoke in limited_spokes(scenario):
        lo, hi = (scale(spoke, v) for v in result[spoke])
        height = max(hi - lo, LIMIT_ARC)
        ax.bar(THETA[spoke], height, bottom=min(lo, 1 - height), width=0.8 * STEP, color=spoke_color(spoke),
               linewidth=0, zorder=4)


def draw_radar(ax, run: MgaRun, scenario, scale: Scale) -> None:
    """Filled bars of one run, and the limit arc on the limited spokes."""
    style_radar(ax)
    outer, inner = run.results[scenario]["outer"], run.results[scenario]["inner"]
    if outer is None:
        ax.text(0, -R_ORIGIN, "not\nreachable", ha="center", va="center", fontsize=SIZE["value"], color=MUTED)
        return
    limited = limited_spokes(scenario)
    if limited:
        draw_limit_arc(ax, scenario, scale, outer)
    for spoke in SPOKES:
        theta, color = THETA[spoke], spoke_color(spoke)
        for result, width, alpha, z in ((outer, OUTER_WIDTH, OUTER_ALPHA, 3), (inner, INNER_WIDTH, 0.95, 4)):
            if result is not None and spoke not in limited:
                bottom, height = _radial_span(scale, spoke, result[spoke])
                ax.bar(theta, height, bottom=bottom, width=width, color=color, alpha=alpha, linewidth=0, zorder=z)
    if inner is None:  # the outer approximation allows the limit, but no solved design meets it
        ax.text(0, -R_ORIGIN, "no\nhull", ha="center", va="center", fontsize=SIZE["value"] - 1.5, color=MUTED,
                zorder=7)


def limit_subtitle(run: MgaRun, limited: str, band, years=YEARS) -> str:
    unit = LIMITED_UNIT[limited]
    texts = []
    for year in years:
        lo, hi = physical_band(run.poly, run.idx, limited, year, band)
        digits = 1 if round(lo) == round(hi) else 0
        texts.append(f"{lo:,.{digits}f}-{hi:,.{digits}f}")
    return f"{texts[0]} {unit}" if len(set(texts)) == 1 else f"{' / '.join(texts)} {unit}"


def scenario_title(scenario, run: MgaRun, letter: str) -> tuple[str, str]:
    if scenario == "free":
        return f"({letter}) No limit", "near-optimal space"
    axis, key = scenario[:2]
    if axis == "cost":
        percent = 100 * COST_LIMITS[key] * run.poly.epsilon
        bn = extra_cost_bn(percent, run.poly.c_star)
        return (f"({letter}) Cost $\\leq$ +{percent:g}%",
                f"+{bn:,.{1 if bn < 2 else 0}f} bn EUR above $C^*$")
    which = "max" if key == "A" else "min"
    years = limited_years(scenario)
    name = NAME[axis] if years == YEARS else f"{NAME[axis]} {', '.join(map(str, years))}"
    return f"({letter}) {name} at {which}", limit_subtitle(run, axis, AXIS_LIMITS[key], years)


RING_TEXTS = ["0", "25%", "50%", "75%", "100%"]


def max_label(top: float, metric: str) -> str:
    return f"{top:.0f} {PHYSICAL_UNIT[metric]}"


def add_key(ax, scale: Scale) -> None:
    """Spoke names, the rings (0-100 %) and each metric's physical maximum (at the rim
    between its two spokes) on panel (a)."""
    ax.set_xticklabels([SPOKE_LABEL[s] for s in SPOKES])
    ax.tick_params(axis="x", labelsize=SIZE["value"] - 1, pad=3)
    for label, spoke in zip(ax.get_xticklabels(), SPOKES):
        label.set_color(INK if spoke == "cost" else METRIC_COLOR[spoke[0]])
        label.set_linespacing(0.95)
    theta = THETA["cost"] + STEP / 2
    for r, text in zip(np.linspace(0, 1, len(RING_TEXTS)), RING_TEXTS):
        ax.text(theta, r, text, ha="center", va="center", fontsize=SIZE["value"] - 2, color=MUTED, zorder=7,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.2))
    for metric in METRICS:
        ax.text(THETA[metric, YEARS[0]] + STEP / 2, 1, max_label(scale.top[metric], metric), ha="center",
                va="center", fontsize=SIZE["value"] - 2, color=METRIC_COLOR[metric], zorder=7,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.2))


def legend_handles(extra_handles: list) -> list:
    return [
        Patch(facecolor=GREY, alpha=OUTER_ALPHA, label="Outer approximation\n(wide light bar)"),
        Patch(facecolor=GREY, label="Hull of solved designs\n(narrow dark bar)"),
        Patch(facecolor=INK, label="Imposed limit\n(coloured arc)"),
        *extra_handles,
    ]


def radar_grid(name: str, layout: list, run: MgaRun, scale: Scale, extra_handles: list = (),
               width: float = REPORT_WIDTH, cell: float = 1.95, side: float | None = None,
               wspace: float | None = None) -> None:
    """Radars in the rows of `layout`, lettered row by row; `cell` = row height (in),
    `side` / `wspace` override the default horizontal margin / spacing."""
    n_rows, n_cols = len(layout), max(len(row) for row in layout)
    legend_in_cell = any("legend" in row for row in layout)
    handles = legend_handles(list(extra_handles))
    if side is None:  # horizontal margin; 2 columns: radars slightly larger
        side = 0.08 if n_cols >= 3 else 0.18
    if wspace is None:
        wspace = 0.6 if n_cols >= 3 else 0.45
    legend_h = 0 if legend_in_cell else 0.1 + 0.33 * -(-len(handles) // n_cols)
    height = n_rows * cell + legend_h + 0.25
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(width, height), subplot_kw={"projection": "polar"},
                             squeeze=False)
    fig.subplots_adjust(left=side, right=1 - side, top=1 - 0.75 / height,
                        bottom=(legend_h + (0.3 if legend_in_cell else 0.2)) / height,
                        wspace=wspace, hspace=0.45)
    legend_kw = dict(handles=handles, fontsize=SIZE["legend"] - 0.5, frameon=False,
                     handlelength=1.3, handletextpad=0.5, labelspacing=0.7)
    letters = iter("abcdefghijk")
    for i, row in enumerate(layout):
        for j in range(n_cols):
            ax = axes[i, j]
            scenario = row[j] if j < len(row) else None
            if scenario is None or scenario == "legend":
                ax.set_visible(False)
                if scenario == "legend":
                    pos = ax.get_position()
                    fig.legend(loc="center", bbox_to_anchor=(pos.x0 + pos.width / 2, pos.y0 + pos.height / 2),
                               ncol=1, **legend_kw)
                continue
            draw_radar(ax, run, scenario, scale)
            if scenario == "free":
                add_key(ax, scale)
            lift = KEY_LIFT if "free" in row else 0  # same title height across the row of (a)
            radar_title(ax, *scenario_title(scenario, run, next(letters)), lift=lift)
    if not legend_in_cell:
        fig.legend(loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=n_cols, columnspacing=1.5, **legend_kw)
    save_figure(fig, name, dpi=200)


def main_run_radar(name: str, appendix: bool = False, run_id: str = "T0") -> None:
    """Main run T0 (or another single run)."""
    run = MgaRun(run_id)
    radar_grid(name, APPENDIX_LAYOUT if appendix else MAIN_LAYOUT, run, Scale(run))


def presi_main_run_radar(name: str, run_id: str = "T0") -> None:
    """Presentation: Fig. 7 without the 20 % cost limit, in one row (panels relettered a-e),
    sized like presi_flexibility_matrix_one_row (10 in wide)."""
    run = MgaRun(run_id)
    radar_grid(name, PRESI_LAYOUT, run, Scale(run), width=10, cell=2.6, side=0.04, wspace=0.3)
