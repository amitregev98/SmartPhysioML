# Experiments (DEV-008)

**SYNTHETIC, SIMULATION-ONLY, NON-CLINICAL.** Every number in this document comes from a
simulator whose parameters are engineering assumptions (`RESEARCH_NOTES.md` §6). No number is a
clinical result, and **high reward is not evidence of rehabilitation benefit**. Conclusions hold for
this simulator only (Spec official §4.8 II). This is a research prototype, not a medical device.

Decisions D-040 to D-044 (`DECISIONS.md`) are **Proposed**. The experiment rests on D-020 to D-039,
which are also Proposed (the experimental simulation baseline); only D-016 to D-019 are Approved.

## 1. What was compared

Fixed difficulty, a simple rule-based adaptation baseline, Q-Learning and Dyna-Q (planning steps 0, 5,
20, 100) on the six synthetic patient profiles, with 10 independent training replicates per cell and
two reward conditions side by side (the default reward and the same reward plus the experimental
optimal-challenge term). Training and evaluation are separate: a learner is trained, its greedy policy
is **frozen**, and the frozen policy is evaluated on fresh synthetic patients.

## 2. Commands and runtime

```
.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir results/quick
.venv\Scripts\python.exe -m experiments.run_experiments --seed 2026 --out-dir results/dev008
```

Options: `--profiles <names>` (subset), `--include-all-model` (also Dyna-Q with the ALL_OUTCOMES model,
adds about 100 s), `--safety none|level-range` (default `none`; `level-range` is a non-pre-registered
sensitivity option), `--no-svg`. Outputs go under `--out-dir` (default `results/dev008`, git-ignored).
With `--profiles`, the overall majority verdict is computed over the selected subset (`len // 2 + 1` of the
selected profiles with none opposite), not the pre-registered "4 of 6"; such a run is not the pre-registered
analysis. The caveat on the replicate count in `summary.md` uses the replicate count of the run.

Measured runtime (Windows 11, Python 3.11 venv, one process, CPU model not recorded):

| Run | Wall-clock |
|-----|-----------|
| quick (2 profiles, 2 replicates, 20 episodes) | 1.3 s (about 1.9 s with interpreter start-up) |
| **default (seed 2026), run once** | **252.9 s (4.2 min)**; per-run timers: training 141.4 s, checkpoint evaluation 69.9 s, final evaluation 29.3 s, the rest is statistics, CSV and 32 SVG files |

The pre-registered estimate was 4-5 minutes; no reduction of the grid was needed (the reduction order
c_int 25 to 50, then K_c 20 to 10 was never triggered). `timing.csv` is the only non-deterministic
output; every other file is byte-identical between two runs with the same seed (tested).

## 3. Protocol (pre-registered, PLAN.md 2026-12-05)

**Fixed configuration** (all [SIM], taken unchanged from DEV-006/DEV-007, not tuned): difficulty
`simulation_example_config()` (60 states, 7 actions), N = 5 sets per session, start state (2,1,1),
`spec_example_config()` (alpha 0.1, gamma 0.9, eps0 0.9, decay factor 0.9999 per successful session,
Q0 = 0), `MaskMode.PERMITTED`, safety gate with level bounds only (D-044).

| Symbol | Meaning | Default | Quick |
|--------|---------|---------|-------|
| profiles | profiles | all 6 | `intermediate`, `limited` |
| K_rep | replicates (training seeds) per cell | 10 | 2 |
| E | training episodes (sessions) per run | 300 | 20 |
| c_int | checkpoint interval (episodes) | 25 | 10 |
| K_c | checkpoint evaluation sessions | 20 | 3 |
| K_e | final evaluation sessions | 100 | 5 |
| B | bootstrap resamples | 2000 | 200 |
| master seed | `--seed` | 2026 | 2026 |

**Seeding** (one key scheme; `profile_index` is the index in `PROFILE_NAMES`, so a profile's results
do not depend on which other profiles run):

    family TRAIN = 0, EVAL = 1, CHECKPOINT = 2, BOOTSTRAP = 3
    seed_sequence(master, family, *keys) = SeedSequence(master, spawn_key=(family, *keys))
    training_seed(p, i) = generate_state(1)[0] of key (0, p, i)
    training streams    = make_streams(training_seed(p, i))        (D-038 scheme, unchanged)
    eval session k      = default_rng(key (1, p, i, k))            final evaluation
    checkpoint session  = default_rng(key (2, p, i, k))            the same sessions at every checkpoint
    bootstrap cell      = default_rng(key (3, method_idx, comparator_idx + 1 or 0, profile_idx, reward_idx, metric_idx))

Every method and both reward conditions of a replicate start from the same patient and exploration
streams, and are evaluated on the same patient-days.

**Evaluation patient.** Each evaluation session is a FRESH `SyntheticPatient` with its OWN generator
that plays exactly one session. For every method the session capacity and the random numbers of set 1
are therefore identical (pairing of the first set). **Honest limit (DEV-004 review R-2): after the
actions of two methods differ, the number of repetitions per set differs and the same random numbers
are consumed by different repetitions, so pairing inside a session is exact for the first set only,
not pathwise afterwards.** Training trajectories of different methods are paired only until their
actions differ.

**Patient session index.** The `gradually_improving` patient improves with sessions. A checkpoint after
c training episodes evaluates the patient as it would be in its next session, n = c; the final evaluation
uses n = E (`profile_at_session`, exact by the capacity formula of `RESEARCH_NOTES.md` §6.1). For the five
other profiles the profile is unchanged. At n = 300 the `gradually_improving` capacity is 70 + 1500 = 1570
(abstract) deg, far above every demand: the unbounded linear improvement is a simulator limitation
(`RESEARCH_NOTES.md` §6.5), not a finding.

**Frozen evaluation.** Evaluation calls only `greedy_action` / `greedy_policy` of the agent (deterministic,
lowest index wins ties, no generator touched): no `learn`, no `select_action`, no `decay_epsilon`, no
`plan`. Tests prove the agent, its model and its generators are unchanged by evaluation, and that chunked
training with checkpoint evaluations equals one uninterrupted training run.

**Training in chunks.** `run_training` is called with `c_int` episodes on the same agent and patient;
this is equivalent to one long call (tested).

## 4. Methods (pre-registered)

| Name | Kind | Initial state | Details |
|------|------|---------------|---------|
| `fixed_start` | fixed | (2,1,1) = 90 deg, 10 deg, 5 reps | always KEEP |
| `fixed_easiest` | fixed (reference) | (0,2,0) = 30 deg, 15 deg, 3 reps | always KEEP |
| `fixed_hardest` | fixed (reference) | (4,0,3) = 150 deg, 5 deg, 10 reps | always KEEP |
| `rule_based` | rule [PROP] | (2,1,1) | see below |
| `q_learning` | RL | (2,1,1) | `QLearningAgent(spec_example_config())` |
| `dyna_q_n0`, `dyna_q_n5`, `dyna_q_n20`, `dyna_q_n100` | RL | (2,1,1) | `DynaQAgent`, last-observation model, n planning steps |
| `dyna_q_all_n100` | RL, opt-in | (2,1,1) | ALL_OUTCOMES model, n = 100; only with `--include-all-model` (not in the default run) |

