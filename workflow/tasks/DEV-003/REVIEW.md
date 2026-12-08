# DEV-003: Review

Author: Reviewer

## Cycle 1: 2026-12-04

### Scope reviewed
- Files: `backend/core/transitions.py`, `backend/rl/episode.py`, `backend/safety/{__init__,constraints,gate}.py`, `tests/test_{transitions,episode,safety,package_boundaries,smoke}.py`, MDP_DESIGN §6/§8/§12 and Q-16, DECISIONS D-029..D-031, ADVISOR_QUESTIONS A-5, ROADMAP.
- `git status` / `git diff`: only planned files; `tests/test_smoke.py` diff is the single added list entry `"backend.safety"` (nothing weakened). No dependency change. `docs/DECISIONS.md`: D-028..D-031 are Proposed, no existing status altered. D-016..D-019 are the only Approved decisions I relied on.
- Math by hand: valid-action count per state = 1 + sum over dimensions of [l < n-1] + [l > 0]. Total = |S| + 2·|S|·sum((n_d-1)/n_d) = 60 + 96 + 80 + 90 = 326 for (5,3,4). Corner = 4, interior = 7.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | My exhaustive comparison against an independent reference model over shapes (5,3,4), (1,3,2), (1,1,1), (2,1,6), (3,3,3): result state, L1 = 1 for non-KEEP, KEEP identity, reversibility (`test_transition_matches_reference_exhaustively`). |
| AC-2 | PASS | Same test: every invalid action raises `InvalidActionError`; `is_valid_action` agrees with `valid_actions`. `apply_action` never converts to KEEP (`transitions.py` 52-58). |
| AC-3 | PASS | Closed-form count asserted for every state, total 326 asserted; order follows `Action` (KEEP first). |
| AC-4 | PASS | `ensure_action` and `validate_state` run first; bad state raises `ValueError`/`TypeError`, not `InvalidActionError`. Gate rejects int/str/None proposals with `TypeError` (my `test_gate_rejects_bad_proposals_and_duplicate_names`). |
| AC-5 | PASS | `make_transition` precedence safety, quit, completed, continue; all 8 flag/final combinations match the table in MDP_DESIGN §8 and the plan (`test_episode_table_independent`); `is_terminal` and `is_truncated` never both true; invalid set numbers and invalid action raise. |
| AC-6 | PASS | With no constraints the gate permits exactly `valid_actions`. 3000-step seeded random walk with a range constraint: KEEP in permitted, permitted ⊆ valid, executed in permitted, `overridden` consistent. Override records KEEP and the rejecting names in order (`test_multiple_constraints_record_every_rejecting_name`). Invalid proposal raises. Fail-closed on 7 misbehaving constraints: empty set, no KEEP, list, set, None, int member, str member. A constraint permitting everything cannot widen the valid set. |
| AC-7 | PASS | Random walk never leaves [low, high] starting inside it; dev tests cover edges, one level inside, recovery from outside, invalid bounds (`ValueError` in `__init__`). |
| AC-8 | PASS with note | `backend/safety` imports only `backend.core` and its own modules; `backend/core` imports nothing from rl/safety/simulation (my independent AST check, `test_core_and_safety_import_only_allowed_modules`); no `importlib` or `__import__` anywhere in `backend/` (`test_no_dynamic_imports_in_backend`). Smoke list includes `backend.safety`. The developer boundary test has the gap described in R-1 (core row lacks CV/web/DB), not a violation. |
| AC-9 | PASS | Grep of `backend/`: SIM numbers only in `simulation_example_config()`. No clinical value; `LevelRangeConstraint` and the package docstring say SIMULATION-ONLY. No reward, Q-Learning, Dyna-Q or simulator code. |
| AC-10 | PASS | MDP_DESIGN §8 has the R-2 table labelled [PROP], Q-16 is in the open-question list, A-5 extended, D-029..D-031 Proposed, ROADMAP updated. |
| AC-11 | PASS | Full suite below. |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `tests/review/test_dev003_independent.py::test_transition_matches_reference_exhaustively` (5 shapes) | Reference implementation of f and count, reversibility, 326 | pass |
| `::test_gate_random_walk_never_violates_bounds_or_permitted_set` | Seeded random walk through the gate | pass |
| `::test_gate_fails_closed_on_misbehaving_constraint` (7 cases) | Adversarial constraints | pass |
| `::test_constraint_permitting_out_of_bound_actions_cannot_widen_valid_set` | Gate intersects with validity | pass |
| `::test_gate_rejects_bad_proposals_and_duplicate_names` | Proposal types, duplicate names, foreign state | pass |
| `::test_multiple_constraints_record_every_rejecting_name` | Reasons recorded | pass |
| `::test_episode_table_independent` (8 combos) | Precedence and terminal/truncated table | pass |
| `::test_make_transition_rejects_invalid_action_and_bad_set_numbers` | Invalid input | pass |
| `::test_core_and_safety_import_only_allowed_modules`, `::test_no_dynamic_imports_in_backend` | Independent boundary check, incl. CV/web/DB/numpy in core and safety | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
656 passed in 12.80s
```
(615 developer-reported plus 41 reviewer tests for both tasks. No warnings.)

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `tests/test_package_boundaries.py` (`core` row) | The core row does not forbid CV/web/DB libraries, which CLAUDE.md §4 requires of `backend.core`. No violation today (covered by my independent test). Suggest adding `*CV_WEB_DB`. | open (non-blocking) |
| R-2 | minor | `backend/safety/constraints.py` | `LevelRangeConstraint` validates `lowest`/`highest` against the config only when queried, so a mis-sized range fails late. Fails closed by raising, so acceptable. Optional: validate in the gate constructor. | open (non-blocking) |
| R-3 | minor | `SafetyContext.completed_sets` | Currently unused by any rule (interface placeholder per the plan). Noted so it is not mistaken for implemented behaviour. | open (non-blocking) |

### Verdict
`APPROVED`

Open items remain advisor questions (Q-16 / A-5: safety stop truncated vs terminal), documented as Proposed and not blocking.
