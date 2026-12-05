# DEV-004: Plan

Author: Planner · Revision: 1 · Date: 2026-12-04

Synthetic patient simulator (independent of RL, reward, camera, database and
frontend) and a runnable CLI demonstration of the DEV-002/003/004 foundation.
Uses the DEV-002 and DEV-003 code as implemented; if their names differ from
their plans, follow the code and record the difference.

Labels: **[REQ]** specification, **[EVID]** Tsiakas 2015, **[PROP]** engineering
proposal (not approved), **[SIM]** simulation-only (never clinical), **[APPROVAL]**
needs academic or clinical approval. "Spec" = `references/extracted/final_project_official.txt`.

**Every number in this plan's patient model is [SIM]: chosen only so that the
profiles span the SIM difficulty configuration (D-027). None comes from clinical
data or literature, and none may be presented as a clinical value.**

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-004/TASK.md` | Yes | Scope, max 2 correction cycles. |
| `workflow/tasks/DEV-002/PLAN.md`, `DEV-003/PLAN.md` | Yes (own plans) | Types and functions used by the demo. |
| `workflow/tasks/RES-002/PLAN.md` §4.4 and F-9, F-10; `REVIEW.md` | Yes | Observation list, circularity risk. |
| `docs/MDP_DESIGN.md` §7, §9, §10; `docs/DECISIONS.md` D-004, D-022, D-023, D-027 | Yes | |
| Spec §4.3.3, FR4, §4.8 II, §4.10 (l.89, 167, 193, 206, 220-225) | Yes | Metrics, sim-to-real gap, simulation evaluation, quit test. |
| Tsiakas §5, p.4 (via RES-002, verified in RES-002 REVIEW E4) | Via RES-002 | Hand-defined probabilistic user models: supports the method, not any value. |
| `CLAUDE.md` §3-§6, `pyproject.toml` (`pythonpath = ["."]`) | Yes | numpy available; warnings are errors. |

## 2. Requirements

| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Performance metrics: target accuracy, movement quality, completion time, completion status | Spec §4.3.3, FR4 | [REQ]; definitions [APPROVAL] |
| R-2 | Quit (user stops before completion) ends the session | Spec Fig. 4, §4.10 test 5 | [REQ] |
| R-3 | Algorithm evaluated in a computer simulation | Spec §4.10 | [REQ] |
| R-4 | Fatigue, pain and day-to-day variability are the sim-to-real gap | Spec §4.8 II | [REQ] (motivates fatigue and variability in the model) |
| R-5 | Observations: accuracy, quality proxy, time, completed/required reps, completion status, early termination, simulated fatigue | DEV-004 TASK.md; RES-002 §4.4 | Task scope |
| R-6 | Profiles: limited, intermediate, advanced, fatigue-sensitive, gradually improving, variable | DEV-004 TASK.md | Task scope, [SIM] |
| R-7 | Reproducible via `numpy.random.Generator`, explicit seeds | CLAUDE.md §5; TASK.md | Rule |
| R-8 | No circular validation: performance from latent parameters (capability vs demand), never shaped for a policy or reward | TASK.md; RES-002 F-10; MDP_DESIGN §10 | Rule, [PROP] |
| R-9 | Independent of reward, RL agents, camera, DB, frontend; `backend.simulation` must not import `backend.rl` | CLAUDE.md §4; TASK.md | Rule |
| R-10 | Simulated fatigue is latent, reported separately, not part of Model A | RES-002 §4.4; MDP_DESIGN §4 | [PROP] |
| R-11 | CLI demo in `experiments/`, no GUI, exact command | TASK.md | Task scope |

## 3. Current state of the code

After DEV-002/003: core types (`DifficultyConfig`, `DifficultyState`,
`ExerciseSettings`, `Action`), `StateSpace`, transitions, episode outcomes and the
safety gate. `backend/simulation/__init__.py` is a docstring only. `experiments/`
holds only `.gitkeep`.

## 4. Design and implementation steps

### 4.1 Placement

| Module | Contents |
|--------|----------|
| `backend/simulation/profiles.py` | `PatientProfile` (latent parameters), the six profile factories, `PROFILE_NAMES`, `get_profile(name)` |
| `backend/simulation/patient.py` | `SetObservation`, `LatentSnapshot`, `SetResult`, `SyntheticPatient` |
| `experiments/__init__.py` | Docstring only (makes `python -m experiments.demo_simulation` work) |
| `experiments/demo_simulation.py` | CLI demo, `main(argv) -> int` |

`backend.simulation` imports only `numpy`, the standard library and
`backend.core.difficulty.ExerciseSettings`. It takes **physical settings**, not level
indices or actions, so it knows nothing about the MDP, the agent or the safety layer.
The demo (in `experiments/`) is the only place that combines all packages.

### 4.2 Public interfaces

```python
# profiles.py
@dataclass(frozen=True)
class PatientProfile:
    name: str
    reach_capacity_deg: float               # A0  > 0
    precision_sd_deg: float                 # sigma  > 0
    fatigue_per_rep: float                  # phi  >= 0
    recovery_between_sets: float            # rho  in [0, 1]
    reach_loss_at_full_fatigue: float       # kappa in [0, 1)
    noise_increase_at_full_fatigue: float   # nu  >= 0
    improvement_per_session_deg: float      # g  >= 0
    session_variability_sd: float           # sigma_day >= 0 (log scale)
    seconds_per_rep: float                  # T0  > 0
    time_noise_sd: float                    # sigma_T >= 0 (log scale)
    quality_noise_sd: float                 # sigma_q >= 0
    quit_strain_tolerance: float            # s_star >= 0
    quit_rate: float                        # lambda >= 0

