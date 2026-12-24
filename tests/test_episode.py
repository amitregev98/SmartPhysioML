"""Tests for backend.rl.episode (DEV-003)."""

import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action
from backend.rl.episode import (
    StepOutcome,
    TerminationReason,
    TransitionResult,
    make_transition,
)

CONFIG = simulation_example_config()
STATE = DifficultyState(1, 1, 1)
SETS = 5

# (safety_stop, patient_stopped_early, is_final_set) -> (outcome, reason, terminal, truncated)
EARLY = StepOutcome.EARLY_TERMINATION
TABLE = [
    (False, False, False, StepOutcome.CONTINUE, None, False, False),
    (False, False, True, StepOutcome.SESSION_COMPLETED, None, True, False),
    (False, True, False, EARLY, TerminationReason.PATIENT_QUIT, True, False),
    (False, True, True, EARLY, TerminationReason.PATIENT_QUIT, True, False),
    (True, False, False, EARLY, TerminationReason.SAFETY_STOP, False, True),
    (True, False, True, EARLY, TerminationReason.SAFETY_STOP, False, True),
    (True, True, False, EARLY, TerminationReason.SAFETY_STOP, False, True),  # safety wins
    (True, True, True, EARLY, TerminationReason.SAFETY_STOP, False, True),
]


@pytest.mark.parametrize(("safety", "quit_", "final", "outcome", "reason", "terminal", "truncated"), TABLE)
def test_classification_table(
    safety: bool,
    quit_: bool,
    final: bool,
    outcome: StepOutcome,
    reason: TerminationReason | None,
    terminal: bool,
    truncated: bool,
) -> None:
    result = make_transition(
        STATE,
        Action.INCREASE_ANGLE,
        CONFIG,
        next_set_number=SETS if final else 2,
        sets_per_session=SETS,
        patient_stopped_early=quit_,
        safety_stop=safety,
    )
    assert result.outcome is outcome
    assert result.termination_reason is reason
    assert result.is_terminal is terminal
    assert result.is_truncated is truncated
    assert result.ends_episode == (outcome is not StepOutcome.CONTINUE)
    assert not (result.is_terminal and result.is_truncated)
    assert result.state == STATE
    assert result.executed_action is Action.INCREASE_ANGLE
    assert result.next_state == apply_action(STATE, Action.INCREASE_ANGLE, CONFIG)


def make(next_set_number: int = 2, sets_per_session: int = SETS, **flags: bool) -> TransitionResult:
    arguments = {"patient_stopped_early": False, "safety_stop": False}
    arguments.update(flags)
    return make_transition(
        STATE,
        Action.KEEP,
        CONFIG,
        next_set_number=next_set_number,
        sets_per_session=sets_per_session,
        **arguments,
    )


@pytest.mark.parametrize(
    ("next_set_number", "sets_per_session", "error"),
    [
        (1, SETS, ValueError),  # set 1 has no decision before it
        (SETS + 1, SETS, ValueError),
        (2, 1, ValueError),
        (1, 1, ValueError),
        (True, SETS, TypeError),
        (2, True, TypeError),
        (2.0, SETS, TypeError),
    ],
)
def test_invalid_set_numbers_raise(next_set_number: object, sets_per_session: object, error: type[Exception]) -> None:
    with pytest.raises(error):
        make(next_set_number, sets_per_session)  # pyright: ignore[reportArgumentType]  # invalid-input: parametrized invalid set numbers (bool, float) must be rejected


def test_two_set_session_is_the_smallest_allowed() -> None:
    assert make(2, 2).outcome is StepOutcome.SESSION_COMPLETED


@pytest.mark.parametrize("flag", ["patient_stopped_early", "safety_stop"])
def test_flags_must_be_bool(flag: str) -> None:
    with pytest.raises(TypeError):
        make(**{flag: 1})  # pyright: ignore[reportArgumentType]  # invalid-input: an int flag must be rejected, only bool is allowed


def test_invalid_executed_action_propagates() -> None:
    with pytest.raises(InvalidActionError):
        make_transition(
            DifficultyState(0, 0, 0),
            Action.DECREASE_REPS,
            CONFIG,
            next_set_number=2,
            sets_per_session=SETS,
            patient_stopped_early=False,
            safety_stop=False,
        )


def test_transition_result_checks_reason_consistency() -> None:
    next_state = STATE
    with pytest.raises(ValueError):
        TransitionResult(STATE, Action.KEEP, next_state, StepOutcome.CONTINUE, TerminationReason.PATIENT_QUIT)
    with pytest.raises(ValueError):
        TransitionResult(STATE, Action.KEEP, next_state, StepOutcome.EARLY_TERMINATION, None)


def test_same_state_and_action_can_have_different_outcomes() -> None:
    """The kind of transition depends on the set number, which Model A does not contain."""
    middle = make(next_set_number=3)
    last = make(next_set_number=SETS)
    assert middle.state == last.state and middle.executed_action == last.executed_action
    assert middle.outcome is StepOutcome.CONTINUE
    assert last.outcome is StepOutcome.SESSION_COMPLETED
