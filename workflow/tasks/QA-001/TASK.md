# QA-001: Static type checking, bug fixes and quality assurance

Author: Orchestrator · Created: 2026-12-05 · Status: DONE (awaiting owner decision on commit)

## Task statement
Maintenance task (not a milestone), given by the human on 2026-12-05. Resolve the workspace static type-checking diagnostics (Pylance basic mode) through the multi-agent workflow, classify each root cause, fix it without changing algorithm behaviour or experiment results, verify regressions, check privacy, record Mermaid status, update the journal and CURRENT_STATE, and write `learning/QA_001_REPORT.md` in Hebrew. The full brief is reproduced verbatim at the end of this file and is binding.

## Restrictions (summary; the verbatim brief governs)
- Branch `backend-development` only; checkpoint `672be78` stays recoverable. No commit, push, merge, PR, force-push or history rewrite. No Milestone 3, frontend, MediaPipe, DB or API.
- Do not modify, delete or stage `.codex/` or `AGENTS.md`.
- No disabling or downgrading type checking, no excluding files to hide diagnostics, no broad suppressions, no `Any` to silence, no unjustified casts/asserts, no deleting/skipping/weakening tests, no changing expected results, no removing validation or safety checks. Narrow suppressions only for intentional invalid input in negative tests, each justified and reviewed.
- No change to the mathematical behaviour of Model A, spaces, reward (including its documented easy-bias), Q-Learning, Dyna-Q, masking, safety, terminal/truncated handling, simulator, seeds/streams, evaluation protocol or statistics. A genuine bug needing such a change is isolated, documented and brought to the owner before changing it.
- Reviewer-owned tests (`tests/review/**`) are changed only by the reviewer, without weakening them.
- Maximum two correction cycles.

