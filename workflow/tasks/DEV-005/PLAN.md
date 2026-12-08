# DEV-005: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Experimental, configurable reward module (EQ9 components) plus a focused numerical guard for the
simulator overflow (DEV-004 review R-1). Labels as in RES-002 (`docs/MDP_DESIGN.md` §0):
[REQ], [EVID], [PROP], [SIM], [APPROVAL]. **Every weight, threshold and normalisation constant in
this plan is [SIM]: simulation-only, unapproved, not clinical.**

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-005/TASK.md` | yes | Scope and restrictions (max 2 correction cycles) |
| `CLAUDE.md`, `workflow/STATUS.md`, `workflow/TASKS.md` | yes | matplotlib not installed → SVG with stdlib (STATUS) |
| `references/extracted/final_project_official.txt` | yes | §4.3.3, §4.4.3, §4.8 III, FR4, §4.10 tests 2-5 |
| `references/extracted/final_project_official_equations.txt` | yes | EQ9 |
| `references/extracted/media/spec_official/image4.png`, `image6.png` | yes (viewed) | Fig. 2: Performance Evaluation outputs "State & Reward"; Fig. 4: reward "shaped for optimal challenge zone", too easy r≈0, optimal r>0, too hard r<0 |
| `references/extracted/tsiakas_2015.txt` | yes | §4.4 pp.3-4 reward (exponential in level, Gaussian time, + on success, high − on quit); §5.5 p.6 quit reasons |
| `references/extracted/physiotherapist_interview.txt` | yes | Lines 40, 48, 50 (hard vs painful) |
| `references/notebooklm_mdp_research.txt` | grep | Lines 29-33, 83, 129: weights/normalisation suggested; proposals only |
| `docs/MDP_DESIGN.md` §8-§10, `docs/RESEARCH_NOTES.md` §6, `docs/DECISIONS.md` D-030, D-032 | yes | Q-4, Q-16 |
| `backend/simulation/{patient,profiles}.py`, `backend/rl/episode.py`, `tests/test_package_boundaries.py` | yes | §3 |
| `workflow/tasks/DEV-004/REVIEW.md` R-1, R-2 | yes | §4.6, §4.8 |
| `workflow/tasks/DEV-004B/PLAN.md` | yes | Reward must consume unit-free observations (geometry independence) |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Reward = Accuracy + Movement Quality + Time + Completion − Quit Penalty | EQ9, Spec §4.4.3 | [REQ] |
| R-2 | Sign rules: too easy r≈0, optimal r>0, too hard r<0; "shaped for optimal challenge zone" | Spec §4.4.3, Fig. 4 | [REQ]; operational definition [APPROVAL] (Q-4) |
| R-3 | Accuracy/quality rewards "accurate but effortful" highest, effortless low | Spec §4.4.3 | [REQ]; needs an effort signal the spec does not define (F-10) |
| R-4 | Time: long completion time may indicate too high difficulty | Spec §4.4.3 | [REQ] |
| R-5 | Completion reward when all required repetitions are completed; quit penalty when the user voluntarily stops | Spec §4.4.3, §4.10 tests 4-5 | [REQ] |
| R-6 | Metrics: target accuracy, movement quality, completion time, completion status | Spec §4.3.3, FR4 | [REQ] |
| R-7 | Reward design is a recognised risk ("may favor exercises that are either too easy or too difficult") | Spec §4.8 III | [REQ] |
| R-8 | Reward computed by the Performance Evaluation Module, passed with the state to the learning module | Spec Fig. 2 | [REQ] illustration |
| R-9 | Safety stop is truncation, no quit penalty; patient quit is terminal | D-030, Q-16, `backend/rl/episode.py` | Proposed (working basis) |
| R-10 | Quits have several causes (non-compliance, fatigue, loss of interest) | Tsiakas §5.5 p.6 | [EVID] |
| R-11 | Tsiakas reward depends on exercise level (exponential) and time (Gaussian, mean 3 units), positive on success, high negative on quit | Tsiakas §4.4 pp.3-4 | [EVID] (different design, not adopted) |
| R-12 | Hard vs painful distinction is key; tired work can be productive | Interview line 50 | Clinician input |
| R-13 | Reward from observable fields only; never `LatentSnapshot`/fatigue; simulator must not import the reward and vice versa | TASK.md, D-032, `tests/test_package_boundaries.py:26` | Task brief |
| R-14 | Optimal-challenge shaping only optional, OFF by default, clearly experimental | Orchestrator brief | Task brief |
| R-15 | All weights/thresholds [SIM]; no new dependency; SVG via stdlib | TASK.md, STATUS.md | Task brief |
| R-16 | Fix R-1 only if no result changes for the existing profiles; existing tests unchanged and passing | Orchestrator brief | Task brief |

## 3. Current state of the code
- `SetObservation` (`backend/simulation/patient.py:41-52`) has 8 observable fields; accuracy,
  error and quality are `None` iff m = 0; `early_termination = not completed` (`:190`).
- `backend/rl/episode.py`: `StepOutcome` × `TerminationReason`; timing: the action after set t
  sets the difficulty of set t+1, whose outcome classifies the transition. Hence the reward of
  decision step t is computed from the **observation of set t+1** and the step outcome.
- `tests/test_package_boundaries.py:26` already forbids `backend.reward` for `simulation`.
- R-1 failure paths (`patient.py`): `math.exp` at `:112-114` (session) and `:175` (time) raise
  `OverflowError: math range error`; `C_n` can become `inf` (`A0 + g·n` overflow) or `0.0`
  (`exp` underflow with a large negative exponent), the latter causing `ZeroDivisionError` at
  `:158`; `demand`, `reached`, `seconds` and the sums can become `inf`.
- No reward code exists.

## 4. Design and implementation steps

### 4.1 Placement (routine, reversible; Proposed as D-034)
New package **`backend/reward/`** (`__init__.py`, `set_reward.py`). Reasons: (1) Spec Fig. 2 places
reward computation in the Performance Evaluation Module, upstream of the learning module [REQ];
(2) `backend.rl` stays free of metric semantics, matching DEV-004B's boundary (agent sees state
index, permitted actions, scalar reward); (3) the boundary test already reserves `backend.reward`.
`backend.reward` imports **nothing from `backend`** (only `math`, `dataclasses`, `enum`, `typing`).
It defines its own outcome enum; the mapping from `TransitionResult` is a documented table and a
test (the training loop of DEV-006 performs it). Alternative `backend/rl/reward.py` rejected: it
would put observation semantics into the RL engine. Boundary rows to add:
`"reward": ("backend.rl", "backend.simulation", "backend.safety", *CV_WEB_DB)`, and add
`"backend.reward"` to the `core`, `rl` and `safety` rows. No existing assertion is weakened.

### 4.2 Public interface (`backend/reward/set_reward.py`, re-exported by `__init__`)
```python
class RewardOutcome(Enum):          # values match backend.rl.episode strings
    CONTINUE = "continue"
    SESSION_COMPLETED = "session_completed"
    PATIENT_QUIT = "patient_quit"
    SAFETY_STOP = "safety_stop"

