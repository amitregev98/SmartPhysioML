# QA-002: Plan

Author: Planner · Revision: 1 · Date: 2026-12-06

Scope: Milestone 3, Phase 1, historical `# type: ignore` suppressions. The planner has no shell, so every number below that comes from a tool run is taken from the Orchestrator's facts (HEAD 15925d3, pyright 1.1.414 basic: 0 errors, 1760 tests, audit 117 diagnostics on 89 lines behind 108 `# type: ignore` lines) and is marked "to be regenerated". Nothing here has been re-measured by the planner.

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/QA-002/TASK.md` (incl. verbatim brief, Phase 1 and general rules) | Yes | Phase 1 acceptance criteria quoted in section 2 |
| `CLAUDE.md` | Yes | Ownership table, coupled-test rule, no commit |
| `pyrightconfig.json` | Yes | basic mode, include `backend experiments tests scripts .claude/hooks`; must stay byte-identical |
| `workflow/tasks/QA-001/PLAN.md` sections 4.1-4.6, 5 | Yes | Method, group table style, ownership split D1 / R1 / D2 / R2, verification list |
| `workflow/tasks/QA-001/REVIEW.md` (verification section) | Not re-read in full | Precedent taken from QA-001 PLAN section 5 (same commands); Orchestrator to confirm no new QA-001 reviewer lesson is missing |
| `learning/QA_001_REPORT.md` section 7 | Yes | 117 / 89 / 108, 26 production, 91 tests |
| `docs/DECISIONS.md` D-045 | Yes | Tool Approved, typing choices Preliminary, D-1 defers these suppressions |
| `backend/rl/q_learning.py` (1-52, 195-255), `backend/rl/episode.py` (60-120), `backend/training/baselines.py` (35-70), `experiments/run_experiments.py` (455-580, 975-999), `backend/core/actions.py` `action_effect` | Yes | Production root causes, section 4 |
| `tests/**` suppression lines (all `type: ignore` lines outside `q_learning` listed by Grep; `test_q_learning.py` listed) | Yes (lines only, not full tests) | Test categories, section 4.3 |
| `workflow/templates/PLAN.md` | Yes | Structure |
| `references/extracted/project_specification.txt` | Not needed | Pure engineering-quality task, no requirement of the specification is involved |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Rediscover the count of diagnostics hidden by historical suppressions with the real repository and config | Brief Phase 1 "Objective" (TASK.md appendix) | Approved (owner brief 2026-12-06) |
| R-2 | Identify the purpose of each suppression and classify every diagnostic into the 7 categories (genuine runtime defect, incorrect annotation, missing narrowing, intentional invalid-input test, test-double or protocol mismatch, NumPy stub limitation, other analyzer limitation) | Brief Phase 1 "Requirements" | Approved |
| R-3 | Fix shared root causes, production and safety code first | same | Approved |
| R-4 | Keep every test and expected exception; no removal, weakening, skipping or rewriting of independent tests to silence a diagnostic | same | Approved |
| R-5 | No broad ignore, no unnecessary cast, no `Any`; narrow documented suppressions only when justified | same | Approved |
| R-6 | Preserve reward, Q-Learning, Dyna-Q (n=0 equivalence), masking, safety, simulator, seeds and recorded results; if a diagnostic needs a behaviour change, document and defer | Brief Phase 1 + TASK.md Restrictions | Approved |
| R-7 | Before-and-after diagnostic inventory; every remaining suppression classified and justified; independent reviewer approval; at most two correction cycles then record remaining limitations | Brief Phase 1 "Acceptance criteria" and general rules | Approved |
| R-8 | `learning/CURRENT_STATE.md` names every path of `git status --porcelain` (coupled test); journal entry for QA-002 | CLAUDE.md section 7; TASK.md Restrictions | Approved (process) |
| R-9 | Keep production edits to `backend/rl/q_learning.py` and `dyna_q.py` minimal because DEV-010 edits them next | Orchestrator handoff (scheduling) | Approved (scheduling) |
| R-10 | Typing design choices (TypeGuard, helpers) are engineering choices, recorded as Preliminary like D-045; no clinical content | `docs/DECISIONS.md` D-045 precedent | Preliminary |

## 3. Current state of the code
- 108 `# type: ignore[...]` comment lines remain, all blanket from pyright's point of view (pyright honours `# type: ignore` regardless of the bracket content; the bracket codes are mypy-style and meaningless to it). They hide 117 diagnostics on 89 lines (Orchestrator audit, to be regenerated). 108 - 89 = 19 comment lines hide nothing at all; candidates for "stale, remove" (the exact count comes from the stale-mode run in section 5). Note one comment line can hide several diagnostics, so the 19 is an estimate, not a fact.
- Production (26 diagnostics): `experiments/run_experiments.py` 16, `backend/rl/q_learning.py` 6, `backend/rl/episode.py` 3, `backend/training/baselines.py` 1. Tests: 91 (39 in review-owned files: dev007 4, dev005 3, dev002 2, dev003 1 = 10 diagnostics in `tests/review/`, the rest in developer-owned tests; 81 in developer-owned tests).
- Rules in the audit: reportArgumentType 95, reportOperatorIssue 8, reportAttributeAccessIssue 4, reportReturnType 3, reportOptionalSubscript 3, reportOptionalMemberAccess 2, reportIndexIssue 1, reportGeneralTypeIssues 1.
- From the suppression lines visible in `tests/` (section 4.3) most test diagnostics are deliberate invalid arguments inside `pytest.raises`, frozen-dataclass assignment tests, and untyped test doubles.
- `backend/rl` must import only stdlib and NumPy (enforced by `tests/test_smoke.py`); `typing.TypeGuard` is stdlib and allowed.

## 4. Design and implementation steps

### 4.1 Method for classification (applies to all 117 diagnostics)
1. Regenerate the inventory (section 5, step B4) from the unchanged HEAD 15925d3: one row per diagnostic with file, line, rule, message and the text of the suppression comment on that line. Identify the original purpose of the comment by (a) its bracket code, (b) the enclosing test or function, (c) `git log -L`/`git blame` on the line only if the purpose is not evident (the Developer may use read-only Git commands through the Orchestrator; if unavailable, write "purpose inferred from context").
2. Assign each diagnostic ONE category from the brief's 7 and ONE root-cause group (G-ids below, new numbering `Q1...`). Decision rules, in order:
   - **Genuine runtime defect**: only if a concrete input reaches a reachable path and raises or silently misbehaves. Needs a reproducer (test or REPL transcript). Expected count: 0 (QA-001 found none behind these comments; to be confirmed, not assumed). A genuine defect that needs a behaviour change is documented and deferred (R-6).
   - **Incorrect annotation**: the declared type is wrong or too wide (e.g. `object` where a narrower type is always true); fix at the declaration.
   - **Missing narrowing**: the code already guarantees the type at runtime (validator, filter, invariant) but the analyzer cannot see it; fix with a TypeGuard, a local narrowing helper or an explicit check that raises the SAME exception class as the old failure.
   - **Intentional invalid-input test**: the test passes a wrong type or value on purpose; the call is inside `pytest.raises` or checks a rejection.
   - **Test-double or protocol mismatch**: a fake or subclass deliberately or accidentally violates a protocol or base signature.
   - **NumPy stub limitation / other analyzer limitation**: the third-party stub or the checker is imprecise and the code is correct.
3. A diagnostic is reclassified from "intentional" to "annotation/narrowing" if a cheap, behaviour-preserving typed form exists (for example a fixture dict that is merely mis-inferred). Prefer the typed form (rule F-2 below).
4. Record the classification in the committed inventory (section 4.5), with a one-line evidence note per group (which test or code line proves it).

### 4.2 Fix preference rules (F-rules; the Developer and Reviewer apply them in this order)
- F-1 Fix the declaration at the shared root (annotation, TypeGuard, protocol). Production first.
- F-2 In tests, a typed form that keeps the test's meaning: narrow with `assert x is not None` (only where None would already have failed with TypeError or AttributeError), annotate a mis-inferred fixture, give a test double the real signature.
- F-3 Deliberate invalid input, deliberate protocol violation, immutability (frozen dataclass or read-only mapping) tests, and genuine stub limitations: keep the statement byte-for-byte and convert the blanket comment to a narrow, rule-specific Pyright comment with a mandatory category tag and reason:
  `# pyright: ignore[reportArgumentType]  # invalid-input: <what is wrong and why the call must stay>`
  Tags (fixed vocabulary, mirrors the brief): `invalid-input`, `test-double`, `numpy-stub`, `analyzer-limit`. Rules without a reason or tag are not allowed. The developer must confirm by running pyright that the trailing `# ...` text does not break the directive (pyright parses `pyright: ignore[...]` and ignores trailing text; unverified by the planner, so it must be proven by the normal pyright run reporting 0 and by the stale-mode run reporting 0 unnecessary ignores).
- F-4 Stale comments (hide no diagnostic): delete the comment only. Proven by the stale-mode run (section 5, B4b) and by the AST-identical check.
- F-5 Never: `Any`, `typing.cast`, `# type: ignore` (any form), file-level `# pyright:` directive, `# pyright: basic/strict` directive, `Optional`-widening of production parameters just to quiet a test, deleting an assertion, changing an expected exception or parametrize id, changing seeds or RNG draw order.

Resulting end state (target): zero `# type: ignore` and zero suppressions in `backend/`, `experiments/`, `scripts/`, `.claude/`; only narrow tagged `# pyright: ignore[...]` in `tests/`, each classified. The final count is an output, not a promise; the planner estimates roughly 55-75 remaining (mostly invalid-input tests) but that is a guess to be replaced by the inventory.

### 4.3 Root-cause groups and fix designs
Line numbers refer to HEAD 15925d3 and are as reported by the Orchestrator; the Developer re-derives them from the regenerated inventory.

**Production**

| Group | Location (HEAD) | Rule(s) | Root cause | Category | Fix design | Behaviour change |
|-------|-----------------|---------|-----------|----------|-----------|------------------|
| Q1 | `backend/rl/q_learning.py` 226, 228, 233, 235 (6 diagnostics: `0 <= index < n` and `return index`) | reportOperatorIssue, reportReturnType | `_is_plain_int(value: object) -> bool` does not narrow `object` to `int` after the guard `if not _is_plain_int(index): raise TypeError` | Missing narrowing | Change only the return annotation of `_is_plain_int` (line 44) to `TypeGuard[int]` (`from typing import TypeGuard`); body unchanged. Remove the four comments. `dyna_q.py` imports this helper; the change narrows its two uses too; no edit there is expected. Fallback if TypeGuard cannot express "int and not bool" acceptably to the reviewer: a local `value = _plain_int(index)` helper returning `int`, raising the same TypeError. The inline `isinstance` copy is NOT allowed because `_is_plain_int` semantics (bool excluded) must not be duplicated | No. Exceptions, messages and checks identical. TypeGuard is annotation-only |
| Q2 | `backend/rl/episode.py` 86, 88 (3 diagnostics) | reportOperatorIssue | `_check_set_numbers(next_set_number: object, sets_per_session: object)` validates both in a loop over a tuple of `(name, value)`; narrowing is lost on the original variables | Missing narrowing | Replace the loop by a private helper `_require_int(name: str, value: object) -> int` that raises the same `TypeError(f"{name} must be an int, got {value!r}")` for non-int or bool, else returns the value; then `next_set_number = _require_int("next_set_number", next_set_number)` and the same for `sets_per_session` IN THAT ORDER (the old loop checks `next_set_number` first, then `sets_per_session`; both before any range check). Parameter annotations stay `object`. Remove the two comments | No: same messages, same order, same exceptions. Pinned by `tests/test_episode.py` (existing) |
| Q3 | `backend/training/baselines.py` 56 (1) | reportOptionalSubscript | `action_effect(a)` returns `tuple[Dimension, int] | None`; `[0]` unguarded | Missing narrowing | In `_check_order` replace the list comprehension by a loop: `effect = action_effect(action); if effect is None: raise TypeError(...)` then `dimensions.append(effect[0])`. The None path is unreachable: KEEP has `difficulty_direction == 0`, which fails the earlier `any(difficulty_direction(a) != direction ...)` check for `direction = +1/-1`. The old failure on None would have been `TypeError: 'NoneType' object is not subscriptable`; keep the exception class TypeError. Do not move or reorder the earlier checks | No for every reachable input (the earlier `ValueError` for KEEP is raised first and is unchanged) |
| Q4 | `experiments/run_experiments.py` (16 diagnostics, lines about 563, 620, 622, 626, 632, 645, 670, 722, 740, 833, 834 (x2 or more), 963, 991) | reportArgumentType, reportOperatorIssue | CSV-like rows are `dict[str, object]` (heterogeneous: strings, ints, floats, None, tuples; extended dynamically via `row.update({name: getattr(...)})` and `row.update(result.counters)`), so every numeric read needs `int()`/`float()`/`*` of `object` | Incorrect annotation / missing narrowing (row typing) | See design below | No: outputs must be byte-identical (section 5, B5) |

Q4 design (choose, in this order of preference; the Developer records the choice in IMPLEMENTATION.md):
1. **Typed accessors, rows stay dicts** (recommended). Add two small module-private helpers in `run_experiments.py`:
   - `_number(row: Mapping[str, object], key: str) -> float | int`-style accessors, or `_as_float(value: object) -> float` and `_as_int(value: object) -> int`. They accept exactly the types that actually occur (int, float, numpy numeric via `numbers.Real`, and bool where the old `float(bool)` or `int(bool)` worked) and raise `TypeError` otherwise. The old code called `int(...)`/`float(...)` directly on the cell, so for every value that occurs in the pipeline the result is numerically identical. The Developer must first show by a scratch instrumented run (or by reading `RUN_METRIC_COLUMNS`, counters and summary rows) which concrete Python types appear in each cell, because `int("7")` and `float("1.5")` would have worked and numpy integers are not `int` subclasses. If any cell can hold a numeric string, the accessor must keep accepting it (document why) or the call site keeps `float(...)` on a narrowed `str | int | float` value.
   - Use them at the call sites: `int(r["overrides_total"])` -> `_as_int(r["overrides_total"])`; `r["planning_steps"] * r["real_steps"]` -> `_as_int(...) * _as_int(...)` (inside the dyna filter both are ints); `float(r["mean_difficulty_index"])` and the others likewise. The `replicate_values` append (line about 563) keeps appending exactly what it appended, after a narrowing check `cell is None or isinstance(cell, (int, float))` (bool already converted); a value outside that set raises `TypeError` instead of being appended silently (unreachable today; same class of choice as D-2 in QA-001, recorded as Preliminary).
2. **TypedDict rows**: rejected as the first choice. There are about 35 keys, some added dynamically (`getattr`, `counters`), the CSV writer relies on dict order and `write_csv` treats unknown columns; a TypedDict would touch the output code and risk column order.
3. **Dataclass rows**: rejected (changes the CSV writing contract).
4. **Fallback** for any single call site where options 1 would alter behaviour (for example a lazily evaluated generator): keep the statement and use the narrow `# pyright: ignore[...]  # analyzer-limit: ...` (production suppressions are acceptable only as a documented limitation, at most 2, listed in the inventory; the target is zero).

Line 991 (`replace(config, **changes)` with `changes: dict[str, object]`): replace the dict by explicit keyword arguments with identical values: `profiles = tuple(name for name in PROFILE_NAMES if name in args.profiles) if args.profiles else config.profiles` then `config = replace(config, master_seed=args.seed, include_all_model=args.include_all_model, safety=args.safety, svg=not args.no_svg, profiles=profiles)`. Replacing with an unchanged `profiles` field is a no-op, so the resulting config is identical. If `safety` is a `Literal` type and `args.safety` is `Any` from argparse there is no diagnostic; if there is one, narrow with the existing choices tuple, not a cast.

**Tests (developer-owned, `tests/*.py`; 81 diagnostics) and review-owned (`tests/review/**`, 10 diagnostics)**

Classification below is from the visible suppression lines and is PRELIMINARY; the regenerated inventory decides.

| Group | Files (HEAD line refs) | Expected category | Fix |
|-------|------------------------|-------------------|-----|
| T1 invalid arguments in `pytest.raises` | `test_q_learning` (19: lines 178-256), `test_dyna_q` 76-104, `test_difficulty` 46, 65, 104, 117, 184, `test_spaces` 59-96, `test_transitions` 135, 150, `test_episode` 90, 100, `test_actions` 51, `test_safety` 122, 165, `test_reward` 359-369, `test_rule_baseline` 160, 170, `test_simulated_patient` 293-302, `test_training_runner` 426, 487, `test_evaluation_protocol` 418, review `test_dev002` 48, 50, 97, `test_dev003` 159, `test_dev005` 233, 261, 263, `test_dev007` 454-471 | Intentional invalid-input test | F-3: keep the statement, convert to `# pyright: ignore[reportArgumentType]  # invalid-input: <reason>`. A reason may be shared in wording per group, but must be present on every line. Exception: lines where the argument comes from an untyped `@pytest.mark.parametrize` parameter or a `**dict` that is mis-inferred and the fixture can be typed (for example `make(**{flag: 1})`, `DifficultyConfig(**values)`, `evaluate_policy(..., **kwargs)`, `QLearningConfig(alpha, ...)`) are first tried under F-2 (annotate the fixture dict as `dict[str, object]` does NOT help, because unpacking `object` is also flagged; so only F-3 where no typed form exists) |
| T2 frozen or read-only mutation tests | `test_difficulty` 31, 87, 163, `test_patient_profiles` 46 | Intentional invalid-input test (assignment to frozen dataclass or read-only mapping, expects FrozenInstanceError or TypeError) | F-3 with `[reportAttributeAccessIssue]` or `[reportIndexIssue]` (the real rule from the inventory) and tag `invalid-input` |
| T3 Optional results of `action_effect` and ElementTree `find` | `test_rule_baseline` 52, 53, `test_transitions` 44, `test_svg_plot` 28, 37 | Missing narrowing | F-2: bind to a local and `assert effect is not None` (or `assert element is not None`) before use. None would previously have raised TypeError or AttributeError; the assert fails in exactly the same cases. Check in `test_transitions` that KEEP is not part of the loop before narrowing (if KEEP is included, the existing `# type: ignore[misc]` hid an unpacking of None that the test must already avoid; read the test first) |
| T4 test doubles | `test_safety` 40 (returns a wrong type on purpose), `test_dyna_q` 303, 311, `test_training_runner` 113, 116, `test_evaluation_protocol` 219, 223, `test_train_agent_demo` 103, review hook test (`test_review_hook_fail_closed_cycle2` 125, `override`) | Test-double or protocol mismatch, or stale | `test_safety:40`: F-3 `[reportReturnType]` tag `test-double` (deliberate violation, as S-1 in QA-001). Subclass doubles with `*args, **kwargs`: F-2 first (give the double the parent's explicit parameter list and pass them on; behaviour identical), else F-3 `test-double`. Untyped-def codes (`no-untyped-def`) and `override`/`attr-defined` comments that hide nothing: F-4 delete. `test_train_agent_demo:103` read first: if `streams.exploration` is a legitimate attribute the diagnostic may be a stale mismatch |
| T5 stale comments | about 19 lines (e.g. `no-untyped-def` on `def` lines in `test_experiment_analysis` 347, `test_svg_plot` 93, `test_training_runner` 432, `test_evaluation_protocol` 219/223, `test_review_hook_fail_closed_cycle2` 125) | none (hide nothing) | F-4: delete comment; proven by stale-mode run |
| T6 NumPy stub | `test_rule_baseline` 122-127 (QA-001 G12 residue) if any ignore remains | NumPy stub limitation | F-3 tag `numpy-stub`, only if the regenerated inventory shows it |
| T7 others (`test_actions` 46 `set(effects) == expected`, `test_reward` 359) | Inventory decides | Developer reads the line and its diagnostic message and applies F-1 to F-3 |

Review-owned residue (R1): `tests/review/test_dev002_independent.py`, `test_dev003_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py` (10 diagnostics) plus `test_review_hook_fail_closed_cycle2.py:125` if stale-mode proves it stale (see decision O-2). Only type-only edits.

### 4.4 Behaviour invariants and expected mathematical behaviour
No formula changes. For every production edit the exception class, the message text, the check order and the successful result are unchanged for every reachable input; unreachable-`None` paths still raise `TypeError` (as D-2 of QA-001). Q-Learning update `Q <- Q + alpha*(y - Q)`, Dyna-Q planning (n=0 equivalent to Q-Learning), masking, safety gate, simulator draws, seeds and experiment CSV/SVG outputs are untouched; `backend/rl/q_learning.py` gets exactly: one import, one return annotation, four comments removed, and nothing else.

### 4.5 Artifact: before/after inventory (committed-safe)
- File: `docs/QA_002_SUPPRESSION_INVENTORY.md` (developer-owned `docs/**`). It contains: (1) method and the exact commands of section 5 (using `<repo>` and `<scratch>` placeholders, no personal or absolute paths, no usernames); (2) totals before and after by area, rule, category; (3) the per-diagnostic table: `#`, file, line at 15925d3, rule, short message (no absolute paths), original suppression comment (code only), category (one of the 7), root-cause group, disposition (`fixed: annotation | fixed: narrowing | fixed: test typed | stale: removed | kept: narrow pyright ignore`), line after, tag; (4) the list of remaining suppressions with justification (one row per remaining line, tag, reason); (5) deferred or documented limitations.
- Row count must equal the regenerated audit total (expected 117, to be regenerated). The sum of dispositions equals the total. After columns come from the suppression-stripped audit (section 5, B7/A3), so each remaining suppression is matched 1:1 with a diagnostic.
- Why docs and not IMPLEMENTATION.md: it is long-lived evidence for the final report and the defence; IMPLEMENTATION.md links to it and carries only the per-cycle summary.
- Paths in the document are repo-relative; no `C:\Users`, no owner folder names, no scratch paths (the privacy check in AC-14 greps for these patterns by count).

### 4.6 Policy test (new, small)
`tests/test_type_suppression_policy.py` (developer, written in D2 after R1, because before R1 the review files still contain `type: ignore`). Uses `tokenize` COMMENT tokens (not raw text, so strings are not matched) over `*.py` under `backend experiments scripts tests .claude/hooks`:
- no comment contains `type: ignore` (any form);
- in `backend/`, `experiments/`, `scripts/`, `.claude/`: no `pyright: ignore` (unless the final inventory documents a production limitation, then the test allows exactly the documented file and count);
- every `pyright: ignore` comment has a bracketed rule list (`pyright: ignore[rule, ...]`), no bare `pyright: ignore`;
- every one has the trailing `# <tag>: <non-empty reason>` with tag in `invalid-input`, `test-double`, `numpy-stub`, `analyzer-limit`;
- the file contains no file-level `# pyright:` directive other than `ignore[...]` on a code line.
The test file itself must not trip its own rules (build the patterns with `re` and avoid the literal directive text in comments; use tokenization). One positive and one negative unit test of the checker function on sample source strings. It is a meta-test: it does not weaken any existing test and adds 2-3 tests. Decision O-1.

### 4.7 Ownership split and order of calls
| Area | Who | Files |
|------|-----|-------|
| Production | developer D1 | `backend/rl/q_learning.py`, `backend/rl/episode.py`, `backend/training/baselines.py`, `experiments/run_experiments.py` |
| Non-review tests | developer D1 | `tests/test_*.py` listed in 4.3 |
| Review tests | reviewer R1 (test-maintenance role) | `tests/review/test_dev002_independent.py`, `test_dev003_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, and `test_review_hook_fail_closed_cycle2.py` only for stale comment removal (O-2) |
| Inventory, policy test, docs, journal, CURRENT_STATE, DECISIONS entry | developer D2 | `docs/QA_002_SUPPRESSION_INVENTORY.md`, `tests/test_type_suppression_policy.py`, `docs/DECISIONS.md` (new row and rationale), `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md`, `workflow/tasks/QA-002/IMPLEMENTATION.md` |
| Status, baseline artifacts, task records | Orchestrator | `workflow/STATUS.md`, `workflow/TASKS.md`, `TASK.md`, DECISIONS approval status |

Order:
0. **Orchestrator baseline (before any code change)**, section 5, B1-B6. Writes scratch `audit_tool.py` and `summarize.py` per section 5.1 and passes their paths.
1. **D1 (developer, Sonnet)**: production fixes Q1-Q4, developer-owned tests, IMPLEMENTATION.md "Cycle 1", draft inventory rows for its scope in IMPLEMENTATION.md (a table; D2 moves it into docs). Runs full suite, pyright normal, compileall, stale-mode audit; reports what remains in `tests/review/`.
2. **R1 (reviewer, test-maintenance, Sonnet)**: type-only edits to the review files per F-rules; writes `REVIEW.md` "Cycle 1 - test maintenance" with a table (diagnostic -> disposition -> new comment text). Does not touch any assertion, expected exception, parametrize id.
3. **Orchestrator**: reruns pyright normal and suite, stores `pyright_mid.json`.
4. **D2 (developer)**: inventory doc (before columns from `audit_before.json` via `summarize.py`, after columns from the suppression-stripped audit), policy test, DECISIONS entry (next free ID chosen by the Orchestrator, status Preliminary), journal entry, CURRENT_STATE.
5. **R2 (reviewer, fresh invocation, verification role)**: mechanical verification, section 5; writes `REVIEW.md` "Cycle 1 - verification" with a verdict.
6. `CHANGES_REQUIRED`: correction cycle 1 (D for its files, R-style call for review tests, then fresh R3). At most one more cycle (two total). If unresolved: stop, record the blocker and the justified remaining limitations, continue with Phase 2.

Independence: R2 did not write the edits and re-derives evidence (stripped audit, AST diff, experiment diffs, mutants) from commands rather than from the Developer's tables.

## 5. Verification protocol (all commands from the repository root; `<scratch>` is the Orchestrator's scratchpad directory, never inside the repo)
Windows PowerShell notation; in Bash use `.venv/Scripts/python.exe`.

### 5.1 Inventory regeneration recipe (the planner could not run it; the Orchestrator or Developer must)
Pyright rejects absolute `include` paths, so the audit runs on a scratch copy. Two helper scripts are written by the Orchestrator into `<scratch>` (not committed; the inventory document describes the method, not the scripts), each stdlib only:
- `audit_tool.py --repo <repo> --dest <dir> --mode {ignore-off, strip-all, stale}`: copies `backend experiments tests scripts .claude/hooks` (skip `__pycache__`) and `pyproject.toml` into `<dir>`; writes `<dir>/pyrightconfig.json` = `{"include": ["backend","experiments","tests","scripts",".claude/hooks"], "exclude": ["**/__pycache__"], "venvPath": "<repo>", "venv": ".venv", "pythonVersion": "3.11", "typeCheckingMode": "basic", ...}` plus, per mode:
  - `ignore-off`: `"enableTypeIgnoreComments": false` (pyright-ignore comments stay honoured; this is the QA-001 audit);
  - `strip-all`: tokenizes every copied `.py` file, removes from each COMMENT token only the `#`-separated segments that contain `type: ignore` or `pyright: ignore` (keeping every other character and every line number), and sets `"enableTypeIgnoreComments": false`. This makes ALL suppressed diagnostics visible, including those hidden by new narrow comments; its count after the fix must equal the number of remaining suppressed diagnostics in the inventory;
  - `stale`: no stripping, adds `"reportUnnecessaryTypeIgnoreComment": "error"` so pyright lists every suppression (type: ignore or pyright: ignore) that hides nothing.