## Baseline (established by the Orchestrator before any code change)
- Git: branch `backend-development`, HEAD `672be78` ("Complete milestone 2 ..."), in sync with `origin/backend-development`. Untracked: `.codex/`, `AGENTS.md` (preserved, not touched).
- Python 3.11.9, numpy 2.4.6, pytest 9.2.0. No static analyzer was installed (no pyright, mypy, ruff).
- Tests at the clean checkpoint: 1751 passed (milestone 2 final run). After adding `pyrightconfig.json`: 1 failed, 1750 passed. The failure is `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files`, which requires every untracked path to be named in `learning/CURRENT_STATE.md`; it is a working-tree-coupled test, not a code regression. CURRENT_STATE will be updated in this task.
- **Pylance (VS Code, basic, workspace mode)**, read by the Orchestrator through the VS Code diagnostics interface: **104 errors in 21 files**, 0 warnings. Pylance extension `ms-python.vscode-pylance-2026.4.1`.
- **Pyright CLI**: installed with owner permission (2026-12-05) as a development-only tool into `.venv` (`pip install pyright`, version **1.1.414**); not a runtime dependency, not added to `requirements.txt`. `pyright.exe` is blocked by Windows Application Control on this machine, so the command is the module form. Config: `pyrightconfig.json` (created by the Orchestrator): include `backend`, `experiments`, `tests`, `scripts`, `.claude/hooks`; exclude caches, `.venv`, `results`, `references`; `pythonVersion` 3.11; `typeCheckingMode` basic.
- **Exact command:** `.venv\Scripts\python.exe -m pyright` (JSON: add `--outputjson`). Result: 70 files analysed, **104 errors, 0 warnings**, about 77 s.
- **Pyright vs Pylance:** the two diagnostic sets are identical (same file, line and rule for all 104). Pyright also analyses `.claude/hooks/enforce_file_ownership.py` (Pylance workspace mode does not list dot-folders) and reports **0** diagnostics there in basic mode; the earlier `sys.stderr.reconfigure()` diagnostic is therefore not reproduced in basic mode (it may come from a stricter mode or an open-file analysis). The planner should still assess it.
- Rules: reportArgumentType 54, reportOperatorIssue 15, reportAttributeAccessIssue 10, reportOptionalOperand 9, reportCallIssue 8, reportOptionalMemberAccess 4, reportGeneralTypeIssues 2, reportAssignmentType 1, reportOptionalSubscript 1.
- Files: production `backend/core/difficulty.py` (4), `experiments/analysis.py` (1), `demo_simulation.py` (2), `run_experiments.py` (3), `svg_plot.py` (3), `train_agent.py` (2), `scripts/extract_docx_text.py` (1); tests `tests/review/test_dev003_independent.py` (5), `test_dev004_independent.py` (9), `test_dev005_independent.py` (36), `test_dev007_independent.py` (3), `test_dev008_independent.py` (7), `tests/test_evaluation_protocol.py` (6), `test_experiment_analysis.py` (1), `test_learning_docs.py` (3), `test_learning_examples.py` (1), `test_package_boundaries.py` (2), `test_reward.py` (4), `test_rule_baseline.py` (2), `test_simulated_patient.py` (6), `test_training_runner.py` (3).
- Experiment baseline outputs saved outside the project (Orchestrator scratchpad, `qa_before/`): `demo_simulation --seed 2026`, `reward_curves --seed 2026`, `train_agent` q-learning and dyna-q n=20 (intermediate, 300 episodes, seed 2026), `run_experiments --quick --seed 2026`. The full default experiment outputs from milestone 2 are in git-ignored `results/dev008/`.
- Mermaid: no renderer installed (no `mmdc`); the brief forbids installing unnecessary dependencies, so rendering will not be attempted.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-05 | QA-001 brief | Given by the human | Maintenance task; no commit or push without approval |
| 2026-12-05 | Install a command-line analyzer | Approved: "pip into .venv" | pyright 1.1.414, development only, not a runtime dependency |
| 2026-12-05 | Gate A, PLAN.md D-1..D-7 | Orchestrator (routine; no formula, algorithm or result changes) | Provisional: D-1 (a) leave pre-existing ignores, audit only; D-2 approve TypeError None checks on unreachable paths (same exception class); D-3 (a) `operator.gt`; D-4 (a) `ParameterSet`; D-5 (a) hook unchanged; D-6 (a) DECISIONS entry, no pin; D-7 reviewer test-maintenance call. Reported to the owner in the final report; the owner may overturn any before commit |
| 2026-12-06 | D1 deviations | Orchestrator (routine; no runtime change) | D-3 revised: `operator.gt` still fails in this typeshed, so `_as_tuple` is generic (`Iterable[_T] -> tuple[_T, ...]`) and `_check_strictly_increasing` takes `tuple[float, ...]`; plain `later > earlier` and exception order unchanged; no suppression. G12: `get_state(legacy=True)` is typed `dict \| tuple` in numpy 2.4.6, so PLAN fallback (a) `assert isinstance(state, tuple)` is used (also for R1). D-4 knock-on: 6 new diagnostics in `tests/review/test_edu002_doc001_independent.py:157-162` handed to R1 as type-only narrowing (`assert isinstance(block, str)`) |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | PLANNING | Baseline established by the Orchestrator; `planner` delegated |
| 2026-12-05 | IMPLEMENTING | PLAN.md received (20 groups, S-1/S-2 only); gate A recorded; `developer` delegated (D1) |
| 2026-12-06 | IMPLEMENTING | D1 done: pyright 104 -> 66 (all remaining in tests/review), 1753 passed + 1 expected coupled failure, experiments byte-identical; `reviewer` delegated for test maintenance (R1) |
| 2026-12-06 | IMPLEMENTING | R1 done: pyright 0 errors / 0 warnings (Orchestrator re-ran: 71 files); hidden-ignore audit 117 diagnostics on 89 distinct lines behind 108 `# type: ignore` lines (R2 recount; 110 included two unrelated `# noqa`) (26 production, 91 tests; none a bug; deferred D-1); `learning/QA_001_REPORT.md` drafted; `developer` delegated for docs (D2) |
| 2026-12-06 | REVIEW | D2 done: journal QA-001 entry, CURRENT_STATE, START_HERE, D-045; suite 1760 passed (1751 + 3 regression + 6 auto-parametrized doc checks on the new report); fresh `reviewer` delegated for verification (R2) |
| 2026-12-06 | REVIEW | R2 verdict APPROVED (AC-1..AC-16); 6 Low doc findings R-1..R-6 fixed (developer D3 for its files, Orchestrator for report, TASK, STATUS) |
| 2026-12-06 | DONE | Orchestrator final run: 1760 passed, compileall exit 0, pyright 0 errors / 0 warnings (71 files); `learning/QA_001_REPORT.md` final; stopped for owner approval, nothing committed |