class ObservedSetPerformance(Protocol):   # structural; SetObservation satisfies it, no import
    @property
    def required_repetitions(self) -> int: ...
    @property
    def completed_repetitions(self) -> int: ...
    @property
    def completed(self) -> bool: ...
    @property
    def early_termination(self) -> bool: ...
    @property
    def target_accuracy(self) -> float | None: ...
    @property
    def movement_quality(self) -> float | None: ...
    @property
    def completion_time_s(self) -> float: ...

class InvalidObservationError(ValueError): ...

@dataclass(frozen=True)
class TimeScoreConfig:
    full_score_seconds_per_rep: float     # tau_ok > 0
    zero_score_seconds_per_rep: float     # tau_max > tau_ok

@dataclass(frozen=True)
class ChallengeShapingConfig:             # EXPERIMENTAL, see 4.5
    weight: float                         # >= 0
    band_low: float                       # 0 <= band_low <= band_high <= 1
    band_high: float
    ramp: float                           # > 0

@dataclass(frozen=True)
class RewardConfig:
    accuracy_weight: float                # w_a >= 0
    movement_quality_weight: float        # w_q >= 0
    time_weight: float                    # w_t >= 0
    completion_weight: float              # w_c >= 0
    session_completion_bonus: float       # b >= 0
    quit_penalty: float                   # P >= 0 (magnitude, subtracted)
    time_score: TimeScoreConfig
    challenge: ChallengeShapingConfig | None = None   # OFF by default
    @property
    def max_total(self) -> float: ...     # w_a + w_q + w_t + w_c + b + (challenge.weight or 0)
    @property
    def min_total(self) -> float: ...     # -P

