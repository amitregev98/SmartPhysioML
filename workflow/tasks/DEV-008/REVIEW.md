# DEV-008: Review

Author: Reviewer

Everything reviewed here is SYNTHETIC, SIMULATION-ONLY and NON-CLINICAL.

## Cycle 1: 2026-12-05

### Scope reviewed
- Task records: `TASK.md` (approvals log: Gate A delegated, E-1..E-7, RD-1), `PLAN.md` (pre-registration),
  `IMPLEMENTATION.md` (Cycle 1).
- New code: `backend/training/evaluation.py`, `backend/training/baselines.py`, `backend/training/__init__.py`,
  `experiments/analysis.py`, `experiments/svg_plot.py`, `experiments/run_experiments.py`; `git diff
  backend/simulation/profiles.py` (only `profile_at_session` added, 18 lines).
- Developer tests: `tests/test_rule_baseline.py`, `tests/test_evaluation_protocol.py`,
  `tests/test_experiment_analysis.py`, `tests/test_svg_plot.py`, `tests/test_run_experiments.py`, the two new
  rules in `tests/test_package_boundaries.py` (FORBIDDEN_IMPORTS rows are supersets of HEAD; nothing weakened).
- Docs: `docs/EXPERIMENTS.md`, `docs/DECISIONS.md` (D-040..D-044), `docs/RESEARCH_NOTES.md` §11,
  `docs/MDP_DESIGN.md` Q-10, `docs/ROADMAP.md`, `README.md`.
- Full-run outputs (git-ignored): `results/dev008/*.csv`, `summary.md`, `config.json`, 32 SVGs.
- Untouched-by-this-task check (file modification times, since `backend/training/` and `backend/reward/` are
  untracked): `backend/rl/*` (latest 09:41), `backend/reward/*` (09:22), `backend/safety/*` (2026-12-04),
  `backend/simulation/patient.py` (08:50), `backend/training/runner.py` (09:40), `experiments/train_agent.py`
  (09:59), `experiments/reward_curves.py` (08:55), `requirements.txt` / `pyproject.toml` (2026-12-04) all predate
  `PLAN.md` (10:13). The `git status` modifications of `backend/rl/__init__.py`, `spaces.py`, `patient.py` come
  from DEV-005..DEV-007.
- Pre-registration timeline: PLAN.md 10:13 -> code 10:15-10:22 -> tests 10:24-10:27 -> results 10:32:10; no code,
  test or plan file was modified after the results were written.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 placement, boundaries | PASS | Files as in PLAN §4.11; `profiles.py` diff = `profile_at_session` only; mtimes above; `test_architecture_boundaries` (review): no backend module imports `experiments`, `backend/rl` imports no training/simulation/safety, `svg_plot.py` imports only `math`, `collections.abc`, `dataclasses`, `pathlib`, `xml.sax.saxutils`; no matplotlib/pandas/scipy; requirements.txt / pyproject.toml unchanged |
