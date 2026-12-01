"""Run one row of a run table (runs/parameters.csv or runs/parameters_mga.csv).

Each row is a complete run: dataset, comment, config file and overrides. The row's
dataset is staged as a private copy (on Euler under $SCRATCH), the row's system columns
are applied to that copy, MGA and solver columns to a private copy of the config, and
ZEN-garden runs on both. The shared dataset and config files are never modified.

Columns other than META_COLUMNS are system.yaml overrides; system keys a row has no
column for fall back to DEFAULT_SYSTEM_OVERRIDES, and a blank cell keeps the dataset's
own value. Column reference: euler/README_euler.md.

    python run_model.py --task_id 1 --run_on local                       # one row locally
    python run_model.py --task_id 54 --params runs/parameters_mga.csv    # MGA row

On Euler, rows are launched by euler/submit_euler.sh and euler/submit_euler_mga.sh.

Known ZEN-garden issue (not patched here): for interval_between_years > 1,
constraint_technology_diffusion_limit scales the growth term but not the "unbounded"
terms, so diffusion is slightly over-constrained at dy > 1.
"""

import argparse
import json
import logging
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from zen_garden import run

# Own stdout handler: ZEN-garden configures the root logger itself.
logger = logging.getLogger("run_model")
logger.setLevel(logging.INFO)
logger.propagate = False
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("[run_model] %(message)s"))
logger.addHandler(_handler)

REPO_DIR = Path(__file__).resolve().parent
CONFIG_DIR = REPO_DIR / "configs"             # config.yaml (single runs)
MGA_CONFIG_DIR = CONFIG_DIR / "mga"           # config_mga_*.yaml (MGA modes and axes)
DATASETS_DIR = REPO_DIR / "data" / "datasets"  # ZEN-Europe datasets (generated with ZEN-Europe)
LOCAL_RESULTS_DIR = REPO_DIR / "data" / "results" / "single"

# Columns that are not system.yaml overrides; every other column of a row is one.
META_COLUMNS = {
    "my_dataset", "my_comment", "config", "normalisation", "batch_size",
    "n_workers", "axes_config", "tolerance_explore", "seed_rng",
    "solver_threads", "epsilon", "numeric_focus", "max_iterations",
    "tolerance_prob", "n_samples", "normalisation_reference",
    "solver_options",
}

# system.yaml overrides for keys a table has no column for (parameters_mga.csv shares
# them; parameters.csv sets its own).
DEFAULT_SYSTEM_OVERRIDES = {
    "conduct_time_series_aggregation": True,
    "aggregated_time_steps_per_year": 5,
    "reference_year": 2050,
    "optimized_years": 1,
    "interval_between_years": 5,
    "use_rolling_horizon": False,
}

# Config used when a row has no "config" value (single runs).
DEFAULT_CONFIG = "config.yaml"


def apply_axes_override(run_config: dict, axes_config_path: Path | None) -> None:
    """Replace plugins.mga.axes with the row's axes file, in-place.

    The axes live in their own files (configs/mga/config_mga_axes_*.yaml), so the
    mode configs don't each carry a copy. No-op for configs without plugins.mga and
    for rows without an axes_config.
    """
    mga_cfg = run_config.get("plugins", {}).get("mga")
    if mga_cfg is None or axes_config_path is None:
        return
    with open(axes_config_path) as f:
        mga_cfg["axes"] = yaml.safe_load(f)


def apply_normalisation_override(run_config: dict, config_name: str, normalisation: str) -> None:
    """Overwrite plugins.mga.normalisation in-place with the row's value."""
    mga_cfg = run_config.get("plugins", {}).get("mga")
    if mga_cfg is None:
        raise SystemExit(
            f"[run_model] row sets normalisation={normalisation!r} but "
            f"{config_name} has no plugins.mga block to apply it to."
        )
    mga_cfg["normalisation"] = normalisation


def apply_normalisation_reference_override(run_config: dict, config_name: str,
                                           reference_path: Path) -> None:
    """Set plugins.mga.normalisation_reference from the row's YAML file, in-place.

    The file (configs/mga/config_mga_normalisation_reference_*.yaml) holds
    {bounds: {axis: [lower, upper]}, cost_epsilon}: minmax scale/offset fixed to a
    reference run's bounds instead of this run's own VMM bounds.
    """
    mga_cfg = run_config.get("plugins", {}).get("mga")
    if mga_cfg is None:
        raise SystemExit(
            f"[run_model] row sets normalisation_reference={reference_path.name!r} but "
            f"{config_name} has no plugins.mga block to apply it to."
        )
    with open(reference_path) as f:
        mga_cfg["normalisation_reference"] = yaml.safe_load(f)


