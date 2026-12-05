# DEV-003: Plan

Author: Planner · Revision: 1 · Date: 2026-12-04

Deterministic difficulty transitions, episode outcome semantics and a
simulation-only safety-constraint interface. Builds on the DEV-002 types
(`workflow/tasks/DEV-002/PLAN.md` §4); if DEV-002 deviated from its plan, follow
the code as implemented and note it.

Labels: **[REQ]** specification, **[EVID]** Tsiakas 2015, **[PROP]** engineering
proposal (not approved), **[SIM]** simulation-only, **[APPROVAL]** needs academic
or clinical approval. "Spec" = `references/extracted/final_project_official.txt`.

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-003/TASK.md` | Yes | Scope, max 2 correction cycles. |
| `workflow/tasks/DEV-002/PLAN.md` | Yes (own plan) | Types this task uses. |
| `workflow/tasks/RES-002/PLAN.md` §4.1, §4.3; `REVIEW.md` R-1, R-2 | Yes | R-1, R-2 are addressed here (§4.5). |
| `docs/MDP_DESIGN.md` §5, §6, §8, §12, §14; `docs/DECISIONS.md` D-010, D-022..D-026 | Yes | Working basis (Preliminary/Proposed). |
| Spec §4.4.2, §4.4.4, Fig. 4 (via RES-002 review), §4.10 tests 4-5 | Yes | Lines 112-139, 220-225. |
| `CLAUDE.md` §3-§6, `tests/test_smoke.py` | Yes | Package boundaries, test rules. |

## 2. Requirements

| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Each action changes one dimension by one level, or keeps | Spec §4.4.2, §4.4.4 | [REQ]; D-009 Preliminary |
| R-2 | T = P(s' given s, a) | Spec §4.4.4, EQ10 | [REQ] |
| R-3 | Out-of-bounds actions are invalid: excluded from `valid_actions`, rejected explicitly, never silently KEEP; KEEP always valid | D-025 | [PROP] |
| R-4 | Deterministic difficulty transition separate from stochastic patient outcome | D-022 | [PROP] |
| R-5 | Outcomes CONTINUE / SESSION_COMPLETED / EARLY_TERMINATION; safety stop distinguished from patient quit | D-023; Spec Fig. 4 (Goal "Session complete", Quit "User stopped early"), §4.10 tests 4-5 | [REQ] for Goal/Quit; [PROP] for the rest |
| R-6 | Independent safety constraints with final say; permitted ⊆ valid, non-empty, deterministic, configurable, no clinical values, default = bounds only | CLAUDE.md §3; D-010 (Preliminary); D-026 (Proposed). Not in the spec (F-12) | [PROP] |
| R-7 | Document that P(end) is not stationary/Markov under Model A | RES-002 REVIEW R-1 | Task scope |
| R-8 | Decide (as a labelled proposal) whether a safety stop is terminal or truncated | RES-002 REVIEW R-2 | Task scope, [PROP] |
| R-9 | No medically approved boundaries invented | DEV-003 TASK.md; CLAUDE.md §8 | Rule |

## 3. Current state of the code

After DEV-002: `backend/core/difficulty.py`, `backend/core/actions.py`,
`backend/rl/spaces.py`, `tests/test_package_boundaries.py`. No transition, episode or
safety code exists.

## 4. Design and implementation steps

### 4.1 Placement (engineering proposal, record as a new Proposed decision)

| Module | Contents | Reason |
|--------|----------|--------|
| `backend/core/transitions.py` | `InvalidActionError`, `is_valid_action`, `valid_actions`, `apply_action` | The deterministic difficulty change is the "Difficulty Adaptation Module" (Spec §4.3.5). The safety layer needs `valid_actions` and must not import RL code. |
| `backend/rl/episode.py` | `StepOutcome`, `TerminationReason`, `TransitionResult`, `make_transition` | Episode/terminal semantics exist for learning (bootstrapping): an MDP concern. |
| `backend/safety/` (new package: `__init__.py`, `constraints.py`, `gate.py`) | `SafetyContext`, `SafetyConstraint`, `LevelRangeConstraint`, `SafetyDecision`, `SafetyGate`, `SafetyConfigurationError`, `FALLBACK_ACTION` | Independent of the agent (D-010, D-026, RES-002 §4.3: "should not live in backend.rl"). Depends only on `backend.core`. CLAUDE.md §4 allows new packages when a task needs them, depending on core. |

Dependency rules: `backend.safety` → `backend.core` only. `backend.core` imports none
of `backend.rl`, `backend.safety`, `backend.simulation`. `backend.rl` may import
`backend.core`; it does not need `backend.safety` in this task.

### 4.2 `backend/core/transitions.py`

```python
class InvalidActionError(ValueError):
    """Raised when an action would move a level outside the configured bounds."""
    def __init__(self, state: DifficultyState, action: Action) -> None: ...
    state: DifficultyState
    action: Action

