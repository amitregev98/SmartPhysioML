# DEV-002: Implementation Report

Author: Developer

## Cycle 1: 2026-12-04

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `backend/core/difficulty.py` | New | `Dimension`, `DIMENSIONS`, `HARDER_DIRECTION`, `DifficultyState`, `ExerciseSettings`, `DifficultyConfig`, `simulation_example_config()` (PLAN 4.2) |
| `backend/core/actions.py` | New | `Action` (plain Enum), `ensure_action`, `action_effect`, `difficulty_direction` (PLAN 4.3) |
| `backend/rl/spaces.py` | New | `NUMBER_OF_ACTIONS`, `action_index`, `action_at`, `StateSpace` (PLAN 4.4) |
| `backend/core/__init__.py`, `backend/rl/__init__.py` | Docstring only | List modules; no re-exports (these docstrings also name the DEV-003 modules, written in the same call) |
| `tests/test_difficulty.py`, `tests/test_actions.py`, `tests/test_spaces.py` | New | Unit tests (PLAN 8) |
| `tests/test_package_boundaries.py` | New | AST import-boundary test with a table `FORBIDDEN_IMPORTS` (package to forbidden prefixes) |
| `docs/MDP_DESIGN.md` | Implementation notes in 3, 4, 5 | Module paths and index formula; labels kept |
| `docs/DECISIONS.md` | New Proposed D-028 (table row and rationale) | Module placement; no existing status changed |
| `docs/ROADMAP.md` | DEV-002 status | "Implemented, awaiting review" |

Public API (as in the plan, unchanged signatures):
- `backend.core.difficulty`: `Dimension`, `DIMENSIONS`, `HARDER_DIRECTION`, `DifficultyState` (`level`, `with_level`, `as_tuple`), `ExerciseSettings`, `DifficultyConfig` (`level_counts`, `level_count`, `physical_value`, `is_valid_state`, `validate_state`, `settings_for`), `simulation_example_config()`.
- `backend.core.actions`: `Action`, `ensure_action`, `action_effect`, `difficulty_direction`.
- `backend.rl.spaces`: `NUMBER_OF_ACTIONS`, `action_index`, `action_at`, `StateSpace` (`config`, `shape`, `size`, `__len__`, `__iter__`, `states`, `index_of`, `state_at`).

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 | `DifficultyState` | `test_difficulty.py` (fields, immutability, hash/equality, non-int and negative levels, `with_level`) | Met |
| AC-2 | `DifficultyConfig`, `validate_state`, `settings_for` | `test_difficulty.py` (empty, unsorted, duplicate, zero, negative, NaN, inf, bool, float repetitions, text, bare number; `n_d - 1` valid and `n_d` invalid per dimension; corners and middle state) | Met |
| AC-3 | `simulation_example_config` | `test_example_config_values_and_label`; grep shows the value sequences only in this factory | Met |
| AC-4 | `Action`, `ensure_action`, `action_effect`, `difficulty_direction` | `test_actions.py` | Met |
| AC-5 | `StateSpace` | `test_spaces.py` (configs (1,1,1), (2,3,1), (1,4,2), (5,3,4); example indices 0, 4, 12, 59; error types) | Met |
| AC-6 | `action_index`, `action_at` | `test_spaces.py` | Met |
| AC-7 | No Model B code. The word "clock" appears in `difficulty.py` only in a disclaimer ("NOT a clock position"); no identifier or description calls the angle flexion, abduction or a clock hour | grep of `backend/` | Met (see note) |
| AC-8 | `tests/test_package_boundaries.py` | itself | Met |
| AC-9 | Type hints and docstrings on all public items; stdlib only | review by reading | Met |
| AC-10 | Docs as listed | diff | Met |
| AC-11 | Full suite | below | Met |

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q tests/test_difficulty.py tests/test_actions.py tests/test_spaces.py`
```
98 passed in 0.08s
```
Full suite at the end of DEV-002, before DEV-003 files existed: `542 passed in 11.87s` (441 existing + 101 new, including 3 boundary tests).
Final full suite after both tasks (`.venv/Scripts/python.exe -m pytest -q`):
```
615 passed in 12.17s
```

### Significant decisions
- D-028 (Proposed): module placement. No existing decision status changed.

### Deviations from the plan / unresolved issues
- None for the signatures. Small additions: the private helper `_is_plain_int` is repeated in `spaces.py` instead of imported from `difficulty.py`, to avoid exporting a private name. `test_package_boundaries.py` also contains a test of the relative-import resolver.
- The wording of AC-7 ("no docstring calls the angle a clock hour") is read as forbidding use as a name; the docstring that states the angle is NOT a clock position is the intended disclaimer (Q-11).
- Later in the same call, DEV-003 extended the boundary table with a `safety` row.

### Reviewer prompt
```
Task ID: DEV-002
Cycle: 1
What changed: new backend/core/difficulty.py, backend/core/actions.py, backend/rl/spaces.py; tests test_difficulty/test_actions/test_spaces/test_package_boundaries; MDP_DESIGN notes, DECISIONS D-028 (Proposed), ROADMAP status.
Files to inspect: those above and workflow/tasks/DEV-002/PLAN.md section 4 and 7.
Acceptance criteria to verify: AC-1..AC-11 in PLAN section 7.
Risky areas / edge cases: bool and float levels or repetitions; config with n_d = 1; index formula (a * n_zone + z) * n_reps + r and its inverse, check by hand for four states; Action must not equal an int; relative-import resolution in the boundary test; SIM numbers only in simulation_example_config(); the word "clock" only in disclaimers.
How to run tests: .venv/Scripts/python.exe -m pytest -q  (615 pass after both tasks; DEV-002 files alone: 98 + boundary tests)
Earlier findings addressed (if cycle > 1): n/a
```
