"""Share of global GHG emissions by sector, vertical bars (presentation).

Static data, not a model result: the shares are copied from the horizontal bar chart
used before (global GHG emissions by sector; add the original source to the slide).
Left bar: all emissions by type; right bar: the energy part broken down by end use,
connected to it by dashed lines. Energy is blue, industry green, everything else grey.
"""

import matplotlib.pyplot as plt

from ..style import ETH_BLUE, ETH_GREEN, ETH_GREY, eth_tint, larger_fonts, save_figure, text_color_for_bg

# (label, share %, colour), bottom to top
TOTAL = [
    ("Energy", 76.7, ETH_BLUE),
    ("Industrial\nprocesses", 6.2, ETH_GREEN),
    ("Others", 17.1, eth_tint(ETH_GREY, 0.45)),  # agriculture, waste & land use
]
# energy by end use; everything except industry merged into one segment (non-industry
# electricity & heat 9.3, manufacturing & construction 12.2, transportation 14.3,
# buildings 6.3, other energy 10.3)
ENERGY = [
    ("Industry\n(electricity\n& heat)", 24.3, ETH_GREEN),
    ("Other\nenergy use", 9.3 + 12.2 + 14.3 + 6.3 + 10.3, eth_tint(ETH_GREY, 0.25)),
]
X_TOTAL, X_ENERGY, WIDTH = 0.0, 1.45, 1.0
FIG_SIZE = (5.6, 6.4)  # in
SMALL_SHARE = 7.0  # %, segments below this are labelled outside, right of the bar
FONT_DELTA = 7  # pt, larger than the report sizes, for the slide


def _bar(ax, x: float, segments) -> None:
    bottom = 0.0
    for label, share, color in segments:
        ax.bar(x, share, WIDTH, bottom=bottom, color=color, edgecolor="white", linewidth=0.8)
        y = bottom + share / 2
        if share < SMALL_SHARE:  # too short for a label: outside, right of the bar, in the bar colour
            ax.text(x + WIDTH / 2 + 0.06, y, f"{label.replace(chr(10), ' ')} {share:.1f}%", ha="left",
                    va="center", fontsize=8 + FONT_DELTA, fontweight="bold", color=color)
        else:
            ax.text(x, y, f"{label}\n{share:.1f}%", ha="center", va="center", fontsize=8 + FONT_DELTA,
                    fontweight="bold", color=text_color_for_bg(color), linespacing=1.15)
        bottom += share


def global_ghg_shares(name: str) -> None:
    energy_total = TOTAL[0][1]
    if abs(sum(s for _, s, _ in ENERGY) - energy_total) > 0.05:
        raise ValueError("energy breakdown does not add up to the energy share")

    with larger_fonts(FONT_DELTA):
        _draw(name, energy_total)


def _draw(name: str, energy_total: float) -> None:
    fig, ax = plt.subplots(figsize=FIG_SIZE)
    _bar(ax, X_TOTAL, TOTAL)
    _bar(ax, X_ENERGY, ENERGY)
    for y in (0.0, energy_total):   # dashed connectors from the energy segment to its breakdown
        ax.plot([X_TOTAL + WIDTH / 2, X_ENERGY - WIDTH / 2], [y, y], color=ETH_GREY, linestyle=(0, (3, 2)),
                linewidth=0.9)

    ax.set_xlim(X_TOTAL - WIDTH / 2 - 0.1, X_ENERGY + WIDTH / 2 + 0.1)
    ax.set_xticks([X_TOTAL, X_ENERGY])
    ax.set_xticklabels(["All sectors", "Energy by sector"])
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Share of total global GHG emissions (%)")
    ax.spines["bottom"].set_visible(False)
    fig.tight_layout()
    save_figure(fig, name)
