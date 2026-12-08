# MGA run history

Notes moved verbatim (2026-10-30) out of the comments of `submit_euler_mga.sh`
and the docstring of `run_model.py`, so the scripts only describe what they do.
The task_ids refer to `parameters_mga.csv` at the time of writing; paths are those of the
repository layout at the time (`data/config_euler/` is now `configs/mga/`, run outputs are in
`data/results/`). The runs of the thesis are listed in `runs/mga_runs.csv`.

## submit_euler_mga.sh: tasks and resource profiles

```text
submit_euler_mga.sh — run run_model.py against parameters_mga.csv as a
SLURM array sweep on Euler (the MGA counterpart of submit_euler.sh).

One array task = one row of parameters_mga.csv (selected by
SLURM_ARRAY_TASK_ID; the row's own task_id value, NOT its position in the
file). As of 2026-09-16, all 4 rows share the same MGA setup -- batch bbo,
"share" normalisation, batch_size=n_workers=4, tolerance_explore=0.02,
config_mga_axes_capex_cum.yaml (node_capex_cumulative axes), reference_year
2020 -- and only vary time series aggregation and the period schedule:
  task_id 0 = aggregated_time_steps_per_year=1, optimized_years=7,
              interval_between_years=5 (2020 -> 2050, 7 periods every 5y)
  task_id 1 = same 7a/5a period schedule as task_id 0, but
              aggregated_time_steps_per_year=3 (finer time series
              aggregation); config-identical to the former task_id 17
              (batch4, share, tol0.02, 3ts/year, 7a/5a), just renumbered
  task_id 2 = same 7a/5a period schedule as task_id 0/1, but
              aggregated_time_steps_per_year=10 (even finer aggregation);
              config-identical to the former task_id 18
  task_id 3 = aggregated_time_steps_per_year=3, optimized_years=4,
              interval_between_years=10 (2020 -> 2050, same end year as
              task_id 0-2, but only 4 periods spaced every 10y instead of
              7 periods every 5y)

parameters_mga.csv was trimmed down to just these 4 rows on 2026-09-16
(commit "adapt tasks to submit"); the former task_ids 7, 9-20 -- covering
minmax normalisation, batch6, capex_periods axes, tolerance_explore=0.01,
a 16a/2a interval variant and the capex_cum_tech axes -- were dropped. See
`git log -p -- parameters_mga.csv` for those removed rows if you need to
resurrect one; re-add it (and a matching #SBATCH profile below) rather
than reusing a task_id number that's been retired. weights, oracle mode,
"relative"/"units" normalisation and batch sampling (strategy_mode=
"sampling") aren't swept here either -- add a row for any of those too.

Note (2026-11-26): task_id 3 was later switched to
aggregated_time_steps_per_year=1 (row "2020_4a_10a_interval_1ts_..."); the
run on disk and in figures-*/mga-run-tests is that 1ts/4a/10a run. task_id 3
was reused on 2026-10-28 for an unrelated zen_europe run.

3 more rows added 2026-09-17, all config-identical to task_id 0
(1ts/7a/5a) except as noted -- fig3a/3b comparison runs, see
scripts/plot_mga_run_tests.py's TS_RUNS (formerly plot_mga_ts_resolution.py):
  task_id 4 = seed_rng=42 (task_id 0 itself has no seed_rng set --
              batch_oracle's BBO restarts/direction fallbacks then seed
              nondeterministically from OS entropy, see run_model.py's
              module docstring -- so this is a same-config, explicit-seed
              run to compare against task_id 0's unpinned draw, not a
              "different seed from task_id 0's seed" since task_id 0
              never had one). Same batch4/40cpu/4G profile as task_id 0.
  task_id 5 = batch_size=n_workers=16 (vs. 4), solver_threads=2 (vs. the
              config's default 10) -- needs its own #SBATCH profile, see
              below.
  task_id 6 = batch_size=n_workers=32, solver_threads=2 -- same reasoning
              as task_id 5, needs its own #SBATCH profile too.

task_id 7 added 2026-09-18 (commits "new run with 48 axes added for
testing" + "adapt solver threads") -- a different axes config from
task_id 0-6, not another share/capex_cum variant:
  task_id 7 = axes_config=config_mga_axes_total.yaml (48 axes: node_capex_
              cumulative and node_carbon_emissions_cumulative each give
              4 regions x 3 until_years, node_capacity_ratio gives 4
              regions x 3 years x 2 ratio_groups -- vs. task_id 0-6's
              12-axis config_mga_axes_capex_cum.yaml), normalisation=
              per_axes (not share/minmax), tolerance_explore=0.1 (vs.
              0.02), epsilon=0.07 (vs. the config's default 0.01),
              batch_size=n_workers=16, solver_threads=2 -- same batch/
              thread shape as task_id 5, so it needs task_id 5's #SBATCH
              profile below, not the 40cpu/4G standard. No prior
              completed run at any profile for this row, and 4x the axes
              of task_id 0-6 means more per_axes directions to explore
              per batch -- treat --time as unverified too, not just
              --mem-per-cpu/--cpus-per-task.

task_id 10-13 added 2026-10-28: a stepwise retry of task_id 7 after its
Euler failure, switched from per_axes to normalisation=minmax (per_axes
divided capex axes by 15e12 although costs are in model units, ~1e6x too
small; ratio axes reached ~150x their reference 1; emissions axes went
negative). Same 8a/4a/1ts model, tol 0.1, eps 0.07, solver_threads=2.
Each row is only worth submitting once the previous one finished cleanly:
  task_id 10 = emissions-only axes (config_mga_axes_emissions.yaml, 12 axes
              + cost), batch4, max_iterations=1: bound LPs + 1 batch.
  task_id 11 = all 48 axes (config_mga_axes_total.yaml), batch4,
              max_iterations=1.
  task_id 12 = all 48 axes, batch16 (task_id 7's shape), max_iterations=3.
  task_id 13 = the full run: task_id 7 with minmax.
Profiles sized from the v9 1ts runs' slurm_usage.json (batch4: MaxRSS
~29GB, 2.4-3.6h for a full converged run; batch16/solver_threads=2: ~87GB,
1.6h) plus headroom for the larger 8a/4a v1 dataset -- refine from
`sacct -j <jobid> --format=JobID,Elapsed,MaxRSS,State` of the previous row:
  sbatch --array=10 --time=08:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  sbatch --array=11 --time=1-00:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  sbatch --array=12 --time=1-00:00:00 --cpus-per-task=32 --mem-per-cpu=4G submit_euler_mga.sh
  sbatch --array=13 --time=4-00:00:00 --cpus-per-task=32 --mem-per-cpu=4G submit_euler_mga.sh

task_id 14-15 added 2026-10-28: task_id 12 showed the node_capacity_ratio
axes reach 14-2688x the baseline capacity (idle capacity bought with the
cost slack). These rows use config_mga_axes_total_output.yaml instead:
node_output_ratio axes (share of delivered flow_conversion_output, needs
the ZEN-garden-plugins node_output_ratio change), road = passenger cars
only, years 2030/2050 for all kinds -> 33 axes (66 bound LPs, ~30 min).
  task_id 14 = test, batch4, max_iterations=1.
  task_id 15 = the full run, batch16. task_id 12 peaked at ~109 GiB of
              128G, so 5G/cpu (160G):
  sbatch --array=14 --time=02:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  sbatch --array=15 --time=4-00:00:00 --cpus-per-task=32 --mem-per-cpu=5G submit_euler_mga.sh

task_id 16-17 added 2026-10-28, supersede 15: task_id 14 showed the
heating ratio axes reach 2.8-53x, because DAC consumes heat from the shared
heat carrier (its CO2 recycled via methanation/FT/methanol). The axes yaml
now covers industrial heat only (industry_heat_electrification), and the
rows use the *_export0 dataset copy (availability_export_yearly = 0 for the
heat_industry_* carriers and glass/paper/ceramic/food). Same 33 axes.
  task_id 16 = test, batch4, max_iterations=1.
  task_id 17 = the full run, batch16 (task_id 14 peaked at ~40 GiB on 8 cpus).
  sbatch --array=16 --time=02:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  sbatch --array=17 --time=4-00:00:00 --cpus-per-task=32 --mem-per-cpu=5G submit_euler_mga.sh

task_id 18-19 added 2026-10-29: task_id 17 (33 axes) did not converge
(CI lower bound 0.000 after 192 iterations). Same rows with two regions
(config_mga_axes_total_output_2reg.yaml: north = old north + BE, NL, DE,
PL, CZ; south = the rest) -> 17 axes. Targets unchanged.
  task_id 18 = test, batch4, max_iterations=1.
  task_id 19 = the full run, batch16.
  sbatch --array=18 --time=02:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  sbatch --array=19 --time=4-00:00:00 --cpus-per-task=32 --mem-per-cpu=5G submit_euler_mga.sh

task_id 20-23 added 2026-11-03, after task_id 19 stalled (CI ~0.01 after 324
batch16 iterations, tolerance_explore 0.1). Two findings:
  1. The node_carbon_emissions_cumulative axes counted only
     carbon_emissions_technology (process emissions, carbon_storage -1), not
     carbon_emissions_carrier, where ZEN-europe books fossil CO2 (natural gas,
     crude oil, coal, lignite at import). Fixed in ZEN-garden-plugins: the
     axes now sum technology + carrier emissions, i.e. the share of
     carbon_emissions_annual the budget limits. task_id <= 19 used the old
     definition.
  2. tolerance_explore 0.1 in minmax units is far stricter than any converged
     run so far: the converged share/tol0.02 capex runs (task_id 0/5),
     re-expressed in minmax units, have a 95% gap quantile of ~0.45-0.50.
     The new full rows use 0.3; implied_threshold_for_tolerance is tracked,
     so the diagnostics show which tolerance each run reaches over time.
  task_id 20 = CO2-fix test (17 axes), batch4, max_iterations=1.
  task_id 21 = CO2-fix full run (17 axes), batch16, tol 0.3.
  task_id 22 = ablation without emission axes (13 axes,
              config_mga_axes_total_output_2reg_noco2.yaml), batch16, tol 0.3.
  task_id 23 = capex-only axes (13 axes, config_mga_axes_capex_cum.yaml) with
              minmax on the same dataset, batch16, tol 0.3: same dimension as
              task_id 22, so 22 vs 23 isolates the effect of the axis kinds.
  21-23 use max_iterations=500: no SIGTERM handling exists, so a run killed
  by the SLURM time limit never writes polytope.npz/diagnostics.csv. Task 19
  did ~15 iterations/h (324 in 22 h), so 500 ends after ~1.5-2 days.
  sbatch --array=20 --time=02:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  20-23 use config_mga_batch_bbo_fast.yaml: task 19 (job 18836226) had 6% CPU
  efficiency (1.9 of 32 cores busy on average over 5 days) and 146 of 160 GB
  memory, i.e. most of each iteration was pyoNearOpt's single-core gap
  sampling + BBO, not the parallel solves. The fast config halves n_samples
  (2000 -> 1000), cuts max_function_evaluations 2000 -> 500 and samples on 8
  processes (batch.n_jobs_sampling, new in ZEN-garden-plugins). The sampling
  processes re-import run_model.py (~0.3-0.5 GB each), hence 6G per cpu.
  sbatch --array=21 --time=4-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh

task_id 30-31 added 2026-11-05: run 21's model and settings with one region
(all 28 nodes), 2030/2038/2050 and a CO2 storage axis
(config_mga_axes_total_output_1reg_co2storage.yaml): heating share, passenger
road share, storage utilisation, cumulative emissions, cost -> 13 axes. 2040 is
not a model year (2022 + 4k), hence 2038. The storage axis is the new
node_limit_utilisation kind in ZEN-garden-plugins: CO2 injected in the year /
(max(capacity_limit, existing capacity) x hours). carbon_storage has an
injection rate only, no reservoir, so it measures use of the rate limit (about
113 ktCO2/h, 0.99 Gt/yr), not of a storage volume. The existing kinds do not
fit: tech capacity has no year window, a capacity ratio can be moved by idle
capacity (see task_id 12), and carbon_storage has no output for node_output_ratio.
With one region, all_co2_until_2050 sits at the budget in the baseline. Overshoot
costs 5000 EUR/t in 2050, ~1275 EUR/t after discounting at 5%, so the slack buys
~1.3 Gt: task_id 30's range is 5.6-25.2 Gt around 23.8 Gt, i.e. mostly downwards.
  task_id 30 = test, batch4, max_iterations=1, to calibrate task_id 31 and check
              the new axis stays within 0-1 in polytope.npz.
  task_id 31 = the full run, batch16, tol 0.3. Flags are task_id 21's; refine
              them from task_id 30's sacct output.
  sbatch --array=30 --time=02:00:00 --cpus-per-task=8 --mem-per-cpu=6G submit_euler_mga.sh
  task_id 32 = task_id 31 with tolerance_explore 0.15 and max_iterations=700.
              Run 21 (17 axes) reached only ~0.31 after 486 iterations, and
              extrapolating gives ~0.23-0.27 for 13 axes at 700, so expect
              converged=False; read the reached
              level from implied_threshold_for_tolerance in diagnostics.csv.
  sbatch --array=31 --time=4-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh
  sbatch --array=32 --time=5-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh

task_id 33 added 2026-11-09: task_id 32 (as actually run, max_iterations 1200)
on the dataset with a first-year freeze. Without diffusion limits the model
built freely in 2022 (15.8 GW electrode boilers -> 35.5% electrified industrial
heat from 0.4% existing; CCS use 2.6% vs 0.2%). scripts/freeze_first_year_additions.py
set capacity_limit = 0 in 2022 for the axes' numerator technologies (industry
electrode boilers and heat pumps, BEV) and carbon_storage, in place in
zen-europe-old/..._export0 (also replaces the HPs' 2% first-year cap). ZEN-garden
then fixes their 2022 capacity_addition to 0, so the three shares start from
existing capacity. Later years are unchanged. Output folder suffix _FREEZE2022.
  sbatch --array=33 --time=5-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh

task_id 44 added 2026-11-11: task_id 33 with 5 ts/yr, tolerance_explore 0.1,
epsilon 0.01 and config_mga_axes_ind_heating_thesis.yaml (heat output share,
CO2 storage utilisation, imported biomass at 2034/2050, plus cost). The first
submission (job 20575193_44, 32 cpus x 6G = 192G, 2 threads/worker) was
OOM-killed after 8h20 at ~200 GB in batch iteration 1. Sizing from the
5-ts plain LP (parameters.csv row 14, job 20570071_14: MaxRSS 26 GiB, solve
1256 s at 16 threads): batch16 needs ~16 x 26 GiB x 1.3 = ~550 GiB, so only
bigmem (768 GB) or fat nodes fit. Updated 2026-11-12: solver_threads 2 -> 8
(at 2 threads one iteration took ~1.5-3 h, i.e. >3 weeks for run 33's 361
iterations) and max_iterations 2000 -> 300 so the run finishes inside the
14-day limit (no SIGTERM handling -> a time-limit kill writes no results).
  sbatch --array=44 --cpus-per-task=128 --mem-per-cpu=5G submit_euler_mga.sh

task_id 45 added 2026-11-12: task_id 44 with 1 ts/yr and solver_threads 2 --
a quick preview of run 44's results. Resources as task_id 33 (same 1-ts model,
batch16 x 2 threads, 192 GB; axis count barely changes LP memory).
  sbatch --array=45 --time=5-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh

task_id 46 added 2026-11-12: task_id 45 with a stricter convergence check,
tolerance_prob 0.90 -> 0.95 and n_samples 1000 -> 4000 (new optional
parameters_mga.csv columns, applied by run_model.py to plugins.mga.batch; blank
= config value). Run 45 (job 20657485) climbed fast (CI lower 0.17 at iteration 3
vs run 33's 0.003; 7 vs 13 axes), so 46 checks how much the result moves when
95 % of directions must be within tol 0.1. 4000 samples narrow the CI to about
+/-1 pp so 0.95 is resolvable. Same resources as 45.
  sbatch --array=46 --time=5-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh

task_id 54/56/57 added 2026-11-13: tasks 44/46/47 rerun on the new ZEN-Europe
model. Dataset zen-europe-new/zen_europe_no_flex_no_diffusion_export0 = copy of
the ZEN-Europe-generated zen_europe_no_flex_no_diffusion with
availability_export_yearly 0 for the 16 product + industry-heat carriers (as the
old _export0) and scripts/freeze_first_year_additions.py <dataset> (2022 freeze,
same technologies as task 33). 54 = 44 with tolerance_prob 0.95 / n_samples 4000
(as 46). Job 20634844_44 had failed after 14 h in batch iteration 3 on the
scratch file-count quota (not memory, MaxRSS ~503 GiB); it was submitted with
--mem-per-cpu=5600M (700G).
  sbatch --array=54 --cpus-per-task=128 --mem-per-cpu=5600M submit_euler_mga.sh
Job 20739678_54 failed after 4h58 in batch iteration 1 (MaxRSS 440 GiB): several
LPs ended "Sub-optimal termination", and a cut then excluded a stored design by
1.9e-4, above pyoNearOpt's hard-coded max_pushback of 1e-4 (add_cut in
approximation_class.py). 2026-11-14: new numeric_focus column in
parameters_mga.csv, 2 for task 54 only (as parameters.csv rows 0-10); same
submit line.
  sbatch --array=56-57 --time=5-00:00:00 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh

task_id 64/67: same dataset, axes and FREEZE2022 / ci 0.95 / 4000 samples as
54/57, with epsilon 0.01 -> 0.002 and tolerance_explore 0.01.
  64 = 54 (5 ts/yr, numeric_focus 2, solver_threads 8) with tolerance_explore
       0.1 -> 0.01 and max_iterations 300 -> 50.
  67 = 57 (1 ts/yr, solver_threads 2) with max_iterations 300 -> 6000.
Both were running on Euler as of 2026-11-26 (jobs 22390122_64, 22390129_67).
Decision 2026-11-26: run 64 is not used in the thesis (it changes tolerance and
slack at once vs. 54); 67 vs 57 is the only clean cost-slack pair.

task_id 65 (run T9, added 2026-11-27): 54 (5 ts/yr, tolerance_explore 0.1,
numeric_focus 2, solver_threads 8) with epsilon 0.01 -> 0.002 and
max_iterations 300 -> 50, i.e. the 5-ts cost-slack counterpart of 67 vs 57.
Status pending in runs/mga_runs.csv (no job ID yet). Same resource profile as 54/64:
  sbatch --array=65 --cpus-per-task=128 --mem-per-cpu=5600M euler/submit_euler_mga.sh
Submitted 2026-11-27 as job 22736967_65.
Run 64 (job 22390122_64) was dropped from parameters_mga.csv in the 2026-11-26
cleanup and restored 2026-11-27; it is T10 in runs/mga_runs.csv. Job 22390122_64
ended NODE_FAIL after 1 d 21 h 44 min (Euler node failure, no Python traceback;
.err just stops mid-run after the usual linopy warnings and "The optimization
is suboptimal" lines).
DONE 2026-12-08: run 65 completed (converged after 33 iterations, 393 evaluations,
249 h of solve rounds) and became the thesis main run, renamed T9 -> T0. It replaces T1
in Fig. 7 / A6, joins A07-A09 (new A07/A08 effect "Cost slack (5 ts)": T1 vs T0), and
A10 compares T1 vs T0.

task_id 71/72 (runs T4/T6, added 2026-12-01): 1 ts/yr, epsilon 0.002, all other
columns as 67 (solver_threads 2, max_iterations 6000, no numeric_focus).
  71 = 67 with tolerance_explore 0.01 -> 0.1, i.e. 56 at epsilon 0.002 (the 1-ts
       counterpart of 65).
  72 = 67 (tolerance_explore 0.01) normalised with run 57's scale: new column
       normalisation_reference = config_mga_normalisation_reference_run57.yaml
       (run 57's bounds_phys + cost_epsilon 0.01) -> plugins.mga.
       normalisation_reference. VMM still runs at epsilon 0.002 (outer box, seed
       points, bounds_phys); only scale/offset come from run 57, cost axis
       scale 0.01*C*. So tolerance 0.01 means the same physical gap as in 57.
       NEEDS the ZEN-garden-plugins version with normalisation_reference
       (feature/mga) -- git pull it on Euler before submitting.
       Check with run 67's bounds: in run-57 scale its eps-0.2% ranges are
       still [0, 1] on 5 of 6 design axes, co2_storage_2034 0.57, cost 0.2 --
       so 72 vs 67 differs mainly in the cost-axis (and CO2-storage-2034) scale.
Runtime: 67 converged after 948 iterations in 1 d 15 h (~147 s/iteration), so
max_iterations 6000 (~10 d at that rate) stays under the 14-day #SBATCH default
(not the 5 days 67 was submitted with); 71 and
72 should need fewer iterations. Same resource profile as 56/57:
  sbatch --array=71-72 --cpus-per-task=32 --mem-per-cpu=6G euler/submit_euler_mga.sh

task_id 73-75 (runs T7-T8, added 2026-12-02): test runs for the convergence
effects in thesis Fig. A7/A8, so these effects can be shown with T runs instead of
the old V/Z calibration runs. All are 56 (T2: 1 ts/yr, tolerance 0.1, epsilon 0.01)
with one change each, and max_iterations 6000 so that only the CI rule stops them:
  73 = T7:  axes_config config_mga_axes_ind_heating_thesis_ev.yaml -- adds the
            passenger road electrification share (BEV / (BEV + ICE petrol + ICE
            diesel)) in 2034/2050 -> 9 axes incl. cost.
  74 = T11: axes_config config_mga_axes_ind_heating_thesis_ev_3years.yaml -- as 73
            with the snapshot years 2034/2042/2050 -> 13 axes incl. cost.
  75 = T8: batch_size = n_workers = 4 (vs 16), same axes as 56.
Runtime (56 needed 212 evaluations / 27 min): more axes need many more
evaluations. The old Z runs took 6,185 evaluations / 13 h with 13 axes, at the looser
tol 0.15. Estimates: 75 about 1-3 h, 73 about 2-8 h, 74 about 10 h to 2 days.
All fit the 14-day #SBATCH default (not overridden). The new axis configs must be
on Euler (git pull) before submitting:
  sbatch --array=73-74 --cpus-per-task=32 --mem-per-cpu=6G euler/submit_euler_mga.sh   # 16 workers x 2 threads, as 56
  sbatch --array=75 --cpus-per-task=8 --mem-per-cpu=8G euler/submit_euler_mga.sh       # 4 workers x 2 threads, ~40 GiB

Run table: euler/mga_runs.csv maps each Euler job ID to a short run_id
(V = old v9 calibration, Z = ZEN-Europe v1 calibration, T = thesis) with its
settings (time steps, periods, axes, tolerance, slack, batch, CI target, ...).
The relevant sacct lines are in euler/slurm_usage/mga_sacct_2026-11-26.txt.

sacct outcomes (euler/slurm_usage/mga_sacct_2026-11-26.txt; imported into each
run folder's slurm_usage.json by scripts/import_slurm_usage.py):
  21  19535629_21 completed, 24 h 18 min, 32 CPU / 192G, MaxRSS 146 GiB.
  32  19881756_32 completed, 13 h 20 min (two cancelled starts 19876818, 19879592).
  33  20326035_33 completed, 6 h 34 min.
  44  never completed: 20575193_44 OOM at 192G, 20634844_44 scratch file quota.
  45  20657485_45 completed, 12 min.   46  20659061_46 completed, 20 min.
  47  20660743_47 completed, 2 h 05 min, 32 CPU / 192G, MaxRSS 140 GiB.
  54  20739678_54 failed (cut pushback, see above), 20884666_54 failed after
      11 h 37 min, 20979167_54 completed after 4 d 2 h, 128 CPU / 700G, MaxRSS 507 GiB.
  56  20739701_56 completed, 27 min.   57  20739701_57 completed, 3 h 21 min.
The 1-ts batch16 runs all peak at 130-146 GiB, independent of run length.

Requires the MGA install step in setup_euler_env.sh to have been run once
(clones + installs ZEN-garden-plugins and near_optimal_tools/pyoNearOpt,
incl. the "bbo" extra needed by batch bbo mode).

Resource profile. task_id 0-4 use batch_size=n_workers=4, so cpus-per-task
is sized as 4 workers x 10 threads/worker = 40, since each worker's solver
requests Threads=10 -- the worker pool needs dedicated cores per worker
instead of dividing a flat core count. mem-per-cpu=4G (160G total): task_id
10/13 (the former share/tolerance_explore rows, same normalisation as
today's rows) were OOM-killed at 40 cpus x 1G on 2026-08-28 (jobs
12067246_10/_13), so don't drop below 4G/cpu. --time=14-00:00:00: the
former task_id 17 (config-identical to today's task_id 1) completed in 8d
at this cpu/mem profile (job 12374944 retry); 14d is the standard padding
used for every row since, so this is the #SBATCH default below -- no need
to pass --time/--cpus-per-task/--mem-per-cpu on the command line, just:
  sbatch --array=0-4 submit_euler_mga.sh    # task_id 0-4, batch4/share/tol002

task_id 5/6 use a bigger batch_size (16/32) than the config's default
Threads=10 was tuned for; rather than scale cpus-per-task to
batch_size x 10 (160/320 cores -- likely bigger than a single Euler node,
and the exact profile that thread-thrashed/OOM'd the retired batch8/batch16
rows once flat BLAS/numexpr thread pools oversubscribed it, see this
script's OPENBLAS_NUM_THREADS etc. exports below), each row's own
solver_threads column pins Gurobi's per-worker Threads down to 2, so
cpus-per-task only needs batch_size x 2 cores -- pass that as an explicit
CLI override (CLI flags win over the #SBATCH defaults above), since these
2 rows don't fit the 40cpu/4G standard profile:
  sbatch --array=5 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh   # task_id 5: batch16, 32cpu/192GB
  sbatch --array=6 --cpus-per-task=64 --mem-per-cpu=6G submit_euler_mga.sh   # task_id 6: batch32, 64cpu/384GB
None of task_id 5/6/7 has a prior completed run at this profile (unlike
the 14d/40cpu/4G standard, backed by job 12374944_17's own 8d completion)
-- watch their first attempts and adjust --time/--mem-per-cpu if they OOM
or run long.

task_id 7 shares task_id 5's batch16/solver_threads=2 shape, so the same
32cpu/192GB override applies -- but it's also the first run of the
per_axes/axes_total (48-axis) combination, so --time=14-00:00:00 (the
#SBATCH default) is an untested guess here, not a validated floor like it
is for task_id 0-4:
  sbatch --array=7 --cpus-per-task=32 --mem-per-cpu=6G submit_euler_mga.sh   # task_id 7: batch16/per_axes/axes_total, 32cpu/192GB, time unverified
```

