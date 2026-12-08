# DEV-008: Implementation Report

Author: Developer

Everything in this task is SYNTHETIC, SIMULATION-ONLY and NON-CLINICAL. High reward is not evidence of
rehabilitation benefit.

## Cycle 1: 2026-12-05

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `backend/simulation/profiles.py` | added `profile_at_session(profile, session_index)` only (18 added lines, no other change; profile values untouched; no banned word in code or comments) | E-1: evaluate the patient at its next session index |
| `backend/training/evaluation.py` | new: `EvaluationPolicy`, `FixedPolicy`, `GreedyAgentPolicy`, `run_policy_episode`, `seed_sequence`, `training_seed`, `session_generator`, `evaluate_policy`, `greedy_path`, family constants | frozen-policy evaluation, key scheme (D-040) |
| `backend/training/baselines.py` | new: `RuleConfig`, `simulation_example_rule_config`, `RuleBasedPolicy`, `HARDER_ORDER`, `EASIER_ORDER` | rule baseline (D-041) |
| `backend/training/__init__.py` | exports the new names, docstring lists the modules | API |
| `experiments/analysis.py` | new: `difficulty_index`, `SessionMetrics`/`session_metrics`, `RunMetrics`/`aggregate`, `episodes_to_level`, `bootstrap_ci`, `summarize`, `paired_differences`, `paired_verdict`, `h3_verdict`, `overall_verdict`, `hypothesis_rows`, `summary_rows`, `write_csv`, all column constants | metrics, statistics, verdict rules, CSV schema (D-042) |
| `experiments/svg_plot.py` | new: `Series`, `BarGroup`, `line_chart`, `bar_chart`, `write_svg` (standard library only) | charts without a new dependency |
| `experiments/run_experiments.py` | new: `ExperimentConfig`, `default_preset`, `quick_preset`, `run_experiment`, `main`, tables, `summary.md`, `config.json`, sanity checks, charts | experiment driver and CLI |
| `tests/test_rule_baseline.py` (28), `tests/test_evaluation_protocol.py` (25), `tests/test_experiment_analysis.py` (26), `tests/test_svg_plot.py` (13), `tests/test_run_experiments.py` (19) | new | AC tests |
| `tests/test_package_boundaries.py` | added 2 tests (no backend module imports `experiments`; `svg_plot` imports only the standard library); nothing weakened | AC-1 |
| `docs/EXPERIMENTS.md` | new: protocol, pre-registered hypotheses verbatim, schema, results, interpretation, caveats | AC-15, AC-16 |
| `docs/DECISIONS.md` | D-040..D-044 added as Proposed with rationale; no status changed | D-040..D-044 |
| `docs/RESEARCH_NOTES.md` | new section 11 and a limitation bullet in section 7 | AC-16 |
| `docs/MDP_DESIGN.md` | Q-10 note (status text still "Partly answered") | AC-16 |
| `docs/ROADMAP.md`, `README.md` | DEV-008 row and stage text; experiment commands | AC-16 |

Not changed: `backend/rl/**`, `backend/training/runner.py`, `backend/reward/**`, `backend/safety/**`,
`backend/simulation/patient.py`, `experiments/train_agent.py`, `experiments/reward_curves.py`,
`requirements.txt`, `pyproject.toml`, `learning/**`, `tests/review/**`, `CLAUDE.md`, `.claude/**`, `AGENTS.md`,
`.codex/**`, workflow status files. (`git status` also lists `backend/rl/__init__.py`, `backend/rl/spaces.py`
and `backend/simulation/patient.py` as modified: those modifications come from earlier tasks and were already
present in the initial git status.) No new dependency. Outputs of the default run are under `results/dev008/`
(git-ignored).