@dataclass(frozen=True)
class RewardBreakdown:
    accuracy: float
    movement_quality: float
    time: float
    completion: float
    session_completion_bonus: float
    challenge: float
    quit_penalty: float                   # >= 0, subtracted
    total: float
    outcome: RewardOutcome
    missing: tuple[str, ...]              # subset of ("accuracy", "movement_quality", "time"), this order
    challenge_enabled: bool

def reward_for_step(observation: ObservedSetPerformance, outcome: RewardOutcome,
                    config: RewardConfig) -> RewardBreakdown: ...
def simulation_example_reward_config() -> RewardConfig: ...         # [SIM], challenge None
def simulation_example_challenge_config() -> ChallengeShapingConfig: ...  # [SIM], experimental
```
`mean_target_error_deg` is deliberately **not** used: it is in degrees and depends on the zone
geometry (DEV-004B); the accuracy fraction is unit-free. Config validation: every number a finite
real (not bool), ranges as commented, `max_total` finite (raise `ValueError` if the sum
overflows), types checked (`TypeError`). No other function reads global state; pure and
deterministic; standard library only.

### 4.3 Formulas (default reward, challenge OFF)
Notation: R = required_repetitions, m = completed_repetitions, A = target_accuracy,
Q = movement_quality, T = completion_time_s, outcome o. All scores lie in [0, 1].

    s_acc  = A                        if A is not None   else 0  (missing "accuracy")
    s_q    = Q                        if Q is not None   else 0  (missing "movement_quality")
    s_time = 0                        if m = 0                   (missing "time")
             1                        if tau <= tau_ok,   tau = T / m
             0                        if tau >= tau_max
             (tau_max - tau) / (tau_max - tau_ok)   otherwise    (then clamp to [0, 1])
    s_comp = m / R

    accuracy          = w_a * s_acc                in [0, w_a]
    movement_quality  = w_q * s_q                  in [0, w_q]
    time              = w_t * s_time               in [0, w_t]
    completion        = w_c * s_comp               in [0, w_c]
    session_bonus     = b  if o = SESSION_COMPLETED else 0
    challenge         = 0  (OFF; see 4.5)
    quit_penalty      = P  if o = PATIENT_QUIT     else 0     (never on SAFETY_STOP)

    total = fsum(accuracy, movement_quality, time, completion, session_bonus, challenge, -quit_penalty)

Invariants: every component finite and inside its range; `min_total <= total <= max_total`;
`total` equals the fsum expression exactly; same inputs → equal breakdown.
Default monotonicity (challenge OFF), all else fixed: total non-decreasing in A and Q;
non-increasing in T; **a fully accurate set never earns less accuracy reward than a less accurate
one** ("accurate does not mean too easy").
Missing data: a missing component contributes 0 and is named in `missing` ("no measurement, no
reward"). A neutral fill (e.g. 0.5) is rejected: it would reward doing nothing.
Quit-step sign: on PATIENT_QUIT m < R, so total < w_a + w_q + w_t + w_c − P; if
P ≥ w_a + w_q + w_t + w_c every quit step is negative (true for the [SIM] example).

### 4.4 Termination and consistency rules (validated; violations raise `InvalidObservationError`)
| Outcome | Requires | Quit penalty | Session bonus | Episode semantics (rl.episode) |
|---------|----------|--------------|---------------|-------------------------------|
| CONTINUE | completed = True, early_termination = False | 0 | 0 | not terminal |
| SESSION_COMPLETED | completed = True, early_termination = False | 0 | b | terminal |
| PATIENT_QUIT | early_termination = True (hence not completed) | P | 0 | terminal |
| SAFETY_STOP | any consistent observation (also m = 0) | **0** | 0 | truncated (D-030, Q-16) |

Mapping from `TransitionResult` (documented, tested, applied by the DEV-006 loop):
(CONTINUE, None)→CONTINUE; (SESSION_COMPLETED, None)→SESSION_COMPLETED;
(EARLY_TERMINATION, PATIENT_QUIT)→PATIENT_QUIT; (EARLY_TERMINATION, SAFETY_STOP)→SAFETY_STOP.
On SAFETY_STOP the performance components of the repetitions actually performed still count; the
reward does not blame the agent for a stop it did not choose and is not a substitute for the
safety layer (the gate keeps the final say; the reward never permits or forbids actions).
"Not every early termination means excessive difficulty": the quit penalty is a fixed P that does
not attribute a cause (Tsiakas §5.5 p.6 lists several causes [EVID]); safety stops get none.

Observation validation (types → `TypeError`; values → `InvalidObservationError`; never clamp,
never coerce):
- missing attribute (e.g. a `LatentSnapshot`, a `SetResult`, a dict) → `TypeError`;
- R: int (not bool) ≥ 1; m: int (not bool), 0 ≤ m ≤ R; completed, early_termination: bool;
- completed == (m == R); not (completed and early_termination);
- A, Q: None or real (not bool), finite, 0 ≤ x ≤ 1 (exact, no tolerance: the simulator's means of
  values in [0, 1] stay in [0, 1] because IEEE rounding is monotonic); must be None if m = 0;
- T: real (not bool), finite, ≥ 0 (T > 0 with m = 0 is allowed: time spent before quitting);
- outcome must be a `RewardOutcome` (a string → `TypeError`); config must be a `RewardConfig`.
Rationale: a reward computed from corrupted data would silently corrupt the Q-table; failing
loudly is the reversible choice (Proposed in D-034).

### 4.5 Optimal-challenge shaping (EXPERIMENTAL, OFF by default)
Finding [PROP, analysis]: with observable data only, the spec's "too easy → r≈0" cannot be
implemented without either an effort signal (undefined in the spec, F-10) or a reference target
(a success rate or a difficulty level) that is not approved. In the simulator, a larger zone never
lowers accuracy (P-1) and a smaller angle never completes fewer repetitions (P-2), so **the default
reward is expected to be maximised by the easiest settings**. This is a prediction for DEV-006 to
measure, not a fixed result, and it is the Spec §4.8 III risk made concrete.
Optional additive term (only when `config.challenge` is set):

    g(A) = 1                                      if band_low <= A <= band_high
           max(0, 1 - (band_low - A) / ramp)      if A < band_low
           max(0, 1 - (A - band_high) / ramp)     if A > band_high
    challenge = weight * g(A)   (0 and no extra "missing" entry when A is None; "accuracy" already listed)

Risks to document: (1) the band is a target success rate, i.e. a difficulty target that is not
approved [APPROVAL]; (2) with the term ON the reward penalises accuracy above the band, which
contradicts "accurate does not mean too easy" and may teach the agent to make patients miss;
(3) the agent can reach the band by shrinking the zone (precision) rather than by therapeutic
load; (4) whether the band is reached depends on [SIM] noise parameters (precision sigma), so
tuning weight/band on the simulator is circular; (5) multiplicative gating (total × g) is rejected
because it drives the reward of an accurate set to ≈0. A level-based alternative (Tsiakas §4.4
pp.3-4, reward grows exponentially with level [EVID]) needs the state in the reward and assumes
monotonic difficulty (P-1, P-15): deferred.

### 4.6 R-1 numerical guard (`backend/simulation/patient.py`)
Fail loudly, never clamp (clamping silently changes the model). Add
`class SimulationNumericalError(ArithmeticError)` and private helpers:
`_exp(name, x)` = `math.exp(x)` with `OverflowError` re-raised as `SimulationNumericalError`
naming the quantity; `_check_finite_positive(name, x)` / `_check_finite(name, x)`.
Checks (pure reads; no change of arithmetic order, values or random draws):
- session start: `C_n` finite and > 0 (covers `A0 + g·n` overflow and exp underflow to 0). Compute
  and check `C_n` **before** assigning any attribute (`delta` has already been drawn, so the RNG has
  advanced: document "discard the patient after this error");
- per repetition: `capacity` > 0 and finite, `demand` finite, time exponent via `_exp`, `seconds`
  finite, `reached` finite;
- end of set: `total_error`, `total_quality`, `total_time` finite.
Profile validation (`profiles.py`) is **not** changed (reviewer tests construct profiles with
`uniform(0, 0.5)` SDs, `phi = 50`, `kappa = 0.999`; bounds could break them).
`reach_capacity_deg = 1e-300` stays finite (≈3e303 s per set): documented as numerically valid
but outside the meaningful domain; not an error. Byte-identity: **before editing `patient.py`**,
the Developer computes a SHA-256 of `repr()` of every `SetResult` for all six profiles × seeds
0..19 × the settings (30,15,3), (90,10,5), (150,5,10) × 2 sessions × 3 sets (start a session when
inactive), and pins the digest in the new test; the same digest must hold after the edit.
Identifiers in `backend/simulation` must still avoid "reward", "policy", "agent", "q_table".

### 4.7 Experiment script `experiments/reward_curves.py`
Command: `.venv\Scripts\python.exe -m experiments.reward_curves --seed 2026 [--svg-dir results/reward_curves]`.
Prints (stdout, header "SIMULATION-ONLY ... not clinical"): [1] the [SIM] config; [2] one-at-a-time
score curves as text tables (s_time vs tau = 0, 2, 4, 6, 8, 10, 12, 16; g vs A = 0, 0.3, 0.45, 0.6,
0.75, 0.9, 0.95, 1.0; total vs A, Q, m/R); [3] the termination table for one observation under all
four outcomes; [4] the worked examples of §4.8; [5] diagnostic: mean total (default and challenge
ON) over 200 first sets per profile for the demo states easy (0,2,0), medium (2,1,1), hard (4,0,3)
of `simulation_example_config()`, one fresh `SyntheticPatient` per (profile, state) seeded
`np.random.default_rng([seed, profile_index, sample])` so pairing is first-set only (R-2); outcome
for a set = PATIENT_QUIT if `early_termination` else CONTINUE. With `--svg-dir`, write one SVG line
chart per curve of [2] (standard library string building, `<polyline>`; axes, labels, title with
"SIMULATION-ONLY"). Without `--svg-dir` nothing is written. Deterministic for a given seed. The
diagnostic is descriptive: **no [SIM] value may be changed after seeing it** without a recorded
rationale that does not refer to agent or reward performance (RESEARCH_NOTES §6.4 rule).

### 4.8 [SIM] example values (fixed now, before any run) and worked examples
`simulation_example_reward_config()`: w_a = w_q = w_t = w_c = 1.0 (EQ9 is unweighted), b = 1.0,
P = 5.0 (> w_a + w_q + w_t + w_c, so every quit step is negative), tau_ok = 4.0 s, tau_max = 12.0 s
per repetition (chosen from the simulator's time scale T0 = 2.5-4 s so the score is not saturated;
a circularity caveat to document), challenge = None. `simulation_example_challenge_config()`:
weight 1.0, band [0.6, 0.9], ramp 0.3 (placeholders, [SIM] and [APPROVAL]).

| # | Observation (R, m, A, Q, T) | Outcome | acc | q | time | comp | bonus | chal | quit | total |
|---|------------------------------|---------|-----|---|------|------|-------|------|------|-------|
| E1 | 5, 5, 0.8, 0.7, 25 (tau 5) | CONTINUE | 0.8 | 0.7 | 0.875 | 1.0 | 0 | 0 | 0 | 3.375 |
| E2 | same as E1 | SESSION_COMPLETED | 0.8 | 0.7 | 0.875 | 1.0 | 1.0 | 0 | 0 | 4.375 |
| E3 | 5, 2, 0.5, 0.6, 14 (tau 7), early_termination | PATIENT_QUIT | 0.5 | 0.6 | 0.625 | 0.4 | 0 | 0 | 5.0 | −2.875 |
| E4 | 5, 0, None, None, 0, early_termination | PATIENT_QUIT | 0 | 0 | 0 | 0 | 0 | 0 | 5.0 | −5.0 (missing: all three) |
| E5 | same as E3 | SAFETY_STOP | 0.5 | 0.6 | 0.625 | 0.4 | 0 | 0 | 0 | 2.125 |
| E6 | 3, 3, 1.0, 0.95, 9 (tau 3) | CONTINUE | 1.0 | 0.95 | 1.0 | 1.0 | 0 | 0 | 0 | 3.95 |
| E7 | E6 with challenge ON | CONTINUE | 1.0 | 0.95 | 1.0 | 1.0 | 0 | 0.6667 | 0 | 4.6167 |
| E8 | E1 with challenge ON | CONTINUE | 0.8 | 0.7 | 0.875 | 1.0 | 0 | 1.0 | 0 | 4.375 |

E6 > E1 and E7 > E8 illustrate the easy-bias: with these placeholder values even the challenge
term does not make the in-band set better than the easy, perfect set. This is reported, not tuned.
Curves: s_time(tau): 0→1, 4→1, 6→0.75, 8→0.5, 10→0.25, 12→0, 16→0. g(A): 0→0, 0.3→0, 0.45→0.5,
0.6→1, 0.75→1, 0.9→1, 0.95→0.8333, 1.0→0.6667.

### 4.9 Data categories (to document in RESEARCH_NOTES and the module docstring)
| Category | Examples | In simulation | From a camera | Used by reward |
|----------|----------|---------------|---------------|----------------|
| Measured performance | hit fraction, repetitions, time, completion | as simulated observations | yes (FR3, FR4) | yes |
| Simulated observations | `SetObservation` fields; formulas [SIM] | yes | stand-in for measurements | yes, same interface |
| Inferred effort / challenge | success band g(A); quality proxy as "control" | derived | derived | only the optional term (OFF) |
| True pain / fatigue | `LatentSnapshot` fatigue; pain | fatigue latent only | not reliably (pain needs self-report, Tsiakas §4.2; interview line 40) | never |
Note: the simulator's quality proxy `exp(−strain)` correlates with latent fatigue by design; it is
used as an observation, never as a fatigue measurement.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/reward/__init__.py` | new: package docstring, re-exports | Developer |
| `backend/reward/set_reward.py` | new: §4.2-§4.5 | Developer |
| `backend/simulation/patient.py` | §4.6 guard only | Developer |
| `tests/test_reward.py` | new | Developer |
| `tests/test_simulator_numerics.py` | new (R-1 regression + pinned digest) | Developer |
| `tests/test_reward_curves.py` | new | Developer |
| `tests/test_package_boundaries.py` | add `reward` row; add `backend.reward` to core/rl/safety; add a static "no latent words" test for `backend/reward` (identifiers/comments must not contain "latent", "fatigue", "capacity", "snapshot", "pain"; docstrings may) | Developer |
| `experiments/reward_curves.py` | new | Developer |
| `docs/MDP_DESIGN.md` §10 | add "Experimental reward (DEV-005)" with formulas, termination table, sign-rule conformance; keep the analysis bullets | Developer |
| `docs/RESEARCH_NOTES.md` | new section "Experimental reward function (DEV-005) [SIM]": values, examples, categories, risks, easy-bias prediction; R-2 note in §6.3; R-1 guard note in §6 | Developer |
| `docs/DECISIONS.md` | add D-034 (Proposed) + rationale; text-only note under D-032 rationale about the guard | Developer |
| `docs/ADVISOR_QUESTIONS.md` | add A-13 (which reference may define "too easy": effort signal, success band, or level; is OFF-by-default acceptable?) and P-16 (observable signs of effortful-but-controlled movement) | Developer |
| `docs/ROADMAP.md`, `README.md` | optional: status line, command | Developer |
| `workflow/tasks/DEV-005/IMPLEMENTATION.md` | report | Developer |