## Orchestrator checks (brief §10, §11; values never printed)
- **Privacy, tracked tree at `672be78`** (166 files): no private keys, no AWS / GitHub / `sk-` / Slack token patterns, no value-like secret assignments. Keyword hits are policy prose or `.gitignore` rules only (`.claude/agents/reviewer.md`, `.gitignore`, `workflow/STATUS.md`, `workflow/tasks/DEV-006/REVIEW.md`, `workflow/tasks/DEV-007/REVIEW.md`): harmless. Local-path hits are the privacy test's own pattern and negative samples (`tests/test_learning_docs.py`) and one technical note in `workflow/tasks/DEV-001B/PLAN.md`: harmless.
- **Privacy, history** (all 8 commits, added lines): e-mail-pattern hits are false positives only (pytest decorators, an `example.org` sample). `references/`: only `references/.gitkeep` was ever tracked.
- **Flagged files** `learning/MORNING_REPORT.md`, `workflow/tasks/DOC-001/IMPLEMENTATION.md`, `workflow/tasks/EDU-002/PLAN.md`: no hits.
- **Owner-uploaded binaries** `FINAL PROJECT.docx`, `final project presentaion.pptx`: 0 e-mails, 0 phone numbers, 0 user paths in the text; the Office document properties contain filled creator and lastModifiedBy fields. Reported to the owner without the value; removing it needs no history rewrite (owner decision).
- Commit author name and e-mail are public in pushed commit metadata (fact, not printed).
- **Mermaid**: no renderer (`mmdc` absent; not installed per brief). 24 blocks need manual preview: `docs/EXERCISE_GEOMETRY.md` (5: lines 149, 172, 196, 243, 294), `learning/CODE_WALKTHROUGH.md:24`, `learning/DATA_FLOW.md` (10: 32, 70, 98, 232, 259, 302, 346, 375, 402, 429), `learning/DEVELOPMENT_JOURNAL.md` (5: 49, 146, 629, 702, 773), `learning/MORNING_REPORT.md:72`, `learning/SYSTEM_OVERVIEW.md` (2: 73, 111). Not rendered. `tests/test_learning_docs.py` structurally validates 18 of them (learning/ files except MORNING_REPORT); the 5 in EXERCISE_GEOMETRY and the MORNING_REPORT block are not collected (R2 finding R-4).

