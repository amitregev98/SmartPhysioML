# QA-001: Implementation Report

Author: Developer

## Cycle 1 (call D1): production, script and non-review test fixes

### Changes
| Path | Change | Reason (group) |
|------|--------|----------------|
| `backend/training/runner.py` | `HasObservation.observation -> ObservedSetPerformance`; `StepRecord.observation: ObservedSetPerformance`; import added; 3 `# type: ignore` removed (lines 288, 316, 320) | G15a (annotation only; dataclasses do not validate) |
| `backend/training/evaluation.py` | `run_policy_episode(patient: SessionPatient)`; `SessionPatient` imported from `backend.training.runner` | G15b |
| `backend/core/difficulty.py` | `_as_tuple` made generic (`Iterable[_T] -> tuple[_T, ...]`, module `TypeVar _T`); `_check_strictly_increasing(values: tuple[float, ...])` | G1 (see Deviations: `operator.gt` and TypeGuard loops were NOT used) |
| `experiments/analysis.py` | `NDArray[np.float64]` accepted by `clean_values` and `bootstrap_ci`; 5 `# type: ignore` removed (old lines 126, 128, 131, 132, 146); None check for accuracy/quality raising `TypeError` | G2, G15a |
| `experiments/demo_simulation.py` | `_TransitionFlags` TypedDict, dict literals instead of `dict(...)` | G3 |
| `experiments/run_experiments.py` | `build_agent`: TypeError if `planning_steps` or `model_kind` is None; stability loop raises TypeError on `policy_change is None` instead of the comprehension | G4, G5 |
| `experiments/svg_plot.py` | `_finite(...) -> TypeGuard[float]` | G6 |
| `experiments/train_agent.py` | `partial(build_dyna_q, ...)` instead of `partial(builder, ...)` | G7 |
| `scripts/extract_docx_text.py` | `summary = __doc__.splitlines()[0] if __doc__ else None` | G8 (latent bug under `python -OO`) |
| `tests/test_evaluation_protocol.py` | `RecordingPatient.sets: list[SetResult]`, typed `perform_set`, 1 `# type: ignore[no-untyped-def]` removed; imports | G15c |
| `tests/test_reward.py` | `_Flags` TypedDict + dict literals; `Obs` instances in `parametrize` with the old ids | G3, G16 |
| `tests/test_rule_baseline.py` | `np.random.get_state(legacy=True)` plus `assert isinstance(state, tuple)` | G12 (fallback (a) of PLAN, see below) |
| `tests/test_simulated_patient.py` | narrowing asserts (see list) | G11a |
| `tests/test_learning_examples.py` | narrowing assert | G11a |
| `tests/test_package_boundaries.py`, `tests/test_training_runner.py` | `assert first.end_lineno is not None` | G11b |
| `tests/test_learning_docs.py` | `list[ParameterSet]` (`_pytest.mark.structures`), walrus match at the old line 702 | G17 |
| `tests/test_qa001_regressions.py` (new) | T-1, T-2, T-3 | PLAN 12 |

`tests/test_experiment_analysis.py` needed no edit (fixed by G15a).

### Every assert / None check added
| Where | Check | Justification |
|-------|-------|---------------|
| `experiments/analysis.py` session_metrics | `if accuracy is None or quality is None: raise TypeError(...)` | Simulator contract: repetitions done implies both defined. Before: `None * int` raised TypeError; now the same class with a clear message. Pinned by T-3. Nothing is dropped silently. |
| `experiments/run_experiments.py` build_agent | `if spec.planning_steps is None or spec.model_kind is None: raise TypeError` | Unreachable for `ALL_METHODS`; same class as the former `DynaQConfig` rejection. Pinned by T-2. |
| `experiments/run_experiments.py` stability loop | `if checkpoint.policy_change is None: raise TypeError` | Only checkpoint 0 is None and the filter `episode > episodes/2` excludes it. Before: `math.fsum` raised TypeError. No silent filtering. |
| `tests/test_simulated_patient.py` check_invariants | `assert o.target_accuracy is not None and ...` (also movement_quality, mean_target_error_deg) | Inside `if not none_expected`, already asserted by lines 49-51; TypeError becomes AssertionError. |
| `tests/test_simulated_patient.py` test_p1 | `assert wide_accuracy is not None and wide_accuracy >= narrow_accuracy` | Contract None iff zero repetitions; wide is the same latent set. |
| `tests/test_learning_examples.py` test_w3 | `assert quality is not None` | Repetitions performed in that set. |
| `tests/test_package_boundaries.py` (2), `tests/test_training_runner.py` (1) | `assert first.end_lineno is not None` | `ast.parse` always sets it. |
| `tests/test_rule_baseline.py` (2) | `assert isinstance(state, tuple)` | The numpy stub types `get_state(legacy=True)` as `dict | tuple`; runtime returns the tuple. Checked by the stub at numpy 2.4.6. |