| AC-2 rule baseline | PASS | `baselines.py:114-123` matches PLAN §4.5 (>= a_up harder, < a_down easier, first mask-allowed action, else KEEP); Developer boundary cases 0.9/0.8999/0.6/0.5999 in `test_threshold_boundaries`; my independent `my_rule` reproduces every rule_based row of the quick run and 6 rows of the full run (100 sessions each, n = 300) exactly |
| AC-3 policy episode | PASS | `run_policy_episode` (evaluation.py:104-177) mirrors `run_episode` (same mask, `gate.review`, `make_transition`, `reward_outcome_of`, `reward_for_step`); my own loop (no `run_policy_episode`) reproduces eval_runs rows; Developer I-1 / I-6 tests |
| AC-4 frozen evaluation | PASS | `GreedyAgentPolicy.propose` calls only `greedy_action` (evaluation.py:101); `test_evaluation_is_frozen_spy_agent_and_generator_states` (review): `learn`, `select_action`, `decay_epsilon`, `plan`, `plan_pair`, `update` replaced by raising spies; Q, counts, epsilon, decay_count, counters, observed pairs, exploration and planning generator states unchanged after 30 sessions |
| AC-5 checkpoints do not perturb training | PASS | My oracle trains in ONE `run_training` call and reproduces the experiment's chunked runs: real_steps, planning_updates, final_epsilon, greedy path and all final metrics, quick run (8 learner configs) and full run (18 learner runs at E = 300, 100 sessions) |
| AC-6 evaluation streams, R-2 | PASS | `test_key_scheme_is_the_documented_seed_sequence` re-derives `SeedSequence(2026, spawn_key=(family, ...))`; training_seed column matches; set 1 identical by construction (fresh patient per keyed session, policy acts only after set 1); first_set_quit_rate equal across all (2,1,1) methods in 840 full-run rows; `profile_at_session` checked against `(A0 + g n) exp(sigma_day delta)` with an equally seeded draw; EXPERIMENTS.md §3 states "exact for the first set only, not pathwise afterwards" |
| AC-7 untrained = fixed_start | PASS | 600 full-run learner checkpoint-0 rows equal fixed_start checkpoint 0 in all 9 metric columns, greedy path `2.1.1>...>2.1.1` (my scratch check); quick-run review test |
| AC-8 n = 0 and counters | PASS | dyna_q_n0 = q_learning in 120 / 1560 / 1440 full-run rows (every column except identity); planning_updates = n x real_steps in every Dyna-Q row; real_steps = checkpoint-300 real_steps_cum |
| AC-9 metrics | PASS | My own metric code (pooled accuracy/quality, rep completion, D with my own formula, discounted return gamma^(t-1), first-set quit = return 0) matches eval_runs and checkpoints rows to 1e-9; D(0,2,0) = 0, D(4,0,3) = 1, D(2,1,1) = 4/9 |
| AC-10 statistics, verdicts | PASS | `tests/review/dev008_recompute_results.py` recomputes from eval_runs.csv with my own bootstrap and key derivation: **summary.csv 3888 of 3888 rows, hypotheses.csv 398 of 398 rows, 0 mismatches** (n, mean, std ddof 1, CI to 1e-12, every cell verdict, H3 combined verdicts, all OVERALL majority verdicts); majority rule 4-of-6 with "none opposite" (`analysis.py:377-394`) |
| AC-11 outputs and schema | PASS | Row counts: eval_runs 1080 = 9 x 6 x 2 x 10, checkpoints 10920 = 7 x 120 x 13, training_blocks 7200 = 5 x 120 x 12, summary 3888 = 9 x 6 x 2 x 36; every row labelled; config.json parses; summary.md has the 9 caveats; Developer header tests |
| AC-12 SVG | PASS | All 32 full-run SVGs and all 16 quick-run SVGs parse with ElementTree, SVG namespace root, synthetic note present, no `nan`/`inf` token; text goes only into element content via `escape` |
| AC-13 determinism | PASS | Orchestrator's two byte-identical quick runs; my quick CLI run with `--profiles limited` gives limited rows identical to the two-profile run (36 rows); Developer tests |
| AC-14 CLI, runtime | PASS | `python -m experiments.run_experiments --quick --out-dir <scratch>` exit 0 (twice); default run 252.9 s recorded in IMPLEMENTATION.md and EXPERIMENTS.md §2; no reduction triggered |
| AC-15 pre-registration, honesty | PASS | EXPERIMENTS.md §6 contains PLAN §4.8 **byte-identical** (4087 characters; `test_experiments_doc_reproduces_plan_section_4_8_verbatim`); default preset (6, 10, 300, 25, 20, 100, 2000, seed 2026, gate none, ALL model off) and rule 0.9 / 0.6 as pre-registered; timeline above; all negative / inconclusive verdicts are in EXPERIMENTS.md §8.6 (180 cell entries and 2 x 8 combined-verdict rows checked against hypotheses.csv, 0 mismatches) |
| AC-16 docs | PASS (minor wording, R-1) | EXPERIMENTS.md numbers checked against the CSVs: §8.2 pooled table, §8.3, §8.4 counts and totals (660,826 / 16,528,585), all 108 rows of §8.5, §8.6, §8.7, training-phase quit rates, modal-path shares and stability (0.152 vs 0.054) all match; D-040..D-044 Proposed, no status changed (no removed line in the DECISIONS diff); MDP_DESIGN Q-10 still "Partly answered"; ROADMAP, README updated; everything labelled synthetic; no new reference or clinical value |
| AC-17 suite | PASS | 1569 passed (1543 + 26 review tests), warnings as errors; Developer's new tests about 5 s, mine about 2 s |