PROFILE_NAMES: tuple[str, ...]  # ("limited", "intermediate", "advanced",
                                #  "fatigue_sensitive", "gradually_improving", "variable")
def get_profile(name: str) -> PatientProfile: ...        # KeyError/ValueError for unknown names
def all_profiles() -> tuple[PatientProfile, ...]: ...    # in PROFILE_NAMES order

# patient.py
@dataclass(frozen=True)
class SetObservation:               # what a camera-based system could observe
    required_repetitions: int
    completed_repetitions: int
    completed: bool                 # completion status
    early_termination: bool         # patient stopped (quit) during this set
    target_accuracy: float | None   # fraction of completed reps inside the zone; None if 0 completed
    mean_target_error_deg: float | None
    movement_quality: float | None  # proxy in [0, 1]; None if 0 completed
    completion_time_s: float        # >= 0

@dataclass(frozen=True)
class LatentSnapshot:               # SIMULATION-ONLY, not observable, not part of Model A
    session_index: int              # 0-based
    set_index: int                  # 1-based within the session
    session_capacity_deg: float     # C_n
    fatigue_start: float            # in [0, 1]
    fatigue_end: float              # in [0, 1]

@dataclass(frozen=True)
class SetResult:
    settings: ExerciseSettings
    observation: SetObservation
    latent: LatentSnapshot

class SyntheticPatient:
    def __init__(self, profile: PatientProfile, rng: numpy.random.Generator) -> None: ...
    @property
    def profile(self) -> PatientProfile: ...
    @property
    def sessions_started(self) -> int: ...
    @property
    def session_active(self) -> bool: ...
    def start_session(self) -> None: ...
    def perform_set(self, settings: ExerciseSettings) -> SetResult: ...
