# DEV-002: Plan

Author: Planner · Revision: 1 · Date: 2026-12-04

State and action space for Model A. This plan covers the domain types, the
simulation-only difficulty configuration, the seven actions and stable indexing.
State-dependent action validity and the transition function belong to DEV-003.

Labels (same legend as RES-002): **[REQ]** specification, **[EVID]** Tsiakas 2015,
**[PROP]** engineering proposal (not approved), **[SIM]** simulation-only
assumption (not clinically approved), **[APPROVAL]** needs academic or clinical
approval (`TBD, requires validation`). "Spec" = `references/extracted/final_project_official.txt`
(official numbering, see RES-002 PLAN citation conventions).

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-002/TASK.md` | Yes | Scope, restrictions (max 2 correction cycles). |
| `workflow/tasks/RES-002/PLAN.md` §4.1, §4.2 and `REVIEW.md` | Yes | Guidance; RES-002 approved. |
| `docs/MDP_DESIGN.md` §3-§5, `docs/DECISIONS.md` (D-020..D-027 Proposed), `docs/ADVISOR_QUESTIONS.md` | Yes | Working basis. |
| `references/extracted/final_project_official.txt` §4.3.1, §4.3.5, §4.4.1, §4.4.2, §4.4.4 | Yes | Lines 83, 95, 103-114, 126-139. |
| `CLAUDE.md` §3-§6, `pyproject.toml`, `requirements.txt` | Yes | numpy + pytest only; warnings are errors. |
| `backend/**`, `tests/test_smoke.py` | Yes | Only package stubs; the smoke test forbids CV/web/DB imports in `backend.rl`. |

## 2. Requirements

| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | State = (target_angle, target_zone_size, repetitions_level) | Spec §4.4.1, EQ8 | [REQ]; D-007 Preliminary |
| R-2 | Each action changes one dimension by one level (increase, decrease) or keeps | Spec §4.4.2, §4.4.4, Fig. 3 | [REQ]; D-009 Preliminary |
| R-3 | Harder = larger angle, smaller zone, more repetitions | Spec §4.4.4 (l.137-138) | [REQ]; monotonicity [APPROVAL] |
| R-4 | 7 actions with one KEEP; names refer to the physical quantity | D-024 | [PROP] |
| R-5 | Code names `target_angle_level`, `target_zone_level`, `repetitions_level`; levels are indices, physical values live in configuration | Milestone brief; RES-002 PLAN §4.2 | [PROP] |
| R-6 | Example configuration: angles 30/60/90/120/150 deg, tolerances 5/10/15 deg, repetitions 3/5/7/10 | Milestone brief; D-027 | [SIM] |
| R-7 | Clock-face angles and anatomical shoulder angles are not interchangeable; no anatomical naming | Milestone brief; MDP_DESIGN §3; Q-11 | [APPROVAL] (open) |
| R-8 | Model B not implemented; at most documented as experimental | Milestone brief; D-008 | [PROP] |
| R-9 | Immutable states, validation, enumeration, stable indexing, action validation, type hints, determinism | DEV-002 TASK.md | Task scope |
| R-10 | `backend.core` must not depend on RL; `backend.rl` must not import CV/web/DB | CLAUDE.md §4; `tests/test_smoke.py` | Project rule |

## 3. Current state of the code

`backend/core`, `backend/rl` and `backend/simulation` contain only `__init__.py`
docstrings. The suite has 441 tests (infrastructure only). Nothing depends on the
new modules yet; DEV-003 and DEV-004 will build on them.

## 4. Design and implementation steps

### 4.1 Placement (engineering proposal, record as a new Proposed decision)

| Module | Contents | Why here |
|--------|----------|----------|
| `backend/core/difficulty.py` | `Dimension`, `DifficultyConfig`, `DifficultyState`, `ExerciseSettings`, `HARDER_DIRECTION`, `simulation_example_config()` | Domain types. The RL agent, the simulator (DEV-004) and the safety layer (DEV-003) all need them; `backend.simulation` and the safety layer must not depend on `backend.rl`. |
| `backend/core/actions.py` | `Action`, `action_effect()`, `difficulty_direction()`, `ensure_action()` | Actions are difficulty adjustments (Spec §4.3.5, "Difficulty Adaptation Module"), needed by the safety layer, which must not import RL code. |
| `backend/rl/spaces.py` | `StateSpace`, `NUMBER_OF_ACTIONS`, `action_index()`, `action_at()` | Integer indexing exists for the Q-table: an RL concern. |

Rejected alternative: everything in `backend.rl`. Then the safety layer and the
simulator would have to import `backend.rl`, which breaks "safety independent of the
agent" (D-010, D-026) and the simulator boundary.

### 4.2 `backend/core/difficulty.py`

Module docstring: Model A difficulty types; all physical values come from a
`DifficultyConfig`; the example configuration is SIMULATION-ONLY; target angles are
abstract demanded angles, **not** clock positions and **not** anatomical shoulder
angles (Q-11); Model B (Model A + proxy) is experimental and not implemented (D-008).

```python
class Dimension(Enum):
    TARGET_ANGLE = "target_angle_level"
    TARGET_ZONE = "target_zone_level"
    REPETITIONS = "repetitions_level"

DIMENSIONS: tuple[Dimension, ...]  # (TARGET_ANGLE, TARGET_ZONE, REPETITIONS): the row-major index order

HARDER_DIRECTION: Mapping[Dimension, int]  # read-only (types.MappingProxyType)
# {TARGET_ANGLE: +1, TARGET_ZONE: -1, REPETITIONS: +1}  [REQ Spec §4.4.4]; monotonicity [APPROVAL]

@dataclass(frozen=True, order=True)
class DifficultyState:
    target_angle_level: int
    target_zone_level: int
    repetitions_level: int
    def level(self, dimension: Dimension) -> int: ...
    def with_level(self, dimension: Dimension, level: int) -> "DifficultyState": ...
    def as_tuple(self) -> tuple[int, int, int]: ...

@dataclass(frozen=True)
class ExerciseSettings:
    target_angle_deg: float
    target_zone_tolerance_deg: float
    required_repetitions: int

@dataclass(frozen=True)
class DifficultyConfig:
    target_angles_deg: tuple[float, ...]
    target_zone_tolerances_deg: tuple[float, ...]
    repetition_counts: tuple[int, ...]
    @property
    def level_counts(self) -> tuple[int, int, int]: ...      # (n_angle, n_zone, n_reps)
    def level_count(self, dimension: Dimension) -> int: ...
    def physical_value(self, dimension: Dimension, level: int) -> float | int: ...
    def is_valid_state(self, state: DifficultyState) -> bool: ...
    def validate_state(self, state: DifficultyState) -> None: ...   # raises
    def settings_for(self, state: DifficultyState) -> ExerciseSettings: ...

def simulation_example_config() -> DifficultyConfig: ...
```

Validation rules:
- `DifficultyState.__post_init__`: every field is an `int` and not a `bool`
  (`TypeError`), and `>= 0` (`ValueError`). Upper bounds depend on the
  configuration, so they are checked by `DifficultyConfig.validate_state`
  (`ValueError` naming the dimension, the level and the allowed range;
  `TypeError` if the argument is not a `DifficultyState`).
- `ExerciseSettings.__post_init__`: angle and tolerance are real, finite and `> 0`
  (store as `float`); repetitions an `int`, not `bool`, `>= 1`.
- `DifficultyConfig.__post_init__`: each sequence is non-empty and strictly
  increasing (level index ordered by ascending physical value [PROP], MDP_DESIGN §4);
  angles and tolerances real, finite, `> 0`, stored as `tuple[float, ...]`;
  repetitions `int` (not `bool`), `>= 1`, stored as `tuple[int, ...]`. Accept any
  sequence and convert to a tuple with `object.__setattr__`; reject `str` and bare
  numbers (`TypeError`).
- `with_level` returns a new state (via `dataclasses.replace`) and runs the same
  validation. A state is never mutated.

`simulation_example_config()` returns `(30, 60, 90, 120, 150)`, `(5, 10, 15)`,
`(3, 5, 7, 10)`. Its docstring says: "SIMULATION-ONLY example (D-027). Not clinically
validated; clinical values are TBD, requires validation." No module-level constant
holds these numbers; they appear only in this factory.

### 4.3 `backend/core/actions.py`

```python
class Action(Enum):              # value = stable action index; order is fixed
    KEEP = 0
    INCREASE_ANGLE = 1
    DECREASE_ANGLE = 2
    INCREASE_ZONE = 3
    DECREASE_ZONE = 4
    INCREASE_REPS = 5
    DECREASE_REPS = 6

def ensure_action(value: object) -> Action: ...                 # TypeError unless an Action member
def action_effect(action: Action) -> tuple[Dimension, int] | None: ...  # None for KEEP, else (dimension, +1 or -1)
def difficulty_direction(action: Action) -> int: ...            # 0 for KEEP, else delta * HARDER_DIRECTION[dimension]
```

- Use a plain `Enum`, not `IntEnum`: an `int` must not pass as an action
  (`ensure_action(1)` raises `TypeError`; so does `ensure_action("KEEP")`).
- `INCREASE_ZONE` = larger zone = **easier** (`difficulty_direction == -1`). The
  docstring must state this naming hazard (D-024).
- The effect table is a read-only mapping covering all 7 members.

### 4.4 `backend/rl/spaces.py`

```python
NUMBER_OF_ACTIONS: int  # == len(Action) == 7

def action_index(action: Action) -> int: ...   # ensure_action, then action.value
def action_at(index: int) -> Action: ...       # TypeError for non-int/bool, IndexError outside 0..6

class StateSpace:
    def __init__(self, config: DifficultyConfig) -> None: ...
    @property
    def config(self) -> DifficultyConfig: ...
    @property
    def shape(self) -> tuple[int, int, int]: ...
    @property
    def size(self) -> int: ...
    def __len__(self) -> int: ...
    def __iter__(self) -> Iterator[DifficultyState]: ...   # index order
    def states(self) -> tuple[DifficultyState, ...]: ...   # index order, cached tuple
    def index_of(self, state: DifficultyState) -> int: ... # ValueError if outside config
    def state_at(self, index: int) -> DifficultyState: ...  # TypeError / IndexError
```

`StateSpace` holds no mutable state after construction (store the config and the
precomputed tuple of states).

### Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `backend/core/difficulty.py` | New (§4.2) | developer |
| `backend/core/actions.py` | New (§4.3) | developer |
| `backend/rl/spaces.py` | New (§4.4) | developer |
| `backend/core/__init__.py`, `backend/rl/__init__.py` | Update docstring only (list the modules); do not re-export with side effects | developer |
| `tests/test_difficulty.py`, `tests/test_actions.py`, `tests/test_spaces.py` | New (§8) | developer |
| `tests/test_package_boundaries.py` | New: AST import-boundary test (§8) | developer |
| `docs/MDP_DESIGN.md` | §3-§5: add "Implementation (DEV-002)" notes with module paths and the index formula; keep all labels | developer |
| `docs/DECISIONS.md` | Append one **Proposed** entry (next free ID, expected D-028): module placement of §4.1, with rationale. Change no existing status | developer |
| `docs/ROADMAP.md` | DEV-002 status | developer |
| `workflow/tasks/DEV-002/IMPLEMENTATION.md` | Cycle 1 | developer |

### Expected mathematical behaviour

- Levels: `L_d = {0, ..., n_d - 1}`, `n_d >= 1`, for d in (angle, zone, reps).
- State `s = (a, z, r)`; `|S| = n_a * n_z * n_r`. SIM config: `n = (5, 3, 4)`, `|S| = 60` [SIM].
- Index (row-major, stable): `index(a, z, r) = (a * n_z + z) * n_r + r`.
  Inverse: `r = i mod n_r`; `z = (i div n_r) mod n_z`; `a = i div (n_z * n_r)`.
- Invariants: `index` is a bijection `S -> {0, ..., |S|-1}`; `state_at(index_of(s)) == s`;
  enumeration order equals lexicographic order of `(a, z, r)` (= `sorted(states)`
  with `order=True`); for SIM config, `index_of((0,0,0)) == 0`,
  `index_of((4,2,3)) == 59`, `index_of((1,0,0)) == 12`, `index_of((0,1,0)) == 4`.
- Actions: `|A| = 7`; `action_at(action_index(a)) == a`; indices are 0..6 in the
  order of §4.3.
- `difficulty_direction`: INCREASE_ANGLE +1, DECREASE_ANGLE -1, INCREASE_ZONE -1,
  DECREASE_ZONE +1, INCREASE_REPS +1, DECREASE_REPS -1, KEEP 0.
- Edge cases: `n_d = 1` is allowed (dimension fixed; `|S|` still correct);
  `(1, 1, 1)` config gives one state with index 0.
- Determinism: no randomness anywhere in DEV-002.

### Simulation-only assumptions

| ID | Assumption | Label |
|----|-----------|-------|
| SIM-1 | Example values 30/60/90/120/150 deg, 5/10/15 deg, 3/5/7/10 reps | [SIM] (D-027) |
| SIM-2 | Zone size is an angular tolerance in degrees (spec unit undefined, Q-12) | [SIM] |
| SIM-3 | Target angle is an abstract demanded angle in degrees; not a clock position, not an anatomical angle (Q-11) | [SIM] |
| SIM-4 | Repetitions are per set (Q-13 open) | [SIM] |

## 5. Risks and dependencies

- Naming hazard (INCREASE_ZONE is easier). Mitigated by `difficulty_direction` and tests.
- `IntEnum` or bare ints would let invalid values pass as actions; the plan forbids it.
- Float values in the config: only used as data; no float equality in indexing.
- DEV-003 and DEV-004 depend on these exact names and signatures; changes need a
  revision of their plans.

## 6. Decisions required (human approval)

None blocks this task. The module placement (§4.1) is a routine, reversible
engineering decision under the milestone delegation; it is recorded as **Proposed**.
Open academic/clinical items (Q-1, Q-11, Q-12, Q-13, Model B) stay open and are
handled by the [SIM] labels above.

## 7. Acceptance criteria

- AC-1: `DifficultyState` is a frozen dataclass with exactly the fields
  `target_angle_level`, `target_zone_level`, `repetitions_level`; assignment raises
  `dataclasses.FrozenInstanceError`; non-int/bool levels raise `TypeError`, negative
  levels `ValueError`; states are hashable and equal by value.
- AC-2: `DifficultyConfig` validates (non-empty, strictly increasing, positive, finite,
  int repetitions, no bool) and raises on violation; `validate_state` rejects levels
  `>= n_d` with `ValueError`; `settings_for` maps levels to the configured physical
  values.
- AC-3: `simulation_example_config()` returns exactly the SIM values, has
  `level_counts == (5, 3, 4)`, and its docstring labels it SIMULATION-ONLY and not
  clinically validated. No other module under `backend/` defines these value
  sequences (tests and the DEV-004 demo excluded).
- AC-4: `Action` has exactly the 7 members, in the order and with the values of
  §4.3; `ensure_action` rejects ints, strings and `None` with `TypeError`;
  `action_effect` and `difficulty_direction` match §4.4 "Expected mathematical
  behaviour" for all 7 actions.
- AC-5: `StateSpace` index is a bijection for the SIM config and for at least the
  configs `(1,1,1)`, `(2,3,1)` and `(1,4,2)` level counts; `state_at`/`index_of` are
  inverse; enumeration is in index order and lexicographic; the four example indices
  in §4.4 hold; out-of-range indices raise `IndexError`, foreign states `ValueError`.
- AC-6: `action_index`/`action_at` are inverse over 0..6; invalid inputs raise as
  specified.
- AC-7: No Model B code exists; the Model B note appears only as documentation.
  No identifier or docstring calls the angle "flexion", "abduction" or a clock hour.
- AC-8: `tests/test_package_boundaries.py` statically checks (AST) that no module in
  `backend/core` imports `backend.rl`, `backend.simulation` or any future
  `backend.safety`, and that no module in `backend/rl` imports `backend.simulation`,
  `mediapipe`, `cv2`, `fastapi`, `starlette` or `sqlalchemy`.
- AC-9: Type hints on all public functions; docstrings on public modules, classes
  and functions; only stdlib (+ numpy if needed; not expected here).
- AC-10: Docs updated as listed (MDP_DESIGN implementation notes, one new Proposed
  decision, ROADMAP); no existing decision status changed.
- AC-11: The full suite passes with `.venv/Scripts/python.exe -m pytest`, warnings
  as errors; the result is recorded in IMPLEMENTATION.md.

## 8. Test strategy

Developer tests (property and boundary, no padding):
- `tests/test_difficulty.py`: immutability; type/negative validation (parametrised
  over the three fields, including `True` and `1.0`); config validation (empty,
  unsorted, duplicate, zero, negative, NaN, inf, bool, float repetition, `str`);
  `validate_state` at `n_d - 1` (valid) and `n_d` (invalid) per dimension;
  `settings_for` for the corners and one middle state; `with_level` returns a new
  validated state; `HARDER_DIRECTION` is read-only and matches R-3.
- `tests/test_actions.py`: membership/order/values; `ensure_action` rejections;
  effect table covers all members, each non-KEEP has delta in {+1, -1} and the
  six non-KEEP actions cover each (dimension, delta) pair exactly once;
  `difficulty_direction` table.
- `tests/test_spaces.py`: bijection and round-trip over all states for the configs in
  AC-5; enumeration order; example indices; error cases; `len(StateSpace) == size`;
  two `StateSpace` objects from equal configs enumerate identically (determinism).
- `tests/test_package_boundaries.py`: walk `backend/<package>/**/*.py`, parse with
  `ast`, collect `Import` names and `ImportFrom` modules (resolve relative imports
  against the package path), assert the forbidden prefixes of AC-8. Write it so
  DEV-003 and DEV-004 can add rows to a table of (package, forbidden prefixes).

Independent reviewer tests (`tests/review/test_dev002_*.py`): own bijection check
with a randomly chosen config (fixed seed) of level counts 1..6; own check that
`IntEnum`-style comparisons fail (`Action.KEEP != 0`); config boundary cases.

Parallel test design: not needed.

## 9. Deferred (out of scope)

- State-dependent valid actions, `apply_action`, episodes, safety layer (DEV-003).
- Simulator and demo (DEV-004).
- Model B state, reward, Q-Learning, Dyna-Q.
- Any clinical value or mapping from levels to clock positions.

## 10. Developer handoff prompt

```
Task ID: DEV-002 (State and Action Space, Model A).
Input files: workflow/tasks/DEV-002/TASK.md and PLAN.md (this plan, esp. §4 and §7);
  workflow/tasks/RES-002/PLAN.md §4.1-4.2; docs/MDP_DESIGN.md §3-§5;
  docs/DECISIONS.md D-020..D-027; CLAUDE.md §3-§6; tests/test_smoke.py; pyproject.toml.
