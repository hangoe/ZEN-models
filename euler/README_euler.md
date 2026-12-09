# Running ZEN-models on Euler

How the runs of the thesis were run on the ETH Euler cluster (SLURM). Access to Euler:
https://scicomp.ethz.ch/wiki/Accessing_the_clusters.

## 1. Files

| File | Role |
|---|---|
| `run_model.py` | Runs **one row** of a run table (`--task_id`; table chosen by `--params`, default `runs/parameters.csv`). Stages a private copy of the dataset, applies the row's `system` overrides to the copy, and runs ZEN-garden. |
| `runs/parameters.csv` | Single runs, one row per run. Columns: `my_dataset`, `my_comment`, one column per `system` override, plus optional meta columns (e.g. `numeric_focus`). Runs `configs/config.yaml`. |
| `euler/submit_euler.sh` | SLURM array job for `runs/parameters.csv`. |
| `runs/parameters_mga.csv` | MGA runs T0-T8. Adds the `config`, `normalisation`, `batch_size`, `n_workers`, `tolerance_explore`, `axes_config`, ... columns. |
| `euler/submit_euler_mga.sh` | SLURM array job for `runs/parameters_mga.csv`. Its header lists the resource profiles of the thesis runs. |
| `euler/setup_euler_env.sh` | One-time environment build (venv + `zen_garden`, plus the MGA plugin and `pyoNearOpt`). |
| `euler/slurm_usage/` | sacct records of the MGA jobs; `prep/import_slurm_usage.py` writes them into `slurm_usage.json` of each MGA result folder (Fig. A8). |

Code and datasets live in the home directory (`/cluster/home/<user>/ZEN-models`); outputs are
written to scratch (`/cluster/scratch/<user>`, purged after about two weeks).

## 2. Setup (once)

```bash
cd /cluster/home/<user>/ZEN-models
bash euler/setup_euler_env.sh     # builds .venv; never create a venv inside the job
source .venv/bin/activate
python -c "from zen_garden import run, Results; print('imports OK')"
```

The output of `setup_euler_env.sh` should end with `registered plugins: [..., 'mga', ...]` and
`pyoNearOpt OK`. The script clones `$HOME/ZEN-garden-plugins` once and never re-pulls; update it
with `git -C $HOME/ZEN-garden-plugins pull`. Both submit scripts load
`stack/2024-06 gcc/12.2.0 python/3.12.8 gurobi/13.0.0`.

## 3. How a run works

```
runs/parameters.csv   euler/submit_euler.sh           compute nodes
 task_id 0  ─┐     sbatch --array=0-2   ─┐       ┌─ run_model.py --task_id 0
 task_id 1  ─┼──────► (SLURM array)      ├──────►├─ run_model.py --task_id 1
 task_id 2  ─┘                           ┘       └─ run_model.py --task_id 2
```

`SLURM_ARRAY_TASK_ID` → `--task_id` → the row with that `task_id` (not its position in the file).
Per task, `run_model.py`:

1. reads its row,
2. copies the dataset to a private per-task folder on scratch (parallel tasks never clash and the original is never modified),
3. applies the row's overrides to the copy's `system.json`/`system.yaml`,
4. runs ZEN-garden, writing to `$SCRATCH/zen_runs/outputs/<my_dataset>_<my_comment>`.

With `--run_on local`, outputs go to `data/results/single/` instead.

### Row columns

Every column except the ones below is a `system.yaml` override (a blank cell keeps the
dataset's value; a system key without a column falls back to `DEFAULT_SYSTEM_OVERRIDES` in
`run_model.py`). All of these only change private staged copies.

| Column | Effect |
|---|---|
| `my_dataset`, `my_comment` | Dataset name (looked up in `data/datasets/`) and run name; output folder `<my_dataset>_<my_comment>`. |
| `config` | Config file (`config_mga_*` from `configs/mga/`, others from `configs/`); default `config.yaml`. |
| `axes_config` | Axes file in `configs/mga/` that replaces `plugins.mga.axes`. |
| `normalisation`, `normalisation_reference`, `epsilon` | Override `plugins.mga.normalisation` / `normalisation_reference` / `epsilon`. |
| `batch_size`, `n_workers`, `tolerance_explore`, `seed_rng`, `max_iterations`, `tolerance_prob`, `n_samples` | Override the keys of `plugins.mga.batch`. Without `seed_rng`, batch mode is not reproducible between runs. |
| `solver_threads`, `numeric_focus`, `solver_options` | Override Gurobi `Threads`, `NumericFocus`, or any `Key=value;Key=value` options. |

## 4. Submitting

Submit from the repository root:

```bash
sbatch --array=0-2,5-7,15,16 euler/submit_euler.sh   # single runs, 10 time steps
sbatch --array=9,10 euler/submit_euler.sh            # single runs, 20 time steps
sbatch --array=65 --cpus-per-task=128 --mem-per-cpu=5600M euler/submit_euler_mga.sh   # MGA main run T0
```

The profiles of all MGA runs are in the header of `euler/submit_euler_mga.sh`. Batch mode forks
`batch_size` Gurobi workers, so `cpus-per-task` = `batch_size × solver_threads`. Peak memory
was about 150 GB for the 1-time-step runs with 16 parallel solves, 46 GB with 4 (T8) and about
545 GB for the 5-time-step runs (T0, T1). A running MGA job reports its convergence in the log
(`CI: [...] | target: 0.95`). Logs: `zen_run[_mga]_<jobID>_<task>.out` / `.err`.

Check the resource use of a finished job with
`sacct -j <jobID> --format=JobID,Elapsed,TotalCPU,MaxRSS,ReqMem,State`.

## 5. Getting results back

Download from scratch before it is purged:

```bash
scp -r euler:/cluster/scratch/<user>/zen_runs/outputs/<run> data/results/single/   # or data/results/mga/
```

For the MGA runs only the `*_batch_summary/` folder (`polytope.npz`, `diagnostics.csv`) is needed
by the figures. Save the sacct record of the job to `euler/slurm_usage/` and run
`python prep/import_slurm_usage.py euler/slurm_usage/<file>.txt` to add its `slurm_usage.json`.
