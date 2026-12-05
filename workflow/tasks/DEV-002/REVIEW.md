# DEV-002: Review

Author: Reviewer

## Cycle 1: 2026-12-04

### Scope reviewed
- Files: `backend/core/{difficulty,actions}.py`, `backend/rl/spaces.py`, package docstrings, `tests/test_{difficulty,actions,spaces,package_boundaries}.py`, DECISIONS D-028, MDP_DESIGN notes, ROADMAP.
- `git status` / `git diff`: only planned files are new or changed for this task. Other modified files (CLAUDE.md, .claude/**, workflow/*, RES-002 docs) are the Orchestrator's or already reviewed. `requirements.txt` and `pyproject.toml` are unchanged (no new dependency).
- Hand check of the index formula `(a*n_z + z)*n_r + r` for the SIM shape (5,3,4): (0,0,0)=0, (0,1,0)=4, (1,0,0)=12, (4,2,3)=59, (2,1,2)=(2*3+1)*4+2=30. Inverse of 30: r=30 mod 4=2, z=(7) mod 3=1, a=30 div 12=2. All correct and equal to the code and docs.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | Frozen dataclass, fields as specified, bool/float/str/None raise `TypeError`, negative `ValueError` (`difficulty.py` `__post_init__`; my `test_state_boundaries_against_sim_config`; dev `test_difficulty.py`). |
| AC-2 | PASS | `DifficultyConfig.__post_init__` rejects empty, non-increasing, duplicate, zero, NaN, inf, bool, float repetitions (my `test_config_rejects_bad_values`, 10 cases); `validate_state` rejects level >= n. |
| AC-3 | PASS | `simulation_example_config()` has exactly (30..150), (5,10,15), (3,5,7,10), `level_counts == (5,3,4)`, docstring says SIMULATION-ONLY and TBD. Grep of `backend/` finds the sequences only at `difficulty.py:234-236`. |
| AC-4 | PASS | Plain `Enum`, 7 members with values 0..6; `Action.KEEP != 0` and `action_index(1)` raise (my `test_enum_is_not_an_int_and_indices_round_trip`); direction table verified (`test_difficulty_direction_table`). |
| AC-5 | PASS | Bijection and round trip for 12 random seeded shapes (1..6 per dimension) plus (1,1,1) and (5,3,4), against an independently written formula (`test_index_is_bijection_for_random_shapes_and_matches_row_major`). Dev tests cover (2,3,1), (1,4,2), enumeration order, errors. |
| AC-6 | PASS | `action_at`/`action_index` inverse over 0..6; bool, -1 and 7 rejected. |
| AC-7 | PASS | No Model B code. Grep for flexion/abduction/clock in `backend/`: "Clock Exercise" (project name) and "NOT a clock position" disclaimer only. |
| AC-8 | PASS with note | Test parses AST, resolves relative imports, has its own helper test. Gap found: the `core` row does not forbid CV/web/DB libraries (see R-1); the plan's AC only required rl/simulation/safety, so not a failure. My independent test covers it. |
| AC-9 | PASS | Type hints and docstrings present on public items; stdlib only. Code is small and explicit. |
| AC-10 | PASS | `git diff docs/DECISIONS.md`: D-028 added as Proposed; no existing status changed. MDP_DESIGN and ROADMAP updated. |
| AC-11 | PASS | Full suite below. |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `tests/review/test_dev002_independent.py::test_index_is_bijection_for_random_shapes_and_matches_row_major` | Seeded bijection and formula check | pass |
| `::test_enum_is_not_an_int_and_indices_round_trip` | Enum not an int, index inverse, bad inputs | pass |
| `::test_difficulty_direction_table` | Harder/easier table | pass |
| `::test_config_rejects_bad_values` | Config boundary and invalid input (10 cases) | pass |
| `::test_state_boundaries_against_sim_config` | State bounds and type errors | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
656 passed in 12.80s
```
(615 developer-reported plus 41 reviewer tests for both tasks. No warnings. No existing test was modified by the reviewer.)

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `tests/test_package_boundaries.py` (`FORBIDDEN_IMPORTS["core"]`) | CLAUDE.md §4 says `backend.core` must not depend on CV, API or storage, but the core row forbids only rl/simulation/safety. Nothing violates it today. The check also cannot see `importlib`/`__import__`. Suggest adding `*CV_WEB_DB` to the core row. | open (non-blocking) |
| R-2 | minor | `backend/rl/spaces.py` | `_is_plain_int` is duplicated (also in `difficulty.py`, `episode.py` has an inline copy). Acceptable for readability; noted only. | open (non-blocking) |

### Verdict
`APPROVED`

R-1 and R-2 are non-blocking suggestions for a later task.