Sign-rule conformance (to document, default config): optimal → r > 0: yes for completed sets;
too hard → r < 0: only on PATIENT_QUIT (a completed hard set scores ≥ w_c > 0); too easy → r ≈ 0:
**not implemented** (needs an approved reference; §4.5).

## 5. Risks and dependencies
- Easy-bias of the default reward (§4.5): DEV-006 results must be read with it; run both configs.
- Time thresholds confound patient speed (profile T0) with difficulty; documented limitation.
- Reward computed from simulator outputs → model-based evaluation, circularity caveat (§6.4 RN).
- Constant per-step offsets are rejected: a negative offset makes PATIENT_QUIT (terminal, value 0)
  an escape route (same argument as D-030).
- Byte-identity of the simulator: the pinned digest must be computed before the edit; the DEV-004
  reviewer oracle test must pass unchanged.
- R-2 (CRN pairing only for the first set): the experiment uses first sets only; DEV-006/008
  should use one generator per session or fresh patients (document; no code change).
- DECISIONS numbering: D-033 is reserved by DEV-004B; use D-034 (next free number if different).

## 6. Decisions required (human approval)
None blocks DEV-005 (routine, reversible, simulation-only; gate A delegated). Labelled assumptions:
placement `backend/reward` (D-034), fail-loudly validation, missing → 0, safety stop keeps partial
performance without penalty, all [SIM] values of §4.8.
To raise **before DEV-006/DEV-008 results are interpreted** (not blocking now):
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| RD-1 | Which reward configuration DEV-006 trains with, given the predicted easy-bias | default only; challenge ON only; both | Both, reported side by side, labelled [SIM] | mathematical / clinical |
| RD-2 | What may define "too easy" (spec R-2): effort signal, success band, difficulty level | as listed | Ask advisor (A-13) and physiotherapist (P-16) | clinical / academic |