n = 100 is the specification Fig. 4 / Tsiakas setting (experimental, not an optimum); 5 and 20 are
experimental intermediate values. `dyna_q_n0` equals `q_learning` exactly (a built-in correctness check).
`fixed_easiest` and `fixed_hardest` are the two ends of the difficulty index, reference points only.

**Rule-based baseline [PROP], thresholds [SIM].** Observation only, deterministic, no memory, no randomness.
A decision only exists after a COMPLETED set, so the rule works on the accuracy A of the last set:

    if A >= 0.9:  try the HARDER order:  INCREASE_ANGLE, INCREASE_REPS, DECREASE_ZONE
    elif A < 0.6: try the EASIER order:  INCREASE_ZONE, DECREASE_REPS, DECREASE_ANGLE
    else:         KEEP
    "try" = the first action of the order allowed by the selection mask, else KEEP

The thresholds 0.9 and 0.6 reuse the existing [SIM] placeholder band of the challenge reward term, so
**the rule targets the same accuracy band as the challenge term**. They are not a clinical success target,
not approved, and were fixed before any run. Every proposal of every method goes through the safety gate.

## 5. Metrics (pre-registered)

**Difficulty index D** [PROP] (descriptive, equal weights, no clinical meaning): per dimension
`h = level/(n-1)` if a higher level is harder (angle, repetitions), `h = (n-1-level)/(n-1)` if a higher level
is easier (zone); `D = (h_angle + h_zone + h_reps)/3` in [0, 1]. D(0,2,0) = 0, D(4,0,3) = 1,
D(2,1,1) = 4/9.

**Session metrics.** "Adapted sets" are sets 2..J, the sets whose difficulty a policy chose (set 1 is the
start state for every method and is not stored by the runner). Completion, quit, first-set quit; pooled
(repetition-weighted) accuracy and quality; repetition completion; D and the physical settings (degrees,
repetitions) of the adapted sets; adjustments (executed actions that are not KEEP), harder, easier, net
direction, overrides; `return` and `disc_return` = sum of `gamma^(t-1) r_t` with gamma = 0.9 for both reward
conditions, each reward recomputed with `reward_for_step`. A first-set quit has return 0 (the runner applies
no reward without a decision; identical across methods starting at (2,1,1), but note that this makes the
returns of `fixed_easiest` and `fixed_hardest` incomparable with the others when first-set quits occur).

**Reward-independent primary measures:** completion (and quit), accuracy, quality, D, repetition completion.
Reward columns are secondary.

**Learning and stability (RL runs).** Checkpoint curve M_c = mean discounted return under the TRAINING reward;
AUC = mean of M_c over c = 25, 50, ..., 300 (checkpoint 0 excluded). `policy_change_fraction(c)` = share of the
60 states whose greedy action differs from the previous checkpoint (masks at completed_sets = 1);
`stability_policy_change` = mean over checkpoints with c > E/2. `greedy_path` = the 5 states of the difficulty-only
greedy path from the start state. Counters: real steps (learn calls), real sets played, planning updates,
pairs updated, final epsilon. Compute cost: wall-clock in `timing.csv` only; planning updates are the
deterministic proxy.

**Statistics.** The unit of analysis is the replicate. Per (method, profile, reward, metric): n, mean, std
(ddof 1), and a 95% percentile bootstrap CI of the mean (2000 resamples). Paired differences are taken per
replicate (same training seed, same evaluation sessions). Verdict of one paired difference: `positive` if
ci_low > 0, `negative` if ci_high < 0, otherwise `inconclusive` (an all-zero difference is inconclusive).
Percentile CIs with 10 replicates are approximate; there is no multiple-comparison correction; verdicts are
descriptive.

## 6. Pre-registered hypotheses (written before the run, PLAN.md 2026-12-05)

The text below is copied verbatim from PLAN.md section 4.8 and was not changed after any result was seen.

### 4.8 Hypotheses and analysis (pre-registered, before any run)
Cells: 6 profiles × 2 reward conditions. "Majority" = at least 4 of the 6 profiles.

**H1 (sample efficiency).** Dyna-Q with planning learns a better greedy policy from the same number of
real episodes than Q-Learning.
- Statistic: per replicate, AUC(dyna_q_nX) − AUC(q_learning), X ∈ {5, 20, 100}, under the training
  reward (§4.6). Verdict per (X, profile, reward): positive = supported, negative = contradicted.
- Overall per (X, reward): supported if a majority of profiles is positive and none negative;
  contradicted if a majority is negative and none positive; otherwise inconclusive.
- Secondary (descriptive): episodes-to-level. L(p, w) = mean over replicates of q_learning's M_E. For a
  run, the first checkpoint c with M_c >= L; censored (reported as "> E") if never. Report the median and
  the censored count per method.
- Note in advance: RESEARCH_NOTES §10.3-10.4 predicts that Dyna-Q's learned model has no horizon
  (fixed point ≈ r̄/(1−γ)), so planning may HURT; a negative H1 is a legitimate result.

**H2 (easy drift under the default reward).** Learned greedy policies move toward easier settings
than the start state.
- Statistic: per replicate, D_final_eval(method) − D_final_eval(fixed_start) (mean_difficulty_index of
  the final evaluation; fixed_start is 4/9 by construction), for every RL method except `dyna_q_n0`
  (identical to q_learning). Verdict per cell: negative = easier (supports H2), positive = harder
  (contradicts), else inconclusive.
- Overall for the default reward, per method: supported if a majority of profiles is "easier" and none
  "harder"; contradicted if a majority "harder" and none "easier"; else inconclusive.
- H2b (descriptive): per replicate, D(method trained with challenge) − D(same method, default); reported
  per cell with the same verdict mapping. Prediction from §8.4: positive mainly for intermediate and
  advanced.
- Risk named in advance: with Q0 = 0, mostly positive rewards and epsilon ≈ 0.9, the visit-count bias
  (`RESEARCH_NOTES.md` §9.4) favours KEEP at the start state, so "no drift" can be an artefact of
  little learning, not evidence against the reward bias. Report net_direction and greedy paths to
  distinguish them.

**H3 (RL versus the rule baseline on reward-independent measures).**
- Statistics: per replicate, ΔC = completion_rate(RL) − completion_rate(rule_based) and ΔD =
  mean_difficulty_index(RL) − mean_difficulty_index(rule_based), final evaluation, for every RL method
  except `dyna_q_n0`, per profile and reward condition.
- Verdict per cell [PROP analysis convention, not a clinical judgement]: "significantly better" on a
  metric = CI entirely > 0, "significantly worse" = CI entirely < 0. RL **better** if at least one of
  {C, D} is significantly better and neither is significantly worse; **worse** if at least one is
  significantly worse and neither significantly better; **trade-off** if one is better and the other
  worse; otherwise **inconclusive**.
- Rationale: completion stands for tolerability (no quit), D for challenge; the pair exposes the
  trade-off the easy-biased reward hides. Accuracy and quality are reported but excluded from the
  verdict, because on this simulator they mechanically fall as difficulty rises (P-1, P-2) and would
  double-count the easy direction. Neither metric is a measure of rehabilitation benefit.
