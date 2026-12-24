# DEV-009: Plan

Author: Planner · Revision: 1 · Date: 2026-12-07

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-009/TASK.md` | yes | Summary of Phase 3; scope, restrictions |
| `workflow/tasks/QA-002/TASK.md` appendix, PHASE 3 (l.317-378) | yes, in full | Verbatim brief; governs |
| `docs/REWARD_RESEARCH.md` §6, §7, §8 (C1-C4), §9; §10 headings only | yes | Equations, parameters, Markov status. Document APPROVED by review (per Orchestrator) |
| `workflow/tasks/RES-003/TASK.md`, `IMPLEMENTATION.md` | as quoted in the handoff | C1-C4 accepted as experimental non-default, Proposed. Deviations: C3 uses lambda_up*max(0,dD); C2 reference = first set of the session; C4 terminal potential 0, SAFETY_STOP non-terminal |
| `backend/reward/set_reward.py`, `__init__.py` | yes | Default `reward_for_step(observation, outcome, config) -> RewardBreakdown`; the package imports nothing from `backend` |
| `backend/training/runner.py` l.58-90, 130-160, 262-402 | yes | Reward computed at l.320; s, executed action, s', previous observation are all in scope there |
| `backend/training/evaluation.py` l.110-179 | yes | Duplicates the loop; computes the reward at l.153. Must stay consistent with the runner |
| `backend/core/difficulty.py` | yes | `DifficultyState`, `DifficultyConfig`; no difficulty index in core |
| `experiments/analysis.py` l.37-63 | yes | `difficulty_index(state, config)` lives in `experiments/` (backend must not import `experiments`, D-043, tested). `REWARD_NAMES = ("default", "challenge")` |
| `experiments/train_agent.py` (build_reward l.129, CLI l.275-331), `experiments/run_experiments.py` (training_config l.253, CLI l.1000-1007) | yes | Places for the strategy flag |
| `tests/test_package_boundaries.py` l.19-32, 91-120 | yes | `backend.reward` imports nothing from `backend`; its source must not mention hidden simulator state; `backend.core` must not import `backend.reward` |
| `docs/DECISIONS.md` rows D-040..D-045 | partly | D-045 is the latest I saw; D-048 is the id reserved by the Orchestrator for this task. D-046/D-047 not read, not relied on |
| `CLAUDE.md` | yes | Separation of concerns, [SIM]/TBD rule, no new dependency |
| `references/extracted/project_specification.txt` | not re-read | Only relied on through REWARD_RESEARCH.md citations (EQ9, Tsiakas §4.4, §3.8 II) |
| Scratch baseline `m3_before\` | not read (no shell) | Used by the Developer for AC-3 |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | At least three distinct configurable experimental reward strategies, alongside (not replacing) the default; the default stays the production-facing default | QA-002 appendix PHASE 3 "Objective", "Design" | Approved (owner brief, 2026-12-06) |
| R-2 | Each strategy exposes: input contract, configurable coefficients, reward breakdown, documented formula, explicit assumptions, determinism, validation of configuration and input ranges | PHASE 3 "Design" | Approved (brief) |
| R-3 | Reward separate from safety, action selection, hidden simulator variables, clinical decisions; reward cannot override safety; no access to latent ability or fatigue | PHASE 3 "Design" | Approved (brief) |
| R-4 | Historical reward: identify the extra context and the Markov implications | PHASE 3; REWARD_RESEARCH §7 | Approved (brief) |
| R-5 | No policy-invariance claim unless the assumptions hold | PHASE 3; REWARD_RESEARCH §6 | Approved (brief) |
| R-6 | Required tests: worked examples, boundaries, missing observations, invalid config, numeric stability, decomposition, determinism, no hidden-state access, baseline unchanged, safety and episode semantics unchanged | PHASE 3 "Required tests" | Approved (brief) |
| R-7 | Default reward, Q-Learning, Dyna-Q (n=0 = Q-Learning), masking, safety, simulator, seeds and recorded milestone-2 results unchanged | DEV-009 TASK.md "Restrictions" | Approved (brief) |
| R-8 | Candidates C1-C4: equations, parameters, Markov status | REWARD_RESEARCH §8 | Proposed (RES-003 gate: experimental, non-default) |
| R-9 | C2 is non-Markov under Model A and is descriptive only; no state-space change (HD-2) | REWARD_RESEARCH §7; RES-003 gate | Proposed |
| R-10 | All coefficients are [SIM], "TBD - requires validation"; theta_A is a clinical threshold (HD-3/HD-4 stay TBD) | REWARD_RESEARCH §8, RES-003 gate | Preliminary, human validation pending |
| R-11 | No new dependency; Python 3.11; type hints, docstrings; deterministic; warnings are errors | CLAUDE.md §5, §6 | Approved |
| R-12 | `backend.reward` imports nothing from `backend` and its source never names hidden simulator state | `tests/test_package_boundaries.py` | Approved (existing test) |

No clinical claim about "good" difficulty is made anywhere: strategies describe what is paid for in the simulator, not what is therapeutically right.

## 3. Current state of the code
- `backend/reward/set_reward.py`: one reward, `reward_for_step(observation, outcome, config) -> RewardBreakdown` with components accuracy, movement_quality, time, completion, session_completion_bonus, challenge, quit_penalty, total (fsum). It validates strictly (raises, never clamps). The package imports nothing from `backend` (boundary test) and must not name hidden simulator state in code, comments or messages.
- `backend/training/runner.py`: `TrainingConfig(difficulty, reward: RewardConfig, initial_state, sets_per_session, episodes, mask_mode, epsilon_decay_trigger)`. `run_episode` computes `reward = reward_for_step(observation, outcome, config.reward).total` (l.320). At that point it holds `state` (s), `executed`, `next_state` (s'), `observation` (o'), and set 1's observation (`first`). Previous observations are not kept, and nothing but `observation` is passed to the reward. The agent's `learn` receives the executed action (D-037).
- `backend/training/evaluation.py`: `run_frozen_episode` repeats the loop (l.153) with the same reward call. It already tracks `last_observation`.
- `difficulty_index(state, config)` (equal-weight D in [0,1], D-042) is in `experiments/analysis.py`. A strategy that needs D(s), D(s') must get it from `backend`, but `backend` may not import `experiments`. So D must be made available in `backend.core` (see step 1). The move must keep the function body, so every D value stays bit-identical.
- `experiments/analysis.py` re-scores logs with `reward_for_step` for the two named reward configurations ("default", "challenge") and `REWARD_NAMES` drives the whole pre-registered `run_experiments` output (tables, bootstrap keys). These stay untouched: strategies are NOT new members of `REWARD_NAMES`.
- The learner's discount: `DISCOUNT` (analysis.py), and `q_config.discount` in `train_agent`. The `LearningAgent` protocol does not expose gamma.
- Working tree: QA-002 edits `q_learning.py`, `episode.py`, `baselines.py`, `run_experiments.py` (typing only). DEV-009 starts after QA-002 closes; DEV-009 edits `run_experiments.py` and `runner.py` and must start from the closed state. DEV-012 later extracts `backend/training/steps.py` from the runner, so DEV-009 keeps its runner edit to one helper call plus one reference variable (see step 5).

## 4. Design and implementation steps

**Strategies chosen: all four of C1-C4** (REWARD_RESEARCH §8). Why: C1 (difficulty-weighted success) and C3 (safe progression) are Markov under Model A and are the two candidates that can change the optimal policy, so they are the real experimental alternatives. C2 (gated improvement) realises the brief's "performance-improvement reward" and is the only history-dependent one, labelled descriptive-only (HD-2). C4 (potential-based shaping) is the brief's item 4 and the validation control: its assumptions are stated and testable on an idealised MDP, and it must not change the optimal policy. The brief requires at least three, so C1, C3, C4 form the minimum. C2 is the one to drop if the Orchestrator needs to cut scope; the interface still carries `reference` so that it can be added later.

Internal names: `difficulty_weighted` (C1), `gated_improvement` (C2), `safe_progression` (C3), `potential_shaping` (C4), and `default` (no strategy, the legacy code path).

1. **Difficulty index into `backend.core`.** Move the body of `difficulty_index(state, config)` unchanged from `experiments/analysis.py` to `backend/core/difficulty.py` (with `DIMENSIONS` and `HARDER_DIRECTION` if they are not already in core; check where analysis.py imports them from). `experiments/analysis.py` imports it from core under the same name, so existing callers and tests keep working and every D value stays bit-identical (test: equality on all 60 states).
2. **`backend/reward/strategies.py`** (new; imports only the standard library and `backend.reward.set_reward`; never names hidden simulator state, which the existing boundary test enforces):
   - `RewardContext` (frozen): `observation` (o', the observable fields only), `outcome: RewardOutcome`, `difficulty_before: float` (D(s)), `difficulty_after: float` (D(s'), computed from the EXECUTED action's next state), `reference: float | None` (history; only C2 reads it). `__post_init__` validates types, finite values in [0, 1], enum.
   - `StrategyBreakdown` (frozen): `strategy: str`, `base: RewardBreakdown` (the unchanged default breakdown of the same step), `components: tuple[tuple[str, float], ...]` (named additive terms whose `math.fsum` is `total`), `total: float`, `uses_history: bool`, `missing` (copied from `base`).
   - `RewardStrategy` protocol: `name`, `uses_history`, `base: RewardConfig`, `reward(context) -> StrategyBreakdown`, `initial_reference(first_observation) -> float | None`, `next_reference(reference, observation) -> float | None`. History-free strategies return `None` from both reference methods.
   - Four frozen dataclasses with validation in `__post_init__` (`_config_real` from `set_reward`): `DifficultyWeightedReward(base, kappa=1.0)`, `GatedImprovementReward(base, weight=1.0, clip=0.5, beta=0.5, mode=ImprovementReference.PREVIOUS)`, `SafeProgressionReward(base, up_weight=1.0, fail_weight=2.0, accuracy_threshold=0.6)`, `PotentialShapingReward(base, discount, potential_weight=1.0)` (no default for `discount`: it must equal the learner's gamma, so the caller states it). Defaults are the REWARD_RESEARCH §8 values, each marked [SIM], "TBD - requires validation" in the docstring.
   - A registry: `STRATEGY_NAMES`, `make_strategy(name, base, *, discount=None, **params)` returns `None` for `"default"` and a strategy otherwise. Unknown name raises `ValueError`; `discount` is required for `potential_shaping` and rejected as meaningless otherwise only if given (document the choice; do not silently ignore).
   - `DefaultStrategyReward` (the identity strategy, `total == reward_for_step(...).total`) is provided for interface tests and for the uniform breakdown only. The runner never uses it for the default path.
   - Export the public names from `backend/reward/__init__.py`.
3. **`backend/training/reward_dispatch.py`** (new, small): `initial_reference(config, first_observation)`, `step_reward(config, *, observation, outcome, state, next_state, reference) -> float`, `advance_reference(config, reference, observation)`. If `config.reward_strategy is None`: `step_reward` returns exactly `reward_for_step(observation, outcome, config.reward).total` (the same expression as today), the two reference functions return `None`. Otherwise it computes D(s), D(s') with the core `difficulty_index`, builds a `RewardContext` and returns `strategy.reward(context).total`. This module is the only place where `backend.core` types meet the reward; `backend.reward` stays free of them.
4. **`TrainingConfig`**: add the last field `reward_strategy: RewardStrategy | None = None`. Validate type, and require `reward_strategy.base == reward` (one source of base weights, no silent mismatch).
5. **Runner (minimal edit; DEV-012 will extract `steps.py` later, so the diff is three small hunks and nothing else is restructured)**: in `run_episode`, (a) after the first-set quit check: `reference = initial_reference(config, first.observation)`; (b) replace the reward line by `reward = step_reward(config, observation=observation, outcome=outcome, state=state, next_state=next_state, reference=reference)`, where `state` is s, `next_state` is built from `executed`; (c) after the agent update: `reference = advance_reference(config, reference, observation)`. `StepRecord` is NOT changed (no new field), so logs compare and serialise as before. In `run_training`, if the strategy has a `discount` and the agent exposes its discount (`agent.config.discount`; verify what `DynaQAgent` exposes), raise `ValueError` on a mismatch. If the agent exposes none, the check is skipped and documented.
6. **`backend/training/evaluation.py`**: the same three hunks in `run_frozen_episode` (it already keeps `last_observation`), so evaluation uses the training reward consistently. A test checks that the frozen loop and the training loop give equal rewards for equal trajectories under a non-default strategy (extends the existing equivalence test idea).
7. **CLI.** `experiments/train_agent.py`: `--reward-strategy {default,difficulty_weighted,gated_improvement,safe_progression,potential_shaping}` default `default`. For `default` nothing is built and nothing is printed (byte-identical output); otherwise print one configuration line with the strategy, its parameters and the label [SIM], experimental, and an extra caveat line (history-dependent for C2). `gamma` for C4 is `q_config.discount`. `experiments/run_experiments.py`: the same flag; it sets `reward_strategy` in the `TrainingConfig` built by `Setup.training_config` using `DISCOUNT`; for non-default it adds the manifest key `reward_strategy` and a caveat line saying the run is exploratory and not pre-registered. For `default` no key and no line are added (byte-identical). The re-scoring of logs under the named reward conditions ("default", "challenge") is not touched. Parameter overrides on the CLI are Deferred (API only).
8. **Documentation.** `docs/DECISIONS.md`: D-048 Proposed (design, placement, history handling, gamma rule). `docs/REWARD_RESEARCH.md`: append an "Implementation status (DEV-009)" section (do not rewrite approved text). `docs/MDP_DESIGN.md`: a short note on strategies and their Markov status. `docs/ROADMAP.md`, `learning/CODE_MAP.md`, `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` (must name the basename of every `git status --porcelain` path before the final full-suite run).
9. **Regression evidence (AC-3).** Re-run the commands listed in AC-3 and compare with the scratch baseline, normalising BOM and CRLF in the four `.txt` files.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/reward/strategies.py` | new: context, breakdown, protocol, C1-C4 strategies, registry | Developer |
| `backend/reward/__init__.py` | export the new public names | Developer |
| `backend/reward/set_reward.py` | NOT modified (default path byte-identical) | - |
| `backend/core/difficulty.py` | add `difficulty_index` (moved body); maybe `DIMENSIONS`/`HARDER_DIRECTION` if not in core | Developer |
| `backend/training/reward_dispatch.py` | new: three helper functions | Developer |
| `backend/training/runner.py` | `reward_strategy` field, three hunks, gamma guard | Developer |
| `backend/training/evaluation.py` | three hunks in `run_frozen_episode` | Developer |
| `experiments/analysis.py` | import `difficulty_index` from core instead of defining it | Developer |
| `experiments/train_agent.py`, `experiments/run_experiments.py` | `--reward-strategy` flag, labels, manifest key (non-default only) | Developer |
| `tests/test_reward_strategies.py`, `tests/test_reward_dispatch.py`, additions to `tests/test_training_runner.py` and `tests/test_package_boundaries.py` if needed, `tests/test_difficulty_index.py` | new tests | Developer |
| `tests/review/test_dev009_independent.py` | independent tests | Reviewer |
| `docs/DECISIONS.md`, `docs/REWARD_RESEARCH.md`, `docs/MDP_DESIGN.md`, `docs/ROADMAP.md`, `learning/CODE_MAP.md`, `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` | documentation, see step 8 | Developer |
| `workflow/tasks/DEV-009/IMPLEMENTATION.md` | cycle report | Developer |

