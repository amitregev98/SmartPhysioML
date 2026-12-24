"""Independent reviewer tests for DEV-003 (transitions, episode semantics, safety gate)."""

from __future__ import annotations

import ast
import itertools
import random
from pathlib import Path

import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action, is_valid_action, valid_actions
from backend.rl.episode import StepOutcome, TerminationReason, make_transition
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyConfigurationError, SafetyGate

BACKEND = Path(__file__).resolve().parents[2] / "backend"

# Reference model written from the plan, not from the implementation:
# (dimension index, delta) per action.
REFERENCE = {
    Action.KEEP: None,
    Action.INCREASE_ANGLE: (0, 1),
    Action.DECREASE_ANGLE: (0, -1),
    Action.INCREASE_ZONE: (1, 1),
    Action.DECREASE_ZONE: (1, -1),
    Action.INCREASE_REPS: (2, 1),
    Action.DECREASE_REPS: (2, -1),
}
INVERSE = {
    Action.INCREASE_ANGLE: Action.DECREASE_ANGLE,
    Action.DECREASE_ANGLE: Action.INCREASE_ANGLE,
    Action.INCREASE_ZONE: Action.DECREASE_ZONE,
    Action.DECREASE_ZONE: Action.INCREASE_ZONE,
    Action.INCREASE_REPS: Action.DECREASE_REPS,
    Action.DECREASE_REPS: Action.INCREASE_REPS,
}


def _config(shape: tuple[int, int, int]) -> DifficultyConfig:
    return DifficultyConfig(
        tuple(range(1, shape[0] + 1)), tuple(range(1, shape[1] + 1)), tuple(range(1, shape[2] + 1))
    )


def _ref_apply(levels: tuple[int, ...], shape: tuple[int, int, int], action: Action):
    effect = REFERENCE[action]
    if effect is None:
        return levels
    d, delta = effect
    new = list(levels)
    new[d] += delta
    if not 0 <= new[d] < shape[d]:
        return None
    return tuple(new)


@pytest.mark.parametrize("shape", [(5, 3, 4), (1, 3, 2), (1, 1, 1), (2, 1, 6), (3, 3, 3)])
def test_transition_matches_reference_exhaustively(shape: tuple[int, int, int]) -> None:
    config = _config(shape)
    total_valid = 0
    for levels in itertools.product(*(range(n) for n in shape)):
        state = DifficultyState(*levels)
        valid = []
        for action in Action:
            expected = _ref_apply(levels, shape, action)
            assert is_valid_action(state, action, config) == (expected is not None)
            if expected is None:
                with pytest.raises(InvalidActionError):
                    apply_action(state, action, config)
                continue
            valid.append(action)
            nxt = apply_action(state, action, config)
            assert nxt.as_tuple() == expected
            if action is Action.KEEP:
                assert nxt == state
            else:
                assert sum(abs(x - y) for x, y in zip(levels, expected)) == 1
                assert apply_action(nxt, INVERSE[action], config) == state  # reversibility
        assert list(valid_actions(state, config)) == valid
        total_valid += len(valid)
        # closed-form count: 1 + one increase per non-top level + one decrease per non-bottom level
        assert len(valid) == 1 + sum((l < n - 1) + (l > 0) for l, n in zip(levels, shape))
    if shape == (5, 3, 4):
        assert total_valid == 326


def test_gate_random_walk_never_violates_bounds_or_permitted_set() -> None:
    config = simulation_example_config()
    low, high = DifficultyState(1, 0, 1), DifficultyState(3, 2, 2)
    gate = SafetyGate(config, [LevelRangeConstraint(low, high)])
    rng = random.Random(7)
    state = DifficultyState(2, 1, 1)
    for t in range(1, 3001):
        context = SafetyContext(completed_sets=t)
        proposed = rng.choice([a for a in Action if is_valid_action(state, a, config)])
        decision = gate.review(state, proposed, context)
        permitted = gate.permitted_actions(state, context)
        assert Action.KEEP in permitted
        assert permitted <= set(valid_actions(state, config))
        assert decision.executed_action in permitted
        assert decision.overridden == (decision.executed_action is not decision.proposed_action)
        state = apply_action(state, decision.executed_action, config)
        for level, lo, hi in zip(state.as_tuple(), low.as_tuple(), high.as_tuple()):
            assert lo <= level <= hi


class _Fixed:
    def __init__(self, name: str, result: object) -> None:
        self.name = name
        self._result = result

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        # S-1: deliberate protocol violation. The test feeds the gate lists, None and non-Action
        # members to verify it fails closed with SafetyConfigurationError; a valid value would
        # remove the test.
        return self._result  # pyright: ignore[reportReturnType]  # test-double: deliberate protocol violation (S-1 above), the gate must fail closed


@pytest.mark.parametrize(
    "result",
    [
        frozenset(),
        frozenset({Action.INCREASE_ANGLE}),
        [Action.KEEP],
        {Action.KEEP},
        None,
        frozenset({Action.KEEP, 1}),
        frozenset({Action.KEEP, "KEEP"}),
    ],
)
def test_gate_fails_closed_on_misbehaving_constraint(result: object) -> None:
    config = simulation_example_config()
    gate = SafetyGate(config, [_Fixed("bad", result)])
    with pytest.raises(SafetyConfigurationError):
        gate.review(DifficultyState(1, 1, 1), Action.KEEP, SafetyContext(1))
    with pytest.raises(SafetyConfigurationError):
        gate.permitted_actions(DifficultyState(1, 1, 1), SafetyContext(1))


