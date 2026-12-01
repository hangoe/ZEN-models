"""Industrial heat supply by technology (thesis Fig. 5 and A2).

Annual operated output of the industrial boilers and heat pumps [TWh] per modelled year,
stacked by technology. The heat demand is fixed, so every bar has the same height.
"""

import matplotlib.pyplot as plt
import numpy as np

from ..names import HEAT_SUPPLY_COLOR_MAP, HEAT_SUPPLY_STACK_ORDER, display_name
from ..results import INDUSTRY_HEAT_TECHS_BOILERS_HP, Run, get_available_years
from ..style import REPORT_WIDTH, report_legend, save_figure, signed_stacked_bars, stack_ordered
from .metrics import output_annual_twh


def heat_supply(r: Run, name: str) -> None:
    """Heat supply of one scenario, by technology, legend on the right."""
    years = get_available_years(r.results)
    output_df = stack_ordered(output_annual_twh(r, INDUSTRY_HEAT_TECHS_BOILERS_HP),
                              HEAT_SUPPLY_STACK_ORDER, years)
    output_df = output_df[output_df.abs().max(axis=1) > 1e-3]

    fig, ax = plt.subplots(figsize=(REPORT_WIDTH, 3.2))
    x = np.arange(len(output_df.columns))
    top, _ = signed_stacked_bars(ax, output_df, HEAT_SUPPLY_COLOR_MAP, x, width=0.72, label_fn=display_name)
    ax.set_ylim(0, top.max() * 1.03)
    ax.set_xticks(x)
    ax.set_xticklabels([str(y) for y in output_df.columns])
    ax.set_xlim(-0.6, len(x) - 0.4)
    ax.set_ylabel("Industrial heat supply (TWh)")
    handles, labels = ax.get_legend_handles_labels()
    report_legend(ax, handles[::-1], labels[::-1], loc="upper left", bbox_to_anchor=(1.01, 1.0))
    fig.tight_layout()
    save_figure(fig, name)