def is_valid_action(state: DifficultyState, action: Action, config: DifficultyConfig) -> bool: ...
def valid_actions(state: DifficultyState, config: DifficultyConfig) -> tuple[Action, ...]: ...
def apply_action(state: DifficultyState, action: Action, config: DifficultyConfig) -> DifficultyState: ...
```

Behaviour:
- All three first call `ensure_action(action)` (`TypeError` for non-actions) where
  applicable and `config.validate_state(state)` (`TypeError`/`ValueError` for a
  foreign or out-of-bounds *state*). A bad state is a caller error, distinct from
  an invalid action.
- `is_valid_action`: KEEP → True; else `(d, delta) = action_effect(action)`, True iff
  `0 <= state.level(d) + delta <= n_d - 1`.
- `valid_actions`: valid actions in `Action` order (KEEP first). Returns a tuple.
- `apply_action`: KEEP → returns `state` (same value); valid → `state.with_level(d, level + delta)`;
  invalid → `InvalidActionError` (message names state, action and bound). Never
  returns KEEP's result for an invalid action. Pure: no I/O, no randomness, no globals.

### 4.3 `backend/rl/episode.py`

Timing convention [PROP] (D-006 working assumption, decision per set):
set 1 is played at the initial difficulty `s_0` without a decision. At the end of
set `t` (t = 1 .. N-1) the agent proposes an action, the safety gate returns the
executed action `a_t`, `s_t = f(s_{t-1}, a_t)` is played as set `t+1`, and the outcome
of set `t+1` decides the kind of the transition. No decision follows the final set N.

```python
class StepOutcome(Enum):
    CONTINUE = "continue"
    SESSION_COMPLETED = "session_completed"
    EARLY_TERMINATION = "early_termination"

class TerminationReason(Enum):
    PATIENT_QUIT = "patient_quit"
    SAFETY_STOP = "safety_stop"

@dataclass(frozen=True)
class TransitionResult:
    state: DifficultyState              # difficulty before the decision
    executed_action: Action             # action after the safety gate
    next_state: DifficultyState         # f(state, executed_action), always defined
    outcome: StepOutcome
    termination_reason: TerminationReason | None
    @property
    def is_terminal(self) -> bool: ...   # no bootstrapping from next_state
    @property
    def is_truncated(self) -> bool: ...  # episode ends, but bootstrapping from next_state is allowed
    @property
    def ends_episode(self) -> bool: ...  # is_terminal or is_truncated