### Independent tests
File `tests/review/test_dev008_independent.py` (26 tests, about 2 s) and the tool
`tests/review/dev008_recompute_results.py` (not collected by pytest; also run on `results/dev008`).

| Test | Purpose | Result |
|------|---------|--------|
| `test_key_scheme_is_the_documented_seed_sequence` | own SeedSequence derivation; every key component changes the stream | PASS |
| `test_eval_runs_training_seed_column_matches_the_key_scheme` | training_seed column | PASS |
| `test_baseline_final_evaluation_matches_my_own_loop` (4) | own patient loop + own rule (PLAN 4.5) vs eval_runs, both rewards | PASS |
| `test_fixed_reference_states_match_my_own_loop` | fixed_easiest / fixed_hardest, D endpoints | PASS |
| `test_learner_final_evaluation_matches_my_retrained_greedy_policy` (4) | one-shot retraining (q_learning, n20, n100, both rewards), own greedy (lowest index), counters, greedy path | PASS |
| `test_checkpoint_rows_use_family_2_and_the_patient_session_index` | checkpoint key family 2 and n = c | PASS |
| `test_auc_is_the_mean_of_the_training_reward_curve_without_checkpoint_0` | AUC definition | PASS |
| `test_evaluation_is_frozen_spy_agent_and_generator_states` | AC-4 / I-2 with raising spies | PASS |
| `test_greedy_policy_never_reads_the_observation` | Model A greedy policy is state-only (no latent or observation use) | PASS |
| `test_profile_at_session_reproduces_the_capacity_formula` (4) | E-1 against the capacity formula; g = 0 unchanged; bad indices | PASS |
| `test_quick_run_sanity_invariants` | n0 = QL, checkpoint 0 = fixed_start, overrides 0, planning count, first-set pairing | PASS |
| `test_summary_and_hypotheses_recomputed_independently` | all summary / hypotheses rows of the quick run | PASS |
| `test_majority_rule_on_six_profiles_needs_four_and_no_opposite` | overall rule | PASS |
| `test_experiments_doc_reproduces_plan_section_4_8_verbatim` | pre-registration text | PASS |
| `test_presets_and_rule_are_the_pre_registered_values` | grid and thresholds | PASS |
| `test_architecture_boundaries` | import boundaries, no plotting dependency | PASS |
| `test_every_quick_svg_parses_and_is_labelled` | chart count 16, well-formed, no nan/inf | PASS |

Additional scratch verification on the full default run (no file written): my oracle reproduced 24 full-run
cells exactly (rule_based and q_learning / dyna_q_n5 default / dyna_q_n100 challenge, profiles limited,
fatigue_sensitive, gradually_improving, replicates 3 and 7; 100 sessions at n = 300); AUC = mean of the
training-reward checkpoint curve (c > 0) in all 840 curve rows; stability = mean policy change over c > 150.
`dev008_recompute_results.py results/dev008`: `summary.csv: 3888 rows recomputed, 0 mismatches`,
`hypotheses.csv: 398 of 398 rows recomputed, 0 mismatches`.

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
```
1569 passed in 26.87s
```
(Before adding my tests: `1543 passed in 24.89s`.)