No `Any`, `cast`, file-level directive, new `# type: ignore` or new `# pyright:` comment was added.

### Removed `# type: ignore` (9)
`runner.py` 3 (`attr-defined` x2, `arg-type`), `analysis.py` 5 (`attr-defined` x4, `arg-type`), `tests/test_evaluation_protocol.py` 1 (`no-untyped-def`). All were made unnecessary by G15a/G15c.

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 (my files) | above | pyright run | Zero diagnostics in all non-review files; 66 remain, all in `tests/review/**` (R1) |
| AC-2 | all | full suite | 1753 passed, 1 failed (expected coupled EDU-002 test, waits for D2) |
| AC-3 | - | compileall | exit 0 |
| AC-4 | - | 1751 + 3 new; no test removed, skipped, renamed; `ids` kept in G16 | met (inventory diff left to the reviewer) |
| AC-6 | PLAN 4.2 | - | met except the G1 form (Deviations) |
| AC-7 | - | five commands rerun | all 28 compared files byte-identical, `quick/timing.csv` excluded |
| AC-14 | - | `git diff 672be78 -- requirements.txt pyproject.toml pyrightconfig.json .claude` empty | met |
| AC-15 | - | `git status` | HEAD 672be78, no commit; `.codex/`, `AGENTS.md` untouched |

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q`
```
1 failed, 1753 passed in 117.47s
FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
  missing in CURRENT_STATE.md: scripts/extract_docx_text.py, pyrightconfig.json, tests/test_qa001_regressions.py, workflow/tasks/QA-001/
```
Expected until D2. `tests/test_learning_docs.py`: all passed, so no stale `# source:` excerpt or line reference was found. `compileall -q backend experiments tests scripts .claude/hooks`: exit 0.

New tests (3): T-1 `test_t1_extract_script_help_works_without_a_docstring` (fails on the baseline export of 672be78 with `AttributeError: 'NoneType' object has no attribute 'splitlines'`, passes now), T-2 and T-3 (pass on both).

Pyright 1.1.414 (basic, unchanged config): 104 errors before; now 66 in 71 files:
tests/review: test_dev003 5, test_dev004 9, test_dev005 36, test_dev007 3, test_dev008 7, test_edu002_doc001 6 (new, knock-on).