## Appendix A: baseline diagnostics (pyright 1.1.414, basic; identical to Pylance)
| # | File:line | Rule | Message (first line) |
|---|-----------|------|----------------------|
| 1 | `backend/core/difficulty.py:132` | reportOperatorIssue | Operator ">" not supported for types "object" and "object" |
| 2 | `backend/core/difficulty.py:172` | reportOperatorIssue | Operator "<" not supported for types "object" and "Literal[1]" |
| 3 | `backend/core/difficulty.py:175` | reportArgumentType | Argument of type "object" cannot be assigned to parameter "x" of type "ConvertibleToFloat" in function "__new__" |
| 4 | `backend/core/difficulty.py:176` | reportArgumentType | Argument of type "object" cannot be assigned to parameter "x" of type "ConvertibleToFloat" in function "__new__" |
| 5 | `experiments/analysis.py:330` | reportArgumentType | Argument of type "ndarray[_AnyShape, dtype[Any]]" cannot be assigned to parameter "values" of type "Sequence[float \| None]" in function "bootstrap_ci" |
| 6 | `experiments/demo_simulation.py:123` | reportArgumentType | Argument of type "int" cannot be assigned to parameter "patient_stopped_early" of type "bool" in function "make_transition" |
| 7 | `experiments/demo_simulation.py:123` | reportArgumentType | Argument of type "int" cannot be assigned to parameter "safety_stop" of type "bool" in function "make_transition" |
| 8 | `experiments/run_experiments.py:316` | reportArgumentType | Argument of type "ModelKind \| None" cannot be assigned to parameter "model_kind" of type "ModelKind" in function "build_dyna_q" |
| 9 | `experiments/run_experiments.py:316` | reportArgumentType | Argument of type "int \| None" cannot be assigned to parameter "planning_steps" of type "int" in function "build_dyna_q" |
| 10 | `experiments/run_experiments.py:489` | reportArgumentType | Argument of type "list[float \| None]" cannot be assigned to parameter "seq" of type "Iterable[_SupportsFloatOrIndex]" in function "fsum" |
| 11 | `experiments/svg_plot.py:182` | reportAssignmentType | Type "list[float \| None]" is not assignable to declared type "list[float]" |
| 12 | `experiments/svg_plot.py:204` | reportArgumentType | Argument of type "float \| None" cannot be assigned to parameter "y" of type "float" in function "py" |
| 13 | `experiments/svg_plot.py:204` | reportArgumentType | Argument of type "float \| None" cannot be assigned to parameter "y" of type "float" in function "py" |
| 14 | `experiments/train_agent.py:318` | reportCallIssue | No parameter named "model_kind" |
| 15 | `experiments/train_agent.py:318` | reportCallIssue | No parameter named "planning_steps" |
| 16 | `scripts/extract_docx_text.py:52` | reportOptionalMemberAccess | "splitlines" is not a known attribute of "None" |
| 17 | `tests/review/test_dev003_independent.py:68` | reportArgumentType | Argument of type "tuple[int, ...]" cannot be assigned to parameter "levels" of type "tuple[int, int, int]" in function "_ref_apply" |
| 18 | `tests/review/test_dev003_independent.py:133` | reportArgumentType | Argument of type "list[_Fixed]" cannot be assigned to parameter "constraints" of type "Sequence[SafetyConstraint]" in function "__init__" |
| 19 | `tests/review/test_dev003_independent.py:142` | reportArgumentType | Argument of type "list[_Fixed]" cannot be assigned to parameter "constraints" of type "Sequence[SafetyConstraint]" in function "__init__" |
| 20 | `tests/review/test_dev003_independent.py:156` | reportArgumentType | Argument of type "list[_Fixed]" cannot be assigned to parameter "constraints" of type "Sequence[SafetyConstraint]" in function "__init__" |
| 21 | `tests/review/test_dev003_independent.py:166` | reportArgumentType | Argument of type "list[_Fixed]" cannot be assigned to parameter "constraints" of type "Sequence[SafetyConstraint]" in function "__init__" |
| 22 | `tests/review/test_dev004_independent.py:197` | reportOperatorIssue | Operator "<=" not supported for types "float" and "float \| None" |
| 23 | `tests/review/test_dev004_independent.py:197` | reportOptionalOperand | Operator "<=" not supported for "None" |
| 24 | `tests/review/test_dev004_independent.py:264` | reportOptionalOperand | Operator ">=" not supported for "None" |
| 25 | `tests/review/test_dev004_independent.py:306` | reportArgumentType | Argument of type "Literal[0]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 26 | `tests/review/test_dev004_independent.py:306` | reportArgumentType | Argument of type "Literal[0]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 27 | `tests/review/test_dev004_independent.py:306` | reportArgumentType | Argument of type "Literal[1]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 28 | `tests/review/test_dev004_independent.py:306` | reportArgumentType | Argument of type "Literal[1]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 29 | `tests/review/test_dev004_independent.py:306` | reportArgumentType | Argument of type "slice[Literal[2], None, None]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 30 | `tests/review/test_dev004_independent.py:306` | reportArgumentType | Argument of type "slice[Literal[2], None, None]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 31 | `tests/review/test_dev005_independent.py:72` | reportOperatorIssue | Operator "/" not supported for types "object" and "object" |
| 32 | `tests/review/test_dev005_independent.py:78` | reportOperatorIssue | Operator "<" not supported for types "object" and "float" |
| 33 | `tests/review/test_dev005_independent.py:79` | reportOperatorIssue | Operator "-" not supported for types "float" and "object" |
| 34 | `tests/review/test_dev005_independent.py:80` | reportOperatorIssue | Operator ">" not supported for types "object" and "float" |
| 35 | `tests/review/test_dev005_independent.py:81` | reportOperatorIssue | Operator "-" not supported for types "object" and "float" |
| 36 | `tests/review/test_dev005_independent.py:86` | reportOperatorIssue | Operator "*" not supported for types "float" and "float \| object" |
| 37 | `tests/review/test_dev005_independent.py:87` | reportOperatorIssue | Operator "*" not supported for types "float" and "float \| object" |
| 38 | `tests/review/test_dev005_independent.py:89` | reportOperatorIssue | Operator "/" not supported for types "object" and "object" |
| 39 | `tests/review/test_dev005_independent.py:113` | reportCallIssue | Expected 8 positional arguments |
| 40 | `tests/review/test_dev005_independent.py:114` | reportCallIssue | Expected 8 positional arguments |
| 41 | `tests/review/test_dev005_independent.py:114` | reportCallIssue | Expected 8 positional arguments |
| 42 | `tests/review/test_dev005_independent.py:114` | reportCallIssue | Expected 8 positional arguments |
| 43 | `tests/review/test_dev005_independent.py:142` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 44 | `tests/review/test_dev005_independent.py:263` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 45 | `tests/review/test_dev005_independent.py:274` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 46 | `tests/review/test_dev005_independent.py:277` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 47 | `tests/review/test_dev005_independent.py:300` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 48 | `tests/review/test_dev005_independent.py:308` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 49 | `tests/review/test_dev005_independent.py:315` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 50 | `tests/review/test_dev005_independent.py:320` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 51 | `tests/review/test_dev005_independent.py:322` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 52 | `tests/review/test_dev005_independent.py:325` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 53 | `tests/review/test_dev005_independent.py:340` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 54 | `tests/review/test_dev005_independent.py:347` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 55 | `tests/review/test_dev005_independent.py:357` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 56 | `tests/review/test_dev005_independent.py:369` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 57 | `tests/review/test_dev005_independent.py:370` | reportArgumentType | Argument of type "object" cannot be assigned to parameter "low" of type "_ArrayLikeFloat_co" in function "uniform" |
| 58 | `tests/review/test_dev005_independent.py:370` | reportArgumentType | Argument of type "object" cannot be assigned to parameter "low" of type "_ArrayLikeFloat_co" in function "uniform" |
| 59 | `tests/review/test_dev005_independent.py:370` | reportCallIssue | No overloads for "uniform" match the provided arguments |
| 60 | `tests/review/test_dev005_independent.py:370` | reportCallIssue | No overloads for "uniform" match the provided arguments |
| 61 | `tests/review/test_dev005_independent.py:371` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 62 | `tests/review/test_dev005_independent.py:372` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 63 | `tests/review/test_dev005_independent.py:373` | reportOperatorIssue | Operator "+" not supported for types "object" and "float" |
| 64 | `tests/review/test_dev005_independent.py:374` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 65 | `tests/review/test_dev005_independent.py:381` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 66 | `tests/review/test_dev005_independent.py:382` | reportArgumentType | Argument of type "Obs" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 67 | `tests/review/test_dev007_independent.py:399` | reportOptionalMemberAccess | "flags" is not a known attribute of "None" |
| 68 | `tests/review/test_dev007_independent.py:399` | reportOptionalMemberAccess | "tolist" is not a known attribute of "None" |
| 69 | `tests/review/test_dev007_independent.py:402` | reportOptionalSubscript | Object of type "None" is not subscriptable |
| 70 | `tests/review/test_dev008_independent.py:293` | reportArgumentType | Argument of type "tuple[Literal[2], Literal[1], Literal[1]] \| tuple[Unknown, ...] \| None" cannot be assigned to parameter "state" of type "tuple[Unknown, ...]" in function "apply" |
| 71 | `tests/review/test_dev008_independent.py:293` | reportArgumentType | Argument of type "tuple[Literal[2], Literal[1], Literal[1]] \| tuple[Unknown, ...] \| None" cannot be assigned to parameter "state" of type "tuple[Unknown, ...]" in function "choose" |
| 72 | `tests/review/test_dev008_independent.py:294` | reportArgumentType | Argument of type "tuple[Unknown, ...] \| None" cannot be assigned to parameter "object" of type "tuple[Literal[2], Literal[1], Literal[1]]" in function "append" |
| 73 | `tests/review/test_dev008_independent.py:332` | reportAttributeAccessIssue | Cannot access attribute "_planning_rng" for class "QLearningAgent" |
| 74 | `tests/review/test_dev008_independent.py:335` | reportAttributeAccessIssue | Cannot access attribute "observed_pairs" for class "QLearningAgent" |
| 75 | `tests/review/test_dev008_independent.py:347` | reportAttributeAccessIssue | Cannot access attribute "observed_pairs" for class "QLearningAgent" |
| 76 | `tests/review/test_dev008_independent.py:385` | reportArgumentType | Argument of type "float \| Literal[-1, True]" cannot be assigned to parameter "session_index" of type "int" in function "profile_at_session" |
| 77 | `tests/test_evaluation_protocol.py:128` | reportAttributeAccessIssue | Cannot access attribute "completed" for class "object" |
| 78 | `tests/test_evaluation_protocol.py:356` | reportArgumentType | Argument of type "RecordingPatient" cannot be assigned to parameter "patient" of type "SyntheticPatient" in function "run_policy_episode" |
| 79 | `tests/test_evaluation_protocol.py:362` | reportAttributeAccessIssue | Cannot access attribute "observation" for class "object" |
| 80 | `tests/test_evaluation_protocol.py:362` | reportAttributeAccessIssue | Cannot access attribute "observation" for class "object" |
| 81 | `tests/test_evaluation_protocol.py:363` | reportAttributeAccessIssue | Cannot access attribute "latent" for class "object" |
| 82 | `tests/test_evaluation_protocol.py:363` | reportAttributeAccessIssue | Cannot access attribute "latent" for class "object" |
| 83 | `tests/test_experiment_analysis.py:135` | reportArgumentType | Argument of type "object" cannot be assigned to parameter "observation" of type "ObservedSetPerformance" in function "reward_for_step" |
| 84 | `tests/test_learning_docs.py:365` | reportGeneralTypeIssues | Expected class but received "(*values: object, marks: MarkDecorator \| Collection[MarkDecorator \| Mark] = (), id: str \| _HiddenParam \| None = None) -> ParameterSet" |
| 85 | `tests/test_learning_docs.py:391` | reportGeneralTypeIssues | Expected class but received "(*values: object, marks: MarkDecorator \| Collection[MarkDecorator \| Mark] = (), id: str \| _HiddenParam \| None = None) -> ParameterSet" |
| 86 | `tests/test_learning_docs.py:702` | reportOptionalMemberAccess | "group" is not a known attribute of "None" |
| 87 | `tests/test_learning_examples.py:98` | reportOperatorIssue | Operator "+" not supported for types "float" and "float \| None" |
| 88 | `tests/test_package_boundaries.py:105` | reportOptionalOperand | Operator "+" not supported for "None" |
| 89 | `tests/test_package_boundaries.py:129` | reportOptionalOperand | Operator "+" not supported for "None" |
| 90 | `tests/test_reward.py:279` | reportArgumentType | Argument of type "int" cannot be assigned to parameter "patient_stopped_early" of type "bool" in function "make_transition" |
| 91 | `tests/test_reward.py:279` | reportArgumentType | Argument of type "int" cannot be assigned to parameter "safety_stop" of type "bool" in function "make_transition" |
| 92 | `tests/test_reward.py:471` | reportArgumentType | Argument of type "int" cannot be assigned to parameter "completed" of type "bool" in function "__init__" |
| 93 | `tests/test_reward.py:471` | reportArgumentType | Argument of type "int" cannot be assigned to parameter "early_termination" of type "bool" in function "__init__" |
| 94 | `tests/test_rule_baseline.py:122` | reportArgumentType | Argument of type "Literal[1]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 95 | `tests/test_rule_baseline.py:127` | reportArgumentType | Argument of type "Literal[1]" cannot be assigned to parameter "key" of type "str" in function "__getitem__" |
| 96 | `tests/test_simulated_patient.py:53` | reportOperatorIssue | Operator "<=" not supported for types "float" and "float \| None" |
| 97 | `tests/test_simulated_patient.py:53` | reportOptionalOperand | Operator "<=" not supported for "None" |
| 98 | `tests/test_simulated_patient.py:54` | reportOperatorIssue | Operator "<=" not supported for types "float" and "float \| None" |
| 99 | `tests/test_simulated_patient.py:54` | reportOptionalOperand | Operator "<=" not supported for "None" |
| 100 | `tests/test_simulated_patient.py:55` | reportOptionalOperand | Operator ">=" not supported for "None" |
| 101 | `tests/test_simulated_patient.py:174` | reportOptionalOperand | Operator ">=" not supported for "None" |
| 102 | `tests/test_training_runner.py:196` | reportAttributeAccessIssue | Cannot access attribute "required_repetitions" for class "object" |
| 103 | `tests/test_training_runner.py:231` | reportOptionalOperand | Operator "+" not supported for "None" |
| 104 | `tests/test_training_runner.py:257` | reportAttributeAccessIssue | Cannot access attribute "required_repetitions" for class "object" |