### Developer's listed deviations (IMPLEMENTATION.md, 7 numbered items)
| # | Deviation | Judgement |
|---|-----------|-----------|
| 1 | extra columns `episodes_to_level`, `level_censored`; AUC also for fixed_start / rule_based | Acceptable: the plan requires episodes-to-level reporting; the columns are documented; AUC for the two curve baselines is descriptive only and not used in a verdict |
| 2 | keyword-only `space` argument of `run_policy_episode` | Acceptable: speed-up only; results identical (my oracle) |
| 3 | combined H3 rows and `OVERALL` rows in hypotheses.csv; no overall for H2b | Acceptable: the plan defines the combined and overall verdicts and no H2b overall; documented in §7 |
| 4 | bootstrap keys for H2b, chart bands (1000 + / 2000 + position), shared H2 / H3-fixed key | Acceptable: within the documented key family, no collision with summary or hypothesis keys (metric index < 36), fully reproduced by my recomputation |
| 5 | timing rows of baselines with `reward_condition = both` | Acceptable: timing.csv is non-deterministic and outside the analysis |
| 6 | `session_metrics` takes a `TrainingConfig` | Acceptable: interface detail |
| 7 | one assertion of the Developer's own test corrected before any run | Acceptable: transparent, before the run (mtimes confirm the run came after all tests) |

No unlisted functional deviation found. Hypotheses, verdict rules, grid, thresholds, rule orders, metric
definitions, simulator and reward values are as pre-registered.

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `docs/RESEARCH_NOTES.md` §11; `docs/EXPERIMENTS.md` §9 items 1, 2, 6 | Interpretation wording slightly over-generalises numbers that are themselves correct: (a) RESEARCH_NOTES §11 "fixed_easiest has the highest discounted return under both rewards, above every learner" holds pooled over profiles, not per profile: under the challenge reward in `advanced`, fixed_hardest 16.769 and dyna_q_n100 16.720 exceed fixed_easiest 16.700; (b) RESEARCH_NOTES §11 "Where the default-reward AUC rises, D falls and completion is at the ceiling" is false for `fatigue_sensitive` (AUC +2.288 positive, completion 0.792); (c) EXPERIMENTS §9.2 "completion ... 0.987 to 1.000 for every method" is false for fixed_hardest (0.070, 1.000, 0.214); (d) EXPERIMENTS §9.1 "policies learned with planning are much less reproducible (modal-path share 0.1 to 0.3)" holds for n = 20 and 100 only (n = 5: 0.2 to 0.7); (e) §9.6 attributes the supported H2 to the reward; H2 is supported only for the planning variants, whose policies are also the unstable ones, so planning-model artefacts are a confound (H2b partly supports a reward contribution). None changes a verdict or a reported number | open (non-blocking) |
| R-2 | minor | `experiments/run_experiments.py:5` and `CAVEATS[8]`; `--profiles` | Module docstring says the default run takes "about 5-10 minutes" (pre-registered 4-5, measured 4.2). Caveat 9 is hard-coded as "10 replicates", so the quick or any non-default summary.md misstates the replicate count; with `--profiles` the majority becomes `len // 2 + 1` of the subset, not the pre-registered "4 of 6" (non-pre-registered usage, undocumented). Does not affect the default run or its results | open (non-blocking) |

No blocker or major finding. No security or privacy issue: no patient data, all outputs under a git-ignored
`--out-dir`, CSV written with the `csv` module, SVG text escaped.

### Verdict
`APPROVED`

All 17 acceptance criteria pass, and no blocking finding remains. R-1 and R-2 are optional wording fixes. If
a correction cycle is run anyway, these are the minimal edits:

### Optional corrections (non-blocking)
1. R-1: in `docs/RESEARCH_NOTES.md` §11, add "pooled over profiles" to the fixed_easiest sentence and say that
   `fatigue_sensitive` is the exception to "completion is at the ceiling". In `docs/EXPERIMENTS.md` §9.2 change
   "for every method" to "for every adaptive method and fixed_start". In §9.1 say "with n = 20 and 100". In
   §9.6 add one sentence that H2 support comes only from the planning variants, so the drift cannot be
   attributed to the reward alone. Do not change any number or verdict.