def apply_epsilon_override(run_config: dict, config_name: str, epsilon) -> None:
    """Overwrite plugins.mga.epsilon (cost slack: total cost <= (1 + epsilon) C*)
    in-place with the row's value."""
    mga_cfg = run_config.get("plugins", {}).get("mga")
    if mga_cfg is None:
        raise SystemExit(
            f"[run_model] row sets epsilon={epsilon!r} but "
            f"{config_name} has no plugins.mga block to apply it to."
        )
    mga_cfg["epsilon"] = epsilon


def apply_batch_overrides(run_config: dict, config_name: str, batch_size, n_workers, tolerance_explore, seed_rng,
                          max_iterations=None, tolerance_prob=None, n_samples=None) -> None:
    """Overwrite plugins.mga.batch.{batch_size, n_workers, tolerance_explore, seed_rng,
    max_iterations, tolerance_prob, n_samples} in-place with the row's values.

    seed_rng left unset keeps the nondeterministic default seeding; tolerance_prob (CI
    target) and n_samples (directions per CI estimate) set the convergence check.
    """
    if (batch_size is None and n_workers is None and tolerance_explore is None
            and seed_rng is None and max_iterations is None
            and tolerance_prob is None and n_samples is None):
        return
    batch_cfg = run_config.get("plugins", {}).get("mga", {}).get("batch")
    if batch_cfg is None:
        raise SystemExit(
            f"[run_model] row sets batch_size/n_workers/tolerance_explore/seed_rng/max_iterations/"
            f"tolerance_prob/n_samples but "
            f"{config_name} has no plugins.mga.batch block to apply them to."
        )
    if batch_size is not None:
        batch_cfg["batch_size"] = batch_size
    if n_workers is not None:
        batch_cfg["n_workers"] = n_workers
    if tolerance_explore is not None:
        batch_cfg["tolerance_explore"] = tolerance_explore
    if seed_rng is not None:
        batch_cfg["seed_rng"] = seed_rng
    if max_iterations is not None:
        batch_cfg["max_iterations"] = max_iterations
    if tolerance_prob is not None:
        batch_cfg["tolerance_prob"] = tolerance_prob
    if n_samples is not None:
        batch_cfg["n_samples"] = n_samples


def apply_solver_threads_override(run_config: dict, config_name: str, solver_threads) -> None:
    """Overwrite solver.solver_options.Threads in-place with the CSV row's value.

    Same private-staged-copy pattern as the other overrides. Batch mode's
    per-worker Gurobi solves each request this many threads, so
    submit_euler_mga.sh's cpus-per-task needs batch_size x solver_threads
    cores to avoid oversubscribing the node (see module docstring).
    """
    if solver_threads is None:
        return
    solver_options = run_config.get("solver", {}).get("solver_options")
    if solver_options is None:
        raise SystemExit(
            f"[run_model] row sets solver_threads but {config_name} has no "
            f"solver.solver_options block to apply it to."
        )
    solver_options["Threads"] = solver_threads


def apply_numeric_focus_override(run_config: dict, config_name: str, numeric_focus) -> None:
    """Overwrite solver.solver_options.NumericFocus in-place with the CSV row's value.

    Same private-staged-copy pattern as the other overrides. Lets badly scaled
    datasets (e.g. zen_europe, whose barrier path fails at NumericFocus 0) use
    NumericFocus 2 without slowing down every other row sharing config.yaml.
    """
    if numeric_focus is None:
        return
    solver_options = run_config.get("solver", {}).get("solver_options")
    if solver_options is None:
        raise SystemExit(
            f"[run_model] row sets numeric_focus but {config_name} has no "
            f"solver.solver_options block to apply it to."
        )
    solver_options["NumericFocus"] = numeric_focus


