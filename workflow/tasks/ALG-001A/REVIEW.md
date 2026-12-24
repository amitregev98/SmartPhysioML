# ALG-001A: Review (independent MDP analysis)

Author: Reviewer

## Cycle 1: 2026-12-20

### Scope reviewed
- Task: `workflow/tasks/ALG-001A/TASK.md` (read-only analysis, parallel to the ALG-001 planner);
  context from `workflow/tasks/ALG-001/TASK.md`.
- Code read in full: `backend/core/{actions,difficulty,performance,transitions}.py`,
  `backend/rl/{spaces,episode,model_b,q_learning,dyna_q}.py`, `backend/reward/set_reward.py`,
  `backend/training/{runner,model_b_runner,reward_dispatch}.py`, `backend/safety/{constraints,gate}.py`,
  `backend/simulation/{patient,profiles}.py`, `scripts/pretrain_web_agent.py`,
  `docs/js/{rl,learner,reward,difficulty,session}.js`, `docs/js/model/model_a.js`; the relevant parts of
  `docs/js/main.js` (session save and agent creation), `backend/reward/strategies.py` (history-dependent
  strategy), `scripts/export_web_model.py` (golden data).
- Docs: `references/extracted/project_specification.txt` (§3.4, §3.5, §3.8, test table),
  `docs/MDP_DESIGN.md` §4-§8 and §13, `docs/DECISIONS.md` D-047…D-056, `docs/REWARD_RESEARCH.md` §6-§7,
  `docs/WEB_AGENT_EVALUATION.md` (limitations).
- No production code, doc, learning or workflow file was changed. Git was used read-only.
- New reviewer files (all under `tests/review/`, listed again in the final section):
  `alg001a_markov_experiments.py`, `alg001a_transition_checks.py`, `alg001a_session_crosscheck.mjs`,
  `test_alg001a_independent.py`.

Notation: d = difficulty (Model A state), p = Model B performance level, t = decision index (the
decision after set t, t = 1..N-1), N = 5 sets, F = simulator fatigue, C_n = session capacity.
Everything below about values is [SIM]; nothing is a clinical value or claim.

---

## 1. The MDP as implemented

### 1.1 Shared elements (both models)

| Element | Implementation | Evidence |
|---|---|---|
| Decision epoch | After each non-final set. Set 1 is played at s_1 without a decision and nothing is learned from it; decisions t = 1..N-1; nothing after set N. | `backend/training/runner.py:299-313`, `backend/training/model_b_runner.py:86-97` |
| Difficulty d | (i_angle, i_zone, i_reps), levels 0..n-1; [SIM] config 30/60/90/120/150°, zone 5/10/15°, reps 3/5/7/10 → 5·3·4 = 60. Higher zone level = easier (`HARDER_DIRECTION`). | `backend/core/difficulty.py:45-51, 66-98, 253-263` |
| Actions A | 7: KEEP, ±angle, ±zone, ±reps. | `backend/core/actions.py:18-45` |
| Valid actions A_valid(d) | Actions that keep all levels in range; KEEP always valid; 4..7 per state, Σ = 326 (re-measured, T2). | `backend/core/transitions.py:24-43` |
| Difficulty transition | d' = f(d, a_executed), deterministic; one dimension by one level or KEEP; invalid → `InvalidActionError`. | `backend/core/transitions.py:46-58` |
| Safety | `SafetyGate.permitted_actions = A_valid ∩ ⋂ constraints`; a valid but forbidden proposal → KEEP (fallback); every constraint must permit KEEP (fail closed). Constraints: `LevelRangeConstraint` (Model A experiments only, optional), D-048 `NoHarderAfterLowAccuracyConstraint(0.6)` (acc < 0.6 removes harder actions), D-055 `NoEasierAfterHighAccuracyConstraint(0.9)` (acc ≥ 0.9 removes easier actions); acc = None → constraint permits all. | `backend/safety/gate.py:19, 64-89`, `backend/safety/constraints.py:32-52, 68-103, 106-157` |
| Mask | Default `MaskMode.PERMITTED`: the agent selects and bootstraps only over the gate's permitted set, so the gate never overrides; `MaskMode.VALID` is experimental. Learning uses the EXECUTED action. | `backend/training/runner.py:55-59, 253-271, 320-323, 357-365` |
| Outcome / termination | From set t+1: precedence SAFETY_STOP > PATIENT_QUIT > SESSION_COMPLETED (t+1 = N) > CONTINUE. Terminal (y = r): SESSION_COMPLETED, PATIENT_QUIT. Truncated (bootstrap): SAFETY_STOP (no stop rule exists; test hook only). A quit ends the simulated session. | `backend/rl/episode.py:64-79, 100-133`, `backend/training/runner.py:289-294, 328`, `backend/simulation/patient.py:253-254` |
| Reward | r_t = `reward_for_step(o_{t+1}, outcome, cfg, difficulty_changed)`: w_a·A + w_q·Q + w_t·s_time(T/m) + w_c·m/R + b·1[COMPLETED] + w_ch·g(A) − P·1[QUIT] − c·1[a_x ≠ KEEP]; missing measurements score 0. Default (D-034): w = 1, b = 1, P = 5, no challenge, c = 0. Web "spec" reward (D-050): w_a = 0, g with band 0.6-0.9, floor −1, ramp_high 0.1, c = 0.25. Per-step range of the spec reward: [−6.25, 5.0]. | `backend/reward/set_reward.py:281-295, 342-434, 437-453`, `scripts/pretrain_web_agent.py:117-133` |
| Learning rule | Q ← Q + α(y − Q), y = r (terminal) or r + γ·max_{a'∈M(s')} Q(s', a'); α = 0.1, γ = 0.9 (spec §3.5); ε-greedy ε_k = 0.9·0.9999^k, decayed after each COMPLETED session (default trigger). Dyna-Q: model update + n planning updates on uniformly drawn observed pairs; LAST_OBSERVATION model (one stored outcome per pair). | `backend/rl/q_learning.py:125-141, 259-283, 306-368`, `backend/rl/dyna_q.py:126-205`, `backend/training/runner.py:392-396` |