```

Validation: `PatientProfile.__post_init__` checks every field against its range,
finite, real, not bool (`ValueError`/`TypeError`); `name` non-empty. `SyntheticPatient`
requires a `numpy.random.Generator` (`TypeError` for an int seed, `None` or
`RandomState`: seeding is the caller's explicit job). `perform_set` raises
`RuntimeError` if no session is active (never started, or ended by an early
termination) and `TypeError` if `settings` is not `ExerciseSettings`.
`start_session` may be called at any time and starts a new session.

### 4.3 Observation model (exact formulas, all [SIM])

Notation: target angle θ = `settings.target_angle_deg`, tolerance τ =
`settings.target_zone_tolerance_deg`, required repetitions R =
`settings.required_repetitions`. `clip(x, 0, 1) = min(1, max(0, x))`.

**Session start** (`start_session`), with n = `sessions_started` before the call:

    δ_n ~ N(0, 1)                                  (one draw, always made)
    C_n = (A0 + g · n) · exp(σ_day · δ_n)          session capacity, > 0
    F   = 0                                        fatigue reset
    sessions_started ← n + 1; set counter ← 0; session_active ← True

**Set start** (`perform_set`), set index j = set counter + 1:

    if j > 1:  F ← (1 − ρ) · F                     recovery between sets
    F_start = F

**Repetition k = 1 .. R** (F is the fatigue before repetition k). At the start of every
repetition draw, in this order and always all four:

    u_k ~ U[0, 1),   z_k^e, z_k^q, z_k^t ~ N(0, 1)

then

    A_k   = C_n · (1 − κ · F)                      effective capacity (> 0 since κ < 1)
    d_k   = θ / A_k                                relative demand (> 1 means beyond capacity)
    s_k   = max(0, d_k − 1) + F                    strain
    p_k   = min(1, λ · max(0, s_k − s*))           quit probability before this repetition
    if u_k < p_k:  stop; repetition k is not performed (early termination)
    aim_k = min(θ, A_k)                            the patient aims at the target, or as far as they can
    e_k   = aim_k + σ · (1 + ν · F) · z_k^e        reached angle
    err_k = |e_k − θ|;   hit_k = [err_k ≤ τ]
    q_k   = clip(exp(−s_k) + σ_q · z_k^q, 0, 1)    movement-quality proxy
    t_k   = T0 · max(1, d_k) · (1 + F) · exp(σ_T · z_k^t)    time for the repetition
    F     ← min(1, F + φ · d_k)                    fatigue accumulates with demand

**Set outputs**, with m = number of performed repetitions (m = R unless stopped):

    completed_repetitions = m;  required_repetitions = R
    completed             = (m == R);   early_termination = (m < R)
    target_accuracy       = (Σ hit_k) / m          or None if m = 0
    mean_target_error_deg = (Σ err_k) / m          or None if m = 0
    movement_quality      = (Σ q_k) / m            or None if m = 0
    completion_time_s     = Σ t_k                  (0.0 if m = 0)
    latent = (n, j, C_n, F_start, F)
    if early_termination:  session_active ← False  (quit ends the session, Spec Fig. 4)

Store results as Python `float`/`int`/`bool` (not numpy scalars) so dataclass equality
and printing are exact and simple. Use `math.exp`; draw with `rng.random()` and
`rng.standard_normal()` (or `rng.standard_normal(3)` after `rng.random()`, as long as
the order is fixed and documented).

**Interpretation (document in RESEARCH_NOTES):** the patient has a latent capacity
(abstract angle in the SIM unit, not anatomical, Q-11). Difficulty enters only through
the physical settings: a larger θ raises demand, a smaller τ makes hits rarer, a larger
R accumulates fatigue. Strain combines excess demand and fatigue; it lowers quality,
slows movement and raises the quit hazard. Improvement is **exogenous** (time-based,
per session started), independent of the difficulty chosen, so no policy can "cause"
it. Day-to-day variability is a multiplicative log-normal factor.

### 4.4 Mathematical properties (these are the test oracle)

Common random numbers (CRN): two fresh patients with the same profile and the same
seed draw identical `δ`, `u_k`, `z_k` sequences, because every repetition draws all
four numbers before the quit check. Then, for a single first set:

- P-1 (tolerance): for τ₂ > τ₁ with θ, R equal, everything except `target_accuracy`
  is identical, and `target_accuracy(τ₂) ≥ target_accuracy(τ₁)` (hits are pointwise
  monotone; quit, fatigue, quality, time do not depend on τ).
- P-2 (angle): for θ₂ > θ₁ with τ, R equal, `completed_repetitions(θ₂) ≤
  completed_repetitions(θ₁)` and, when both complete, `fatigue_end(θ₂) ≥ fatigue_end(θ₁)`.
  Proof sketch: by induction F^{(2)} ≥ F^{(1)} ⇒ A_k^{(2)} ≤ A_k^{(1)} ⇒ d, s, p larger ⇒
  the same u_k stops (2) no later than (1).
- P-3 (repetitions): for R₂ > R₁ with θ, τ equal, the first min(m₁, R₁) repetitions are
  identical; `completion_time_s(R₂) ≥ completion_time_s(R₁)` and
  `fatigue_end(R₂) ≥ fatigue_end(R₁)`.
- P-4 (no strain, no quit): if `s_k ≤ s*` for all k then p_k = 0 and the set completes
  (strict `u_k < p_k`).
- Invariants for every result: `0 ≤ m ≤ R`; `completed ⇔ m == R`; `early_termination ⇔ m < R`;
  `target_accuracy`, `movement_quality` ∈ [0, 1] or None ⇔ m = 0; errors ≥ 0; time ≥ 0
  and 0 iff m = 0; `0 ≤ fatigue_start ≤ fatigue_end ≤ 1` within a set (fatigue only
  grows during a set); `C_n > 0`.
- Session dynamics: fatigue is 0 at the first set of a session; at set j > 1,
  `fatigue_start = (1 − ρ) · previous fatigue_end`; after early termination
  `perform_set` raises until `start_session`.
- Reproducibility: same profile, same seed, same call sequence → equal `SetResult`
  lists; different seeds → different lists (checked on a long enough sequence).

### 4.5 Profiles (all values [SIM])

Shared defaults unless stated: ρ = 0.5, κ = 0.2, ν = 1.0, g = 0, σ_day = 0.03,
σ_T = 0.1, σ_q = 0.05, s* = 0.5, λ = 0.2.

| Profile | A0 (deg) | σ (deg) | φ | T0 (s) | Differences from defaults |
|---------|----------|---------|---|--------|---------------------------|
| `limited` | 70 | 8 | 0.03 | 4.0 | s* = 0.3 |
| `intermediate` | 110 | 5 | 0.02 | 3.0 | none |
| `advanced` | 160 | 3 | 0.01 | 2.5 | none |
| `fatigue_sensitive` | 110 | 5 | 0.08 | 3.0 | ρ = 0.3, κ = 0.3 |
| `gradually_improving` | 70 | 8 | 0.03 | 4.0 | g = 5.0 deg per session |
| `variable` | 110 | 7 | 0.02 | 3.0 | σ_day = 0.15, σ_T = 0.2, σ_q = 0.1 |

Expected qualitative behaviour on the SIM configuration (for orientation, not a test
of exact numbers): `limited` struggles above 60 deg and often quits at 150 deg;
`intermediate` handles up to about 90-120 deg; `advanced` handles 150 deg; `fatigue_sensitive`
degrades over long sets; `gradually_improving` moves from `limited`-like toward
`intermediate`-like capacity over about 8 sessions; `variable` differs strongly between
sessions. The Developer may adjust a value only if a qualitative test below fails for
a reason of scale, and must record the change and reason in IMPLEMENTATION.md and in
RESEARCH_NOTES; never to favour any policy or reward.

### 4.6 Avoiding circular validation (state verbatim in RESEARCH_NOTES and the module docstring)

1. Observations are generated only from latent patient parameters and the physical
   exercise settings (capacity versus demand, fatigue, noise). No formula references
   a reward, a policy, an "optimal" difficulty, a target success rate or the agent.
2. The simulator has no notion of a "correct" difficulty. It does not encode the
   spec's reward sign rules (too easy ≈ 0, too hard < 0), and nothing in it is
   designed so that a particular difficulty yields a particular reward.
3. Improvement is exogenous; it does not depend on the chosen difficulty, so a
   learning agent cannot obtain "patient improvement" as an artefact of the model.
4. Profile parameters are fixed in this task, before any reward function or agent
   exists (DEV-005+). Later changes need a recorded rationale that does not refer to
   agent performance.
5. `backend.simulation` cannot import `backend.rl` or `backend.safety` (AST test).
6. Limitation: because the reward will later be computed from these observations, the
   evaluation remains model-based; conclusions hold for this simulator only (Spec §4.8 II).

### 4.7 CLI demonstration

Exact command (PowerShell, from the repository root):

    .venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026

(Equivalent in Bash: `.venv/Scripts/python.exe -m experiments.demo_simulation --seed 2026`.)
Options: `--seed INT` (default 2026), `--sets INT` (≥ 1, default 200: samples per
cell in section [6]). argparse only; text output only; no files written; no GUI.

`main(argv: Sequence[str] | None = None) -> int` returns 0; `if __name__ == "__main__":
raise SystemExit(main())`. Each section uses its own generator
`numpy.random.default_rng([seed, section_number])`, so sections are independent and
reproducible. Floats are printed with fixed decimals (2 or 3).

Output outline (wording may vary, section markers and key lines must exist):

```
=== Adaptive Shoulder Rehabilitation: simulation foundation demo ===
SIMULATION-ONLY. Not clinically validated. Not a medical device.
No learning agent and no reward function are used. seed=2026, sets per cell=200

