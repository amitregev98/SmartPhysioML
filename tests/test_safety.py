"""Tests for backend.safety (DEV-003). Exhaustive over the SIM config."""

import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, valid_actions
from backend.rl.spaces import StateSpace
from backend.safety.constraints import LevelRangeConstraint, SafetyConstraint, SafetyContext
from backend.safety.gate import FALLBACK_ACTION, SafetyConfigurationError, SafetyDecision, SafetyGate

CONFIG = simulation_example_config()
CONTEXTS = [SafetyContext(completed_sets=n) for n in (1, 2, 3)]


class NoMoreRepsAfterTwoSets:
    """TEST FIXTURE: a context-dependent rule. Not a clinical rule."""

    name = "no_more_reps_after_two_sets"

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        everything = frozenset(Action)
        if context.completed_sets >= 2:
            return everything - {Action.INCREASE_REPS}
        return everything


class FixedAnswer:
    """TEST FIXTURE: a constraint that returns whatever it is given."""

    def __init__(self, name: str, answer: object) -> None:
        self.name = name
        self._answer = answer

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        return self._answer  # pyright: ignore[reportReturnType]  # test-double: the fixture deliberately returns whatever it is given, including wrong types


RANGE = LevelRangeConstraint(DifficultyState(0, 1, 0), DifficultyState(3, 2, 2))

GATES = {
    "no constraints": SafetyGate(CONFIG),
    "level range": SafetyGate(CONFIG, [RANGE]),
    "context rule": SafetyGate(CONFIG, [NoMoreRepsAfterTwoSets()]),
    "both": SafetyGate(CONFIG, [RANGE, NoMoreRepsAfterTwoSets()]),
}


@pytest.mark.parametrize("gate_name", sorted(GATES))
def test_gate_invariants_over_all_states_actions_and_contexts(gate_name: str) -> None:
    gate = GATES[gate_name]
    for state in StateSpace(CONFIG):
        valid = set(valid_actions(state, CONFIG))
        for context in CONTEXTS:
            permitted = gate.permitted_actions(state, context)
            assert Action.KEEP in permitted
            assert permitted <= valid
            for proposed in Action:
                if proposed not in valid:
                    with pytest.raises(InvalidActionError):
                        gate.review(state, proposed, context)
                    continue
                decision = gate.review(state, proposed, context)
                assert decision == gate.review(state, proposed, context)  # deterministic
                assert decision.proposed_action is proposed
                assert decision.executed_action in permitted
                assert decision.overridden == (decision.executed_action != proposed)
                assert decision.overridden == (proposed not in permitted)
                if decision.overridden:
                    assert decision.executed_action is FALLBACK_ACTION
                    assert decision.reasons
                else:
                    assert decision.reasons == ()


def test_gate_without_constraints_permits_exactly_the_valid_actions() -> None:
    gate = GATES["no constraints"]
    for state in StateSpace(CONFIG):
        assert gate.permitted_actions(state, CONTEXTS[0]) == frozenset(valid_actions(state, CONFIG))


def test_override_records_the_rejecting_constraint_names_in_order() -> None:
    state = DifficultyState(3, 1, 1)  # at the top angle of the range
    context = SafetyContext(completed_sets=2)
    gate = SafetyGate(CONFIG, [RANGE, NoMoreRepsAfterTwoSets()])

    angle = gate.review(state, Action.INCREASE_ANGLE, context)
    assert angle == SafetyDecision(Action.INCREASE_ANGLE, Action.KEEP, True, ("level_range",))

    reps = gate.review(state, Action.INCREASE_REPS, context)
    assert reps.reasons == ("no_more_reps_after_two_sets",)

    # Both reject: a state at the top reps level of the range and the context rule.
    top = DifficultyState(1, 1, 2)
    assert gate.review(top, Action.INCREASE_REPS, context).reasons == (
        "level_range",
        "no_more_reps_after_two_sets",
    )


def test_context_changes_the_executed_action() -> None:
    gate = GATES["context rule"]
    state = DifficultyState(1, 1, 1)
    early = gate.review(state, Action.INCREASE_REPS, SafetyContext(completed_sets=1))
    late = gate.review(state, Action.INCREASE_REPS, SafetyContext(completed_sets=2))
    assert early.executed_action is Action.INCREASE_REPS
    assert late.executed_action is Action.KEEP


def test_invalid_proposal_raises_instead_of_falling_back() -> None:
    with pytest.raises(InvalidActionError):
        GATES["both"].review(DifficultyState(0, 0, 0), Action.DECREASE_ANGLE, CONTEXTS[0])


@pytest.mark.parametrize("bad_proposal", [1, "KEEP", None])
def test_review_rejects_non_actions(bad_proposal: object) -> None:
    with pytest.raises(TypeError):
        GATES["both"].review(DifficultyState(1, 1, 1), bad_proposal, CONTEXTS[0])  # pyright: ignore[reportArgumentType]  # invalid-input: a proposal that is not an Action must be rejected


