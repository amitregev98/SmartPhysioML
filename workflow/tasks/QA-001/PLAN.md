# QA-001: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Maintenance task (static type checking, bug fixes, QA). The verbatim owner brief at the end of `workflow/tasks/QA-001/TASK.md` is binding. Section numbers "brief §N" refer to it.

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/QA-001/TASK.md` (incl. Appendix A, verbatim brief) | yes | Baseline: pyright 1.1.414, basic, 104 errors in 21 files |
| `pyrightconfig.json` | yes | include backend, experiments, tests, scripts, .claude/hooks; exclude caches, .venv, results, references; py 3.11; basic |
| `CLAUDE.md`, `.claude/hooks/enforce_file_ownership.py` | yes | Ownership table; hook is fail-closed |
| `backend/core/difficulty.py`, `backend/rl/episode.py` (`make_transition`), `backend/rl/dyna_q.py`, `backend/reward/set_reward.py`, `backend/safety/constraints.py`, `backend/simulation/patient.py`, `backend/training/{runner,evaluation}.py` | yes | Production types involved |
| `experiments/{analysis,demo_simulation,run_experiments,svg_plot,train_agent}.py`, `scripts/extract_docx_text.py` | yes | At the listed lines |
| All 14 test files of Appendix A | yes | At the listed lines, plus helper definitions |
| `tests/review/test_edu002_doc001_independent.py` (coupled test) | yes | See section 8 |
| `workflow/templates/PLAN.md` | yes | Structure of this file |
| `workflow/STATUS.md`, `workflow/TASKS.md`, `learning/*`, `docs/*`, `references/extracted/project_specification.txt` | not read | Not needed: no requirement of the specification is touched (see section 2) |

Note: the baseline JSON of pyright is not in the repository; Appendix A (104 entries) is the baseline of record.

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Zero unexplained basic-mode diagnostics; no suppression-driven zero | TASK.md brief §14 last paragraph | Approved (owner brief) |
| R-2 | Classify every diagnostic group into one of 7 categories before fixing | brief §6 | Approved |
| R-3 | No change to Model A, spaces, reward (incl. documented easy-bias), Q-Learning, Dyna-Q, masking, safety, terminal/truncated, simulator, seeds/streams, evaluation protocol, statistics | brief §8 | Approved |
| R-4 | Preserve: n=0 Dyna-Q equals Q-Learning, executed-action learning, masking, safety override, fixed-seed reproducibility | brief §8 | Approved |
| R-5 | Narrow suppression only for intentional invalid input in negative tests; each justified and reviewed | brief §7 | Approved |
| R-6 | Reviewer-owned tests change only by the reviewer, without weakening | TASK.md restrictions, brief §7 | Approved |
| R-7 | Verification: suite, compileall, same-config pyright, experiment equivalence | brief §9 | Approved |
| R-8 | Privacy checks of listed files and published range | brief §10 | Approved |
| R-9 | Mermaid: record limitation and list diagrams, do not claim rendering | brief §11 | Approved |
| R-10 | At most two correction cycles | brief §12 | Approved |
| R-11 | Journal (Hebrew), CURRENT_STATE, STATUS, TASKS, learning excerpts kept valid; `learning/QA_001_REPORT.md` in Hebrew | brief §13, §14 | Approved |
| R-12 | No commit, push, merge, PR; `.codex/` and `AGENTS.md` untouched | brief §15 | Approved |

No clinical value, reward value, difficulty value or Model B decision is touched by this plan.

## 3. Current state of the code
Pyright 1.1.414 (basic) reports 104 errors. Two facts change how the task must be read:

1. **Pyright honours `# type: ignore[...]` as a blanket line ignore** (the bracket code is ignored; default `enableTypeIgnoreComments=true`). The repository has about 120 `# type: ignore` / `# noqa` comments (backend 12, `experiments/analysis.py` 5, `experiments/run_experiments.py` 13, about 90 in tests). So 104 is a count NET of already-suppressed lines. This is itself a QA finding (hidden diagnostics), handled in section 4.4 and Decision D-1.
2. Most of the 104 errors come from a few imprecise declarations, not from 104 independent defects:
   - `StepRecord.observation: object` and `HasObservation.observation -> object` in `backend/training/runner.py`.
   - `run_policy_episode(patient: SyntheticPatient)` in `backend/training/evaluation.py`, while the sibling `run_episode` correctly uses the `SessionPatient` protocol.
   - The test double `Obs` in `tests/review/test_dev005_independent.py` with every field annotated `object` (32 errors plus 4 from a star-argument).
   - An unannotated protocol-violating test double `_Fixed`.
   - `dict(...)` literals inferred as `dict[str, int]` and then unpacked into `bool` parameters.
   - numpy stubs: `np.random.get_state()` with no argument is typed as `dict[str, Any]` while runtime returns the legacy tuple.

No evidence of a defect in a protected algorithm was found. One latent edge-case defect exists (G8).

## 4. Design and implementation steps

### 4.1 Diagnosis table (104 diagnostics, 20 groups; counts add up to 104)
Appendix A numbers (#) in the second column. "Runtime change" = does the fix change what the program does.

| Group | # (count) | Files:lines | Rule | Root cause | Classification (brief §6) | Evidence | Runtime change |
|-------|-----------|-------------|------|------------|---------------------------|----------|----------------|
| G1 | 1-4 (4) | `backend/core/difficulty.py:132,172,175,176` | reportOperatorIssue, reportArgumentType | `_as_tuple` returns `tuple[object, ...]`; `_is_plain_int` and `_is_finite_positive_real` return plain `bool`, so type narrowing is lost; the strictly-increasing check is deliberately run before type validation on untrusted values | Missing type narrowing | Values are unvalidated external input: at runtime they can be int, float, bool, str, None, numpy scalars. Exception order (TypeError from comparison vs ValueError) is pinned by existing `tests/test_difficulty.py`; must be preserved | No (behaviour-preserving) |
| G2 | 5 (1) | `experiments/analysis.py:330` | reportArgumentType | `bootstrap_ci` and `clean_values` declare `Sequence[float \| None]` but `summarize` passes the ndarray returned by `clean_values` | Missing or incorrect type annotation | `clean_values` iterates the array and rebuilds the same float64 array (no RNG involved); numerics identical | No |
| G3 | 6,7,90,91 (4) | `experiments/demo_simulation.py:123`; `tests/test_reward.py:279` | reportArgumentType | `dict(next_set_number=2, patient_stopped_early=False, ...)` is inferred `dict[str, int]`, then `**flags` feeds `bool` parameters | Missing or incorrect type annotation (collection inference) | Real values are `int` and `bool` exactly as intended; `make_transition` raises TypeError for non-bool (`backend/rl/episode.py:111-113`) so a wrong type would fail at runtime | No |
| G4 | 8,9 (2) | `experiments/run_experiments.py:316` | reportArgumentType | `MethodSpec.planning_steps` and `model_kind` are Optional; the dyna_q branch needs both | Missing type narrowing | Every `dyna_q*` entry of `ALL_METHODS` sets both; the None path is unreachable. If it were reached, `DynaQConfig.__post_init__` already raises TypeError (`dyna_q.py:59-65`) | Only unreachable path: keep TypeError |
| G5 | 10 (1) | `experiments/run_experiments.py:489` | reportArgumentType | `policy_change: float \| None`; list passed to `math.fsum` | Missing type narrowing | Only checkpoint 0 has `None` (`previous_policy is None`, lines 349, 360); the filter `c.episode > episodes/2` excludes episode 0 for `episodes >= 1`, so None is unreachable. Today a None would crash in `fsum` with TypeError | Only unreachable path: keep TypeError. Do NOT silently drop None (brief §7) |
| G6 | 11-13 (3) | `experiments/svg_plot.py:182,204` | reportAssignmentType, reportArgumentType | `_finite(value: object) -> bool` does not narrow `float \| None` to `float` | Missing or incorrect type annotation | The function already tests `isinstance` and `isfinite` | No |
| G7 | 14,15 (2) | `experiments/train_agent.py:318` | reportCallIssue | `functools.partial(builder, planning_steps=..., model_kind=...)` where `builder` has the registry type `AgentBuilder` (3 positional parameters only) | Incorrect interface or protocol declaration | Registry maps `"dyna-q"` to `build_dyna_q`, whose signature does accept the keywords | No |
| G8 | 16 (1) | `scripts/extract_docx_text.py:52` | reportOptionalMemberAccess | `__doc__` is `str \| None` | Genuine runtime bug (latent, low severity) | Under `python -OO` docstrings are stripped, `__doc__` is None, and `__doc__.splitlines()` raises AttributeError. Not reachable with the documented command (`-I`, no `-OO`) | Yes, only under `-OO`: now works instead of crashing |
| G9 | 17 (1) | `tests/review/test_dev003_independent.py:68` | reportArgumentType | helper `_ref_apply(levels: tuple[int, int, int])` receives `itertools.product` tuples (`tuple[int, ...]`) | Missing or incorrect type annotation | Body only does `list(levels)` | No |
| G10 | 18-21 (4) | `tests/review/test_dev003_independent.py:133,142,156,166` | reportArgumentType | Test double `_Fixed.permitted_actions` is unannotated; inferred return `object` violates `SafetyConstraint` protocol | Incorrectly typed test fixture or test double (the misbehaving return is intentional) | The double must return invalid values (list, None, frozenset with ints) to prove the gate fails closed (`test_gate_fails_closed_on_misbehaving_constraint`) | No |
| G11a | 22-24, 87, 96-101 (10) | `tests/review/test_dev004_independent.py:197,264`; `tests/test_learning_examples.py:98`; `tests/test_simulated_patient.py:53,54,55,174` | reportOptionalOperand, reportOperatorIssue | `SetObservation.target_accuracy` and `movement_quality` are `float \| None`, compared or added without narrowing | Missing type narrowing | Contract: None iff no repetition performed (`patient.py:85-87`); tests already assert that (e.g. `test_simulated_patient.py:49-51`). A None would currently raise TypeError, so an explicit assert fails in exactly the same cases | No (test failure type only: TypeError becomes AssertionError) |
| G11b | 88, 89, 103 (3) | `tests/test_package_boundaries.py:105,129`; `tests/test_training_runner.py:231` | reportOptionalOperand | `ast.Node.end_lineno` is `int \| None` | Missing type narrowing | `ast.parse` always sets `end_lineno` (Python 3.8+) | No |
| G11c | 67-69 (3) | `tests/review/test_dev007_independent.py:399,402` | reportOptionalMemberAccess, reportOptionalSubscript | `ModelOutcome.next_mask` is `np.ndarray \| None` by design (None iff terminal) | Missing type narrowing | Test is the non-terminal case, expects a read-only mask | No |
| G12 | 25-30, 94, 95 (8) | `tests/review/test_dev004_independent.py:306`; `tests/test_rule_baseline.py:122,127` | reportArgumentType | numpy stub: `np.random.get_state()` without argument resolves to the `legacy=False` overload (`dict[str, Any]`), while runtime default `legacy=True` returns a tuple | Analyzer limitation or justified false positive (imprecise third-party stub) | Messages show key type `str` for `[0]`, `[1]`, `[2:]`, consistent with the dict overload; tests pass at runtime | No: `legacy=True` is the runtime default |
| G13a | 31-38, 43-66 (32) | `tests/review/test_dev005_independent.py:72-89,142,263-382` | reportOperatorIssue, reportArgumentType, reportCallIssue | `Obs` dataclass has all seven fields typed `object`, so (a) it does not satisfy `ObservedSetPerformance`, (b) oracle arithmetic is on `object`, (c) `rng.uniform(base.target_accuracy, 1)` takes `object` | Incorrectly typed test fixture or test double | Valid observations are built from `int/bool/float/None`; the invalid-value cases reach `Obs` only through an untyped `dict` (`overrides: dict`, lines 328-340) | No |
| G13b | 39-42 (4) | `tests/review/test_dev005_independent.py:113,114` | reportCallIssue | `RewardConfig(*(generator of 4), ...)`: pyright cannot know the generator length | Analyzer limitation or justified false positive | Runtime call is correct (8 positional values) | No, provided the RNG draw order is kept |
| G14a | 70-72 (3) | `tests/review/test_dev008_independent.py:293,294` | reportArgumentType | helper `apply(...) -> tuple \| None` assigned back to `state`; `path` list inferred with literal tuple type | Missing type narrowing | Greedy policy only proposes allowed actions, so `apply` never returns None here | No |
| G14b | 73-75 (3) | `tests/review/test_dev008_independent.py:332,335,347` | reportAttributeAccessIssue | `train_mine` is unannotated and returns `QLearningAgent \| DynaQAgent`; test uses Dyna-Q-only attributes (`_planning_rng`, `observed_pairs`) | Incorrectly typed test fixture or test double | Test calls `train_mine("dyna_q_n5", ...)` | No |
| G14c | 76 (1) | `tests/review/test_dev008_independent.py:385` | reportArgumentType | Loop passes `True` and `1.0` to `profile_at_session(session_index: int)` | Intentional invalid input in a negative test | `pytest.raises((TypeError, ValueError))` | No (one justified suppression S-2) |
| G15a | 77, 83, 102, 104 (4) | `tests/test_evaluation_protocol.py:128`; `tests/test_experiment_analysis.py:135`; `tests/test_training_runner.py:196,257` | reportAttributeAccessIssue, reportArgumentType | **Production**: `StepRecord.observation: object` and `HasObservation.observation -> object` (`runner.py:121,147`) | Missing or incorrect type annotation | Root cause of also 3 existing `# type: ignore` in `runner.py` and 3 in `analysis.py` | No (annotation only; dataclasses do not validate) |
| G15b | 78 (1) | `tests/test_evaluation_protocol.py:356` | reportArgumentType | **Production**: `run_policy_episode(patient: SyntheticPatient)` while `run_episode` uses the `SessionPatient` protocol | Incorrect interface or protocol declaration | Function only calls `start_session` and `perform_set` | No |
| G15c | 79-82 (4) | `tests/test_evaluation_protocol.py:362,363` | reportAttributeAccessIssue | `RecordingPatient.sets: list[object]`; `perform_set` unannotated with `# type: ignore[no-untyped-def]` | Incorrectly typed test fixture or test double | It stores `SetResult` objects | No |
| G16 | 92, 93 (2) | `tests/test_reward.py:471` | reportArgumentType | `Obs(**{field: HUGE})`: dict of `int` unpacked into `bool` fields | Incorrectly typed test fixture or test double | `HUGE` goes only into float fields (`completion_time_s`, `target_accuracy`, `movement_quality`) | No |
| G17 | 84-86 (3) | `tests/test_learning_docs.py:365,391,702` | reportGeneralTypeIssues, reportOptionalMemberAccess | `list[pytest.param]` uses a function as a type; `re.match(...).group` on Optional | Missing or incorrect type annotation (84,85); Missing type narrowing (86) | `pytest.param` returns `ParameterSet`; the line 702 comprehension already filters with `if re.match(...)` | No |

Total: 4+1+4+2+1+3+2+1+1+4+10+3+3+8+32+4+3+3+1+4+1+4+2+3 = 104.

Genuine runtime bugs found: one latent (G8, `-OO` only). No bug in any protected algorithm. G4 and G5 are invariant-backed (unreachable) and handled so that no invalid input is silently accepted.

### 4.2 Fix design per group (minimal, shared root first)

**G15a (production, runner.py)**: one annotation fixes 4 test errors and makes 6 stale ignores removable.
```python
# before
class HasObservation(Protocol):
    @property
    def observation(self) -> object: ...
@dataclass(frozen=True)
class StepRecord:
    observation: object  # observable result of set t+1
# after (ObservedSetPerformance is already exported by backend.reward, already imported there)
from backend.reward import ObservedSetPerformance, RewardConfig, RewardOutcome, reward_for_step
    def observation(self) -> ObservedSetPerformance: ...
    observation: ObservedSetPerformance
```
Then remove, because they become unnecessary: `runner.py:288,316,320` and `analysis.py:126,128,146` `# type: ignore[...]`. For `analysis.py:131,132` (`target_accuracy * done`, `movement_quality * done`, now Optional operands once typed) narrow explicitly, keeping the original exception class:
```python
accuracy, quality = observation.target_accuracy, observation.movement_quality
if accuracy is None or quality is None:
    raise TypeError("a set with completed repetitions must have target_accuracy and movement_quality")
hits += round(accuracy * done); quality_parts.append(quality * done)
```
Behaviour: identical for every reachable log (`done > 0` implies both defined, simulator contract); a malformed log previously raised TypeError from `None * int` and still raises TypeError. Flag for Opus-level or owner glance? Not needed; it is a statistics module so the Reviewer must check the numeric equivalence (section 5).

**G15b (production, evaluation.py)**: `patient: SessionPatient` (import from `backend.training.runner`, same module family). Body untouched.

**G15c (test)**: `RecordingPatient.sets: list[SetResult]`, `def perform_set(self, settings: ExerciseSettings) -> SetResult:` and drop `# type: ignore[no-untyped-def]`.

**G1 (production, difficulty.py)**
```python
from typing import TypeGuard
import operator
def _is_plain_int(value: object) -> TypeGuard[int]: ...
def _is_finite_positive_real(value: object) -> TypeGuard[float]: ...
# line 132:  if not operator.gt(later, earlier):     # identical semantics to `later > earlier`
# lines 163-176: collect while validating
angle_values: list[float] = []
for value in angles:
    if not _is_finite_positive_real(value):
        raise ValueError(...)           # unchanged message
    angle_values.append(float(value))
...same for tolerances...
object.__setattr__(self, "target_angles_deg", tuple(angle_values))
```
Order of exceptions is unchanged (the strictly-increasing check still runs first, validation loops in the same order; `float()` of an already validated finite number cannot raise). `repetitions` loop gets TypeGuard narrowing only. Judgement call, Decision D-3: `operator.gt` is typed `(Any, Any)` in typeshed, so the checker stops at that boundary. This is the least bad honest option because the comparison IS the validation of untrusted input. Alternative: one `# pyright: ignore[reportOperatorIssue]` on line 132 with the same justification. Planner recommends `operator.gt`; the owner picks.

**G2**: `from numpy.typing import NDArray`; `values: Sequence[float | None] | NDArray[np.float64]` on both `clean_values` and `bootstrap_ci`. No runtime change.

**G3**: use a `TypedDict` and dict literals (bidirectional inference; `dict(...)` calls are not inferred as TypedDict).
```python
class _Flags(TypedDict):
    next_set_number: int
    patient_stopped_early: bool
    safety_stop: bool
cases: tuple[tuple[str, _Flags], ...] = (("continue", {"next_set_number": 2, "patient_stopped_early": False, "safety_stop": False}), ...)
```
Same in `tests/test_reward.py` (`kinds: dict[RewardOutcome, _Flags]`). Values unchanged.

**G4 (run_experiments.py:316)**
```python
if spec.planning_steps is None or spec.model_kind is None:
    raise TypeError(f"method {spec.name!r} needs planning_steps and model_kind")
return build_dyna_q(n_states, NUMBER_OF_ACTIONS, streams, planning_steps=spec.planning_steps, model_kind=spec.model_kind)
```
Same exception class as the current `DynaQConfig` rejection. Callout: this is a None check, reachable only for a malformed `MethodSpec`.

**G5 (run_experiments.py:489)**: replace the comprehension by a loop that appends `c.policy_change` and raises `TypeError` on None (same class as the current `fsum` failure). Callout: do not use `is not None` filtering (silent drop).

**G6**: `from typing import TypeGuard`; `def _finite(value: object) -> TypeGuard[float]:`. Body unchanged.

**G7 (train_agent.py)**: bind the real function instead of the registry value:
```python
if args.agent == "dyna-q":
    model_kind = ...
    builder = partial(build_dyna_q, planning_steps=args.planning_steps, model_kind=model_kind)
```
Registry and `AgentBuilder` unchanged (`tests/test_train_agent_demo.py:98-105` adds an entry through the registry and keeps working). `AGENT_BUILDERS["dyna-q"]` is `build_dyna_q`, so the object called is the same.

**G8 (extract_docx_text.py)**
```python
summary = __doc__.splitlines()[0] if __doc__ else None
parser = argparse.ArgumentParser(description=summary)
```
Do not use `(__doc__ or "").splitlines()[0]` (IndexError on empty). Add regression test T-1 (section 8).

**G9**: `_ref_apply(levels: tuple[int, ...], ...)`.

**G10**: annotate the double, one suppression at the single deliberate violation (S-1):
```python
def permitted_actions(self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext) -> frozenset[Action]:
    # pyright: ignore below is deliberate: this double returns invalid values on purpose
    return self._result  # pyright: ignore[reportReturnType]
```
Justification text: "Deliberate protocol violation: the test feeds the gate lists, None and non-Action members to verify it fails closed with SafetyConfigurationError. Replacing the value by a valid one would remove the test." The class then satisfies the protocol at the 4 call sites without further edits (the other uses of `_Fixed` pass valid frozensets).

**G11a / G11b / G11c**: local variable plus `assert ... is not None` (message-free). Examples:
```python
quality = r.observation.movement_quality
assert quality is not None and 0.0 <= quality <= 1.0            # dev004:197
wide_acc = wide.observation.target_accuracy; narrow_acc = narrow.observation.target_accuracy
if narrow_acc is not None:
    assert wide_acc is not None and wide_acc >= narrow_acc       # dev004:264, sim patient:174
assert o.target_accuracy is not None and 0.0 <= o.target_accuracy <= 1.0   # sim patient:53-55
assert first.end_lineno is not None                              # ast sets it; before use
mask = o.next_mask; assert mask is not None                      # dev007:399
```
Each assert is justified (strengthens: None used to fail with TypeError, now fails with a clear AssertionError, same test outcome) and must be listed in IMPLEMENTATION/REVIEW. Do not use `or 0`, defaults or `# type: ignore`.

**G12**: `np.random.get_state(legacy=True)` at `dev004:300,305` and `test_rule_baseline.py:122,127`. Runtime: `legacy=True` is the default, so identical. Pyright must be re-run to confirm the overload resolves. If it does not (stub differs), fallback in this order: (a) `state = np.random.get_state(legacy=True); assert isinstance(state, tuple)`; (b) report to the Orchestrator. No suppression.

**G13a (test_dev005)**
- `Obs`: `required_repetitions: int = 5`, `completed_repetitions: int = 5`, `completed: bool = True`, `early_termination: bool = False`, `target_accuracy: float | None = 0.8`, `movement_quality: float | None = 0.7`, `completion_time_s: float = 25.0` (same types as `tests/test_reward.py::Obs`, which already satisfies the protocol). Defaults unchanged.
- Keep `overrides: dict` (bare) in `test_wrong_types_raise_type_error` so the invalid values still enter through an untyped dict; do not add suppressions there. If pyright objects after the change, report it instead of widening.
- `oracle`: after the change `parts: dict[str, float]` and `parts["missing"] = tuple(...)` becomes a NEW error. Make `oracle` return `tuple[dict[str, float], tuple[str, ...]]` and adapt its single call (line 143-147). Expect similar knock-on diagnostics; iterate with pyright until zero.
- Lines 367-371: draw into locals in the original order, then build `Obs`:
```python
accuracy, quality, seconds = float(rng.random()), float(rng.random()), float(rng.uniform(0, 20 * R))
base = Obs(R, R, True, False, accuracy, quality, seconds)
a2, q2 = float(rng.uniform(accuracy, 1)), float(rng.uniform(quality, 1))
```
The RNG stream must stay identical (see AC-9).

**G13b**: unpack explicitly, keeping the draw order (4 weights, bonus, penalty, time score):
```python
w_acc, w_qual, w_time, w_comp = (float(rng.uniform(0, 3)) for _ in range(4))
bonus = float(rng.uniform(0, 2)); penalty = float(rng.uniform(0, 10))
time_score = TimeScoreConfig(ok, ok + float(rng.uniform(0.01, 12)))
return RewardConfig(w_acc, w_qual, w_time, w_comp, bonus, penalty, time_score, challenge)
```

**G14a**: `state: tuple[int, ...] = START`, `path: list[tuple[int, ...]] = [START]`; `next_state = apply(...)`; `assert next_state is not None  # greedy policy only proposes allowed actions`; `state = next_state; path.append(state)`.
**G14b**: in `test_evaluation_is_frozen_spy_agent_and_generator_states` add `assert isinstance(agent, DynaQAgent)` after `train_mine("dyna_q_n5", ...)`. Annotate `train_mine(...) -> QLearningAgent`.
**G14c**: `profile_at_session(base, bad)  # pyright: ignore[reportArgumentType]` (S-2). Justification: "Negative test: True and 1.0 are deliberately not ints; the call must raise TypeError or ValueError."

**G16**: parametrize over `Obs` instances with `ids` equal to the old field names so node ids do not change:
```python
@pytest.mark.parametrize("obs", [Obs(completion_time_s=HUGE), Obs(target_accuracy=HUGE), Obs(movement_quality=HUGE)],
                         ids=["completion_time_s", "target_accuracy", "movement_quality"])
```
(`int` is accepted where `float` is declared.)

**G17**: `list[ParameterSet]` with `from _pytest.mark.structures import ParameterSet` (decision D-4, low impact; fallback `list[object]`, which `parametrize` accepts). Line 702: `numbers = [int(m.group(1)) for title in steps if (m := re.match(r"שלב (\d+):", title))]` (same filter, one match call).

### 4.3 Suppressions (complete list of new ones)
| ID | Location | Comment | Reason |
|----|----------|---------|--------|
| S-1 | `tests/review/test_dev003_independent.py`, `_Fixed.permitted_actions` return | `# pyright: ignore[reportReturnType]` | Deliberate protocol violation to test fail-closed gate |
| S-2 | `tests/review/test_dev008_independent.py:385` | `# pyright: ignore[reportArgumentType]` | Negative test passing bool and float as `session_index` |

If the owner picks the alternative in D-3: S-3 `backend/core/difficulty.py:132` `# pyright: ignore[reportOperatorIssue]`. No `Any`, no `cast`, no file-level `# pyright:` directive, no new `# type: ignore`. Each suppression carries an in-line reason comment.

### 4.4 Pre-existing `# type: ignore` comments (hidden diagnostics)
- Required: remove only the ones that the root-cause fixes make unnecessary (runner.py 3, analysis.py 5 incl. 126/128/131/132/146, and `test_evaluation_protocol.py:335`). The Developer lists each removal.
- Audit only, no mass fix: the Reviewer or Orchestrator runs pyright once with a scratch config that sets `"enableTypeIgnoreComments": false` (section 5, step 6) to count and classify the diagnostics that the remaining ~110 comments hide. The result goes to REVIEW.md and `learning/QA_001_REPORT.md` as "remaining limitations". Converting them is deferred (D-1).
- Note: `run_experiments.py:617` and similar sit on `dict[str, object]` rows; the same root cause as G15a but out of the authorised 104.

### 4.5 Hook assessment (`.claude/hooks/enforce_file_ownership.py:117`, `sys.stderr.reconfigure(...)`)
- Not reproduced: pyright 1.1.414 reports 0 diagnostics for the file in basic mode (TASK.md baseline). Pylance 2026.4.1 may bundle a newer typeshed or the owner may have seen it in a stricter mode; this is unverified.
- A guard such as `if isinstance(sys.stderr, io.TextIOWrapper)` is NOT recommended. `tests/review/test_review_hook_fail_closed_cycle2.py::test_review_c2_stderr_without_reconfigure_exits_2_without_raising` (line 149) pins that a stderr without `reconfigure` fails closed (exit 2) through the `main` exception handler; a guard would change that behaviour. It would also touch `.claude/**`, which only the Orchestrator may edit; the Developer is blocked.
- Plan: no change to the hook. Optional evidence (Orchestrator, scratch config in the scratchpad, not committed): run pyright on the hook file with `typeCheckingMode` `standard` and `strict` to see which rule flags it. If the owner still wants the Pylance message silenced, the only compliant remedy is a single `# pyright: ignore[reportAttributeAccessIssue]` on that line with the justification "stderr is a TextIOWrapper under Claude Code; absence of `reconfigure` deliberately fails closed (tested)", applied by the Orchestrator, then rerun the hook tests (`tests/review/test_review_workflow_infrastructure.py`, `tests/review/test_review_hook_fail_closed_cycle2.py`) and re-sync the `# source:` excerpt at `learning/DEVELOPMENT_JOURNAL.md:160` if the excerpt covers that line. Decision D-5.

### 4.6 Ownership split and order of calls (critical)
The hook gives `tests/review/**` and `REVIEW.md` only to `reviewer`. 60 of 104 diagnostics (G9, G10, G11a part, G11c, G12 part, G13a/b, G14) live there. Developer edits to `tests/review/**` through Bash are forbidden (WORKFLOW rule: do not bypass ownership). Split:

| Area | Who | Files |
|------|-----|-------|
| Production and scripts | developer | `backend/core/difficulty.py`, `backend/training/runner.py`, `backend/training/evaluation.py`, `experiments/{analysis,demo_simulation,run_experiments,svg_plot,train_agent}.py`, `scripts/extract_docx_text.py` |
| Non-review tests | developer | `tests/test_{evaluation_protocol,experiment_analysis,learning_docs,learning_examples,package_boundaries,reward,rule_baseline,simulated_patient,training_runner}.py`, new regression tests |
| Review tests (type-only) | reviewer in test-maintenance role | `tests/review/test_dev003_independent.py`, `test_dev004_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py` |
| Docs and journal | developer | `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md`, `learning/` excerpts, `docs/DECISIONS.md` entry, optional README section |
| Status, report, Mermaid list, `learning/QA_001_REPORT.md` | Orchestrator | `workflow/STATUS.md`, `workflow/TASKS.md`, report |

Order of calls:
1. **D1 (developer, Sonnet)**: all production, script and non-review test fixes; characterization tests; `IMPLEMENTATION.md` Cycle 1; runs the full suite and pyright; reports which review-test diagnostics remain and any knock-on diagnostics it expects from the production change (it may run pyright, which is read-only).
2. **R1 (reviewer, test-maintenance role, Sonnet)**: edits only `tests/review/**` per section 4.2, type-only. Writes `REVIEW.md` "Cycle 1 - test maintenance" with the diff summary. It must not change any expected value, parametrize id, or remove an assertion.
3. **Orchestrator**: runs pyright and the full suite, saves `pyright_after.json`, creates `learning/QA_001_REPORT.md` as a draft (the file must exist before D2 because of the coupled test, section 8), runs the privacy plan (section 6) and the Mermaid list (section 7), or delegates both to R2.
4. **D2 (developer)**: documentation close-out (journal, CURRENT_STATE, excerpts, DECISIONS entry) using the real numbers, and corrections to its own scope if R1 or the Orchestrator found issues.
5. **R2 (reviewer, separate fresh invocation, verification role)**: independent verification with the mechanical evidence of AC-8 to AC-12; writes `REVIEW.md` "Cycle 1 - verification" with a verdict `APPROVED` / `CHANGES_REQUIRED` / `BLOCKED`. R2 must not edit tests; it only writes REVIEW.md.
6. If `CHANGES_REQUIRED`: Correction cycle 1 (developer for its scope, R1-style call for tests/review), then fresh R3 verification. Then one more cycle at most (limit two). If still unresolved, stop and report blockers.

Independence is kept because (a) R2 is a separate invocation that did not write the edits, (b) R2 re-derives the evidence mechanically (annotation-stripped AST diff, mutants, original-tree comparison), not from the R1 narrative.

## 5. Verification protocol (brief §9; all commands from the repository root)
All paths are examples for Windows; use `.venv/Scripts/python.exe` in Bash or `.venv\Scripts\python.exe` in PowerShell. Scratch files go to the Orchestrator-provided scratchpad directory, never into the repository.

1. **Full suite**: `.venv\Scripts\python.exe -m pytest -q`. Baseline 1751 at the clean checkpoint. With `pyrightconfig.json` present, the working-tree-coupled test `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files` fails until `learning/CURRENT_STATE.md` names the changed paths (section 8). Expected final: all pass, count = 1751 + number of new tests (T-1..T-3 at most, so 1754), 0 failed, same skip count as baseline.
2. **compileall**: `.venv\Scripts\python.exe -m compileall -q backend experiments tests scripts .claude/hooks` exit 0.
3. **Pyright, same config**: `.venv\Scripts\python.exe -m pyright --outputjson > <scratch>\pyright_after.json`. Expect `errorCount` 0, `warningCount` 0. Confirm `pyrightconfig.json` is byte-identical to the 8-line config in TASK.md (no edits).
4. **Per-file before/after**: group `generalDiagnostics` by file from `pyright_after.json` and compare with Appendix A (21 files, counts 4,1,2,3,3,2,1,5,9,36,3,7,6,1,3,1,2,4,2,6,3 = 104). After: every file 0, plus no diagnostics in files that had none (no new ones). Report a table.
5. **Suppression diff**: `git diff 672be78 -U0 -- backend experiments scripts tests | grep -E "^\+.*(type: ignore|pyright:|noqa|Any\b|cast\()"` must show only S-1, S-2 (or S-3). Count of `type: ignore` must not increase; list the removed ones.
6. **Hidden diagnostics audit (informational)**: scratch config `<scratch>\pyright_audit.json` with absolute `include` paths to the repo folders, `venvPath` and `venv` set to the repo `.venv`, `typeCheckingMode` basic, `enableTypeIgnoreComments` false; run `.venv\Scripts\python.exe -m pyright -p <scratch>\pyright_audit.json --outputjson`. Record counts per file and rule; none of them is fixed in this task.
7. **Test inventory**: `pytest --collect-only -q` after, versus the same command in a scratch export of the checkpoint (`git archive 672be78 backend experiments tests scripts pyproject.toml | tar -x -C <scratch>\base`; run with `-p no:cacheprovider` from that directory). After set must contain every baseline node id (no deletions, no renamed parametrize ids, no new skip, xfail or `importorskip`); extra ids must equal the documented new tests.
8. **Type-only proof for changed tests and production**: for each changed `.py` file the Reviewer compares `ast.dump` of old and new versions after stripping annotations, `# type: ignore` and `assert`-only additions, with a scratch script, and lists all residual differences. Residuals must be exactly the changes in section 4.2 (new locals, narrowing asserts, `legacy=True`, `operator.gt`, TypeGuards, loops of G1, G4, G5). Any other residual is a finding.
9. **Experiment equivalence** (seed 2026; outputs to scratch, not `results/`). The Orchestrator's baseline is the `qa_before/` folder named in TASK.md (the Orchestrator gives the path in the handoff). After-fix commands:
   - `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026 > after\demo.txt`
   - `.venv\Scripts\python.exe -m experiments.reward_curves --seed 2026 > after\reward_curves.txt`
   - `.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026 > after\q.txt`
   - `.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 20 --profile intermediate --episodes 300 --seed 2026 > after\dyna20.txt`
   - `.venv\Scripts\python.exe -m experiments.run_experiments --quick --seed 2026 --out-dir after\quick > after\quick.txt`
   Compare with the baseline byte for byte (`fc /b` or `git diff --no-index --stat`, or SHA-256 per file). Exclusions: `timing.csv` and any stdout line holding wall-clock seconds; each exclusion is named in the report and the remaining diff must be empty. The file list of `quick/` must match too. Use the same command-line options as the baseline run (the Orchestrator records them in the handoff).
10. **Protected-behaviour tests** (must pass AND be unchanged, `git diff 672be78 --stat` shows no change except the listed files): `tests/test_safety.py`, `tests/test_transitions.py`, `tests/test_actions.py`, `tests/test_q_learning.py` (masking, executed action), `tests/test_dyna_q.py` (n=0 equivalence), `tests/test_spaces.py`, `tests/test_episode.py`, `tests/test_reward.py` (only the G3, G16 edits), `tests/test_training_runner.py` (only G11b, annotation-free), `tests/review/test_review_workflow_infrastructure.py`, `tests/review/test_review_hook_fail_closed_cycle2.py` (hook ownership; not edited at all), `tests/test_train_agent_demo.py`.
11. **Mutation and invalid-input evidence (Reviewer R2, scratch copy of backend, experiments, tests, scripts and `pyproject.toml`, never the real tree)**: apply each mutant, run only the named modified review test, require FAILURE, then discard the copy.
    - M1: in `backend/reward/set_reward.py` flip the sign of the accuracy term or the quit penalty. Must fail `test_oracle_agrees_on_random_configs_and_observations` (dev005).
    - M2: in `backend/safety/gate.py` remove the validation of the permitted set returned by a constraint. Must fail `test_gate_fails_closed_on_misbehaving_constraint` (dev003).
    - M3: in `backend/simulation/profiles.py` make `profile_at_session` accept `bool`. Must fail `test_profile_at_session_reproduces_the_capacity_formula` (dev008).
    - M4: in `backend/rl/dyna_q.py` store the next mask writable. Must fail `test_stored_masks_and_flags` (dev007).
    - M5: in `backend/simulation/patient.py` make accuracy `None` for a nonzero repetition count. Must fail the narrowing assert in the dev004 / `test_simulated_patient.py` tests rather than pass silently.
    This shows the negative and narrowing tests still detect regressions.
12. **Characterization tests against the original tree**: T-1..T-3 (section 8) must pass on both the scratch export of `672be78` and the final tree (except T-1, which exposes the G8 bug: it must FAIL on the baseline and pass after; record both results).
13. **Git state**: `git status --porcelain`, `git diff --stat`, `git rev-parse HEAD` equals `672be78`; `.codex/`, `AGENTS.md` unchanged and untracked; no commit.

## 6. Privacy-check plan (brief §10; executed by the Orchestrator or R2, the planner has no shell)
Never print a value. Report only counts, file names and a harmless / suspicious verdict.

1. Scope A, working tree files: `learning/MORNING_REPORT.md`, `tests/test_learning_docs.py`, `workflow/STATUS.md`, `workflow/tasks/DEV-006/REVIEW.md`, `workflow/tasks/DEV-007/REVIEW.md`, `workflow/tasks/DOC-001/IMPLEMENTATION.md`, `workflow/tasks/EDU-002/PLAN.md`. Scope B, whole tracked tree at `672be78` (`git grep -I -c`, `-l`). Scope C, history `92d7a80..672be78` (if `92d7a80` is not an ancestor, say so and use the history of `672be78`).
2. Pattern families (use `Grep` with `output_mode: count` or `files_with_matches`, or `git grep -c` / `git grep -l`; for history `git log --name-only --pretty=format:%h -G"<regex>" 92d7a80..672be78`):
   - Keyword only: `(?i)\b(password|passwd|secret|token|api[_-]?key|credential|bearer|authorization|private[ _]key)\b`.
   - Value-like: `(?i)(password|passwd|secret|token|api[_-]?key)\s*[:=]\s*['"]?[A-Za-z0-9/+_\-]{12,}`, `AKIA[0-9A-Z]{16}`, `gh[pousr]_[A-Za-z0-9]{30,}`, `sk-[A-Za-z0-9]{20,}`, `-----BEGIN [A-Z ]*PRIVATE KEY-----`, URLs with embedded credentials `://[^/\s:@]+:[^/\s@]+@`.
   - Personal data: e-mail `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}`, local paths `[A-Za-z]:\\Users\\`, `/home/[^/\s]+`, `/Users/[^/\s]+`, and the owner's folder name segments (the Reviewer builds that pattern from the repository path without printing it).
   - Sensitive file names in the tree and history: `git ls-tree -r --name-only 672be78` filtered for `^references/`, `\.docx$`, `\.pdf$`, `\.env`, `\.pem$`, `\.key$`, `id_rsa`, `\.pfx$`, `\.sqlite`, plus `git log --all --diff-filter=A --name-only` over the range with the same filter.
3. Classification: a keyword hit is "harmless" when no value-like pattern matches the same line (checked by count, not by printing) and the context is prose or a test about the words. To read a hit's context the Reviewer first confirms the line does not match a value-like pattern. Any value-like or personal-data hit: stop, do not print it, report file and line number only, recommended remediation (rotate, remove from tracking), and ask the owner. No history rewrite or force-push without explicit approval.
4. Tracked `references/` content: expected none (git-ignored per `.gitignore`); verify with `git ls-files references` (count only) and `git check-ignore -v references/extracted/project_specification.txt`.
5. Commit metadata (author name and e-mail are public in pushed commits): mention this to the owner as a fact without printing the values.
6. Output: a table in REVIEW.md and `learning/QA_001_REPORT.md`: scope, pattern family, hit count, verdict.

## 7. Mermaid (brief §11)
No renderer is installed (no `mmdc`), and none will be installed. The Orchestrator (or R2) lists all diagrams needing a manual preview with `Grep` for lines starting with ` ```mermaid` in `learning/`, `docs/`, `workflow/` and `README.md`, giving `file:line`. Cross-check against `pytest tests/test_learning_docs.py --collect-only -q -k mermaid_blocks` (ids are `<file>:<line>`). The list goes into `learning/QA_001_REPORT.md` and the journal entry, stating "structurally validated by `tests/test_learning_docs.py`, not rendered". No claim of successful rendering. Keep this separate from the type fixes.

## 8. Documentation plan (brief §13, §14)
- **Coupled-test constraints (read before editing docs).** `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files` takes EVERY line of `git status --porcelain` (modified, untracked, including `workflow/STATUS.md`, `workflow/TASKS.md`, new directories) and requires the last path segment (for example `runner.py`, `QA-001`, `pyrightconfig.json`, `AGENTS.md`, `.codex`, `QA_001_REPORT.md`, each changed review test file name) to appear as text in `learning/CURRENT_STATE.md`. Skipped prefixes are only EDU-002, DOC-001 and `tests/review/test_edu002`. So `CURRENT_STATE.md` must name `pyrightconfig.json` (this also repairs the one failure caused by adding the config) and every file QA-001 changes or creates. `test_resumability_documents_agree_on_the_active_task` additionally requires `STATUS.md` and `CURRENT_STATE.md` to keep the strings EDU-002, DOC-001, MILESTONE_2_REPORT, `workflow/STATUS.md`, `workflow/TASKS.md` and a "לא מתחיל אוטומטית" or "לא מתחילים" phrase: the Orchestrator must keep these when editing STATUS.md. `test_journal_links_and_decisions_resolve` requires any journal entry that has an id to contain links to `workflow/tasks/QA-001/TASK.md`, `PLAN.md` and `IMPLEMENTATION.md`, and every `D-0xx` cited to exist in `docs/DECISIONS.md`. Run these tests last, after the Orchestrator has created `learning/QA_001_REPORT.md`, because its basename must also be named.
- **Journal entry QA-001** (Hebrew with English technical terms) in `learning/DEVELOPMENT_JOURNAL.md`: what static type checking is; why 1751 tests passed while Pylance reported errors (tests execute paths, the checker proves types of all paths and declared contracts; annotations are not enforced at runtime); the categories and group counts of section 4.1; representative before/after (use G15a, G3, G10); how each was fixed; how to repeat (`.venv\Scripts\python.exe -m pyright`, config `pyrightconfig.json`, exe blocked by Application Control so use the module form, pyright 1.1.414 is a development-only tool not in `requirements.txt`); limitations (hidden `# type: ignore` count from step 6, hook diagnostic not reproduced, Mermaid not rendered). Numbers come only from real runs; unknown items are marked unknown.
- **Learning excerpts and line references**: `tests/test_learning_docs.py` checks `# source:` excerpts verbatim and `path:lines` references. Excerpts that can be affected: `learning/CODE_WALKTHROUGH.md` (difficulty.py:63, runner.py at 116, 211, 351, 371, 406, evaluation.py at 380), `learning/DEVELOPMENT_JOURNAL.md` (evaluation.py:787; hook:160 only if the hook changes). After the code edits the Developer runs `tests/test_learning_docs.py` and `tests/review/test_edu002_doc001_independent.py`, updates stale excerpts verbatim and stale line numbers, never weakening those tests.
- `docs/DECISIONS.md`: entry that records pyright 1.1.414 as an owner-approved development-only tool (D-6) and the typing decisions D-3, D-4 as chosen by the owner. Approval status text is edited by the Orchestrator.
- Optional README section "Static type checking" with the exact command. Not required.
- `learning/QA_001_REPORT.md` is written by the Orchestrator in Hebrew with the brief §14 contents; the Developer does not write it.

## 9. Risks and dependencies
- **Knock-on diagnostics**: tightening `Obs` and `StepRecord.observation` can expose errors that are masked today (for example `oracle`'s `parts` dict, tests constructing `StepRecord` with arbitrary observations). Mitigation: iterate with pyright; fix by typing, not suppression; report if a fix would need a suppression beyond S-1, S-2.
- **RNG stream drift** in `random_config` and the monotonicity test (G13). Mitigation: AC-9.
- **Learning excerpts and coupled tests** break silently when lines shift (section 8).
- **Hidden `# type: ignore` count** may be large; the audit may reveal real defects. Those are reported, not fixed (D-1).
- **Pyright version difference** (CLI 1.1.414 vs Pylance 2026.4.1) may leave Pylance showing diagnostics the CLI does not (hook line). Mitigation: owner supplies the exact message if it still appears.
- **Windows Application Control** blocks `pyright.exe`; use the module form. Run time about 77 s per scan.
- **Orchestrator scratchpad baseline** (`qa_before/`) must be reachable by R2; the Orchestrator copies it into the invocation prompt.
- **Items flagged for deeper (Opus) analysis**: none required. The only judgement call is the G1 comparison typing (D-3), which is a design choice rather than a hard problem. The G13a `oracle` restructuring is mechanical but the Reviewer must prove the oracle is unchanged (AC-9, AC-8).

## 10. Decisions required (human approval)
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| D-1 | Handling of ~120 pre-existing `# type: ignore` / `noqa` comments that pyright honours as blanket ignores | (a) leave, audit and report only; remove only those made unnecessary by the fixes; (b) convert all to `# pyright: ignore[rule]` or fix now (large, may expose real defects, touches protected files) | (a), and open a follow-up task for (b) | architectural (process) |
| D-2 | Approve the None checks that raise `TypeError` on unreachable paths (G4 `MethodSpec`, G5 `policy_change`, `analysis.py:131/132` observation fields). Same exception class as today, reachable only by malformed input | approve; or keep the old `# type: ignore` and leave G4/G5 undone (not possible for G4, G5, which are among the 104) | approve | mathematical (no formula change; the statistics module is "protected", so the owner confirms) |
| D-3 | Typing of the strictly-increasing check in `difficulty.py` (untrusted values) | (a) `operator.gt(later, earlier)`; (b) one `# pyright: ignore[reportOperatorIssue]` with justification; (c) reorder validation (REJECTED: changes exception order) | (a) | architectural (typing style) |
| D-4 | Annotation of `pytest.param` lists | (a) `list[ParameterSet]` via `_pytest.mark.structures` (private module, stable type); (b) `list[object]` | (a) | architectural (low) |
| D-5 | Hook `sys.stderr.reconfigure` diagnostic | (a) no change (not reproduced, behaviour pinned by tests); (b) one narrow `# pyright: ignore[reportAttributeAccessIssue]` applied by the Orchestrator if the owner still sees it | (a); owner provides the Pylance message if (b) is wanted | architectural |
| D-6 | Record pyright as a development-only tool; pin it or not | (a) DECISIONS entry only, no requirements change (matches the owner approval and brief "no runtime dependency"); (b) add a `requirements-dev.txt` pin (needs approval, brief §9 "no unnecessary dependency changes") | (a) | architectural (dependency) |
| D-7 | Allow temporary Developer edit rights on `tests/review/**` instead of the reviewer-maintenance call | rejected by this plan (breaks the ownership model) | keep the reviewer call | architectural |

No clinical decision. Any change of a protected algorithm discovered during implementation stops the work and goes to the owner, not the Orchestrator.

## 11. Acceptance criteria
- AC-1: Pyright 1.1.414 basic with the unchanged `pyrightconfig.json` reports 0 errors and 0 warnings over the 70 analysed files; the only suppressions added are S-1 and S-2 (or S-3 if D-3 chooses it), each with a reason comment. No `Any`, `cast(`, file-level directive or new `# type: ignore`.
- AC-2: Full suite passes: 0 failed, same skips as baseline, passed count = 1751 + new tests (T-1..T-3 at most), including the coupled EDU-002 test.
- AC-3: `compileall` over `backend experiments tests scripts .claude/hooks` exits 0.
- AC-4: Test inventory: no node id removed or renamed; no test deleted, skipped, xfailed or weakened; no expected value changed; the documented new tests are the only additions.
- AC-5: Every diagnostic group G1-G17 has a classification confirmed by the Reviewer in REVIEW.md. The one genuine bug (G8) is reproduced by T-1 on the baseline.
- AC-6: Production changes are limited to section 4.2 (annotations, TypeGuards, the G1 loops, `operator.gt`, G4/G5/analysis None checks, G7 partial target, G8 summary). The Reviewer's annotation-stripped AST diff (step 8) shows no other residual line. The formulas of Model A, reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds and evaluation are untouched.
- AC-7: Experiment equivalence: demo_simulation, reward_curves, train_agent (q-learning, dyna-q n=20) and `run_experiments --quick` outputs equal the baseline byte for byte except the documented timing exclusions.
- AC-8: Protected tests in step 10 pass and their files are unchanged (except the planned edits); the hook files are unchanged (`git diff -- .claude` empty).
- AC-9: RNG-stream proof for `tests/review/test_dev005_independent.py`: calling the old and the new `random_config` and `random_valid` with the same seeds (old version loaded from `git show 672be78:...` into scratch) gives equal results for at least 50 seeds, and the monotonicity test draws the same sequence.
- AC-10: Mutants M1-M5 are all detected by the modified review tests; the Reviewer records the results.
- AC-11: Privacy report per section 6 with zero value-like hits, or any hit escalated to the owner without printing it.
- AC-12: Mermaid list complete and the "not rendered" status recorded; no rendering claim.
- AC-13: Journal entry (Hebrew) with all brief §13 topics, `CURRENT_STATE.md` names `pyrightconfig.json`, `QA-001` and every changed path, excerpts and line references valid (`tests/test_learning_docs.py` passes), `learning/QA_001_REPORT.md` complete per brief §14.
- AC-14: No dependency or config change: `git diff 672be78 -- requirements.txt pyproject.toml` empty; `pyrightconfig.json` content unchanged.
- AC-15: Git: still on `backend-development`, HEAD `672be78`, no commit or push, `.codex/` and `AGENTS.md` untouched and untracked; the final `git status` is recorded exactly in the report.
- AC-16: Remaining limitations are listed: count and classification of the hidden `# type: ignore` (step 6), hook diagnostic status, Pylance versus pyright difference.

## 12. Test strategy
- Developer tests (new, only where meaningful; each is a characterization test that should pass on the baseline tree except T-1):
  - T-1: `extract_docx_text.main(["--help"])` with `monkeypatch.setattr(module, "__doc__", None)` exits cleanly (`SystemExit(0)`). Fails on the baseline (AttributeError), passes after. New file `tests/test_extract_docx_text.py`, or add to an existing script test if one exists (Developer checks).
  - T-2: `build_agent(MethodSpec("x", "dyna_q"), setup, streams)` raises `TypeError` (pins exception class for G4). Passes before and after.
  - T-3: `session_metrics` on a log with `completed_repetitions > 0` and `target_accuracy=None` raises `TypeError` (pins G15a narrowing). Passes before and after.
  Do not add tests for the pure annotation changes.
- Independent reviewer tests: R1 edits type-only changes to the five review files; R2 adds no test but runs scratch mutants (section 5 step 11) and the original-tree runs. If R2 wants a persistent independent test, it asks the Orchestrator.
- Parallel test design: no (single file ownership per call, sequential).

## 13. Deferred (out of scope)
- Converting or fixing the other ~110 pre-existing `# type: ignore` comments (D-1), including `dict[str, object]` row typing in `run_experiments.py`.
- Switching to `standard` or `strict` mode; adding pyright to CI or `requirements.txt`.
- Reward easy-bias and any experimental conclusions (brief §8).
- Rendering Mermaid diagrams; hook refactor; Milestone 3, frontend, MediaPipe, database, API.

## 14. Developer handoff prompt
```
Task ID: QA-001 (static type checking, bug fixes, QA; maintenance task, Cycle 1, call D1)
Input files: workflow/tasks/QA-001/TASK.md (incl. Appendix A and the verbatim brief; binding), workflow/tasks/QA-001/PLAN.md (sections 4.1, 4.2, 5, 8, 11, 12), CLAUDE.md, pyrightconfig.json, and every file listed in PLAN 4.2.
Approved decisions: only the verbatim brief. Pending owner decisions D-1..D-7 of PLAN section 10 take the planner recommendation unless the Orchestrator says otherwise: D-1(a), D-2 approve, D-3(a) operator.gt, D-4(a) ParameterSet, D-5(a) no hook change, D-6(a), D-7 keep reviewer call. If the Orchestrator reports a different answer, follow it.
Expected outputs:
 1. Production fixes in backend/core/difficulty.py, backend/training/runner.py, backend/training/evaluation.py, experiments/analysis.py, experiments/demo_simulation.py, experiments/run_experiments.py, experiments/svg_plot.py, experiments/train_agent.py, scripts/extract_docx_text.py exactly as in PLAN 4.2 (groups G1-G8, G15a, G15b).
 2. Test fixes in tests/ (NOT tests/review/): test_evaluation_protocol.py (G15c; also remove its now-unnecessary `# type: ignore[no-untyped-def]`), test_experiment_analysis.py (no edit expected after G15a; check), test_learning_docs.py (G17), test_learning_examples.py, test_package_boundaries.py, test_reward.py (G3, G16), test_rule_baseline.py (G12), test_simulated_patient.py, test_training_runner.py (G11b).
 3. Regression tests T-1, T-2, T-3 (PLAN 12). Run T-1 against the unfixed behaviour first (before editing extract_docx_text.py) and record that it fails.
 4. Remove only the pre-existing `# type: ignore` comments that your root-cause fixes make unnecessary (runner.py 3, analysis.py 5, test_evaluation_protocol.py:335); list each in IMPLEMENTATION.md.
 5. workflow/tasks/QA-001/IMPLEMENTATION.md "Cycle 1" (changes by group, files, every assert/None check/suppression with its justification, pyright before/after numbers, test results, anything not done and why).
 Do NOT yet write the journal, CURRENT_STATE or DECISIONS entry (call D2 does that after the reviewer test-maintenance call).
Scope restrictions: Do not edit tests/review/**, .claude/**, pyrightconfig.json, requirements.txt, pyproject.toml, workflow status files, references/, .codex/, AGENTS.md. Do not use Bash to write any file you may not write with Edit/Write. No commit, push, merge. No change to formulas, spaces, reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds, evaluation, statistics. No `Any`, no `cast`, no file-level or broad suppression, no new `# type: ignore`, no skipped, deleted or weakened tests, no changed expected values, no renamed parametrize ids. Suppressions allowed only: S-1 and S-2 are in tests/review (not yours). You add none. If a fix seems to need a suppression or a behaviour change beyond PLAN 4.2, stop and report it instead.
Acceptance criteria: AC-1 (for your files), AC-2 (everything passes except possibly the coupled EDU-002 test and review-test diagnostics owned by R1), AC-3, AC-4, AC-6, AC-7 (rerun the five experiment commands of PLAN 5 step 9 into a scratch folder and compare with the baseline folder the Orchestrator gives you), AC-14, AC-15.
Instructions:
 - Commands (Windows): `.venv\Scripts\python.exe -m pytest -q`; `.venv\Scripts\python.exe -m compileall -q backend experiments tests scripts .claude/hooks`; `.venv\Scripts\python.exe -m pyright --outputjson` (about 77 s; pyright is read-only). Use scratch dirs outside the repo for any output.
 - Work group by group, rerun pyright after G15a/G15b (the typing change may expose knock-on diagnostics in tests; fix those in your files, list the ones in tests/review for R1).
 - G1: keep the order of exceptions: the strictly-increasing check first, then per-dimension validation. Add no new behaviour. G4, G5 and analysis.py:131/132 raise TypeError (not ValueError) on the unreachable None path; do not filter Nones silently.
 - Keep NumPy RNG draw order everywhere; do not touch random streams.
 - After the code edits run tests/test_learning_docs.py and tests/review/test_edu002_doc001_independent.py; if a `# source:` excerpt or `path:lines` reference went stale, tell the Orchestrator and fix the learning/ file only in call D2 (or now if the Orchestrator allows).
 - Final message: files changed, per-group status, pyright error count and remaining diagnostics by file (so R1 can see what is left in tests/review), test results, new tests, deviations from the plan, open questions.
```

## 15. Reviewer handoff prompts

### 15a. Reviewer test-maintenance prompt (call R1)
```
Task ID: QA-001 (Cycle 1, call R1, role "test maintenance": you edit your own tests/review files, type-only)
Input files: workflow/tasks/QA-001/TASK.md (Appendix A and verbatim brief), workflow/tasks/QA-001/PLAN.md (sections 4.1, 4.2 groups G9, G10, G11a, G11c, G12, G13a, G13b, G14a-c, 4.3, 11), workflow/tasks/QA-001/IMPLEMENTATION.md (Cycle 1, to see the production changes), and tests/review/test_dev003_independent.py, test_dev004_independent.py, test_dev005_independent.py, test_dev007_independent.py, test_dev008_independent.py.
Approved decisions: the verbatim brief; PLAN 4.2 designs; suppressions S-1 and S-2 only (PLAN 4.3).
Expected outputs: the five files changed type-only per PLAN 4.2; workflow/tasks/QA-001/REVIEW.md section "Cycle 1 - test maintenance" listing each edit by line, the old and new line, and why it cannot weaken the test; pyright output for tests/review/** (expected 0 errors).
Scope restrictions: edit only tests/review/test_dev003, 004, 005, 007, 008 (_independent.py) and REVIEW.md. Do not touch production code, other tests, docs or workflow files. Never change an expected value, tolerance, seed, parametrize id or test name; never delete or relax an assertion; never add skip, xfail or importorskip. The only new suppressions are S-1 (test_dev003 _Fixed.permitted_actions return, `# pyright: ignore[reportReturnType]`) and S-2 (test_dev008 profile_at_session loop, `# pyright: ignore[reportArgumentType]`), each with a reason comment. No Any, no cast, no file-level directive, no new `# type: ignore`. Added `assert x is not None` lines are allowed only as narrowing and must be listed.
Acceptance criteria: AC-1 for tests/review, AC-4, AC-9 (RNG-stream equality of random_config/random_valid old versus new; load the old file from `git show 672be78:tests/review/test_dev005_independent.py` into a scratch directory and compare repr results for at least 50 seeds), AC-8 (the safety, gate and Dyna-Q review tests still pass and still check what they checked).
Instructions:
 - Apply the designs of PLAN 4.2 exactly: dev003 `_ref_apply(levels: tuple[int, ...])` and `_Fixed` annotations with S-1; dev004 locals and asserts for lines 197 and 264 and `np.random.get_state(legacy=True)` at 300 and 305; dev005 precise `Obs` types, `oracle` returning `(parts, missing)`, locals for lines 367-371, unpacked weights in `random_config` with the SAME draw order; keep `overrides: dict` bare; dev007 local mask plus `assert mask is not None`; dev008 typed `state`/`path`, `next_state` assert, `isinstance(agent, DynaQAgent)`, `train_mine(...) -> QLearningAgent`, S-2.
 - If pyright reports a knock-on diagnostic that needs more than typing, report it in REVIEW.md instead of weakening a test. If `get_state(legacy=True)` does not resolve, use the fallback in PLAN G12 (isinstance assert), no suppression.
 - Run `.venv\Scripts\python.exe -m pytest -q tests/review` and then the full suite, plus `.venv\Scripts\python.exe -m pyright --outputjson` (scratch output).
 - Do not write a verdict in this call; verification is a separate invocation.
 - Final message: edits per file, pyright count for tests/review, test results, RNG-stream evidence, open issues.
```

### 15b. Reviewer verification prompt (call R2, separate fresh invocation)
```
Task ID: QA-001 (Cycle 1, call R2, independent verification; you did not write the changes)
Input files: workflow/tasks/QA-001/TASK.md, PLAN.md, IMPLEMENTATION.md, REVIEW.md ("Cycle 1 - test maintenance" section), the full diff `git diff 672be78` (plus untracked files from `git status --porcelain`), the baseline experiment outputs folder given by the Orchestrator in this prompt (the Orchestrator's `qa_before/`), the saved `pyright_after.json` if provided, learning/CURRENT_STATE.md, learning/DEVELOPMENT_JOURNAL.md (QA-001 entry), learning/QA_001_REPORT.md.
Approved decisions: the verbatim brief; PLAN section 10 answers as stated by the Orchestrator in this prompt (default: the planner recommendations).
Expected outputs: workflow/tasks/QA-001/REVIEW.md section "Cycle N - verification" with the verdict APPROVED, CHANGES_REQUIRED or BLOCKED and a table of AC-1..AC-16 with evidence; no code or test edits; scratch files only in the scratchpad.
Scope restrictions: do not edit tests, production code, docs or status files; you may write only REVIEW.md. Use scratch copies for mutants, never the real tree. Never print a secret, e-mail or personal path value. No commit, push or history rewrite. Do not install anything.
Acceptance criteria: AC-1 to AC-16 of PLAN section 11, each checked independently.
Instructions:
 1. Re-derive the diagnostics: run `.venv\Scripts\python.exe -m pyright --outputjson`; confirm 0 errors and 0 warnings; confirm `pyrightconfig.json` content equals the 8-line config (include backend, experiments, tests, scripts, .claude/hooks; exclude **/__pycache__, .venv, results, references; venvPath ".", venv ".venv", pythonVersion 3.11, typeCheckingMode basic). Build the per-file table against Appendix A (21 files, 104 errors). Run the audit config with `enableTypeIgnoreComments: false` (PLAN 5 step 6) and record counts.
 2. Check the diagnosis table of PLAN 4.1: for at least G1, G4, G5, G8, G12, G15a and G13a confirm the root cause and classification yourself from the code; say if any classification is wrong. Look for genuine runtime bugs the plan missed.
 3. Suppressions: `git diff 672be78 -U0 | grep` for `type: ignore`, `pyright:`, `noqa`, `Any`, `cast(`; only S-1 and S-2 (or S-3) may be added; each must carry a justification and be a deliberate invalid input; list every removed pre-existing ignore and confirm that removal is covered by the typing change.
 4. Type-only proof: for each changed .py file, compare old (`git show 672be78:path`) and new ASTs with annotations, `# type: ignore` comments and pure narrowing asserts stripped (scratch script); list the residual differences and match them to PLAN 4.2. Any unmatched residual is a finding. Confirm that production changes are limited to the plan and that G1 keeps the exception order (run the existing difficulty tests and craft three scratch inputs: a non-increasing numeric tuple, a tuple with a string element, a tuple with None, on old and new code; the exceptions and messages must be identical).
 5. Tests: `.venv\Scripts\python.exe -m pytest -q` (expect all passed, count 1751 + new tests); `pytest --collect-only -q` node-id set versus a scratch export of 672be78 (`git archive`) to prove no deleted, renamed, skipped or xfail tests; `git diff 672be78 --stat -- tests` limited to planned files; confirm the five tests/review edits did not change expected values, tolerances, seeds, ids, or remove assertions (read each hunk).
 6. Mutants M1-M5 of PLAN 5 step 11 in a scratch copy; each must make the named modified review test fail; record the failing test names.
 7. RNG proof for test_dev005 (AC-9): reproduce with at least 50 seeds from `git show 672be78:...`.
 8. Characterization tests T-1..T-3: run them on a scratch export of 672be78 and on the final tree; T-1 must fail before and pass after, T-2 and T-3 pass on both.
 9. Experiment equivalence: rerun the five commands of PLAN 5 step 9 into a scratch folder and compare byte for byte (SHA-256 per file) against the baseline folder; name each timing exclusion.
 10. Protected behaviour and hook: confirm the tests of PLAN 5 step 10 pass and their files are unchanged; `git diff -- .claude` is empty; the hook tests pass.
 11. Git and privacy: run the privacy plan of PLAN section 6 (counts only, no values) over the seven listed files, the tracked tree at 672be78 and the range 92d7a80..672be78 including tracked references/; verify that `.codex/` and `AGENTS.md` are untouched and untracked, HEAD is 672be78, no commit.
 12. Documentation: confirm the journal entry covers the brief §13 topics, CURRENT_STATE names pyrightconfig.json and every changed or new path, the Mermaid list is present and says "not rendered", excerpts are valid (`tests/test_learning_docs.py` passes), and QA_001_REPORT.md numbers match your own measurements.
 13. Verdict: APPROVED only if every AC holds. List findings by severity with file and line. Do not weaken the standard for the two-cycle limit; if issues remain after Cycle 2, say BLOCKED with the blockers.
```