## submit_euler_mga.sh: why the BLAS/numexpr/polars thread pools are pinned to 1

```text
Every current row runs batch bbo mode, which forks/spawns batch_size worker
PROCESSES, each with its own dedicated 10 cpus for Gurobi
(solver_options["Threads"]=10 already accounts for those). Left unset,
numpy/pandas/numexpr inside each worker separately try to size their own
BLAS/numexpr thread pools off the allocation's full cpus-per-task
(batch_size x 10) rather than the 10 cpus that worker actually owns --
batch_size of them doing that concurrently oversubscribes the node's
process/thread budget. Seen on old batch8/batch16 rows (job 11281957,
task_ids retired since): repeated "OpenBLAS blas_thread_init:
pthread_create failed ... Resource temporarily unavailable", then a worker
died mid `import numpy` during pool (re)spawn, and the pool's `close()` ->
`executor.shutdown(wait=True)` hung waiting on it -- both runs sat idle for
~3 days until SLURM killed them at --time, having made zero progress past
the first outer iteration. A batch4 row hit the same warning 3x but had
enough headroom to survive and complete normally -- which is the batch_size
all 4 current rows use. Pinning these to 1 removes the oversubscription;
Gurobi's own thread count is unaffected since it's set explicitly via
solver_options, not these vars.

Same issue hit polars (pulled in transitively via linopy, which builds the
LP model in each worker) on a batch16 rerun: its Rust async executor sizes
its own thread pool off the full cpus-per-task allocation the same way
OpenBLAS did, so 16 workers doing that concurrently panicked with
"async-executor-N ... WouldBlock: Resource temporarily unavailable", and
once enough threads/processes had piled up, even Python's own
multiprocessing fork() started failing the same way
(BlockingIOError: [Errno 11] Resource temporarily unavailable). Pinned the
same way as the BLAS libs above.
```