def make_transition(
    state: DifficultyState,
    executed_action: Action,
    config: DifficultyConfig,
    *,
    next_set_number: int,
    sets_per_session: int,
    patient_stopped_early: bool,
    safety_stop: bool,
) -> TransitionResult: ...
```

`TransitionResult.__post_init__` enforces: `termination_reason is not None` iff
`outcome is EARLY_TERMINATION`; `next_state == apply_action(state, executed_action, config)`
cannot be checked there (no config), so `make_transition` is the intended
constructor (document this).

`make_transition`:
1. Validate: `sets_per_session` int `>= 2`; `next_set_number` int with
   `2 <= next_set_number <= sets_per_session` (`ValueError`/`TypeError`; bools rejected);
   flags are `bool`.
2. `next_state = apply_action(state, executed_action, config)` (propagates
   `InvalidActionError`).
3. Classification, in this precedence [PROP]:
   1. `safety_stop` → EARLY_TERMINATION, SAFETY_STOP
   2. `patient_stopped_early` → EARLY_TERMINATION, PATIENT_QUIT
   3. `next_set_number == sets_per_session` → SESSION_COMPLETED
   4. otherwise CONTINUE

Terminal/truncated table (answers R-2, [PROP]):

| Outcome | Reason | `is_terminal` | `is_truncated` | Basis |
|---------|--------|---------------|----------------|-------|
| CONTINUE | None | False | False | |
| SESSION_COMPLETED | None | True | False | Goal state, Spec Fig. 4 [REQ] |
| EARLY_TERMINATION | PATIENT_QUIT | True | False | Quit state, Spec Fig. 4, §4.10 test 5 [REQ] |
| EARLY_TERMINATION | SAFETY_STOP | False | True | [PROP], see rationale |

Rationale for "safety stop = truncation" [PROP]: a safety stop is imposed by the
independent layer, outside the patient dynamics the agent learns. Treated as terminal
with no Quit Penalty, it would give a value of 0 that can look attractive when
in-session rewards are negative (an escape route); with a penalty, the agent would be
blamed for a stop it did not choose. Bootstrapping from `next_state` makes the stop
value-neutral. Trade-off: if safety stops correlate with excessive difficulty, the
signal is hidden from learning; the reward task (DEV-005+) may revisit this. Precedence
of SAFETY_STOP over PATIENT_QUIT follows the same logic. Needs advisor confirmation
(add to A-5).

Simulation step limits (D-023) are not modelled here: sessions have a fixed number
of sets. Deferred to the experiment harness.

### 4.4 `backend/safety/`

`constraints.py`:

```python
@dataclass(frozen=True)
class SafetyContext:
    """Information available to safety rules at a decision point (simulation-only)."""
    completed_sets: int        # sets completed in the current session, >= 1 at a decision

class SafetyConstraint(Protocol):
    name: str
    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]: ...

class LevelRangeConstraint:
    """SIMULATION-ONLY example: keep each level inside [lowest, highest]. Not a clinical limit."""
    def __init__(self, lowest: DifficultyState, highest: DifficultyState, name: str = "level_range") -> None: ...
    def permitted_actions(self, state, config, context) -> frozenset[Action]: ...
```

`LevelRangeConstraint` rules:
- Construction: `lowest.level(d) <= highest.level(d)` for all d (`ValueError`). At call
  time, `config.validate_state(highest)` and `config.validate_state(lowest)`.
- Distance of a level x from the range of dimension d:
  `dist_d(x) = max(low_d - x, 0, x - high_d)`.
- KEEP is always permitted. A non-KEEP action `(d, delta)` that is valid is permitted iff
  `dist_d(x + delta) == 0` or `dist_d(x + delta) < dist_d(x)`, where `x = state.level(d)`.
  So inside the range nothing may leave it, and outside the range only moves toward it
  are permitted (recovery when the initial difficulty was set outside the range).
- Invalid (out-of-bounds) actions are never returned.

`gate.py`:

```python
FALLBACK_ACTION: Action = Action.KEEP

class SafetyConfigurationError(ValueError): ...

@dataclass(frozen=True)
class SafetyDecision:
    proposed_action: Action
    executed_action: Action
    overridden: bool
    reasons: tuple[str, ...]          # names of the constraints that rejected the proposal; () if not overridden

class SafetyGate:
    def __init__(self, config: DifficultyConfig, constraints: Sequence[SafetyConstraint] = ()) -> None: ...
    def permitted_actions(self, state: DifficultyState, context: SafetyContext) -> frozenset[Action]: ...
    def review(self, state: DifficultyState, proposed_action: Action, context: SafetyContext) -> SafetyDecision: ...