- `summarize.py <pyright.json>`: prints total, per file, per rule, and one line per diagnostic as `file:line rule message` with repo-relative paths (strip the scratch prefix).
Run (from the scratch copy directory, so the relative includes resolve):
```
python <scratch>\audit_tool.py --repo <repo> --dest <scratch>\audit_before --mode ignore-off
cd <scratch>\audit_before
<repo>\.venv\Scripts\python.exe -m pyright --outputjson > <scratch>\qa2_before\audit_before.json
```
and the same for `--mode stale` (`stale_before.json`) and, after the fix, `--mode strip-all` (`audit_after.json`) and `--mode stale` (`stale_after.json`). Expectations to check, not to assume: `audit_before.json` shows 117 diagnostics on 89 lines (the QA-001 figure; if it differs, report the real number and continue with it, explaining the difference), `stale_before.json` lists the comments that hide nothing.

### 5.2 Orchestrator baseline (B1-B6), BEFORE D1 starts, saved under `<scratch>\qa2_before\`
- B1 `git rev-parse HEAD` (expect 15925d3...), `git status --porcelain > git_status_before.txt`.
- B2 `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` (expect 1760 passed, record skips/warnings) and `.venv\Scripts\python.exe -m pytest --collect-only -q -p no:cacheprovider > collect_before.txt` (node id list).
- B3 `.venv\Scripts\python.exe -m pyright --outputjson > pyright_before.json` (expect 0 errors, 0 warnings, 71 files incl. QA-001 count; record the file count).
- B4 `audit_before.json` (ignore-off) and `stale_before.json` (stale) per 5.1, with `summarize.py` text copies.
- B5 Experiment outputs at HEAD, same commands as QA-001, seed 2026, `<scratch>\qa2_before\`:
  - `python -m experiments.demo_simulation --seed 2026 > demo.txt`
  - `python -m experiments.reward_curves --seed 2026 > reward_curves.txt`
  - `python -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026 > q.txt`
  - `python -m experiments.train_agent --agent dyna-q --planning-steps 20 --profile intermediate --episodes 300 --seed 2026 > dyna20.txt`
  - `python -m experiments.run_experiments --quick --seed 2026 --out-dir <scratch>\qa2_before\quick > quick.txt`
  - extra branch coverage for `run_experiments.py` (because the 16 production edits sit in code that `--quick` alone may not reach): `python -m experiments.run_experiments --quick --seed 7 --profiles limited intermediate --include-all-model --safety level-range --out-dir <scratch>\qa2_before\quick2 > quick2.txt` and, if the `--no-svg` path differs, `... --no-svg ... quick3`.
  - `Get-FileHash -Algorithm SHA256` of every produced file to `hashes_before.txt`. Exclusions, named in advance: `timing.csv` and any stdout line holding wall-clock seconds (`... in N.N s`).
  - The full-size default experiment is NOT run (too long); this is a stated verification limit, covered instead by call-site coverage (below).
- B6 Do not commit; HEAD must remain 15925d3 for the whole task (all comparisons use `15925d3` explicitly, via `git show 15925d3:<path>` and `git diff 15925d3`).

### 5.3 Verification steps (D1 runs 1-5; R2 repeats all independently; the Orchestrator reruns 1-3 before closing)
1. **Full suite**: `.venv\Scripts\python.exe -m pytest -q`. Expect 1760 + new tests (policy test, helper tests, at most about 5), 0 failed, same skips and warnings policy. The coupled test requires `learning/CURRENT_STATE.md` to name every path of `git status --porcelain` (including `docs/QA_002_SUPPRESSION_INVENTORY.md`, the new tests, every changed test and production file, plus the existing untracked items).
2. **compileall**: `.venv\Scripts\python.exe -m compileall -q backend experiments tests scripts .claude/hooks` exit 0.
3. **Pyright normal**: `.venv\Scripts\python.exe -m pyright --outputjson > pyright_after.json`: errorCount 0, warningCount 0, same file count as B3 plus new files. `git diff 15925d3 -- pyrightconfig.json` empty.
4. **Stale-mode audit** (`stale_after.json`): 0 unnecessary suppression comments. Proves no useless ignore remains and that trailing reason text did not break a directive.
5. **Suppression-stripped audit** (`audit_after.json`, strip-all): the diagnostics listed equal exactly the remaining kept suppressions of the inventory (same count, each file:line:rule matched 1:1 to an inventory row, each row tagged). Also `Grep` for `type: ignore` in `backend experiments tests scripts .claude`: 0 hits except inside the policy test's own pattern if it is written literally (preferably 0).
6. **Test-id inventory**: `pytest --collect-only -q -p no:cacheprovider` after, versus `collect_before.txt`: every baseline node id present (no deletion, no renamed parametrize id, no new `skip`, `xfail`, `importorskip`); extra ids equal exactly the documented new tests. Also `git diff 15925d3 --stat -- tests` listing files changed.
7. **Annotation-stripped AST diff** (R2 scratch script; compares `ast.dump` of every changed `.py` at 15925d3 (`git show`) and now, after removing type annotations (arg, return, AnnAssign annotation) and comments, which are not in the AST anyway): residuals must be exactly the planned set. For tests: asserts added for narrowing (T3), helper-signature changes of doubles (T4), nothing else; conversions of comments produce zero AST residual. For production: `q_learning.py` residual = TypeGuard import only; `episode.py` = `_require_int` helper and two assignments; `baselines.py` = loop with None check; `run_experiments.py` = accessor helpers and call sites, `replace(...)` kwargs. Any other residual is a finding.
8. **Experiment equivalence**: after the change run the B5 commands into `<scratch>\qa2_after\` (same options, same seeds), compare file lists and SHA-256 hashes with `hashes_before.txt`; the only allowed differences are `timing.csv` and wall-clock stdout lines; remaining diff empty. Also: because `--quick` may not execute every edited `run_experiments.py` line, R2 runs a stdlib `trace` count (`python -m trace --count --missing -C <scratch>\trace -m experiments.run_experiments ...` or an equivalent `sys.settrace` line recorder) on the B5 commands and lists any edited line not executed; for those lines the evidence is a direct unit test of the accessor or a documented static argument.
9. **Protected-behaviour tests** (must pass; their diffs against 15925d3 must be comment/annotation-only or the listed narrowing asserts): `tests/test_safety.py`, `tests/test_transitions.py`, `tests/test_actions.py`, `tests/test_q_learning.py` (masking, executed action), `tests/test_dyna_q.py` (n=0 equivalence), `tests/test_spaces.py`, `tests/test_episode.py`, `tests/test_reward.py`, `tests/test_difficulty.py`, `tests/test_simulated_patient.py`. Their expected values, `pytest.raises` exception classes and parametrize lists are checked unchanged by the AST diff (exception classes appear in the AST, so a change shows as a residual).
10. **Mutation checks (R2, scratch copy of the repo trees, never the real tree)**: for the production edits, show the existing tests detect regressions: 
    - M1 `q_learning._check_state`: remove the bool exclusion (make `_is_plain_int` return `isinstance(value, int)`); `tests/test_q_learning.py` invalid-index tests must fail;
    - M2 `episode._require_int`: accept bool; `tests/test_episode.py` must fail;
    - M3 `episode`: swap the check order of the two arguments (check `sets_per_session` first); the existing order test (if any) must fail, otherwise report "order not pinned" as a finding for a characterization test;
    - M4 `baselines._check_order`: drop the None check; confirm the only observable effect is the unreachable path (no test failure is expected; report as documented, do not add a test unless D1 added one);
    - M5 `run_experiments`: change `_as_int` to truncate floats or accept str; the byte-for-byte experiment comparison must fail or a helper unit test must fail.
    For converted invalid-input tests: remove the guarded behaviour in `backend/rl/dyna_q.py` (accept a bool `planning_steps`) and show the converted test in `test_dyna_q.py` still fails, proving the conversion did not weaken it.
11. **Privacy of new artifacts**: counts only; the inventory and journal contain no `[A-Za-z]:\\Users`, `/home/`, `/Users/`, owner folder-name segments, e-mail addresses or scratch paths (`Grep` with `output_mode: count`).
12. **Git state**: `git status --porcelain`, `git diff --stat`, HEAD still 15925d3, `.codex/` and `AGENTS.md` untouched and untracked, no commit, no staged changes made by the agents; `git diff 15925d3 -- requirements.txt pyproject.toml pyrightconfig.json` empty.
13. **DEV-010 compatibility note** in IMPLEMENTATION.md: exact line range changed in `q_learning.py` and `dyna_q.py` (expected: `q_learning.py` only; `dyna_q.py` unchanged) so the next task starts from a stable base.

## 6. Risks and dependencies
- **Accessor semantics (Q4)**: if a cell holds a numpy integer, a bool or a numeric string, a too-strict accessor would raise where `int(...)`/`float(...)` succeeded. Mitigation: characterise the cell types first (instrumented scratch run), accept `numbers.Real` and bool, byte-for-byte comparison B5, trace coverage in step 8. The full default experiment is not rerun; residual risk is for rarely used cells (documented).
- **Reachable `None` in narrowed baselines/episode code**: low; unreachable paths are argued above and a TypeError remains.
- **Pyright directive parsing with trailing text**: unverified assumption, decided by steps 3 and 4.
- **Line-number drift** breaks `# source:` excerpts and `path:lines` references in `learning/` (checked by `tests/test_learning_docs.py`). Q1-Q4 edits move lines in `q_learning.py`, `episode.py`, `baselines.py`, `run_experiments.py`; D1/D2 run `tests/test_learning_docs.py` and update stale excerpts verbatim, never weakening the test.
- **Coupled test** on `learning/CURRENT_STATE.md` (must name every changed and new path); D1 and D2 update it each cycle.
- **Hook-ownership test file** `tests/review/test_review_hook_fail_closed_cycle2.py` was "not edited at all" in QA-001; touching it for a stale comment is a policy question (O-2).
- **Policy test self-matching** and false positives in comments inside strings; mitigated by `tokenize`.
- **Possible discovery of a genuine defect** hidden by an ignore: documented and deferred if the fix would change behaviour; not silently fixed.
- **Scheduling**: DEV-010 edits `q_learning.py`/`dyna_q.py` afterwards; QA-002 production edits there are 6 lines. QA-002 must finish and be reviewed first.
- **Windows Application Control** blocks `pyright.exe`; use `python -m pyright`. One scan is about 77 s; the audit scans take similar time each.
- **Model choice**: no Opus-level analysis required. The only judgement items are Q4 (accessor semantics) and the AST diff review; both are mechanical.