## run_model.py: change log of the sweep driver

```text
ZEN-models run, adapted to run as a SLURM array sweep.

CHANGES:
  * `my_dataset`, `my_comment` and every `system_overrides` value now come from
    ONE ROW of `parameters.csv`, selected by --task_id. So each row is a complete
    run configuration and a SLURM array can run them all in parallel.
  * Instead of patching the dataset's shared system.json in place (which races
    when several array tasks run at once, and can leave the file corrupted if a
    job is killed), each task STAGES A PRIVATE COPY of the dataset, patches that
    copy, and runs on it. Your pristine dataset (in ZEN-creator/outputs or
    data/) is never modified.
  * On Euler, the staged dataset and the results go to $SCRATCH.
  * `--params` selects which CSV to sweep over (default parameters.csv). Each
    row may also set a `config` column (e.g. config_mga_weights.yaml) to pick
    which data/*.yaml config to run with; rows without it use config.yaml, so
    the original parameters.csv/submit_euler.sh path is unaffected.
  * Rows may also set a `normalisation` column (e.g. "relative", "units" or
    "minmax") that overwrites plugins.mga.normalisation in a private staged
    copy of the chosen config -- the shared data/*.yaml config is never
    touched, so one config_mga_bbo.yaml / config_mga_sampling.yaml covers
    all normalisation modes instead of needing a config file per mode.
  * Rows may also set `batch_size` / `n_workers` / `tolerance_explore` /
    `seed_rng` columns that overwrite the matching keys under
    plugins.mga.batch (batch mode only) in the same private staged copy, the
    same way `normalisation` does -- e.g. a row using normalisation="share"
    can set its own tolerance_explore without changing the shared config
    file's value for the other (minmax) rows that also point at it.
    `seed_rng` pins pyoNearOpt's batch_oracle RNG (BBO restarts + direction
    fallbacks); left unset, batch_oracle seeds nondeterministically from OS
    entropy (see shared_direction_oracle._get_rng), so two rows with
    otherwise-identical config still explore different directions and are
    NOT reproducible against each other unless both set seed_rng explicitly.
    `max_iterations` caps plugins.mga.batch.max_iterations the same way --
    e.g. for short Euler test rows that only need the bound LPs plus a
    batch iteration or two before committing to a full run.
  * Rows may also set a `solver_threads` column that overwrites
    solver.solver_options.Threads in the same private staged copy. Batch
    mode forks batch_size worker processes that each run their own Gurobi
    solve concurrently, so cpus-per-task (see submit_euler_mga.sh) needs to
    be sized as batch_size x Threads-per-worker -- a row using a larger
    batch_size than the shared config's default Threads was tuned for
    should set solver_threads to whatever per-worker core count its own
    #SBATCH profile actually allocates, or Gurobi will oversubscribe the
    node (see submit_euler_mga.sh's batch8/batch16 postmortem).
  * The `axes` block for every MGA mode except `weights` is no longer
    duplicated per config file -- it's merged in from data/config_euler/config_mga_axes_capex.yaml
    (the default) into the private staged copy, so all five
    config_mga_{bbo,sampling,oracle,batch_bbo,batch_sampling}.yaml files
    share one axes definition. A row may set an `axes_config` column (e.g.
    config_mga_axes_capex_cum.yaml) to merge in a different axes file
    instead, without touching the shared default.
  * Any system_overrides key a row's CSV doesn't set falls back to
    DEFAULT_SYSTEM_OVERRIDES, so a sweep whose rows all share the same
    dataset-processing setup (e.g. parameters_mga.csv) doesn't need to repeat
    those columns in every row -- a row can still override any of them by
    adding that column, the way parameters.csv already does explicitly.
    A BLANK cell in an existing system column means "keep the dataset's own
    system.yaml value" (no override, no default) -- e.g. rows 50/51 run the
    zen-europe datasets exactly as generated.
  * Solver/degeneracy tests for the TES/DSM (full flexibility) models, all
    applied to the private staged copies only:
    `solver_options` ("BarOrder=1;BarHomogeneous=0") merges any Gurobi
    parameters into solver.solver_options; `cost_noise` (+ `noise_seed`)
    multiplies TES/DSM cost parameters by (1 + eps*u), u ~ U(-1, 1), per node;
    `flex_cost_fix` = 1 gives TES/DSM a power capex (0.1 x energy capex) and
    TES a 0.5 Euro/MWh variable opex (numerical test, not final data).
    See scripts/solver_tests/NOTES.md.
  * Datasets are looked up first in data/outputs/zen-europe-new (current
    ZEN-europe output, models.yaml names), then data/outputs/zen-europe-old (older
    ZEN-europe output), then ZEN-creator/outputs, then data/ (see
    DATASET_SEARCH_DIRS).

Run one row by hand (local test):   python run_model.py --task_id 0 --run_on local
On Euler it is launched by submit_euler.sh (or submit_euler_mga.sh) via the
SLURM array.
KNOWN ISSUE (ZEN-garden, not patched here): for interval_between_years (dy) > 1,
`constraint_technology_diffusion_limit` in zen_garden/model/technology/technology.py
scales the growth term correctly ((1+max_diffusion_rate)**dy - 1) but NOT the
"unbounded" terms -- `market_share_unbounded * capacity_previous` and
`capacity_addition_unbounded` are per-year amounts, while capacity additions are
per investment period. The docstring states dy*(xi*sum(S) + zeta), but the code
omits the factor dy, so at dy=2 the unbounded diffusion allowance is effectively
halved (no effect at dy=1). Results at dy > 1 (e.g. v9 and the 2a v10 runs) are
therefore slightly more diffusion-constrained than intended. Left unfixed on purpose.
```

Run IDs renumbered 2026-12-03 (grouped by setting, thesis Fig. A7-A9): T1-T3 unchanged,
old T7 -> T4, T4 -> T5, T8 -> T6, T9 -> T7, T11 -> T8, T5 -> T9, T6 -> T10, T10 -> T11.
All IDs above already use the new numbering.

Run ID change 2026-12-08: T9 (run 65) -> T0, the thesis main run.