```

- `permitted_actions = frozenset(valid_actions(state, config)) ∩ ⋂_c c.permitted_actions(state, config, context)`.
  With no constraints, it equals the valid set (default = bounds only, D-026).
- Each constraint result must be a `frozenset` of `Action`; otherwise
  `SafetyConfigurationError`. If the intersection does not contain KEEP, raise
  `SafetyConfigurationError` (fail closed). Rule [PROP]: in this milestone every
  constraint must permit KEEP, so the fallback always exists and the permitted set is
  never empty. Forcing a decrease (for example on pain) is deferred and needs clinical
  approval.
- `review`: `ensure_action(proposed_action)`; if the proposal is not valid in `state`,
  raise `InvalidActionError` (agent bug, D-025; validity is the MDP's bound, permission
  is the safety layer's). If valid and permitted → executed = proposed, `overridden=False`,
  `reasons=()`. If valid but not permitted → executed = `FALLBACK_ACTION`,
  `overridden=True`, `reasons` = names of the constraints (in constructor order) whose
  set excludes the proposal.
- The gate stores the constraints as a tuple; it has no mutable state; it never calls
  RL code. Constraint `name` values must be unique (`ValueError` at construction).

`backend/safety/__init__.py`: docstring stating independence from the agent,
simulation-only status, "the specification defines no safety layer (F-12)", and that
no clinical values are included.

### 4.5 Documentation (R-1, R-2)

- `docs/MDP_DESIGN.md` §6 (R-1): add that `f(s, a)` is deterministic only for the
  **executed** action; if learning used the proposed action and the gate depended on
  context, `s' = f(s, Gate(s, a, context))` would be stochastic from the agent's view (Q-6).
  The probability of ending, `P(end | s, a)`, depends on the set number and on latent
  patient state (fatigue, ability), neither of which is in Model A, so it is neither
  stationary nor Markov in Model A. Possible remedies (set index in the state, Model B)
  are [APPROVAL] and not implemented.
- `docs/MDP_DESIGN.md` §8 (R-2): the terminal/truncated table and rationale of §4.3,
  labelled [PROP]; add open question Q-16 "Safety stop: terminal or truncated for
  bootstrapping?" (Status Open, proposal: truncated).
- `docs/MDP_DESIGN.md` §5, §12: "Implementation (DEV-003)" notes with module paths.
- `docs/DECISIONS.md`: append **Proposed** entries (next free IDs): (a) placement of
  transitions in `backend.core` and the new `backend.safety` package; (b) episode timing,
  precedence and terminal/truncated semantics; (c) gate rules (invalid proposal raises,
  KEEP fallback, every constraint permits KEEP, fail closed). Change no existing status.
- `docs/ADVISOR_QUESTIONS.md`: extend A-5 with "is a safety stop terminal or truncated
  for learning? (Q-16)".
- `docs/ROADMAP.md`: DEV-003 status.

### Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `backend/core/transitions.py` | New (§4.2) | developer |
| `backend/rl/episode.py` | New (§4.3) | developer |
| `backend/safety/__init__.py`, `constraints.py`, `gate.py` | New package (§4.4) | developer |
| `backend/core/__init__.py`, `backend/rl/__init__.py` | Docstring module list | developer |
| `tests/test_transitions.py`, `tests/test_episode.py`, `tests/test_safety.py` | New (§8) | developer |
| `tests/test_package_boundaries.py` | Add `backend.safety` rules | developer |
| `tests/test_smoke.py` | Add `"backend.safety"` to `BACKEND_MODULES` | developer |
| `docs/MDP_DESIGN.md`, `docs/DECISIONS.md`, `docs/ADVISOR_QUESTIONS.md`, `docs/ROADMAP.md` | §4.5 | developer |
| `workflow/tasks/DEV-003/IMPLEMENTATION.md` | Cycle 1 | developer |

### Expected mathematical behaviour

- Transition: `f(s, KEEP) = s`; `f(s, (d, δ)) = s` with `i_d ← i_d + δ`, defined iff
  `0 <= i_d + δ <= n_d - 1`.