## 7. Decisions required
| ID | Question | Options | Planner recommendation | Type | Who |
|----|----------|---------|------------------------|------|-----|
| O-1 | Add `tests/test_type_suppression_policy.py` (meta-test enforcing "no `type: ignore`, only tagged narrow `pyright: ignore` in tests") and the tag vocabulary `invalid-input`, `test-double`, `numpy-stub`, `analyzer-limit` | (a) yes; (b) no, document only | (a): it makes "every remaining suppression classified and justified" mechanically checkable | architectural (process, low) | Orchestrator (routine reversible) |
| O-2 | Remove a stale `# type: ignore[override]` in `tests/review/test_review_hook_fail_closed_cycle2.py:125` if stale-mode proves it hides nothing (QA-001 kept hook tests untouched) | (a) remove (comment-only, AST-identical, hook tests rerun); (b) leave it and report as an unjustified remainder (conflicts with the brief) | (a) | architectural (process) | Orchestrator |
| O-3 | Next free decision ID for the QA-002 entry in `docs/DECISIONS.md` (other Milestone 3 tasks may also claim IDs) | Orchestrator assigns in the D2 handoff | status Preliminary, like D-045's typing choices | process | Orchestrator |
| O-4 | Accept that production unreachable-`None` paths raise `TypeError` (Q3, Q4 `replicate_values`), in the spirit of D-045 D-2 | (a) accept; (b) keep a narrow tagged pyright ignore at those lines | (a) | mathematical-adjacent (no formula change) | Owner review pending, recorded Preliminary |
| O-5 | Commit the audit helper script as `scripts/audit_type_suppressions.py` (repeatable for the final Phase 10 check) | (a) scratch only, method documented in the inventory; (b) commit with a small test | (a) for now; revisit at Phase 10 | architectural (scope) | Orchestrator |