## Verbatim brief

# QA-001 — Static Type Checking, Bug Fixes and Quality Assurance

## 1. Project context

Milestone 2 has been completed, reviewed, committed and pushed successfully.

- Repository: SmartPhysioML
- Active branch: `backend-development`
- Saved checkpoint: `672be78`
- Baseline: 1751 passing tests
- Python: 3.11.9
- Environment: Windows, VS Code, `.venv`
- Pylance type checking mode: `basic`
- Pylance diagnostic mode: `workspace`

A workspace-wide Pylance scan revealed approximately 104 diagnostics across the project. Additional diagnostics were previously observed in the file-ownership hook.

Your task is to investigate and resolve these issues through a focused quality-assurance workflow.

This is a maintenance task, NOT a new development milestone.

## 2. Read the existing project context

Before making changes, read:

- `CLAUDE.md`
- `workflow/STATUS.md`
- `workflow/TASKS.md`
- `learning/CURRENT_STATE.md`
- `learning/MILESTONE_2_REPORT.md`
- Relevant sections of `learning/DEVELOPMENT_JOURNAL.md`

Do not reread every historical task report unless needed to understand a specific issue.

Verify the active branch, current commit and working-tree status.

Preserve `.codex/` and `AGENTS.md` as untracked files. Do not modify, delete or stage them.