- Invariants for every state s and every valid action a:
  - `f(s, a)` is inside the config (closure);
  - `‖f(s, a) - s‖_1 = 1` for non-KEEP, exactly one coordinate changes, by `δ`; `= 0` for KEEP;
  - `f(f(s, (d,+1)), (d,-1)) = s` when `(d,+1)` is valid (reversibility);
  - `KEEP ∈ valid(s)`;
  - `|valid(s)| = 1 + Σ_d ( [i_d < n_d - 1] + [i_d > 0] )`; hence `4 <= |valid(s)| <= 7`
    when all `n_d >= 2`, exactly 7 for interior states, 4 at the 8 corners; a dimension with
    `n_d = 1` contributes 0. SIM config (5,3,4): 60 states, the sum of `|valid(s)|` over
    S equals `60 + 2·(4·3·4) + 2·(5·2·4) + 2·(5·3·3) = 60 + 96 + 80 + 90 = 326`.
- Safety invariants (all states, all contexts tested): `KEEP ∈ Permitted(s,c) ⊆ Valid(s)`;
  `review(...).executed_action ∈ Permitted(s,c)`; `overridden ⇔ executed != proposed`;
  determinism (same inputs → equal decisions).
- Episode: precedence and terminal/truncated table in §4.3; `is_terminal` and
  `is_truncated` are never both True.
- R-1 witness: for the same `(s, a)`, the outcome differs with `next_set_number`
  (CONTINUE vs SESSION_COMPLETED); for a context-dependent constraint, the executed
  action differs with the context.

### Simulation-only assumptions

| ID | Assumption | Label |
|----|-----------|-------|
| SIM-5 | Fixed number of sets per session N (value chosen by the caller, e.g. the DEV-004 demo) | [SIM]; real value [APPROVAL] (P-8) |
| SIM-6 | `LevelRangeConstraint` limits are example values, not clinical limits | [SIM] |
| SIM-7 | `SafetyContext` contains only `completed_sets`; pain or fatigue inputs need approval (Q-7, P-6) | [SIM]/[APPROVAL] |
| PROP-1 | Safety stop = truncation, patient quit = terminal; SAFETY_STOP precedes PATIENT_QUIT | [PROP] (R-2) |
| PROP-2 | Every constraint permits KEEP; fallback KEEP; invalid proposals raise | [PROP] |

## 5. Risks and dependencies

- Depends on DEV-002 names (`ensure_action`, `action_effect`, `with_level`,
  `validate_state`). Adapt to the implemented names if they differ, and record it.
- Protocol with a `name` attribute: keep it a plain attribute; tests use small classes
  that satisfy it structurally (no `runtime_checkable` needed).
- R-2 proposal affects the future reward and Q-Learning tasks; it is a flag only here
  and is easy to change.
- Over-engineering risk: no plugin registries, no strategy hierarchies; two small
  constraint/gate modules are enough.

## 6. Decisions required (human approval)

None blocks this task. PROP-1 and PROP-2 and the module placement are reversible
engineering proposals within the milestone delegation and are recorded as
**Proposed**. Q-6 (learn from proposed or executed action) and Q-16 stay open for the
advisor; the code supports both by recording both actions in `SafetyDecision`.

## 7. Acceptance criteria

- AC-1: `apply_action` is pure and deterministic; for every state of the SIM config
  and of a config with a dimension of size 1 (e.g. level counts (1,3,2)), and every valid
  action, the closure, L1 = 1 (non-KEEP), single-coordinate, reversibility and KEEP
  identity invariants hold.
- AC-2: For every state and every action not in `valid_actions`, `apply_action` raises
  `InvalidActionError` (never returns a state); `is_valid_action` agrees with
  `valid_actions` for every (state, action) pair.
- AC-3: `|valid_actions(s)|` equals the formula in "Expected mathematical behaviour"
  for every state of the tested configs; the SIM total is 326; corners have 4, interior
  states 7; KEEP is first and always present; order follows `Action`.