- Overall per (method, reward): "RL better" if a majority of profiles is better and none worse; "RL
  worse" if a majority worse and none better; otherwise "mixed or inconclusive".
- Secondary: the same comparison against `fixed_start` (labelled H3-fixed).
- Prediction stated in advance (not a hypothesis test): the Model A greedy policy is open-loop within a
  session, the rule is closed-loop, so RL is not expected to beat the rule.

**Sanity checks (not hypotheses; they are ACs):** dyna_q_n0 = q_learning; checkpoint 0 of every RL
method = fixed_start at checkpoint 0; first_set_quit_rate equal for all methods that start at (2,1,1);
overrides = 0 under PERMITTED.

## 7. Output files and schema

All files are written under `--out-dir`. Every CSV is UTF-8 with `\n` line endings, written with the
`csv` module; the first column `label` is always `SYNTHETIC_NON_CLINICAL`; floats are `repr(float(x))`;
undefined values are empty cells; rows are sorted by (method order, profile order, reward order, replicate,
checkpoint or block). The column lists are constants in `experiments/analysis.py` and a test checks the
headers against them.

Method order: `fixed_start, fixed_easiest, fixed_hardest, rule_based, q_learning, dyna_q_n0, dyna_q_n5,
dyna_q_n20, dyna_q_n100, dyna_q_all_n100`. Profile order: `limited, intermediate, advanced,
fatigue_sensitive, gradually_improving, variable`. Reward order: `default, challenge`.

### eval_runs.csv (one row per method, profile, reward condition, replicate; the final evaluation)

| Column | Meaning |
|--------|---------|
| `label` | `SYNTHETIC_NON_CLINICAL` |
| `method`, `method_kind` | method name; `fixed`, `rule` or `rl` |
| `planning_steps`, `model_kind` | Dyna-Q only (`last_observation` / `all_outcomes`); empty otherwise |
| `profile`, `reward_condition`, `replicate` | cell keys. Baselines do not train: the same values are written under both reward conditions |
| `training_seed` | seed of the replicate's training streams (baselines do not use it) |
| `episodes_trained` | E for learners, 0 for baselines |
| `eval_session_index` | patient session index n of the final evaluation (= E) |
| `sessions` | number of evaluation sessions (K_e) |
| `completion_rate`, `quit_rate`, `first_set_quit_rate` | share of sessions completed, ended by a quit (including first-set quits), quit in set 1 |
| `mean_sets_played` | mean number of sets played per session |
| `accuracy`, `quality` | pooled over repetitions of the adapted sets; empty if none were performed |
| `rep_completion` | repetitions performed / required, adapted sets |
| `mean_difficulty_index` | mean D over all adapted sets of all sessions |
| `mean_angle_level`, `mean_zone_level`, `mean_reps_level` | mean levels over the adapted sets |
| `mean_angle_deg`, `mean_tolerance_deg`, `mean_required_reps` | mean physical settings over the adapted sets |
| `final_difficulty_index_mean`, `final_angle_deg_mean`, `final_tolerance_deg_mean`, `final_reps_mean` | state at the end of the session, mean over sessions |
| `modal_final_state` | most frequent final state `a.z.r` (ties: smallest tuple) |
| `adjustments_per_session`, `harder_per_session`, `easier_per_session`, `net_direction_per_session` | executed non-KEEP actions; harder (+1) and easier (-1) counts; their net |
| `overrides_total` | safety overrides over all sessions (0 under `PERMITTED`) |
| `return_default_mean`, `return_challenge_mean`, `disc_return_default_mean`, `disc_return_challenge_mean` | undiscounted and discounted (gamma 0.9) return of the session under each reward, mean over sessions |
| `auc_disc_return` | AUC of the checkpoint curve under the TRAINING reward (learners, `fixed_start`, `rule_based`) |
| `stability_policy_change` | mean policy-change fraction over checkpoints with c > E/2 (learners) |
| `episodes_to_level`, `level_censored` | first checkpoint reaching L (H1 secondary); `level_censored` = 1 if never reached (then `episodes_to_level` is empty) |
| `greedy_path` | final greedy path, e.g. `2.1.1>1.1.1>1.1.1>1.1.1>1.1.1` (learners) |
| `real_steps`, `real_sets_played`, `planning_updates`, `pairs_updated`, `final_epsilon` | counters of the training run (learners) |

### checkpoints.csv (learners, `fixed_start`, `rule_based`; one row per checkpoint)

`label, method, profile, reward_condition, replicate, checkpoint_episode, patient_session_index, sessions`
(K_c), then `completion_rate, quit_rate, accuracy, quality, mean_difficulty_index` and the four return columns
as above (frozen-policy evaluation at that checkpoint), then, for learners only, `policy_change_fraction`
(empty at checkpoint 0), `greedy_path`, `greedy_path_changed`, `real_steps_cum`, `planning_updates_cum`,
`epsilon`.

### training_blocks.csv (learners; behaviour during training, per block of c_int episodes)

`label, method, profile, reward_condition, replicate, block` (1-based), `block_start` and `block_end` (episodes
completed before and after the block), `mean_training_reward` (per session, training reward),
`completion_rate, quit_rate, first_set_quit_rate, mean_difficulty_index, adjustments_per_session, overrides,
epsilon_end, real_steps, planning_updates`. This is on-policy, mostly exploratory behaviour (epsilon near 0.9).

### summary.csv, hypotheses.csv, timing.csv, others

- `summary.csv`: one row per (method, profile, reward_condition, metric) with `n` (defined replicates), `mean`,
  `std` (empty if n < 2), `ci_low`, `ci_high`. Metrics are the numeric columns of `eval_runs.csv`.
- `hypotheses.csv`: `hypothesis` (H1, H2, H2b, H3, H3-fixed), `reward_condition` (H2b: `challenge-default`),
  `profile` (or `OVERALL`), `method`, `comparator`, `metric`, `n`, `mean_diff`, `ci_low`, `ci_high`, `verdict`.
  Cell verdicts: H1 `positive/negative/inconclusive`; H2 and H2b `easier/harder/inconclusive`; H3 per metric
  `positive/negative/inconclusive`, and one combined row per cell (`completion_rate+mean_difficulty_index`) with
  `better/worse/trade-off/inconclusive`. `OVERALL` rows: H1 and H2 `supported/contradicted/inconclusive`,
  H3 `RL_better/RL_worse/mixed_or_inconclusive`.
- `timing.csv`: `train_seconds, checkpoint_seconds, eval_seconds` per run plus a `TOTAL` row (not deterministic).
- `summary.md` (tables, verdicts, sanity checks, the 9 caveats), `config.json` (every parameter, the method list
  and the key scheme), `README.txt`, `svg/` (32 charts in the default run: `curve_return_<reward>_<profile>.svg`
  and `curve_difficulty_<reward>_<profile>.svg` with a bootstrap band for learners and dashed `fixed_start` and
  `rule_based`, and `final_<metric>_<reward>.svg` bar charts for completion, D, accuracy and discounted return).

## 8. Results of the default run (seed 2026)