## 3. Multi-agent workflow

Create `workflow/tasks/QA-001/` with:

- `TASK.md`
- `PLAN.md`
- `IMPLEMENTATION.md`
- `REVIEW.md`

Follow the existing ownership rules and agent workflow.

Use the agents efficiently:

- Planner: focused diagnosis and repair plan.
- Developer: implementation of approved fixes.
- Reviewer: independent verification and regression review.
- Orchestrator: coordination, status tracking and final report.

Prefer Sonnet for routine planning, implementation and review. Use Opus only for genuinely complex issues that require deeper reasoning.

Do not launch duplicate agents or unnecessarily large review cycles.

Do not bypass file-ownership restrictions through shell commands.

## 4. Establish a reproducible baseline

Before modifying any code:

1. Verify that the full existing pytest suite passes.
2. Identify the currently installed static-analysis tools.
3. Run workspace-wide static type checking equivalent to Pylance basic mode.
4. Record the analyzer version, configuration, exact command, diagnostic count, affected files and diagnostic categories.

Prefer Pyright if it is already available.

If no suitable command-line analyzer is installed, request permission before installing it as a development-only tool. Do not add a runtime dependency.

Do not claim that Pylance itself was verified if only Pyright was executed. Explain any differences between their reported diagnostics.

The previous Pylance count is a reference, not an authoritative current count. Rediscover the actual diagnostics.

## 5. Known diagnostic locations

Investigate all diagnostics across the workspace, including but not limited to the following.

### Backend

`backend/core/difficulty.py`

- Comparisons between values inferred as `object`.
- Numeric comparisons involving incorrectly inferred types.
- Conversion of `object` to `float` without sufficient type narrowing.
- Previously reported lines: 132, 172, 175, 176.

### Experiments

`experiments/analysis.py`

- NumPy ndarray passed to `bootstrap_ci`, whose declared parameter expects a sequence.

`experiments/demo_simulation.py`

- Integer values passed to boolean parameters in `make_transition`.

`experiments/run_experiments.py`