- AC-4: Non-actions (int, str, None) raise `TypeError`; foreign or out-of-bounds states
  raise `ValueError`/`TypeError`, not `InvalidActionError`.
- AC-5: `make_transition` implements the precedence and the terminal/truncated table
  exactly (all 8 combinations of the two flags × final/non-final set tested);
  `next_state == apply_action(state, executed_action, config)` in every case; invalid
  `next_set_number`/`sets_per_session` values raise.
- AC-6: `SafetyGate` with no constraints permits exactly `valid_actions(s)`; with
  constraints, `KEEP ∈ permitted ⊆ valid` for all states; the executed action is always
  permitted; override records `overridden=True`, `executed_action=KEEP` and the
  rejecting constraint names; an invalid proposal raises `InvalidActionError`; a constraint
  that omits KEEP or returns a non-frozenset raises `SafetyConfigurationError`.
- AC-7: `LevelRangeConstraint` boundary behaviour: at `highest`/`lowest` levels the
  outward action is not permitted, one level inside it is; outside the range only actions
  toward it (and KEEP) are permitted; invalid lows/highs raise `ValueError`.
- AC-8: `backend.safety` imports only `backend.core` (and stdlib); `backend.core` imports
  none of `backend.rl`, `backend.safety`, `backend.simulation` (AST boundary test);
  `backend.safety` is in the smoke-test module list.
- AC-9: No clinical values in code or docs; `LevelRangeConstraint` and the package
  docstring say SIMULATION-ONLY; no reward, Q-Learning or Dyna-Q code.
- AC-10: Docs: MDP_DESIGN §6 contains the R-1 statement, §8 the terminal/truncated table
  labelled [PROP], Q-16 added; new DECISIONS entries are Proposed and no existing status
  changed; A-5 extended; ROADMAP updated.
- AC-11: Full suite passes with `.venv/Scripts/python.exe -m pytest` (warnings as
  errors); result in IMPLEMENTATION.md.

## 8. Test strategy

Developer tests:
- `tests/test_transitions.py`: exhaustive loops over all states × all 7 actions for the
  SIM config and for level counts (1,3,2) and (2,2,2): invariants of AC-1..AC-3; error
  types of AC-4; specific corner checks (state (0,0,0): valid = {KEEP, INCREASE_ANGLE,
  INCREASE_ZONE, INCREASE_REPS}; state (4,2,3): {KEEP, DECREASE_ANGLE, DECREASE_ZONE,
  DECREASE_REPS}).
- `tests/test_episode.py`: parametrised table over (safety_stop, patient_stopped_early,
  final set) → (outcome, reason, is_terminal, is_truncated); invalid set numbers
  (1, N+1, bool, `sets_per_session = 1`); `TransitionResult` consistency check
  (reason without EARLY_TERMINATION raises); R-1 witness test.
- `tests/test_safety.py`: invariants of AC-6 exhaustively over states × actions ×
  contexts `completed_sets ∈ {1, 2, 3}` with (i) no constraints, (ii) a
  `LevelRangeConstraint` with lowest (0,1,0) and highest (3,2,2) on the SIM config,
  (iii) a test-only context-dependent constraint (e.g. forbids INCREASE_REPS when
  `completed_sets >= 2`, defined in the test file and documented as a test fixture);
  boundary cases of AC-7 including a state outside the range; misbehaving constraints;
  duplicate names; determinism (two reviews equal).
- `tests/test_package_boundaries.py`: rules for `backend/safety`.

Independent reviewer tests (`tests/review/test_dev003_*.py`): own reference
implementation of `f` and of `|valid(s)|` compared exhaustively on random level counts
(fixed seed); a hypothesis-free random walk (fixed-seed `numpy.random.Generator`, 10 000
steps choosing uniformly from `valid_actions`, optionally through the gate) that must
never leave the bounds or the permitted range; check of the R-2 table.

Parallel test design: not needed.

## 9. Deferred (out of scope)

- Reward (including Quit Penalty application), Q-Learning, Dyna-Q, choice of proposed
  vs executed action for learning (Q-6).
