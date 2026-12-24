# Reward Function Research (RES-003)

**SIMULATION-ONLY research prototype. Not a medical device. Nothing in this document is a
clinical recommendation, a clinical threshold or an approved design.** The default reward
(`backend/reward/set_reward.py`, D-034, Proposed) is unchanged and stays the baseline.

## 1. Scope and evidence classes

This document analyses the experimental reward of DEV-005, explains why it favours easy
difficulty on the simulator, and proposes four candidate formulations (C1-C4) for DEV-009 as
**experimental, non-default** strategies (RES-003 gate HD-1). It changes no code.

Every claim carries one of four tags:

| Tag | Meaning | Allowed sources |
|-----|---------|-----------------|
| **[LIT]** | Literature-supported | Only the specification (`references/project_specification.docx`, via `references/extracted/project_specification.txt`, cited by section) and Tsiakas et al. (2015) (`references/tsiakas_2015.pdf`, cited by section and PDF page). Anything else is labelled "general background, not cited from the repository". |
| **[SIM]** | Simulator finding | A command that was actually run, its seed and the number it printed (section 3.4). Says nothing about patients. |
| **[HYP]** | Engineering hypothesis | Testable, not yet tested. |
| **[CLIN]** | Unresolved clinical assumption | Linked to a question in section 11. No value is chosen. |

Physiotherapist interview lines (`references/extracted/physiotherapist_interview.txt`, one
interview) are clinician input. They are not literature, so they are cited with the tag
[CLIN] and must be confirmed (section 11).

Statements about the project's own code (equations, line references, ranges) and the
derivations from them (for example claim 3.1) are tagged [SIM]. They describe the simulation
prototype and its placeholder configuration, not clinical facts. A paragraph that mixes
classes tags each sentence separately.

Evidence commands (read-only, stdout only):

- `.venv/Scripts/python.exe -m experiments.reward_curves --seed 2026` (existing script).
- `.venv/Scripts/python.exe -m experiments.reward_term_analysis --seed 2026 --samples 200`
  (new in RES-003: every one of the 60 Model A cells, per-term means, Spearman correlations,
  a one-step C1 check and a break-even quit-hazard table; tested in
  `tests/test_reward_term_analysis.py`).

Notation: R = required repetitions, m = completed repetitions, A = target accuracy (fraction
of performed repetitions inside the zone), Q = movement-quality proxy, T = completion time of
the set, tau = T/m. The state s is a Model A difficulty cell (angle level, zone level,
repetitions level), with n = (5, 3, 4) levels, |S| = 60 and 7 actions (`MDP_DESIGN.md` §4-§5).
D(s) in [0, 1] is the equal-weight difficulty index of D-042
(`experiments/analysis.py:46-62`: per dimension h = level/(n-1), or (n-1-level)/(n-1) for the
zone, where a larger level is easier; D = mean of the three).

## 2. Current reward, term by term

### 2.1 Requirement

[LIT] Specification §3.4.3 (EQ9 in §4.4.3): reward = Accuracy + Movement Quality + Time +
Completion - Quit Penalty. The specification says "a reward close to zero indicates that the
exercise is too easy", that a negative reward means "too difficult", and that the accuracy
reward should "encourage an optimal level of challenge rather than effortless success"
(`project_specification.txt` lines 112-117; the extracted text numbers the section 3.4.3,
the official version 4.4.3). It gives no component function, weight or scale.

[LIT] Tsiakas et al. (2015), §4.4 (PDF p.4): the reward grows exponentially with the exercise
level, uses a Gaussian on time units (mean 3), gives a positive reward for a completed session
and a high negative reward for quitting (`MDP_DESIGN.md` §10 records the form
10 / -100 / e^level * N(time; 3, 2)). The project reward is its own design, not Tsiakas'.

### 2.2 Interface

[SIM] `reward_for_step(observation, outcome, config)` (`set_reward.py:323-402`) returns a
`RewardBreakdown` (`set_reward.py:234-248`). It reads only the seven fields of the protocol
`ObservedSetPerformance` (`set_reward.py:73-95`) and the outcome (`RewardOutcome`,
`set_reward.py:55-70`). It receives **no state, no action, no difficulty and no history**.
The runner computes the reward of decision t from the observation of set t+1, played at the
next state (`backend/training/runner.py:294-320`: `apply_action` at `:304`, the set is
played at `:307`, `reward_for_step` is called at `:320`; the evaluation loop calls it at
`backend/training/evaluation.py:153`); `state`, `executed`, `next_state` and the
previous observation exist at that call site but are not passed to the reward.

### 2.3 Terms

All weights below are the [SIM] example values of `simulation_example_reward_config()`
(`set_reward.py:405-421`): w_a = w_q = w_t = w_c = 1, b = 1, P = 5, tau_ok = 4 s,
tau_max = 12 s. Challenge example (`set_reward.py:424-426`): weight 1, band [0.6, 0.9],
ramp 0.3. All are "TBD - requires validation".

| Term | Equation | Code | Range (unit weights) |
|------|----------|------|----------------------|
| Accuracy | s_acc = A, or 0 if A is missing | `set_reward.py:361`, weighted `:377` | [0, 1] |
| Movement quality | s_q = Q, or 0 if Q is missing | `:362`, `:378` | [0, 1] |
| Time | tau = T/m (0 if m = 0); s_time = 1 if tau <= tau_ok, 0 if tau >= tau_max, (tau_max - tau)/(tau_max - tau_ok) between; s_time = 0 if m = 0 | `time_score` `:251-262`; `:363-364`, `:379` | [0, 1] |
| Completion | s_comp = m/R | `:365`, `:380` | [0, 1] |
| Session bonus | b if outcome = SESSION_COMPLETED, else 0 | `:381` | {0, 1} |
| Challenge (optional, OFF) | w_g g(A); g = 1 on [band_low, band_high], falls linearly to 0 over `ramp` outside; 0 if A is missing | `challenge_score` `:265-276`; `:382-384` | [0, 1] |
| Quit penalty | P if outcome = PATIENT_QUIT, else 0 (never on SAFETY_STOP) | `:385` | {0, 5} |
| Total | fsum(w_a s_acc, w_q s_q, w_t s_time, w_c s_comp, b, challenge, -P) | `:387-389` | see 2.4 |