No clinical decision is involved. If a fix would change reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds or results, stop: document in IMPLEMENTATION.md and defer to the owner.

## 8. Acceptance criteria
- AC-1: The inventory is regenerated from the unchanged HEAD with the documented recipe and published in `docs/QA_002_SUPPRESSION_INVENTORY.md`; its row count equals the regenerated total (expected 117 on 89 lines behind 108 comment lines; any difference is explained).
- AC-2: Every diagnostic row has one of the 7 categories, a root-cause group, a disposition and evidence; no row is "unknown". A genuine defect, if any, has a reproducer; otherwise the document states "none found" with the evidence.
- AC-3: Pyright 1.1.414 basic with the unchanged `pyrightconfig.json`: 0 errors, 0 warnings.
- AC-4: Zero `# type: ignore` comments remain anywhere under `backend experiments tests scripts .claude/hooks`.
- AC-5: No suppression of any kind remains in `backend/`, `experiments/`, `scripts/`, `.claude/` (all 26 production diagnostics fixed by typing), or, if a production limitation is genuinely unavoidable, at most 2 narrow tagged suppressions documented in the inventory and the DECISIONS entry.
- AC-6: Every remaining suppression is `# pyright: ignore[<rule>(s)]  # <tag>: <reason>` in `tests/`, and the strip-all audit lists exactly those diagnostics (1:1 with inventory rows). The policy test (if O-1 is accepted) enforces the form.
- AC-7: Stale-mode audit: 0 unnecessary suppressions.
- AC-8: Full suite passes, 0 failed, baseline 1760 plus only the documented new tests; coupled `CURRENT_STATE` test and `tests/test_learning_docs.py` pass.
- AC-9: Test-id inventory vs B2: no node id removed or renamed, no new skip, xfail or importorskip; no assertion deleted, no expected value or exception class changed (AST diff).
- AC-10: Annotation-stripped AST diff: production residuals exactly the planned set of section 5.3 step 7; `backend/rl/q_learning.py` residual is the TypeGuard import only; `dyna_q.py` unchanged; reward, safety, masking, simulator, Dyna-Q, transitions, spaces code untouched (`git diff 15925d3 --stat` shows no other production file).
- AC-11: Experiment equivalence: all B5 outputs byte-identical to the baseline except `timing.csv` and wall-clock lines; file lists equal; coverage of edited `run_experiments.py` lines by the runs or by unit tests documented.
- AC-12: Mutation checks M1-M5 and the converted-test mutant behave as stated in step 10, recorded by R2.
- AC-13: Independent reviewer R2 verdict `APPROVED` in `REVIEW.md`, produced by a fresh invocation separate from R1 and the developers. At most two correction cycles; otherwise the blocker and justified remaining limitations are recorded.
- AC-14: Privacy of new files: 0 personal-path, e-mail or secret-pattern hits (counts only).
- AC-15: Git: branch `backend-development`, HEAD unchanged, no commit or push, `.codex/` and `AGENTS.md` untouched; `requirements.txt`, `pyproject.toml`, `pyrightconfig.json` unchanged; no new dependency.
- AC-16: `learning/DEVELOPMENT_JOURNAL.md` has a short QA-002 entry (links to TASK, PLAN, IMPLEMENTATION; any cited D-0xx exists), `learning/CURRENT_STATE.md` names every changed or new path and the QA-002 status, DECISIONS entry present with status Preliminary. The large education pass stays with EDU-003.