### Public API (summary)
- `backend.training`: `evaluate_policy(policy, profile, gate, config, *, master_seed, family, profile_index,
  replicate, sessions, session_index) -> tuple[EpisodeLog, ...]`; `run_policy_episode(policy, patient, gate,
  config, episode, *, space=None)`; `greedy_path(agent, config, gate, space)`; `seed_sequence`, `training_seed`,
  `session_generator`; `FixedPolicy`, `GreedyAgentPolicy(agent, space)`, `RuleBasedPolicy(RuleConfig)`.
- `backend.simulation.profiles.profile_at_session(profile, session_index)`.
- `experiments.run_experiments`: `python -m experiments.run_experiments [--quick] [--seed 2026] [--out-dir DIR]
  [--profiles ...] [--include-all-model] [--safety none|level-range] [--no-svg]`; `run_experiment(config, out_dir)`.

### Measured runtimes
- Quick mode: 1.3 s run time (1.9 s wall including interpreter start-up).
- **Full default run (seed 2026, `--out-dir results/dev008`), once: 252.9 s (4.2 min)**; per-run timers sum to
  training 141.4 s, checkpoint evaluation 69.9 s, final evaluation 29.3 s. Windows 11, Python 3.11 venv, one
  process. No reduction of the grid was needed (the pre-registered reduction order was not triggered).