Missing data: accuracy and quality must be `None` when m = 0 (`:354-355`); they then
score 0 and are listed in `missing` (`:367-375`). Invalid data raises; nothing is clamped
(`:346-358`). `RewardConfig.max_total` is the fsum of the four weights, b and the challenge
weight (`:207-226`); `min_total` = -P (`:228-231`).

### 2.4 Exact step ranges (unit weights, P = 5, challenge OFF)

The outcome table (`_check_outcome`, `set_reward.py:313-320`) restricts which observations
each outcome accepts. From it:

- [SIM] **CONTINUE** requires a completed set, so m = R and s_comp = 1 on every CONTINUE step.
  Total in [1, 4]. (PLAN.md §3 said [0, 4]; the code gives [1, 4].)
- [SIM] **SESSION_COMPLETED**: also m = R; total in [2, 5].
- [SIM] **PATIENT_QUIT** requires early termination, hence m < R and s_comp <= (R-1)/R.
  Total in [-5, -1 - 1/R]; with R <= 10 in the example difficulty config the largest quit
  step is -1.1 (R = 10) and the smallest is -5 (E4: quit before the first repetition).
- [SIM] **SAFETY_STOP** accepts any consistent observation and has no penalty: total in [0, 4].
- [SIM] With the challenge term ON, add [0, 1] whenever A is present (overall range [-5, 6],
  printed by `reward_curves` section [1]).

A direct consequence: **the completion term is a constant 1 on every non-terminal step**. It
differs between difficulty cells only through quit and safety-stop steps.

### 2.5 Worked examples (recomputed by `reward_curves --seed 2026`, section [4])

[SIM] E1 (R 5, m 5, A 0.8, Q 0.7, T 25 s, CONTINUE) = 0.8 + 0.7 + 0.875 + 1 = 3.375;
E2 = E1 with SESSION_COMPLETED = 4.375; E3 (quit after 2 of 5) = -2.875; E4 (quit before any
repetition) = -5.0; E5 = E3 as SAFETY_STOP = 2.125; E6 (perfect fast set) = 3.95;
E7 = E6 with challenge = 4.6167; E8 = E1 with challenge = 4.375. These match
`RESEARCH_NOTES.md` §8.2.

## 3. Why the current reward favours easy difficulty

### 3.1 One-step derivation

Let d be a difficulty cell, and write a(d), q(d), t(d), c(d) for the expected accuracy,
quality, time and completion scores of the set played at d, and h(d) for its quit
probability. For a non-final step with the challenge term OFF:

    E[r | d] = w_a a(d) + w_q q(d) + w_t t(d) + w_c c(d) - P h(d)            (3.1)

(plus b (1 - h(d)) on the last decision). [SIM] Every positive term is a non-negative weight
times a **performance** score in [0, 1]. No term rewards difficulty, load or effort as such
(section 2.3). Hence:

**Claim 3.1 (one-step ordering).** If a, q, t, c are non-increasing in d and h is
non-decreasing in d (in the partial order "d' is at least as hard as d in every dimension"),
then E[r | d'] <= E[r | d]. The one-step-greedy optimum is then the easiest cell. The proof is
immediate from (3.1), because w >= 0 and P >= 0. [SIM] This is a statement about the reward
plus the simulator's response, not about patients.

**Where the monotonicity comes from.** [SIM] The simulator (`RESEARCH_NOTES.md` §6.1, §6.3,
`backend/simulation/patient.py`) has these first-set properties: P-1, a larger tolerance never
lowers accuracy; P-2, a larger angle never completes more repetitions; P-3, more repetitions
cost at least as much time and fatigue. Quality is exp(-strain) plus noise, and strain grows
with the relative demand theta / capacity. Time per repetition is T0 max(1, d_k)(1 + F), which
grows with demand. So the easy-bias is partly **built into the simulator** (a circularity, see
section 9). It is not proof that the reward is wrong for patients.

**Claim 3.2 (multi-step, [HYP]).** If, in addition, the optimal value V*(s') is no lower for an
easier next state than for a harder one, then Q*(s, easier) >= Q*(s, harder) for every s. The
reason: Q*(s, a) = E[r | s'] + gamma E[V*(s') | not terminal], and both parts are ordered.
Value monotonicity is not proven here. It can be checked on converged Q-tables (section 10).

### 3.2 Normalisation hides the dose

- [SIM] s_comp = m/R and s_time use per-repetition time. A set of 10 completed repetitions
  earns the same completion and time score as a set of 3. **The reward does not depend on the
  exercise dose** (repetitions). On non-terminal steps s_comp is always 1 (section 2.4).
- [SIM] Accuracy A is measured against the **current** zone. Enlarging the zone raises A for
  free (P-1), and shrinking it lowers A. A therefore depends on the difficulty setting: it is
  not a measure of effort.
- [SIM] Quality is a control proxy (exp(-strain)): more demand gives lower quality. The
  specification wants "effortful but controlled" to score highest (line 118), which needs an
  effort signal the simulator does not have (`RESEARCH_NOTES.md` §6.5, F-10).

### 3.3 Ceiling and the sign rule

- [SIM] For strong profiles all four scores are near 1 at many cells. The total sits near its
  cap of 4, and the reward cannot tell "comfortably easy" from "optimally challenging". The
  `advanced` profile has 40 of 60 cells within 0.05 of its best first-set mean (scratch check
  with the analysis helpers, seed 2026, 200 samples). Its time and completion terms equal 1.0
  in every cell, so their correlation with D is undefined (printed as `nan`).
- [SIM] For weak profiles the hardest cell is dominated by the quit penalty. For `limited`, the
  hardest cell has quit rate 0.960 and mean total -3.979.
- [LIT] versus [SIM], sign rule: the specification says "too easy" should give a reward near
  0 (line 114). [SIM] The implemented reward gives about +3.9 to +4.0 at the easiest cell for
  every profile (table 3.4). The sign rule is therefore **not met**. This is a design gap
  already recorded (`RESEARCH_NOTES.md` §8.5, A-13, P-16), not a bug: meeting it needs an effort
  signal, a target band or a level term, none of which is approved [CLIN].

### 3.4 Simulator evidence

[SIM] `reward_term_analysis --seed 2026 --samples 200`, section [1]: mean first-set total over
all 60 cells. Common random numbers per (profile, sample), early termination scored as
PATIENT_QUIT.

| Profile | best default cell (D, mean) | rho(D, total), default | best cell with challenge ON (D, mean) | rho, challenge |
|---------|------------------------------|------------------------|----------------------------------------|----------------|
| limited | (0,2,0) 0.000, 3.894 | -0.708 | (0,2,3) 0.333, 4.671 | -0.672 |
| intermediate | (0,2,0) 0.000, 3.971 | -0.773 | (0,1,3) 0.500, 4.724 | -0.563 |
| advanced | (0,2,0) 0.000, 3.979 | -0.874 | (0,0,3) 0.667, 4.759 | +0.101 |
| fatigue_sensitive | (0,2,0) 0.000, 3.968 | -0.801 | (0,1,3) 0.500, 4.671 | -0.716 |
| gradually_improving | (0,2,0) 0.000, 3.877 | -0.698 | (0,2,3) 0.333, 4.680 | -0.676 |
| variable | (0,2,0) 0.000, 3.919 | -0.748 | (0,1,3) 0.500, 4.727 | -0.594 |

- [SIM] With the default reward, the easiest cell (30 deg, 15 deg, 3 repetitions) has the
  highest mean for **all six profiles over all 60 cells**, not only over the three demo cells
  of `RESEARCH_NOTES.md` §8.4. For `advanced` the margin to the next cells is small (ceiling,
  3.3).
- [SIM] Per-term Spearman correlations with D (section [2]) are negative for accuracy, quality,
  time and completion, and positive for the quit penalty, in every profile where the term
  varies. Example, `limited`: accuracy -0.635, quality -0.647, time -0.646, completion -0.598,
  quit penalty +0.609.
- [SIM] With the challenge term ON, every best cell keeps the **smallest angle (level 0)** and
  takes the most repetitions (level 3). The zone level depends on the profile (2, 1 or 0). So
  the term raises D through repetitions and, for some profiles, the zone, never through the
  angle (see 4.1 f).
- [SIM] Agreement with the runner results: `fixed_easiest` has the highest discounted return
  under both rewards when pooled over profiles (`EXPERIMENTS.md` §8.2).

### 3.5 Scale and break-even quit hazard

[SIM] With unit weights the four performance terms have equal weight. The quit penalty
P = 5 equals 1.25 times the per-step cap of 4. A quit k steps ahead costs gamma^k P.

Under the default reward no harder cell can pay more than the cap per CONTINUE step. So any
quit hazard h > 0 at a harder cell makes it worse than a no-quit easy cell that scores close
to the cap. A difficulty-aware reward (for example C1) can pay x_hard > 4. The break-even
hazard h* solves V(x_hard, h*) = V(4, 0), with V_k = (1 - h)(x + gamma V_{k-1}) + h y,
y = -5 (worst-case quit step), V_0 = 0. Values from `reward_term_analysis` section [4]:

| gamma | decisions | x_hard = 4.0 | 4.4 | 5.0 | 6.0 | 8.0 |
|-------|-----------|--------------|-----|-----|-----|-----|
| 0.9 | 1 | 0 | 0.0426 | 0.1000 | 0.1818 | 0.3077 |
| 0.9 | 4 | 0 | 0.0267 | 0.0635 | 0.1179 | 0.2065 |
| 0.99 | 4 | 0 | 0.0258 | 0.0615 | 0.1140 | 0.1998 |

[SIM] gamma = 0.9 is the specification value (EQ17). Four decisions match the 5-set sessions
of DEV-008 (`run_experiments.py` `SETS_PER_SESSION = 5`). For one decision, h* =
(x - 4)/(x - y). Reading: under a difficulty-aware reward, the quit hazard the agent will
"accept" is set by the reward coefficients. That is a clinical trade-off hidden inside a
[SIM] number [CLIN] (RQ-5).

## 4. Failure modes

### 4.1 Reward hacking (paths to a high reward without the intended behaviour)

a. **Enlarge the tolerance.** [SIM] By P-1 a larger zone never lowers accuracy, so accuracy
   can be raised without any change in movement.
b. **Minimise exposure.** [SIM] Fewer repetitions and a smaller angle lower the quit risk
   (P-2, P-3). The completion score is the same 1 for 3 or 10 repetitions (3.2).
c. **Sit inside the time plateau.** [SIM] Any tau <= tau_ok = 4 s scores 1. Slow movement is
   not penalised until 4 s per repetition. Both thresholds come from the simulator's time
   scale (T0 = 2.5-4 s; `RESEARCH_NOTES.md` §8.1), so the time term rewards cells where the
   simulated patient is fast.
d. **Missing = 0.** [SIM] A quit before the first repetition (E4, -5) differs from a quit after
   a poor partial set (E3, -2.875) only through the partial scores. "No measurement" is
   treated as "worst measurement". With a real camera, a tracking failure would look like
   poor performance [HYP].
e. **Safety stop is free.** [SIM] SAFETY_STOP carries no penalty (`set_reward.py:385`), and the
   step is truncated, not terminal (`backend/rl/episode.py:64-74`). An action that leads to a
   safety stop is not punished by the reward. The safety layer, not the reward, must prevent
   it (CLAUDE.md §3).
f. **Challenge band.** [SIM] With the challenge term ON, the best first-set cells always keep
   the 30 deg angle (level 0) and use 10 repetitions (level 3). The zone varies by profile
   (table 3.4): it stays at the largest zone (level 2, 15 deg) for `limited` and
   `gradually_improving`, it is the middle zone (level 1) for `intermediate`,
   `fatigue_sensitive` and `variable`, and only `advanced` goes to the smallest zone
   (level 0). The band is never met by raising the demanded angle. It is met through
   repetitions and, for the stronger profiles, through a smaller zone (which lowers A). This
   is consistent with the zone risk predicted in `RESEARCH_NOTES.md` §8.5. [HYP] With R = 10,
   A takes values in steps of 0.1. With R = 3 it can only be 0, 1/3, 2/3 or 1, and only 2/3 lies in [0.6, 0.9]. So part
   of the preference for 10 repetitions may be a granularity artefact of the band, not a dose
   preference.

### 4.2 Objective misspecification

[SIM] The reward measures **success at the current setting**. [LIT] The clinical goal named in
the specification is an appropriate challenge with adherence and safety (§3.4.3). The
clinician input stresses gradual progression (interview line 13) and that staying in a comfort
zone achieves nothing (line 50) [CLIN]. Success rate is a proxy for "appropriately
challenged". The difficulty index D (equal weights, D-042) is a proxy for load. Neither proxy
is clinically validated [CLIN] (RQ-1, RQ-2). A reward that ranks the trivially easy policy
first (`EXPERIMENTS.md` §8.2) is, on this simulator, misspecified relative to the specification
text [SIM].

### 4.3 Scaling and normalisation

- [SIM] The terms are not on comparable scales in practice. Completion is constant on
  non-terminal steps, and time is saturated for fast profiles (`advanced`: 1.000 at the
  easiest, start and hardest cells). The effective signal that separates cells comes from
  accuracy, quality and the quit penalty.
- [SIM] The quit penalty is 1.25 times the per-step cap. It is the largest single influence in
  weak profiles at hard cells (`limited` hardest: mean quit-penalty term 4.800).
- [HYP] Recommendation for candidates: express every added term as a bounded quantity scaled
  relative to `max_total`, so that coefficients are comparable across strategies. Keep the
  D-034 rule (no clipping of invalid data).

### 4.4 Challenge versus success

[LIT] The specification wants maximal reward for "accurate but still effortful" performance
(line 117), a non-monotone target. [SIM] The existing optional term g(A) encodes this as a
success band. It is a difficulty target in disguise, the band [0.6, 0.9] is [SIM], and its
clinical meaning is unresolved [CLIN] (RQ-3). [SIM] It moves the first-set optimum away from
D = 0 (table 3.4), but only along the repetition dimension and, for some profiles, the zone
dimension; the angle stays at level 0 (4.1 f).

### 4.5 Quit penalty

[LIT] Tsiakas §5.5 lists several causes of early termination (as recorded in
`RESEARCH_NOTES.md` §8.5), and §4 states the assumption that subjects are more likely to quit
under high pain (`tsiakas_2015.txt` lines 157-158). [SIM]
The project's fixed P attributes no cause. [CLIN] Whether a quit should be read as "too hard"
is a clinical question (RQ-6). The clinician input notes that at home "if it is hard, the
easiest thing is to stop" (interview line 49) [CLIN].

## 5. Improvement, safe progression, immediate vs long-term objectives

### 5.1 Improvement-relative reward

[HYP] Rewarding a change in performance (S(o') - S_ref) instead of its level removes the
constant advantage of easy cells: a patient who is perfect at the easiest cell stops earning
improvement credit. Problems:

- [HYP] The difference of two noisy scores has about twice the variance of one score, if
  the scores are independent.
- [HYP] Regression to the mean: a bad set followed by a normal one looks like improvement.
- [SIM] Getting "better" by getting easier: lowering difficulty raises the next score (P-1,
  P-2). An ungated improvement reward pays for easy-hard oscillation, because each move down
  pays. C2 (section 8) gates the credit on D(s') >= D(s).
- [SIM] The patient's own trend confounds credit. In the simulator, improvement is exogenous
  (capacity grows by g per session started, `gradually_improving` only; `RESEARCH_NOTES.md`
  §6.4 item 3) and **independent of the difficulty chosen**. Any improvement credit is
  therefore paid for something the agent did not cause.

### 5.2 Safe progression

[CLIN] Clinician input: gradualness is "one of the most important things" in rehabilitation,
and loads that are too large can harm tissue (interview line 13). Intensity is reduced at high
pain (line 40). No progression rule, rate or threshold is given, and none is adopted here.
[LIT] Specification §3.4.2: one dimension, one step per action, so that "difficulty changes
remain gradual and safe" (`project_specification.txt` line 110). [SIM] In the project,
gradualness is enforced by the action space and the safety layer, not by the reward. A
progression reward (C3) would duplicate a rule inside the reward (section 8).

### 5.3 Immediate versus long-term objectives

- [SIM] The reward is per set. The long term in the MDP is the discount gamma = 0.9 and the
  session horizon (5 sets, 4 decisions in DEV-008). One episode is one session.
- [HYP] Therapeutic benefit (capacity gain over sessions) is not observable within an episode.
  [SIM] The simulator has **no link from chosen difficulty to future capacity**: the
  capacity drift g is exogenous (§6.1). So no reward, however designed, can discover a
  long-term benefit of harder exercise on this simulator. A long-term argument for difficulty
  can only enter through the reward definition itself, which is circular (section 9).
- [SIM] Evaluation stays reward-independent (D-042): completion, quit, accuracy, quality, D,
  adjustments. No candidate is judged by its own reward.

## 6. Potential-based shaping and its assumptions

Potential-based shaping (Ng et al. 1999, potential-based shaping: **general background, not
cited from the repository**) adds F(s, s') = gamma Phi(s') - Phi(s) to the reward. Under the
assumptions below, the optimal policies of r and r + F coincide. The textbook named in
`DECISIONS.md` (Sutton and Barto) is not used here as a source.

Assumptions, checked against this project:

1. **Form and gamma.** F = gamma Phi(s') - Phi(s), with the **same gamma as the learner**
   (0.9 [LIT] EQ17, read from the training configuration). [HYP] A different gamma changes the
   objective without notice.
2. **State-only potential.** Phi depends on s only, not on the action, the time step or the
   history. [SIM] Model A states are difficulty cells, so Phi = lambda_Phi D(s) qualifies.
3. **Markov, stationary MDP.** [SIM] Model A is only approximately Markov: hidden fatigue,
   session capacity and patient improvement shape the observations (`MDP_DESIGN.md` §7;
   specification §3.8 II). Invariance therefore holds for the idealised MDP only [HYP].
4. **Terminal states.** Phi(terminal) = 0, or an equivalent consistent treatment. [SIM] In the
   project, SESSION_COMPLETED and PATIENT_QUIT are terminal (no bootstrap), and SAFETY_STOP is
   truncated, with bootstrap (`episode.py:64-74`). The fixed 5-set horizon is not part of the
   state. [HYP] Truncation and time limits make invariance approximate: on a truncated step the
   learner bootstraps from Phi(s'), but no later step pays the matching -Phi(s').
5. **Executed action.** [SIM] Transitions are defined by the executed action after masking and
   safety (D-037), so the MDP for which invariance is claimed is the "executed-action" MDP.
6. **Optimality, not learning.** The result concerns optimal policies. It says nothing about
   learning speed, exploration or finite-sample behaviour, where shaping can and does change
   outcomes [HYP].

**Conclusion [HYP, follows from the cited background under assumptions 1-6].** Shaping
**cannot remove the easy-bias**. The bias lives in r_base, and the optimal policy of
r_base + F equals that of r_base. C4 (section 8) is therefore a **control**: converged greedy
policies under C4 should match the default up to ties and noise. Any systematic difference
indicates a violated assumption (3 or 4) or a finite-sample effect. It is never an objective
change.

## 7. Markov property and history-dependent rewards

- [SIM] The Model A state is difficulty only: no performance, no fatigue, no history
  (`MDP_DESIGN.md` §4).
- [SIM] The default reward reads the next observation, which depends on hidden patient state
  (capacity of the day, fatigue within the session). So E[r | s, a, s'] already depends on
  variables outside s, and Model A is only approximately Markov. This is the existing
  violation (`MDP_DESIGN.md` §7, specification §3.8 II, F-4).
- [HYP] A reward that reads the previous observation or a running baseline (C2) adds a second,
  **designed** dependence on history. Unlike the first one, it is under our control. Its size
  can be compared with the existing violation by the variance of the reward given (s, a)
  across reference values (section 10).
- [HYP] Convergence guarantees of tabular Q-learning are for MDPs. With a history-dependent
  reward, the tabular update averages the reward over the visitation distribution of the
  hidden history. The fixed point then depends on the behaviour policy (exploration), so
  greedy policies learned under different epsilon schedules may differ.
- Remedies:
  (i) keep Model A and report history-dependent results as **descriptive only** (RES-003
  gate HD-2: the chosen route for DEV-009);
  (ii) add a discretised reference bin (K bins) to the state, giving |S| = 60 K. This is a
  new representation, not Model A, and needs owner approval (D-033). Not done;
  (iii) Model B or C (fatigue/performance proxy): not adopted without approval (D-033).
- [SIM] C1, C3 and C4 read only (s, a, s') and the next observation. They add no history and
  are as Markov as the default.

## 8. Candidate formulations C1-C4

All four are **experimental, non-default, Proposed** (HD-1). Every coefficient is [SIM],
"TBD - requires validation". Notation: s = the state before the action, a = the executed
action, s' = the state after it, o' = the observation of the next set, r_base = the unchanged
default total, and

    r_perf = w_a s_acc + w_q s_q + w_t s_time + w_c s_comp     (terms of set_reward.py:377-380)

so that r_base = r_perf + b 1[SESSION_COMPLETED] + challenge - P 1[PATIENT_QUIT].

Common rules: a candidate only changes the **scalar**. `reward_for_step` stays untouched and
its breakdown is reused. Candidates read only agent-visible data: s, s', a and the
observation(s). They never read hidden simulator state. Bonus and quit semantics stay as
in D-034. DEV-009 inputs: the runner already holds `state`, `executed`, `next_state` and the
previous observation at `runner.py:294-320`, and a reward context object must pass them.

### C1 - Difficulty-weighted success

    r = M(s') r_perf + b 1[SESSION_COMPLETED] - P 1[PATIENT_QUIT],   M(s') = 1 + kappa D(s')

- Parameters: kappa >= 0, [SIM] 1.0, TBD - requires validation. D with equal weights [CLIN]
  (RQ-2). With the challenge term ON, the challenge component is added unscaled (DEV-009 must
  state this choice).
- **kappa = 0 reproduces the default exactly** (a required regression test; for the first-set
  expectation this is already checked in `tests/test_reward_term_analysis.py`).
- Information: s' and o'. Markov under Model A: **yes**, because the reward is a function of
  s' and the next observation.
- [LIT] Tsiakas §4.4 (p.4): the reward grows exponentially with the exercise level. The
  multiplicative form here is our own [HYP].
- Expected effect: E[r | d] = (1 + kappa D(d)) perf(d) - P h(d). [SIM] One-step greedy cell on
  first sets (`reward_term_analysis` section [3]), D of the argmax:

  | profile | kappa 0 | 0.25 | 0.5 | 1 | 2 | 4 |
  |---------|---------|------|-----|---|---|---|
  | limited | 0.000 | 0.333 | 0.583 | 0.750 | 0.750 | 0.750 |
  | intermediate | 0.000 | 0.667 | 0.667 | 0.833 | 0.833 | 0.833 |
  | advanced | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
  | fatigue_sensitive | 0.000 | 0.500 | 0.583 | 0.750 | 0.750 | 0.833 |
  | gradually_improving | 0.000 | 0.333 | 0.583 | 0.750 | 0.750 | 0.750 |
  | variable | 0.000 | 0.500 | 0.667 | 0.833 | 0.833 | 0.833 |

  [SIM] The one-step optimum leaves D = 0 already at kappa = 0.25. For every profile except
  `advanced`, the cells chosen at kappa = 1 use the smallest zone and 10 repetitions with a
  low angle level, for example `limited` (1,0,3) with mean accuracy term 0.44 and quit rate 0
  (scratch check). C1 raises D through the dimensions that cost the least performance, not
  necessarily through the angle. The break-even kappa for leaving D = 0 lies below 0.25 for
  every profile. A finer sweep is post-hoc (section 10).
- Weaknesses: scaling also amplifies noise and the quality and time terms at hard cells. For
  weak profiles the agent may chase hard cells unless P grows with M. Variant C1b,
  P' = M(s') P, is Deferred [HYP]. The equal-weight D makes "harder" a convention [CLIN].
- Circularity: tuning kappa until the agent climbs fits the reward to the desired answer, so
  kappa is fixed before runs (section 10).

### C2 - Gated performance-improvement reward (history)

    S(o) = (w_a s_acc + w_q s_q + w_c s_comp) / (w_a + w_q + w_c)   in [0, 1]   (time excluded)
    r = r_base + lambda_I clip(S(o') - S_ref, -c, +c) 1[D(s') >= D(s)]
    S_ref = S(o_prev)                                 (mode "previous")
    or B_t = (1 - beta) B_{t-1} + beta S(o_t)         (mode "EWMA"; S_ref = B_t)

- Parameters: lambda_I 1.0, c 0.5, beta 0.5, mode in {previous, EWMA}. All [SIM], TBD -
  requires validation. Time is excluded because its thresholds are on the simulator's scale.
  The scores are the unweighted s_* values (`set_reward.py:361-365`) and missing values count
  as 0, as in the default.
- Gate: no improvement credit for getting better by getting easier. A drop is penalised only
  if difficulty did not fall. The **ungated variant** (no indicator) rewards oscillation:
  moving down raises S, so the move pays, and moving back up resets the reference [HYP].
- Initial reference: the first set of the session (set 1 exists before decision 1,
  `runner.py:287`), so S_ref is defined at every decision. EWMA starts at B_1 = S(o_1).
- Information: the previous observation, or B_t, which is **history**. Markov under Model A:
  **no** (section 7). It is accepted as descriptive only (HD-2). The 60 K augmentation is not
  done.
- Weaknesses: noisy differences, regression to the mean, a plateau is not rewarded, and the
  patient's own trend confounds credit (5.1) [HYP].
- Circularity: [SIM] the simulator's exogenous improvement model decides what pays.

### C3 - Safe-progression reward

    dD = D(s') - D(s)          (> 0 harder; 0 for KEEP or a masked/overridden action)
    acceptable = o'.completed and not o'.early_termination and A' >= theta_A
                 (A' = o'.target_accuracy; a missing A' is not acceptable)
    r = r_base + lambda_up max(0, dD) 1[acceptable] - lambda_fail max(0, dD) 1[not acceptable]

- A decrease (dD < 0) earns nothing and costs nothing. PLAN.md §4B wrote the first term as
  lambda_up dD 1[acceptable], which would be negative for a decrease and contradict the
  plan's own sentence. max(0, dD) implements the stated meaning. The change is reported in
  IMPLEMENTATION.md.
- Parameters: lambda_up 1.0, lambda_fail 2.0 (asymmetric: failing after a progression costs
  more than succeeding gains), theta_A placeholder 0.6 (the low edge of the existing [SIM]
  challenge band). All [SIM], TBD - requires validation. theta_A is a clinical threshold
  [CLIN] (RQ-4).
- One action changes one level of one dimension, so |dD| is 1/12, 1/6 or 1/9 for angle
  (n = 5), zone (n = 3) and repetitions (n = 4) respectively [SIM].
- Information: s, s' and o'. Markov under Model A: **yes**.
- [LIT] None directly. [CLIN] The idea reads "progress only after tolerated performance" into
  the clinician's emphasis on gradualness (interview line 13). The interview gives no rule,
  so the form is [HYP].
- Weaknesses: it embeds a hand-written rule inside the reward, hiding the policy there.
  Ratcheting: after climbing, KEEP is reward-neutral and nothing pushes back down. Oscillation:
  up (paid if acceptable), down (free), up again (paid again), a hacking path [HYP].
  Mitigations need history (pay only for a new session maximum of D) and are Deferred.
- Circularity: theta_A and the lambdas choose the progression that the agent "discovers".

### C4 - Potential-based shaping (control)

    Phi(s) = lambda_Phi D(s);  Phi(terminal) = 0
    r = r_base + gamma Phi(s') - Phi(s)        on non-terminal steps
    r = r_base - Phi(s)                         on terminal steps (SESSION_COMPLETED, PATIENT_QUIT)

- Parameters: lambda_Phi 1.0 [SIM]. gamma is **the learner's gamma**, read from the training
  configuration and never set separately.
- Truncated steps (SAFETY_STOP) bootstrap, so they use the non-terminal form (section 6,
  assumption 4).
- Information: s, s'. Markov: **yes**.
- Expected: no change of the optimal policy in the ideal case (section 6). It is a validation
  control and possibly an exploration aid, never an objective change.
- Weakness: a wrong gamma, an action- or time-dependent potential, or inconsistent terminal
  handling silently changes the objective.

### Summary

| Cand. | Equation family | History | Markov under Model A (60 states, 7 actions) | Main weakness | Changes the optimal policy |
|-------|-----------------|---------|----------------------------------------------|---------------|----------------------------|
| C1 | M(s') r_perf | no | yes | kappa tuning is circular; it raises D through cheap dimensions | yes (kappa > 0) |
| C2 | r_base + gated, clipped improvement | previous observation or EWMA | no (needs state augmentation) | noise, regression to the mean, exogenous trend | yes |
| C3 | r_base + progression credit and penalty | no | yes | embeds a rule and a clinical threshold | yes |
| C4 | r_base + gamma Phi(s') - Phi(s) | no | yes | cannot fix the bias (control only) | no (ideal case) |

Deferred: C1b (scaled quit penalty), the C3 net-maximum variant, learned rewards, inverse RL,
and multi-objective or constrained RL [HYP].

## 9. Circularity risks

All items are [SIM] statements about how the evidence was produced, unless tagged otherwise.

1. **Simulator monotonicity builds the easy-bias in.** P-1, P-2 and P-3, quality as
   exp(-strain), and time growing with demand guarantee claim 3.1's premises on first sets.
   "Easy wins" is partly a consequence of design choices, not a discovery.
2. **No training effect in the simulator.** Capacity drift is exogenous and independent of the
   difficulty played (§6.4 item 3). Any benefit of harder exercise can only come from the
   reward definition. A candidate that "makes the agent climb" proves only that the reward was
   written to pay for climbing.
3. **Time thresholds** (4 s, 12 s) were chosen from the simulator's T0 (`RESEARCH_NOTES.md`
   §8.1).
4. **Shared placeholders.** The challenge band, theta_A (C3) and the rule baseline's band all
   derive from the same [SIM] values (0.6 / 0.9). Agreement between them is not independent
   evidence.
5. **D is a convention.** Equal weights and level fractions (D-042) define "harder". C1, C3 and
   C4 all use D, so their "progress" is progress in this convention [CLIN] (RQ-2).
6. **Parameter fitting.** Choosing kappa, lambda_up or theta_A after seeing agent behaviour,
   on the same seeds as the report, fits the reward to the desired answer.
7. **Evaluation by the training reward.** A candidate judged by its own reward wins by
   construction. Primary measures stay reward-independent (D-042).
8. **Transfer.** [HYP] A candidate that wins on the simulator says nothing about patients
   (specification §3.8 II).

## 10. Experimental protocol

For DEV-009 and later. Everything is [SIM]. The protocol is written **before** any candidate
run.

**Pre-registration.** Freeze, before the first run: the candidate parameters of section 8
(kappa 1.0; lambda_I 1.0, c 0.5, beta 0.5; lambda_up 1.0, lambda_fail 2.0, theta_A 0.6;
lambda_Phi 1.0; gamma = the learner's 0.9), the profiles, the seeds and the verdict rules
(D-042). No simulator constant or profile is changed in response to a reward result.

**Factors.**

- Reward: {default, C1, C2 (previous and EWMA), C3, C4}, with the challenge term OFF unless a
  cell says otherwise.
- Profile: the six simulator profiles.
- Method: q_learning, dyna_q_n0, dyna_q_n5, dyna_q_n100. References: fixed_easiest,
  fixed_hardest, fixed_start, rule_based.
- Replicates: at least the DEV-008 full-run count (K_rep = 10, E = 300 training episodes,
  K_e = 100 final evaluation sessions; `EXPERIMENTS.md` §3), with seeds from `SeedSequence` as
  in DEV-008.

**Measures.** Primary measures are **reward-independent** (D-042): completion rate, quit
rate, accuracy, quality, difficulty index D, adjustments per session. The return under the
training reward is secondary and is never compared across reward definitions as evidence of
benefit.

**Predictions, with falsifiers** [HYP]:

| ID | Prediction | Falsified if |
|----|-----------|--------------|
| P-C1 | Mean final D of learned greedy policies is higher than under the default, and on `advanced` it is non-decreasing in kappa | D under C1 is not above the default's on most profiles (paired bootstrap, D-042 rules), or it decreases with kappa on `advanced` |
| P-C1b | The increase comes mostly from the zone and repetition dimensions (section 8, C1 table) | The angle level rises at least as much as the other two |
| P-C2 | No robust change in D; higher between-replicate variance than the default | A consistent D change of the sign of C1 across profiles |
| P-C3 | D rises toward cells where acceptability holds; the quit rate is not above the default's | The quit rate rises significantly, or D does not rise |
| P-C4 | Converged greedy policies equal the default's up to ties; learning curves may differ | Systematic greedy-policy differences at the end of training (this would indicate a violated assumption, section 6) |
| P-M | Under C2, greedy policies depend on the exploration schedule more than under the default (section 7) | No dependence |

A negative result is reported as a negative result.

**Markov check for C2.** [HYP] Estimate Var(r | s, a) for the default and for C2 from logged
steps, and compare. The added variance attributable to S_ref is the size of the designed
violation.

**Value-monotonicity check (claim 3.2).** On converged default Q-tables, count the pairs
(s, harder neighbour) where V(easier) < V(harder).

**Sensitivity.** Sweep kappa, lambda_I and theta_A only **after** the pre-registered run, and
label the sweep post-hoc and exploratory. A parameter chosen on the reported seeds is
re-tested on fresh seeds before any statement.

**Circularity guards.** Profiles are frozen. Evaluation never uses the training reward as
primary evidence. Every table carries the SIMULATION-ONLY caveat and D next to every reward
number.

## 11. Questions for the advisor and the physiotherapist (RQ-1..)

Each question corresponds to a [CLIN] item. The answers are not assumed, and every related
value stays "TBD - requires validation". Related existing IDs in `ADVISOR_QUESTIONS.md` are
named where they exist. Merging these questions there is left to the Orchestrator. The RQ
numbers are local to this document: `workflow/tasks/DEV-008/PLAN.md` and
`experiments/analysis.py` use "RQ-12" for an unrelated DEV-008 item.

| ID | For | Question | [CLIN] item |
|----|-----|----------|-------------|
| RQ-1 | Physiotherapist | Which observable outcome of a set best indicates that the exercise was "appropriately challenging" rather than too easy: accuracy, movement quality, time, completed repetitions, or something not measured (pain, perceived effort)? | 4.2, 3.3 sign rule (P-16) |
| RQ-2 | Physiotherapist | Are the three dimensions (angle, zone tolerance, repetitions) equally important for load? If not, how would you rank or weight them? Is 150 deg harder than 90 deg (P-15)? | D equal weights (C1, C3, C4) |
| RQ-3 | Physiotherapist | Is there a target success rate (the fraction of repetitions on target) that means "working at the right level"? Or is a success band the wrong concept for this exercise? | challenge band [0.6, 0.9] |
| RQ-4 | Physiotherapist | After what kind of performance would you raise difficulty by one step (completed set, accuracy, quality, absence of pain)? Should a single set ever be enough? | theta_A (C3) |
| RQ-5 | Physiotherapist and advisor | How should a higher-load session be weighed against a higher risk of the patient stopping early? Is any trade-off acceptable, or must quitting risk never be traded for load? | break-even hazard (3.5), C1 kappa |
| RQ-6 | Physiotherapist | When a patient stops a home set early, what are the usual reasons, and should stopping be read as "too hard"? | quit penalty (4.5) |
| RQ-7 | Physiotherapist | Is a fast set (short time per repetition) better, worse or neutral? Should slow, controlled movement be rewarded? | time term (4.1 c) |
| RQ-8 | Physiotherapist | Should more repetitions count as more therapeutic work (dose), or is quality over fewer repetitions preferred? | normalised completion (3.2) |
| RQ-9 | Physiotherapist | Within a session, may difficulty go up and then down again, or should progression be monotone within a session? | C3 oscillation, ratcheting |
| RQ-10 | Advisor | Is a difficulty-aware reward (C1 or C3) acceptable in principle, given the specification's "optimal challenge" wording (§3.4.3) and the sign rule? (gate HD-4) | C1, C3 |
| RQ-11 | Advisor | May the reward depend on the previous set (C2) under Model A, or does that require a new state representation (60 K states, D-033)? (gate HD-2) | C2, section 7 |
| RQ-12 | Advisor | Should improvement across sessions (long-term capacity) be part of the objective of this project, given that the simulator has no link from difficulty to capacity gain? | 5.3 |

## 12. Limitations and what this document does not claim

- [SIM] All evidence covers **first sets** (fatigue starts at 0) or the existing DEV-008
  runs. Within-session fatigue and the agents' behaviour under the candidates are not
  measured here. That is DEV-009 and later.
- [SIM] The numbers depend on the [SIM] reward configuration and the six synthetic profiles.
  Other placeholders would give other numbers.
- [HYP] Claim 3.2 (multi-step ordering) and every "expected effect" of a candidate are
  untested hypotheses.
- [LIT] Only the specification and Tsiakas et al. (2015) are cited as literature.
  Potential-based shaping is general background, not cited from the repository. No other
  paper is relied upon.
- [CLIN] No clinical threshold, target band, progression rule or weight is proposed. The
  interview is one clinician's input and is not validated.
- What this document does **not** claim: that the default reward is wrong for patients; that
  any candidate is better for patients; that a higher D is therapeutically better; or that
  the simulator's monotonicity holds for people.
- The default reward, `RewardConfig`, the simulator, the seeds and the recorded results are
  unchanged.