## 9. Test strategy
- Existing 1760 tests are the regression net; none is edited except comments, narrowing asserts (T3) and test-double signatures (T4).
- New tests (small, only where meaningful): (a) policy test and its checker unit tests (D2); (b) unit tests for `_as_int`/`_as_float` accessors if introduced (accept int, float, bool, numpy numeric as the old code did; reject None and other types with TypeError); (c) a characterization test for `baselines._check_order` is NOT added because the path is unreachable; (d) no new tests for pure annotation changes.
- Independent reviewer evidence: R2 does not add persistent tests; it runs the scratch mutants, the AST diff and the experiment comparison, and asks the Orchestrator if it wants a persistent test.
- Parallel test design: no (single-file ownership per call, sequential D1, R1, D2, R2).

## 10. Deferred
- Reclassifying severity or switching Pyright to `standard`/`strict`, adding Pyright to CI or `requirements.txt`.
- Typed dataclass or TypedDict redesign of the experiment result rows (option 2/3 of Q4).
- Persistent audit script in `scripts/` (O-5).
- Any behaviour change found along the way (reward, Q-Learning, Dyna-Q, safety, results).
- Full education pass (EDU-003), DEV-010 persistence, everything in Phases 2-11.

## 11. Developer handoff prompt (call D1)
```
Task ID: QA-002 (Milestone 3 Phase 1: historical type suppressions), call D1 of D1/R1/D2/R2.
Role: developer. Branch backend-development; HEAD must remain 15925d3. No commit, push or staging. Do not touch .codex/ or AGENTS.md.

Input files (read first): workflow/tasks/QA-002/TASK.md (task record), workflow/tasks/QA-002/PLAN.md (this plan: sections 4.1-4.5, 5, 8), CLAUDE.md, pyrightconfig.json (do not edit), docs/DECISIONS.md D-045, learning/QA_001_REPORT.md section 7, and the baseline artifacts the Orchestrator gives you under <scratch>/qa2_before/ (audit_before.json, stale_before.json, summaries, collect_before.txt, hashes_before.txt) together with the paths of audit_tool.py and summarize.py.

Approved decisions: none beyond the Milestone 3 owner brief (Phase 1) and the QA-001 precedent D-045 (tool Approved; typing choices Preliminary). Typing choices you make are Preliminary. No clinical content.

Your scope (you own): backend/rl/q_learning.py, backend/rl/episode.py, backend/training/baselines.py, experiments/run_experiments.py, and the developer-owned test files tests/test_*.py that carry the suppressions (tests/test_q_learning.py, test_difficulty.py, test_dyna_q.py, test_rule_baseline.py, test_training_runner.py, test_reward.py, test_spaces.py, test_transitions.py, test_episode.py, test_safety.py, test_simulated_patient.py, test_svg_plot.py, test_actions.py, test_evaluation_protocol.py, test_patient_profiles.py, test_train_agent_demo.py, test_experiment_analysis.py), learning/CURRENT_STATE.md, workflow/tasks/QA-002/IMPLEMENTATION.md. You must NOT edit tests/review/** (reviewer-owned; R1 does it next), nor docs/QA_002_SUPPRESSION_INVENTORY.md and the policy test (D2), nor any other file.

Expected outputs:
1. Verify the baseline: run `.venv\Scripts\python.exe -m pytest -q` and `-m pyright` and confirm 1760 passed and 0 errors before editing. Re-derive the exact per-diagnostic list from audit_before.json via summarize.py; if the totals differ from 117 diagnostics / 89 lines / 108 comment lines, report the real numbers.
2. Production fixes (PLAN 4.3): Q1 (`_is_plain_int` -> TypeGuard[int] in q_learning.py, remove 4 comments; nothing else in that file), Q2 (`_require_int` helper in episode.py, same TypeError messages, same check order, then range checks), Q3 (baselines.py None check raising TypeError, earlier checks untouched), Q4 (run_experiments.py: typed accessors for object cells, explicit replace(...) kwargs). Before writing the Q4 accessors, characterise which concrete Python types occur in each cell (scratch instrumented run, nothing committed) and record the result in IMPLEMENTATION.md; accessors must accept exactly what int(...)/float(...) accepted for the values that occur. Remove all 26 production suppressions by typing. No Any, no cast, no new suppression of any kind in production (if one is truly unavoidable, stop and report it with the diagnostic message; do not add it).
3. Developer-owned tests (PLAN 4.2, 4.3 T1-T7): apply the F-rules in order. Deliberate invalid-input, frozen/read-only mutation and deliberate protocol-violation lines keep the statement byte-for-byte and get `# pyright: ignore[<rule>]  # <tag>: <reason>` with tag in {invalid-input, test-double, numpy-stub, analyzer-limit}; narrowing asserts only where None already caused the same failure; stale comments (hide nothing, per stale_before.json) are deleted. Never change an expected value, an exception class in pytest.raises, a parametrize id or seed; never delete, skip, weaken or rewrite a test; no `# type: ignore` may remain in files you own.
4. Run after your edits: full suite, `python -m compileall -q backend experiments tests scripts .claude/hooks`, pyright (expect 0 errors; remaining `type: ignore` in tests/review/** still hide their diagnostics until R1), the stale-mode audit for your files, tests/test_learning_docs.py and tests/review/test_edu002_doc001_independent.py (update stale `# source:` excerpts and line references verbatim, never weaken those tests). Keep learning/CURRENT_STATE.md naming the basename of every path in `git status --porcelain` (coupled test). Add unit tests only for new helpers (accessors).
5. IMPLEMENTATION.md "Cycle 1" containing: per-group summary of what changed and why; a table of every diagnostic in your scope (id from the inventory, file, line before, rule, category (one of the 7), group, disposition, new comment text); the exact line ranges changed in q_learning.py and dyna_q.py (for DEV-010); concrete cell-type findings for Q4; list of files changed; commands run with results; remaining items for R1 (every remaining diagnostic in tests/review/**) and anything deferred; any behaviour concern (stop and document, do not change behaviour).

Scope restrictions: no behaviour change to reward, Q-Learning, Dyna-Q (n=0 equivalence), masking, safety, simulator, seeds, results; no dependency change; no edit to pyrightconfig.json, requirements.txt, pyproject.toml; do not start the next task.

Acceptance criteria: PLAN section 8 AC-3, AC-5 (production), AC-8, AC-9, AC-10 for your files, AC-11 (the Orchestrator reruns B5; run at least demo_simulation and run_experiments --quick --seed 2026 into a scratch folder and compare with the baseline yourself), AC-15.

Instructions: follow CLAUDE.md conventions (type hints, docstrings, English). Use `.venv\Scripts\python.exe`. Scratch files go to the scratchpad directory, not the repo. Report honestly: files changed, tests run with counts, pyright result, what remains.
```

## 12. Reviewer handoff prompts

### 12a. R1: test-maintenance role (separate invocation, after D1)
```
Task ID: QA-002 call R1 (reviewer in test-maintenance role).
Input files: workflow/tasks/QA-002/PLAN.md (sections 4.2, 4.3, 4.7), workflow/tasks/QA-002/IMPLEMENTATION.md (Cycle 1, list for R1), baseline audit_before.json / stale_before.json summaries (paths from the Orchestrator).
You own for this call: tests/review/test_dev002_independent.py, test_dev003_independent.py, test_dev005_independent.py, test_dev007_independent.py, and tests/review/test_review_hook_fail_closed_cycle2.py ONLY to delete a comment that stale_before.json proves hides nothing (decision O-2, Orchestrator to confirm in the handoff), and workflow/tasks/QA-002/REVIEW.md.
Task: type-only edits. For each diagnostic or stale comment in those files: apply the F-rules (PLAN 4.2): F-4 delete stale comments; F-3 for deliberate invalid input or protocol violation: keep the statement byte-for-byte and replace the blanket comment by `# pyright: ignore[<rule>]  # <tag>: <reason>` (tags: invalid-input, test-double, numpy-stub, analyzer-limit); F-2 narrowing only if None already failed the same way. Never change an expected value, exception class, parametrize id, seed, or assertion; never delete, skip or weaken a test; no Any, cast, `# type: ignore`, file-level directive.
Run: full suite (expect all green), `python -m pyright` (0 errors), stale-mode audit for these files (0 stale), and show that no `type: ignore` remains in tests/review/. For each file confirm the annotation-stripped ast.dump is identical to 15925d3 (`git show 15925d3:<path>`), except any narrowing assert you added (list it).
Output: REVIEW.md section "Cycle 1 - test maintenance": table (file, line, rule, category, disposition, new comment), commands and results, AST-diff result. Do NOT issue a verdict for the task in this call.
Restrictions: no other file; no commit; do not bypass the ownership hook; HEAD must remain 15925d3.
```

### 12b. R2: independent verification (fresh invocation, after D2)
```
Task ID: QA-002 call R2 (reviewer, verification role; must be a different invocation from R1).
Input files: workflow/tasks/QA-002/TASK.md, PLAN.md (all, especially sections 5 and 8), IMPLEMENTATION.md, REVIEW.md "Cycle 1 - test maintenance", docs/QA_002_SUPPRESSION_INVENTORY.md, baseline artifacts under <scratch>/qa2_before/ and the helper scripts audit_tool.py and summarize.py (paths from the Orchestrator), CLAUDE.md.
You own for this call: workflow/tasks/QA-002/REVIEW.md ("Cycle 1 - verification" section; keep earlier sections), and scratch files in the scratchpad. Do not edit tests or source.
Task: verify independently, from commands, not from the developers' narrative. Execute PLAN section 5.3 steps 1-13: full suite, compileall, pyright normal (0/0), stale-mode audit (0 unnecessary), strip-all audit (diagnostics equal the inventory's remaining-suppression rows 1:1), grep for `type: ignore` (0), test-id inventory vs collect_before.txt (no id removed or renamed, no new skip/xfail/importorskip, extras = documented new tests), annotation-stripped AST diff of every changed .py against 15925d3 (residuals exactly the planned ones), experiment equivalence (B5 commands, SHA-256 comparison, exclusions only timing.csv and wall-clock lines) plus the trace coverage of edited run_experiments.py lines, protected tests unchanged apart from comments/narrowing/test-double signatures, mutants M1-M5 and the converted-test mutant on a scratch copy (never the real tree), privacy counts, git state, dependency/config unchanged. Check the inventory: row count equals audit_before total, categories use the 7 names, no `unknown`, every remaining suppression has a tag and a reason, classification judged for plausibility (spot-check at least 15 rows plus every production row), no personal paths. Check that no behaviour of reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds or results changed, and that exception classes and messages are preserved in Q1-Q3.
Output: REVIEW.md "Cycle 1 - verification" with a table AC-1..AC-16 (PASS/FAIL with evidence and the command used), findings by severity, and a verdict APPROVED, CHANGES_REQUIRED or BLOCKED. If CHANGES_REQUIRED, list exact fixes by file and owner (developer or reviewer-maintenance). Do not run git commit or push; HEAD must remain 15925d3.
```

### 12c. D2 (docs close-out, developer, after R1)
```
Task ID: QA-002 call D2. Role: developer. Inputs: PLAN.md sections 4.5, 4.6, 8; IMPLEMENTATION.md Cycle 1; REVIEW.md "Cycle 1 - test maintenance"; qa2_before and a fresh strip-all audit (`audit_after.json`) and stale audit produced by the Orchestrator (paths in the handoff); decision ID assigned by the Orchestrator.
Create/edit only: docs/QA_002_SUPPRESSION_INVENTORY.md (per PLAN 4.5, built from audit_before.json and the D1/R1 disposition tables; repo-relative paths only, no personal paths), tests/test_type_suppression_policy.py (PLAN 4.6, tokenize-based, if O-1 accepted), docs/DECISIONS.md (new row and a short rationale, status Preliminary), learning/DEVELOPMENT_JOURNAL.md (short QA-002 entry in Hebrew with English technical terms, links to workflow/tasks/QA-002/TASK.md, PLAN.md, IMPLEMENTATION.md; do not fabricate dates), learning/CURRENT_STATE.md (must name the basename of every path in `git status --porcelain`, plus the QA-002 status), IMPLEMENTATION.md "Cycle 2 / docs" section.
Run the full suite, pyright, compileall, tests/test_learning_docs.py. The inventory row count must equal the audit_before total and the after-columns must match the strip-all audit exactly. Do not change production code or other tests; report any mismatch instead.
```