Approved decisions: milestone authorisation 2026-12-04 (routine reversible engineering
  decisions pre-approved); D-016..D-019 (infrastructure). D-001..D-015 are the
  Preliminary baseline; D-020..D-027 are a Proposed working basis for simulation only.
Expected outputs: backend/core/difficulty.py, backend/core/actions.py,
  backend/rl/spaces.py; package docstring updates; tests/test_difficulty.py,
  tests/test_actions.py, tests/test_spaces.py, tests/test_package_boundaries.py;
  docs updates (MDP_DESIGN implementation notes, one new Proposed decision for the
  module placement, ROADMAP status); workflow/tasks/DEV-002/IMPLEMENTATION.md (Cycle 1).
Scope restrictions: no valid_actions/apply_action (DEV-003), no simulator (DEV-004),
  no Model B code, no reward/Q-Learning/Dyna-Q; stdlib only (numpy allowed but not
  needed); no new dependencies; do not change existing decision statuses; no commits.
  The example values 30/60/90/120/150, 5/10/15 and 3/5/7/10 appear only in
  simulation_example_config() and are labelled SIMULATION-ONLY. Never name the angle
  as an anatomical movement or a clock position.
Acceptance criteria: AC-1..AC-11 in PLAN §7.
Instructions: follow the signatures in PLAN §4.2-4.4 exactly (DEV-003/004 depend on
  them); use a plain Enum for Action; frozen dataclasses; explicit TypeError/ValueError/
  IndexError as specified. Keep modules small and readable for a final-year student.
  If something in the plan is wrong or impossible, deviate minimally and record why in
  IMPLEMENTATION.md. Run .venv/Scripts/python.exe -m pytest and report the result.
```

## 11. Reviewer handoff prompt

```
Task ID: DEV-002 (review).
Input files: workflow/tasks/DEV-002/TASK.md, PLAN.md, IMPLEMENTATION.md; the new
  modules in backend/core and backend/rl; the new tests; changed docs.
Approved decisions: milestone authorisation 2026-12-04; D-016..D-019 only.
Expected outputs: workflow/tasks/DEV-002/REVIEW.md (Cycle 1) with verdict APPROVED /
  CHANGES_REQUIRED / BLOCKED; independent tests in tests/review/test_dev002_*.py.
Scope restrictions: do not edit production code, developer tests or docs; at most 2
  correction cycles.
Acceptance criteria: AC-1..AC-11 in PLAN §7.
Instructions: verify the index formula and its inverse by hand for at least four
  states; write independent property tests (bijection for random level counts with a
  fixed seed, enum not comparable to int, config boundary cases); grep for the SIM
  numbers outside simulation_example_config() and tests; grep for anatomical or clock
  wording; check that backend.core imports nothing from backend.rl; diff
  docs/DECISIONS.md (only one new Proposed row, no status change); check git status
  shows only planned files; run .venv/Scripts/python.exe -m pytest.
```