## 7. Acceptance criteria
- AC-1: `backend/reward/` exists with the §4.2 public API, docstrings and type hints; it imports
  nothing from `backend`; boundary rows added (reward row; `backend.reward` banned for core, rl,
  safety; simulation row unchanged) and pass.
- AC-2: Components, ranges and total follow §4.3 exactly; `total` equals the fsum expression
  exactly; `min_total ≤ total ≤ max_total` for every valid input.
- AC-3: Observable-only: only the seven §4.2 fields are read; `LatentSnapshot`, `SetResult` and
  dicts raise `TypeError`; a real `SetObservation` from every profile is accepted unchanged; the
  static "no latent words" test passes.
- AC-4: Termination table §4.4 holds: P only on PATIENT_QUIT, never on SAFETY_STOP; b only on
  SESSION_COMPLETED; for the same observation total(SAFETY_STOP) = total(PATIENT_QUIT) + P; the
  `TransitionResult` mapping is tested for all four kinds, including terminal/truncated agreement.
- AC-5: Missing data: m = 0 and None fields give 0 contributions and the `missing` tuple in fixed
  order; E4 reproduced.
- AC-6: Invalid observations (NaN, ±inf, < 0, > 1, m > R, m < 0, R < 1, bools as ints, accuracy
  with m = 0, inconsistent completed/early_termination/outcome) raise the specified error; nothing
  is clamped or coerced. Invalid configs raise `ValueError`/`TypeError`, including an overflowing
  `max_total`.