@pytest.mark.parametrize(
    "bad_answer",
    [
        frozenset({Action.INCREASE_ANGLE}),  # omits KEEP
        frozenset(),
        [Action.KEEP],  # a list, not a frozenset
        {Action.KEEP},  # a set, not a frozenset
        frozenset({Action.KEEP, 1}),  # contains a non-action
        None,
    ],
)
def test_misbehaving_constraint_fails_closed(bad_answer: object) -> None:
    gate = SafetyGate(CONFIG, [FixedAnswer("broken", bad_answer)])
    state = DifficultyState(1, 1, 1)
    with pytest.raises(SafetyConfigurationError):
        gate.permitted_actions(state, CONTEXTS[0])
    with pytest.raises(SafetyConfigurationError):
        gate.review(state, Action.KEEP, CONTEXTS[0])


def test_duplicate_constraint_names_are_rejected() -> None:
    with pytest.raises(ValueError):
        SafetyGate(CONFIG, [FixedAnswer("same", frozenset(Action)), FixedAnswer("same", frozenset(Action))])


def test_fallback_action_is_keep() -> None:
    assert FALLBACK_ACTION is Action.KEEP


def test_test_fixtures_satisfy_the_protocol_structurally() -> None:
    constraints: list[SafetyConstraint] = [RANGE, NoMoreRepsAfterTwoSets()]
    assert [c.name for c in constraints] == ["level_range", "no_more_reps_after_two_sets"]


# ---- SafetyContext ----


@pytest.mark.parametrize("bad_value", [True, 1.0, "1"])
def test_context_rejects_non_int(bad_value: object) -> None:
    with pytest.raises(TypeError):
        SafetyContext(completed_sets=bad_value)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int completed_sets must be rejected


def test_context_rejects_zero_sets() -> None:
    with pytest.raises(ValueError):
        SafetyContext(completed_sets=0)


# ---- LevelRangeConstraint ----


def permitted(state: DifficultyState, constraint: LevelRangeConstraint = RANGE) -> frozenset[Action]:
    return constraint.permitted_actions(state, CONFIG, CONTEXTS[0])


def test_range_blocks_outward_moves_at_the_edges_and_allows_inward() -> None:
    # Range angle 0..3, zone 1..2, reps 0..2.
    at_highest = permitted(DifficultyState(3, 2, 2))
    assert {Action.INCREASE_ANGLE, Action.INCREASE_REPS}.isdisjoint(at_highest)
    assert {Action.DECREASE_ANGLE, Action.DECREASE_ZONE, Action.DECREASE_REPS} <= at_highest
    assert Action.INCREASE_ZONE not in at_highest  # invalid anyway: zone has 3 levels, 2 is the top

    at_lowest = permitted(DifficultyState(0, 1, 0))
    assert Action.DECREASE_ZONE not in at_lowest  # would leave the range (valid in the config)
    assert Action.DECREASE_ANGLE not in at_lowest  # invalid in the config
    assert {Action.INCREASE_ANGLE, Action.INCREASE_ZONE, Action.INCREASE_REPS} <= at_lowest


def test_range_one_level_inside_permits_the_outward_move_to_the_edge() -> None:
    one_inside = permitted(DifficultyState(2, 1, 1))
    assert Action.INCREASE_ANGLE in one_inside  # 2 -> 3, still inside
    assert Action.INCREASE_REPS in one_inside  # 1 -> 2, still inside


def test_range_outside_state_permits_only_moves_toward_the_range() -> None:
    # Angle level 4 is above the range (high 3); reps level 3 is above (high 2).
    outside = DifficultyState(4, 1, 3)
    result = permitted(outside)
    assert Action.KEEP in result
    assert Action.DECREASE_ANGLE in result
    assert Action.DECREASE_REPS in result
    assert Action.INCREASE_ANGLE not in result  # invalid (top level)
    assert Action.INCREASE_REPS not in result  # invalid (top level)
    assert Action.DECREASE_ZONE not in result  # zone is at the low edge of its range

    # Below the range: zone level 0 is under low=1, so only an increase moves toward it.
    below = permitted(DifficultyState(1, 0, 1))
    assert Action.INCREASE_ZONE in below
    assert Action.DECREASE_ZONE not in below  # invalid (bottom level)


def test_range_never_returns_invalid_actions_and_always_keeps() -> None:
    for state in StateSpace(CONFIG):
        result = permitted(state)
        assert Action.KEEP in result
        assert result <= set(valid_actions(state, CONFIG))


def test_range_rejects_lowest_above_highest() -> None:
    with pytest.raises(ValueError):
        LevelRangeConstraint(DifficultyState(2, 0, 0), DifficultyState(1, 2, 3))


def test_range_outside_the_configuration_is_rejected_when_used() -> None:
    too_high = LevelRangeConstraint(DifficultyState(0, 0, 0), DifficultyState(9, 2, 3))
    with pytest.raises(ValueError):
        too_high.permitted_actions(DifficultyState(1, 1, 1), CONFIG, CONTEXTS[0])
    with pytest.raises(ValueError):
        SafetyGate(CONFIG, [too_high]).permitted_actions(DifficultyState(1, 1, 1), CONTEXTS[0])