### 1.2 Model A

- **S** = 60 difficulty cells; index (a·n_zone + z)·n_reps + r (`backend/rl/spaces.py:98-104`).
- **A(s)** = gate-permitted subset of the 7 actions (default gate in the backend experiments: level bounds,
  optionally `LevelRangeConstraint`, never the accuracy guards: `experiments/train_agent.py:125-130`).
- **P** factorises as P(d', ω | d, a) = 1[d' = f(d, a)] · P(ω | d, a, hidden), ω = outcome of the next set.
  The state component is deterministic; ALL stochasticity sits in the reward and in the terminal flag.
  The spec (§3.4.4) speaks of a probability P(s'|s,a); under Model A this is a point mass.
- **R** = R(d, a, o', ω): it reads the next observation o', which is not part of s'. E[r | d, a] therefore
  depends on everything that shapes o' (section 2).
- **γ** = 0.9; **initial state**: deterministic (2, 1, 1) (`experiments/train_agent.py:65`); with D-051
  courses (pre-training comparison) s_1 = previous session's final d (`scripts/pretrain_web_agent.py:178-187`).
- **Episode**: one session, ≤ 4 learning steps; completed and quit sessions are terminal (no D-052 option in
  `run_episode`).
- **Purpose / use**: the specification's state (EQ8, §3.4.1). Used by all backend experiments
  (`experiments/train_agent.py`, `experiments/run_experiments.py`, DEV-006…DEV-009, reward strategies of
  D-064) and as a comparison agent in pre-training (`scripts/pretrain_web_agent.py:288`, trained without
  guards and with terminal sessions). Its greedy policy is open-loop: the action depends on d only.

### 1.3 Model B (experimental, D-047 Proposed)

- **S** = S_A × {LOW, MEDIUM, HIGH} = 180; index_B = 3·index_A + p (`backend/rl/model_b.py:39-52`);
  p = level of the last set's target accuracy, LOW < 0.6 ≤ MEDIUM < 0.9 ≤ HIGH, None → LOW
  (`backend/core/performance.py:49-70`).
- **A(s)**: same 7 actions; the mask depends on d and, with the guards, on the last accuracy. Because the
  guard thresholds equal the p thresholds, the mask is a function of (d, p) (verified, T1: 0 mismatches
  over 60 difficulties × 1008 accuracies). Exception: accuracy None gives p = LOW but an inactive guard
  (59/60 masks differ), which only follows a quit, a terminal step with no mask, so it is unreachable at
  decision and bootstrap states.
- **P**: d' = f(d, a) deterministic; p' = level of set t+1's accuracy, stochastic
  (`backend/training/model_b_runner.py:126-127`); the same set gives p' and r (r is R(s, a, s', o')).
- **Initial state**: (d_1, p_1), with p_1 from set 1 (`model_b_runner.py:93`), so the initial-state
  distribution is stochastic and patient-dependent.
- **Episode / D-052**: as Model A, except with `continue_across_sessions=True` the last step of a COMPLETED
  session is learned as truncated and bootstraps from (d_N, p_N) with its mask; a quit stays terminal
  (`model_b_runner.py:128-143`). The log keeps `terminal=True` (line 160). Reward strategies are rejected
  (lines 78-79).
- **Purpose / use**: the web app's agent. Pre-training: 5 seeds × 30,000 sessions, 6 profiles round robin,
  courses of 20 sessions, D-052 on, Dyna-Q n = 100, LAST_OBSERVATION, trained with level bounds only, the
  Q-tables averaged (D-056) (`scripts/pretrain_web_agent.py:66-94, 147-229`). App: per patient and arm,
  starts from the prior Q with an EMPTY Dyna model (`docs/js/learner.js:78-83`), ε = 0.05 constant,
  n = 100, guards on, D-052 on (`docs/js/model/model_a.js:118-126`, `docs/js/learner.js:55-59, 117-163`).

---

## 2. Markov-property analysis, variable by variable

"Affects s' / r given (s, a)?" is asked for the agent's state. Severity is the size of the measured effect
(section 3) where measured.

| # | Hidden variable | Exists? Mechanism (file:line) | Affects s' or r given (s, a)? | Severity |
|---|---|---|---|---|
| H1 | Fatigue within a set | Yes: F grows per repetition, F ← min(1, F + φ·θ/A_k) (`patient.py:225`); lowers capacity (`:195`), raises noise (`:210`), quit risk (`:201-205`), time (`:217-222`). | Only through the set's own observation; it is part of P(o' | ·), not a cross-step dependence. | none on its own |
| H2 | Fatigue across sets of a session | Yes: carried, decays F ← (1−ρ)F between sets (`patient.py:178-180`); reset to 0 each session (`:155`). | Yes: r, p' and the quit probability at the same (s, a) depend on F. Model A: TV up to 0.594 (fatigue_sensitive, t=1 vs t=4); Model B at fixed (d, p, KEEP): TV 0.37-0.41. Negligible at easy settings (≤ 0.03). | Major (profile- and difficulty-dependent) |
| H3 | Fatigue across sessions | No in the simulator (reset, `patient.py:155`). App: unknown (real person). | Simulator: no. App: possibly. | none (sim) / unknown (app) |
| H4 | Set index t | Yes: not in either state. Decides CONTINUE vs SESSION_COMPLETED (`episode.py:128-131`), the bonus b (`set_reward.py:409`), the terminal flag (`episode.py:64-69`), and indirectly F. | Yes, deterministically: the same (s, a) gives reward +b and y = r at t = N, but a bootstrapped CONTINUE at t < N. Measured reward difference t=4 vs t=3 at the same Model B state: +0.776…+1.100 (b = 1). | Major (every episode) |
| H5 | Previous performance (earlier accuracies) | Not a simulator variable, but informative about hidden C_n and F. Model A does not observe even the last accuracy. | Yes. Model A, key (d, a), last level HIGH vs not: median TV 0.542, 74/75 keys p < 0.01. Model B, previous level: median TV 0.211 vs null 0.045, 53/76 keys p < 0.01 (mixed profiles); within one profile up to 0.567 (variable), 0.327 (intermediate, hard d). | Major (Model A), moderate (Model B) |
| H6 | Previous difficulty | Yes, through F: fatigue gain per rep is φ·θ/A (`patient.py:225`) and the number of reps; previous demands raise later F. | Yes via H2; not measured separately (confounded with H2/H4). | Moderate (inferred from the mechanism) |
| H7 | Ability / patient type (profile) | Yes: A0, σ, φ, ρ, κ, s*, … fixed per patient (`profiles.py:51-146`). Pre-training mixes 6 profiles in one Q-table (`pretrain_web_agent.py:174-192`). | Yes: at the same (d, p, a), intermediate vs fatigue_sensitive: median TV 0.380, 38/38 keys p < 0.01. | Major for a shared prior (latent type) |
| H8 | Day-to-day variability (session capacity C_n) | Yes: C_n = (A0 + g·n)·exp(σ_day·δ_n), drawn per session, constant within it (`patient.py:146-150`). | Yes: at fixed (d, p, KEEP, t=1), low vs high C_n: TV up to 0.530 (variable), 0.474 (intermediate, hard d); ≤ 0.03 at easy settings. Makes consecutive sets correlated → H5. | Major at difficulties near capacity |
| H9 | Improvement over sessions | Yes, only gradually_improving (g = 5°/session) (`patient.py:148`, `profiles.py:135-139`). | Yes, across sessions (non-stationary): set-1 category at (2,1,1), session 0 vs 19: TV 0.906; controls limited 0.012, variable 0.024 (n.s.). | Major for that profile; none for g = 0 |
| H10 | Noise (precision, quality, time, quit draw) | Yes, i.i.d. per repetition (`patient.py:190-191`). | Adds variance to r and p' but is independent of history given the latent state: not a Markov violation. | none (variance only) |
| H11 | Quit probability | Yes: p_k = min(1, λ·max(0, strain − s*)), strain = max(0, θ/A_k − 1) + F (`patient.py:201-205`). | Yes, through F and C_n: P(quit | d, KEEP) for fatigue_sensitive at (2,1,1): 0.007, 0.109, 0.258, 0.383 for t = 1..4. | Major (termination and −P) |
| H12 | Accuracy feeding the guards | Yes: `SafetyContext.last_target_accuracy` (`runner.py:311-314, 354`; `model_b_runner.py:94-98, 132`). | Model A with guards: the action set depends on an unobserved quantity (60/60 difficulties), so max_{M(s')} Q(s', ·) is history-dependent (not used by any current Model A run). Model B: a function of (d, p) at every reachable decision state. | Minor (Model A, latent) / none (Model B) |
| H13 | History reward reference (D-064 C2) | Yes, opt-in only: `GatedImprovementReward` (`strategies.py:333-417`). | Yes, by design (documented "descriptive only"); rejected by the Model B runner. | Documented, opt-in |
| H14 | Pain / discomfort | Not in the simulator. App: not measured (quality = compensation only, D-049). | App: plausibly yes (spec §3.8 II). | Unknown (app) |
| H15 | Recovery between sessions / gap length | Simulator: full recovery, new C_n. App: arbitrary real gaps. | With D-052 the bootstrap crosses this gap with a fixed γ. See H16. | Unknown (app) |
| H16 | Continuation state of D-052 | Bootstrap state (d_N, p_N) vs the real next decision state (d_N, p_1 of the next session). | Measured TV of p_N vs next p_1: fatigue_sensitive 0.605 (same level only 0.226), others 0.068-0.110, advanced 0.001. The set-1 reward of the next session is never credited to any decision. | Major for fatigue-prone patients |

**Classification.**
- **Simulator, Model A**: a POMDP. The difficulty dynamics are deterministic, but reward and termination
  depend on hidden F, C_n, t and the profile. Stationary within one profile with g = 0. Non-stationary
  across sessions for gradually_improving (H9). Pre-training on the profile mixture is a POMDP with a
  latent patient type (H7).
- **Simulator, Model B**: still a POMDP, with less aliasing (the H5 Model A aliasing, median TV 0.542, is
  removed by p, but H2, H4, H7, H8 remain, and p_prev still matters). With D-052 it becomes a continuing
  task whose session boundary is aliased (H16).
- **Real app**: a POMDP and non-stationary environment: real recovery, pain, motivation, camera noise,
  irregular gaps. On top of that, the policy is non-stationary because the agent learns online with
  100 planning steps per real step from an empty model (F-6).
- The approximation is fair when the difficulty is easy for the patient. There, every measured TV is
  ≤ 0.03 (intermediate and limited at easy d, variable at (2,1,1)). It breaks down near the patient's
  capacity and for fatigue-sensitive patients, which are exactly the cases adaptation is for.

---

## 3. Empirical measurements

All runs were made by this reviewer on 2026-12-20 with the project venv. TV = total-variation distance
between empirical categorical distributions over {LOW, MEDIUM, HIGH, QUIT} of the set after the decision.
"perm p" = permutation-test p-value (permutation RNG seed 4242; 300 permutations, so 0.0033 is the
smallest possible value). The reward is the app's "spec" reward. Sample sizes are printed per line.

**Command A** (≈ 46 s): `.venv/Scripts/python.exe -I tests/review/alg001a_markov_experiments.py`
(seeds: E1 KEEP runs `default_rng([1, profile_index])` at d = (2,1,1) and `[2, profile_index]` at the pilot
difficulty chosen with `[100, profile_index]`; E2 `[3, profile_index]`; E3 `[4, profile_index]`;
E4 `[5, profile_index]`; null splits `default_rng(999)`).

**Command B** (≈ 5 s): `.venv/Scripts/python.exe -I tests/review/alg001a_transition_checks.py`
(seeds: frozen evaluation `[2027, profile, j]`; online runs `[31, profile, j, 0/1/2]`; requires `node`).

### 3.1 E1: KEEP at a fixed difficulty, 20,000 fresh patients per row (selected lines, verbatim numbers)

| Profile, d | Model A: P(next) at t=1 → t=4 | TV t=1 vs t=4 | Model B effects at fixed (d, p, KEEP) |
|---|---|---|---|
| intermediate, (2,1,1) | [0.002, 0.275, 0.723, 0.000] → [0.003, 0.310, 0.687, 0.000] | 0.036 (p 0.0033) | set index (p=HIGH) TV 0.031; previous level 0.006 (p 0.25); C_n 0.010 (p 0.20) |
| intermediate, (3,2,3) | [0.532, 0.375, 0.090, 0.002] → [0.680, 0.232, 0.029, 0.059] | 0.205 | previous level: LOW 0.327, MEDIUM 0.276, HIGH 0.227; C_n: MEDIUM 0.474, HIGH 0.361 (all p 0.0033) |
| fatigue_sensitive, (2,1,1) | [0.029, 0.524, 0.440, 0.007] → [0.248, 0.334, 0.036, 0.383] | 0.594 | set index t=1 vs t=3: LOW 0.409, MEDIUM 0.395, HIGH 0.374; previous level 0.069-0.141 (all p 0.0033) |
| fatigue_sensitive, (3,2,0) | [0.758, 0.180, 0.039, 0.024] → [0.729, 0.007, 0.000, 0.264] | 0.241 | set index 0.160-0.261; C_n 0.141-0.343 |
| variable, (2,1,1) | [0.072, 0.583, 0.345, 0.000] → [0.082, 0.601, 0.316, 0.000] | 0.029 | previous level LOW 0.280; C_n LOW 0.530 (n = 587/588) |
| variable, (3,2,2) | [0.503, 0.239, 0.238, 0.020] → [0.496, 0.262, 0.214, 0.029] | 0.031 | previous level LOW 0.567, MEDIUM 0.251; C_n MEDIUM 0.510 |
| limited, (2,1,1) | [0.802, 0.009, 0.000, 0.190] → [0.712, 0.008, 0.000, 0.281] | 0.091 | set index LOW 0.083; C_n LOW 0.066 |
| limited, (0,1,0) | [0.129, 0.406, 0.465, 0.000] → [0.136, 0.411, 0.453, 0.000] | 0.012 (p 0.020) | all ≤ 0.022 (mostly n.s.) |

Mean reward at fixed (d, KEEP) by t, fatigue_sensitive (2,1,1): +3.158, +2.509, +1.434, +1.060
(n = 20000, 19852, 17686, 13127). Reward at the same Model B state, next set completed, t=4 minus t=3: between
+0.776 and +1.100 in every row (b = 1; below 1 when F also lowers the other terms).

### 3.2 E2: uniform random valid-action policy, 6 profiles × 6000 sessions (127,123 decision rows)

| Split at the same key | Keys (≥ 100 per group) | TV median / p90 / max | Null random-split TV median / max | Keys with p < 0.01 |
|---|---|---|---|---|
| Model B (d,p,a): set index t ≤ 2 vs t ≥ 3 | 103 | 0.063 / 0.136 / 0.214 | 0.034 / 0.239 | 16/103 |
| Model B (d,p,a): previous level HIGH vs not | 76 | 0.211 / 0.423 / 0.574 | 0.045 / 0.117 | 53/76 |
| Model B (d,p,a): intermediate vs fatigue_sensitive | 38 | 0.380 / 0.667 / 0.838 | 0.045 / 0.131 | 38/38 |
| Model A (d,a): last level HIGH vs not | 75 | 0.542 / 0.789 / 0.884 | 0.044 / 0.142 | 74/75 |

717 distinct (d, p, a) keys. In one session from (2,1,1), 126 of the 180 Model B states and 42 of the 60
difficulties were visited. In this pooled population the previous-level split is partly a profile split
(H7), so E1 is the clean within-profile measurement.

### 3.3 E3: across sessions (2000 patients × 20 sessions, KEEP at (2,1,1), set-1 category)

gradually_improving: session 0 [0.984, 0.013, 0.000, 0.004] vs session 19 [0.082, 0.667, 0.252, 0.000], TV 0.906
(p 0.0033); limited TV 0.012 (p 0.29); variable TV 0.024 (p 0.20).

### 3.4 E4: D-052 bootstrap state vs the real next decision state (completed sessions only)

| Profile | n | p_N (bootstrap) | p_1 of the next session | TV | same level |
|---|---|---|---|---|---|
| limited | 1454 | [0.986, 0.014, 0, 0] | [0.906, 0.014, 0, 0.080] | 0.080 | 0.895 |
| intermediate | 5000 | [0.003, 0.307, 0.689, 0] | [0.001, 0.241, 0.757, 0] | 0.068 | 0.603 |
| advanced | 5000 | [0, 0.005, 0.995, 0] | [0, 0.004, 0.996, 0] | 0.001 (p 0.54) | 0.991 |
| fatigue_sensitive | 2059 | [0.400, 0.547, 0.053, 0] | [0.004, 0.339, 0.658, 0] | 0.605 | 0.226 |
| gradually_improving | 3436 | [0.995, 0.005, 0, 0] | [0.885, 0.114, 0.001, 0] | 0.110 | 0.881 |
| variable | 4999 | [0.081, 0.608, 0.311, 0] | [0.055, 0.566, 0.379, 0] | 0.068 | 0.469 |

### 3.5 Command B results (prior, online learning, consistency)

- T3: prior Q ∈ [−5.295, 38.206]. If a session (4 decisions) were terminal, Q could not exceed 17.20. Q above
  that confirms that D-052 makes training an effectively infinite-horizon task: the mean greedy Q over
  visited states is 35.42, about r̄/(1−γ). Under D-052 a quit therefore costs about P + γV ≈ 5 + 35,
  while the challenge term is worth at most ±1 per step. This is analysis, not a policy measurement.
  It is consistent with the "safe and easy" convergence reported in D-053.
- T3: 0/180 states without updates. 5 of 978 valid pairs have no update: (27: (0,2,1) LOW: KEEP,
  DECREASE_REPS), (33: (0,2,3) LOW: DECREASE_ZONE, DECREASE_REPS), (63: (1,2,1) LOW: KEEP). In state 27
  the app mask permits only KEEP and DECREASE_REPS, both untrained (Q = 0). The trained actions there
  (Q 6.9-14.9) are all "harder" and blocked by the D-048 guard. The app's choice in state 27 is
  therefore an untrained tie. None of the three states was visited by the frozen guarded prior.
- T3: frozen greedy prior with the guarded gate, 6 profiles × 15 patients × 20 sessions (seed 2027):
  7188 decisions, 36 distinct Model B states. Every visited state has angle level ≤ 2 (≤ 90°), for all
  profiles including advanced. Visited states with < 20 training updates on the greedy action: 0.
- T4, one real step with an empty model: the weight left on the prior Q is 0.9^(n+1). Measured
  9.000e-01 for n = 0 and 2.391e-05 for n = 100, equal to 0.9^101.
- T4, one app-like session from the prior (ε 0.05, guards, D-052), 6 profiles × 30 seeds:
  n = 100 gives mean |ΔQ| on executed pairs 3.294 (median 0.983, max 38.717), and the greedy action of a
  visited state changed in 57/180 sessions (68 flips). n = 0 gives 0.263 (median 0.070, max 4.111) and
  9/180 (9 flips).
- T5, Python `run_episode_model_b` vs the JS `SessionLearner` (planning 0, ε 0, prior Q, guards, D-052,
  six scripted sessions including two quits): executed actions equal, model terminal/truncated flags
  equal, and max |Q_py − Q_js| = 0.00e+00 in all six.

---

## 4. Transition-model checks

| Check | Result | Evidence |
|---|---|---|
| Normalisation | The production code holds no explicit probability table. LAST_OBSERVATION stores one sample per (s, a), a point mass that trivially sums to 1 but is a biased model of a stochastic outcome. ALL_OUTCOMES samples uniformly from the stored outcomes, i.e. the empirical distribution, which is normalised by construction. The experiment distributions are bincount/n. | `backend/rl/dyna_q.py:150-157, 175-180` |
| Reachable states | All 60 difficulties are reachable from (2,1,1) over valid actions, max L1 distance 5 (≥ 2 sessions). All 180 Model B states received training updates. A random policy reaches 126/180 in one session. The frozen guarded prior visits only 36 states, none above angle level 2. | T2, T3, E2 |
| Impossible transitions | 0 transitions violate "one dimension by one level, or KEEP". d' ≠ f(d, a_executed) is impossible (`make_transition` recomputes it). p' ∈ {0,1,2} by construction. | T2; `backend/rl/episode.py:121`; `test_model_a_difficulty_transition_is_deterministic_and_single_step` |
| Boundaries | Out-of-range actions are invalid and never silently KEEP. Valid actions per state: 4-7. A corner with a LOW guard can leave only {KEEP, one easier action}, which happens to be untrained (state 27). | T2, T3 |
| Terminal handling | Python: COMPLETED and QUIT terminal, SAFETY_STOP truncated. D-052: a COMPLETED last step is truncated and bootstraps from (d_N, p_N) with its guarded mask; QUIT stays terminal with no mask and reward < 0. JS is identical (T5). The first-set quit learns nothing (no decision existed). | `episode.py:64-79`; `model_b_runner.py:128-143`; `learner.js:117-128`; tests `test_completed_session_bootstraps_from_last_state_only_with_d052`, `test_quit_stays_terminal_with_d052` |
| Discretisation loss | p keeps 3 bins of one set's hit rate. It drops the exact accuracy, completion time, quality, fatigue signals (time drift within the session), t, and the history. At easy settings little is lost (TV ≤ 0.03). Near capacity, previous level and hidden C_n still change P(p') by TV 0.2-0.57 (E1). Hit rate over 3-10 repetitions is coarse: possible values are k/R. | E1, E2 |
| Python training vs JS inference: state encoding | Same index formulas (`spaces.py:98-104` ≡ `difficulty.js:69-71`; `model_b.py:43` ≡ `learner.js:40`), thresholds 0.6/0.9 exported. Golden tests and T5 agree exactly. | T5; `docs/tests/logic.test.mjs` 76/76 |
| Permitted-action mask | JS `permittedMask` ≡ Python gate with both guards (golden 480 cases; T1 shows the mask is a function of (d, p)). Mismatch by design: the prior was trained with level bounds only, the app runs with guards, so training bootstraps over actions the app forbids. Visible artefact: state 27. | `pretrain_web_agent.py:89-94, 207`; `learner.js:55-59`; F-7 |
| D-052 bootstrap target | Identical in Python and JS (T5): y = r + 0.9·max over the guarded mask of (d_N, p_N). The approximation itself is F-5. | T5; E4 |
| ε | Pre-training: 0.9·0.9999^k (final ≈ 0.061-0.064 in the prior's stats). App: 0.05 constant. Python evaluation: greedy (ε = 0). Intentional differences, but online behaviour is not evaluated (F-6). | `q_learning.py:136-141`; `model_a.js:124`; prior JSON `stats` |
| α, γ, n, model kind | 0.1 / 0.9 / 100 / last_observation in both. JS uses its own `random` source, Python separate exploration and planning streams; equivalence holds only with planning 0 and no ties (T5). | `model_a.js:118-126`; `rl.js:19-120` |
| Python suite / node suite | See "Test run". | |

---

## 5. Findings

Severity applies to the research question, not to code quality. No IMPLEMENTATION BUG was confirmed.

| ID | Label | Severity | Evidence | Suggested remedy | Confidence |
|---|---|---|---|---|---|
| R-1 | MODELLING LIMITATION | major | Model A is a POMDP: the reward and termination of (d, a) depend on hidden F, t, C_n and the profile. E1: TV up to 0.594. E2: last-level aliasing median TV 0.542, 74/75 keys. Documented qualitatively in MDP_DESIGN §6 R-1 and §7; these are the first measured sizes. | Keep Model A as the spec baseline, labelled "approximately Markov at easy settings only". If adopted, add t (or "final set" flag) to the state; report results per profile. | high |
| R-2 | MODELLING LIMITATION | major | The set index is hidden in both models but decides the bonus and the terminal flag deterministically. Reward difference at the same Model B state, t=4 vs t=3: +0.78…+1.10. | Add t or a final-set flag to the state (|S|·4 or ·2), or move the session bonus out of the per-step reward. Either needs approval (D-068+). | high |
| R-3 | MODELLING LIMITATION | major | Model B reduces but does not remove the non-Markov behaviour. Within one profile: set index TV 0.37-0.41 (fatigue_sensitive), previous level ≤ 0.567 and C_n ≤ 0.530 near capacity. E2: previous-level dependence in 53/76 keys. | Candidates: a fatigue proxy (repetition-time drift within the session, observable), t, or the previous level (|S| = 540). Evaluate them as isolated experiments, not by redefining the production MDP. | high |
| R-4 | MODELLING LIMITATION | major | Patient type is a latent constant. The prior averages over 6 profiles at the same (d, p, a) (TV median 0.380, 38/38 keys), so personalisation relies only on p and on online learning. | State it in the audit. Possible experiments: per-profile priors, or a short "calibration" feature (e.g. set-1 level of the first session) as a context variable. | high |
| R-5 | MODELLING LIMITATION | major | D-052 aliasing: the bootstrap uses (d_N, p_N), but the next decision happens at (d_N, p_1'). TV 0.605 for fatigue_sensitive (same level 22.6 %), 0.07-0.11 for the others. The next session's set-1 reward is never credited. Q-values reach 38.2 (> 17.2 finite-horizon bound): a continuing task in which a quit costs ≈ 5 + 35. Partly documented (MDP_DESIGN §8, AUD-002 S-1) without numbers. | Option: defer the last update of a session until set 1 of the next session is played, then bootstrap from the real (d, p_1') (the app already stores the agent between sessions). Or bootstrap from a "session start" state. Either is a methodology change (Proposed decision). | high |
| R-6 | MODELLING LIMITATION | major (app) | The app's online Dyna-Q starts with an empty model and runs 100 LAST_OBSERVATION planning updates per real step over the few pairs seen online. After the first step the prior keeps a weight of 0.9^101 = 2.4e-5 on that pair. One session moves executed-pair Q by 3.29 on average (vs 0.26 without planning) and changes a greedy action in 57/180 sessions (vs 9/180). The frozen evaluation (WEB_AGENT_EVALUATION, "Limitations") does not cover this. MDP_DESIGN §13 warns only qualitatively. | Evaluate the online learner (not only the frozen prior). Isolated options to compare: fewer planning steps online, ALL_OUTCOMES, planning only on pairs with ≥ k observations, exporting the pre-training model or counts with the prior. | high (mechanism); effect on outcomes not measured |
| R-7 | MODELLING LIMITATION (train/inference mismatch, documented in D-048) | minor | The prior is trained without guards and run with guards. 5 valid pairs are untrained, and in state 27 ((0,2,1), LOW) both app-permitted actions are untrained (Q = 0), so the choice there is an untrained tie. Not visited in 7188 frozen decisions. | State it. Optionally train with the guard mask in the bootstrap only, or fill the gap with a guarded fine-tuning pass. Re-check reachability under online learning. | high |
| R-8 | MODELLING LIMITATION (latent) | minor | With the accuracy guards in a Model A gate, the mask depends on an unobserved accuracy (60/60 difficulties), so the masked max of s' is history-dependent. No current Model A experiment uses the guards (`experiments/train_agent.py:125-130`; pre-training uses `guard=False` for Model A). In Model B the mask is exactly a function of (d, p), except accuracy None, which is unreachable at decision states. | Document that the accuracy guards are only Markov-consistent with Model B. Reject or flag a guarded Model A gate. | high |
| R-9 | MODELLING LIMITATION | minor | Non-stationarity over sessions (gradually_improving, TV 0.906 between sessions 0 and 19). Pre-training courses of 20 sessions mix these, and γ = 0.9 crosses session gaps of arbitrary real length in the app. | Report per profile; consider the session index or a slow-changing ability estimate as context (Phase 3 topic). | high |
| R-10 | DOC INCONSISTENCY | minor | MDP_DESIGN §7 offers "accept Model A … or adopt Model B" as the alternatives to partial observability, without saying that Model B is still a POMDP (R-3). §6 describes only the Model A transition: the Model B transition P(p' \| d, p, a) and its dependence on hidden state are not written down. §6 R-1 does note that Model B lacks the set index. | ALG-001 / ALGORITHM_AUDIT.md: write the Model B transition and the measured residual violations. | high |
| R-11 | MODELLING LIMITATION (documented) | minor | The Model A vs Model B comparison in pre-training also differs in the terminal semantics: Model A has terminal sessions, Model B uses D-052, and Model A had no change cost before INT-001. WEB_AGENT_EVALUATION line 12 states the first difference, but the comparison is not one of representation alone. | When comparing the models, train both with the same terminal rule (or say that the comparison is confounded). | high |
| R-12 | Observation (policy, Phase 2 input) | info | The frozen guarded prior never goes above angle level 2 (90°) for any profile, including advanced (A0 = 160), in 7188 decisions. | Input for Phase 2 (policy quality); not an MDP defect. | high (measurement) |

---

## 6. Short answers to the Phase 1 questions

1. **Is the formulation mathematically appropriate?** The implementation is internally consistent:
   deterministic, single-step difficulty transitions; correct masked TD targets; correct terminal and
   truncated handling; Python and JS identical to the bit (T5). As an MDP it is an approximation.
   Model A is a POMDP whose hidden part acts only through reward and termination. Model B is still a POMDP,
   with smaller aliasing. With D-052 it is a continuing task with an aliased session boundary. The
   approximation is good at easy settings (TV ≤ 0.03) and poor near capacity and for fatigue-prone
   patients (TV 0.2-0.6).
2. **What information is missing?** The set index (decides the bonus and the terminal flag), a fatigue
   signal, an ability/day-capacity estimate (partly carried by recent performance history), the patient
   type, and, for the app, pain and the time since the last session.
3. **Can the agent learn an appropriate policy from these states?** Model A can only learn an open-loop,
   population-average sequence (its greedy action ignores performance). Model B can react to the last set,
   and the prior is well covered where the policy goes (0 low-support visited states). But (a) it averages
   over latent patient types and set positions, (b) D-052 plus a quit penalty makes completion dominate
   the value scale (Q ≈ 35 vs a challenge term of ±1), consistent with the conservative policy observed
   (never above 90°), and (c) online, 100 planning steps from an empty model largely overwrite the prior
   after a single session. Whether the resulting policy is appropriate is not established here; that
   belongs to Phase 2.
4. **What limitations remain?** R-1 to R-11. In addition, every number above holds for this simulator
   only, whose fatigue, capacity and quit equations are [SIM] assumptions. The real-app classification
   (POMDP, non-stationary) cannot be measured without real data.

---

### Acceptance criteria verification
ALG-001A has no formal acceptance criteria; the TASK.md questions are answered here:
| Item | Result | Evidence |
|---|---|---|
| 1. MDP reconstructed from code (A and B) | PASS | §1 |
| 2. Markov property per hidden variable, classified (simulator / app) | PASS | §2 |
| 3. Seeded empirical evidence with commands and numbers | PASS | §3 (Commands A and B) |
| 4. Transition-model checks incl. Python/JS consistency | PASS | §4, T5 |
| Labelled findings with evidence | PASS | §5 |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `test_model_a_difficulty_transition_is_deterministic_and_single_step` | f(s,a) deterministic, one step | pass |
| `test_guarded_mask_is_a_function_of_the_model_b_level_for_every_observed_accuracy` | D-048/D-055 mask is a function of (d, p) for every k/R, R ≤ 10 | pass |
| `test_guard_with_no_accuracy_differs_from_the_low_level_mask` | documents the None edge case | pass |
| `test_completed_session_bootstraps_from_last_state_only_with_d052` | D-052 truncated bootstrap from (d_N, p_N) with mask; default terminal | pass |
| `test_quit_stays_terminal_with_d052` | quit terminal, no mask, r < 0 | pass |
| `test_planning_on_a_single_observed_pair_leaves_weight_0_9_power_n_plus_1_on_the_old_value` [0, 5, 100] | online overwrite of the prior (R-6) | pass (3) |
| `test_same_model_b_state_and_action_has_set_dependent_outcome_distribution` | hidden fatigue / set index (seed [7, 3], 3000 sessions) | pass |
| `test_python_and_javascript_sessions_learn_identical_q_tables` | Python vs JS end-to-end session (skips without node) | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest`
```
FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
AssertionError: ['tests/review/alg001a_markov_experiments.py', 'tests/review/alg001a_session_crosscheck.mjs',
 'tests/review/alg001a_transition_checks.py', 'tests/review/test_alg001a_independent.py',
 'workflow/tasks/ALG-001/', 'workflow/tasks/ALG-001A/']
1 failed, 2421 passed in 51.43s
```
The single failure is the porcelain test: `learning/CURRENT_STATE.md` does not yet name the new files. Two
of them, `workflow/tasks/ALG-001/` and `workflow/tasks/ALG-001A/`, existed before this review. The
Orchestrator arranges that update; I am not allowed to edit that file. `tests/review/test_alg001a_independent.py`
alone: `10 passed in 0.76s`. Node: `node docs/tests/logic.test.mjs` → `All 76 tests passed`.

### Findings
See §5 (R-1 … R-12). All open; none is an implementation bug.

### Verdict
`APPROVED`

Scope of the verdict: the ALG-001A analysis deliverable is complete. No implementation bug was confirmed
in the reviewed code paths, and Python training and JS inference agree exactly. R-1 … R-11 are modelling
limitations and one documentation gap. They are inputs for the ALG-001 plan and need human or academic
decisions there (Proposed decisions from D-068). They are not corrections for this task.

### New files for `learning/CURRENT_STATE.md` (porcelain test)
- `tests/review/alg001a_markov_experiments.py`
- `tests/review/alg001a_transition_checks.py`
- `tests/review/alg001a_session_crosscheck.mjs`
- `tests/review/test_alg001a_independent.py`
- `workflow/tasks/ALG-001A/REVIEW.md` (inside the untracked `workflow/tasks/ALG-001A/`)