2. R-2: change the docstring runtime to "about 4-5 minutes (measured 252.9 s)"; build caveat 9 from
   `config.replicates`, or label it as describing the default preset; note in `docs/EXPERIMENTS.md` §2 that
   verdict majorities under `--profiles` are computed over the selected profiles and are not pre-registered.
   Expected result: the default-run outputs stay byte-identical except the summary.md caveat text, if that
   text changes.

## Cycle 2: 2026-12-05 (verification of the R-1 / R-2 corrections)

### Checks
| Check | Result | Evidence |
|-------|--------|----------|
| R-1(a) fixed_easiest "pooled over profiles", exception | RESOLVED | EXPERIMENTS §8.2 lines 330-332, RESEARCH_NOTES §11. summary.csv, advanced / challenge, `disc_return_challenge_mean`: fixed_easiest 16.6995 (16.700), fixed_hardest 16.7694 (16.769), dyna_q_n100 16.7202 (16.720) |
| R-1(b) fatigue_sensitive exception | RESOLVED | hypotheses.csv H1 / default / fatigue_sensitive / dyna_q_n100 `auc_disc_return` mean_diff +2.2875 (2.288); summary.csv completion 0.792 |
| R-1(c) "every adaptive method and fixed_start", fixed_hardest 0.070 / 1.000 / 0.214 | RESOLVED | summary.csv fixed_hardest completion (default): intermediate 0.070, gradually_improving 1.000, variable 0.214 (advanced 1.000), which are exactly the three profiles named in the sentence |
| R-1(d) modal-path share | RESOLVED, number checked | eval_runs.csv greedy_path, share of the modal path per profile: n = 20 and 100 0.1 to 0.3 (both rewards, as before); n = 5 0.2 to 0.7 over both rewards (default 0.3-0.7, challenge 0.2-0.6). The "0.2 to 0.7" is correct as a range over both rewards |
| R-1(e) H2 not attributed to reward alone | RESOLVED | EXPERIMENTS §9.6 and RESEARCH_NOTES §11 now state planning-only support, confound and H2b partial support. No number added |
| R-2 docstring, caveats(replicates), help, docs | RESOLVED | `run_experiments.py:102-122` `_CAVEATS_FIXED` (8) + `caveats(replicates)`; used at lines 757 (summary.md), 884 (config.json), 989 (console); quick summary.md line 242 reads "9. 2 replicates; ..."; `--profiles` help (line 967) and EXPERIMENTS §2 line 30 state subset majority is not pre-registered. New `test_last_caveat_uses_the_actual_replicate_count` asserts 10 vs 2, and that the first 8 are identical: meaningful |
| No CSV or number changed | PASS | The code change is confined to the caveat text, docstring and help (reading of `run_experiments.py`). My scratch `--quick` run (exit 0) and `--quick --profiles limited` (exit 0) work; `dev008_recompute_results.py` on the quick output recomputes with 0 mismatches. results/dev008 untouched (not rerun). All quoted numbers match the CSVs; no verdict text changed |
| Pre-registered §6 byte-identical to PLAN §4.8 | PASS | `test_experiments_doc_reproduces_plan_section_4_8_verbatim` passes |
| Scope | PASS | `git status` shows no new modified tracked file beyond those of earlier tasks; the DEV-008 files are untracked as before. The listed files plus IMPLEMENTATION.md only |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
```
1570 passed in 33.79s
```

### Findings
R-1: resolved. R-2: resolved. No new finding. (Observation only: a per-reward breakdown of the n = 5 modal-path range is 0.3-0.7 default and 0.2-0.6 challenge; the doc's pooled range is correct.)

### Verdict
`APPROVED`
