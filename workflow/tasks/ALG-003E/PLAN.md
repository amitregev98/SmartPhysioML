# ALG-003E: Plan (evaluation root causes and simulator profile audit)

Author: Planner · Revision: 1 · Date: 2026-12-20

Research prototype, not a medical device. Every threshold, level, weight, profile value and simulator
parameter below is a simulation setting `[SIM]`. Nothing here is a clinical value; clinical values stay
`TBD, requires validation`. This plan changes no default, no reward, no metric definition, no profile
value and no deployed file (`docs/js/model/*`, `docs/tests/golden/*`).

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/ALG-003E/TASK.md` | yes | binding scope; rules l.28-32, scope l.44-47 |
| `CLAUDE.md` | yes | ownership table §10; clinical rules §8 |
| `workflow/STATUS.md` | yes | ALG-001 Cycle 2 "to plan"; ALG-002/ALG-003 PLANNING (l.55-61) |
| `references/extracted/final_project_official.txt` | yes (§4.4.3 l.115-125, §4.4.4 l.126-140, §4.8 l.190-195, §4.9 l.196-202, §4.10 l.203-207) | primary spec (`FINAL PROJECT.docx`), extract present |
| `docs/WEB_AGENT_EVALUATION.md` | yes, all | tables l.43-89, findings l.97-119, Model A caveat l.12-18 |
| `scripts/evaluate_web_agent.py` | yes, all | metric code l.62-63, l.95-140; aggregation l.174-194 |
| `scripts/pretrain_web_agent.py` | yes, all | reward l.117-133, gate l.107-114, training loop l.147-200, ensemble l.211-229 |
| `backend/training/baselines.py` | yes | rule l.87-128 |
| `backend/training/evaluation.py` | partly (l.75-125) | `FixedPolicy`, `GreedyAgentPolicy`, `run_policy_episode` |
| `backend/training/model_b_runner.py` | yes | decision loop l.116-191 |
| `backend/simulation/patient.py`, `profiles.py` | yes, all | kernel l.142-255; values l.91-146 |
| `backend/reward/set_reward.py` | yes | `challenge_score` l.281-295, `reward_for_step` l.342-434 |
| `backend/core/difficulty.py`, `performance.py`, `actions.py` | relevant parts | grid l.255-265; levels l.49-68; `difficulty_direction` l.60-71 |
| `backend/safety/constraints.py` | guard parts (l.106-160) | D-048 l.128, D-055 l.155 |
| `backend/rl/q_learning.py` | `greedy_action` l.285-290 | lowest-index tie-break (KEEP = 0) |
| `experiments/mdp_validation.py` | function list; kernel l.169-283 | exact set/session kernel, Gauss-Hermite over C_n |
| `experiments/analysis.py` | l.284-350 | `bootstrap_ci`, `paired_differences`, `paired_verdict` |
| `docs/DECISIONS.md` | index; D-027, D-032, D-041, D-047, D-048, D-050..D-056, D-063, D-068..D-074 | last entry D-074 (l.1055) |
| `docs/RESEARCH_NOTES.md` | §6 (l.103-221) | profile formulas and values, "no source" statement |
| `docs/REWARD_RESEARCH.md` | headings, §3, F-a..F-e via D-063 | angle never used to reach the band (F-d) |
| `ALGORITHM_AUDIT.md` | Part 1, all | F-8, F-13, R-6, R-12 |
| `workflow/tasks/ALG-001A/REVIEW.md` | §3-§6 | R-4, R-5, R-7, R-8, R-12, T3 value scale |
| `workflow/tasks/ALG-001/PLAN.md` | Revision 2 (l.1012-1311) | ALG-001 Cycle 2 arms B0/Bt/BF/BH/BO, B0-term, B0-true; M3(i)/(ii) |
| `workflow/tasks/ALG-002/TASK.md`, `ALG-003/TASK.md` | yes | parallel scopes; ALG-003 runs planning budgets 0..100 |
| `workflow/tasks/ALG-002/PLAN.md` | §7.6 (l.706-727), C-12 (l.184) | R-12 diagnostics E-R12a..d; referenced, not duplicated (§4.9) |
| Orchestrator note (2026-12-20) | yes | decision IDs D-090..D-097 for ALG-003E; reference E-R12a..d; metric IV primary |
| `workflow/tasks/DEV-004/PLAN.md` | §4.5 (l.230-251), AC-5 (l.402-408) | the intended qualitative behaviour of each profile |
| `tests/test_patient_profiles.py` | test list | existing coarse profile checks (l.124-156); do not duplicate |
| `docs/js/model/dyna_q_prior.json` | existence only | committed prior; read-only input |

Not read: `references/tsiakas_2015.pdf` (not needed; cited only via D-047 and RESEARCH_NOTES l.107).
`experiments/state_representation.py` does **not exist yet** (ALG-001 Cycle 2 not implemented), so its
outputs are a dependency, not an input (§5).

## 2. Requirements

| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| RQ-1 | 90 % target: "select and apply an appropriate difficulty adjustment using the Dyna-Q learning mechanism in at least 90% of the cases in which the user's performance indicates that a change in exercise difficulty is required" | spec §4.9 IV, l.201 | Approved (spec). Its **operational definition is not given** by the spec (`evaluate_web_agent.py` l.19 "interpreted here") |
| RQ-2 | Simulation evaluation of learning, adaptation to performance and convergence | spec §4.10 stage 2, l.206 | Approved (spec) |
| RQ-3 | Sim-to-real gap (fatigue, pain, day-to-day variability) is an expected challenge | spec §4.8 II, l.193 | Approved (spec) |
| RQ-4 | Generalisation across users with different characteristics is an expected challenge | spec §4.8 IV, l.195 | Approved (spec) |
| RQ-5 | Too easy → harder state; too hard → easier state; keep "when performance indicates that the current difficulty level is well matched" | spec §4.4.4, l.137-139 | Approved (spec) |
| RQ-6 | Too easy gets little reward, too hard negative, optimal challenge highest | spec §4.4.3, l.117, l.120 | Approved (spec); implemented as the D-050 "spec" reward (Proposed) |
| RQ-7 | Root causes of 68 % / ~1 % advanced / ~100 % completion / 86 % rule, per candidate cause, measured | TASK.md l.9-26 | task scope |
| RQ-8 | Do not manipulate the metric; alternative definitions only as labelled sensitivity analyses next to the original | TASK.md l.29-30 | task rule |
| RQ-9 | Do not change the default reward; ablations opt-in; do not touch the deployed prior | TASK.md l.31-32 | task rule |
| RQ-10 | Audit every simulation parameter of the six profiles (role, source, evidence vs assumption, effect) and verify with controlled simulations | TASK.md l.34-42 | task scope |
| RQ-11 | Never invent a source; mark "assumption, no source" | TASK.md l.37; CLAUDE.md §8 | rule |
| RQ-12 | Profile values are [SIM], not clinical; chosen so that profiles span D-027 | `profiles.py` l.3-6; RESEARCH_NOTES §6 l.105-108; D-032 | Proposed (D-032) |
| RQ-13 | Thresholds 0.6/0.9 for Model B levels, guards, rule and metric | D-041, D-047, D-048, D-055 | Proposed, [SIM] |
| RQ-14 | numpy, pytest, stdlib only; ≈ 30 min compute; ≥ 5 seeds with bootstrap CIs; pre-registered hypotheses | Orchestrator handoff | task rule |
| RQ-15 | Reuse ALG-001 Cycle 2 arms for the state representation; coordinate with ALG-003 for planning | Orchestrator handoff; ALG-001 PLAN R2.12 l.1281-1285 | task rule |

Preliminary / proposed items relied on (not approved): D-047 (Model B), D-048, D-050, D-051, D-052,
D-055, D-056 (ensemble), D-041 (rule), D-032 (simulator), D-068 (POMDP framing).

## 3. Current state: the metrics exactly as computed

### 3.1 Evaluation protocol (`scripts/evaluate_web_agent.py`)

- Patients: per profile, 15 new patients × a course of 20 sessions (`EVALUATION_SESSIONS = 300`, l.61;
  course loop l.106-115). Patient generator `default_rng([pw.EVALUATION_SEED, profile_index, j])` (l.110),
  `EVALUATION_SEED = 77` (`pretrain_web_agent.py` l.80). Each session starts where the previous ended
  (`final_state`, l.120; D-051). A new patient restarts at `INITIAL_LEVELS = (2, 1, 1)` = 90°, ±10°,
  5 repetitions (`experiments/train_agent.py` l.65), D = (0.5 + 0.5 + 1/3)/3 = 0.444.
- Policies: Model B (single seed and ensemble) run with `run_episode_model_b(..., learn=False)` and the
  **guarded** gate (both D-048 and D-055; l.98-99, l.116-117). Rule, fixed and Model A run with
  `run_policy_episode` and the **plain** gate (level bounds only; l.118-119).
- Ensemble (l.163-171): the mean of the five seeds' Q-tables, retrained in the run (not loaded from the
  committed JSON). Greedy ties → lowest index, i.e. KEEP (`q_learning.py` l.285-290).
- N = 5 sets per session (`DEFAULT_SETS_PER_SESSION`, `train_agent.py` l.64): decisions t = 1..4.

### 3.2 Metric definitions with code

Let A_t be the target accuracy of set t (`RecordingPatient`, l.78-92; read at l.124 as
`patient.accuracies[step.decision - 1]`), and dir(a) = `difficulty_direction(executed_action)` ∈ {−1, 0, +1}
(`backend/core/actions.py` l.60-71; executed = after the gate). For each logged decision t (l.123-133):

| Metric | Definition (per profile, ratio of sums over all decisions of the 300 sessions) | Code |
|---|---|---|
| needed | count of decisions with A_t is None or A_t < 0.6 ("easier needed") or A_t ≥ 0.9 ("harder needed") | l.126-133 |
| **appropriate** ("correct change when needed", spec IV interpreted) | #{needed-easier ∧ dir < 0} + #{needed-harder ∧ dir > 0}, divided by needed | l.128, l.132, l.137 |
| **wrong_direction** | #{needed-easier ∧ dir > 0} + #{needed-harder ∧ dir < 0}, divided by needed | l.129, l.133, l.138 |
| (implicit) keep-when-needed | 1 − appropriate − wrong (KEEP or an override to KEEP) | derived |
| completion | sessions with `not first_set_quit` and last outcome SESSION_COMPLETED, / 300 | l.121, `pretrain_web_agent._completed` l.232-234 |
| difficulty | mean `difficulty_index(next_state)` over all logged steps | l.122, l.136 |
| "all" row | **unweighted mean over the six profiles** of the per-profile ratios, per training seed; then mean (min-max) over seeds | l.182-193 |

Thresholds: `NEEDS_EASIER_BELOW = simulation_example_performance_config().medium_from = 0.6` and
`NEEDS_HARDER_FROM = ...high_from = 0.9` (l.62-63, `backend/core/performance.py` l.49-51).

Edge cases established from the code:
- Decisions exist only after a completed set (`model_b_runner.py` l.111-115, l.189-191; `baselines.py`
  l.113-117), and a completed set has m = R ≥ 1 repetitions, so A_t is never None at a decision; the
  `None` branch (l.126) is dead in the current simulator. Under D-071 a completed set without accuracy
  raises. The Developer counts None cases (expected 0) instead of assuming.
- Accuracy is k/R. With R = 5 or 7, "harder needed" (A ≥ 0.9) means **every** repetition hit; with
  R = 3, A ∈ {0, 1/3, 2/3, 1}; with R = 10, 9/10 or 10/10 (ALGORITHM_AUDIT §1.5, F-13).
- The metric ignores decisions with 0.6 ≤ A_t < 0.9: a change there is never penalised or credited.
- The metric ignores consequences: a harder move that causes a quit at the next set is still "appropriate".

### 3.3 Coupling with the rule baseline and the guards (the structural finding to verify)

The same two numbers, with the **same comparison operators**, define four things:

| Use | "too easy" | "too hard" | Code |
|---|---|---|---|
| Metric "needed" | A ≥ 0.9 | A < 0.6 | `evaluate_web_agent.py` l.126, l.130 |
| Rule baseline (D-041) | A ≥ a_up = 0.9 → harder order | A < a_down = 0.6 → easier order | `baselines.py` l.87-89, l.119-122 |
| Guards (D-048, D-055) | A ≥ 0.9 → easier removed | A < 0.6 → harder removed | `constraints.py` l.128, l.155; `pretrain_web_agent.py` l.94, l.104 |
| Model B level p_t | HIGH ⇔ A ≥ 0.9 | LOW ⇔ A < 0.6 | `performance.py` l.66-68 |

So the metric is literally "agreement with the rule baseline's direction on the decisions where the rule
changes the difficulty". The metric's own docstring says so (`evaluate_web_agent.py` l.23; WEB_AGENT_EVALUATION
Finding 3, l.107-109). Consequences, to be proven in IMPLEMENTATION.md and checked by tests (§4, E1):

**Proposition M1 (rule ceiling identity).** Let a needed decision be *infeasible* if no **valid** action
exists in the needed direction: harder needed at d = (4, 0, 3) (150°, ±5°, 10 reps; `difficulty.py`
l.255-265), or easier needed at d = (0, 2, 0) (30°, ±15°, 3 reps). Every other difficulty has at least one
valid action in each direction. The rule proposes the first mask-permitted action of its order
(`baselines.py` l.125-128). Under the plain gate the mask is the valid set; under the guarded gate the
guards never remove an action in the needed direction (D-048 removes harder when A < 0.6, exactly when
easier is needed; D-055 removes easier when A ≥ 0.9, exactly when harder is needed). Hence for the rule,
on its own trajectory distribution:

  appropriate_rule = 1 − (#infeasible needed decisions)/(#needed),   wrong_rule = 0   (exact identity).

For any policy π on its own trajectories: appropriate_π ≤ 1 − infeasible_π/needed_π. The rule attains this
bound, so **no policy can beat the rule on the decisions the rule itself visits**; a learned policy can
only match it, or score higher by visiting fewer infeasible decisions (its own distribution differs).

**Proposition M2 (structural zero).** With the guarded gate, every policy has wrong_direction = 0 by
construction (same thresholds and operators as the metric; mask = f(d, p), D-072). The 0.00 in the
ensemble and single-agent Model B columns (WEB_AGENT_EVALUATION l.81-89) is therefore **not learned**.
Exception: A = None would count as "easier needed" but leaves D-048 inactive (`constraints.py` l.128);
unreachable (above).

**Proposition M3 (fixed).** `fixed_start` always proposes KEEP: appropriate = wrong = 0 whenever needed > 0.

**Proposition M4 (Model A).** A Model A greedy policy depends on d only (no p, no t;
`GreedyAgentPolicy`, `evaluation.py` l.88-104). At each d it scores N_h(d)/N(d) (if its action at d is
harder), N_e(d)/N(d) (if easier) or 0 (KEEP), where N_h, N_e, N are the harder-needed, easier-needed and
needed counts at d. Observation in the published table: appropriate + wrong = 1.00 in every Model A row
(l.71-89), i.e. Model A never keeps at a needed decision. Model A numbers predate the AUD-002 B-01 fix
(WEB_AGENT_EVALUATION l.12-18) and are **not reproducible with the current code**; ALG-003E excludes them
from every reproduction check and reports them only as quoted.

**Proposition M5 (advanced room bound, to be measured, not assumed).** Within one course the difficulty
starts at (2, 1, 1), which is L1 distance 5 from (4, 0, 3) (angle +2, zone −1, reps +2). Each executed
harder move uses one unit of "room"; room is regained only by easier moves. With the guards, easier moves
are impossible after A ≥ 0.9. So in each course, for any guarded policy,

  #appropriate harder moves ≤ 5 + #easier moves executed at decisions with A < 0.9,

and the course-level appropriate ≤ (5 + E_course + #appropriate easier)/needed_course. If a profile is
"harder needed" in most of its ~80 decisions per course (20 sessions × 4), the bound is far below 0.9 for
**every** policy. The planner's expectation for advanced (to be verified with the exact kernel, PA-3):
A0 = 160 > 150 = the largest angle, so capacity never binds; per-repetition hit probability
2Φ(τ/(σ(1+νF))) − 1 is ≈ 0.999 at ±10° and ≈ 0.90 at ±5° (F = 0); so advanced is "harder needed" at
almost every decision except at ±5°. Then 90 % is unreachable on advanced for every policy without
deliberate easier moves at MEDIUM sets, and the rule's 0.14 is the corner effect of M1 (86 % of its
advanced needed decisions infeasible). This is a hypothesis (HE-3), not a result.

### 3.4 What the published numbers decompose into (arithmetic on WEB_AGENT_EVALUATION l.71-77 only)

- Rule "all" 0.86 = (1 + 1 + 0.14 + 1 + 1 + 1)/6 = 0.857: the whole gap to 1.0 is the advanced row.
- Ensemble "all" 0.68 = (0.71 + 0.85 + 0.01 + 0.86 + 0.80 + 0.82)/6 = 0.675. Without advanced, the mean of
  the five other profiles is 0.808. Advanced contributes (1 − 0.01)/6 = 0.165 of the 0.325 gap to 1.0;
  the other five profiles contribute 0.160 together.
- Macro-averaging: each profile weighs 1/6 regardless of how many needed decisions it has.
These are restatements of published numbers; the Developer recomputes them from fresh runs (E0).

### 3.5 Why advanced scores about 1 % (mechanism to test, not a conclusion)

Chain of planner hypotheses, each tested in §4:
1. The guarded ensemble keeps advanced patients near the start: D = 0.44 vs 0.444 at (2, 1, 1)
   (l.61), and never above 90° (ALG-001A R-12, 7188 decisions). (HE-4)
2. Near (2, 1, 1) advanced is HIGH at almost every decision (ALG-001A E4: p_N HIGH 0.995, l.190), so
   nearly every decision is "harder needed"; each KEEP is a miss. (HE-4)
3. The training reward gives no one-step gain for a harder angle at any state where capacity does not
   bind: aim = min(θ, A_k) (`patient.py` l.208) so the error and the hit probability do not depend on θ;
   time has max(1, d_k) = 1 (l.217-222); only fatigue rises slightly (φ·d_k, l.225); the change cost
   0.25 is charged (`pretrain_web_agent.py` l.131). RES-003 F-d: the band is met "never through the
   angle". This explains R-12 for all profiles. (HR-a)
4. The only harder move with a one-step gain for advanced is DECREASE_ZONE (±10° → ±5°), which moves
   A from ≈ 1.0 (g = 0) into the band (g = 1) (`set_reward.py` l.281-295, `ramp_high` 0.1). (HR-b)
5. Yet the Model B state (d, p) is shared by all six profiles (R-4: TV median 0.380 between profiles at
   the same key). At (d, HIGH) near the start, fatigue_sensitive, intermediate and variable also appear;
   a harder level there raises their quit risk, and under D-052 a quit costs ≈ 5 + γV ≈ 40 while the
   challenge term is worth ±1 (ALG-001A T3, l.197-201). (HR-c, HS-3)
6. Ensemble averaging favours actions on which the seeds agree; KEEP's value is similar across seeds while
   the best harder action differs between seeds (D-056 result: advanced D 0.45 ensemble vs 0.77 single).
   (HN-2)
7. Longer training converges to "safe and easy" (D-053: appropriate 0.02 at 60,000 sessions). (HB-1)

### 3.6 Why completion is about 100 %

Completion is high because the guarded ensemble stays easy for the profiles that quit at harder levels
(limited D 0.38, fatigue_sensitive 0.47 vs the rule's 0.13/0.23; l.59-63). It is not evidence of
adaptation: `fixed_start` completes 0.78, failing on limited (0.30) and fatigue_sensitive (0.39).
Completion and challenge trade off (Finding 4, l.110-113). E1 reports completion against D per policy and
arm so this trade-off is visible next to every appropriate value.

## 4. Design: causal ablations (Part 1)

### 4.1 Principles

- **Opt-in and isolated.** New code only under `experiments/` and `tests/`; outputs only under
  `results/alg003e/` (git-ignored like `results/`). No `backend/` change is planned. If one turns out to be
  unavoidable, stop and report (Orchestrator gate).
- **Committed prior read-only.** `docs/js/model/dyna_q_prior.json` is only read (`json.load`, field `q`,
  loaded with `load_q_table` into a `DynaQAgent` with `planning_steps=0`, as `evaluate_web_agent.py`
  l.166-170). SHA-256 of the file recorded before and after the run; they must be equal.
- **Retraining only inside experiments.** Arms that need training use a replicated pre-training loop
  (§4.4) with an equivalence gate against `pretrain_web_agent.pretrain`.
- **Original metric first.** Every table shows the original metric (`appropriate`, `wrong_direction`,
  `completion`, `difficulty` exactly as §3.2) in the first columns. Sensitivity variants (§4.6) appear
  only in separately titled columns marked "SENSITIVITY (not the spec metric)".
- **Contribution** of a cause = the change in the original metric (all-profile and advanced, and the
  rule's value where relevant) when only that factor is switched from the deployed setting to the
  alternative, with everything else fixed. Effects are not assumed additive; the factorial designs (E2,
  E5, E6) report interactions.
- **Unit of analysis.** Training arms: the training seed (≥ 5). Fixed-policy analyses (committed prior,
  rule, fixed): the evaluation seed (5 seeds) with a cluster bootstrap over patients (courses).
  Percentile bootstrap 95 % CIs, 10,000 resamples (`experiments.analysis.bootstrap_ci`), keyed generators.
- **No result changes a default.** Any adoption is a later human decision.

### 4.2 Seeds (pre-registered; families chosen to avoid ALG-001 Cycle 2 families 10-13)

| Use | Seeds |
|---|---|
| Training, deployed seeds | 2026, 11, 12, 13, 14 (`ENSEMBLE_SEEDS`, `pretrain_web_agent.py` l.70) |
| Training, new seeds | `int(np.random.SeedSequence(2026, spawn_key=(30, r)).generate_state(1)[0])`, r = 0..4 |
| Evaluation (primary, comparable with 68/86) | 77 with the original key `[77, profile_index, j]` |
| Evaluation (fixed-policy robustness) | 2027 plus three from family 31: `SeedSequence(2026, spawn_key=(31, r))`, r = 0..2 → 5 evaluation seeds in total |
| Monte Carlo in reward/profile analyses | family 32 |
| Bootstrap | family 33 |

The Developer checks that families 30-33 are not used by the ALG-001 Cycle 2, ALG-002 or ALG-003 plans
present at implementation time and records the check; if one is, use the next unused family and record it.

### 4.3 Experiments

All experiments write their per-row counts (needed, harder-needed, easier-needed, infeasible, appropriate,
wrong, keep, sessions, completed) so every ratio can be recomputed.

**E0 Reproduction gate (no training, then the B0 training of E5).** Must pass before any other result is
reported.
- E0a: the committed prior, guarded, seed 77, original metric → per-profile appropriate, wrong, completion
  and D equal to the ensemble column of WEB_AGENT_EVALUATION l.47-89 to 2 decimals. Rule and fixed_start
  reproduce their columns exactly (deterministic, no training).
- E0b: the mean Q-table of the retrained deployed seeds (E5 B0, deployed seeds, 30,000 sessions) vs the
  committed prior: max |ΔQ| ≤ 5e-7 (the JSON rounds to 6 decimals, `pretrain_web_agent.py` l.321-322),
  and identical greedy guarded actions in all 180 states.
- If E0a or E0b fails: stop, report the difference to the Orchestrator (it would itself be a finding:
  the published numbers or the prior are not reproducible from the code), and do not run E2-E8.
- Model A is excluded (§3.3 M4).

**E1 Metric decomposition and reachability (no training).** Policies: committed prior guarded, committed
prior unguarded, rule (plain gate), rule (guarded gate), fixed_start; 5 evaluation seeds. Per profile and
per (difficulty, p, set index t):
- counts of §3.2, split by harder-needed / easier-needed, feasible / infeasible (§3.3 M1), executed
  direction (+, 0, −), and whether a guard overrode the proposal (`StepRecord.overridden`);
- the M1 bound 1 − infeasible/needed per policy, and a check of the identity for the rule (exact equality
  of counts) and of M2 (wrong = 0 under guards, exact);
- M5 per course: room used, easier moves at A < 0.9, the bound (5 + E + appropriate easier)/needed;
- for advanced under the committed prior: the visited Model B states at needed decisions, the greedy
  action there, Q(KEEP) − Q(DECREASE_ZONE) and Q(KEEP) − Q(INCREASE_REPS) (action gaps, read-only from
  the prior), and the exact P(HIGH) of the next set at each visited state (kernel, §5.2). The
  INCREASE_ANGLE gaps, update counts and angle-3 successor values at angle-2 states are ALG-002's
  **E-R12d** and are cited, not recomputed (§4.9);
- completion vs mean D per policy (the trade-off figure).
- **Reference policy R\*** (diagnostic only, never deployable, labelled "constructed to probe the
  metric's ceiling"): the rule, plus "at a MEDIUM decision, take the first valid easier action". It shows
  whether an advanced score near 0.9 is reachable at all by regaining room. It is reported only in E1's
  reachability table, with its completion and D, and is not compared as a candidate policy.

**E2 Safety guards at evaluation (no training).** Committed prior × {no guard, D-048 only, D-055 only,
both}; 5 evaluation seeds; original metric + completion + D. Measures: share of decisions where the guard
changed the greedy action (state-weighted, complementing "39 of 180 states" of ALGORITHM_AUDIT §1.5).

**E3 Reward analysis (no training, no redesign).** At every Model B state where advanced makes a needed
decision under the committed guarded prior (from E1), and for each guard-permitted action a:
- one-step expected reward of the next set, per profile, under (i) the **training reward of the prior**
  (`pretrain_web_agent.reward_config()`, "spec", D-050; primary, because it produced the prior) and
  (ii) the D-034 default `simulation_example_reward_config()` (secondary);
- decomposition into terms (challenge g(A), quality, time, completion m/R, bonus, −P·quit, −change cost);
- for set index t+1 = 2..5 and a history of KEEP at d for the earlier sets (pre-registered
  approximation; ALG-001A E1 used the same), integrated over C_n with `capacity_nodes`;
- exact where the kernel allows: quit position, hit distribution, completion and challenge term
  (Poisson-binomial over `repetition_terms`), the quality term (closed-form expectation of
  clip(μ + σ_q z, 0, 1), linear in repetitions given m); the time term by vectorised Monte Carlo
  (4000 draws per cell, family 32). Cross-check against the real simulator + `reward_for_step` on 3 cells
  (≥ 4000 simulated sets each, agreement within 4 standard errors);
- the "mixture" gain: the per-profile one-step gains weighted by each profile's share of real training
  updates at that (s, a) (from the instrumented B0 run, E5);
- the committed prior's Q-values at the same (s, a) for comparison.
Output: which action the reward prefers myopically, for advanced alone and for the training mixture.
Analysis only; no reward is changed or proposed in this task. Complementary to, and not a duplicate of,
ALG-002 **E-R12a** (which fixed difficulty the spec reward favours per profile, KEEP-only courses): E3 is
per action at the states the prior actually visits. E-R12a's best-cell result is cited next to E3.

**E4 Simulator assumptions (no training; counterfactual patients built in the experiment, `profiles.py`
untouched).** Advanced differs from intermediate (the defaults) in four values: A0 160 vs 110, σ 3 vs 5,
φ 0.01 vs 0.02, T0 2.5 vs 3.0 (`profiles.py` l.121-125). Full 2^4 factorial of "advanced with a subset of
its values replaced by intermediate's" (16 variants, built with `dataclasses.replace` inside the
experiment). No new number is introduced. Each variant: committed prior guarded + rule; 5 evaluation
seeds; original metric, completion, D. Plus the exact "band map" of every real profile: set-1
[quit, LOW, MEDIUM, HIGH] at all 60 difficulties (PA-2). Labelled "counterfactual patient, not a profile
of the simulator". Requires DR-2.

**E5 Training arms (the only experiment that trains; budget §4.5).** Replicated pre-training loop (§4.4),
identical to `pretrain("B", guard=False)` except where stated; checkpoints of the Q-table at 7,500,
15,000 and 30,000 sessions (nested, one run per seed); each checkpoint evaluated frozen on seed 77,
guarded and unguarded.

| Arm | Change vs deployed | Seeds | Purpose |
|---|---|---|---|
| B0 (control) | none | 5 deployed + 5 new | control; E0b; ensemble analysis (E6); budget (HB-1); per-profile visitation counts |
| G-train | trained with both guards (`make_gate(guard=True)`) | 5 deployed | F-8 / R-7 train vs run-time mismatch (2×2 with the evaluation gate) |
| Q0 | `planning_steps = 0` (Dyna-Q with n = 0 = Q-Learning, ALGORITHM_AUDIT §1.6 R1), same 30,000 real sessions | 5 deployed | direct-RL-only vs planning at equal real experience |

Instrumentation (B0 only): per (s, a) and per profile, the number of real updates (`StepRecord` of each
training session, profile known from the round-robin index). No change to learning.

Coordination with ALG-003: ALG-003 owns the planning-budget sweep (0..100) and the empirical-model learner.
ALG-003E runs only Q0 (n = 0) at the deployed configuration and reports it as the root-cause contrast for
the 68 % / 1 % numbers. If `results/alg003/` already contains per-profile appropriate/wrong/completion for
n = 0 and n = 100 under the deployed configuration (D-050 reward, D-051 courses, D-052, guard-free
training, 30,000 sessions, seed-77 evaluation), the Developer **cites them instead of running Q0** and
records which source was used.

**E6 Ensemble averaging (no extra training; uses B0).** From the 10 B0 agents at 30,000 sessions:
- the deployed ensemble (5 deployed seeds) vs each of its members (paired, descriptive);
- the new-seed ensemble (5 new seeds) vs its members;
- 20 random 5-of-10 ensembles (family 33) and ensemble sizes 1, 2, 3, 5, 10 (random subsets);
- for every ensemble: original metric per profile, completion, D; and the share of states where the
  ensemble's greedy guarded action differs from the majority vote of its members' greedy actions
  (diagnostic only; the vote is not proposed);
- the ALG-002 C-12 mechanism measured on the **Dyna-Q** tables (ALG-002 hands the Dyna-Q prior's root
  cause to ALG-003E, ALG-002 PLAN l.184): the number of (s, a) pairs updated in some but not all members,
  and how many of them are the greedy action of a member but not of the ensemble. ALG-002's **E-R12c**
  (the same question for pure Q-Learning tables) is cited next to it, not re-run.
Subset ensembles share agents and are not independent; this is stated with every table.

**E7 Pre-training vs run-time differences (guards; ALG-001 F-8 / R-7).** 2×2 from E5 and E2:
{trained without, with guards} × {evaluated without, with guards}, original metric, completion, D,
plus the untrained-permitted-pair count (ALG-001A T3: 5 pairs, state 27). Online learning in the app
(ε = 0.05, planning from an empty model, R-6) is **out of scope** (ALG-003).

**E8 State representation (consumed, not re-run).** From ALG-001 Cycle 2 outputs
(`results/alg001/state_representation/runs.csv`, `differences.csv`; plan R2.6-R2.9): appropriate M3(i)
(identical to the original metric), M3(ii) (feasible-only) and completion, per profile, for B0, Bt, BF,
BH, BO (oracle, not deployable), B0-term and B0-true, guarded and unguarded, at their B_max. Mapped into
the attribution table with their own CIs and verdicts. If the outputs do not exist when ALG-003E runs,
the row is reported as "pending ALG-001 Cycle 2" and **no substitute arm is run** (no duplication).
Their B_max may be below 30,000; the comparison is then within their run (their B0), never against the
deployed numbers.

### 4.4 Replicated training loop and its equivalence gate

`experiments/root_causes.py` gets `train_model_b(seed, *, planning_steps, guard_in_training,
sessions_per_profile, checkpoints, record_visits) -> TrainedRun` that reproduces
`pretrain_web_agent.pretrain("B", guard, history)` (l.147-200) step for step: `make_streams(seed)`,
`DynaQAgent(ModelBStateSpace(...).size, NUMBER_OF_ACTIONS, spec_example_config(),
DynaQConfig(planning_steps, LAST_OBSERVATION), streams.exploration, streams.planning)`, courses of
`COURSE_SESSIONS` with new patients per profile from `streams.patient`, `run_episode_model_b(...,
continue_across_sessions=True)`. Reuse `pretrain_web_agent` constants and functions through
`importlib` (as `evaluate_web_agent._pretrain_module`, l.70-75) instead of copying values.

Equivalence gate (mandatory, a committed test): for 2 seeds and a reduced budget (e.g. 40 sessions per
profile), `train_model_b(..., planning_steps=100, guard_in_training=False)` gives a Q-table and
`update_counts` **bitwise equal** to `pretrain("B", guard=False)` on a module instance with
`SESSIONS_PER_PROFILE` set to the same value; the same for `guard_in_training=True` vs `pretrain("B",
guard=True)` and for `planning_steps=0` vs a module instance with `PLANNING_STEPS = 0`. Checkpoint copies
must be independent of the continuing agent. Visit recording must not change any Q-value (compare with
and without).

Metric equivalence (mandatory, a committed test): the new metric function reproduces
`evaluate_web_agent._evaluate` counts exactly for `rule_baseline` and `fixed_start` (no training needed;
`_evaluate` does not use `agent_b` for them), on a module instance with `EVALUATION_SESSIONS` reduced.

### 4.5 Compute budget (≈ 30 minutes total) and stop rule

- Pilot first (recorded in `results/alg003e/preregistration.json` before the main run): one B0 training
  of 600 sessions with n = 100, one with n = 0, one frozen evaluation (1800 sessions), one E3 cell, one E4
  variant. Project the total for: E5 (10 B0 + 5 G-train with n = 100 at 30,000 sessions, 5 Q0),
  checkpoint evaluations, E1-E4, E6, bootstrap.
- If the projection is ≤ 30 min on 2 worker processes (`ProcessPoolExecutor(max_workers=2)`, as the
  existing scripts): run as planned.
- If not, reduce in this pre-registered order until it fits, and record each step: (1) drop the 5 new
  B0 seeds (E6 then uses only the deployed ensemble vs its members, no subset ensembles); (2) drop the
  7,500 checkpoint; (3) E4 with single swaps only (4 variants + baseline) instead of 2^4; (4) G-train with
  3 seeds (then flagged "below the 5-seed rule"). If it still does not fit: stop and report (DR-4).
- Measured wall time per experiment goes to `timing.csv`.

### 4.6 Metric sensitivity variants (reported next to the original, never replacing it)

| ID | Variant | Why it is informative | Label |
|---|---|---|---|
| S0 | **original** (§3.2) | the reported metric | "spec metric IV, interpreted (original)" |
| S1 | feasible-only: needed decisions with no valid action in the needed direction removed from the denominator (= ALG-001 Cycle 2 M3(ii); guards never block the needed direction, §3.3, so "valid" = "permitted") | separates the grid ceiling from the policy | "SENSITIVITY S1" |
| S2 | micro-average over all profiles (pooled decisions) instead of the macro mean of l.182-186 | shows the weight of the "all" aggregation | "SENSITIVITY S2" |
| S3 | the original metric restricted to decisions t = 1..3 and to t = 4 separately | the last decision of a session is followed by the next session at the same level (D-051) | "SENSITIVITY S3" |
| S4 | decoupled thresholds (needed defined by thresholds different from the rule's/guards') | tests the coupling of §3.3 directly | **not run unless DR-3 supplies the values**; the planner does not choose them |

Companion descriptive measure (not a variant): among appropriate harder moves, the share followed by a
completed next set (consequence of the change).

### 4.7 Pre-registered hypotheses

Primary scale: original metric, seed-77 evaluation (training arms) or 5 evaluation seeds (fixed policies).
"Holds" / "fails" for identities; for comparisons the D-042 rule: `positive` / `negative` / `inconclusive`
from the paired bootstrap CI (`paired_verdict`), applied mechanically and written to `hypotheses.csv`.

| ID | Cause | Prediction | Test |
|---|---|---|---|
| HE-1 | metric coupling | rule: appropriate = 1 − infeasible/needed and wrong = 0, exactly, every profile and seed | E1 count identity |
| HE-2 | metric + guards | guarded policies: wrong = 0 exactly; the unguarded committed prior has wrong > 0 for at least one profile | E1, E2 |
| HE-3 | grid ceiling (advanced) | rule, advanced: infeasible share ≥ 0.8; the M5 bound < 0.9 in every course of the rule and of the committed prior | E1 |
| HE-4 | policy (advanced) | committed prior, advanced: ≥ 95 % of needed decisions are harder-needed, at angle level ≤ 2, executed as KEEP | E1 |
| HR-a | reward × simulator | for advanced, the one-step expected training reward of INCREASE_ANGLE is below KEEP at every advanced-visited state (gain smaller than the 0.25 change cost) | E3 |
| HR-b | reward | at advanced-visited (d, HIGH) states with zone level ≥ 1, DECREASE_ZONE has a positive one-step net gain over KEEP for advanced alone, while the prior's Q(KEEP) > Q(DECREASE_ZONE) | E3 |
| HR-c | state aliasing | the visitation-weighted (mixture) one-step gain of DECREASE_ZONE at those states is below the advanced-only gain | E3 + E5 visits |
| HS-1 | simulator | among the four single swaps, σ (3 → 5) raises the prior's advanced appropriate the most; the A0 swap (160 → 110) changes it less than the σ swap | E4 |
| HS-2 | simulator | advanced's set-1 P(MEDIUM) is highest at zone level 0 and below intermediate's at every difficulty with zone level ≥ 1 | E4 band map (exact) |
| HS-3 | aliasing | at the Model B states where advanced makes needed decisions, the majority of real training updates come from other profiles | E5 visits |
| HG-1 | guards at evaluation | removing the guards gives wrong > 0, and guarded appropriate ≥ unguarded appropriate for every profile | E2 |
| HG-2 | guards at training | two-sided (no direction; D-048 showed seed instability) | E5 G-train vs B0, E7 |
| HN-1 | ensemble | all-profile appropriate: ensemble > mean of its members in the majority of ensembles of E6 | E6 |
| HN-2 | ensemble | advanced appropriate and advanced D: ensemble < mean of its members in the majority of ensembles | E6 |
| HQ-1 | planning | two-sided, no direction (ALG-003 rule: do not assume Dyna-Q wins) | E5 Q0 vs B0 (or ALG-003 results) |
| HB-1 | training budget | advanced appropriate at 30,000 ≤ at 7,500 sessions (D-053 direction) | E5 checkpoints |
| HT-1 | state representation | no new prediction; ALG-001 Cycle 2 HR-1..HR-7 verdicts are cited | E8 |

Reporting rule: every hypothesis is reported with its verdict, also when inconclusive or failed; analyses
added after seeing results are labelled "exploratory".

### 4.8 Final attribution table (deliverable)

One row per candidate cause (TASK.md l.17-26): state representation, Q-Learning updates, Dyna-Q planning,
reward design, simulator assumptions, safety constraints, metric definition, ensemble averaging,
pre-training vs run-time. Columns: experiment, contrast, Δ all-profile appropriate [CI], Δ advanced
appropriate [CI], Δ rule appropriate (where the factor affects the rule), Δ completion [CI], classification:
- **structural** (an identity of the metric or of the grid, E1);
- **contributes** (CI of Δ excludes 0);
- **no measurable contribution** (CI includes 0 and its width is stated);
- **pending dependency** (E8 or ALG-003 results missing).
"Q-Learning updates" (the update rule itself) is ALG-002's question; this row cites ALG-002's verdict if
available and otherwise says "not assessed here".

### 4.9 Coordination with ALG-002's R-12 diagnostics (Orchestrator note, 2026-12-20)

ALG-002 PLAN §7.6 (l.706-727) already plans four R-12 measurements. ALG-003E **references them and does
not re-implement them**; if their outputs are missing when ALG-003E runs, the cell is "pending ALG-002".

| ALG-002 | What it measures | Used in ALG-003E as | ALG-003E's own, non-overlapping part |
|---|---|---|---|
| E-R12a | reward-optimal fixed difficulty per profile, spec reward (KEEP-only courses) | evidence for the reward row and HR-a (angle) | E3: per-action one-step reward at the prior's visited states, with the advanced-vs-mixture split |
| E-R12b | pure Q-Learning trained on advanced only vs the six-profile mixture (above-90° behaviour) | evidence for the aliasing / mixture cause (HR-c, HS-3) | E5 visitation shares per profile in the Dyna-Q B0 runs; no single-profile training here |
| E-R12c | per-seed QL tables vs their averaged table (C-12) | evidence for the ensemble row (QL) | E6: the same mechanism on the Dyna-Q B0 tables (ALG-002 hands this root cause to ALG-003E) |
| E-R12d | read-only prior: Q(INCREASE_ANGLE) − max at visited angle-2 states, update counts, angle-3 successor values | evidence for R-12 and HE-4 | E1: the zone and repetition action gaps at advanced's needed decisions; metric decomposition |

The existing metric IV definition stays primary everywhere; any "feasible" variant (S1) is a labelled
sensitivity analysis only (§4.6, D-091).

## 5. Design: profile audit (Part 2)

### 5.1 Sources that exist for the profile values (quoted; nothing else exists)

- S-A, `backend/simulation/profiles.py` l.3-6: "The values were chosen only so that the profiles span the
  example difficulty configuration (D-027). They come from no clinical data and no literature, and they
  must never be presented as clinical values."
- S-B, `docs/RESEARCH_NOTES.md` §6 l.105-108: "No number comes from clinical data or literature … The
  method (hand-defined probabilistic user models for developing the algorithm) is supported by Tsiakas §5;
  no value is." And l.146-147: "No value was changed from the plan after the tests ran."
- S-C, `docs/DECISIONS.md` D-032 (l.261-282): the model structure (capacity vs demand, exogenous
  improvement, fatigue latent, fixed draw order); "all profile values are [SIM] and not clinical".
- S-D, `workflow/tasks/DEV-004/PLAN.md` §4.5 l.244-249, the intended behaviour: "`limited` struggles above
  60 deg and often quits at 150 deg; `intermediate` handles up to about 90-120 deg; `advanced` handles
  150 deg; `fatigue_sensitive` degrades over long sets; `gradually_improving` moves from `limited`-like
  toward `intermediate`-like capacity over about 8 sessions; `variable` differs strongly between sessions."
- S-E, `docs/RESEARCH_NOTES.md` §6.4 l.184: profile parameters were fixed before any reward or agent
  existed (anti-circularity).

So every **value** is "assumption, no source" (justified only by S-A's design intent and S-D's intended
behaviour). The **formula structure** is an engineering assumption recorded in S-C; the method is
supported by Tsiakas §5 per S-B (not checked by this planner; the PDF was not read).

### 5.2 Parameter table (to be generated from `get_profile`, not typed by hand)

Values from `profiles.py` l.92-146. Roles from `patient.py`. "Evidence" is "assumption" for every row.

| Symbol / code name | limited | intermediate | advanced | fatigue_sensitive | gradually_improving | variable | Mathematical role (`patient.py`) | Source / justification | Evidence or assumption | Expected effect (to verify in 5.3) |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 `reach_capacity_deg` | 70 | 110 | 160 | 110 | 70 | 110 | C_n = (A0 + g·n)·exp(σ_day δ_n) l.148-150; A_k = C_n(1 − κF) l.195; d_k = θ/A_k l.198; aim = min(θ, A_k) l.208 | S-A, S-D (span the 30-150° grid); no source | assumption, no source | θ > A_k: systematic error θ − A_k (accuracy falls), strain d_k − 1 (quit risk), time ×d_k. Advanced: A0 above the largest angle (150°), so capacity binds only on low-capacity days (δ < ln(150/160)/0.03 ≈ −2.15) |
| σ `precision_sd_deg` | 8 | 5 | 3 | 5 | 8 | 7 | spread of e_k: σ(1 + νF) l.210; hit if \|e_k − θ\| ≤ τ l.213 | S-A; no source | assumption, no source | if capacity does not bind: per-rep hit = 2Φ(τ/(σ(1+νF))) − 1; sets the zone level at which a profile enters the 0.6-0.9 band |
| φ `fatigue_per_rep` | 0.03 | 0.02 | 0.01 | 0.08 | 0.03 | 0.02 | F ← min(1, F + φ d_k) l.225 | S-A, S-D ("degrades over long sets" for fatigue_sensitive) | assumption, no source | fatigue growth per repetition; drives κ, ν and strain |
| ρ `recovery_between_sets` | 0.5 | 0.5 | 0.5 | 0.3 | 0.5 | 0.5 | F ← (1 − ρ)F between sets l.179 | S-A, S-D; no source | assumption, no source | carry-over of fatigue to later sets → set-index dependence (ALGORITHM_AUDIT §1.3: 39 % quit at set 5 for fatigue_sensitive) |
| κ `reach_loss_at_full_fatigue` | 0.2 | 0.2 | 0.2 | 0.3 | 0.2 | 0.2 | A_k = C_n(1 − κF) l.195 | S-A; no source | assumption, no source | capacity loss with fatigue → late-set accuracy loss and strain |
| ν `noise_increase_at_full_fatigue` | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | sd = σ(1 + νF) l.210 | S-A; no source | assumption, no source | precision loss with fatigue. **Identical in all profiles**: profile contrasts never exercise it |
| g `improvement_per_session_deg` | 0 | 0 | 0 | 0 | 5.0 | 0 | C_n uses A0 + g·n l.148; n = sessions started l.145 | S-D ("toward intermediate-like capacity over about 8 sessions": 70 + 5·8 = 110); no source | assumption, no source | exogenous linear growth. With D-051 courses of 20 sessions, n reaches 19: A0 + g·n = 165 > advanced's 160 (beyond S-D's intended range; to verify, PA-gi) |
| σ_day `session_variability_sd` | 0.03 | 0.03 | 0.03 | 0.03 | 0.03 | 0.15 | exp(σ_day δ_n) l.148-150 | S-D ("differs strongly between sessions"); no source | assumption, no source | day-to-day capacity factor; sd(log C_n) = σ_day exactly |
| T0 `seconds_per_rep` | 4.0 | 3.0 | 2.5 | 3.0 | 4.0 | 3.0 | t_k = T0·max(1, d_k)·(1 + F)·exp(σ_T z_t) l.217-222 | S-A; no source | assumption, no source | time per repetition. The reward's time thresholds 4 s / 12 s per rep (`set_reward.py` l.451) lie on this scale (circularity caveat, l.441-442): T0 = 4.0 puts limited and gradually_improving at the edge of the full time score |
| σ_T `time_noise_sd` | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.2 | lognormal factor l.221 | S-A; no source | assumption, no source | time variability; E[exp(σ_T z)] = exp(σ_T²/2) |
| σ_q `quality_noise_sd` | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 | 0.1 | q_k = clip(exp(−s_k) + σ_q z_q, 0, 1) l.215 | S-A; no source | assumption, no source | noise of the quality proxy; affects the reward's quality term only |
| s* `quit_strain_tolerance` | 0.3 | 0.5 | 0.5 | 0.5 | **0.5** | 0.5 | p_k = min(1, λ·max(0, s_k − s*)) l.203 | S-A; no source | assumption, no source | strain tolerated before any quit risk. Note: gradually_improving keeps 0.5, unlike limited (0.3), so it is "limited-like" in capacity but not in quitting |
| λ `quit_rate` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | same, l.203 | S-A; no source | assumption, no source | quit probability per unit of excess strain. **Identical in all profiles** |

Derived quantities to tabulate next to it: strain s_k = max(0, d_k − 1) + F (l.201), the quit condition
(no quit if s_k ≤ s*, RESEARCH_NOTES §6.3 P-4), and the F = 0 reset at session start (l.155).

### 5.3 Controlled simulations: does each profile behave as named?

Tools: the exact kernel of `experiments/mdp_validation.py` (`repetition_terms` l.169, `exact_set_outcome`
l.207, `exact_session_outcomes` l.226, `capacity_nodes` l.250, `session_outcomes_over_capacity` l.260),
integrated over C_n with the existing 80-node Gauss-Hermite rule. Monte Carlo with the real
`SyntheticPatient` only where the kernel has no closed form (time noise, between-session variance), seeds
family 32. Control profile: intermediate (= the defaults; every other profile is a set of deviations from
it). Histories: KEEP at the given difficulty for the earlier sets (as ALG-001A E1). Expected time per
repetition in closed form: E[t_k] = T0·max(1, d_k)·(1 + F_k)·exp(σ_T²/2).

| ID | Claim (name / S-D) | Pre-registered check | Kind |
|---|---|---|---|
| PA-2 | (map) | for every profile, 60 difficulties × set index 1..5: P(quit), P(LOW/MEDIUM/HIGH), F_end given completion, E[time/rep]; the "band map" = set-1 P(MEDIUM) | exact, descriptive |
| C-lim-1 | limited is weaker than intermediate | P(quit) ≥ and P(completed ∧ A ≥ 0.6) ≤ intermediate's at all 60 difficulties, set 1; count strict cases | exact |
| C-lim-2 | "struggles above 60°, often quits at 150°" | P(completed ∧ A ≥ 0.6) at 60° vs 90° (every zone/reps); P(quit, set 1) at 150° reported | exact, descriptive |
| C-int | "handles up to about 90-120°" | P(completed ∧ A ≥ 0.6) at 90°, 120°, 150° (zone ±10°, 5 reps), sets 1 and 5 | exact, descriptive |
| C-adv-1 | "handles 150°" | per-rep hit ≥ intermediate's at every difficulty and equal F; max over difficulties and sets 1..5 (worst KEEP history at the same d) of integrated P(quit) < 1e-6 | exact |
| C-adv-2 | (input to HE-3) | P(HIGH) at (4, 0, 3) for sets 1..5; P(HIGH) at (2, 1, 1) | exact |
| C-fs-1 | "fatigues faster" | F_end of every set > intermediate's at the same difficulty, set index and capacity; per-rep increment ratio φ_fs/φ_int = 4 at equal demand | exact (analytic + kernel) |
| C-fs-2 | "degrades over long sets" | completion of set 5 minus set 1 is more negative than intermediate's, at each difficulty where intermediate completes set 1 with P ≥ 0.5; count of difficulties where it holds | exact |
| C-gi-1 | "improves across sessions" | E[C_n] = (70 + 5n)·exp(σ_day²/2) increasing; P(completed ∧ A ≥ 0.6) at (2, 1, 1), set 1, non-decreasing in n = 0..19 | exact |
| C-gi-2 | "toward intermediate-like capacity over about 8 sessions" | n at which A0 + g·n equals 110 (n = 8) and 160 (n = 18); TV between gradually_improving's set-1 kernel at n = 8 and intermediate's at n = 0, at (2, 1, 1) and (3, 1, 1) | exact, descriptive |
| C-gi-3 | improvement is exogenous (D-032) | mean C_n per session index under fixed_start vs rule, 2000 patients each: difference CI contains 0 | MC |
| C-var-1 | "differs strongly between sessions" | sd(log C_n) = 0.15 vs 0.03 (analytic); between-session share of the variance of the session-mean accuracy at (2, 1, 1) over 20 sessions, 2000 patients: variable > intermediate (bootstrap CI of the difference) | analytic + MC |
| C-var-2 | noisier time and quality | sd of log(time/rep) at fixed F: σ_T = 0.2 vs 0.1 (analytic); sd of the quality proxy (MC) | analytic + MC |
| PA-4 | interaction with the evaluation protocol | per profile, the share of decisions that are "needed" (harder / easier) under fixed_start and under the rule, seed 77 (links the profile audit to HE-3, HE-4) | MC (from E1) |
| PA-5 | parameters never contrasted | ν and λ are identical in all profiles; any conclusion about them is outside the profile set | code reading |

Verdict per claim: "behaves as named", "does not behave as named" (with the numbers), or "descriptive"
for claims with no pre-registered threshold (S-D's "about", "often"). No profile value is changed whatever
the result; deviations are recorded as Phase 5 inputs (DR-5).

## 6. Implementation steps, files and expected mathematical behaviour

### 6.1 Steps (in order)

1. Read the end of `docs/DECISIONS.md`, the ALG-001 Cycle 2 / ALG-002 / ALG-003 plans and `results/alg001/`,
   `results/alg003/` (existence only). Record the D-numbers and seed families taken (§4.2, §8).
2. Write `experiments/root_causes.py` metric functions (§6.3) and the metric equivalence test (§4.4).
3. Write the replicated training loop and its bitwise equivalence test (§4.4).
4. Write `experiments/profile_audit.py` (exact-kernel maps and the claim checks of §5.3) and its tests.
5. Write the pre-registration snapshot (`results/alg003e/preregistration.json`: hypotheses §4.7, seeds
   §4.2, budgets and stop rule §4.5, variants §4.6, claims §5.3) **before** the pilot; then the pilot and
   the projection (appended to the same file, timestamped, before the main run).
6. Run E0. If E0 fails, stop and report.
7. Run E1-E7 and the profile audit; collect E8 (or mark pending).
8. Write the documentation (§6.2), IMPLEMENTATION.md Cycle 1, the decisions, the journal and current state.
9. Full test suite; prior SHA-256 unchanged; `git status` shows no change under `backend/`, `docs/js/**`,
   `docs/tests/golden/**`.

### 6.2 Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `experiments/root_causes.py` | new: metric functions, replicated training loop, E0-E8, CLI (`--help` side-effect free, `use_utf8_output()`, `--quick`, `--out-dir`, default `results/alg003e/root_causes`) | developer |
| `experiments/profile_audit.py` | new: parameter table from `get_profile`, exact maps, claim checks, CLI (same conventions, default `results/alg003e/profiles`) | developer |
| `tests/test_alg003e_root_causes.py` | new (§8) | developer |
| `tests/test_alg003e_profile_audit.py` | new (§8) | developer |
| `tests/test_cli_console_encoding.py` | register the two CLIs only if this test enumerates CLIs | developer |
| `docs/EVALUATION_ROOT_CAUSES.md` | new: §3 metric definitions and propositions with proofs, experiment results, attribution table §4.8, hypotheses with verdicts, limitations | developer |
| `docs/PROFILE_AUDIT.md` | new: §5.2 table (generated values), §5.3 results with verdicts, Phase 5 inputs | developer |
| `docs/WEB_AGENT_EVALUATION.md` | append one section "Root-cause analysis (ALG-003E)" with a pointer and the key decomposition; **existing tables and text unchanged** | developer |
| `docs/RESEARCH_NOTES.md` | §6: one pointer line to `PROFILE_AUDIT.md` | developer |
| `docs/DECISIONS.md` | append the Proposed entries of §8.2 (no status change) | developer |
| `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` | entries (CLAUDE.md §7) | developer |
| `workflow/tasks/ALG-003E/IMPLEMENTATION.md` | Cycle 1 report | developer |
| `tests/review/test_alg003e_*.py`, `workflow/tasks/ALG-003E/REVIEW.md` | independent checks | reviewer |
| `ALGORITHM_AUDIT.md` | **not** changed by this task (not in the Developer's ownership in CLAUDE.md §10); the Orchestrator or ALG-003 Part 3 may cite `docs/EVALUATION_ROOT_CAUSES.md` | Orchestrator |
| `backend/**`, `scripts/**`, `docs/js/**`, `docs/tests/golden/**`, `profiles.py` values | **no change** | — |

No new dependency (numpy, pytest, standard library only). No backend module imports `experiments`
(D-043, tested).

### 6.3 Public interfaces (proposal; names may be adjusted, the semantics may not)

```python
# experiments/root_causes.py
@dataclass(frozen=True)
class DecisionRecord:            # one logged decision, everything the metric needs
    profile: str; course: int; session: int; decision: int          # decision = t (1..N-1)
    state: DifficultyState; level: PerformanceLevel; accuracy: float | None
    proposed: Action; executed: Action; overridden: bool
    next_completed: bool                                             # the next set was completed

def classify(record, difficulty, thresholds=(0.6, 0.9)) -> DecisionClass
    # needed_direction in {-1, 0, +1}; executed_direction; feasible (a VALID action exists in the
    # needed direction); appropriate; wrong. thresholds default to the performance config values,
    # read from simulation_example_performance_config(), never typed as literals.
def metric_counts(records, difficulty) -> MetricCounts          # per profile: all §3.2 counts
def original_metric(counts_by_profile) -> dict                    # exactly evaluate_web_agent l.134-139 + l.182-186
def sensitivity_s1(...), sensitivity_s2(...), sensitivity_s3(...) # §4.6, separate names, separate columns
def course_room_bound(records_of_course, start, difficulty) -> float   # Proposition M5
def train_model_b(seed, *, planning_steps, guard_in_training, sessions_per_profile,
                  checkpoints, record_visits) -> TrainedRun       # §4.4
def evaluate_policy(policy_or_agent, *, guarded, evaluation_seed, profiles, sessions=300) -> list[DecisionRecord]
def load_committed_prior(path) -> DynaQAgent                     # read-only
```

```python
# experiments/profile_audit.py
def parameter_rows() -> list[dict]                 # from get_profile + a role/line/source table (§5.2)
def outcome_map(profile, *, session_index=0, sets=5) -> np.ndarray   # (60, sets, 4) over C_n
def expected_step_reward(profile, state, action, set_index, reward_config, *, mc_draws, rng) -> RewardTerms
def claim_checks(...) -> list[ClaimResult]         # §5.3, each with value(s), verdict, kind
```

`expected_step_reward` lives in `profile_audit.py` or `root_causes.py` (Developer's choice) and serves E3.

### 6.4 Expected mathematical behaviour (invariants the tests check)

- `original_metric` equals `evaluate_web_agent._evaluate` counts exactly (same records).
- For every record: appropriate and wrong are exclusive; appropriate ⇒ needed; wrong ⇒ needed;
  feasible = False ⇔ (needed = +1 ∧ d = (4, 0, 3)) ∨ (needed = −1 ∧ d = (0, 2, 0)) on the D-027 grid
  (derived from `valid_actions`, not hard-coded).
- Boundaries: A = 0.6 is not "easier needed"; A = 0.9 is "harder needed"; one ulp below each flips
  (operators < and ≥ as in l.126, l.130).
- Proposition M1: for the rule (plain or guarded gate) appropriate·needed = needed − infeasible and
  wrong = 0, as integer counts.
- Proposition M2: with the guarded gate, wrong = 0 for any policy, including a random-proposal policy
  (test with a seeded random policy).
- M5: the room bound ≥ the observed course appropriate for every course of every policy.
- S1 ≥ S0 for every policy and profile; S1 = S0 when there is no infeasible decision.
- S2 equals S0 when every profile has the same number of needed decisions (hand-built case).
- Exact kernel: category probabilities sum to 1 within 1e-12 (already tested in ALG-001; reuse);
  `expected_step_reward` challenge term equals Σ_k pmf(k)·g(k/R) exactly; the quality term equals the
  closed form E[clip(μ + σZ, 0, 1)] = μ·[Φ((1−μ)/σ) − Φ(−μ/σ)] + σ·[φ(−μ/σ) − φ((1−μ)/σ)] + [1 − Φ((1−μ)/σ)]
  (verified against MC within 4 SE); with σ_q = 0 it reduces to clip(μ, 0, 1).
- Angle invariance (HR-a premise): for any profile, if θ' ≤ A_k for every repetition, the per-repetition hit
  probabilities at (θ', τ) equal those at (θ, τ) for the same F sequence; the fatigue sequence differs
  only through φ·d_k.
- Profile table: generated values equal `get_profile(name)` field by field (no transcription).
- Determinism: same seeds ⇒ identical CSVs (except `timing.csv`).

## 7. Risks and dependencies

- **E0 may fail.** The committed prior is rounded to 6 decimals; ties then resolve to KEEP
  (`q_learning.py` l.290) and can change greedy actions. Mitigation: E0b compares greedy guarded actions
  and reports any tie-induced difference; E0a's 2-decimal match is required for reporting.
- **Model A numbers are stale** (WEB_AGENT_EVALUATION l.12-18): excluded from reproduction (§3.3 M4).
- **Dependencies:** ALG-001 Cycle 2 outputs (E8), ALG-003 planning results (E5 Q0 substitute), ALG-002
  verdict (attribution row "Q-Learning updates"). Missing ones are "pending", never replaced by guesses.
- **Parallel work:** ALG-002 and ALG-003 planners may claim decision numbers and seed families at the
  same time (§4.2, §8.2). The Developer re-checks at implementation time.
- **Compute:** heavy part is E5 (≈ 15 Model B trainings with n = 100). The stop rule §4.5 is applied
  mechanically and disclosed.
- **Statistical:** 5 training seeds give coarse percentile CIs; subset ensembles are dependent; fixed-
  policy CIs reflect patient sampling only, not training variance. Stated with every table.
- **Interpretation risk:** structural findings (M1, M2, M5) must not be presented as "the agent is fine";
  they show what the metric can measure. Conversely the 68 % is not to be "explained away".
- **Counterfactual risk (E4):** swapped-parameter patients are not simulator profiles; labelled as such.
- **E3 approximation:** the KEEP-history for fatigue is an approximation of the real history; cross-
  checked on 3 cells with the real simulator; the one-step reward is not the Q-value (value scale
  ALG-001A T3).
- **No clinical meaning:** "advanced", "limited" etc. are simulator labels (RESEARCH_NOTES §6.5).

## 8. Decisions

### 8.1 Decisions required (human approval)

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| DR-1 | Operational definition of spec §4.9 IV (who decides "a change is required"?) | (a) keep the current interpretation (rule thresholds, §3.2); (b) an advisor-defined one | keep (a) as **the** reported metric in this task; report S1-S3 only as labelled sensitivity; take the question to the advisor (it is already flagged at WEB_AGENT_EVALUATION l.108-109) | mathematical / academic |
| DR-2 | May E4 use counterfactual "advanced" patients whose values are partly replaced by intermediate's (built in the experiment, `profiles.py` untouched)? | (a) yes, labelled counterfactual; (b) no, kernel band map only | (a): no new number is introduced and it is the only way to attribute the 1 % to a parameter | mathematical (simulation method) |
| DR-3 | Decoupled-threshold sensitivity S4 | (a) not run; (b) run with values supplied by the owner/advisor | (a) unless values are supplied; the planner does not choose thresholds | mathematical (values: clinical TBD) |
| DR-4 | Compute beyond ≈ 30 min if the stop rule §4.5 is exhausted | (a) stop and report; (b) extend | (a) | resource |
| DR-5 | What to do with profile claims that fail (e.g. gradually_improving exceeding its intended range in 20-session courses; parameters ν, λ never contrasted) | (a) record as Phase 5 inputs only; (b) change values now | (a): Phase 5 is out of scope (TASK.md l.41-42) and values must not change after agents exist (RESEARCH_NOTES §6.4 item 4) | simulation design |
| DR-6 | If ALG-001 Cycle 2 outputs are missing when ALG-003E runs | (a) "pending" row; (b) ALG-003E runs its own representation arms | (a): avoids duplication (handoff rule) | process |
| DR-7 | Reporting the constructed reference policy R* (E1) | (a) report in the reachability table only, labelled non-deployable; (b) omit | (a): it answers "can the metric reach 90 % on advanced at all?" | mathematical |

No clinical threshold, difficulty value or Model B approval is decided here. Every value stays [SIM].

### 8.2 Proposed decisions to append (statuses: Proposed)

Numbering: decision IDs are allocated centrally by the Orchestrator (note of 2026-12-20): ALG-001 has
D-068..D-076, ALG-002 D-077..D-081, ALG-003 D-082..D-089, and **ALG-003E uses only D-090..D-097**. The
last entry written in `docs/DECISIONS.md` at planning time is D-074 (l.1055). This plan uses three IDs;
D-093..D-097 stay unused unless the Developer needs a further Proposed entry (then the next one in range).

| Label | ID | Content |
|---|---|---|
| D-E1 | **D-090** | ALG-003E root-cause design: opt-in experiments E0-E8, committed prior read-only, replicated training loop with a bitwise equivalence gate, pre-registered hypotheses, original metric always first; results descriptive [SIM] |
| D-E2 | **D-091** | Metric reporting convention: the existing §4.9 IV definition stays the **primary** reported metric; tables also disclose the rule/guard/metric threshold coupling, the infeasible share and sensitivity S1-S3 (S1 = "feasible-only"), each a labelled sensitivity analysis only; S4 only with human-supplied values (DR-3); the operational definition remains an advisor decision (DR-1) |
| D-E3 | **D-092** | Profile audit: every profile value is classified "assumption, no source" (S-A, S-B); claim results recorded as Phase 5 inputs; no parameter change (DR-5) |

## 9. Acceptance criteria

- **AC-1** No change under `backend/`, `scripts/`, `docs/js/**`, `docs/tests/golden/**`; `profiles.py`
  and the reward defaults unchanged (`git status`/`git diff` evidence). SHA-256 of
  `docs/js/model/dyna_q_prior.json` identical before and after every run (recorded).
- **AC-2** `experiments/root_causes.py` and `experiments/profile_audit.py` exist, import only numpy, the
  standard library, `backend`, `experiments` and (via importlib) `scripts/pretrain_web_agent.py` /
  `scripts/evaluate_web_agent.py`; no backend module imports them; both CLIs have a side-effect-free
  `--help`, `--quick` and `--out-dir`.
- **AC-3** IMPLEMENTATION.md states every metric of §3.2 with file:line, the threshold coupling table of
  §3.3, and Propositions M1-M5 with proofs (M5 as a bound plus measurement); the "None" branch count is
  reported (expected 0).
- **AC-4** Metric equivalence test passes: the new metric reproduces `evaluate_web_agent._evaluate`
  counts exactly for `rule_baseline` and `fixed_start`.
- **AC-5** Training-loop equivalence test passes bitwise (Q-table and update counts) for n = 100 without
  guards, n = 100 with guards and n = 0, on 2 seeds at a reduced budget; visit recording changes no
  Q-value; checkpoints are independent copies.
- **AC-6** E0 reproduction: E0a matches the published ensemble, rule and fixed columns to 2 decimals and
  E0b gives max |ΔQ| ≤ 5e-7 with identical greedy guarded actions; or, if not, the run stopped and the
  difference is reported (then AC-7..AC-12 are "not run").
- **AC-7** `preregistration.json` (hypotheses §4.7, seeds §4.2, stop rule §4.5, variants §4.6, claims
  §5.3) is written before the pilot, and the pilot projection before the main run (timestamps in
  `timing.csv`); no hypothesis, seed or threshold is changed afterwards; any reduction follows §4.5 in
  order and is disclosed.
- **AC-8** E1-E7 run as specified, with ≥ 5 seeds per comparison (training seeds for E5-E7, evaluation
  seeds for E1-E4) and percentile bootstrap 95 % CIs (10,000 resamples, family 33); counts behind every
  ratio are written; total measured wall time ≤ ≈ 30 min or the stop rule was applied and reported.
- **AC-9** Every table shows the original metric first; S1-S3 only in columns labelled "SENSITIVITY";
  S4 absent unless DR-3 supplied values; R* only in the reachability table, labelled non-deployable;
  E4 variants labelled "counterfactual patient".
- **AC-10** E8 either cites ALG-001 Cycle 2 outputs (file, row, arm) or is marked "pending"; E5 Q0 either
  runs or cites ALG-003 outputs with the source named; no representation arm is re-implemented.
- **AC-11** `hypotheses.csv` gives a verdict for HE-1..HB-1 (HT-1 cited) by the mechanical rule of §4.7;
  failed and inconclusive hypotheses are reported.
- **AC-12** `docs/EVALUATION_ROOT_CAUSES.md` contains the attribution table of §4.8 with one row per
  TASK.md cause (l.17-26), each classified (structural / contributes / no measurable contribution /
  pending), with Δ values and CIs on the original metric for all profiles and advanced, and explicit
  answers to: why 68 %, why ≈ 1 % for advanced, why ≈ 100 % completion, why 86 % for the rule.
- **AC-13** `docs/PROFILE_AUDIT.md` has one row per parameter × profile as in §5.2, generated from
  `get_profile` (test-checked), with role (file:line), the source quoted (S-A..S-E) or "assumption, no
  source", evidence class and expected effect; no invented source.
- **AC-14** Every claim of §5.3 is checked with the method stated (exact kernel where listed) and has a
  verdict with its numbers; Monte Carlo parts state seeds and sample sizes.
- **AC-15** WEB_AGENT_EVALUATION.md gains only an appended, clearly titled pointer section; its existing
  numbers and text are unchanged (diff shows additions only).
- **AC-16** Decisions D-090, D-091, D-092 appended as Proposed (only IDs in D-090..D-097 used); no status
  of an existing decision changed.
- **AC-19** No ALG-002 R-12 measurement (E-R12a..d) is re-implemented; the documents cite them where §4.9
  says so, or mark them "pending ALG-002".
- **AC-17** No new dependency; no clinical value introduced; every number labelled [SIM].
- **AC-18** Full suite passes (`.venv\Scripts\python.exe -m pytest`, warnings as errors); new tests add
  ≤ about 30 s; `learning/DEVELOPMENT_JOURNAL.md` and `learning/CURRENT_STATE.md` updated.

## 10. Test strategy

Developer tests (fast; `--quick` paths; fixed seeds):
- `tests/test_alg003e_root_causes.py`:
  - `classify` on hand-built records: each of the needed/direction/feasible combinations; A exactly 0.6
    and 0.9 and one ulp below; A = None; corner states (4, 0, 3) and (0, 2, 0) and one neighbour each;
    thresholds read from the performance config (a monkeypatched config changes the result);
  - metric equivalence with `evaluate_web_agent._evaluate` (AC-4), with `EVALUATION_SESSIONS` reduced on
    a loaded module instance;
  - Propositions M1/M2 on short seeded runs (rule plain and guarded; a seeded random-proposal policy with
    guards); M5 bound ≥ observed on hand-built courses;
  - S1 ≥ S0, S2 hand case, S3 split sums back to S0 counts;
  - training-loop bitwise equivalence (AC-5), checkpoint independence, visit recording side-effect free;
  - `load_committed_prior` never writes (file mtime and hash unchanged) and rejects a wrong shape;
  - CLI: `--help` writes nothing; `--quick --out-dir tmp_path` writes every listed file; two `--quick`
    runs with the same seed give identical CSVs except `timing.csv`.
- `tests/test_alg003e_profile_audit.py`:
  - generated parameter rows equal `get_profile` for all 6 × 13 values; every row has a role line that
    exists in `patient.py` (string check on the cited expression) and a source tag in {S-A..S-E,
    "assumption, no source"};
  - `outcome_map` rows sum to 1 within 1e-12; matches `exact_set_outcome` on sampled cells;
  - `expected_step_reward`: challenge term equals Σ pmf·g exactly; closed-form quality vs MC within 4 SE;
    σ_q = 0 reduces to clip; full expected reward vs the real simulator + `reward_for_step` within 4 SE on
    one small cell;
  - angle-invariance property (§6.4) on two profiles;
  - claim checks run in `--quick` mode and return a verdict for every §5.3 ID.
- No existing test is weakened or edited except the optional CLI registration.

Independent reviewer tests (`tests/review/test_alg003e_*.py`):
- recompute the original metric from raw decision rows with an independent implementation (not the
  Developer's `classify`) and compare per profile;
- recompute M1 from first principles (enumerate the 60 states and `valid_actions`) and check the corner
  set;
- recompute 2-3 exact-kernel numbers (C-adv-1 max quit, C-fs-1 F_end, C-gi-1 monotonicity) with an
  independent short implementation of the `patient.py` formulas;
- re-run E0a and one bootstrap CI from `runs.csv` with a different resampling implementation;
- check every quoted source in `PROFILE_AUDIT.md` against the cited file and line.

Parallel test design allowed: yes. The Developer owns `tests/test_alg003e_*.py`; the Reviewer owns
`tests/review/test_alg003e_*.py`; no shared files.

## 11. Deferred (out of scope)

- Any change of the metric, the reward (Phase 4), the profiles or the simulator (Phase 5), the prior,
  the guards or any default.
- Re-training or re-shipping the prior; regenerating `docs/js/model/*`.
- Online-learning evaluation in the app (ε = 0.05, empty-model planning, R-6): ALG-003.
- Planning-budget sweep and empirical-model Dyna-Q: ALG-003. Q-Learning update correctness: ALG-002.
- State-representation arms (Bt, BF, BH, BO, boundary variants): ALG-001 Cycle 2.
- Per-profile priors or a patient-type feature (R-4 remedy): a later design decision.
- A "1 − wrong" ("non-contradicting") variant: not planned, because spec §4.4.4 l.139 sanctions keeping
  only when the difficulty is "well matched", not after a too-easy set; it would read as a metric change.
- Regenerating the Model A numbers of WEB_AGENT_EVALUATION (Orchestrator decision of 2026-12-20, l.15-16).
- Updating `ALGORITHM_AUDIT.md` (not Developer-owned).

## 12. Developer handoff prompt

```
Task ID: ALG-003E (Cycle 1): evaluation root causes and simulator profile audit.

Input files:
- workflow/tasks/ALG-003E/TASK.md (binding) and PLAN.md (this plan, all sections; §3-§6 are the spec of
  the work).
- scripts/evaluate_web_agent.py (metric l.62-63, l.95-140, aggregation l.174-194),
  scripts/pretrain_web_agent.py (l.66-133, l.147-229), backend/training/{baselines,evaluation,
  model_b_runner}.py, backend/simulation/{patient,profiles}.py, backend/reward/set_reward.py,
  backend/safety/constraints.py, backend/core/{difficulty,performance,actions}.py,
  experiments/mdp_validation.py (exact kernel), experiments/analysis.py (bootstrap helpers),
  experiments/svg_plot.py.
- docs/WEB_AGENT_EVALUATION.md, docs/DECISIONS.md (D-032, D-041, D-047..D-056, D-063, D-068..D-074 and
  the end of the file), docs/RESEARCH_NOTES.md §6, workflow/tasks/DEV-004/PLAN.md §4.5,
  ALGORITHM_AUDIT.md Part 1, workflow/tasks/ALG-001A/REVIEW.md, workflow/tasks/ALG-001/PLAN.md Revision 2.
- references/extracted/final_project_official.txt §4.4.4 (l.137-139), §4.8 (l.190-195), §4.9 IV (l.201),
  §4.10 (l.203-207).

Approved decisions: none of the RL design decisions is Approved (D-047..D-056 are Proposed). The
Orchestrator's approval of this plan and its answers to DR-1..DR-7 (PLAN §8.1) are in TASK.md's
approvals log; read them first. Without an answer, use the planner recommendation EXCEPT for DR-3
(do not run S4) and DR-2 (if not answered, run the E4 band map only and mark the factorial "pending DR-2").

Expected outputs:
- experiments/root_causes.py, experiments/profile_audit.py (CLIs: --help side-effect free, --quick,
  --out-dir; use_utf8_output()).
- tests/test_alg003e_root_causes.py, tests/test_alg003e_profile_audit.py (PLAN §10).
- results/alg003e/{root_causes,profiles}/: preregistration.json, runs.csv (counts per row), summary.csv,
  differences.csv, hypotheses.csv, timing.csv, attribution.csv, profile_parameters.csv, profile_maps.csv,
  claims.csv, SVG plots via experiments/svg_plot.py (completion vs D; appropriate per profile per arm;
  learning budget; band maps). results/ is git-ignored; never commit.
- docs/EVALUATION_ROOT_CAUSES.md, docs/PROFILE_AUDIT.md (new); an appended pointer section in
  docs/WEB_AGENT_EVALUATION.md (existing text unchanged); one pointer line in docs/RESEARCH_NOTES.md §6;
  Proposed decisions D-090 (D-E1), D-091 (D-E2), D-092 (D-E3) in docs/DECISIONS.md (ALG-003E may use
  only D-090..D-097; IDs are allocated centrally); learning journal and current state;
  workflow/tasks/ALG-003E/IMPLEMENTATION.md "Cycle 1".

Scope restrictions:
- Read-only git. No commit, push, stash, branch change.
- No change under backend/, scripts/, docs/js/**, docs/tests/golden/**; no change to profile values, the
  reward defaults, the metric code, the guards or the prior. Read docs/js/model/dyna_q_prior.json only;
  record its SHA-256 before and after.
- numpy, pytest, standard library only; no new dependency.
- Do not re-implement ALG-001 Cycle 2 arms, ALG-003's planning sweep, or ALG-002's R-12 diagnostics
  E-R12a..d (workflow/tasks/ALG-002/PLAN.md §7.6); cite their outputs or mark "pending" (PLAN §4.3
  E5/E8, §4.9). The existing metric IV stays primary; S1 "feasible-only" is a labelled sensitivity only.
- Do not invent sources, references or thresholds. Every value is [SIM]. Never present a profile as a
  patient model.
- Do not change hypotheses, seeds, thresholds or budgets after the pre-registration snapshot.
- If anything requires a backend change, or E0 fails, stop and report to the Orchestrator.

Acceptance criteria: AC-1 .. AC-18 of PLAN §9.

Instructions:
1. Follow PLAN §6.1 in order. Write the metric and training-loop equivalence tests BEFORE running any
   experiment; both must pass bitwise/exactly.
2. Write preregistration.json, then run the pilot, append the projection, apply the §4.5 stop rule
   mechanically if needed, then run the main experiments with 2 worker processes.
3. Run E0 first. Report E0a/E0b numbers verbatim. If either fails, stop after E1 (no training-based
   result is reported) and hand back.
4. Present the original metric first in every table; sensitivity columns labelled "SENSITIVITY";
   R* labelled "constructed, non-deployable"; E4 variants "counterfactual patient".
5. In docs/EVALUATION_ROOT_CAUSES.md write the propositions M1-M5 with proofs, the measured identities,
   the attribution table (PLAN §4.8) and short, evidence-cited answers to: why 68 %, why ≈ 1 % for
   advanced, why ≈ 100 % completion, why 86 % for the rule. State limitations (simulator only, 5 seeds,
   dependent subset ensembles, KEEP-history approximation in E3).
6. In docs/PROFILE_AUDIT.md generate the §5.2 table from code, quote sources S-A..S-E verbatim with
   file:line, and give every §5.3 claim a verdict with numbers.
7. Run the full suite with .venv\Scripts\python.exe -m pytest (warnings are errors). Report files
   changed, commands with seeds, wall times, test results, git status, decision numbers used, open
   questions and limitations in IMPLEMENTATION.md.
```

## 13. Reviewer handoff prompt

```
Task ID: ALG-003E (Cycle 1 review): evaluation root causes and simulator profile audit.

Input files: workflow/tasks/ALG-003E/{TASK,PLAN,IMPLEMENTATION}.md; experiments/root_causes.py,
experiments/profile_audit.py; tests/test_alg003e_*.py; results/alg003e/** (regenerate what you check);
docs/EVALUATION_ROOT_CAUSES.md, docs/PROFILE_AUDIT.md, the appended parts of docs/WEB_AGENT_EVALUATION.md,
docs/RESEARCH_NOTES.md and docs/DECISIONS.md; scripts/evaluate_web_agent.py, scripts/pretrain_web_agent.py;
backend/simulation/{patient,profiles}.py; backend/training/baselines.py; experiments/mdp_validation.py;
references/extracted/final_project_official.txt §4.4.4, §4.8-§4.10.

Approved decisions: as recorded in TASK.md's approvals log (DR-1..DR-7). RL design decisions D-047..D-056
are Proposed, not approved.

Expected outputs: tests/review/test_alg003e_*.py (independent checks) and
workflow/tasks/ALG-003E/REVIEW.md "Cycle 1" with an AC-by-AC table, findings (ID, severity, evidence,
remedy) and a verdict APPROVED / CHANGES_REQUIRED / BLOCKED.

Scope restrictions: read-only git; write only tests/review/** and REVIEW.md; do not edit the Developer's
files; numpy, pytest, standard library only; do not touch docs/js/** or the prior.

Acceptance criteria: AC-1 .. AC-18 of PLAN §9.

Instructions:
1. Verify AC-1 with git status/diff and the recorded prior SHA-256 (recompute it yourself).
2. Recompute the original metric from raw decision rows with your own implementation and compare per
   profile with the Developer's and with scripts/evaluate_web_agent.py on the rule and fixed policies.
3. Check Propositions M1-M5: re-derive the infeasible corner set from valid_actions; verify the rule
   identity and the guarded wrong = 0 on your own seeded runs; check that the M5 bound is a valid bound.
4. Re-run E0a and confirm the published ensemble/rule/fixed columns to 2 decimals; confirm E0b's
   max |ΔQ| and greedy-action agreement, or confirm that the stop was handled as PLAN §4.3 E0 requires.
5. Check the pre-registration: preregistration.json precedes the pilot and the main outputs
   (timing.csv); hypotheses, seeds, thresholds and budgets match PLAN §4.2/§4.5/§4.7; any reduction
   followed §4.5 in order.
6. Check the labelling rules (original metric first; SENSITIVITY columns; R* and counterfactual labels;
   no S4 without DR-3) and that no metric, reward, profile or default was changed.
7. Recompute at least three exact-kernel claims (C-adv-1, C-fs-1, C-gi-1) with an independent short
   implementation of the patient.py formulas, and one bootstrap CI from runs.csv.
8. Check every source quoted in docs/PROFILE_AUDIT.md against the cited file and line; flag any value
   described as sourced that is not, and any invented reference or threshold.
9. Check that the attribution table answers the four questions with evidence and does not overclaim
   (simulator only; structural findings are not presented as policy quality).
10. Run the full suite (.venv\Scripts\python.exe -m pytest) and report the result.
```
