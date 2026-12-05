# DEV-008: Plan (experiments and evaluation)

Author: Planner · Revision: 1 · Date: 2026-12-05

Everything in this task is SYNTHETIC, SIMULATION-ONLY and NON-CLINICAL. No number produced here is
a clinical result, and high reward is not evidence of rehabilitation benefit.

This plan is also the **pre-registration** of the experiment. Sections 4.3 (protocol), 4.4 (methods,
including the rule baseline and its thresholds), 4.6 (metrics) and 4.8 (hypotheses and verdict rules)
are fixed BEFORE any run. They must not be changed after results are seen (AC-15).

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-008/TASK.md` | yes | Scope, milestone 2 authorization, restrictions (max 2 correction cycles) |
| Orchestrator handoff (2026-12-05) | yes | Design requirements, RD-1 decided: default and challenge reward side by side |
| `CLAUDE.md`, `workflow/STATUS.md` | yes | Matplotlib not installed: SVG with the standard library |
| `backend/training/runner.py`, `__init__.py` | yes | `run_training`, `run_episode`, `make_streams`, `selection_mask`, `mask_table`, per-run counters (DEV-006 R-3) |
| `backend/rl/q_learning.py`, `dyna_q.py`, `spaces.py` | yes | `greedy_action` (lowest-index tie-break, no RNG), `greedy_policy`, counters, `ModelKind` |
| `backend/reward/set_reward.py` | yes | `reward_for_step`, `simulation_example_reward_config`, `simulation_example_challenge_config` |
| `backend/safety/constraints.py`, `gate.py` | yes | `LevelRangeConstraint` (SIM), `SafetyGate.permitted_actions`, `review` |
| `backend/simulation/patient.py`, `profiles.py`, `__init__.py` | yes | One RNG per patient; capacity `C_n = (A0 + g n) exp(sigma_day delta_n)`; banned words test |
| `backend/core/difficulty.py`, `actions.py` | yes | `HARDER_DIRECTION`, `difficulty_direction`, level counts (5, 3, 4) |
| `experiments/train_agent.py`, `experiments/reward_curves.py` | yes | Builders, `build_gate`, `build_reward`, `greedy_path`; an existing inline SVG writer |
| `tests/test_package_boundaries.py` | yes | `FORBIDDEN_IMPORTS`; simulation code may not name reward/policy/agent outside docstrings |
| `docs/RESEARCH_NOTES.md` §6, §8, §9, §10 | yes | Easy-bias (§8.4), visit-count bias (§9.4), epsilon ≈ 0.9 (§9.5), Dyna-Q fixed point ≈ 39 vs real ≈ 13.3 (§10.3-10.4), pairing (§6.6 R-2, §9.5, §10.5) |
| `docs/MDP_DESIGN.md` §6, §8, §10, §13, §14 | yes | Non-Markov termination, Q-10 (baselines open) |
| `docs/DECISIONS.md` | yes | D-016..D-019 Approved; D-020..D-039 Proposed/Preliminary |
| `workflow/tasks/DEV-004/REVIEW.md` R-2 | yes | Common random numbers pair only the first set |
| `workflow/tasks/DEV-005/REVIEW.md`, `DEV-006/REVIEW.md`, `DEV-007/REVIEW.md` | yes | R-3 per-run counters (fixed), R-4 Dyna-Q value level |
| `references/extracted/final_project_official.txt` §4.8-4.10, `project_specification.txt` §3.8-3.10 | yes (relevant sections) | Simulation evaluation requirement and reward-design risk |
| `docs/ROADMAP.md`, `docs/ADVISOR_QUESTIONS.md` | not re-read | Only the DEV-008 row and Q-10 note are touched |

## 2. Requirements
| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| RQ-1 | Evaluate Dyna-Q in a computer simulation: learning process, ability to adjust difficulty to performance, convergence toward a stable policy | Spec official §4.10 (older §3.10), `final_project_official.txt` line 206 | Requirement [REQ] |
| RQ-2 | An unbalanced reward may favour too easy or too hard exercises (must be made visible) | Spec official §4.8 III; `RESEARCH_NOTES.md` §8.4 (measured easy-bias) | Requirement [REQ] + measured |
| RQ-3 | Simulation-to-reality gap: results hold for the simulator only | Spec official §4.8 II; `RESEARCH_NOTES.md` §6.4 item 6 | Requirement [REQ] |
| RQ-4 | Compare fixed difficulty, a rule-based baseline, Q-Learning, Dyna-Q (n incl. 0 and 100), six profiles, multiple seeds | TASK.md task statement; Orchestrator handoff | Authorized task scope (milestone 2) |
| RQ-5 | Metrics: reward over time, accuracy, quality, completion, difficulty adjustments, overrides, early termination, stability, real interactions, planning updates, compute cost | TASK.md | Authorized task scope |
| RQ-6 | Reward-independent measures where possible; high reward is not proof of rehabilitation | TASK.md; Orchestrator handoff | Authorized task scope |
| RQ-7 | Address matched randomness beyond the first set (per-session generators); state honestly that pairing breaks after divergence | TASK.md; DEV-004 REVIEW R-2; `RESEARCH_NOTES.md` §6.6, §9.5, §10.5 | Authorized task scope |
| RQ-8 | Default and challenge reward side by side | RD-1 (Orchestrator decision, 2026-12-05); D-034 rationale | Decided by the Orchestrator (routine, milestone 2 delegation) |
| RQ-9 | CSV + standard-library SVG, plotting isolated from the RL core; no new dependency | TASK.md; `STATUS.md` (matplotlib not installed); CLAUDE.md §5 | Authorized task scope |
| RQ-10 | Do not tune the simulator or the reward; report negative or inconclusive results | TASK.md; `RESEARCH_NOTES.md` §6.4, §10.5 | Authorized task scope |
| RQ-11 | Compare Dyna-Q and Q-Learning by real-environment evaluation, not by Q values | `RESEARCH_NOTES.md` §10.4 last paragraph; DEV-007 REVIEW R-4 | Documented finding |
| RQ-12 | Tsiakas evaluated by quits and average discounted reward per 1000 sessions | `MDP_DESIGN.md` §13 (Tsiakas §6, pp.6-7) [EVID] | Evidence; supports the discounted-return metric |
| RQ-13 | Reproducible: all randomness seeded; same seed gives identical outputs | CLAUDE.md §5, §6; D-038 | Project rule |
| RQ-14 | Safety gate has the final say for every method, including the rule baseline | CLAUDE.md §3; D-010, D-031 | Preliminary / Proposed (project rule) |

Approved decisions that apply: only D-016..D-019 (infrastructure). Everything the experiment rests on
(D-020..D-039: Model A, actions, gate, simulator, reward, Q-Learning, Dyna-Q) is **Proposed** and is the
experimental simulation baseline. The decisions this task introduces are proposed as D-040..D-044 (§6).

## 3. Current state of the code
- `run_training(agent, patient, gate, config)` runs `config.episodes` sessions with one patient object
  and reports PER-RUN `real_steps` / `planning_updates` (DEV-006 R-3 fix). Calling it repeatedly on the
  same agent and patient with chunks of episodes is equivalent to one long call (epsilon, Q, the model
  and the patient state live in the objects), except that `EpisodeLog.episode` restarts at 0 per call.
- `run_episode` learns and decays epsilon; it cannot be used for frozen evaluation without a wrapper,
  and it gives the agent only `(state index, mask)`, never an observation, so a rule baseline that reads
  performance cannot be expressed as a `LearningAgent`.
- `QLearningAgent.greedy_action(state, mask)` is deterministic (lowest index among maximisers) and does
  not touch any generator. `select_action` always draws from the exploration generator, so it must
  NOT be used in evaluation (it would change the training stream).
- With Q0 = 0 every untrained row ties, so the untrained greedy action is KEEP (index 0) everywhere.
- `EpisodeLog` does not keep the observation of set 1 (no decision precedes it).
- The epsilon schedule (0.9, factor 0.9999 per successful session) keeps epsilon near 0.9 over 300
  episodes (`RESEARCH_NOTES.md` §9.5): behaviour during training is mostly random, so the greedy policy
  must be evaluated separately.
- Under Model A the greedy policy depends only on the state, and transitions are deterministic, so a
  frozen greedy policy plays the same difficulty sequence (its "greedy path") in every evaluation session
  until a quit. It is open-loop within a session. The rule baseline is closed-loop (reads observations).
  This is a structural property of Model A, to be stated in the results.
- `SyntheticPatient` holds one generator; draws per repetition are fixed (DEV-004). Pairing of two
  patients with the same generator is exact only for the first set (R-2).
- `experiments/reward_curves.py` has an inline SVG writer; it stays unchanged (refactor deferred).

## 4. Design and implementation steps

### 4.1 Overview
1. Add frozen-policy evaluation to `backend/training/` (new modules, `runner.py` NOT changed):
   policies (fixed, greedy-of-an-agent, rule), a policy episode that mirrors `run_episode` without
   learning, keyed per-session evaluation generators, evaluation-patient construction.
2. Add `profile_at_session` to `backend/simulation/profiles.py` (pure helper, no behaviour change).
3. Add the experiment driver and analysis under `experiments/` (CLI, metrics, statistics, hypotheses,
   CSV, markdown) and a standard-library SVG module `experiments/svg_plot.py`.
4. Tests, then ONE default run, then docs with the key numbers.

### 4.2 Code placement (proposed D-043)
- `backend/training/evaluation.py`: runtime evaluation protocol (needs core, rl.spaces, safety,
  reward, simulation; allowed by D-036). `backend.rl` is not touched and imports nothing new.
- `backend/training/baselines.py`: the rule-based policy and its configuration.
- `experiments/analysis.py`: session and run metrics, bootstrap, hypothesis verdicts (NumPy allowed).
- `experiments/run_experiments.py`: CLI, experiment grid, CSV/JSON/markdown writing, timing.
- `experiments/svg_plot.py`: standard library only (no NumPy, no backend import).
- No backend module may import `experiments` (new boundary test).

### 4.3 Protocol (pre-registered)

**Fixed configuration** (all [SIM], taken unchanged from DEV-006/DEV-007, not tuned):
difficulty `simulation_example_config()` (60 states, 7 actions), N = 5 sets per session, start state
(2,1,1), `spec_example_config()` (alpha 0.1, gamma 0.9, eps0 0.9, factor 0.9999, Q0 0),
`EpsilonDecayTrigger.SUCCESSFUL_EPISODE`, `MaskMode.PERMITTED`, reward configs from
`build_reward("default")` / `build_reward("challenge")` semantics.

**Safety gate: `SafetyGate(difficulty)` with no extra constraint (level bounds only)** for the default
run. Justification: (a) no constraint is clinically approved, and the SIM `LevelRangeConstraint`
(0,1,0)-(3,2,2) is an arbitrary demo range that would exclude the hardest reference state (4,0,3) and
truncate the easy end of the zone/reps axes, hiding exactly the drift H2 is about; (b) with
`MaskMode.PERMITTED` the agent and the rule only choose permitted actions, so overrides are 0 by
construction under either gate (D-037); (c) the gate still reviews every proposal. `--safety level-range`
remains available as a non-default sensitivity option; it is not part of the pre-registered analysis.

**Default grid sizes** (constants of the `default` preset):

| Symbol | Meaning | Default | Quick |
|--------|---------|---------|-------|
| profiles | profiles | all 6 (`PROFILE_NAMES` order) | `intermediate`, `limited` |
| K_rep | replicates (training seeds) per cell | 10 | 2 |
| E | training episodes (sessions) per run | 300 | 20 |
| c_int | checkpoint interval (episodes) | 25 | 10 |
| K_c | checkpoint evaluation sessions | 20 | 3 |
| K_e | final evaluation sessions | 100 | 5 |
| B | bootstrap resamples | 2000 | 200 |
| master seed | `--seed` | 2026 | 2026 |

**Seeding (one key scheme; `profile_index` is the index in `PROFILE_NAMES`, never the position in a
subset, so runs are independent of which profiles are selected and of loop order):**

    family TRAIN = 0, EVAL = 1, CHECKPOINT = 2, BOOTSTRAP = 3
    seed_sequence(master, family, *keys) = np.random.SeedSequence(master, spawn_key=(family, *keys))
    training_seed(p, i) = int(seed_sequence(master, 0, p, i).generate_state(1)[0])   # uint32 -> int
    training streams    = make_streams(training_seed(p, i))         # unchanged D-038 scheme
    eval rng(p, i, k)   = np.random.default_rng(seed_sequence(master, 1, p, i, k))   k = 0..K_e-1
    ckpt rng(p, i, k)   = np.random.default_rng(seed_sequence(master, 2, p, i, k))   k = 0..K_c-1

- The training seed depends on (profile, replicate) only: every method and both reward conditions of a
  replicate start from the same patient and exploration streams.
- Evaluation sessions depend on (profile, replicate, session) only: every method of a replicate, under
  both reward conditions, is evaluated on the same patient-days. The checkpoint sessions are the same
  at every checkpoint.

**Evaluation patient (R-2 answer).** Each evaluation session k gets a FRESH `SyntheticPatient` with its
OWN generator (above) that plays exactly one session. So for every method the session-capacity draw and
the random numbers of set 1 are identical (exact pairing of the first set, as in DEV-004 P-1..P-3).
Honest limitation, to be stated in the docs and summary: after the methods' actions diverge, the number
of repetitions per set differs and the same draws are consumed by different repetitions, so pairing
inside a session is NOT pathwise after the first set. The training run is one patient over E sessions
(one stream); training trajectories of different methods are paired only until their actions differ.
Per-set generators would need a simulator API change (deferred).

**Patient session index at evaluation (proposed, decision E-1).** The training patient improves with
the number of sessions started (`gradually_improving`, g = 5 deg per session). A checkpoint after c
training episodes evaluates the patient as it would be in its next session, index n = c; the final
evaluation uses n = E. Implementation: `profile_at_session(profile, n) = replace(profile,
reach_capacity_deg = A0 + g * n)` and a fresh patient at its session 0. This is exact by the formula of
`RESEARCH_NOTES.md` §6.1 (only C_n depends on n): `C = (A0 + g n) exp(sigma_day delta)`. For the five
profiles with g = 0 the profile is unchanged, so checkpoint sessions are identical patient-days at every
checkpoint. Consequence to state: at n = 300 the `gradually_improving` capacity is 70 + 1500 = 1570
(abstract) deg, far above every demand; the linear, unbounded improvement is a simulator limitation
(`RESEARCH_NOTES.md` §6.5), not a finding.

**Per run (method m, profile p, reward condition w, replicate i):**
1. RL methods: build the agent from `make_streams(training_seed(p, i))` and a patient
   `SyntheticPatient(get_profile(p), streams.patient)`. Checkpoint 0 = evaluate the untrained greedy
   policy. Then repeat E / c_int times: `run_training(agent, patient, gate, chunk_config)` with
   `episodes = c_int`, record a training block, evaluate checkpoint c. After the last chunk run the final
   evaluation (K_e sessions at n = E). Measure wall-clock per phase with `time.perf_counter`
   (timing file only).
2. Baselines (`fixed_*`, `rule_based`): no training. Final evaluation (K_e sessions at n = E).
   Checkpoint curves (K_c sessions at n = c for each c) only for `fixed_start` and `rule_based` (the
   reference lines of the charts). Baseline outcomes do not depend on the reward condition: compute
   once per (p, i) and write the same rows under both reward conditions (they carry both reward columns).
3. Evaluation = `evaluate_policy` with the frozen policy: no `learn`, no `select_action`, no
   `decay_epsilon`, no `plan`; epsilon plays no role (greedy action, deterministic tie-break).

**Runtime estimate** (DEV-007: about 1 s for a 300-episode n = 100 CLI run, which includes about
0.3-0.5 s interpreter start-up; Q-Learning about 0.1 s; one evaluation session of 5 sets about 0.3-0.5 ms):

| Part | Count | Estimate |
|------|-------|----------|
| Training: 6 profiles × 10 replicates × 2 rewards = 120 cells × (QL 0.1 + n0 0.1 + n5 0.15 + n20 0.25 + n100 0.8 s) | 600 runs | ≈ 170 s |
| RL checkpoint evaluation: 600 runs × 13 checkpoints × 20 sessions | 156 000 sessions | ≈ 60 s |
| RL final evaluation: 600 × 100 | 60 000 sessions | ≈ 25 s |
| Baselines: final 4 × 60 × 100, checkpoints 2 × 60 × 13 × 20 | 55 200 sessions | ≈ 20 s |
| Statistics, CSV, SVG | ~2 000 bootstrap cells | < 10 s |
| **Total** | | **≈ 4-5 min (plausible range 2.5-8 min)**; `--include-all-model` adds ≈ 100 s |

Quick mode: well under 15 s. If the measured default run exceeds 10 min, reduce, in this order and
based on runtime only (never on results): c_int 25 → 50, then K_c 20 → 10. Never reduce K_rep below 10,
E, or K_e. Record any reduction as a deviation in IMPLEMENTATION.md and docs.

### 4.4 Methods (pre-registered)
| Name | Kind | Initial state | Details |
|------|------|---------------|---------|
| `fixed_start` | fixed | (2,1,1) | always proposes KEEP |
| `fixed_easiest` | fixed (reference) | (0,2,0) = 30 deg, 15 deg, 3 reps | always KEEP |
| `fixed_hardest` | fixed (reference) | (4,0,3) = 150 deg, 5 deg, 10 reps | always KEEP |
| `rule_based` | rule [PROP] | (2,1,1) | §4.5 |
| `q_learning` | RL | (2,1,1) | `QLearningAgent(spec_example_config())` |
| `dyna_q_n0`, `dyna_q_n5`, `dyna_q_n20`, `dyna_q_n100` | RL | (2,1,1) | `DynaQAgent`, LAST_OBSERVATION, n = 0, 5, 20, 100 |
| `dyna_q_all_n100` | RL, optional | (2,1,1) | ALL_OUTCOMES, n = 100; only with `--include-all-model` (not in the default run) |

n = 100 is the spec Fig. 4 / Tsiakas setting (experimental, not an optimum); 5 and 20 are
experimental intermediate values. `dyna_q_n0` must equal `q_learning` exactly (DEV-007 AC-7): it is a
built-in correctness check, not a separate result. `fixed_easiest` / `fixed_hardest` are the ends of the
difficulty index (0 and 1), useful as reference points for H2; they are not candidate treatments.

### 4.5 Rule-based baseline (pre-registered) [PROP], thresholds [SIM]
Observation-only, deterministic, no state beyond the current difficulty, no randomness.

At a decision after set t the runner has just observed set t. Important property of the runner: a
decision only exists after a COMPLETED set (a quit ends the session), so "decrease after a quit" can
never fire within a session; completion is always 1 at decision time. The rule therefore uses accuracy:

    A = target_accuracy of the last played set   (never None at a decision, because m = R >= 1)
    if A >= a_up:    try the HARDER order:  INCREASE_ANGLE, INCREASE_REPS, DECREASE_ZONE
    elif A < a_down: try the EASIER order:  INCREASE_ZONE, DECREASE_REPS, DECREASE_ANGLE
    else:            KEEP
    "try": return the first action of the order that is allowed in the selection mask; if none, KEEP.

- `a_up = 0.9`, `a_down = 0.6` [SIM]: these reuse the existing [SIM] placeholder band of
  `simulation_example_challenge_config()` (band [0.6, 0.9]); no new number is introduced. They are a
  simulated baseline's settings, NOT a clinical success target, NOT approved, and fixed before any run.
  Consequence to state in the results: the rule targets the same accuracy band as the challenge term.
- Orders [PROP]: the easier order is the reverse of the harder order (undo the most recent kind of
  increase first); arbitrary but fixed, not tuned.
- Uses the same selection mask as the agents (`MaskMode.PERMITTED`) and goes through `gate.review`.
- Fail loudly: an observation that is not completed or has `target_accuracy is None` at a decision
  raises `ValueError` (cannot happen under the runner; guards misuse).
- Validation of `RuleConfig`: thresholds real, finite, `0 <= a_down <= a_up <= 1`; each order has 3
  distinct actions, one per dimension, all with `difficulty_direction` +1 (harder) or -1 (easier).

### 4.6 Metrics (pre-registered definitions)
**Difficulty index [PROP]** (descriptive, equal weights, no clinical meaning). For state s with level
`l_d` and level count `n_d` per dimension d:

    h_d(s) = l_d / (n_d - 1)          if HARDER_DIRECTION[d] = +1
    h_d(s) = (n_d - 1 - l_d)/(n_d - 1) if HARDER_DIRECTION[d] = -1      (h_d = 0 if n_d = 1)
    D(s) = (h_angle + h_zone + h_reps) / 3  in [0, 1]

Checks: D(0,2,0) = 0, D(4,0,3) = 1, D(2,1,1) = (1/2 + 1/2 + 1/3)/3 = 4/9 ≈ 0.4444.

**Session metrics** (from one `EpisodeLog` L with initial state s_1; "adapted sets" are sets 2..J,
the sets whose difficulty a policy chose; their observations are `step.observation`, their states
`step.next_state`; set 1 is identical for all methods starting at (2,1,1) and is not stored by the
runner):
- J = 1 + len(L.steps); completed = steps non-empty and last outcome SESSION_COMPLETED;
  quit = first_set_quit or last outcome PATIENT_QUIT; safety_stop = last outcome SAFETY_STOP (always 0,
  no stopping rule exists).
- Over adapted sets j: m_j, R_j, A_j, Q_j; hits = Σ A_j m_j, reps = Σ m_j, required = Σ R_j,
  quality_sum = Σ Q_j m_j (A_j, Q_j are None exactly when m_j = 0 and then contribute 0 with m_j = 0).
- Difficulty: D(s_j) and physical settings (angle deg, tolerance deg, required reps) per adapted set;
  final state = last `next_state`, or s_1 for a first-set quit.
- Adjustments: count of executed actions != KEEP; harder = count with `difficulty_direction` +1, easier
  = count with -1, net = Σ direction; overrides = count of `overridden`.
- Rewards: `return_w = fsum(r_t)` and `disc_return_w = fsum(gamma^(t-1) r_t)`, t = 1..len(steps),
  gamma = 0.9 (the agents' discount), for w in {default, challenge}, each r_t recomputed with
  `reward_for_step(step.observation, step.reward_outcome, config_w)`. A first-set quit has return 0
  (the runner applies no reward without a decision; documented asymmetry, identical across methods
  starting at (2,1,1)).

**Run metrics** (aggregate over the K sessions of one evaluation; empty CSV cell if undefined):
completion_rate = mean(completed); quit_rate = mean(quit); first_set_quit_rate; mean_sets_played;
accuracy = Σ hits / Σ reps (pooled, rep-weighted); quality = Σ quality_sum / Σ reps;
rep_completion = Σ reps / Σ required over adapted sets; mean_difficulty_index = mean of D over all
adapted sets of all sessions; mean_angle_level, mean_zone_level, mean_reps_level and mean_angle_deg,
mean_tolerance_deg, mean_required_reps over the same sets; final_difficulty_index_mean,
final_angle_deg_mean, final_tolerance_deg_mean, final_reps_mean over sessions; modal_final_state
(ties: lexicographically smallest tuple); adjustments_per_session, harder_per_session,
easier_per_session, net_direction_per_session; overrides_total; return_default_mean,
return_challenge_mean, disc_return_default_mean, disc_return_challenge_mean.

**Reward-independent primary measures:** completion_rate (and quit_rate), accuracy, quality,
mean_difficulty_index (with per-dimension levels), rep_completion. Reward columns are secondary.

**Learning and stability (RL runs):**
- Checkpoint curve M_c = disc_return_mean under the TRAINING reward at checkpoint c (the agents'
  objective; RQ-12). AUC = mean of M_c over c = c_int, 2 c_int, ..., E (checkpoint 0 excluded).
- policy_change_fraction(c) = (1/60) Σ_s [π_c(s) ≠ π_{c-1}(s)], with π_c = `agent.greedy_policy(
  mask_table(space, gate, SafetyContext(1), PERMITTED))`; stability = mean over checkpoints with c > E/2.
- greedy_path(c): the N states of the difficulty-only greedy path from s_1 (masks at completed_sets = t),
  written as `2.1.1>2.1.2>...`; greedy_path_changed(c).
- path_agreement (per method, profile, reward) = share of replicates whose final greedy path equals the
  modal one; across-replicate std of every final metric.
- Counters: real_steps (learn calls), real_sets_played (Σ J over training sessions), planning_updates,
  pairs_updated (entries with update count > 0), final_epsilon. Compute cost: wall-clock seconds in
  `timing.csv` only; planning_updates is the deterministic cost proxy.
- Training-phase (behaviour, on-policy, mostly exploratory) per block of c_int episodes from the
  `TrainingLog`: mean training reward per session, completion, quit and first-set-quit rates,
  mean_difficulty_index of adapted sets, adjustments, overrides, epsilon at block end, real steps and
  planning updates in the block.

**Statistics:** the unit of analysis is the replicate. For each (method, profile, reward condition,
metric): n (replicates with a defined value), mean, std (ddof = 1; empty if n < 2), and a 95% percentile
bootstrap CI of the mean: `idx = rng.integers(0, n, size=(B, n)); means = v[idx].mean(axis=1);
low, high = np.quantile(means, [0.025, 0.975])`. Paired differences between methods (or reward
conditions) are taken per replicate (same training seed and same evaluation sessions) and bootstrapped
the same way. The bootstrap generator is `default_rng(seed_sequence(master, 3, method_idx,
comparator_idx + 1 or 0, profile_idx, reward_idx, metric_idx))` with indices into fixed ordered lists,
so results do not depend on loop order. n = 1 gives (v, v); constant values give a degenerate CI.
Caveat to state: percentile CIs with 10 replicates are approximate; no multiple-comparison correction;
verdicts are descriptive.

**Verdict of one paired difference:** `positive` if ci_low > 0, `negative` if ci_high < 0, otherwise
`inconclusive` (an all-zero difference is inconclusive).

### 4.7 Outputs (all under `--out-dir`, default `results/dev008/`, git-ignored)
Every CSV: UTF-8, `\n` line endings, `csv` module, first column `label` = `SYNTHETIC_NON_CLINICAL`,
floats as `repr(float(x))`, missing values as empty cells, rows sorted by (method order, profile order,
reward order, replicate, checkpoint/block). Column lists are module constants and are documented in
`docs/EXPERIMENTS.md`.

| File | One row per | Key columns (besides `label`) |
|------|-------------|-------------------------------|
| `eval_runs.csv` | (method, profile, reward_condition, replicate) | method, method_kind, planning_steps, model_kind, profile, reward_condition, replicate, training_seed, episodes_trained, eval_session_index, sessions, all run metrics of §4.6, auc_disc_return, stability_policy_change, final greedy_path, real_steps, real_sets_played, planning_updates, pairs_updated, final_epsilon |
| `checkpoints.csv` | (method ∈ RL ∪ {fixed_start, rule_based}, profile, reward, replicate, checkpoint) | checkpoint_episode, patient_session_index, sessions, completion_rate, quit_rate, accuracy, quality, mean_difficulty_index, return_*_mean, disc_return_*_mean, policy_change_fraction, greedy_path, greedy_path_changed, real_steps_cum, planning_updates_cum, epsilon |
| `training_blocks.csv` | (RL method, profile, reward, replicate, block) | block_start, block_end, the training-phase metrics of §4.6 |
| `summary.csv` | (method, profile, reward_condition, metric) | n, mean, std, ci_low, ci_high |
| `hypotheses.csv` | one judged comparison | hypothesis, reward_condition, profile, method, comparator, metric, n, mean_diff, ci_low, ci_high, verdict |
| `summary.md` | | banner, configuration, per reward condition and profile: method table (completion, quit, accuracy, quality, D, disc return under the training reward: mean ± std [CI]); training-phase quit rate per method; H1-H3 verdict tables and overall verdicts; episodes-to-level (H1 secondary); caveats (§4.9) |
| `config.json` | | every parameter, seed, preset, method list, key scheme (`json.dumps(sort_keys=True, indent=2)`) |
| `README.txt` | | "SYNTHETIC, simulation-only, non-clinical" and a file list |
| `timing.csv` | (method, profile, reward, replicate) | train_seconds, checkpoint_seconds, eval_seconds; plus a total row. NOT deterministic, excluded from determinism checks |
| `svg/*.svg` | | §4.10 |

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

### 4.9 Mandatory caveats (summary.md, EXPERIMENTS.md, CLI end)
1. SYNTHETIC, simulation-only, non-clinical; conclusions hold for this simulator only (Spec §4.8 II).
2. High reward is not evidence of rehabilitation benefit; the default reward favours easy settings on
   this simulator (`RESEARCH_NOTES.md` §8.4); report D next to every reward number.
3. The challenge term encodes an unapproved target accuracy band; the rule baseline uses the same band.
4. Pairing is exact only for the first set of each evaluation session; not pathwise afterwards.
5. Q values are not compared across methods (Dyna-Q fixed point ≈ 39 vs real ≈ 13.3, §10.3-10.4).
6. Epsilon stays near 0.9 during training; training-phase metrics show exploratory behaviour.
7. Model A greedy policies are open-loop within a session; the set index is missing (non-Markov
   termination, `MDP_DESIGN.md` §6 R-1).
8. `gradually_improving` is evaluated at its session index; its capacity grows without bound.
9. 10 replicates; percentile bootstrap CIs are approximate; no multiple-comparison correction.

### 4.10 Charts (experiments/svg_plot.py, standard library only)
API (pure functions returning SVG text; `write_svg(path, text)` writes UTF-8 with `\n`):

    @dataclass(frozen=True) class Series: name: str; points: Sequence[tuple[float, float]];
        band: Sequence[tuple[float, float, float]] = (); dashed: bool = False   # band: (x, low, high)
    def line_chart(title, x_label, y_label, series, *, note=SYNTHETIC_NOTE, width=720, height=440) -> str
    @dataclass(frozen=True) class BarGroup: name: str; values: Sequence[float | None];
        intervals: Sequence[tuple[float, float] | None] = ()
    def bar_chart(title, y_label, categories, groups, *, note=SYNTHETIC_NOTE, width=..., height=...) -> str

Rules: root `<svg xmlns="http://www.w3.org/2000/svg" ...>` with a `<title>`; every text passed through
`xml.sax.saxutils.escape`; non-finite or None values are skipped (never written as `nan`/`inf`); a
constant or empty range is padded; coordinates formatted with fixed decimals (deterministic); a fixed
colour palette; the footer note "SYNTHETIC - simulation only - not clinical".

Charts written by the default run: `curve_return_<reward>_<profile>.svg` (12: checkpoint mean
disc return under the training reward, RL methods as mean lines with a CI band, fixed_start and
rule_based dashed), `curve_difficulty_<reward>_<profile>.svg` (12: mean D), and
`final_<metric>_<reward>.svg` bar charts for completion_rate, mean_difficulty_index, accuracy and
disc_return under the training reward (8). `--no-svg` skips them.

### 4.11 Public interfaces (new)
`backend/training/evaluation.py`:

    class EvaluationPolicy(Protocol):
        def propose(self, state: DifficultyState, mask: np.ndarray, last_observation: object,
                    context: SafetyContext) -> Action: ...
    class FixedPolicy:            # always KEEP
    class GreedyAgentPolicy:      # __init__(agent: QLearningAgent, space: StateSpace); uses greedy_action only
    def run_policy_episode(policy, patient, gate, config: TrainingConfig, episode: int) -> EpisodeLog
        # same timing, mask, gate review, make_transition, reward and StepRecord fields as run_episode;
        # no learning, no epsilon decay; StepRecord.epsilon = 0.0; last_observation = observation of set t
    def seed_sequence(master_seed: int, family: int, *keys: int) -> np.random.SeedSequence
    def training_seed(master_seed: int, profile_index: int, replicate: int) -> int
    def session_generator(master_seed: int, family: int, profile_index: int, replicate: int,
                          session: int) -> np.random.Generator
    def evaluate_policy(policy, profile: PatientProfile, gate, config: TrainingConfig, *, master_seed: int,
                        family: int, profile_index: int, replicate: int, sessions: int,
                        session_index: int) -> tuple[EpisodeLog, ...]
        # session k: SyntheticPatient(profile_at_session(profile, session_index),
        #            session_generator(master_seed, family, profile_index, replicate, k)); one episode each
    def greedy_path(agent, config, gate, space) -> tuple[DifficultyState, ...]   # N states, difficulty only

`backend/training/baselines.py`: `RuleConfig` (frozen, validated), `simulation_example_rule_config()`,
`RuleBasedPolicy(config)` implementing `EvaluationPolicy`.

`backend/simulation/profiles.py`: `profile_at_session(profile: PatientProfile, session_index: int) ->
PatientProfile` (int >= 0, bool rejected; returns `replace(profile, reach_capacity_deg=A0 + g * n)`).
Identifiers and comments must not contain "reward", "policy", "agent" or "q_table" (boundary test;
docstrings may). Behaviour of `SyntheticPatient` and the pinned digest test unchanged.

`experiments/analysis.py`: `difficulty_index`, `SessionMetrics`/`session_metrics(log, config,
reward_configs, gamma)`, `RunMetrics`/`aggregate(sessions)`, `bootstrap_ci(values, rng, resamples,
level=0.95)`, `paired_verdict`, `h3_verdict(delta_c_ci, delta_d_ci)`, `overall_verdict(cell_verdicts)`,
column constants. `experiments/run_experiments.py`: `ExperimentConfig` (frozen; `default_preset()`,
`quick_preset()`), `run_experiment(config, out_dir) -> Path`, `main(argv) -> int`.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/training/evaluation.py` | new | developer |
| `backend/training/baselines.py` | new | developer |
| `backend/training/__init__.py` | export the new names (docstring module list) | developer |
| `backend/simulation/profiles.py` | add `profile_at_session` only | developer |
| `experiments/analysis.py`, `experiments/run_experiments.py`, `experiments/svg_plot.py` | new | developer |
| `tests/test_evaluation_protocol.py`, `tests/test_rule_baseline.py`, `tests/test_experiment_analysis.py`, `tests/test_svg_plot.py`, `tests/test_run_experiments.py` | new | developer |
| `tests/test_package_boundaries.py` | add: no backend module imports `experiments`; `svg_plot` imports only the standard library (strengthen only) | developer |
| `docs/EXPERIMENTS.md` | new: protocol, schema, pre-registered hypotheses (verbatim from §4.8), commands, runtime, key results, limitations | developer |
| `docs/RESEARCH_NOTES.md` | new §11 (summary of findings, pointer to EXPERIMENTS.md), §7 pointer | developer |
| `docs/DECISIONS.md` | add D-040..D-044 as **Proposed** with rationale; no status change | developer |
| `docs/MDP_DESIGN.md` | Q-10 note: simulation baselines proposed in DEV-008 (status stays Partly answered) | developer |
| `docs/ROADMAP.md`, `README.md` | DEV-008 row; command | developer |
| `workflow/tasks/DEV-008/IMPLEMENTATION.md` | new | developer |
| `tests/review/test_dev008_independent.py`, `workflow/tasks/DEV-008/REVIEW.md` | new | reviewer |

NOT changed: `backend/rl/**`, `backend/training/runner.py`, `backend/reward/**`, `backend/safety/**`,
`backend/simulation/patient.py`, the profile values, `experiments/train_agent.py`,
`experiments/reward_curves.py`, `requirements.txt`, `pyproject.toml`, `learning/**` (EDU-002).

### Expected mathematical behaviour (invariants and edge cases)
- I-1: `run_policy_episode(GreedyAgentPolicy(a))` gives the same `EpisodeLog` as `run_episode` with a
  frozen test double (learn and decay no-ops, epsilon 0, select = greedy_action) on the same patient
  stream, field for field.
- I-2: evaluation leaves the agent unchanged: `q_table`, `update_counts`, `decay_count`, `real_steps`,
  `planning_updates`, Dyna-Q `observed_pairs` and model, and the exploration and planning generator
  states (`bit_generator.state`) are equal before and after.
- I-3: chunked training with checkpoint evaluations equals one `run_training` call of E episodes
  (Q, counts, epsilon, patient generator state, step records modulo the episode offset).
- I-4: untrained agent: greedy policy = KEEP in all 60 states; checkpoint-0 metrics = fixed_start's.
- I-5: `dyna_q_n0` rows = `q_learning` rows in every metric column of every CSV (only method name and
  planning settings differ); `planning_updates = n * real_steps` for every Dyna-Q run;
  `real_steps = Σ len(steps)` over training episodes.
- I-6: every executed action ∈ `gate.permitted_actions(state, context)`; overrides = 0 under PERMITTED.
- I-7: within a replicate, first-set-quit flags of session k are identical for all methods starting at
  (2,1,1); `fixed_start` D = 4/9 on every adapted set.
- I-8: rates in [0, 1]; D in [0, 1]; accuracy, quality in [0, 1] or empty; `ci_low <= mean <= ci_high`
  is NOT guaranteed by percentile bootstrap but `ci_low <= ci_high` is; n counts only defined values.
- I-9: `profile_at_session(p, 0) == p`; for g = 0 it returns an equal profile for any n; with
  sigma_day = 0 the session capacity of a fresh patient of `profile_at_session(p, n)` equals that of a
  patient of p after n `start_session` calls (A0 + g n).
- Edge cases: first-set quit (no steps: return 0, no adapted sets, final state s_1); all sessions
  first-set quits (accuracy, D empty; summary n smaller); fixed_hardest for `limited` (frequent quits);
  replicate count 1 (std empty, CI degenerate); a quit set with m = 0 (A, Q None).

## 5. Risks and dependencies
- Depends on DEV-006/DEV-007 code as reviewed; no change to it.
- Runtime may exceed the estimate (Python per-step overhead); pre-registered reduction order in §4.3.
- Duplicated loop in `run_policy_episode` could drift from `run_episode`: mitigated by I-1 test.
- Coupling of `profile_at_session` to the capacity formula: lives next to the formula, tested by I-9.
- Statistical weakness: 10 replicates, many cells, no correction: verdicts descriptive; stated.
- Evaluation sessions per checkpoint (20) are noisy; AUC averages 12 checkpoints.
- Interpretation risks: easy-bias, visit-count bias toward KEEP, open-loop greedy policies, non-Markov
  termination, ε ≈ 0.9; all named in §4.8-4.9 before results.
- Temptation to tune after seeing results: forbidden (AC-15); any rerun after a bug fix must be
  documented with the reason, and the pre-registered settings stay.
- CSV size: about 7 200 checkpoint rows and 7 200 training-block rows; small.

## 6. Decisions required (human approval)
Routine, reversible engineering choices within milestone 2 (the Orchestrator may approve them under the
gate-A delegation); none is a clinical value. New decision-log entries: D-040 protocol (train/eval
separation, frozen greedy evaluation, keyed per-session evaluation generators, evaluation at the patient's
session index), D-041 baselines (fixed and rule [PROP] with [SIM] thresholds), D-042 metrics and
statistics (reward-independent measures, difficulty index, replicate unit, bootstrap, pre-registered
verdict rules), D-043 code placement (evaluation in `backend/training`, analysis/CLI/SVG in
`experiments`, `profile_at_session` in the simulator package), D-044 gate choice for the default run
(level bounds only). All Proposed.

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| E-1 | Patient session index at evaluation | (a) n = c at checkpoints, n = E at the end, via `profile_at_session`; (b) n = 0 always (fixed benchmark patient) | (a): evaluates the patient the policy would face next; (b) would test `gradually_improving` policies on a patient they rarely trained on | mathematical / architectural (small simulator helper) |
| E-2 | Rule-baseline thresholds and orders | a_up 0.9, a_down 0.6 (reuse the [SIM] challenge band), harder order angle-reps-zone, easier = reverse | as stated; labelled [SIM]/[PROP], not clinical, fixed before any run | simulation setting (explicitly not clinical) |
| E-3 | Default gate | none (level bounds) vs SIM level-range | none, with `--safety level-range` as non-default sensitivity option | architectural (experiment config) |
| E-4 | Difficulty index | equal-weight normalised mean vs per-dimension only | equal-weight index for H2/H3 plus per-dimension levels and physical values reported | mathematical (descriptive) |
| E-5 | H3 verdict on (completion, D) | as §4.8 vs including accuracy/quality | (completion, D); accuracy/quality descriptive | mathematical (analysis convention) |
| E-6 | Grid sizes | §4.3 table | as stated (≈ 4-5 min) | engineering |
| E-7 | ALL_OUTCOMES model in the default run | opt-in vs default | opt-in (`--include-all-model`) to keep runtime | engineering |

No blocker. Clinical items stay open: no threshold, success band or difficulty target produced here is
approved; all remain `TBD, requires validation`.

## 7. Acceptance criteria
- AC-1 (placement and boundaries): new files as in §4.11; `backend.rl`, `runner.py`, reward, safety,
  `patient.py` and the profile values unchanged; no backend module imports `experiments`;
  `experiments/svg_plot.py` imports only the standard library; existing tests pass unchanged; no new
  dependency.
- AC-2 (rule baseline): implements §4.5 exactly. Scripted tests: A = 0.95 at (2,1,1) gives
  INCREASE_ANGLE; at angle level 4 gives INCREASE_REPS; with angle and reps at max gives DECREASE_ZONE;
  with all three blocked (mask or bounds) gives KEEP; A = 0.9 harder, A = 0.8999 KEEP, A = 0.6 KEEP,
  A = 0.5999 INCREASE_ZONE; easier order with blocked entries falls through; a mask that excludes the
  first choice is respected; incomplete observation or `None` accuracy raises ValueError; `RuleConfig`
  validation (bool, NaN, a_down > a_up, out of [0, 1], wrong direction, duplicate dimension) raises; no
  generator is used; only observable fields are read.
- AC-3 (policy episode): I-1 equivalence with `run_episode`; `FixedPolicy` stays at the initial state;
  I-6 for every policy over all profiles.
- AC-4 (frozen evaluation): I-2, plus a spy agent whose `learn`, `select_action`, `decay_epsilon`, `plan`
  raise if called during evaluation.
- AC-5 (checkpoints do not perturb training): I-3.
- AC-6 (evaluation streams, R-2): `session_generator` gives the same stream for the same key and a
  different one when any key component changes; independent of method, reward condition and loop order;
  I-7 via a recording patient (identical set-1 observations of session k across FixedPolicy,
  RuleBasedPolicy and GreedyAgentPolicy); I-9 for `profile_at_session`; the docs state that pairing is
  exact only for the first set.
- AC-7 (untrained = fixed_start): I-4 in the quick-mode CSVs.
- AC-8 (n = 0 and counters): I-5 in the quick-mode CSVs.
- AC-9 (metrics): `difficulty_index` values of §4.6; `session_metrics` matches a hand-computed oracle on
  hand-built logs (completed, patient quit mid-session, first-set quit, a quit set with m = 0); both
  reward columns equal `reward_for_step` recomputation; discounted return formula; pooled accuracy and
  quality; empty cells for undefined values.
- AC-10 (statistics and verdicts): `bootstrap_ci` deterministic for a fixed generator, degenerate for
  constant values and n = 1, NaN/None dropped with the right n, `ci_low <= ci_high`; `paired_verdict`,
  `h3_verdict` (all 9 combinations of better/worse/neither for C and D) and `overall_verdict` (majority
  rule with the "none opposite" condition) match §4.8 on constructed inputs.
- AC-11 (outputs and schema): the quick run writes every file of §4.7; CSV headers equal the documented
  column constants exactly; every row has `label = SYNTHETIC_NON_CLINICAL`; row counts equal methods ×
  profiles × rewards × replicates (× checkpoints or blocks); `summary.md` contains the banner and the 9
  caveats of §4.9; `config.json` parses and records every parameter.
- AC-12 (SVG): every written SVG parses with `xml.etree.ElementTree`, root is the SVG namespace, a title
  containing `&` and `<` is escaped, NaN/None/inf values produce no `nan`/`inf` text, constant and empty
  series do not raise, the synthetic note is present; the default run writes 32 charts (12 + 12 + 8).
- AC-13 (determinism): two quick runs into different directories are byte-identical for every file
  except `timing.csv`; rows of a profile are identical when run alone or together with another profile.
- AC-14 (CLI and runtime): `.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir
  <tmp>` exits 0; the default command was run once by the Developer; its measured runtime and machine
  note are recorded in IMPLEMENTATION.md and `docs/EXPERIMENTS.md`; any reduction follows §4.3.
- AC-15 (pre-registration and honesty): protocol, methods, rule settings, metrics, hypotheses, verdict
  rules and grid sizes are as in this plan; `docs/EXPERIMENTS.md` reproduces §4.8 verbatim and marks it
  as written before the run; no simulator or reward value changed (`git diff` of `profiles.py` shows only
  the added function; the pinned digest test passes); negative and inconclusive verdicts are reported as
  they are.
- AC-16 (docs): `docs/EXPERIMENTS.md` (protocol, schema of every CSV column, commands, runtime, key
  numbers of the default run with seed 2026: per reward condition and profile the completion rate, D and
  disc return of every method, H1-H3 verdict counts, the sanity checks), RESEARCH_NOTES §11, D-040..D-044
  Proposed (no other status changed), MDP_DESIGN Q-10 note, ROADMAP, README; everything labelled
  synthetic and non-clinical; no invented reference or clinical value.
- AC-17 (suite): `.venv/Scripts/python.exe -m pytest` passes with warnings as errors; the quick-mode
  tests keep the suite's added time small (target < 30 s for the new tests).

## 8. Test strategy
- Developer tests:
  - `tests/test_rule_baseline.py`: AC-2 with hand-made observation objects (a small frozen dataclass with
    the observable fields) and hand-made masks.
  - `tests/test_evaluation_protocol.py`: AC-3..AC-6 with real agents trained for a few episodes on
    `intermediate`, `limited` and `fatigue_sensitive` (quits occur), seeds fixed; I-1 with a test-only
    frozen adapter; I-3 with 50 episodes in chunks of 10; I-9 with a sigma_day = 0 variant and a ratio
    check against the first normal draw of an equally seeded generator.
  - `tests/test_experiment_analysis.py`: AC-9, AC-10 on constructed logs and arrays (property checks, no
    fragile values except the hand oracle).
  - `tests/test_svg_plot.py`: AC-12.
  - `tests/test_run_experiments.py`: one module-scoped quick run (fixture, `tmp_path_factory`) reused by
    the schema, sanity (AC-7, AC-8, I-6, I-7) and content tests; a second quick run for AC-13; a
    single-profile run for the subset check; CLI `main([...])` exit code. No test writes to `results/`.
  - `tests/test_package_boundaries.py`: the two new rules.
- Independent reviewer tests (`tests/review/test_dev008_independent.py`): an independent oracle that
  recomputes one run's evaluation metrics from its own loop over the patient (without
  `run_policy_episode`) and compares; independent re-derivation of the key scheme; a spy proving no
  learning during evaluation; recomputation of a few `summary.csv` and `hypotheses.csv` rows from
  `eval_runs.csv`; check that `docs/EXPERIMENTS.md` numbers match a fresh default run (or the quick run
  for structure) and that the hypotheses text equals PLAN §4.8; SVG well-formedness of all files.
- Parallel test design: yes. The Developer owns `tests/test_*.py` listed above; the Reviewer owns only
  `tests/review/test_dev008_independent.py`.

## 9. Deferred (out of scope)
- Per-set patient generators for deeper pairing (simulator API change).
- Refactoring `experiments/reward_curves.py` onto `svg_plot.py`.
- Hyper-parameter search, longer training (Tsiakas used 30 000 interactions), other epsilon schedules.
- `MaskMode.VALID` studies (Q-6), safety-stop rules (Q-16), the level-range gate as a pre-registered
  condition, Model B, a set index in the state, Dyna-Q+ / prioritized sweeping / model forgetting.
- Per-session CSV output; multiprocessing; statistical corrections beyond descriptive verdicts.
- Owner learning material (`learning/`): EDU-002.

## 10. Developer handoff prompt
```
Task ID: DEV-008 (experiments and evaluation), milestone 2. Implementation step.
Input files: workflow/tasks/DEV-008/TASK.md, workflow/tasks/DEV-008/PLAN.md (this plan, the
  pre-registration), backend/training/runner.py, backend/rl/q_learning.py, backend/rl/dyna_q.py,
  backend/rl/spaces.py, backend/reward/set_reward.py, backend/safety/*, backend/simulation/*,
  backend/core/*, experiments/train_agent.py, tests/test_package_boundaries.py,
  docs/RESEARCH_NOTES.md §6, §8-§10, docs/MDP_DESIGN.md, docs/DECISIONS.md.
Approved decisions: D-016..D-019 only. D-020..D-039 are Proposed (experimental simulation baseline).
  RD-1 (Orchestrator): default and challenge reward side by side. Plan items E-1..E-7 as approved by
  the Orchestrator (check TASK.md approvals log); if any was changed, follow the change.
Expected outputs: the files of PLAN §4.11 "Files to create or change"; one default run with seed 2026
  into results/dev008/ (git-ignored); docs/EXPERIMENTS.md with the key numbers;
  workflow/tasks/DEV-008/IMPLEMENTATION.md (Cycle 1) with files, test results, measured runtimes,
  deviations, git status.
Scope restrictions: do not modify backend/rl/**, backend/training/runner.py, backend/reward/**,
  backend/safety/**, backend/simulation/patient.py, profile values, experiments/train_agent.py,
  experiments/reward_curves.py, requirements.txt, pyproject.toml, learning/**, tests/review/**, any
  decision status. In profiles.py only add profile_at_session (identifiers and comments must not
  contain reward/policy/agent/q_table). No new dependency (SVG with the standard library; no matplotlib).
  No commit, no push.
Acceptance criteria: PLAN §7, AC-1..AC-17.
Instructions:
  1. Implement in this order: profile_at_session + test; evaluation.py (policies, run_policy_episode
     mirroring run_episode exactly but without learn/decay, keyed generators, evaluate_policy,
     greedy_path); baselines.py; analysis.py; svg_plot.py; run_experiments.py (presets, CLI:
     `-m experiments.run_experiments [--quick] [--seed 2026] [--out-dir results/dev008]
     [--profiles ...] [--include-all-model] [--safety none|level-range] [--no-svg]`).
  2. Evaluation must call only greedy_action/greedy_policy on agents, never select_action, learn,
     decay_epsilon or plan. Train in chunks of c_int episodes with run_training on the same agent and
     patient; renumber episodes with the offset.
  3. Use the exact key scheme, metric definitions, statistics and verdict rules of §4.3, §4.6, §4.8.
     Write floats with repr(float(x)), empty cells for undefined values, `label` column first.
  4. Write all tests of §8 before the default run; the quick mode must be what the tests use.
  5. Run the full suite, then run the default command ONCE:
     `.venv\Scripts\python.exe -m experiments.run_experiments --seed 2026 --out-dir results/dev008`.
     Record the measured runtime. If it exceeds 10 min, apply only the §4.3 reduction order (runtime
     reasons only) and document it.
  6. Pre-registration: do NOT change hypotheses, thresholds, rule orders, metric definitions, grid
     sizes, the simulator or the reward after seeing results. If a bug forces a rerun, document the bug,
     the fix and that settings were unchanged.
  7. Write docs/EXPERIMENTS.md: copy §4.8 verbatim under "Pre-registered hypotheses (written before
     the run, PLAN.md 2026-12-05)", then the results, verdict counts and sanity checks, including
     negative and inconclusive results, and the 9 caveats of §4.9. Add RESEARCH_NOTES §11, D-040..D-044
     (Proposed, with context/alternatives/rationale), the MDP_DESIGN Q-10 note, ROADMAP, README.
  8. Run `.venv/Scripts/python.exe -m pytest` again; report results, git status and open questions.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-008 (experiments and evaluation), milestone 2. Review step, Cycle 1 (max 2 cycles).
Input files: workflow/tasks/DEV-008/TASK.md, PLAN.md, IMPLEMENTATION.md; the new and changed files of
  PLAN §4.11; docs/EXPERIMENTS.md, RESEARCH_NOTES §11, DECISIONS D-040..D-044; results/dev008/
  (git-ignored outputs of the Developer's default run, if present).
Approved decisions: D-016..D-019 only; D-020..D-044 Proposed. RD-1 (both rewards side by side).
  Plan items E-1..E-7 as recorded in TASK.md.
Expected outputs: tests/review/test_dev008_independent.py; workflow/tasks/DEV-008/REVIEW.md (Cycle 1)
  with an AC table (AC-1..AC-17), findings with severity, verdict APPROVED / CHANGES_REQUIRED / BLOCKED.
Scope restrictions: write only those two files. Do not edit production code, docs or other tests.
Acceptance criteria: PLAN §7.
Instructions:
  1. Verify the protocol: frozen evaluation (spy agent: learn/select_action/decay_epsilon/plan must not
     be called; generator states unchanged), chunked training = one-shot training, the key scheme
     re-derived independently, set-1 pairing across methods and the honest R-2 statement.
  2. Write an independent oracle for one (method, profile, replicate) evaluation that plays the patient
     itself (own loop, own metric code) and compare with eval_runs.csv of a quick run.
  3. Check the sanity invariants in the CSVs: dyna_q_n0 = q_learning, checkpoint 0 = fixed_start,
     overrides 0, planning_updates = n * real_steps, equal first-set-quit rates.
  4. Recompute several summary.csv and hypotheses.csv rows (bootstrap with the documented generator
     key) and the overall verdicts from the majority rule.
  5. Check pre-registration integrity: EXPERIMENTS.md hypotheses equal PLAN §4.8; rule thresholds 0.6
     and 0.9; grid sizes; no change to the simulator profile values, reward configs, backend/rl or
     runner.py (git diff; pinned simulator digest test passes).
  6. Check honesty: every negative or inconclusive verdict in results/dev008/hypotheses.csv appears in
     the docs; the 9 caveats are present; nothing is presented as clinical; no invented reference.
     Spot-check the documented key numbers against results/dev008 (or re-run the default command if
     time permits, about 4-5 min).
  7. Parse every SVG with ElementTree; run the quick mode twice and compare bytes except timing.csv.
  8. Run `.venv/Scripts/python.exe -m pytest` (full suite, warnings as errors) and report the counts.
```