[1] Difficulty configuration (SIMULATION-ONLY example, D-027)
  target angle levels (deg, abstract; not a clock position or anatomical angle): 0:30 1:60 2:90 3:120 4:150
  target zone tolerance levels (deg; larger = easier): 0:5 1:10 2:15
  repetition levels: 0:3 1:5 2:7 3:10
  |S| = 60 states, |A| = 7 actions

[2] State enumeration and valid actions
  index  (angle, zone, reps)  angle_deg  tol_deg  reps  valid actions
      0  (0, 0, 0)               30.0      5.0     3  KEEP, INCREASE_ANGLE, INCREASE_ZONE, INCREASE_REPS
    ... (indices 0-3, 29, 58, 59 shown; plus "valid-action counts: 4 x8, 5 x.., 6 x.., 7 x..")

[3] Example transitions and safety gate
  (2, 1, 1) --INCREASE_ANGLE--> (3, 1, 1)   harder
  (2, 1, 1) --INCREASE_ZONE--> (2, 2, 1)    easier (larger zone)
  (2, 1, 1) --KEEP--> (2, 1, 1)
  (4, 2, 3) --INCREASE_ANGLE--> rejected: InvalidActionError (...)
  gate [SIM example LevelRangeConstraint lowest=(0,1,0) highest=(3,2,2)]:
    (3, 1, 1) proposed INCREASE_ANGLE -> executed KEEP (overridden: level_range)
    (2, 1, 1) proposed INCREASE_ANGLE -> executed INCREASE_ANGLE
  episode outcomes (sets per session = 3 [SIM]):
    continue | session completed (terminal) | patient quit (terminal) | safety stop (truncated)