def apply_solver_options_override(run_config: dict, config_name: str, solver_options_str) -> None:
    """Merge a row's "Key=val;Key=val" string into solver.solver_options in-place.

    Same private-staged-copy pattern as the other overrides, but generic: one
    column covers any Gurobi parameter (BarOrder, BarHomogeneous, BarConvTol,
    Presolve, ...) for solver-setting sweeps, instead of one column per
    parameter. Values go through to_native, so "1" -> int, "1e-6" -> float.
    """
    if solver_options_str is None:
        return
    solver_options = run_config.get("solver", {}).get("solver_options")
    if solver_options is None:
        raise SystemExit(
            f"[run_model] row sets solver_options but {config_name} has no "
            f"solver.solver_options block to apply it to."
        )
    for item in str(solver_options_str).split(";"):
        if not item.strip():
            continue
        if "=" not in item:
            raise SystemExit(f"[run_model] bad solver_options entry {item!r} (expected Key=value)")
        key, value = item.split("=", 1)
        solver_options[key.strip()] = to_native(value)


def validate_plugin_config(run_config: dict, config_name: str) -> None:
    """Fail fast on an invalid plugins.mga block, before staging/running.

    The plugin's own validate_config() only runs from an after_solve hook,
    i.e. after the (potentially long) baseline solve has already finished.
    Calling it here catches e.g. a bad "normalisation" value before a SLURM
    array task burns its walltime.
    """
    mga_cfg = run_config.get("plugins", {}).get("mga")
    if mga_cfg is None:
        return
    from zen_garden_plugins.mga.plugin import validate_config
    try:
        validate_config(mga_cfg)
    except ValueError as e:
        raise SystemExit(f"[run_model] invalid plugins.mga config in {config_name}: {e}") from e


def resolve_dataset_dir(name: str) -> Path:
    candidate = DATASETS_DIR / name
    if not candidate.exists():
        raise SystemExit(f"Dataset '{name}' not found in {DATASETS_DIR}")
    return candidate


def to_native(v):
    """Convert a CSV/pandas cell to a clean Python bool/int/float/str.

    Integral floats become ints: ZEN-garden v3 validates config.yaml and
    system.yaml strictly, so e.g. batch_size=4.0 (pandas reads an int column
    with blanks as float) would be rejected.
    """
    if isinstance(v, str):
        s = v.strip()
        if s.lower() in ("true", "false"):
            return s.lower() == "true"
        try:
            return int(s)
        except ValueError:
            try:
                return float(s)
            except ValueError:
                return s
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        f = float(v)
        return int(f) if f.is_integer() else f
    return v