- Safety rules based on pain, fatigue or clinician limits (need approval); forcing
  decreases or stopping a session from the gate.
- Step-limit truncation in the experiment harness; difficulty carry-over between
  sessions (Q-5); RESEARCH_NOTES R-3 page fixes.

## 10. Developer handoff prompt

```
Task ID: DEV-003 (MDP transition model + simulation-only safety-constraint interface).
Input files: workflow/tasks/DEV-003/TASK.md and PLAN.md (esp. §4, §7);
  workflow/tasks/DEV-002/PLAN.md §4 and the DEV-002 code (backend/core/difficulty.py,
  backend/core/actions.py, backend/rl/spaces.py); workflow/tasks/RES-002/PLAN.md §4.3
  and REVIEW.md findings R-1, R-2; docs/MDP_DESIGN.md §5, §6, §8, §12, §14;
  docs/DECISIONS.md D-010, D-022..D-026; CLAUDE.md §3-§6.
Approved decisions: milestone authorisation 2026-12-04 (routine reversible engineering
  decisions pre-approved); D-016..D-019. D-001..D-015 Preliminary baseline; D-020..D-027
  Proposed working basis for simulation only.
Expected outputs: backend/core/transitions.py; backend/rl/episode.py; new package
  backend/safety/ (__init__.py, constraints.py, gate.py); tests/test_transitions.py,
  tests/test_episode.py, tests/test_safety.py; updates to tests/test_package_boundaries.py
  and tests/test_smoke.py; docs per PLAN §4.5; workflow/tasks/DEV-003/IMPLEMENTATION.md.
Scope restrictions: no reward, Q-Learning, Dyna-Q or simulator code; no clinical values
  (all limits are SIMULATION-ONLY examples); backend.safety must import only backend.core;
  backend.core must not import rl/safety/simulation; stdlib only; no new dependencies; no
  change to existing decision statuses; no commits.
Acceptance criteria: AC-1..AC-11 in PLAN §7.
Instructions: implement the signatures, precedence and terminal/truncated table in PLAN
  §4.2-4.4 exactly; invalid actions raise InvalidActionError and are never turned into
  KEEP by apply_action; the gate raises for invalid proposals and falls back to KEEP only
  for valid-but-not-permitted ones; fail closed on misconfigured constraints. Write
  exhaustive property tests over all states (small configs make this cheap). Address R-1
  and R-2 in MDP_DESIGN.md as described. Keep code simple and readable. Record any
  deviation in IMPLEMENTATION.md. Run .venv/Scripts/python.exe -m pytest.
```

## 11. Reviewer handoff prompt

```
Task ID: DEV-003 (review).
Input files: workflow/tasks/DEV-003/TASK.md, PLAN.md, IMPLEMENTATION.md;
  backend/core/transitions.py, backend/rl/episode.py, backend/safety/**; the new and
  changed tests; changed docs; workflow/tasks/RES-002/REVIEW.md (R-1, R-2).
Approved decisions: milestone authorisation 2026-12-04; D-016..D-019 only.
Expected outputs: workflow/tasks/DEV-003/REVIEW.md (Cycle 1) with verdict APPROVED /
  CHANGES_REQUIRED / BLOCKED; independent tests in tests/review/test_dev003_*.py.
Scope restrictions: do not edit production code, developer tests or docs; at most 2
  correction cycles.
Acceptance criteria: AC-1..AC-11 in PLAN §7.
Instructions: write an independent reference implementation of f and |valid(s)| and
  compare exhaustively; run a fixed-seed random walk through the gate and assert bounds
  and permitted ranges are never violated; check the 8-row episode table and the 326 total;
  try to break the gate (constraint omitting KEEP, returning a list, returning invalid
  actions, duplicate names, proposing an int); verify backend.safety imports only
  backend.core; confirm R-1 and R-2 are documented and labelled [PROP]; confirm no
  clinical values; diff docs/DECISIONS.md (only new Proposed rows); check git status;
  run .venv/Scripts/python.exe -m pytest.
```
