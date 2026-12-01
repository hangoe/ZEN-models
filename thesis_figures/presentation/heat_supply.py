"""Industrial heat supply, technologies aggregated into four groups (presentation).

Simplified version of thesis Fig. 5 / A2 (single/heat_supply.py): the same annual operated
output of the industrial boilers and heat pumps [TWh], for No-Flex and ZEN-Europe side by
side, with the technologies merged into fossil boilers, biomass boiler, electrode boiler
and heat pumps.
"""

import matplotlib.pyplot as plt
import numpy as np

from ..names import CARRIER_COLORS
from ..results import INDUSTRY_HEAT_TECHS_BOILERS_HP, Run, get_available_years
from ..single.metrics import output_annual_twh
from ..style import ETH_BLUE, ETH_GREY, panel_title, report_legend, save_figure, signed_stacked_bars

# Technology groups, bottom to top:
# name -> (colour, membership test). The waste boiler (2022 only) counts as fossil.
AGGREGATED_GROUPS = {
    "Fossil boilers": (ETH_GREY, lambda t: t in {
        "natural_gas_boiler_industry", "oil_boiler_industry", "coal_boiler_industry", "waste_boiler_industry"}),
    "Biomass boiler": (CARRIER_COLORS["biomass"], lambda t: t == "biomass_boiler_industry"),
    "Electrode boiler": (CARRIER_COLORS["electrode_boiler"], lambda t: t == "electrode_boiler_industry"),
    "Heat pumps": (ETH_BLUE, lambda t: t.startswith("heat_pump_industry")),
}


def heat_supply_aggregated(no_flex_run: Run, full_run: Run, name: str) -> None:
    """Two scenarios side by side, technologies aggregated to AGGREGATED_GROUPS, shared
    y axis and one legend."""
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.4), sharey=True)
    colors = {g: c for g, (c, _) in AGGREGATED_GROUPS.items()}
    y_max = 0.0
    for letter, ax, r in zip("ab", axes, (no_flex_run, full_run)):
        techs = output_annual_twh(r, INDUSTRY_HEAT_TECHS_BOILERS_HP)
        group_of = {t: [g for g, (_, member) in AGGREGATED_GROUPS.items() if member(t)] for t in techs.index}
        unassigned = [t for t, g in group_of.items() if len(g) != 1]
        if unassigned:
            raise ValueError(f"technologies without exactly one group: {unassigned}")
        df = techs.groupby({t: g[0] for t, g in group_of.items()}).sum()
        df = df.reindex(list(AGGREGATED_GROUPS)).fillna(0.0)[get_available_years(r.results)]
        x = np.arange(len(df.columns))
        top, _ = signed_stacked_bars(ax, df, colors, x, width=0.72)
        y_max = max(y_max, top.max())
        ax.set_xticks(x)
        ax.set_xticklabels([str(y) for y in df.columns])
        ax.set_xlim(-0.6, len(x) - 0.4)
        panel_title(ax, f"({letter}) {r.label}")
    axes[0].set_ylim(0, y_max * 1.03)
    axes[0].set_ylabel("Industrial heat supply (TWh)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.tight_layout()
    report_legend(axes[1], handles[::-1], labels[::-1])
    save_figure(fig, name)