- Two quick runs into different directories are byte-identical in every file except `timing.csv` (checked by
  `diff -rq` and by `tests/test_run_experiments.py`).

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 placement, boundaries | files above; `git diff` of `profiles.py` is only the added function; nothing else touched | `test_package_boundaries.py` (2 new tests plus all existing), `test_patient_profiles.py`, `test_simulator_numerics.py` (pinned digest) unchanged and passing | Met |
| AC-2 rule baseline | `baselines.py` | `test_rule_baseline.py` (scripted cases 0.95/0.9/0.8999/0.6/0.5999, fall-through, mask respected, ValueError, config validation, observable-field spy, no RNG use) | Met |
| AC-3 policy episode | `run_policy_episode` | `test_policy_episode_equals_run_episode_with_a_frozen_agent` (I-1, 3 profiles, 25 episodes each), `test_fixed_policy_stays_...`, `test_every_policy_executes_only_permitted_actions_on_all_profiles` (I-6, 6 profiles x 3 policies x 2 gates) | Met |
| AC-4 frozen evaluation | `GreedyAgentPolicy` (greedy_action only) | `test_evaluation_leaves_the_agent_and_its_generators_unchanged` (I-2, Q and Dyna-Q), spy agent whose `learn`, `select_action`, `decay_epsilon`, `plan` raise | Met |
| AC-5 checkpoints do not perturb training | `run_experiments.run_learner` | `test_chunked_training_with_checkpoint_evaluation_equals_one_call` (I-3: Q, counts, epsilon, 3 generator states, step records) | Met |
| AC-6 evaluation streams | `seed_sequence`, `session_generator`, `evaluate_policy` | `test_session_generator_is_a_pure_function_of_its_key` (independent re-derivation), `test_training_seed_...`, `test_first_set_is_paired_across_methods_for_the_same_session` (I-7 with a recording patient), I-9 tests for `profile_at_session`; the docs state pairing is exact for the first set only | Met |
| AC-7 untrained = fixed_start | `run_learner` checkpoint 0 | `test_untrained_agent_greedy_policy_is_keep_everywhere`, `test_untrained_checkpoint_equals_fixed_start` (CSV), sanity check in `summary.md` | Met (also in the default run: 600 rows) |
| AC-8 n = 0 and counters | agents unchanged | `test_dyna_q_with_zero_planning_equals_q_learning_in_every_file`, `test_counters_overrides_and_first_set_quit_pairing` | Met (default run: 120 + 1560 + 1440 rows identical) |
| AC-9 metrics | `analysis.py` | `test_experiment_analysis.py`: D reference values and monotonicity; hand oracle for completed, mid-session quit, first-set quit, quit set with m = 0; both reward columns vs `reward_for_step`; discounted formula; pooled accuracy and quality; empty values as None | Met |
| AC-10 statistics, verdicts | `bootstrap_ci`, `paired_verdict`, `h3_verdict`, `overall_verdict`, `hypothesis_rows` | `test_experiment_analysis.py`: determinism, degenerate cases, NaN/None dropped, all 9 H3 combinations, majority rule with the opposite-cell condition, constructed-input hypothesis tables | Met |
| AC-11 outputs and schema | `run_experiment`, `write_csv` | `test_run_experiments.py`: every file, headers equal constants, labels, row counts, ranges, `summary.md` banner and 9 caveats, `config.json` | Met |
| AC-12 SVG | `svg_plot.py` | `test_svg_plot.py` (parse, escaping of `&`/`<`, no nan/inf, empty and constant series, note); `test_every_svg_parses_and_carries_the_synthetic_note`; the default run wrote 32 charts (12 + 12 + 8) | Met |
| AC-13 determinism | key scheme, sorted rows | `test_two_quick_runs_are_byte_identical_except_timing`, `test_a_profile_gives_the_same_rows_alone_or_together` | Met |
| AC-14 CLI, runtime | `main` | `main([...])` exit code 0 in tests; default run once, 252.9 s, recorded here and in `docs/EXPERIMENTS.md` | Met |
| AC-15 pre-registration, honesty | presets equal the plan; `docs/EXPERIMENTS.md` section 6 copies PLAN section 4.8 verbatim | `test_default_preset_is_the_pre_registered_grid`, rule thresholds test; `git diff` shows only the added function in `profiles.py`; pinned digest test passes; negative and inconclusive verdicts are reported (section 9 of the docs) | Met |
| AC-16 docs | `docs/EXPERIMENTS.md`, RESEARCH_NOTES section 11, D-040..D-044 Proposed, MDP_DESIGN Q-10 note, ROADMAP, README | read-through; no status other than the new Proposed rows changed | Met |
| AC-17 suite | | full suite below; new tests take about 5 s | Met |

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q` (warnings are errors via `pyproject.toml`)
```
1543 passed in 26.72s
```
Baseline before this task: 1430. New: 113 (28 + 25 + 26 + 13 + 19 + 2). No existing test was changed, skipped
or weakened.

### Results of the default run (seed 2026; full tables in `docs/EXPERIMENTS.md`)
All synthetic and non-clinical. Overall verdicts under the pre-registered rules (6 profiles; majority = 4):

| Hypothesis | Verdict |
|------------|---------|
| H1 default reward | `dyna_q_n100` supported (positive: intermediate, fatigue_sensitive, gradually_improving, variable; none negative); `dyna_q_n5`, `dyna_q_n20` inconclusive |
| H1 challenge reward | all inconclusive (n = 100: 3 positive of 6) |
| H2 (default reward) | `dyna_q_n20` supported (easier in 4 profiles), `dyna_q_n100` supported (easier in 5 profiles); `q_learning`, `dyna_q_n5` inconclusive (easier only in `limited`); no "harder" cell |
| H2b | "harder": `q_learning` 1 cell, `dyna_q_n5` 0, `dyna_q_n20` 2, `dyna_q_n100` 3 (intermediate, advanced, gradually_improving) |
| H3 (vs rule) | mixed or inconclusive for all 4 methods under both rewards (8 of 8) |
| H3-fixed | mixed or inconclusive (8 of 8) |

Pooled over profiles and replicates (final evaluation; D = difficulty index; default-trained / challenge-trained
where they differ; discounted return under the training reward):

| method | completion | quit | accuracy | quality | D | disc. return default | disc. return challenge |
|---|---|---|---|---|---|---|---|
| fixed_start | 0.781 | 0.219 | 0.724 | 0.809 | 0.444 | 10.862 | 13.059 |
| fixed_easiest | 1.000 | 0.000 | 0.971 | 0.954 | 0.000 | 14.206 | 16.578 |
| fixed_hardest | 0.381 | 0.619 | 0.229 | 0.544 | 1.000 | 4.473 | 5.297 |
| rule_based | 0.795 | 0.204 | 0.593 | 0.773 | 0.432 | 10.033 | 11.747 |
| q_learning | 0.885 / 0.883 | 0.115 / 0.117 | 0.830 / 0.824 | 0.854 / 0.853 | 0.426 / 0.429 | 12.389 | 14.948 |
| dyna_q_n0 | identical to q_learning | | | | | 12.389 | 14.948 |
| dyna_q_n5 | 0.899 / 0.886 | 0.101 / 0.114 | 0.798 / 0.799 | 0.849 / 0.848 | 0.425 / 0.442 | 12.329 | 14.772 |
| dyna_q_n20 | 0.925 / 0.923 | 0.075 / 0.077 | 0.835 / 0.819 | 0.863 / 0.857 | 0.385 / 0.420 | 12.706 | 15.191 |
| dyna_q_n100 | 0.937 / 0.934 | 0.063 / 0.066 | 0.861 / 0.824 | 0.865 / 0.859 | 0.343 / 0.427 | 12.876 | 15.384 |

`fixed_easiest` has the highest return under both rewards: the measured easy-bias. Counts per learner run (mean
over 120 runs): about 1101 real steps, 1401 real sets, planning updates 0 / 5506 / 22019 / 110212 for n = 0 / 5 /
20 / 100 (always exactly `n * real_steps`), 158 to 162 (state, action) pairs updated, final epsilon 0.878.
Totals: 660,826 real steps and 16,528,585 planning updates over 600 learner runs.

Main reading (details and limits in `docs/EXPERIMENTS.md` section 9): H1 is not robust (supported only for
n = 100 under the default reward, where D falls and completion is at the ceiling; planning hurts `limited` and
helps `fatigue_sensitive`); Q-Learning's "no drift" is mostly the visit-count artefact named in advance;
planning makes policies much less reproducible across replicates; no method is overall better or worse than
the rule baseline.

### Significant decisions
- D-040 (frozen-policy evaluation protocol), D-041 (baselines), D-042 (metrics and statistics), D-043 (code
  placement), D-044 (gate with level bounds only), all recorded in `docs/DECISIONS.md` as **Proposed**. No
  existing status was changed.

### Deviations from the plan / unresolved issues
No change to hypotheses, metrics, thresholds, rule orders, grid sizes, simulator, reward or [SIM] values. The
default experiment was run exactly once, after all tests were written and passing. Minor implementation choices
within the plan's freedom, listed for the reviewer:
1. `eval_runs.csv` has two extra columns, `episodes_to_level` and `level_censored` (the plan listed only key
   columns), and `auc_disc_return` is also filled for `fixed_start` and `rule_based` (they have checkpoint curves);
   it is empty for `fixed_easiest` and `fixed_hardest`.
2. `run_policy_episode` has an extra keyword-only argument `space` (a cached `StateSpace`, a speed-up only; the
   result is unchanged and tested by the equivalence test).
3. `hypotheses.csv` additionally contains, per H3 cell, one combined row (`completion_rate+mean_difficulty_index`)
   carrying the H3 verdict, and `OVERALL` rows (profile = `OVERALL`). H2b has cell rows only (the plan defined no
   overall verdict for it).
4. Bootstrap generators follow the planned key `(3, method_idx, comparator_idx + 1 or 0, profile_idx, reward_idx,
   metric_idx)`; for H2b the comparator is the same method evaluated under the other reward, and the H3-fixed
   completion/D rows use the same key as H2 for the default reward (identical statistic, identical CI). The chart
   bands use extra keys `1000 + position` (return charts) and `2000 + position` (difficulty charts) in family 3.
5. `timing.csv` rows of the baselines use `reward_condition = both` (they are computed once for both conditions).
6. `session_metrics` takes a `TrainingConfig` (difficulty and initial state), the plan wrote `config` only.
7. Noted, not a deviation: one assertion of my own new test file was wrong when first written (it compared the
   easier action order with the reversed harder order; the correct statement is that the dimensions are
   reversed); it was corrected before any experiment ran.
Unresolved: nothing blocking. Open for the owner: all [SIM] values, the rule band, and the decisions D-040..D-044
remain Proposed. The statistical power is limited (10 replicates, no multiplicity correction).

### Reviewer prompt
```
Task ID: DEV-008 (experiments and evaluation, milestone 2)
Cycle: 1 (max 2 correction cycles)
What changed: frozen-policy evaluation (backend/training/evaluation.py), rule baseline
  (backend/training/baselines.py), profile_at_session (backend/simulation/profiles.py, only that function),
  experiments/analysis.py, experiments/run_experiments.py, experiments/svg_plot.py, five new test files, two new
  boundary tests, docs/EXPERIMENTS.md, RESEARCH_NOTES section 11, DECISIONS D-040..D-044 (Proposed), MDP_DESIGN
  Q-10 note, ROADMAP, README. One default run (seed 2026, 252.9 s) is in results/dev008/ (git-ignored).