All numbers are synthetic and non-clinical. Source: `results/dev008/` (git-ignored; regenerate with the
default command). 6 profiles × 10 replicates; the final evaluation is 100 sessions per run; tables show
means (CIs and standard deviations are in `summary.md` and `summary.csv`).

### 8.1 Sanity checks (all pass)

| Check | Result |
|-------|--------|
| `dyna_q_n0` equals `q_learning` in every column of `eval_runs.csv` (120 rows), `checkpoints.csv` (1560 rows), `training_blocks.csv` (1440 rows) | PASS |
| checkpoint 0 of every learner equals `fixed_start` at checkpoint 0 (600 learner rows) | PASS |
| overrides are 0 in every final evaluation and every training block (`MaskMode.PERMITTED`) | PASS |
| `planning_updates = n * real_steps` for every Dyna-Q run (480 runs) | PASS |
| `real_steps` equals the sum of the training-block real steps (600 runs) | PASS |
| `first_set_quit_rate` equal for all methods starting at (2,1,1) (840 runs) | PASS |
| `fixed_start` has D = 4/9 on every adapted set (120 runs) | PASS |

### 8.2 Key results, pooled over profiles and replicates (mean; 60 runs per method and reward)

D = difficulty index (0 easiest, 1 hardest). The discounted return is under the reward of the column group.

| method | completion | quit | accuracy | quality | D | disc. return, default | disc. return, challenge |
|---|---|---|---|---|---|---|---|
| fixed_start | 0.781 | 0.219 | 0.724 | 0.809 | 0.444 | 10.862 | 13.059 |
| fixed_easiest | 1.000 | 0.000 | 0.971 | 0.954 | 0.000 | **14.206** | **16.578** |
| fixed_hardest | 0.381 | 0.619 | 0.229 | 0.544 | 1.000 | 4.473 | 5.297 |
| rule_based | 0.795 | 0.204 | 0.593 | 0.773 | 0.432 | 10.033 | 11.747 |
| q_learning | 0.885 / 0.883 | 0.115 / 0.117 | 0.830 / 0.824 | 0.854 / 0.853 | 0.426 / 0.429 | 12.389 | 14.948 |
| dyna_q_n0 | 0.885 / 0.883 | 0.115 / 0.117 | 0.830 / 0.824 | 0.854 / 0.853 | 0.426 / 0.429 | 12.389 | 14.948 |
| dyna_q_n5 | 0.899 / 0.886 | 0.101 / 0.114 | 0.798 / 0.799 | 0.849 / 0.848 | 0.425 / 0.442 | 12.329 | 14.772 |
| dyna_q_n20 | 0.925 / 0.923 | 0.075 / 0.077 | 0.835 / 0.819 | 0.863 / 0.857 | 0.385 / 0.420 | 12.706 | 15.191 |
| dyna_q_n100 | 0.937 / 0.934 | 0.063 / 0.066 | 0.861 / 0.824 | 0.865 / 0.859 | 0.343 / 0.427 | 12.876 | 15.384 |