def working_root(run_on: str) -> Path:
    """Where staged datasets + results live. Scratch on Euler, local folder otherwise."""
    if run_on == "euler":
        return Path(os.environ.get("SCRATCH", Path.home() / "scratch")) / "zen_runs"
    return REPO_DIR / "_runs"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one row of the ZEN-garden sweep.")
    parser.add_argument("--task_id", type=int, required=True,
                        help="task_id of the row to run.")
    parser.add_argument("--run_on", type=str, default="euler",
                        choices=["local", "euler"],
                        help="Controls where staged data + results are written.")
    parser.add_argument("--params", type=str, default="runs/parameters.csv",
                        help="Run table relative to this repo, e.g. runs/parameters_mga.csv.")
    args = parser.parse_args()

    # --- 1. Read this task's configuration from the CSV --------------------------
    params_path = REPO_DIR / args.params
    table = pd.read_csv(params_path, index_col="task_id")
    if args.task_id not in table.index:
        raise SystemExit(f"task_id {args.task_id} not in {params_path} "
                         f"(available: {list(table.index)})")
    row = table.loc[args.task_id]

    def cell(column):
        """The row's value in ``column``, or None if the column or value is blank."""
        if column not in table.columns or pd.isna(row[column]):
            return None
        return row[column] if str(row[column]).strip() else None

    def native_cell(column):
        value = cell(column)
        return None if value is None else to_native(value)

    my_dataset = str(row["my_dataset"])
    my_comment = str(row["my_comment"])
    config_name = str(cell("config")).strip() if cell("config") is not None else DEFAULT_CONFIG
    axes_config = cell("axes_config")
    axes_config_path = MGA_CONFIG_DIR / str(axes_config).strip() if axes_config is not None else None
    normalisation = str(cell("normalisation")).strip() if cell("normalisation") is not None else None
    normalisation_reference = cell("normalisation_reference")
    normalisation_reference_path = (MGA_CONFIG_DIR / str(normalisation_reference).strip()
                                    if normalisation_reference is not None else None)
    batch_size = native_cell("batch_size")
    n_workers = native_cell("n_workers")
    tolerance_explore = native_cell("tolerance_explore")
    seed_rng = native_cell("seed_rng")
    max_iterations = native_cell("max_iterations")
    tolerance_prob = native_cell("tolerance_prob")
    n_samples = native_cell("n_samples")
    solver_threads = native_cell("solver_threads")
    numeric_focus = native_cell("numeric_focus")
    epsilon = native_cell("epsilon")
    solver_options_str = str(cell("solver_options")).strip() if cell("solver_options") is not None else None
    # Defaults only fill keys the CSV has no column for; a blank cell in an
    # existing column keeps the dataset's own system.yaml value.
    system_cols = [col for col in table.columns if col not in META_COLUMNS]
    system_overrides = {
        **{k: v for k, v in DEFAULT_SYSTEM_OVERRIDES.items() if k not in system_cols},
        **{col: to_native(row[col]) for col in system_cols
           if pd.notna(row[col]) and str(row[col]).strip()},
    }

    logger.info(f"task_id={args.task_id}  dataset={my_dataset}  comment={my_comment}")
    logger.info(f"config={config_name}  axes_config={axes_config_path.name if axes_config_path else None}  "
                f"normalisation={normalisation}  normalisation_reference="
                f"{normalisation_reference_path.name if normalisation_reference_path else None}")
    logger.info(f"batch_size={batch_size}  n_workers={n_workers}  tolerance_explore={tolerance_explore}  "
          f"seed_rng={seed_rng}  solver_threads={solver_threads}  epsilon={epsilon}  "
          f"numeric_focus={numeric_focus}  max_iterations={max_iterations}  "
          f"tolerance_prob={tolerance_prob}  n_samples={n_samples}")
    logger.info(f"solver_options={solver_options_str}")
    logger.info(f"system_overrides={system_overrides}")

    config_dir = MGA_CONFIG_DIR if config_name.startswith("config_mga") else CONFIG_DIR
    with open(config_dir / config_name) as f:
        run_config = yaml.safe_load(f)
    apply_axes_override(run_config, axes_config_path)
    if normalisation is not None:
        apply_normalisation_override(run_config, config_name, normalisation)
    if normalisation_reference_path is not None:
        apply_normalisation_reference_override(run_config, config_name, normalisation_reference_path)
    apply_batch_overrides(run_config, config_name, batch_size, n_workers, tolerance_explore, seed_rng, max_iterations,
                          tolerance_prob, n_samples)
    apply_solver_threads_override(run_config, config_name, solver_threads)
    apply_numeric_focus_override(run_config, config_name, numeric_focus)
    apply_solver_options_override(run_config, config_name, solver_options_str)
    if epsilon is not None:
        apply_epsilon_override(run_config, config_name, epsilon)
    validate_plugin_config(run_config, config_name)

    # --- 2. Stage a PRIVATE copy of the dataset (safe for parallel array tasks) --
    work = working_root(args.run_on) / f"task_{args.task_id}"
    staged_dataset = work / my_dataset
    if staged_dataset.exists():
        shutil.rmtree(staged_dataset)
    staged_dataset.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(resolve_dataset_dir(my_dataset), staged_dataset)

    # The patched config goes to the same private per-task folder, so concurrent
    # array tasks never share it.
    staged_config_path = work / config_name
    with open(staged_config_path, "w") as f:
        yaml.safe_dump(run_config, f, sort_keys=False)

    # --- 3. Apply the system overrides to the copy ---------------------------------
    system_path = next(
        (staged_dataset / n for n in ("system.json", "system.yaml", "system.yml")
         if (staged_dataset / n).exists()),
        staged_dataset / "system.json",
    )
    with open(system_path) as f:
        system = json.load(f) if system_path.suffix == ".json" else yaml.safe_load(f)
    system.update(system_overrides)
    with open(system_path, "w") as f:
        if system_path.suffix == ".json":
            json.dump(system, f, indent=2)
        else:
            yaml.safe_dump(system, f, sort_keys=False)

    # --- 4. Decide the output folder (scratch on Euler) --------------------------
    if args.run_on == "euler":
        out_dir = working_root(args.run_on) / "outputs" / f"{my_dataset}_{my_comment}"
    else:
        out_dir = LOCAL_RESULTS_DIR / f"{my_dataset}_{my_comment}"
    out_dir.parent.mkdir(parents=True, exist_ok=True)

    # --- 5. Run the model --------------------------------------------------------
    run(
        config=str(staged_config_path),
        dataset=str(staged_dataset),
        folder_output=str(out_dir),
    )
    logger.info(f"done task_id={args.task_id}: results in {out_dir}")


if __name__ == "__main__":
    main()
