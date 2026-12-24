# QA-002 Suppression Inventory

Task: QA-002 (Milestone 3, Phase 1: historical type suppressions). Decision record: D-062 in `docs/DECISIONS.md` (Preliminary).
Baseline commit: `15925d3` (unchanged during the task). Checker: Pyright 1.1.414, `typeCheckingMode: basic`, unchanged `pyrightconfig.json`.

This file is long-lived evidence: it classifies every diagnostic that the 108 historical `# type: ignore[...]` comments hid, records what was done with each, and lists every suppression that remains. Paths are repository-relative.

## 1. Method

Pyright honours a `# type: ignore[code]` comment whatever the bracket content is (the bracket codes were mypy style and meaningless to it), so every one of the 108 comments was a blanket suppression. The inventory was regenerated from the unchanged baseline with a scratch copy of the tree, because Pyright rejects absolute `include` paths. The helper scripts were scratch only (not committed, decision O-5); the method is:

1. Copy `backend`, `experiments`, `tests`, `scripts`, `.claude/hooks` and `pyproject.toml` to a scratch directory (skip `__pycache__`), and write a `pyrightconfig.json` equal to the project one plus a per-mode switch.
2. Mode `ignore-off`: `"enableTypeIgnoreComments": false` (this is the QA-001 audit; `pyright: ignore` comments stay honoured). Run at `15925d3`: 117 diagnostics on 89 lines, behind 108 comment lines.
3. Mode `strip-all`: tokenize every copied `.py`, delete from each COMMENT token the `#`-separated segments that contain `type: ignore` or `pyright: ignore` (every other character and every line number is kept), and set `"enableTypeIgnoreComments": false`. Every suppressed diagnostic becomes visible, including those hidden by the new narrow comments.
4. Mode `stale`: no stripping, `"reportUnnecessaryTypeIgnoreComment": "error"`. It lists every suppression that hides nothing. Baseline: 19 stale comments; after QA-002: 0.
5. Each scratch run is: `<repo>/.venv/Scripts/python.exe -m pyright --outputjson` executed inside the scratch copy.
6. Old lines were mapped to new lines by a line diff of the code with comments removed. A row counts as `kept` only when a diagnostic with the same file, mapped line and rule exists in the strip-all audit.

Fix preference rules (PLAN 4.2): F-1 fix the declaration at its root; F-2 type the test (narrowing assert, annotated double); F-3 keep a deliberate invalid input byte for byte and convert the comment to `# pyright: ignore[<rule>]  # <tag>: <reason>`; F-4 delete stale comments; F-5 never `Any`, `cast`, `type: ignore`, or a file-level directive.

Tag vocabulary: `invalid-input`, `test-double`, `numpy-stub`, `analyzer-limit`.

## 2. Totals

| Measure | Before (15925d3) | After |
|---------|------------------|-------|
| `# type: ignore` comment lines | 108 | 0 |
| Diagnostics hidden by `type: ignore` | 117 on 89 lines | 0 |
| Stale comments (hide nothing) | 19 | 0 |
| Suppressed diagnostics (strip-all audit) | 117 (plus 2 pre-existing untagged `pyright: ignore` that were already honoured) | 77 on 64 lines |
| Suppressions in `backend/`, `experiments/`, `scripts/`, `.claude/` | 26 diagnostics | 0 |
| Suppressions in developer-owned `tests/` | 81 diagnostics | 65 on 52 lines |
| Suppressions in `tests/review/` | 10 diagnostics (plus 2 untagged pre-existing) | 12 on 12 lines |
| Pyright errors / warnings (normal run) | 0 / 0 | 0 / 0 |

Arithmetic: 117 diagnostics - 26 production fixed - 16 test diagnostics fixed by typing = 75 kept (65 developer-owned + 10 review-owned). Plus 2 pre-existing review-owned `pyright: ignore` comments that were tagged = 77.

By disposition (117 rows): fixed 42 (annotation 6, narrowing 20 in production, 16 test typed), kept 75.

By rule (117 rows): reportArgumentType 95, reportOperatorIssue 8, reportAttributeAccessIssue 4, reportReturnType 3, reportOptionalSubscript 3, reportOptionalMemberAccess 2, reportIndexIssue 1, reportGeneralTypeIssues 1.

