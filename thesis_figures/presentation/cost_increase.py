"""Increase of the total system cost from ZEN-Europe-Legacy to ZEN-Europe-No-Flex (presentation).

Simplified version of thesis Fig. 3 (single/cost_breakdown.py), with the same cost basis:
cumulative discounted CAPEX + OPEX per technology, grouped into sectors. The top bar is the
Legacy total plus the increase; the bottom bar splits the increase by group (difference of
the group's cost between the two runs). "Others" is the rest of the increase, so the
segments add up to the total difference.
"""

import matplotlib.pyplot as plt

from ..results import Run
from ..single.cost_breakdown import HIGHLIGHT, INDUSTRY_GROUPS, SECTOR_TECHS, bn_label, technology_costs
from ..style import (
    ETH_BLUE,
    ETH_GREEN,
    ETH_GREY,
    ETH_PETROL,
    ETH_PURPLE,
    REPORT_WIDTH,
    eth_tint,
    save_figure,
    text_color_for_bg,
)


def cost_increase(legacy_run: Run, no_flex_run: Run, name: str) -> None:
    """Two stacked bars. Top: ZEN-Europe-Legacy total cost (grey) plus the
    increase to ZEN-Europe (dark). Bottom: that increase, zoomed to the full width (dashed
    connectors), split into the new industry sectors (petrol tints), the low-temperature
    industrial heating technologies (magenta), power generation (blue), transport (green)
    and everything else (light blue, incl. the change of steel, cement and chemicals)."""
    (c_leg, tot_leg, _), (c_new, tot_new, _) = (technology_costs(r) for r in (legacy_run, no_flex_run))

    def delta(techs: list[str]) -> float:
        return float(c_new.reindex(techs).fillna(0.0).sum() - c_leg.reindex(techs).fillna(0.0).sum())

    d_tot = tot_new - tot_leg
    sectors = [("Paper", ["Paper"]), ("Food", ["Food"]), ("Glass &\nceramics", ["Glass & ceramics"])]
    petrol = [ETH_PETROL, eth_tint(ETH_PETROL, 0.3), eth_tint(ETH_PETROL, 0.55)]
    parts = [(lab, delta([t for g in gs for t in INDUSTRY_GROUPS[g]]), col) for (lab, gs), col in zip(sectors, petrol)]
    parts.append(("Industrial\nheating", delta(INDUSTRY_GROUPS["Low-T heating (incl. TES)"]), ETH_PURPLE))
    parts.append(("Power\ngeneration", delta(SECTOR_TECHS["Power generation"]), ETH_BLUE))
    parts.append(("Transport", delta(SECTOR_TECHS["Transport"]), ETH_GREEN))
    parts.append(("Others", d_tot - sum(v for _, v, _ in parts), eth_tint(ETH_BLUE, 0.55)))

    f = tot_new / d_tot  # bottom bar: the increase stretched to the length of the top bar
    fig, ax = plt.subplots(figsize=(REPORT_WIDTH, 2.4))
    y1, y2, h = 1.5, 0.0, 0.6

    def label(x, y, txt, col, fs=7.5):
        ax.text(x, y, txt, ha="center", va="center", fontsize=fs, linespacing=1.1, color=text_color_for_bg(col))

    grey = eth_tint(ETH_GREY, 0.45)
    ax.barh(y1, tot_leg, height=h, color=grey, edgecolor="white", linewidth=0.8)
    label(tot_leg / 2, y1, f"{legacy_run.label}\n{bn_label(tot_leg)}", grey)
    ax.barh(y1, d_tot, left=tot_leg, height=h, color=HIGHLIGHT, edgecolor="white", linewidth=0.8)
    ax.text(tot_leg + d_tot / 2, y1 + h / 2 + 0.06, f"+{bn_label(d_tot)} (+{100 * d_tot / tot_leg:.1f} %)",
            ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax.text(tot_new + 0.01 * tot_new, y1, bn_label(tot_new), ha="left", va="center", fontsize=8.5, fontweight="bold")
    for xa, xb in ((tot_leg, 0.0), (tot_new, tot_new)):  # connectors: increase -> bottom bar
        ax.plot([xa, xb], [y1 - h / 2, y2 + h / 2], color="#555555", linestyle="--", linewidth=0.6)

    left = 0.0
    narrow = [k for k, (_, v, _) in enumerate(parts) if v / d_tot < 0.06]
    for k, (lab, v, col) in enumerate(parts):
        w = v * f
        ax.barh(y2, w, left=left, height=h, color=col, edgecolor="white", linewidth=0.8)
        txt = f"{lab}\n+{bn_label(v)}"
        if k in narrow:  # label below the bar, to the right of a leader
            dx = 0.012 * tot_new
            ax.plot([left + w / 2, left + w / 2 + dx], [y2 - h / 2, y2 - h / 2 - 0.2], color="#333333", lw=0.6)
            ax.text(left + w / 2 + dx, y2 - h / 2 - 0.23, txt.replace("\n", " "), ha="left", va="top", fontsize=7.5,
                    color=col)
        else:
            label(left + w / 2, y2, txt, col, fs=7.5 if v / d_tot > 0.1 else 6.5)
        left += w

    ax.set_yticks([y1, y2], ["Total system\ncost", "Cost\nincrease"], fontsize=8.5)
    ax.tick_params(axis="y", length=0)
    ax.set_xticks([])
    ax.set_xlim(0, tot_new * 1.13)
    ax.set_ylim(-0.85, 2.05)
    ax.spines[["left", "right", "top", "bottom"]].set_visible(False)
    fig.tight_layout()
    save_figure(fig, name)