- AC-7: Numerical stability: finite totals for extreme valid configs (weights 1e-300 and 1e300,
  tau_ok 1e-300 with tau_max 1e300) and observations (T = 0, T = 1e300); pure and deterministic.
- AC-8: Challenge shaping is OFF in `simulation_example_reward_config()`; when configured, g(A)
  matches §4.5 at the band edges, ramp ends and A = 0/1, is continuous and in [0, 1]; the risks of
  §4.5 are documented.
- AC-9: With challenge OFF, total is non-decreasing in A and Q and non-increasing in T (grid
  property tests); every PATIENT_QUIT total is negative for the [SIM] example.
- AC-10: R-1: `time_noise_sd=1000`, `session_variability_sd=1000` (both signs of the draw, by
  seed search) and `reach_capacity_deg=1e308, improvement_per_session_deg=1e308` (second session)
  raise `SimulationNumericalError` with the quantity named; the pinned SHA-256 digest of §4.6 is
  identical before and after; existing test files are not modified (except the additive boundary
  rows) and pass, including `tests/review/test_dev004_independent.py`; `profiles.py` unchanged.
- AC-11: `experiments/reward_curves.py` runs with the §4.7 command (exit 0, also `-W error`),
  prints sections [1]-[5] with "SIMULATION-ONLY", writes nothing without `--svg-dir`, writes
  well-formed SVG files (parse with `xml.etree.ElementTree`) with it, and gives identical stdout for
  the same seed. The E1-E8 values appear in [4].