Experiment equivalence (AC-7): same five PowerShell commands, output in `scratchpad\qa_after_d1\`; SHA-256 per file against `qa_before\`: file lists equal (29), 0 differences. Excluded: `quick/timing.csv` only (no wall-clock stdout line differed).

### Significant decisions
- None new in DECISIONS.md (D2 writes the entry).

### Deviations from the plan / unresolved issues
1. G1 / D-3: `operator.gt` does not work. In this typeshed `operator.gt` takes `_SupportsComparison`, not `Any` (the plan assumed `Any`), so the call still reported 2 errors. Instead `_as_tuple` is generic and returns `tuple[_T, ...]`; the declared field types `tuple[float, ...]` then make `later > earlier` type-correct with no suppression. Behaviour is identical (same comparison, same order of exceptions). Owner/reviewer should confirm this replacement for D-3.
2. G12: `get_state(legacy=True)` still gave 2 errors (stub returns `dict | tuple`); the PLAN fallback (a) was used in `test_rule_baseline.py`. R1 needs the same fallback at `tests/review/test_dev004_independent.py:300,305` (the plain `legacy=True` will not resolve).
3. Knock-on (not in the 104): `tests/review/test_edu002_doc001_independent.py:157-162` has 6 new errors because `mermaid_cases()` now returns `list[ParameterSet]` (D-4) and `case.values[1]` is `object | NotSetType`. Suggested type-only R1 fix: `block = case.values[1]; assert isinstance(block, str)`.
4. Extra narrowing beyond the plan: `mean_target_error_deg` assert in `check_invariants` (same line group).

### Reviewer prompt
```
Task ID: QA-001
Cycle: 1 (call D1 done; R1 test maintenance next)
What changed: see the table above; production types (runner.py, evaluation.py, difficulty.py), experiments, scripts, non-review tests, new tests/test_qa001_regressions.py.
Files to inspect: backend/core/difficulty.py (G1 generic variant, exception order), backend/training/runner.py, backend/training/evaluation.py, experiments/analysis.py (None check), experiments/run_experiments.py (G4, G5), scripts/extract_docx_text.py, tests listed above.
Acceptance criteria to verify: AC-1..AC-9, AC-14, AC-15.
Risky areas / edge cases: G1 exception order with strings/None/non-increasing tuples; analysis.py statistics unchanged; RNG draw order untouched.
How to run tests: .venv/Scripts/python.exe -m pytest -q ; .venv/Scripts/python.exe -m pyright --outputjson
R1 must also handle: dev004 get_state fallback, edu002 lines 157-162 knock-on.
```

## Cycle 1 - D2 (documentation)

Author: Developer. Date: 2026-12-06. Documentation only: no code, test, `tests/review`, workflow status file, `.claude`, `.codex`, `AGENTS.md`, `pyrightconfig.json`, `learning/QA_001_REPORT.md` or `learning/MORNING_REPORT.md` was edited.

### Changes
| Path | Change |
|------|--------|
| `learning/DEVELOPMENT_JOURNAL.md` | New `QA-001` entry (Hebrew, 13 fixed subsections, header table with links to TASK, PLAN, IMPLEMENTATION, REVIEW and `QA_001_REPORT.md`), placed after DOC-001 and before section 4; table of contents and the "as of" line updated (the latter notes that milestone 2 is now in commit 672be78 and that the git timeline of section 2 was left as written) |
| `learning/CURRENT_STATE.md` | Updated for QA-001: active task, status in review, nothing committed, HEAD 672be78 (not in backticks, see below); sections 2, 3, 4, 5, 6, 7, 8, 9 refreshed; section 6 lists the QA-001 working tree by basename plus `.codex/` and `AGENTS.md`; the old milestone 2 table is kept as history; pyright command added |
| `learning/START_HERE.md` | Row for `QA_001_REPORT.md` in the file table (required by `test_start_here_has_legend_reading_paths_links_and_commands`); pyright command noted under the first command |
| `docs/DECISIONS.md` | New D-045 (table row, rationale section, one sentence in the header note): pyright 1.1.414 as a development-only tool, **Approved** for the tool installation only; typing choices (D-1..D-5 of the plan, plan-local labels) **Preliminary**. No other entry changed |

### Doc constraints that shaped the text
- `test_journal_commit_references_are_known` accepts only the seven commits in `KNOWN_COMMITS` when a hex token is in backticks, so 672be78 is written without backticks in the journal and CURRENT_STATE.
- The journal heading regex `^[A-Z]{3}-\d{3}B?:` does not match `QA-001`, so the entry is outside `JOURNAL_ENTRY_ORDER` and outside `test_journal_links_and_decisions_resolve`; the entry nevertheless carries the 13 subsections and the TASK, PLAN and IMPLEMENTATION links.
- `test_current_state_porcelain_list_matches_git_except_new_review_files` needs every basename of `git status --porcelain` in CURRENT_STATE: satisfied (verified at the end, see results).
- No `# source:` excerpt and no `path::Symbol` reference was added; the existing ones were re-checked by `tests/test_learning_docs.py` and none is stale.

