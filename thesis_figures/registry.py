"""All generated figures: output name -> how to build it.

THESIS_FIGURES are the figures of the thesis, named by thesis figure number + content:
main-text figures are numbered continuously (fig02 = Figure 2), appendix figures A1, A2,
... (figA01 = Figure A1). Figure 1 (sector diagram) is drawn by hand (figures/drawio/).
If the thesis is reordered, only the names here change.

PRESENTATION_FIGURES (prefix presi_) exist only for the final presentation and are built in
presentation mode only. Their code is in thesis_figures/presentation/, except the one-row
flexibility matrix, which is a layout option of thesis Fig. 6.
"""

from collections.abc import Callable
from dataclasses import dataclass

from .mga import limit_radar, pairwise, run_precision, run_tests
from .presentation import cost_increase, electricity, global_ghg_shares, node_map
from .presentation import heat_supply as heat_supply_presentation
from .single import (
    capacity_storage,
    cost_breakdown,
    dsm_discharge,
    emissions,
    energy_input,
    flexibility_matrix,
    flexibility_scenarios,
    heat_supply,
)
from .single.scenarios import (
    FULL,
    FULL_20TS,
    LEGACY,
    NO_DSM,
    NO_FLEX,
    NO_FLEX_20TS,
    NO_FLEX_SINGLE_TEMP,
    NO_TES,
    NO_TES_DSM_PESS,
    SINGLE_TEMP,
    load_runs,
)


@dataclass(frozen=True)
class Figure:
    thesis: str                      # figure number in the thesis
    build: Callable[[str], None]     # build(name) draws and saves the figure


def _single(fn, labels: list[str], **kw) -> Callable[[str], None]:
    """Build function of a single-run figure: load `labels`, call fn(*runs, name, **kw)."""
    return lambda name: fn(*load_runs(labels), name, **kw)


TEMPERATURE_MATRIX_RUNS = [NO_FLEX, NO_FLEX_SINGLE_TEMP, FULL, SINGLE_TEMP]

THESIS_FIGURES: dict[str, Figure] = {
    "fig02_industry_energy_input_by_carrier": Figure(
        "2", _single(energy_input.industry_energy_input, [NO_FLEX])),
    "fig03_cost_breakdown_sector_industry_heating": Figure(
        "3", _single(cost_breakdown.cost_breakdown, [LEGACY, NO_FLEX])),
    "fig04_capacity_and_storage_legacy_vs_no_flex": Figure(
        "4", _single(capacity_storage.capacity_and_storage, [LEGACY, NO_FLEX])),
    "fig05_heat_supply_no_flex": Figure(
        "5", _single(heat_supply.heat_supply, [NO_FLEX])),
    "fig06_flexibility_matrix": Figure(
        "6", _single(flexibility_matrix.temperature_matrix, TEMPERATURE_MATRIX_RUNS)),
    "fig07_mga_limit_radar": Figure(
        "7", limit_radar.main_run_radar),
    "figA01_emissions_by_source_and_carbon_budget": Figure(
        "A1", _single(emissions.emissions_and_budget, [LEGACY, NO_FLEX])),
    "figA02_heat_supply_zen_europe": Figure(
        "A2", _single(heat_supply.heat_supply, [FULL])),
    "figA03_flexibility_scenarios_table": Figure(
        "A3", lambda name: flexibility_scenarios.flexibility_scenarios_table(
            load_runs([NO_FLEX, FULL, NO_TES_DSM_PESS, NO_TES, NO_DSM]), name)),
    "figA04_dsm_discharge_by_product": Figure(
        "A4", _single(dsm_discharge.dsm_discharge_by_product, [FULL, NO_TES_DSM_PESS])),
    "figA05_flexibility_matrix_time_steps": Figure(
        "A5", _single(flexibility_matrix.time_step_matrix, [NO_FLEX, NO_FLEX_20TS, FULL, FULL_20TS])),
    "figA06_mga_limit_radar_ccs_biomass": Figure(
        "A6", lambda name: limit_radar.main_run_radar(name, appendix=True)),
    "figA07_mga_run_tests_convergence": Figure(
        "A7", run_tests.convergence),
    "figA08_mga_run_tests_effort": Figure(
        "A8", run_tests.effort),
    "figA09_mga_limit_radar_precision_all_runs": Figure(
        "A9", run_precision.precision_radar),
    "figA10_mga_limit_radar_tolerance_eps001": Figure(
        "A10", limit_radar.test_runs_radar),
    "figA11_mga_limit_radar_cost_slack_tol001": Figure(
        "A11", limit_radar.cost_slack_radar),
    "figA12_mga_limit_radar_cost_slack_tol01": Figure(
        "A12", limit_radar.cost_slack_tol01_radar),
    "figA13_mga_limit_radar_normalisation": Figure(
        "A13", limit_radar.normalisation_radar),
    "figA14_mga_limit_radar_normalisation_vs_test_run": Figure(
        "A14", limit_radar.normalisation_vs_test_run_radar),
    "figA15_mga_limit_radar_number_of_axes": Figure(
        "A15", limit_radar.dimensions_radar),
    "figA16_mga_limit_radar_batch_size": Figure(
        "A16", limit_radar.batch_radar),
    "figA17_mga_limit_radar_time_resolution": Figure(
        "A17", limit_radar.time_resolution_radar),
    "figA18_mga_pairwise_hulls_cost_slack_vs_test_run": Figure(
        "A18", pairwise.pairwise_hulls),
    "fig_placeholder": Figure(  # T4 alone in the Fig. 7 layout; placeholder, number not decided
        "placeholder", lambda name: limit_radar.main_run_radar(name, run_id="T4")),
}

# In slide order. build(name) draws and saves the figure.
PRESENTATION_FIGURES: dict[str, Callable[[str], None]] = {
    "presi_global_ghg_shares_by_sector": global_ghg_shares.global_ghg_shares,
    "presi_zen_europe_node_map": node_map.node_map,
    "presi_cost_increase_legacy_to_zen_europe": _single(cost_increase.cost_increase, [LEGACY, NO_FLEX]),
    "presi_heat_supply_aggregated": _single(heat_supply_presentation.heat_supply_aggregated, [NO_FLEX, FULL]),
    "presi_flexibility_matrix_one_row": _single(
        flexibility_matrix.temperature_matrix, TEMPERATURE_MATRIX_RUNS, one_row=True),
    "presi_vre_generation_seasonal_and_week_2050": _single(electricity.vre_seasonal_and_week, [NO_FLEX]),
    "presi_vre_generation_and_industry_electricity_2050_flex": _single(
        electricity.vre_and_industry_electricity_flex, [NO_FLEX, FULL]),
    "presi_vre_generation_and_industry_electricity_2050_flex_week": _single(
        electricity.vre_and_industry_electricity_flex, [NO_FLEX, FULL], week=True),
}


def builder(name: str) -> Callable[[str], None]:
    """Build function of the figure `name` (thesis or presentation)."""
    return THESIS_FIGURES[name].build if name in THESIS_FIGURES else PRESENTATION_FIGURES[name]