By category (117 rows): Intentional invalid-input test 69, Missing narrowing 31, Test-double or protocol mismatch 13, Other analyzer limitation 3, Incorrect annotation 1, Genuine runtime defect 0, NumPy stub limitation 0.

By group: Q1 6, Q2 3, Q3 1, Q4 16 (production, 26); T1 65, T2 4, T3 5, T4 14, T7 3 (tests, 91).

Genuine runtime defects: none found. No diagnostic corresponds to a reachable input that raises or misbehaves; the production fixes are annotation-only or add a check that raises the same exception class as the old failure on an unreachable path.

Remaining by tag (77): invalid-input 70, test-double 4, analyzer-limit 3, numpy-stub 0.

## 3. Root-cause groups

| Group | Where | Evidence and fix |
|-------|-------|------------------|
| Q1 | `backend/rl/q_learning.py` (6) | `_is_plain_int(value: object) -> bool` did not narrow after the guard. Fix: return annotation `TypeGuard[int]`; body unchanged |
| Q2 | `backend/rl/episode.py` (3) | the validation loop lost narrowing. Fix: private `_require_int(name, value) -> int`, same `TypeError` text and the same check order |
| Q3 | `backend/training/baselines.py` (1) | `action_effect` returns `None` for KEEP, which the earlier direction check already rejects. Fix: explicit `None` check raising `TypeError` (unreachable) |
| Q4 | `experiments/run_experiments.py` (16) | result rows are `dict[str, object]`. Fix: module-private `_as_int` and `_as_float` accessors (accept int, float, bool, numpy numeric; raise `TypeError` otherwise) and a narrowing check in `replicate_values`. Characterised cell types: only `int`, `float`, `bool`, `None` occur. Experiment outputs are byte-identical to the baseline |
| T1 | many tests (65) | deliberate wrong type or value inside `pytest.raises`; statement kept byte for byte |
| T2 | `test_difficulty.py`, `test_patient_profiles.py` (4) | assignment to a frozen dataclass or read-only mapping |
| T3 | `test_rule_baseline.py`, `test_transitions.py`, `test_svg_plot.py` (5) | `Optional` result; narrowed with `assert x is not None` (None failed the same way before) |
| T4 | test doubles (14) | `Spy*` subclasses now carry the parent's explicit parameter list; `streams` helper annotated; two deliberate violations kept (`test_safety.py`, `test_reward.py`) and one in `tests/review/` |
| T7 | `test_difficulty.py` (3) | `DifficultyConfig(**values)` with a heterogeneous dict cannot be typed per field |

## 4. Per-diagnostic table (117 rows)

Columns: `#`, file, line at 15925d3, Pyright rule, original comment code, category, group, disposition, line after (`-` when the diagnostic no longer exists), tag of the remaining suppression.