- AC-12: Docs updated per the file table: formulas, termination table, sign-rule conformance,
  data-category table, easy-bias prediction, risks of shaping, R-1 guard and R-2 notes; D-034 is
  Proposed; no existing decision status changed; every value labelled [SIM].
- AC-13: Full suite passes with warnings as errors; no new dependency (`requirements.txt`,
  `pyproject.toml` unchanged).

## 8. Test strategy
- Developer tests (`tests/test_reward.py`): config validation; each component at boundaries
  (A = 0/1, tau = tau_ok, tau_max, just inside/outside, m = 0, m = R); E1-E8 to 1e-12; termination
  table; consistency errors; missing; invalid values (parametrised); bounds and exact fsum
  invariant over 2000 random valid observations from `np.random.default_rng(0)`; monotonicity
  grids; challenge g table and continuity at edges (left/right limits within 1e-9); extreme
  configs; `SetObservation` integration for six profiles × 20 seeds; `TransitionResult` mapping;
  type errors for `LatentSnapshot`/`SetResult`/dict/str outcome.
  `tests/test_simulator_numerics.py`: R-1 cases; pinned digest; "discard after error" documented
  behaviour only (no assertion on the post-error state). `tests/test_reward_curves.py`: as AC-11.
- Independent reviewer tests (`tests/review/test_dev005_independent.py`): an oracle written from
  this PLAN (not from the code) compared on random and adversarial inputs; independent checks of
  sign/termination rules; byte-identity re-check with their own digest over different seeds;
  boundary/import checks.