def test_constraint_permitting_out_of_bound_actions_cannot_widen_valid_set() -> None:
    config = simulation_example_config()
    gate = SafetyGate(config, [_Fixed("greedy", frozenset(Action))])
    corner = DifficultyState(0, 0, 0)
    assert gate.permitted_actions(corner, SafetyContext(1)) == frozenset(valid_actions(corner, config))
    with pytest.raises(InvalidActionError):
        gate.review(corner, Action.DECREASE_ANGLE, SafetyContext(1))


def test_gate_rejects_bad_proposals_and_duplicate_names() -> None:
    config = simulation_example_config()
    gate = SafetyGate(config)
    for bad in (1, "KEEP", None):
        with pytest.raises(TypeError):
            gate.review(DifficultyState(1, 1, 1), bad, SafetyContext(1))  # pyright: ignore[reportArgumentType]  # invalid-input: non-Action proposals must make the gate fail closed
    with pytest.raises(ValueError):
        SafetyGate(config, [_Fixed("x", frozenset({Action.KEEP})), _Fixed("x", frozenset({Action.KEEP}))])
    with pytest.raises(ValueError):
        gate.review(DifficultyState(9, 0, 0), Action.KEEP, SafetyContext(1))


def test_multiple_constraints_record_every_rejecting_name() -> None:
    config = simulation_example_config()
    no_up = _Fixed("a", frozenset(Action) - {Action.INCREASE_ANGLE})
    no_up2 = _Fixed("b", frozenset({Action.KEEP}))
    ok = _Fixed("c", frozenset(Action))
    gate = SafetyGate(config, [no_up, no_up2, ok])
    d = gate.review(DifficultyState(1, 1, 1), Action.INCREASE_ANGLE, SafetyContext(1))
    assert d.overridden and d.executed_action is Action.KEEP and d.reasons == ("a", "b")


@pytest.mark.parametrize("quit_", [False, True])
@pytest.mark.parametrize("safety", [False, True])
@pytest.mark.parametrize("final", [False, True])
def test_episode_table_independent(final: bool, safety: bool, quit_: bool) -> None:
    config = simulation_example_config()
    r = make_transition(
        DifficultyState(1, 1, 1),
        Action.KEEP,
        config,
        next_set_number=5 if final else 3,
        sets_per_session=5,
        patient_stopped_early=quit_,
        safety_stop=safety,
    )
    if safety:
        assert (r.outcome, r.termination_reason) == (
            StepOutcome.EARLY_TERMINATION, TerminationReason.SAFETY_STOP)
        assert (r.is_terminal, r.is_truncated) == (False, True)
    elif quit_:
        assert r.termination_reason is TerminationReason.PATIENT_QUIT
        assert (r.is_terminal, r.is_truncated) == (True, False)
    elif final:
        assert r.outcome is StepOutcome.SESSION_COMPLETED
        assert (r.is_terminal, r.is_truncated) == (True, False)
    else:
        assert r.outcome is StepOutcome.CONTINUE
        assert (r.is_terminal, r.is_truncated, r.ends_episode) == (False, False, False)
    assert not (r.is_terminal and r.is_truncated)
    assert r.next_state == DifficultyState(1, 1, 1)


def test_make_transition_rejects_invalid_action_and_bad_set_numbers() -> None:
    config = simulation_example_config()
    kw = dict(patient_stopped_early=False, safety_stop=False)
    with pytest.raises(InvalidActionError):
        make_transition(DifficultyState(0, 0, 0), Action.DECREASE_REPS, config,
                        next_set_number=2, sets_per_session=3, **kw)
    for nxt, n in ((1, 3), (4, 3), (2, 1), (2, 0)):
        with pytest.raises(ValueError):
            make_transition(DifficultyState(0, 0, 0), Action.KEEP, config,
                            next_set_number=nxt, sets_per_session=n, **kw)


# ---- import-boundary checks written independently of tests/test_package_boundaries.py ----

def _imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 or node.level >= 1
            names.add(("." * node.level) + (node.module or ""))
    return names


def test_core_and_safety_import_only_allowed_modules() -> None:
    external_forbidden = ("mediapipe", "cv2", "fastapi", "starlette", "sqlalchemy", "numpy")
    for pkg, banned_internal in (
        ("core", ("backend.rl", "backend.safety", "backend.simulation")),
        ("safety", ("backend.rl", "backend.simulation")),
    ):
        for path in (BACKEND / pkg).glob("*.py"):
            for mod in _imports(path):
                assert not mod.startswith(banned_internal), (path.name, mod)
                assert not mod.startswith(external_forbidden), (path.name, mod)
                assert not mod.startswith(".."), (path.name, mod)  # no escaping relative imports
                if mod.startswith("backend."):
                    assert mod.startswith("backend.core") or (
                        pkg == "safety" and mod.startswith("backend.safety")
                    ), (path.name, mod)


def test_no_dynamic_imports_in_backend() -> None:
    """The AST boundary test cannot see importlib/__import__; make sure none is used."""
    for path in BACKEND.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "importlib" not in text and "__import__" not in text, path