| # | File | Line | Rule | Orig. code | Category | Group | Disposition | Line after | Tag |
|---|------|------|------|------------|----------|-------|-------------|------------|-----|
| 1 | backend/rl/episode.py | 86 | reportOperatorIssue | operator | Missing narrowing | Q2 | fixed: narrowing | - | - |
| 2 | backend/rl/episode.py | 88 | reportOperatorIssue | operator | Missing narrowing | Q2 | fixed: narrowing | - | - |
| 3 | backend/rl/episode.py | 88 | reportOperatorIssue | operator | Missing narrowing | Q2 | fixed: narrowing | - | - |
| 4 | backend/rl/q_learning.py | 226 | reportOperatorIssue | operator | Missing narrowing | Q1 | fixed: annotation | - | - |
| 5 | backend/rl/q_learning.py | 226 | reportOperatorIssue | operator | Missing narrowing | Q1 | fixed: annotation | - | - |
| 6 | backend/rl/q_learning.py | 228 | reportReturnType | return-value | Missing narrowing | Q1 | fixed: annotation | - | - |
| 7 | backend/rl/q_learning.py | 233 | reportOperatorIssue | operator | Missing narrowing | Q1 | fixed: annotation | - | - |
| 8 | backend/rl/q_learning.py | 233 | reportOperatorIssue | operator | Missing narrowing | Q1 | fixed: annotation | - | - |
| 9 | backend/rl/q_learning.py | 235 | reportReturnType | return-value | Missing narrowing | Q1 | fixed: annotation | - | - |
| 10 | backend/training/baselines.py | 56 | reportOptionalSubscript | index | Missing narrowing | Q3 | fixed: narrowing | - | - |
| 11 | experiments/run_experiments.py | 563 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 12 | experiments/run_experiments.py | 620 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 13 | experiments/run_experiments.py | 620 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 14 | experiments/run_experiments.py | 622 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 15 | experiments/run_experiments.py | 622 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 16 | experiments/run_experiments.py | 626 | reportOperatorIssue | operator | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 17 | experiments/run_experiments.py | 632 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 18 | experiments/run_experiments.py | 632 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 19 | experiments/run_experiments.py | 645 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 20 | experiments/run_experiments.py | 670 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 21 | experiments/run_experiments.py | 722 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 22 | experiments/run_experiments.py | 740 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 23 | experiments/run_experiments.py | 833 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 24 | experiments/run_experiments.py | 834 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 25 | experiments/run_experiments.py | 834 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 26 | experiments/run_experiments.py | 963 | reportArgumentType | arg-type | Missing narrowing | Q4 | fixed: narrowing | - | - |
| 27 | tests/review/test_dev002_independent.py | 48 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 48 | invalid-input |
| 28 | tests/review/test_dev002_independent.py | 97 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 97 | invalid-input |
| 29 | tests/review/test_dev003_independent.py | 159 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 159 | invalid-input |
| 30 | tests/review/test_dev005_independent.py | 233 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | kept: narrow pyright ignore | 233 | test-double |
| 31 | tests/review/test_dev005_independent.py | 261 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 261 | invalid-input |
| 32 | tests/review/test_dev005_independent.py | 263 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 263 | invalid-input |
| 33 | tests/review/test_dev007_independent.py | 454 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 454 | invalid-input |
| 34 | tests/review/test_dev007_independent.py | 458 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 458 | invalid-input |
| 35 | tests/review/test_dev007_independent.py | 460 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 460 | invalid-input |
| 36 | tests/review/test_dev007_independent.py | 462 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 462 | invalid-input |
| 37 | tests/test_actions.py | 51 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 51 | invalid-input |
| 38 | tests/test_difficulty.py | 31 | reportAttributeAccessIssue | misc | Intentional invalid-input test | T2 | kept: narrow pyright ignore | 31 | invalid-input |
| 39 | tests/test_difficulty.py | 46 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 46 | invalid-input |
| 40 | tests/test_difficulty.py | 46 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 46 | invalid-input |
| 41 | tests/test_difficulty.py | 46 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 46 | invalid-input |
| 42 | tests/test_difficulty.py | 65 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 65 | invalid-input |
| 43 | tests/test_difficulty.py | 87 | reportIndexIssue | index | Intentional invalid-input test | T2 | kept: narrow pyright ignore | 87 | invalid-input |
| 44 | tests/test_difficulty.py | 117 | reportArgumentType | arg-type | Other analyzer limitation | T7 | kept: narrow pyright ignore | 117 | analyzer-limit |
| 45 | tests/test_difficulty.py | 117 | reportArgumentType | arg-type | Other analyzer limitation | T7 | kept: narrow pyright ignore | 117 | analyzer-limit |
| 46 | tests/test_difficulty.py | 117 | reportArgumentType | arg-type | Other analyzer limitation | T7 | kept: narrow pyright ignore | 117 | analyzer-limit |
| 47 | tests/test_difficulty.py | 163 | reportAttributeAccessIssue | misc | Intentional invalid-input test | T2 | kept: narrow pyright ignore | 163 | invalid-input |
| 48 | tests/test_difficulty.py | 184 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 184 | invalid-input |
| 49 | tests/test_dyna_q.py | 76 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 76 | invalid-input |
| 50 | tests/test_dyna_q.py | 78 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 78 | invalid-input |
| 51 | tests/test_dyna_q.py | 86 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 86 | invalid-input |
| 52 | tests/test_dyna_q.py | 88 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 88 | invalid-input |
| 53 | tests/test_dyna_q.py | 104 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 104 | invalid-input |
| 54 | tests/test_dyna_q.py | 303 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 55 | tests/test_dyna_q.py | 303 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 56 | tests/test_dyna_q.py | 303 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 57 | tests/test_dyna_q.py | 303 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 58 | tests/test_dyna_q.py | 303 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 59 | tests/test_dyna_q.py | 303 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 60 | tests/test_episode.py | 90 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 90 | invalid-input |
| 61 | tests/test_episode.py | 90 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 90 | invalid-input |
| 62 | tests/test_episode.py | 100 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 100 | invalid-input |
| 63 | tests/test_evaluation_protocol.py | 418 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 418 | invalid-input |
| 64 | tests/test_patient_profiles.py | 46 | reportAttributeAccessIssue | misc | Intentional invalid-input test | T2 | kept: narrow pyright ignore | 46 | invalid-input |
| 65 | tests/test_q_learning.py | 178 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 178 | invalid-input |
| 66 | tests/test_q_learning.py | 198 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 198 | invalid-input |
| 67 | tests/test_q_learning.py | 198 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 198 | invalid-input |
| 68 | tests/test_q_learning.py | 198 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 198 | invalid-input |
| 69 | tests/test_q_learning.py | 205 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 205 | invalid-input |
| 70 | tests/test_q_learning.py | 215 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 215 | invalid-input |
| 71 | tests/test_q_learning.py | 215 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 215 | invalid-input |
| 72 | tests/test_q_learning.py | 217 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 217 | invalid-input |
| 73 | tests/test_q_learning.py | 219 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 219 | invalid-input |
| 74 | tests/test_q_learning.py | 227 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 227 | invalid-input |
| 75 | tests/test_q_learning.py | 229 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 229 | invalid-input |
| 76 | tests/test_q_learning.py | 231 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 231 | invalid-input |
| 77 | tests/test_q_learning.py | 233 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 233 | invalid-input |
| 78 | tests/test_q_learning.py | 243 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 243 | invalid-input |
| 79 | tests/test_q_learning.py | 245 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 245 | invalid-input |
| 80 | tests/test_q_learning.py | 247 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 247 | invalid-input |
| 81 | tests/test_q_learning.py | 253 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 253 | invalid-input |
| 82 | tests/test_q_learning.py | 256 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 256 | invalid-input |
| 83 | tests/test_q_learning.py | 256 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 256 | invalid-input |
| 84 | tests/test_reward.py | 359 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | kept: narrow pyright ignore | 359 | test-double |
| 85 | tests/test_reward.py | 362 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 362 | invalid-input |
| 86 | tests/test_reward.py | 367 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 367 | invalid-input |
| 87 | tests/test_reward.py | 369 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 369 | invalid-input |
| 88 | tests/test_rule_baseline.py | 52 | reportOptionalSubscript | index | Missing narrowing | T3 | fixed: test typed (narrowing assert) | - | - |
| 89 | tests/test_rule_baseline.py | 53 | reportOptionalSubscript | index | Missing narrowing | T3 | fixed: test typed (narrowing assert) | - | - |
| 90 | tests/test_rule_baseline.py | 160 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 166 | invalid-input |
| 91 | tests/test_rule_baseline.py | 160 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 166 | invalid-input |
| 92 | tests/test_rule_baseline.py | 160 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 166 | invalid-input |
| 93 | tests/test_rule_baseline.py | 160 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 166 | invalid-input |
| 94 | tests/test_rule_baseline.py | 170 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 176 | invalid-input |
| 95 | tests/test_safety.py | 40 | reportReturnType | return-value | Test-double or protocol mismatch | T4 | kept: narrow pyright ignore | 40 | test-double |
| 96 | tests/test_safety.py | 122 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 122 | invalid-input |
| 97 | tests/test_safety.py | 165 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 165 | invalid-input |
| 98 | tests/test_simulated_patient.py | 293 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 293 | invalid-input |
| 99 | tests/test_simulated_patient.py | 298 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 298 | invalid-input |
| 100 | tests/test_simulated_patient.py | 302 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 302 | invalid-input |
| 101 | tests/test_spaces.py | 59 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 59 | invalid-input |
| 102 | tests/test_spaces.py | 69 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 69 | invalid-input |
| 103 | tests/test_spaces.py | 92 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 92 | invalid-input |
| 104 | tests/test_spaces.py | 96 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 96 | invalid-input |
| 105 | tests/test_svg_plot.py | 28 | reportOptionalMemberAccess | union-attr | Missing narrowing | T3 | fixed: test typed (narrowing assert) | - | - |
| 106 | tests/test_svg_plot.py | 37 | reportOptionalMemberAccess | union-attr | Missing narrowing | T3 | fixed: test typed (narrowing assert) | - | - |
| 107 | tests/test_train_agent_demo.py | 103 | reportAttributeAccessIssue | attr-defined | Incorrect annotation | T4 | fixed: test typed | - | - |
| 108 | tests/test_training_runner.py | 113 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 109 | tests/test_training_runner.py | 113 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 110 | tests/test_training_runner.py | 113 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 111 | tests/test_training_runner.py | 113 | reportArgumentType | arg-type | Test-double or protocol mismatch | T4 | fixed: test typed | - | - |
| 112 | tests/test_training_runner.py | 426 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 426 | invalid-input |
| 113 | tests/test_training_runner.py | 487 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 487 | invalid-input |
| 114 | tests/test_transitions.py | 44 | reportGeneralTypeIssues | misc | Missing narrowing | T3 | fixed: test typed (narrowing assert) | - | - |
| 115 | tests/test_transitions.py | 135 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 137 | invalid-input |
| 116 | tests/test_transitions.py | 135 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 137 | invalid-input |
| 117 | tests/test_transitions.py | 150 | reportArgumentType | arg-type | Intentional invalid-input test | T1 | kept: narrow pyright ignore | 152 | invalid-input |