[4] Synthetic patient profiles (latent parameters, SIMULATION-ONLY)
  name  capacity_deg  precision_sd  fatigue/rep  recovery  improvement/session  session_sd

[5] Session trace: intermediate, fixed difficulty (2, 1, 1), 3 sets, no adaptation
  set  reps  accuracy  quality  time_s  early_stop  fatigue start->end (latent)
  latent session capacity over 8 sessions: gradually_improving ..., variable ...

[6] Fixed configurations x profiles (mean over N fresh patients, first set)
  configs: easy (0,2,0)=30/15/3, medium (2,1,1)=90/10/5, hard (4,0,3)=150/5/10
  profile  config  completion_rate  mean_accuracy  mean_quality  mean_time_s  mean_fatigue_end

[7] Reproducibility
  same seed (2026) twice: identical results = yes
  different seed (2027): identical results = no
```

Section [6] uses a new `SyntheticPatient` per sample (sharing the section generator),
calls `start_session()` once and `perform_set()` once, so every sample is a fresh
patient at session 0 (this keeps `gradually_improving` comparable; its improvement is
shown in [5]). Mean accuracy and quality ignore `None` (report "n/a" if all are None).
Section [7] runs a fixed small simulation (for example the [5] trace plus one cell of
[6]) twice with the same seed and once with seed + 1 and compares the `SetResult` lists
with `==`.

### Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `backend/simulation/profiles.py`, `backend/simulation/patient.py` | New (§4.2-4.5) | developer |
| `backend/simulation/__init__.py` | Docstring: modules, SIM status, circularity rule | developer |
| `experiments/__init__.py`, `experiments/demo_simulation.py` | New (§4.7) | developer |
| `tests/test_simulated_patient.py`, `tests/test_patient_profiles.py`, `tests/test_demo_simulation.py` | New (§8) | developer |
| `tests/test_package_boundaries.py` | Add rules for `backend/simulation` | developer |
| `docs/RESEARCH_NOTES.md` | New section "Synthetic patient model (DEV-004) [SIM]": formulas of §4.3, profile table §4.5, properties §4.4, circularity §4.6, limitations | developer |
| `docs/MDP_DESIGN.md` | §9: pointer to the simulator observation fields and the latent/observable split; §7: note that the simulator's fatigue and improvement are exactly the hidden history that Model A omits | developer |
| `docs/DECISIONS.md` | Append one **Proposed** entry (next free ID): simulator design (capacity-vs-demand model, exogenous improvement, latent separate from observation, physical settings as input, CRN draw order) | developer |
| `docs/ROADMAP.md`; `README.md` (one "Simulation demo" line with the command, labelled simulation-only) | Status / command | developer |
| `workflow/tasks/DEV-004/IMPLEMENTATION.md` | Cycle 1, including the demo output of the exact command | developer |

### Simulation-only assumptions

| ID | Assumption |
|----|-----------|
| SIM-8 | Capacity-versus-demand model with a single scalar capacity per patient (no separate precision or endurance dimensions beyond σ and φ). |
| SIM-9 | Fatigue is a scalar in [0, 1], grows linearly with demand per repetition, partly recovers between sets, resets between sessions. |
| SIM-10 | Quit hazard is linear in strain above a tolerance; a quit ends the session. |
| SIM-11 | Movement quality proxy = exp(−strain) plus noise; it measures control, not effort (the spec's "effortful" notion is not modelled; F-10). |
| SIM-12 | Time per repetition scales with excess demand and fatigue, log-normal noise. |
| SIM-13 | Improvement is exogenous and linear per session; day-to-day variability is log-normal. |
| SIM-14 | All profile values of §4.5. |
| SIM-15 | Repetitions are independent given fatigue (no learning within a set, no pain). |

## 5. Risks and dependencies

- Circular validation (main risk): addressed by §4.6 and the AST boundary; the Reviewer
  must check that no formula references reward, policy or "optimal" difficulty.
- Over-claiming: profile names sound clinical; every docstring and the demo header must
  say SIMULATION-ONLY.
- Fragile tests: avoid exact numeric values; use CRN properties (P-1..P-4), invariants,
  and seed-fixed comparisons with large margins.
- Warnings as errors: avoid `numpy.mean` on empty arrays (use the m = 0 rule); avoid
  numpy scalar types in dataclasses.
- Runtime: section [6] is 6 × 3 × 200 sets of ≤ 10 repetitions; must stay well under a
  few seconds. Demo test uses `--sets 20`.
- Depends on DEV-002/003 names for the demo only; the simulator itself depends only on
  `ExerciseSettings`.

## 6. Decisions required (human approval)

None blocks this task. The observation model, profiles and the circularity safeguards
are simulation-only engineering proposals, recorded as **Proposed**. Clinical meaning of
any metric, the movement-quality definition and real fatigue/pain modelling remain
[APPROVAL] (F-9, Q-3, P-6, P-7, P-9).

## 7. Acceptance criteria

- AC-1: `SyntheticPatient.perform_set` implements the formulas of §4.3 exactly, including
  the draw order (one normal per session start; per repetition one uniform then three
  normals, always drawn before the quit check). The Reviewer can reproduce a short
  set by hand from the same generator.
- AC-2: All invariants of §4.4 hold over a fixed-seed sweep of all six profiles × all 60
  SIM settings (first set) and over multi-set sessions.
- AC-3: CRN properties P-1, P-2, P-3 hold for every profile over a fixed-seed sweep of
  seeds and settings pairs; P-4 holds for an easy setting (30 deg, 15 deg, 3 reps) for every
  profile.
- AC-4: Session dynamics: fatigue 0 at the first set of each session; recovery
  `(1 − ρ)` between sets; `perform_set` raises `RuntimeError` before `start_session` and
  after an early termination; `start_session` restarts.
- AC-5: Profiles: exactly the six names; values as in §4.5 (or documented changes);
  invalid parameters raise. Seed-fixed comparisons (≥ 300 samples): at the hard setting
  (150 deg, 5 deg, 10 reps) `advanced` has a higher mean accuracy and a lower
  early-termination rate than `limited`; at (120 deg, 10 deg, 10 reps) `fatigue_sensitive`
  has a higher mean `fatigue_end` than `intermediate`; `gradually_improving` has a higher
  mean session capacity over sessions 6-8 than over sessions 1-3; `variable` has a larger
  standard deviation of `log(session_capacity)` over 50 sessions than `intermediate`.
- AC-6: Reproducibility: identical `SetResult` sequences for equal seeds; different for
  different seeds; `SyntheticPatient` rejects non-`Generator` RNGs with `TypeError`.
- AC-7: Independence: AST test shows `backend/simulation` imports nothing from
  `backend.rl` or `backend.safety`; no module in `backend/simulation` mentions reward,
  policy or agent except in the circularity disclaimer.
- AC-8: Observable and latent outputs are separate types (`SetObservation`,
  `LatentSnapshot`); fatigue appears only in `LatentSnapshot`.
- AC-9: The demo runs with the exact command in §4.7, exits 0, prints sections [1]-[7]
  with the SIMULATION-ONLY header, shows the 60 states / 7 actions, at least one rejected
  invalid action, one safety override, the four episode outcome kinds, all six profiles,
  and "identical results = yes" / "= no" in [7]. Two runs with the same seed print
  identical output.
- AC-10: Docs: RESEARCH_NOTES contains the formulas, profile table, properties,
  circularity statement and limitations, all labelled [SIM]; MDP_DESIGN §7 and §9 notes;
  one new Proposed decision; ROADMAP and README updated; no existing decision status
  changed.
- AC-11: Full suite passes with `.venv/Scripts/python.exe -m pytest` (warnings as
  errors); the demo output of the exact command is pasted in IMPLEMENTATION.md.

## 8. Test strategy

Developer tests:
- `tests/test_simulated_patient.py`: invariants sweep (AC-2); CRN properties P-1..P-4
  (AC-3) using two patients built from `numpy.random.default_rng(seed)` with the same
  seed, over, for example, 20 seeds × selected settings pairs × all profiles; session
  dynamics (AC-4); reproducibility (AC-6); a hand-check test for one repetition with a
  profile where σ_day = σ_T = σ_q = 0 and λ = 0 (deterministic C_n = A0, q = exp(−s),
  t = T0 · max(1, d) · (1 + F)), comparing against values computed in the test from the
  formulas.
- `tests/test_patient_profiles.py`: names, validation (each field out of range, NaN, bool),
  the statistical comparisons of AC-5 with a fixed seed and wide margins.
- `tests/test_demo_simulation.py`: `main(["--seed", "7", "--sets", "20"])` returns 0;
  output contains the section markers and key lines of AC-9; two runs give identical
  output (`capsys`); seeds 7 and 8 differ in section [6]; `--sets 0` exits with an
  argparse error (`SystemExit`, code 2).
- `tests/test_package_boundaries.py`: rule for `backend/simulation`.

Independent reviewer tests (`tests/review/test_dev004_*.py`): an independent
re-implementation of the §4.3 formulas driven by the same seed, compared field by field
with `perform_set` for a few profiles and settings (this checks AC-1 and the draw order);
own CRN monotonicity checks; a test that grep-style scans `backend/simulation` source
for `reward`, `policy`, `agent`, `q_table` identifiers outside docstrings.

Parallel test design: not needed.

## 9. Deferred (out of scope)

- Reward function, any agent, adaptive loop in the demo, experiments with learning (DEV-005+).
- Pain, compensatory movements, dose-response improvement, within-set learning, Model B
  proxies, mapping observations to camera metrics (DEV-009).
- Calibration of profiles against real data (none available; [APPROVAL]).
- Plots, files, GUI.

## 10. Developer handoff prompt

```
Task ID: DEV-004 (synthetic patient simulator + CLI demo).
Input files: workflow/tasks/DEV-004/TASK.md and PLAN.md (esp. §4.3 formulas, §4.4
  properties, §4.5 profiles, §4.6 circularity, §4.7 demo); the DEV-002/DEV-003 code
  (backend/core/*, backend/rl/spaces.py, backend/rl/episode.py, backend/safety/*);
  workflow/tasks/RES-002/PLAN.md §4.4; docs/MDP_DESIGN.md §7, §9, §10;
  docs/RESEARCH_NOTES.md; CLAUDE.md §3-§6.
Approved decisions: milestone authorisation 2026-12-04 (routine reversible engineering
  decisions pre-approved); D-016..D-019. D-001..D-015 Preliminary; D-020..D-027 Proposed
  working basis for simulation only.
Expected outputs: backend/simulation/profiles.py, backend/simulation/patient.py,
  updated backend/simulation/__init__.py; experiments/__init__.py,
  experiments/demo_simulation.py; tests/test_simulated_patient.py,
  tests/test_patient_profiles.py, tests/test_demo_simulation.py, boundary-test update;
  docs per PLAN "Files to create or change"; workflow/tasks/DEV-004/IMPLEMENTATION.md
  with the output of: .venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026
Scope restrictions: no reward, agent, Q-Learning, Dyna-Q, camera, DB, API or GUI;
  backend.simulation imports only numpy, stdlib and backend.core; numpy + stdlib only;
  no new dependencies; every numeric patient parameter is labelled SIMULATION-ONLY and
  never presented as clinical; do not change existing decision statuses; no commits.
Acceptance criteria: AC-1..AC-11 in PLAN §7.
Instructions: implement the formulas and the random draw order of PLAN §4.3 exactly
  (they make the CRN properties testable). Performance must come only from latent
  parameters versus physical demand; never tune a parameter to make a policy or reward
  look good (PLAN §4.6), and copy the circularity statement into RESEARCH_NOTES and the
  module docstring. Use a numpy.random.Generator passed in explicitly. Keep outputs as
  plain Python floats/ints. Prefer property tests (P-1..P-4, invariants) over exact
  numbers. If a profile value must change to make a qualitative test meaningful, record
  the change and reason. Run .venv/Scripts/python.exe -m pytest and the demo command.
```

## 11. Reviewer handoff prompt

```
Task ID: DEV-004 (review).
Input files: workflow/tasks/DEV-004/TASK.md, PLAN.md, IMPLEMENTATION.md;
  backend/simulation/**, experiments/demo_simulation.py; the new tests; changed docs
  (RESEARCH_NOTES, MDP_DESIGN, DECISIONS, ROADMAP, README).
Approved decisions: milestone authorisation 2026-12-04; D-016..D-019 only.
Expected outputs: workflow/tasks/DEV-004/REVIEW.md (Cycle 1) with verdict APPROVED /
  CHANGES_REQUIRED / BLOCKED; independent tests in tests/review/test_dev004_*.py.
Scope restrictions: do not edit production code, developer tests or docs; at most 2
  correction cycles.
Acceptance criteria: AC-1..AC-11 in PLAN §7.
Instructions: re-implement the PLAN §4.3 formulas independently and compare with
  perform_set for the same seed (draw order included); check the CRN properties
  P-1..P-3 and invariants yourself; actively look for circular validation (any reference
  to reward, policy, optimal difficulty or target success rates in the model; parameters
  justified by agent performance); check that fatigue is only in LatentSnapshot; verify
  backend.simulation does not import backend.rl or backend.safety; run the exact demo
  command twice and compare outputs, and once with another seed; confirm every numeric
  model value is labelled SIMULATION-ONLY in code and docs; diff docs/DECISIONS.md (only
  new Proposed rows); check git status; run .venv/Scripts/python.exe -m pytest.
```