Where two numbers are given they are `default-trained / challenge-trained`. Baselines do not train, so
their values are the same in both conditions (only the return of the condition's reward differs).

**The reward ranks the trivially easy policy first.** `fixed_easiest` (30 deg, 15 deg, 3 repetitions: D = 0)
has the highest discounted return under both rewards, above every learner, when pooled over profiles (not in
every single profile: under the challenge reward in `advanced`, `fixed_hardest` 16.769 and `dyna_q_n100`
16.720 exceed `fixed_easiest` 16.700). This is the measured easy-bias of
the default reward (`RESEARCH_NOTES.md` §8.4) and it is why D is reported next to every reward number: a high
return is not evidence of benefit.

### 8.3 Difficulty actually played (default reward, pooled over profiles; mean over the adapted sets)

| method | D | angle level | zone level | reps level | angle deg | tolerance deg | required reps | adjustments / session | harder | easier | net direction |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fixed_start | 0.444 | 2.00 | 1.00 | 1.00 | 90.0 | 10.0 | 5.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| rule_based | 0.432 | 2.78 | 1.43 | 0.94 | 113.3 | 12.1 | 4.92 | 2.53 | 1.47 | 1.06 | +0.42 |
| q_learning | 0.426 | 1.82 | 1.02 | 1.00 | 84.8 | 10.1 | 5.00 | 0.34 | 0.06 | 0.28 | -0.21 |
| dyna_q_n5 | 0.425 | 1.87 | 1.01 | 0.94 | 86.1 | 10.1 | 4.88 | 1.97 | 0.87 | 1.10 | -0.23 |
| dyna_q_n20 | 0.385 | 1.70 | 1.12 | 0.86 | 81.0 | 10.6 | 4.73 | 2.65 | 1.03 | 1.61 | -0.58 |
| dyna_q_n100 | 0.343 | 1.66 | 1.29 | 0.78 | 79.8 | 11.5 | 4.56 | 2.46 | 0.76 | 1.70 | -0.94 |

(`dyna_q_n0` is identical to `q_learning`.) Q-Learning's greedy policy is KEEP at the start state in most
profiles: in 5 of 6 profiles its modal final greedy path is `2.1.1>2.1.1>2.1.1>2.1.1>2.1.1` in 9 or 10 of the 10
replicates; only for `limited` does it learn to lower the angle (modal path `2.1.1>1.1.1>1.1.1>1.1.1>1.1.1`
in 6 of 10 replicates). Dyna-Q's policies drift easier on average but are unstable: the share of replicates
with the modal final path is 0.1 to 0.3 for n = 20 and 100 (Q-Learning: 0.6 to 1.0), and the policy-change
fraction in the second half of training is 0.152 for n = 100 versus 0.054 for Q-Learning (pooled means).

### 8.4 Counts (mean per run over 6 profiles × 10 replicates × 2 rewards = 120 runs per method)

| method | real steps (learn calls) | real sets played | planning updates | (state, action) pairs updated | final epsilon |
|---|---|---|---|---|---|
| q_learning | 1101.3 | 1401.3 | 0 | 158.5 | 0.8785 |
| dyna_q_n0 | 1101.3 | 1401.3 | 0 | 158.5 | 0.8785 |
| dyna_q_n5 | 1101.3 | 1401.3 | 5506 | 159.6 | 0.8785 |
| dyna_q_n20 | 1101.0 | 1401.0 | 22019 | 161.2 | 0.8785 |
| dyna_q_n100 | 1102.1 | 1402.1 | 110212 | 162.2 | 0.8784 |

Compare the AUC per reward in section 8.6. Totals over the 600 learner runs: 660,826 real steps and 16,528,585 planning updates (the
planning count is exactly `n * real_steps` per run, checked). Evaluation workload: 180,000 training sessions,
187,200 checkpoint sessions (156,000 learners + 31,200 `fixed_start`/`rule_based`), 84,000 final-evaluation
sessions (600 learner runs + 240 baseline runs, 100 sessions each). Epsilon after 300 sessions is still about
0.88, so training-phase behaviour is mostly exploratory: the training-phase quit rate is nearly the same for
all methods (about 0.59 `limited`, 0.53 `fatigue_sensitive`, below 0.03 elsewhere).

### 8.5 Per profile: completion, quit, D and discounted return (final evaluation means)

The discounted return is under the training reward of the table's condition.

**default reward, limited**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 0.285 | 0.715 | 0.444 | 2.466 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 13.984 |
| fixed_hardest | 0.000 | 1.000 | 1.000 | -0.162 |
| rule_based | 0.574 | 0.426 | 0.185 | 5.577 |
| q_learning | 0.912 | 0.088 | 0.324 | 11.681 |
| dyna_q_n0 | 0.912 | 0.088 | 0.324 | 11.681 |
| dyna_q_n5 | 0.753 | 0.247 | 0.349 | 9.407 |
| dyna_q_n20 | 0.831 | 0.169 | 0.337 | 10.415 |
| dyna_q_n100 | 0.833 | 0.167 | 0.298 | 10.536 |

**default reward, intermediate**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 13.940 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 14.369 |
| fixed_hardest | 0.070 | 0.930 | 1.000 | 0.116 |
| rule_based | 0.992 | 0.008 | 0.414 | 12.008 |
| q_learning | 1.000 | 0.000 | 0.444 | 13.940 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 13.940 |
| dyna_q_n5 | 1.000 | 0.000 | 0.456 | 13.882 |
| dyna_q_n20 | 1.000 | 0.000 | 0.414 | 13.890 |
| dyna_q_n100 | 1.000 | 0.000 | 0.356 | 14.049 |

**default reward, advanced**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 14.344 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 14.407 |
| fixed_hardest | 1.000 | 0.000 | 1.000 | 13.616 |
| rule_based | 1.000 | 0.000 | 0.672 | 14.277 |
| q_learning | 1.000 | 0.000 | 0.444 | 14.344 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 14.344 |
| dyna_q_n5 | 1.000 | 0.000 | 0.444 | 14.324 |
| dyna_q_n20 | 1.000 | 0.000 | 0.455 | 14.284 |
| dyna_q_n100 | 1.000 | 0.000 | 0.400 | 14.326 |

**default reward, fatigue_sensitive**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 0.400 | 0.600 | 0.444 | 7.461 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 14.115 |
| fixed_hardest | 0.000 | 1.000 | 1.000 | -0.835 |
| rule_based | 0.220 | 0.780 | 0.405 | 2.457 |
| q_learning | 0.400 | 0.600 | 0.444 | 7.461 |
| dyna_q_n0 | 0.400 | 0.600 | 0.444 | 7.461 |
| dyna_q_n5 | 0.642 | 0.358 | 0.413 | 9.566 |
| dyna_q_n20 | 0.718 | 0.282 | 0.360 | 10.254 |
| dyna_q_n100 | 0.792 | 0.208 | 0.339 | 11.004 |

**default reward, gradually_improving**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 13.614 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 14.162 |
| fixed_hardest | 1.000 | 0.000 | 1.000 | 12.401 |
| rule_based | 1.000 | 0.000 | 0.487 | 13.696 |
| q_learning | 1.000 | 0.000 | 0.444 | 13.614 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 13.614 |
| dyna_q_n5 | 1.000 | 0.000 | 0.440 | 13.665 |
| dyna_q_n20 | 1.000 | 0.000 | 0.378 | 13.792 |
| dyna_q_n100 | 1.000 | 0.000 | 0.313 | 13.934 |

**default reward, variable**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 13.348 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 14.200 |
| fixed_hardest | 0.214 | 0.786 | 1.000 | 1.699 |
| rule_based | 0.987 | 0.013 | 0.427 | 12.182 |
| q_learning | 1.000 | 0.000 | 0.453 | 13.293 |
| dyna_q_n0 | 1.000 | 0.000 | 0.453 | 13.293 |
| dyna_q_n5 | 0.999 | 0.001 | 0.449 | 13.129 |
| dyna_q_n20 | 1.000 | 0.000 | 0.366 | 13.605 |
| dyna_q_n100 | 0.996 | 0.004 | 0.352 | 13.406 |

**challenge reward, limited**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 0.285 | 0.715 | 0.444 | 2.566 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 16.461 |
| fixed_hardest | 0.000 | 1.000 | 1.000 | -0.162 |
| rule_based | 0.574 | 0.426 | 0.185 | 6.316 |
| q_learning | 0.872 | 0.128 | 0.355 | 13.631 |
| dyna_q_n0 | 0.872 | 0.128 | 0.355 | 13.631 |
| dyna_q_n5 | 0.860 | 0.140 | 0.362 | 13.186 |
| dyna_q_n20 | 0.852 | 0.148 | 0.353 | 13.100 |
| dyna_q_n100 | 0.852 | 0.148 | 0.341 | 13.204 |

**challenge reward, intermediate**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 16.556 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 16.674 |
| fixed_hardest | 0.070 | 0.930 | 1.000 | 0.116 |
| rule_based | 0.992 | 0.008 | 0.414 | 13.795 |
| q_learning | 1.000 | 0.000 | 0.444 | 16.556 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 16.556 |
| dyna_q_n5 | 1.000 | 0.000 | 0.468 | 16.244 |
| dyna_q_n20 | 1.000 | 0.000 | 0.425 | 16.486 |
| dyna_q_n100 | 1.000 | 0.000 | 0.475 | 16.469 |

**challenge reward, advanced**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 16.643 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 16.700 |
| fixed_hardest | 1.000 | 0.000 | 1.000 | 16.769 |
| rule_based | 1.000 | 0.000 | 0.672 | 16.584 |
| q_learning | 1.000 | 0.000 | 0.444 | 16.643 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 16.643 |
| dyna_q_n5 | 1.000 | 0.000 | 0.444 | 16.655 |
| dyna_q_n20 | 1.000 | 0.000 | 0.428 | 16.665 |
| dyna_q_n100 | 1.000 | 0.000 | 0.551 | 16.720 |

**challenge reward, fatigue_sensitive**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 0.400 | 0.600 | 0.444 | 9.879 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 16.429 |
| fixed_hardest | 0.000 | 1.000 | 1.000 | -0.835 |
| rule_based | 0.220 | 0.780 | 0.405 | 3.070 |
| q_learning | 0.427 | 0.573 | 0.440 | 10.152 |
| dyna_q_n0 | 0.427 | 0.573 | 0.440 | 10.152 |
| dyna_q_n5 | 0.458 | 0.542 | 0.442 | 10.279 |
| dyna_q_n20 | 0.685 | 0.315 | 0.368 | 12.490 |
| dyna_q_n100 | 0.762 | 0.238 | 0.384 | 13.420 |

**challenge reward, gradually_improving**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 16.520 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 16.611 |
| fixed_hardest | 1.000 | 0.000 | 1.000 | 14.152 |
| rule_based | 1.000 | 0.000 | 0.487 | 16.554 |
| q_learning | 1.000 | 0.000 | 0.444 | 16.520 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 16.520 |
| dyna_q_n5 | 1.000 | 0.000 | 0.456 | 16.573 |
| dyna_q_n20 | 1.000 | 0.000 | 0.469 | 16.594 |
| dyna_q_n100 | 1.000 | 0.000 | 0.424 | 16.587 |

**challenge reward, variable**

| method | completion | quit | D | disc. return (training reward) |
|---|---|---|---|---|
| fixed_start | 1.000 | 0.000 | 0.444 | 16.187 |
| fixed_easiest | 1.000 | 0.000 | 0.000 | 16.593 |
| fixed_hardest | 0.214 | 0.786 | 1.000 | 1.742 |
| rule_based | 0.987 | 0.013 | 0.427 | 14.167 |
| q_learning | 1.000 | 0.000 | 0.444 | 16.187 |
| dyna_q_n0 | 1.000 | 0.000 | 0.444 | 16.187 |
| dyna_q_n5 | 0.997 | 0.003 | 0.478 | 15.695 |
| dyna_q_n20 | 0.999 | 0.001 | 0.475 | 15.812 |
| dyna_q_n100 | 0.992 | 0.008 | 0.389 | 15.907 |

### 8.6 Hypothesis verdicts (pre-registered rules; descriptive; 6 profiles per cell)

Cells show the mean difference [95% bootstrap CI] and the cell verdict; CIs are over 10 replicates.

**H1, default reward: AUC(Dyna-Q) − AUC(Q-Learning)**

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable | overall |
|---|---|---|---|---|---|---|---|
| dyna_q_n5 | -0.736 [-1.431, -0.141] negative | +0.068 [-0.017, +0.176] inconclusive | +0.004 [-0.014, +0.029] inconclusive | +0.726 [-0.159, +1.723] inconclusive | +0.055 [+0.002, +0.114] positive | -0.035 [-0.160, +0.113] inconclusive | inconclusive |
| dyna_q_n20 | -1.143 [-2.067, -0.243] negative | +0.137 [+0.032, +0.270] positive | -0.014 [-0.043, +0.013] inconclusive | +1.360 [+0.521, +2.207] positive | +0.024 [-0.069, +0.096] inconclusive | +0.069 [-0.002, +0.160] inconclusive | inconclusive |
| dyna_q_n100 | -0.253 [-0.602, +0.048] inconclusive | +0.210 [+0.110, +0.352] positive | -0.004 [-0.022, +0.022] inconclusive | +2.288 [+1.371, +3.150] positive | +0.258 [+0.171, +0.340] positive | +0.195 [+0.095, +0.311] positive | **supported** |

**H1, challenge reward: AUC(Dyna-Q) − AUC(Q-Learning)**

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable | overall |
|---|---|---|---|---|---|---|---|
| dyna_q_n5 | -0.449 [-0.818, -0.108] negative | -0.018 [-0.098, +0.057] inconclusive | -0.002 [-0.010, +0.005] inconclusive | +0.724 [-0.109, +1.498] inconclusive | -0.032 [-0.079, +0.014] inconclusive | -0.076 [-0.157, +0.011] inconclusive | inconclusive |
| dyna_q_n20 | -0.814 [-1.705, -0.029] negative | -0.001 [-0.057, +0.068] inconclusive | +0.004 [-0.009, +0.015] inconclusive | +0.884 [+0.451, +1.276] positive | -0.083 [-0.151, -0.018] negative | -0.116 [-0.247, -0.005] negative | inconclusive |
| dyna_q_n100 | -0.371 [-1.116, +0.342] inconclusive | +0.017 [-0.062, +0.111] inconclusive | +0.043 [+0.024, +0.062] positive | +1.876 [+1.177, +2.555] positive | +0.050 [+0.011, +0.090] positive | +0.062 [-0.008, +0.141] inconclusive | inconclusive |

**H2, default reward: D(method) − D(fixed_start)** (negative = easier)

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable | overall |
|---|---|---|---|---|---|---|---|
| q_learning | -0.121 [-0.154, -0.092] easier | +0.000 [+0.000, +0.000] inconclusive | +0.000 [+0.000, +0.000] inconclusive | +0.000 [+0.000, +0.000] inconclusive | +0.000 [+0.000, +0.000] inconclusive | +0.008 [+0.000, +0.025] inconclusive | inconclusive |
| dyna_q_n5 | -0.096 [-0.133, -0.056] easier | +0.011 [-0.017, +0.042] inconclusive | -0.000 [-0.025, +0.025] inconclusive | -0.031 [-0.079, +0.016] inconclusive | -0.004 [-0.049, +0.029] inconclusive | +0.004 [-0.031, +0.032] inconclusive | inconclusive |
| dyna_q_n20 | -0.108 [-0.135, -0.079] easier | -0.031 [-0.094, +0.039] inconclusive | +0.010 [-0.036, +0.064] inconclusive | -0.084 [-0.134, -0.028] easier | -0.067 [-0.131, -0.010] easier | -0.078 [-0.136, -0.021] easier | **supported** |
| dyna_q_n100 | -0.147 [-0.180, -0.105] easier | -0.089 [-0.153, -0.028] easier | -0.044 [-0.108, +0.015] inconclusive | -0.105 [-0.151, -0.056] easier | -0.132 [-0.173, -0.091] easier | -0.092 [-0.140, -0.026] easier | **supported** |

**H2b: D(challenge-trained) − D(default-trained), same method** (positive = harder; descriptive, no overall verdict)

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|
| q_learning | +0.031 [+0.006, +0.060] harder | +0.000 [+0.000, +0.000] inconclusive | +0.000 [+0.000, +0.000] inconclusive | -0.004 [-0.013, +0.000] inconclusive | +0.000 [+0.000, +0.000] inconclusive | -0.008 [-0.025, +0.000] inconclusive |
| dyna_q_n5 | +0.013 [-0.043, +0.074] inconclusive | +0.012 [-0.017, +0.042] inconclusive | -0.000 [-0.025, +0.025] inconclusive | +0.029 [-0.021, +0.085] inconclusive | +0.015 [-0.026, +0.064] inconclusive | +0.029 [-0.003, +0.058] inconclusive |
| dyna_q_n20 | +0.017 [-0.036, +0.069] inconclusive | +0.011 [-0.050, +0.075] inconclusive | -0.026 [-0.079, +0.000] inconclusive | +0.008 [-0.068, +0.083] inconclusive | +0.092 [+0.019, +0.165] harder | +0.109 [+0.010, +0.212] harder |
| dyna_q_n100 | +0.043 [-0.005, +0.097] inconclusive | +0.119 [+0.074, +0.158] harder | +0.151 [+0.092, +0.215] harder | +0.044 [-0.000, +0.093] inconclusive | +0.112 [+0.070, +0.163] harder | +0.037 [-0.046, +0.136] inconclusive |

**H3, default reward: completion_rate(RL) − completion_rate(rule_based)**

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|
| q_learning | +0.338 [+0.300, +0.375] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.180 [+0.145, +0.214] positive | +0.000 [+0.000, +0.000] inconclusive | +0.013 [+0.008, +0.017] positive |
| dyna_q_n5 | +0.179 [+0.018, +0.323] positive | +0.008 [+0.004, +0.012] positive | +0.000 [+0.000, +0.000] inconclusive | +0.422 [+0.284, +0.562] positive | +0.000 [+0.000, +0.000] inconclusive | +0.012 [+0.007, +0.016] positive |
| dyna_q_n20 | +0.257 [+0.139, +0.353] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.498 [+0.316, +0.674] positive | +0.000 [+0.000, +0.000] inconclusive | +0.013 [+0.008, +0.018] positive |
| dyna_q_n100 | +0.259 [+0.124, +0.354] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.572 [+0.414, +0.714] positive | +0.000 [+0.000, +0.000] inconclusive | +0.009 [+0.000, +0.016] inconclusive |

**H3, default reward: D(RL) − D(rule_based)**

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|
| q_learning | +0.139 [+0.105, +0.168] positive | +0.031 [+0.026, +0.035] positive | -0.228 [-0.228, -0.227] negative | +0.039 [+0.036, +0.043] positive | -0.042 [-0.045, -0.040] negative | +0.026 [+0.014, +0.047] positive |
| dyna_q_n5 | +0.164 [+0.125, +0.204] positive | +0.042 [+0.012, +0.075] positive | -0.228 [-0.249, -0.202] negative | +0.008 [-0.039, +0.058] inconclusive | -0.047 [-0.091, -0.011] negative | +0.022 [-0.008, +0.051] inconclusive |
| dyna_q_n20 | +0.152 [+0.125, +0.180] positive | +0.000 [-0.063, +0.072] inconclusive | -0.217 [-0.262, -0.170] negative | -0.045 [-0.098, +0.016] inconclusive | -0.109 [-0.172, -0.052] negative | -0.061 [-0.119, -0.002] negative |
| dyna_q_n100 | +0.113 [+0.076, +0.155] positive | -0.058 [-0.117, +0.002] inconclusive | -0.272 [-0.332, -0.211] negative | -0.066 [-0.115, -0.015] negative | -0.174 [-0.215, -0.134] negative | -0.075 [-0.122, -0.015] negative |

**H3, challenge reward: completion_rate(RL) − completion_rate(rule_based)**

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|
| q_learning | +0.298 [+0.189, +0.372] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.207 [+0.144, +0.300] positive | +0.000 [+0.000, +0.000] inconclusive | +0.013 [+0.008, +0.017] positive |
| dyna_q_n5 | +0.286 [+0.178, +0.367] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.238 [+0.176, +0.324] positive | +0.000 [+0.000, +0.000] inconclusive | +0.010 [+0.001, +0.017] positive |
| dyna_q_n20 | +0.278 [+0.141, +0.367] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.465 [+0.327, +0.604] positive | +0.000 [+0.000, +0.000] inconclusive | +0.012 [+0.006, +0.017] positive |
| dyna_q_n100 | +0.278 [+0.140, +0.368] positive | +0.008 [+0.004, +0.013] positive | +0.000 [+0.000, +0.000] inconclusive | +0.542 [+0.422, +0.649] positive | +0.000 [+0.000, +0.000] inconclusive | +0.005 [-0.013, +0.017] inconclusive |

**H3, challenge reward: D(RL) − D(rule_based)**

| method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|
| q_learning | +0.170 [+0.139, +0.197] positive | +0.031 [+0.026, +0.035] positive | -0.228 [-0.228, -0.227] negative | +0.035 [+0.024, +0.042] positive | -0.042 [-0.044, -0.040] negative | +0.018 [+0.014, +0.023] positive |
| dyna_q_n5 | +0.177 [+0.134, +0.216] positive | +0.054 [+0.036, +0.075] positive | -0.228 [-0.261, -0.194] negative | +0.037 [-0.005, +0.085] inconclusive | -0.031 [-0.057, -0.010] negative | +0.051 [+0.029, +0.076] positive |
| dyna_q_n20 | +0.169 [+0.129, +0.209] positive | +0.011 [-0.053, +0.073] inconclusive | -0.244 [-0.308, -0.183] negative | -0.037 [-0.083, +0.010] inconclusive | -0.017 [-0.097, +0.052] inconclusive | +0.048 [-0.036, +0.122] inconclusive |
| dyna_q_n100 | +0.156 [+0.107, +0.208] positive | +0.061 [+0.006, +0.122] positive | -0.121 [-0.192, -0.051] negative | -0.022 [-0.048, +0.003] inconclusive | -0.063 [-0.103, -0.014] negative | -0.038 [-0.116, +0.043] inconclusive |

**H3 combined cell verdicts** (completion and D together, RL versus `rule_based`; the overall verdict of every row is "mixed or inconclusive"):

| reward | method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|---|
| default | q_learning | better | better | worse | better | worse | better |
| default | dyna_q_n5 | better | better | worse | better | worse | better |
| default | dyna_q_n20 | better | better | worse | better | worse | trade-off |
| default | dyna_q_n100 | better | better | worse | trade-off | worse | worse |
| challenge | q_learning | better | better | worse | better | worse | better |
| challenge | dyna_q_n5 | better | better | worse | better | worse | better |
| challenge | dyna_q_n20 | better | better | worse | better | inconclusive | better |
| challenge | dyna_q_n100 | better | better | worse | better | worse | inconclusive |

**H3-fixed (vs `fixed_start`), combined cell verdicts** (overall "mixed or inconclusive" for every row):

| reward | method | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable |
|---|---|---|---|---|---|---|---|
| default | q_learning | trade-off | inconclusive | inconclusive | inconclusive | inconclusive | inconclusive |
| default | dyna_q_n5 | trade-off | inconclusive | inconclusive | better | inconclusive | inconclusive |
| default | dyna_q_n20 | trade-off | inconclusive | inconclusive | trade-off | worse | worse |
| default | dyna_q_n100 | trade-off | worse | inconclusive | trade-off | worse | worse |
| challenge | q_learning | trade-off | inconclusive | inconclusive | inconclusive | inconclusive | inconclusive |
| challenge | dyna_q_n5 | trade-off | better | inconclusive | inconclusive | inconclusive | better |
| challenge | dyna_q_n20 | trade-off | inconclusive | inconclusive | trade-off | inconclusive | inconclusive |
| challenge | dyna_q_n100 | trade-off | inconclusive | better | trade-off | inconclusive | inconclusive |

**Verdict counts.**

| Hypothesis | Result (overall verdicts) |
|------------|---------------------------|
| H1, default reward | `dyna_q_n100` **supported** (positive in intermediate, fatigue_sensitive, gradually_improving, variable; inconclusive in limited and advanced; none negative); `dyna_q_n5` and `dyna_q_n20` inconclusive (`limited` is negative for both) |
| H1, challenge reward | all three inconclusive (`dyna_q_n100`: positive in advanced, fatigue_sensitive, gradually_improving, i.e. 3 of 6, not a majority; `dyna_q_n20` has 1 positive and 3 negative cells) |
| H2 (default reward) | `dyna_q_n20` **supported** (easier in limited, fatigue_sensitive, gradually_improving, variable), `dyna_q_n100` **supported** (easier in 5 of 6 profiles); `q_learning` and `dyna_q_n5` inconclusive (easier only in `limited`; the other cells are zero or inconclusive); no cell is "harder" |
| H2b (descriptive) | "harder" (challenge-trained is harder than default-trained): 1 cell for `q_learning` (limited), 0 for `dyna_q_n5`, 2 for `dyna_q_n20` (gradually_improving, variable), 3 for `dyna_q_n100` (intermediate, advanced, gradually_improving); no cell is "easier". The prediction "mainly intermediate and advanced" holds only for `dyna_q_n100` |
| H3 (vs `rule_based`), both rewards | **mixed or inconclusive for every method** (`q_learning`, `dyna_q_n5`, `dyna_q_n20`, `dyna_q_n100`, both rewards, 8 of 8 overall verdicts): RL is "better" in `limited`, `intermediate`, `fatigue_sensitive` and, for most methods, `variable`, and "worse" in `advanced` and `gradually_improving`; no method reaches "RL better" or "RL worse" overall |
| H3-fixed (vs `fixed_start`), both rewards | mixed or inconclusive for every method (8 of 8) |

### 8.7 Episodes to reach Q-Learning's final level (H1 secondary, descriptive)

L(p, w) = mean over replicates of `q_learning`'s final checkpoint value (so about half of Q-Learning's own runs
fall below it by construction). Median checkpoint over the runs that reached L, and the number of censored runs
(never reached, "> 300"), out of 60 runs per method and reward:

| method | default: median / censored | challenge: median / censored |
|---|---|---|
| q_learning | 25 / 19 | 25 / 18 |
| dyna_q_n0 | 25 / 19 | 25 / 18 |
| dyna_q_n5 | 25 / 9 | 50 / 8 |
| dyna_q_n20 | 50 / 4 | 50 / 4 |
| dyna_q_n100 | 25 / 3 | 50 / 2 |

## 9. Interpretation (honest reading of the results)

1. **H1 (sample efficiency) is not robustly supported.** Under the default reward `dyna_q_n100` meets the
   pre-registered "supported" rule (4 of 6 profiles positive, none negative), but the intermediate dose
   (n = 5, 20) is inconclusive and **under the challenge reward all three are inconclusive**. `limited` goes the
   other way: planning with n = 5 and 20 lowers the AUC significantly and the final completion of Dyna-Q on
   `limited` (0.75 to 0.83) is below Q-Learning (0.91). This is consistent with the prediction made in advance
   (RESEARCH_NOTES §10.3-10.4: the replayed model has no horizon, so planning can hurt). The policies learned
   with planning are also much less reproducible across replicates with n = 20 and 100 (modal-path share
   0.1 to 0.3; with n = 5 the share is 0.2 to 0.7).
2. **The default-reward AUC gain is entangled with the easy-bias.** Where `dyna_q_n100` has a significantly
   higher default AUC (intermediate, gradually_improving, variable), completion is at or near the ceiling
   (0.987 to 1.000 for every adaptive method and `fixed_start`; `fixed_hardest` is the exception, with completion
   0.070, 1.000 and 0.214 in those profiles) and its D is lower (0.356, 0.313, 0.352 versus 0.444). A higher
   default return together with an easier exercise is what the measured easy-bias predicts (`fixed_easiest`
   has the highest return of all methods, pooled over profiles). It is not evidence of benefit. The one profile where planning improves a reward-independent
   measure clearly is `fatigue_sensitive`: completion 0.40 (`q_learning`, `fixed_start`) to 0.79 (n = 100),
   with D falling from 0.444 to 0.339, i.e. fewer quits at a somewhat easier setting.