- Optional `planning_steps` passed to a parameter requiring `int`.
- Optional `model_kind` passed to a non-optional parameter.
- Optional numeric values passed to `math.fsum`.

`experiments/svg_plot.py`

- Assignment of `list[float | None]` to `list[float]`.
- Optional numeric values passed to coordinate-conversion functions.

`experiments/train_agent.py`

- Incorrectly inferred callable signatures involving `planning_steps` and `model_kind`.

### Infrastructure and scripts

`.claude/hooks/enforce_file_ownership.py`

- `sys.stderr.reconfigure()` is not guaranteed by the declared `TextIO` interface.
- Preserve UTF-8 behavior and fail-closed ownership enforcement.
- Preserve compatibility with Windows paths containing Hebrew characters.

`scripts/extract_docx_text.py`

- Calling `splitlines()` on a potentially missing value.

### Tests and independent reviewer tests

Inspect all tests, especially:

- `tests/review/test_dev003_independent.py`
- `tests/review/test_dev004_independent.py`
- `tests/review/test_dev005_independent.py`
- `tests/review/test_dev007_independent.py`
- `tests/review/test_dev008_independent.py`
- `tests/test_evaluation_protocol.py`
- `tests/test_experiment_analysis.py`
- `tests/test_learning_docs.py`
- `tests/test_learning_examples.py`
- `tests/test_package_boundaries.py`
- `tests/test_reward.py`
- `tests/test_rule_baseline.py`
- `tests/test_simulated_patient.py`

Known categories include:

- Incorrectly inferred tuple lengths.
- Protocol incompatibilities in test doubles.
- Overly broad `object` annotations.
- Optional values used without sufficient type narrowing.
- Incorrectly inferred dictionary and collection types.
- Arithmetic operations involving `object` or `None`.
- NumPy overload mismatches.
- Incorrect function-call signatures.
- Missing or incorrectly inferred class attributes.
- Incorrect use of `pytest.param` as a type.
- Optional regular-expression matches.
- Boolean parameters receiving integers.
- Dyna-Q-specific attributes accessed through a Q-Learning type.

Line numbers may have changed. Inspect the actual source rather than assuming the historical locations are still exact.

Do not limit the repair scope to this list. Discover any additional diagnostics in the project.

## 6. Classify issues before fixing them

For every diagnostic or group sharing the same root cause, classify it as:

- Genuine runtime bug.
- Missing or incorrect type annotation.
- Missing type narrowing.
- Incorrect interface or protocol declaration.
- Incorrectly typed test fixture or test double.
- Intentional invalid input in a negative test.
- Analyzer limitation or justified false positive.

Do not treat all diagnostics as runtime bugs.

Fix shared root causes rather than applying repetitive patches to individual lines.

## 7. Implementation requirements

Use correct and readable Python typing practices where appropriate:

- Accurate type annotations.
- Explicit type narrowing.
- Appropriate `isinstance()` and `None` checks.
- Correct collection and tuple types.
- Protocols where structurally typed interfaces are genuinely intended.
- Correct callable signatures.
- NumPy-compatible annotations.
- Properly typed test fixtures.

Avoid unnecessary abstractions or architectural changes.

Strictly prohibited:

- Disabling Pylance or type checking.
- Changing from `basic` to `off`.
- Excluding problematic project files merely to hide diagnostics.
- Adding broad diagnostic suppressions.
- Replacing precise types with `Any` merely to silence errors.
- Adding unjustified casts or assertions.
- Deleting tests.
- Skipping or weakening tests.
- Changing expected results solely to make tests pass.
- Removing validation or safety checks.

A narrowly scoped diagnostic suppression is permitted only when genuinely necessary, such as a test deliberately passing an invalid type to verify runtime rejection.

Every such exception must identify the diagnostic, explain why it is intentional and be independently reviewed.

Preserve existing validation behavior. Do not silently convert invalid inputs into valid ones.

Reviewer-owned independent tests must remain independent. Changes to them require the appropriate ownership permissions and must not weaken their ability to detect regressions.

## 8. Protect the algorithms and scientific results

Do not change the mathematical behavior of:

- Model A.
- State and action spaces.
- Reward calculation.
- Q-Learning.
- Dyna-Q.
- Action masking.
- Safety constraints.
- Terminal and truncated episode handling.
- Synthetic patient simulation.
- Random seeds and random-number streams.
- Experimental evaluation protocols.
- Statistical analysis.

Preserve the following previously verified properties:

- Dyna-Q with zero planning steps is equivalent to Q-Learning.
- Learning updates use the action actually executed.
- Disallowed actions remain masked.
- Safety rules override agent decisions.
- Fixed-seed experiments remain reproducible.
- The existing experimental conclusions remain unchanged.

Specifically, do not modify the reward function to improve the reported results or remove its currently documented preference for easier difficulty.

That is an unresolved research question, not part of this QA task.