Row totals: 117 rows = 42 fixed + 75 kept. Stale comments (19 at the baseline, not diagnostics) are not rows: 16 were deleted by D1 (14 in developer-owned tests, 2 in production), 3 by the test-maintenance call in `tests/review/` (`test_dev002_independent.py`, `test_dev007_independent.py`, `test_review_hook_fail_closed_cycle2.py`); `backend/simulation/profiles.py` and `experiments/run_experiments.py` account for the two production stale comments.

## 5. Remaining suppressions (77 rows, matched 1:1 to the strip-all audit)

The `Row` column is the number in section 4; `pre-existing` marks two untagged `pyright: ignore` comments that were already honoured at the baseline (so they are not among the 117) and received a tag and reason in QA-002.

| # | Location | Rule | Tag | Reason | Row |
|---|----------|------|-----|--------|-----|
| 1 | tests/review/test_dev002_independent.py:48 | reportArgumentType | invalid-input | a plain int is not an Action and must raise TypeError | 27 |
| 2 | tests/review/test_dev002_independent.py:97 | reportArgumentType | invalid-input | float, bool, str and None levels must raise TypeError | 28 |
| 3 | tests/review/test_dev003_independent.py:121 | reportReturnType | test-double | deliberate protocol violation (S-1 above), the gate must fail closed | pre-existing |
| 4 | tests/review/test_dev003_independent.py:159 | reportArgumentType | invalid-input | non-Action proposals must make the gate fail closed | 29 |
| 5 | tests/review/test_dev005_independent.py:233 | reportArgumentType | test-double | Spy stands in for the observation to record attribute reads | 30 |
| 6 | tests/review/test_dev005_independent.py:261 | reportArgumentType | invalid-input | a whole SetResult is not an observation and must raise TypeError | 31 |
| 7 | tests/review/test_dev005_independent.py:263 | reportArgumentType | invalid-input | latent state is not an observation and must raise TypeError | 32 |
| 8 | tests/review/test_dev007_independent.py:454 | reportArgumentType | invalid-input | non-int planning_steps must raise TypeError | 33 |
| 9 | tests/review/test_dev007_independent.py:458 | reportArgumentType | invalid-input | an unknown model_kind must raise | 34 |
| 10 | tests/review/test_dev007_independent.py:460 | reportArgumentType | invalid-input | legacy RandomState is not a Generator and must be rejected | 35 |
| 11 | tests/review/test_dev007_independent.py:462 | reportArgumentType | invalid-input | an int in place of DynaQConfig must raise | 36 |
| 12 | tests/review/test_dev008_independent.py:390 | reportArgumentType | invalid-input | True and 1.0 are not ints (S-2 above) and the call must raise | pre-existing |
| 13 | tests/test_actions.py:51 | reportArgumentType | invalid-input | a plain int is not an Action | 37 |
| 14 | tests/test_difficulty.py:31 | reportAttributeAccessIssue | invalid-input | assigning to a frozen dataclass field must raise | 38 |
| 15 | tests/test_difficulty.py:46 | reportArgumentType | invalid-input | non-int levels must be rejected | 39 |
| 16 | tests/test_difficulty.py:46 | reportArgumentType | invalid-input | non-int levels must be rejected | 40 |
| 17 | tests/test_difficulty.py:46 | reportArgumentType | invalid-input | non-int levels must be rejected | 41 |
| 18 | tests/test_difficulty.py:65 | reportArgumentType | invalid-input | a float level must be rejected | 42 |
| 19 | tests/test_difficulty.py:87 | reportIndexIssue | invalid-input | the read-only mapping must reject item assignment | 43 |
| 20 | tests/test_difficulty.py:117 | reportArgumentType | analyzer-limit | keyword unpacking of a dict[str, object] cannot be typed per field; the helper builds invalid configs on purpose | 44 |
| 21 | tests/test_difficulty.py:117 | reportArgumentType | analyzer-limit | keyword unpacking of a dict[str, object] cannot be typed per field; the helper builds invalid configs on purpose | 45 |
| 22 | tests/test_difficulty.py:117 | reportArgumentType | analyzer-limit | keyword unpacking of a dict[str, object] cannot be typed per field; the helper builds invalid configs on purpose | 46 |
| 23 | tests/test_difficulty.py:163 | reportAttributeAccessIssue | invalid-input | assigning to a frozen dataclass field must raise | 47 |
| 24 | tests/test_difficulty.py:184 | reportArgumentType | invalid-input | a plain tuple is not a DifficultyState | 48 |
| 25 | tests/test_dyna_q.py:76 | reportArgumentType | invalid-input | a non-int planning_steps must be rejected | 49 |
| 26 | tests/test_dyna_q.py:78 | reportArgumentType | invalid-input | a string is not a ModelKind | 50 |
| 27 | tests/test_dyna_q.py:86 | reportArgumentType | invalid-input | an int is not a planning Generator | 51 |
| 28 | tests/test_dyna_q.py:88 | reportArgumentType | invalid-input | an int is not a DynaQConfig | 52 |
| 29 | tests/test_dyna_q.py:104 | reportArgumentType | invalid-input | a float number of planning steps must be rejected | 53 |
| 30 | tests/test_episode.py:90 | reportArgumentType | invalid-input | parametrized invalid set numbers (bool, float) must be rejected | 60 |
| 31 | tests/test_episode.py:90 | reportArgumentType | invalid-input | parametrized invalid set numbers (bool, float) must be rejected | 61 |
| 32 | tests/test_episode.py:100 | reportArgumentType | invalid-input | an int flag must be rejected, only bool is allowed | 62 |
| 33 | tests/test_evaluation_protocol.py:418 | reportArgumentType | invalid-input | a non-int session index must be rejected | 63 |
| 34 | tests/test_patient_profiles.py:46 | reportAttributeAccessIssue | invalid-input | assigning to a frozen dataclass field must raise | 64 |
| 35 | tests/test_q_learning.py:178 | reportArgumentType | invalid-input | a non-int decay count must be rejected | 65 |
| 36 | tests/test_q_learning.py:198 | reportArgumentType | invalid-input | parametrized non-real learning parameters must be rejected | 66 |
| 37 | tests/test_q_learning.py:198 | reportArgumentType | invalid-input | parametrized non-real learning parameters must be rejected | 67 |
| 38 | tests/test_q_learning.py:198 | reportArgumentType | invalid-input | parametrized non-real learning parameters must be rejected | 68 |
| 39 | tests/test_q_learning.py:205 | reportArgumentType | invalid-input | a float is not an EpsilonSchedule | 69 |
| 40 | tests/test_q_learning.py:215 | reportArgumentType | invalid-input | parametrized non-int table sizes must be rejected | 70 |
| 41 | tests/test_q_learning.py:215 | reportArgumentType | invalid-input | parametrized non-int table sizes must be rejected | 71 |
| 42 | tests/test_q_learning.py:217 | reportArgumentType | invalid-input | a legacy RandomState is not a Generator | 72 |
| 43 | tests/test_q_learning.py:219 | reportArgumentType | invalid-input | a string is not a QLearningConfig | 73 |
| 44 | tests/test_q_learning.py:227 | reportArgumentType | invalid-input | a non-int state index must be rejected | 74 |
| 45 | tests/test_q_learning.py:229 | reportArgumentType | invalid-input | a non-int state index must be rejected | 75 |
| 46 | tests/test_q_learning.py:231 | reportArgumentType | invalid-input | a non-int action index must be rejected | 76 |
| 47 | tests/test_q_learning.py:233 | reportArgumentType | invalid-input | a non-int next-state index must be rejected | 77 |
| 48 | tests/test_q_learning.py:243 | reportArgumentType | invalid-input | a mask that is not a bool ndarray must be rejected | 78 |
| 49 | tests/test_q_learning.py:245 | reportArgumentType | invalid-input | a mask that is not a bool ndarray must be rejected | 79 |
| 50 | tests/test_q_learning.py:247 | reportArgumentType | invalid-input | a next mask that is not a bool ndarray must be rejected | 80 |
| 51 | tests/test_q_learning.py:253 | reportArgumentType | invalid-input | a non-real reward must be rejected | 81 |
| 52 | tests/test_q_learning.py:256 | reportArgumentType | invalid-input | non-bool terminal/truncated flags must be rejected | 82 |
| 53 | tests/test_q_learning.py:256 | reportArgumentType | invalid-input | non-bool terminal/truncated flags must be rejected | 83 |
| 54 | tests/test_reward.py:359 | reportArgumentType | test-double | E1 is a minimal fake observation, not a SetObservation | 84 |
| 55 | tests/test_reward.py:362 | reportArgumentType | invalid-input | objects without the observable fields must raise TypeError | 85 |
| 56 | tests/test_reward.py:367 | reportArgumentType | invalid-input | a string is not a RewardOutcome | 86 |
| 57 | tests/test_reward.py:369 | reportArgumentType | invalid-input | a dict is not a RewardConfig | 87 |
| 58 | tests/test_rule_baseline.py:166 | reportArgumentType | invalid-input | parametrized invalid thresholds and orders must be rejected | 90 |
| 59 | tests/test_rule_baseline.py:166 | reportArgumentType | invalid-input | parametrized invalid thresholds and orders must be rejected | 91 |
| 60 | tests/test_rule_baseline.py:166 | reportArgumentType | invalid-input | parametrized invalid thresholds and orders must be rejected | 92 |
| 61 | tests/test_rule_baseline.py:166 | reportArgumentType | invalid-input | parametrized invalid thresholds and orders must be rejected | 93 |
| 62 | tests/test_rule_baseline.py:176 | reportArgumentType | invalid-input | a missing RuleConfig must be rejected | 94 |
| 63 | tests/test_safety.py:40 | reportReturnType | test-double | the fixture deliberately returns whatever it is given, including wrong types | 95 |
| 64 | tests/test_safety.py:122 | reportArgumentType | invalid-input | a proposal that is not an Action must be rejected | 96 |
| 65 | tests/test_safety.py:165 | reportArgumentType | invalid-input | a non-int completed_sets must be rejected | 97 |
| 66 | tests/test_simulated_patient.py:293 | reportArgumentType | invalid-input | a non-Generator random source must be rejected | 98 |
| 67 | tests/test_simulated_patient.py:298 | reportArgumentType | invalid-input | a profile name is not a PatientProfile | 99 |
| 68 | tests/test_simulated_patient.py:302 | reportArgumentType | invalid-input | a plain tuple is not ExerciseSettings | 100 |
| 69 | tests/test_spaces.py:59 | reportArgumentType | invalid-input | a float index must be rejected | 101 |
| 70 | tests/test_spaces.py:69 | reportArgumentType | invalid-input | a plain tuple is not a DifficultyState | 102 |
| 71 | tests/test_spaces.py:92 | reportArgumentType | invalid-input | a float index must be rejected | 103 |
| 72 | tests/test_spaces.py:96 | reportArgumentType | invalid-input | a plain int is not an Action | 104 |
| 73 | tests/test_training_runner.py:426 | reportArgumentType | invalid-input | a string is not a MaskMode | 112 |
| 74 | tests/test_training_runner.py:487 | reportArgumentType | invalid-input | a non-int seed must be rejected | 113 |
| 75 | tests/test_transitions.py:137 | reportArgumentType | invalid-input | a non-Action must be rejected | 115 |
| 76 | tests/test_transitions.py:137 | reportArgumentType | invalid-input | a non-Action must be rejected | 116 |
| 77 | tests/test_transitions.py:152 | reportArgumentType | invalid-input | a plain tuple is not a DifficultyState | 117 |