3. **H2 (easy drift): supported for `dyna_q_n20` and `dyna_q_n100`, inconclusive for `q_learning` and
   `dyna_q_n5`.** The inconclusive verdicts are largely the "little learning" artefact named in advance:
   the Q-Learning greedy path stays at the start state (KEEP at every decision) in 9 or 10 of 10 replicates in 5 of 6
   profiles, so
   "no drift" there is not evidence against the reward bias. The only profile where Q-Learning drifts is
   `limited`, where quits are frequent (an easier angle is the reward-maximising and also the tolerability
   improving direction).
4. **H2b:** the challenge term moves Dyna-Q (n = 100) toward harder settings in the profiles named in the
   prediction (intermediate +0.119, advanced +0.151) and in `gradually_improving` (+0.112); for Q-Learning
   there is no difference except in `limited`, because its policy does not change. The effect is partial and
   noisy.
5. **H3: no method is overall better or worse than the rule.** RL has higher completion where quits occur
   (`limited`, `fatigue_sensitive`), at a higher D in `limited` and a lower D for the stronger Dyna-Q in
   `fatigue_sensitive` (default reward, `dyna_q_n100`). The rule reaches a higher D (0.672 versus 0.444) in `advanced`, where the patient has
   the capacity and completion is 1.0 for both, and in `gradually_improving` (0.487), so those cells are
   "worse" for RL on D (a challenge difference with equal completion). Some "better" cells rest on
   about one percentage point of completion (`intermediate`, `variable`: the rule completes 0.992 and 0.987 of
   sessions versus 1.000); the CI excludes 0 but the difference is practically tiny. The prediction made in
   advance (RL not expected to beat the rule, because the Model A greedy policy is open-loop within a session)
   is consistent with the overall verdicts. Note that the rule targets the same accuracy band as the challenge
   term (caveat 3).