### Expected mathematical behaviour
Notation (REWARD_RESEARCH §8): s, a (executed), s', o' as above; D in [0,1] is the equal-weight difficulty index; `base` is the unchanged default breakdown of the same step; the four performance terms are `base.accuracy`, `base.movement_quality`, `base.time`, `base.completion` (each already weight times score); `bonus = base.session_completion_bonus`, `ch = base.challenge`, `P = base.quit_penalty` (>= 0, subtracted). Every strategy total is `math.fsum` of its named components, so the decomposition test is exact (`fsum(components) == total`). All coefficients are [SIM], TBD - requires validation.

**C1 difficulty_weighted.** M = 1 + kappa * D(s'). Components: `M*accuracy`, `M*movement_quality`, `M*time`, `M*completion`, `bonus`, `ch`, `-P`. Mathematically `M * r_perf + bonus + ch - P`. The four terms are scaled one by one (not their sum), so that for kappa = 0 (M = 1.0 exactly) the fsum has the same operands as the default and **the total is bit-identical to the default**. The challenge term and the bonus are not scaled (REWARD_RESEARCH §8 asks DEV-009 to state this; it is stated in the docstring). kappa >= 0 finite. Markov under Model A: yes (reads s' and o' only).

**C2 gated_improvement (history).** Score `S(o) = (accuracy + movement_quality + completion) / (w_a + w_q + w_c)` in [0, 1], computed from the weighted terms of a base breakdown, so no division by an individual weight; time excluded. The constructor rejects `w_a + w_q + w_c = 0`. credit = `weight * clip(S(o') - reference, -clip, +clip)` if `D(s') >= D(s)` else 0. Total = fsum(7 base terms, credit); at `weight = 0` it equals the default. `reference` rules: `PREVIOUS`: `initial_reference = S(first observation)`, `next_reference(ref, o) = S(o)`. `EWMA`: `initial_reference = S(first observation)`, `next_reference(ref, o) = (1 - beta) * ref + beta * S(o)`, beta in (0, 1]. The reference update is applied after the reward of the step (so the step reads the reference built from sets up to t, and o' = set t+1). To score a reference observation `S(o)` the strategy validates the observation with `reward_for_step(o, RewardOutcome.SAFETY_STOP, base)`: that outcome accepts every internally consistent observation and adds neither bonus nor penalty, and S does not depend on the outcome. Missing accuracy or quality count as 0 (default rule). The gate uses exact float comparison of two D values of the same function; one action changes one dimension by one level, so D changes by a nonzero amount or the state is equal. Reading `reference = None` in `reward` raises `ValueError`. **Markov implication (R-4):** the extra context is the reference score (a function of the previous observation, or of all earlier observations of the session for EWMA). It is not part of the Model A state, so the Q-table averages over it. The behaviour-policy dependence of the fixed point is stated in REWARD_RESEARCH §7. The docstring, the CLI banner and the docs label it descriptive only. No state augmentation (HD-2).

**C3 safe_progression.** dD = D(s') - D(s). `acceptable = o'.completed and not o'.early_termination and o'.target_accuracy is not None and o'.target_accuracy >= theta_A`. Components: 7 base terms, `+up_weight * max(0, dD)` if acceptable, `-fail_weight * max(0, dD)` if not (two named components, one of them 0.0). A decrease or a KEEP (dD <= 0) pays and costs nothing. theta_A in [0, 1]. `fail_weight` default 2.0, `theta_A` default 0.6 are placeholders; theta_A is a clinical threshold ([CLIN], RQ-4), TBD - requires validation. A patient quit on a progression step is "not acceptable" (early termination). Markov: yes. Known weaknesses stay documented (ratcheting, oscillation, embedded rule).

**C4 potential_shaping (control).** Phi(s) = lambda_Phi * D(s). Non-terminal steps (CONTINUE, SAFETY_STOP): `F = gamma * Phi(s') - Phi(s)`. Terminal steps (SESSION_COMPLETED, PATIENT_QUIT): `F = -Phi(s)` (terminal potential 0). Total = fsum(7 base terms, F). gamma = the learner's discount (REQ, 0.9), validated in [0, 1], no default, guarded against the agent's discount where it is exposed. Invariants for tests: (i) over an episode that ends in a terminal step, `sum_t gamma^(t-1) F_t = -Phi(s_1)` up to 1e-12 (telescoping); (ii) with `lambda_Phi = 0` the total equals the default; (iii) on an idealised small MDP solved exactly (value iteration), `Q*_shaped(s, a) = Q*_base(s, a) - Phi(s)` and the greedy policies are equal (ties compared as sets). **Claim limits (R-5):** invariance is only claimed for that idealised stationary MDP with the learner's gamma, a state-only potential, terminal potential 0 and executed-action transitions (REWARD_RESEARCH §6, assumptions 1-6). It is not claimed for Model A (not exactly Markov), the truncated SAFETY_STOP step, finite-sample learning, or the 5-set horizon. Text in docstrings, docs and CLI must say so.

**Edge cases for all strategies.** Invalid or contradictory observation: the base computation raises `InvalidObservationError`, nothing is clamped. Non-finite or out-of-range D, bad enum, bad types: `TypeError`/`ValueError` with the field name. First-set quit: no step, no reward (unchanged). `bool` is never accepted as a number. Large but finite coefficients: totals stay finite, or the constructor rejects the config if the largest possible total overflows (the strategies expose `max_abs_total` bound only if cheap; otherwise a test with 1e150 coefficients asserts a clear error or a finite result, never NaN). Determinism: no randomness anywhere; same inputs give bit-identical outputs; strategies hold no mutable state (history lives in the runner's local `reference`).

## 5. Risks and dependencies
- **Default-path drift (highest).** Any edit that touches the default reward call, ordering of operations or output text breaks byte-identity with milestone 2. Mitigation: `reward_strategy=None` takes the old expression verbatim; new CLI text only when non-default; AC-3 comparison against the scratch baseline.
- **Merge with QA-002 and DEV-012.** QA-002 edits `run_experiments.py`, `episode.py` and others until it closes. DEV-009 starts after that and must read the closed files. DEV-012 will move runner code into `steps.py`: DEV-009 keeps three small hunks and a separate `reward_dispatch.py` so the move is mechanical. Risk: conflicting edits if DEV-012 starts before DEV-009 ends. The Orchestrator should serialise them.
- **Circularity (REWARD_RESEARCH §9).** Choosing kappa, theta_A or lambdas after seeing agent behaviour fits the reward to the wanted answer. Mitigation: the defaults are the §8 values, fixed in this plan; no tuning in DEV-009; any sweep is post-hoc and labelled so.
- **C2 history.** Non-Markov under Model A; Q-table fixed point depends on exploration. Mitigation: descriptive-only labelling, documented implication, the reference lives in the runner so the state space is untouched.
- **C4 gamma mismatch.** A gamma different from the learner's silently changes the objective. Mitigation: no default for `discount`, runner guard where the agent exposes gamma, CLI wires `q_config.discount`/`DISCOUNT`. Residual risk: an agent that does not expose gamma is unchecked.
- **Moving `difficulty_index` to core.** Small refactor of approved code. Mitigation: body unchanged, same name re-imported in analysis, equality test over all 60 states, full suite.
- **Evaluation consistency.** `run_frozen_episode` is a copy of the training loop; if only one is changed the evaluation silently uses another reward. Mitigation: step 6 and a field-by-field equivalence test under a non-default strategy.
- **Private helper reuse.** `strategies.py` uses `_config_real` and `_is_real` from `set_reward.py`; harmless inside one package, but a rename there would break it (tests cover it).
- **Hidden-state wording.** The boundary test scans `backend/reward` source for hidden-state names, including comments. Docstrings in `strategies.py` must avoid those words (use "unobservable simulator variables" only if the test allows it; the Developer checks the exact banned list in `tests/test_package_boundaries.py`).
- **Dependencies.** None new. Needs QA-002 closed and RES-003 documents present (they are).

## 6. Decisions required (human approval)
Engineering items (E-*) are decided by the Orchestrator and recorded as Proposed under D-048. Items marked clinical or mathematical stay Proposed / TBD for the human.

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| E-1 | Which strategies | (a) C1+C3+C4 only; (b) all four | (b) all four; C2 is the cut candidate | architectural (scope) |
| E-2 | Where D(s) comes from | (a) move `difficulty_index` to core, re-import in analysis; (b) duplicate in backend; (c) compute in `experiments/` and pass in | (a), body unchanged, equality test | architectural |
| E-3 | How history reaches C2 | (a) `reference` carried by the runner via strategy methods (state space untouched); (b) augment the state with a reference bin (60 K states) | (a). (b) needs owner approval (D-033), not done | architectural / mathematical |
| E-4 | Runner integration | (a) `reward_strategy` field (default None) plus `reward_dispatch.py` helper; (b) wrap the strategy inside `RewardConfig` | (a): the default path stays the old expression | architectural |
| E-5 | Strategies in `REWARD_NAMES` / pre-registered tables | (a) no, strategies only change the training reward (flag), scoring conditions untouched; (b) add them to REWARD_NAMES | (a): (b) changes every output and breaks byte-identity | architectural |
| E-6 | `StepRecord` gets a breakdown field | (a) no; (b) yes | (a) now (keeps logs and outputs identical, DEV-012 may add it); breakdown is available through the strategy API | architectural |
| E-7 | C1 challenge and bonus not scaled | (a) unscaled (as §8); (b) scaled | (a), stated in docstring | mathematical (Proposed) |
| E-8 | C3 uses max(0, dD) (RES-003 deviation) and C4 terminal potential 0 with SAFETY_STOP non-terminal | accept / change | accept as implemented in RES-003 | mathematical (Proposed) |
| E-9 | CLI parameter overrides (`--reward-param`) | (a) Deferred; (b) now | (a), API only | engineering |
| H-1 | Clinical meaning of kappa, lambdas, c, beta, lambda_Phi, theta_A (0.6) | any | Keep the §8 values as [SIM]; "TBD - requires validation"; no clinical claim | clinical (HD-3/HD-4 stay open) |
| H-2 | Whether any strategy may ever be used with patients, or promoted from experimental | - | Not in this task; needs advisor and physiotherapist approval | clinical |
| H-3 | State augmentation for C2 (HD-2 option ii) | no / later | Not now | architectural (human) |

## 7. Acceptance criteria
The ten required-test categories of the brief (PHASE 3 "Required tests") are AC-4 to AC-13, in the brief's order.

- AC-1: Four strategies (C1-C4) exist behind one `RewardStrategy` interface and a registry (`make_strategy`, `STRATEGY_NAMES`), each with an input contract (`RewardContext`), documented formula, named coefficients with [SIM] / "TBD - requires validation" docstrings, assumptions, Markov status (C2 labelled history-dependent and descriptive only), and a `StrategyBreakdown`.
- AC-2: The default stays the default. `TrainingConfig.reward_strategy` is `None` by default; the default path executes the same reward expression as before; `backend/reward/set_reward.py` is unchanged (`git diff` empty for that file).
- AC-3: Default-path regression. After the change, with `reward_strategy` unset, these outputs are byte-identical to the scratch baseline `C:\Users\amitr\AppData\Local\Temp\claude\s\461832325176\scratchpad\m3_before\`: the demo output, `reward_curves` output, `train_agent` for `q-learning` and for `dyna-q` (seed 2026, episodes 300), and `run_experiments --quick` (seed 2026). `timing.csv` and wall-clock lines are excluded; the four `.txt` files in the baseline are UTF-8 with BOM and CRLF, so BOM and line endings are normalised on both sides before comparing. The Developer records the exact commands and a per-file result in IMPLEMENTATION.md.
- AC-4: Mathematical worked examples: for each strategy, at least two hand-computed examples (numbers shown in the test) with `pytest.approx` at 1e-12, covering C1 (kappa 0, 1, 2), C2 (PREVIOUS and EWMA, clipped and unclipped, gated off and on), C3 (acceptable progression, failed progression, decrease, KEEP), C4 (non-terminal, terminal, SAFETY_STOP non-terminal).
- AC-5: Boundary cases: D = 0 and D = 1; accuracy exactly at theta_A (acceptable) and just below; clip bounds hit exactly; beta = 1; coefficients 0; the first decision of a session (reference defined); a one-level change in every dimension (dD = 1/12, 1/6, 1/9 for the example configuration).
- AC-6: Missing observations: accuracy or quality `None`, zero repetitions done, early termination: scores count 0, `missing` is propagated, C3 treats a missing accuracy as not acceptable, C2 scores missing as 0, `reference=None` for C2 raises, a missing field on the observation raises `TypeError`.
- AC-7: Invalid configuration: every coefficient with negative, NaN, infinity, `bool`, string, wrong type, out-of-range (theta_A, beta, clip, discount), `w_a + w_q + w_c = 0` for C2, unknown mode, unknown strategy name, `potential_shaping` without `discount`, strategy with a `base` that differs from `TrainingConfig.reward`, each with the exact exception type and a message containing the parameter name. Invalid input: D outside [0, 1] or non-finite, non-enum outcome, contradictory observation.
- AC-8: Numeric stability: large finite coefficients (up to 1e150) give a finite result or a clear error and never NaN or silent infinity; very small differences do not flip the C2 gate or C3 `acceptable` unexpectedly; fsum order independence (permuted components give the same total); kappa 0 / lambda 0 equal the default bit for bit.
- AC-9: Reward decomposition: for each strategy and many random valid inputs (fixed seed), `math.fsum(value for _, value in components) == total` exactly, `breakdown.base` equals `reward_for_step(...)` for the same input, and the difference `total - base.total` equals the documented extra terms (C1: `kappa * D(s') * r_perf` plus rounding at most 1e-12; C2: credit; C3: credit minus penalty; C4: F).
- AC-10: Determinism: repeated calls give bit-identical results; two training runs with the same seed and strategy give equal `TrainingLog`; no randomness is imported by `strategies.py`; strategy objects are frozen and hashable; `reference` is the only history and it is held by the runner.
- AC-11: No access to hidden simulator state: an observation test double that records attribute reads shows that only the seven observable fields of `ObservedSetPerformance` are read; `strategies.py` and `reward_dispatch.py` import nothing from `backend.simulation`; the existing boundary tests (`backend.reward` imports nothing from `backend`, no hidden-state names) pass without edits that weaken them; a runner test with a patient double whose `perform_set` result carries extra latent fields shows that those fields are not read.
- AC-12: Baseline reward unchanged: `reward_for_step` outputs for a grid of observations, outcomes and both configs (default, challenge) equal the values before the change (compared with values computed by the old code path in the same test via `DefaultStrategyReward` and a frozen literal table of at least 10 hand-checked cases); `RewardConfig` and `set_reward.py` untouched.
- AC-13: Safety and episode semantics unchanged: with each strategy the safety gate still has the final say (a gate that overrides a proposed action yields `executed_action`, `s'` and the reward context built from the executed action, and the agent learns the executed action); masks, `terminal`/`truncated` flags, SAFETY_STOP truncation with bootstrap, PATIENT_QUIT terminal, `EpisodeLog` structure, epsilon decay and the number of steps are identical to the default run when the strategy is the identity (kappa = 0, weight = 0, fail/up weights = 0, lambda_Phi = 0); a strategy can never change which action is permitted (no safety-related argument exists in `RewardContext`).
- AC-14: Extra, requested by the Orchestrator: C1 with kappa = 0 equals the default on a full training run (`StepRecord` lists equal, including `reward`); C4 telescoping identity (`sum gamma^(t-1) F_t = -Phi(s_1)` to 1e-12) on randomised trajectories ending in a terminal step; C4 policy invariance on an idealised small MDP solved by value iteration (`Q*_shaped = Q*_base - Phi`, equal greedy policies), with a negative control (wrong gamma or an action-dependent potential does change the optimal policy) so the test can fail; the executed action (not the proposed one) is used.
- AC-15: Runner guard: C4 `discount` mismatching the learner's discount raises `ValueError` where the agent exposes it; `difficulty_index` moved to core has identical values on all 60 states of the example configuration, and `experiments.analysis.difficulty_index` is the same function.
- AC-16: CLI: `train_agent --reward-strategy X` and `run_experiments --reward-strategy X` run for every X on a tiny configuration (smoke, a few episodes), print the strategy label and caveat only for non-default, and reject unknown names with exit code 2; the default invocation prints nothing new.
- AC-17: Documentation updated (D-048 Proposed, REWARD_RESEARCH implementation section, MDP_DESIGN note, ROADMAP, CODE_MAP, journal), each strategy's Markov status stated, no policy-invariance claim beyond AC-14's idealised MDP, all clinical meanings "TBD - requires validation". `learning/CURRENT_STATE.md` names the basename of every `git status --porcelain` path.
- AC-18: Full suite green with `.venv\Scripts\python.exe -m pytest` (warnings are errors), pyright clean on the new modules in the repository's current mode if QA-001's tool is present (do not install anything), no new dependency, no commit or push.

## 8. Test strategy
- Developer tests: `tests/test_reward_strategies.py` (unit: AC-4 to AC-11, AC-14 math parts), `tests/test_reward_dispatch.py` (dispatch, reference handling, default path identity, gamma guard), additions to `tests/test_training_runner.py` (integration: AC-13, AC-14 full run, frozen/training equivalence under a strategy), `tests/test_difficulty_index.py` (AC-15), CLI smoke in the existing CLI test files (AC-16). Fixed seeds; check properties (decomposition, invariance, identity) rather than fragile literals; worked examples carry their hand arithmetic as comments. A scratch script (outside the repo, in the scratchpad) performs the AC-3 byte comparison and its result is reported in IMPLEMENTATION.md.
- Independent reviewer tests: `tests/review/test_dev009_independent.py`. The Reviewer re-derives C1-C4 from REWARD_RESEARCH §8 (not from the Developer's code or tests), writes its own worked examples and its own idealised-MDP policy-invariance check, tests the kappa = 0 and lambda = 0 identities, the telescoping identity, the executed-action rule with an overriding gate, hidden-field non-access, and re-runs the AC-3 comparison itself. It also tries to break the C4 control (wrong gamma) and the C2 gate (ungated oscillation) to confirm the tests can fail.
- Parallel test design allowed? Yes, after the interface of `strategies.py` is fixed (step 2): Developer owns `tests/test_*.py`, Reviewer owns `tests/review/`. No file is shared.

## 9. Deferred (out of scope)
- C1b (quit penalty scaled with M), the C3 net-maximum variant and a session-maximum anti-oscillation memory, learned rewards, inverse RL, multi-objective or constrained RL (REWARD_RESEARCH §8 Deferred).
- State augmentation with a reference bin for C2, Model B or C (needs owner approval, D-033).
- Storing the strategy breakdown in `StepRecord`; adding strategies to `REWARD_NAMES` or to the pre-registered tables; CLI parameter overrides; parameter sweeps and any tuning (post-hoc, needs the §10 protocol).
- Running the §10 comparison experiments (a later task); any clinical interpretation; Phase 4 persistence (DEV-010); DEV-012 `steps.py` extraction.

## 10. Developer handoff prompt
```
Task ID: DEV-009 (Milestone 3, Phase 3: experimental reward strategies). Role: developer.
Start only after QA-002 is closed and the Orchestrator says so; read the closed state of
backend/rl/q_learning.py, backend/rl/episode.py, backend/training/baselines.py and
experiments/run_experiments.py first. Do not start DEV-012 or DEV-010.

Input files: workflow/tasks/DEV-009/TASK.md and PLAN.md (governs, esp. sections 4, 6, 7);
appendix PHASE 3 of workflow/tasks/QA-002/TASK.md (verbatim brief); docs/REWARD_RESEARCH.md
sections 6-8; workflow/tasks/RES-003/IMPLEMENTATION.md; backend/reward/set_reward.py;
backend/training/runner.py and evaluation.py; backend/core/difficulty.py;
experiments/analysis.py, train_agent.py, run_experiments.py; tests/test_package_boundaries.py;
CLAUDE.md.

Approved decisions: owner brief of 2026-12-06 (PHASE 3 requirements). Everything else is
Proposed and recorded under D-048: strategies C1-C4, reward context, reference held by the
runner, difficulty_index in core, strategies NOT in REWARD_NAMES. Clinical values are
[SIM], "TBD - requires validation" (HD-3, HD-4 stay open).

Expected outputs: the files in PLAN.md section 4 "Files to create or change", tests for
AC-1..AC-18, docs (D-048 Proposed, REWARD_RESEARCH implementation section, MDP_DESIGN note,
ROADMAP, learning/CODE_MAP.md, learning/DEVELOPMENT_JOURNAL.md, learning/CURRENT_STATE.md),
workflow/tasks/DEV-009/IMPLEMENTATION.md ("Cycle 1" section).

Scope restrictions: you may write backend/**, tests/** (not tests/review/), experiments/**,
docs/**, learning/** (not MORNING_REPORT.md), workflow/tasks/DEV-009/IMPLEMENTATION.md.
Do NOT modify backend/reward/set_reward.py, the Q-Learning/Dyna-Q code, masking, safety, the
simulator, seeds, recorded milestone-2 results, REWARD_NAMES, StepRecord fields, .codex/,
AGENTS.md. No new dependency, no commit, no push, no network. Keep the runner and
evaluation edits to the three small hunks of PLAN step 5/6 (DEV-012 will extract steps.py).
backend/reward must import nothing from backend and must not name hidden simulator state
(check the exact banned list in tests/test_package_boundaries.py). No randomness in strategies.
Never present a coefficient as clinical; never claim policy invariance beyond the idealised
MDP of AC-14.

Acceptance criteria: PLAN.md section 7, AC-1..AC-18 (AC-4..AC-13 are the brief's ten
required-test categories).

Instructions:
1. Implement in this order and run the focused tests after each: (1) difficulty_index to
   core + analysis re-import; (2) strategies.py + __init__ exports; (3) reward_dispatch.py,
   TrainingConfig field + validation, runner and evaluation hunks, gamma guard; (4) CLI flags;
   (5) tests; (6) docs.
2. The default path must execute the old expression verbatim when reward_strategy is None.
   Do not add output text, manifest keys or fields in default mode.
3. C1 scales the four performance terms one by one (kappa=0 must be bit-identical to the
   default total); C2 reference is updated after each step's reward; C3 uses max(0, dD);
   C4 terminal potential 0, SAFETY_STOP non-terminal, discount has no default.
4. Pass the EXECUTED action's next state into the context (s' = apply_action(state, executed)).
5. AC-3: before editing, confirm the scratch baseline still exists; after the change, rerun
   the listed commands into a fresh scratchpad folder, normalise BOM+CRLF in the 4 .txt
   files, exclude timing.csv and wall-clock lines, diff byte for byte, and report per file.
6. Run `.venv\Scripts\python.exe -m pytest` (warnings are errors). Update learning/CURRENT_STATE.md
   last, so that it names the basename of every path in `git status --porcelain` (ask the
   Orchestrator to run it if you have no shell), then rerun the full suite.
7. If something in the plan is impossible or unclear (agent gamma not exposed, a boundary
   test conflict), do not improvise: record it in IMPLEMENTATION.md and report it.
8. Report: files changed, tests and results, AC-3 evidence, deviations from the plan,
   open questions, limitations.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-009 review. Role: reviewer. Write only tests/review/test_dev009_independent.py
and workflow/tasks/DEV-009/REVIEW.md (one "Cycle N" section per cycle).

Input files: PLAN.md, TASK.md, IMPLEMENTATION.md of DEV-009; docs/REWARD_RESEARCH.md
sections 6-8 (derive expectations from here, not from the Developer's code); PHASE 3 of
workflow/tasks/QA-002/TASK.md; git diff / git status; the scratch baseline
C:\Users\amitr\AppData\Local\Temp\claude\s\461832325176\scratchpad\m3_before\.

Approved decisions: owner brief of 2026-12-06. Strategies, interface and placement are
Proposed (D-048); clinical values are [SIM], TBD - requires validation.

Expected outputs: independent tests, verdict APPROVED / CHANGES_REQUIRED / BLOCKED with
numbered findings (severity, file, evidence).

Scope restrictions: do not edit production code, developer tests or docs. No commit/push.
Do not install anything.

Acceptance criteria: PLAN.md section 7, AC-1..AC-18.

Instructions:
1. Verify scope: set_reward.py unchanged, StepRecord unchanged, REWARD_NAMES unchanged, no
   new dependency, runner/evaluation diffs limited to the planned hunks, no change to
   Q-Learning/Dyna-Q/safety/simulator, .codex/ and AGENTS.md untouched.
2. Independently recompute C1-C4 worked examples by hand from §8 (include one example per
   strategy with the challenge term ON), then compare with the code. Check the stated
   deviations (C3 max(0,dD); C2 reference = first set; C4 terminal potential 0).
3. Write your own idealised-MDP test of the C4 identity Q*_shaped = Q*_base - Phi, with a
   negative control (different gamma) that must fail; and the telescoping identity.
4. Test: kappa=0 / lambda=0 identity on a full seeded training run (StepRecords equal);
   an overriding gate (executed action used, agent learns executed action); SAFETY_STOP
   truncation unchanged; hidden-field non-access using a recording observation double;
   frozen-policy evaluation equals training-loop rewards under each strategy.
5. Re-run AC-3 yourself (normalise BOM and CRLF, exclude timing.csv and wall-clock lines).
6. Check wording: nothing claims clinical meaning or policy invariance for Model A;
   C2 is labelled history-dependent and descriptive only; D-048 is Proposed, not Approved.
7. Run the full suite with `.venv\Scripts\python.exe -m pytest` and report the result.
8. Look for bypasses: strategies reachable with an unvalidated observation, `bool` accepted
   as a number, NaN propagation, mutable state in strategy objects, the default path
   changed in any way (including printed text).
```