Counts: 65 developer-owned + 12 `tests/review/` = 77; 75 matched to rows of section 4 plus 2 pre-existing.

## 6. Deferred and documented limitations

- Pyright is not part of `requirements.txt` or CI; the audit helper is not committed (decision O-5). Revisit at the Phase 10 final check.
- Unreachable-`None` paths in production (`baselines._check_order`, `run_experiments.replicate_values`, `_as_int`, `_as_float`) now raise `TypeError` instead of failing later; recorded as Preliminary in D-062 (O-4).
- The full-size default experiment was not re-run; equivalence was shown with the quick variants and unit tests of the accessors.
- Results of the policy test (`tests/test_type_suppression_policy.py`) enforce the form of every remaining suppression; the strip-all audit remains the only check that a suppression still hides a real diagnostic.
- Simulation and difficulty values are not clinically validated; nothing in this task changes any of them.

## 7. INT-001 addendum

INT-001 recovered this inventory onto `main` (the decision was renumbered D-046 → D-062). Main's web-app
work had added seven `# type: ignore` comments after QA-002; the policy test rejects them. They were
removed as follows (sections 1-6 above are unchanged).

| File | Line (INT-001) | Before | After | Tag / reason |
|------|----------------|--------|-------|--------------|
| `backend/training/model_b_runner.py` | greedy branch | `agent.greedy_action(...)  # type: ignore[attr-defined]` | typed: `runtime_checkable` protocol `GreedyAgent`, checked before the session (`TypeError`) | production, no suppression |
| `scripts/evaluate_web_agent.py` | `RecordingPatient.perform_set` | untyped signature `# type: ignore[no-untyped-def]` | `perform_set(self, settings: ExerciseSettings) -> SetResult` | production, no suppression |
| `scripts/pretrain_web_agent.py` | `main` | `prior["evaluation"]["results"]  # type: ignore[index]` | `_evaluation_results(prior)` with `isinstance` checks | production, no suppression |
| `tests/test_low_accuracy_guard.py` | 65 | `# type: ignore[arg-type]` | `# pyright: ignore[reportArgumentType]` | `invalid-input`: a string threshold must be rejected |
| `tests/test_low_accuracy_guard.py` | 81 | untyped `perform_set` `# type: ignore[no-untyped-def]` | typed `perform_set(self, settings: ExerciseSettings) -> FakeResult` | fixed by typing |
| `tests/test_model_b.py` | 60 | `# type: ignore[arg-type]` | `# pyright: ignore[reportArgumentType]` | `invalid-input`: a string accuracy must be rejected |
| `tests/test_spec_reward.py` | 85 | `# type: ignore[arg-type]` | `# pyright: ignore[reportArgumentType]` | `invalid-input`: an int flag must be rejected |

New INT-001 test files add two tagged ignores of the same kind:
`tests/test_reward_strategies.py` (`RewardContext(..., difficulty_changed=1)`, `invalid-input`) and
`tests/test_int001_compat.py` (`agent.select_action(bad, mask)`, `invalid-input`).

Totals after INT-001: 0 `type: ignore` comments; 0 Pyright ignores in production; tagged narrow test
ignores = 77 (QA-002) + 3 (main's tests, converted) + 2 (INT-001 tests) = 82. `tests/test_spec_reward.py`
also replaced a `SimpleNamespace` observation and a string annotation by typed code (with the other INT-001
typing fixes, pyright errors over the repository went from 18 to 10; none remain in `backend/` or `tests/`).