Files to inspect: the files above; workflow/tasks/DEV-008/PLAN.md (pre-registration, section 4.3-4.9 and 7);
  results/dev008/{eval_runs,checkpoints,training_blocks,summary,hypotheses}.csv, summary.md, config.json.
Acceptance criteria to verify: AC-1..AC-17 (PLAN section 7). In particular:
  - frozen evaluation (no learn/select_action/decay/plan; agent and generator states unchanged);
  - chunked training with checkpoints equals one call; the key scheme re-derived independently;
  - set-1 pairing across methods and the honest "not pathwise after set 1" statement;
  - an independent oracle for one (method, profile, replicate) final evaluation: play the patient yourself with the
    documented keys (session k: SyntheticPatient(profile_at_session(profile, E), default_rng(SeedSequence(master,
    spawn_key=(1, profile_idx, replicate, k))))) and compare with eval_runs.csv;
  - sanity invariants in the CSVs (dyna_q_n0 = q_learning, checkpoint 0 = fixed_start, overrides 0,
    planning_updates = n * real_steps, equal first-set-quit rates);
  - recompute some summary.csv and hypotheses.csv rows (bootstrap key in docs/EXPERIMENTS.md section 3) and the
    overall verdicts with the majority rule (>= 4 of 6, none opposite);
  - pre-registration integrity: EXPERIMENTS.md section 6 equals PLAN section 4.8; thresholds 0.9/0.6; grid sizes;
    git diff of profiles.py shows only profile_at_session; the pinned simulator digest test passes; backend/rl,
    runner.py, reward, safety, patient.py untouched by this task;
  - honesty: every negative or inconclusive verdict in hypotheses.csv appears in the docs, the 9 caveats are present,
    nothing is presented as clinical, no invented reference; spot-check documented numbers against results/dev008
    (or rerun the default command, about 4-5 min, and compare byte-for-byte except timing.csv).