- Parallel test design allowed? Yes: the Reviewer may draft the oracle from PLAN §4.3-§4.5 while
  the Developer implements; files are disjoint (`tests/review/**` vs `tests/**`).

## 9. Deferred (out of scope)
- Q-Learning, training loop, choosing the configuration for training (DEV-006, RD-1).
- Level-based (Tsiakas-style) reward; effort signals; pain input; Model B.
- Profile validation bounds; one-generator-per-session CRN redesign (R-2).
- Per-patient time baselines; geometry-specific error metrics; `learning/` (EDU-002).

## 10. Developer handoff prompt
```
Task ID: DEV-005 (Experimental reward function + simulator numerical guard R-1).
Input files: workflow/tasks/DEV-005/TASK.md and PLAN.md (authoritative for formulas and values);
  workflow/tasks/DEV-004B/PLAN.md §4.1 §7 (interface boundary); backend/simulation/patient.py,
  profiles.py; backend/rl/episode.py; tests/test_package_boundaries.py; experiments/demo_simulation.py
  (style); docs/MDP_DESIGN.md §8-§10, RESEARCH_NOTES.md §6, DECISIONS.md D-030/D-032;
  workflow/tasks/DEV-004/REVIEW.md R-1/R-2.
Approved decisions: D-016..D-019. D-020..D-032 Proposed (experimental baseline). Milestone 2:
  routine reversible decisions pre-approved; no clinical/academic assumption is approved.
Expected outputs: backend/reward/{__init__,set_reward}.py; guard in backend/simulation/patient.py;
  tests/test_reward.py, tests/test_simulator_numerics.py, tests/test_reward_curves.py; additive rows
  in tests/test_package_boundaries.py; experiments/reward_curves.py; docs per PLAN file table
  (D-034 Proposed); workflow/tasks/DEV-005/IMPLEMENTATION.md (Cycle 1).
Scope restrictions: no Q-learning or training loop; backend/reward imports nothing from backend;
  reward reads only the 7 observable fields; no new dependency (no matplotlib; SVG via stdlib);
  do not change profiles.py or any existing test assertion; all values [SIM] exactly as PLAN §4.8,
  fixed before running anything; do not change a [SIM] value after seeing results.
Acceptance criteria: AC-1..AC-13 in PLAN §7.
Instructions: FIRST compute and record the pinned SHA-256 digest of PLAN §4.6 with the unmodified
  patient.py, then add the guard (no change to arithmetic order, values or draws). Implement §4.2-§4.5
  exactly; validation raises, never clamps. Reproduce E1-E8. Run
  .venv/Scripts/python.exe -m pytest and the §4.7 command; paste the command output summary and test
  count into IMPLEMENTATION.md. Report files changed, git status, deviations, open questions.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-005 (Experimental reward function + simulator numerical guard R-1).
Input files: workflow/tasks/DEV-005/PLAN.md and IMPLEMENTATION.md; backend/reward/**;
  backend/simulation/patient.py diff; new tests; tests/test_package_boundaries.py diff;
  experiments/reward_curves.py; docs diffs; references for EQ9/Fig. 4 and Tsiakas §4.4, §5.5.
Approved decisions: D-016..D-019; all else Proposed/Preliminary.
Expected outputs: tests/review/test_dev005_independent.py; workflow/tasks/DEV-005/REVIEW.md
  (Cycle 1) with verdict APPROVED / CHANGES_REQUIRED / BLOCKED.
Scope restrictions: edit only tests/review/** and REVIEW.md. Max 2 correction cycles.
Acceptance criteria: AC-1..AC-13 in PLAN §7.
Instructions: (1) write an oracle from PLAN §4.3-§4.5 (not from the code) and compare on random and
  adversarial inputs, including E1-E8; (2) verify no reward input can come from LatentSnapshot and
  that backend/reward imports nothing from backend, and backend/simulation does not import it;
  (3) verify the termination table, especially no quit penalty on SAFETY_STOP; (4) verify the
  simulator is byte-identical for the six profiles with your own digest over other seeds/settings,
  that tests/review/test_dev004_independent.py passes unmodified, and that the R-1 cases raise
  SimulationNumericalError; (5) check no existing test assertion was weakened (git diff tests/);
  (6) check docs: formulas match code, every value [SIM], D-034 Proposed, no status changed, the
  easy-bias prediction and shaping risks are stated honestly; (7) run the §4.7 command and
  .venv/Scripts/python.exe -m pytest (warnings as errors); report the count.
```