If a genuine bug requires changing mathematical behavior or experiment results, isolate it, document the evidence and request owner approval before making that change.

## 9. Regression verification

After implementing fixes:

Run the complete test suite using the existing virtual environment:

`.\.venv\Scripts\python.exe -m pytest -q`

The baseline is 1751 passing tests. All existing tests must remain valid.

Run syntax compilation:

`.\.venv\Scripts\python.exe -m compileall -q backend experiments tests scripts .claude/hooks`

Repeat the static-analysis scan using the same configuration as the baseline.

Compare before-and-after diagnostics.

Run relevant deterministic experiments before and after the fixes. Compare numerical results and deterministic CSV outputs where applicable.

Exclude inherently variable timing metadata from byte-for-byte comparisons and document such exclusions.

Verify:

- No regression in algorithm outputs.
- No regression in simulation behavior.
- No regression in safety enforcement.
- No weakening of negative tests.
- No regression in file-ownership restrictions.
- No unnecessary dependency changes.
- No accidental changes outside the authorized scope.

Add regression tests only when they demonstrate a meaningful behavior or protect against a real bug. Do not inflate the test count unnecessarily.

## 10. Privacy and repository checks

The repository has already been pushed to GitHub.

Inspect the previously flagged files for genuine secrets, personal paths, credentials and sensitive information:

- `learning/MORNING_REPORT.md`
- `tests/test_learning_docs.py`
- `workflow/STATUS.md`
- `workflow/tasks/DEV-006/REVIEW.md`
- `workflow/tasks/DEV-007/REVIEW.md`
- `workflow/tasks/DOC-001/IMPLEMENTATION.md`
- `workflow/tasks/EDU-002/PLAN.md`

Distinguish harmless mentions of words such as "password" and "secret" from actual sensitive values.

Inspect the published commit range for accidentally committed sensitive material, including any tracked content under `references/`.

Do not print sensitive values into the report or conversation.

If a real credential or sensitive document is found, immediately notify the owner with its location and recommended remediation. Do not rewrite Git history or force-push without explicit approval.

Keep personal information, reference documents, extracted private material, patient data, `.venv`, and generated caches out of new commits.

## 11. Mermaid verification

Milestone 2 included Mermaid diagrams that passed structural checks but were not rendered.

If a suitable renderer is already available, verify that the existing diagrams render successfully.

If rendering is unavailable:

- Do not install unnecessary dependencies automatically.
- Record the limitation.
- Provide a concise list of diagrams requiring manual preview.

Do not claim successful rendering based solely on structural checks.

Keep this secondary check separate from the static-analysis fixes.

## 12. Independent reviewer approval

The reviewer must independently examine:

- The original diagnostics.
- The repair plan.
- The actual code changes.
- Any diagnostic suppressions.
- Any modified independent tests.
- Before-and-after static-analysis results.
- Full regression results.
- Evidence of preserved algorithm behavior.
- Git and privacy findings.

Allow no more than two normal correction cycles.

If significant issues remain after Cycle 2, stop and report the blockers instead of expanding the task indefinitely.

## 13. Documentation and development journal

Update the existing project documentation only where affected.

Maintain:

- `learning/DEVELOPMENT_JOURNAL.md`
- `learning/CURRENT_STATE.md`
- `workflow/STATUS.md`
- `workflow/TASKS.md`

Add a concise QA-001 journal entry explaining in Hebrew:

- What static type checking is.
- Why all runtime tests could pass while Pylance still reported errors.
- What categories of issues were found.
- How the issues were fixed.
- Examples of representative code changes.
- How to repeat the static-analysis checks.
- What limitations or unresolved issues remain.

If source-code excerpts or file references in existing learning materials become outdated due to QA fixes, update them and rerun their validation tests.

## 14. Final report

Create `learning/QA_001_REPORT.md` in Hebrew.

Include:

- Initial diagnostic count.
- Final diagnostic count.
- Number of diagnostics resolved.
- Remaining intentional diagnostics or justified exceptions.
- Genuine bugs discovered.
- Type-only fixes.
- Files changed.
- Representative before-and-after examples.
- Tests before and after.
- Regression verification results.
- Experiment equivalence results.
- Privacy findings.
- Mermaid verification status.
- Reviewer verdict.
- Remaining limitations.
- Recommended next step.
- Exact Git status.

The target is zero unexplained static-analysis errors under basic mode, not zero errors achieved through suppression.

## 15. Git and stopping conditions

Work only on `backend-development`.

The saved checkpoint `672be78` must remain recoverable.

Do not:

- Commit automatically.
- Push automatically.
- Merge into `main`.
- Open a pull request.
- Force-push.
- Rewrite history.
- Start Milestone 3.
- Implement frontend, MediaPipe, database or API functionality.
- Approve pending research or clinical decisions.

After completing QA-001, stop and present the final report to the owner in Hebrew.

Wait for explicit approval before committing or pushing any fixes.

Begin QA-001 now.