Risky areas / edge cases: duplicated loop in run_policy_episode (I-1 test guards drift from run_episode); the
  profile_at_session coupling to the capacity formula (I-9); first-set quits (return 0, no adapted sets) when
  comparing fixed_easiest/fixed_hardest; replicate-level verdicts with constant differences (CI degenerate);
  H3 "better" cells that rest on about one percentage point of completion (rule 0.992 vs 1.000); levels L for
  episodes-to-level are the mean of q_learning's final checkpoint, so about half of its own runs are censored by
  construction; the chart-only bootstrap keys; the H3-fixed / H2 shared key.
How to run tests: .venv/Scripts/python.exe -m pytest -q   (expect 1543 passed; baseline 1430);
  quick run: .venv/Scripts/python.exe -m experiments.run_experiments --quick --out-dir <tmp>;
  default run: .venv/Scripts/python.exe -m experiments.run_experiments --seed 2026 --out-dir <tmp>
Earlier findings addressed (if cycle > 1): none (first cycle)
```

## Cycle 2: 2026-12-05 (correction of review findings R-1 and R-2, both minor)

Everything here is SYNTHETIC, SIMULATION-ONLY and NON-CLINICAL. No number, verdict, hypothesis, metric, threshold, grid or
[SIM] value changed. `results/dev008/` was not touched or rerun.

### R-1 (over-generalised interpretation wording), fixed
| Item | File and place | Edit |
|------|----------------|------|
| (a) fixed_easiest highest return | `docs/RESEARCH_NOTES.md` §11 first finding; `docs/EXPERIMENTS.md` §8.2 and §9.2 | "pooled over profiles"; exception stated: challenge reward, `advanced`, fixed_hardest 16.769 and dyna_q_n100 16.720 exceed fixed_easiest 16.700 |
| (b) AUC rises, D falls, completion at ceiling | `docs/RESEARCH_NOTES.md` §11 H1 finding | exception `fatigue_sensitive` (AUC +2.288, completion 0.792) |
| (c) completion 0.987 to 1.000 "for every method" | `docs/EXPERIMENTS.md` §9.2 | "for every adaptive method and fixed_start"; fixed_hardest exception (0.070, 1.000, 0.214) |
| (d) modal-path share | `docs/EXPERIMENTS.md` §9.1 | "with n = 20 and 100 (0.1 to 0.3; with n = 5 the share is 0.2 to 0.7)" (RESEARCH_NOTES §11 already said n = 20 and 100) |
| (e) H2 attributed to the reward | `docs/EXPERIMENTS.md` §9.6; `docs/RESEARCH_NOTES.md` §11 | H2 supported only for the planning variants, which are also the least reproducible, so drift cannot be attributed to the reward alone; planning artefacts are a confound; H2b partly supports a reward contribution |

README.md, ROADMAP.md, DECISIONS.md, MDP_DESIGN.md, ADVISOR_QUESTIONS.md were grepped: none repeats these claims.

### R-2, fixed
- `experiments/run_experiments.py`: docstring runtime now "about 4-5 minutes, measured 252.9 s". `CAVEATS` replaced by
  `_CAVEATS_FIXED` (8 entries) plus `caveats(replicates)`, whose 9th caveat uses the run's replicate count; used in
  `summary.md`, `config.json` and the console. `--profiles` help text states the majority verdict is computed over the subset and
  is not the pre-registered analysis.
- `docs/EXPERIMENTS.md` §2: same note (majority is `len // 2 + 1` of the selected profiles, none opposite, not the
  pre-registered "4 of 6").
- Tests (`tests/test_run_experiments.py`): summary test now uses `caveats(QUICK.replicates)` and asserts "9. 2 replicates;";
  new `test_last_caveat_uses_the_actual_replicate_count`.

### Verification
- Quick run before edits vs after, into scratch dirs outside the project: all CSV files byte-identical (timing.csv excluded);
  no SVG differs; the only difference is `summary.md` caveat 9 ("10 replicates" became "2 replicates"), as expected.
  `config.json` caveat text changes the same way.
- `.venv/Scripts/python.exe -m pytest -q`: **1570 passed** (1569 + 1 new), no warnings.

### Reviewer prompt (Cycle 2 verification)
Check that the `git diff`/text edits listed above touch only the quoted sentences and no numbers (compare quoted values with
`results/dev008/*.csv`: 16.769, 16.720, 16.700, 2.288, 0.792, 0.070/1.000/0.214, modal-path 0.2 to 0.7 for n = 5);
that `caveats()` is the only code change in `run_experiments.py` apart from the docstring and help text; run a `--quick`
into a scratch dir and confirm CSVs are unchanged versus Cycle 1 behaviour; run `.venv/Scripts/python.exe -m pytest -q`
(expect 1570 passed).