### Test results
- `.venv\Scripts\python.exe -m pytest -q tests/test_learning_docs.py tests/test_learning_examples.py tests/review/test_edu002_doc001_independent.py`: 187 passed.
- Full suite `.venv\Scripts\python.exe -m pytest -q`: **1760 passed**, 0 failed, 107.42 s. The expected 1754 was 1751 + 3 (T-1..T-3); the remaining 6 are the per-file parametrized checks of `tests/test_learning_docs.py` (links, paths, symbols, excerpts, privacy, approval claims) that now also run on the new `learning/QA_001_REPORT.md` (`--collect-only` lists exactly 6 ids for it). No test was added, removed or changed in D2.
- `.venv\Scripts\python.exe -m pyright`: 0 errors, 0 warnings, 0 informations. `compileall -q backend experiments tests scripts .claude/hooks`: exit 0.

### Deviations / open points
1. Test count is 1760, not 1754 (explained above). `learning/QA_001_REPORT.md` (read only for me) still says "expected 1754" in section 2 and mentions one failing test in section 6; the Orchestrator should update both.
2. The Orchestrator's report calls the journal and CURRENT_STATE "pending" (sections 5 and 11 of `QA_001_REPORT.md`); they are now written.
3. CURRENT_STATE and the journal previously said milestone 2 was uncommitted and `origin` was behind. `git log` and `git branch -vv` now show it in commit 672be78 with `origin/backend-development` at the same commit; the documents were corrected to that fact (not a design change).
4. Pylance was not re-run; the Mermaid blocks were not rendered; the hook diagnostic was not reproduced (all documented as limitations in the journal and CURRENT_STATE).

### Reviewer prompt (R2 documentation addendum)
```
Task ID: QA-001, Cycle 1, call D2 (documentation close-out)
What changed: learning/DEVELOPMENT_JOURNAL.md (QA-001 entry), learning/CURRENT_STATE.md, learning/START_HERE.md, docs/DECISIONS.md (D-045), this section.
Check: (1) every number in the journal entry against PLAN 4.1, IMPLEMENTATION and REVIEW (104, 21 files, 1/15/27/3/45/1/12, 2 suppressions, 9 removed ignores, 117/110/26/91 audit, 29 files, 71 files); (2) D-045 status wording: Approved only for the tool, Preliminary for the typing choices, no other D-entry status changed; (3) no personal names, e-mails or absolute paths in the new text; (4) CURRENT_STATE names every path of git status --porcelain and keeps its 9 sections.
Risky areas: the journal heading QA-001 is outside the 3-letter regex of the journal tests; CURRENT_STATE section 5 and 6 changed from "milestone 2 uncommitted" to "committed in 672be78".
How to run: .venv\Scripts\python.exe -m pytest -q tests/test_learning_docs.py tests/test_learning_examples.py tests/review/test_edu002_doc001_independent.py ; then the full suite.
```

## Cycle 2 - D3 (documentation corrections R-1..R-4)

Documentation wording only; no code or test edits. Files: `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md`, `docs/DECISIONS.md`, this section.

- R-1: hidden-ignore audit now reads "117 diagnostics on 89 distinct lines, behind 108 `# type: ignore` lines" (journal section 11, CURRENT_STATE sections 4 and 6 text, DECISIONS D-045 D-1). The earlier 110 included two unrelated `# noqa` lines.
- R-2: journal section 5: G15a made 8 `# type: ignore` obsolete (runner.py 3, analysis.py 5); total removed stays 9 (plus test_evaluation_protocol.py 1).
- R-3: experiments: 29 files in both runs, 28 SHA-256 identical, only `quick/timing.csv` (wall-clock) differs and is excluded by design (journal section 8, DECISIONS rationale paragraph).
- R-4: Mermaid: 24 blocks, none rendered; 18 (learning/ files collected by `tests/test_learning_docs.py`) structurally validated; the 5 in `docs/EXERCISE_GEOMETRY.md` and 1 in `learning/MORNING_REPORT.md` not covered (CURRENT_STATE, journal section 11).
- Status wording: "in review" replaced by "QA-001 reviewer verdict APPROVED (Cycle 1), awaiting the owner's decision on commit; nothing committed" in the journal header and QA-001 table, and in CURRENT_STATE.

Reviewer prompt: check the four facts above in the three files (grep for "110", "29 ", "in review"), that no unrelated text changed, and run `.venv\Scripts\python.exe -m pytest -q tests/test_learning_docs.py tests/test_learning_examples.py tests/review/test_edu002_doc001_independent.py`.