6. **What this does not show.** Nothing here shows rehabilitation benefit. The simulator, the rewards and the
   rule thresholds are placeholders. Under the pre-registered rules the strongest supported statements are
   about the reward (easy-bias, H2) and about Dyna-Q's instability, not about clinical effect. H2 is supported
   only for the planning variants (`dyna_q_n20`, `dyna_q_n100`), which are also the least reproducible
   policies, so the drift cannot be attributed to the reward alone: planning-model artefacts are a confound
   alongside the reward's easy-bias (H2b partly supports a reward contribution). No simulator,
   reward or [SIM] value was changed after seeing results; all hypotheses, thresholds, orders, metrics and grid
   sizes are as pre-registered.

## 10. Mandatory caveats

1. SYNTHETIC, simulation-only, non-clinical; conclusions hold for this simulator only (Spec 4.8 II).
2. High reward is not evidence of rehabilitation benefit; the default reward favours easy settings on this
   simulator (RESEARCH_NOTES 8.4); the difficulty index D is reported next to every reward number.
3. The challenge term encodes an unapproved target accuracy band; the rule baseline uses the same band.
4. Pairing is exact only for the first set of each evaluation session; it is not pathwise afterwards.
5. Q values are not compared across methods (Dyna-Q fixed point about 39 versus real about 13.3,
   RESEARCH_NOTES 10.3-10.4).
6. Epsilon stays near 0.9 during training; training-phase metrics show exploratory behaviour.
7. Model A greedy policies are open-loop within a session; the set index is missing (non-Markov termination,
   MDP_DESIGN 6 R-1).
8. `gradually_improving` is evaluated at its session index; its capacity grows without bound.
9. 10 replicates; percentile bootstrap CIs are approximate; no multiple-comparison correction.

Further limitations: Model B and a set index in the state are not evaluated; masks are `PERMITTED` only (no
`VALID` study, Q-6); no safety-stop rule exists (Q-16); the default run uses the level-bounds-only gate, so
nothing is said about the SIM level-range gate; checkpoint curves use 20 sessions and are noisy; the ALL_OUTCOMES
Dyna-Q model is available but was not part of the default run.
