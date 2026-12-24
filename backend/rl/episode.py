"""Outcome of one decision step and terminal/truncated semantics (D-023).

Timing convention (proposal, decision per set): set 1 is played at the initial
difficulty without a decision. At the end of set t (t = 1 .. N-1) the agent proposes
an action, the safety gate returns the executed action, the new difficulty
`next_state = f(state, executed_action)` is played as set t+1, and the outcome of
set t+1 decides the kind of the transition. No decision follows the final set N.

Terminal versus truncated (proposal, open question Q-16):

| outcome            | reason       | terminal | truncated |
|--------------------|--------------|----------|-----------|
| CONTINUE           | none         | no       | no        |
| SESSION_COMPLETED  | none         | yes      | no        |
| EARLY_TERMINATION  | PATIENT_QUIT | yes      | no        |
| EARLY_TERMINATION  | SAFETY_STOP  | no       | yes       |

Terminal means "do not bootstrap from next_state". Truncated means the episode ends
but the value of next_state is still meaningful, because the stop was imposed by the
independent safety layer and not chosen by the patient dynamics the agent learns.

Exception (D-052, Proposed; ALG-001 F-20): the Model B runner with
`continue_across_sessions=True` (pre-training and the web app) LEARNS a SESSION_COMPLETED step
as truncated, bootstrapping from the state after the last set, because the next session
continues from that level. This table still classifies the step (it stays terminal here and
in the logged `StepRecord`); only the flags passed to the agent differ.
"""

from dataclasses import dataclass
from enum import Enum

from backend.core.actions import Action
from backend.core.difficulty import DifficultyConfig, DifficultyState
from backend.core.transitions import apply_action


class StepOutcome(Enum):
    """What happened after the decision."""

    CONTINUE = "continue"
    SESSION_COMPLETED = "session_completed"
    EARLY_TERMINATION = "early_termination"


class TerminationReason(Enum):
    """Why a session ended early."""

    PATIENT_QUIT = "patient_quit"
    SAFETY_STOP = "safety_stop"


@dataclass(frozen=True)
class TransitionResult:
    """One decision step. Build it with `make_transition`, which also checks that
    `next_state` equals `apply_action(state, executed_action, config)`."""

    state: DifficultyState  # difficulty before the decision
    executed_action: Action  # action after the safety gate
    next_state: DifficultyState  # f(state, executed_action), always defined
    outcome: StepOutcome
    termination_reason: TerminationReason | None

    def __post_init__(self) -> None:
        early = self.outcome is StepOutcome.EARLY_TERMINATION
        if early and self.termination_reason is None:
            raise ValueError("EARLY_TERMINATION requires a termination_reason")
        if not early and self.termination_reason is not None:
            raise ValueError("termination_reason is only allowed with EARLY_TERMINATION")

    @property
    def is_terminal(self) -> bool:
        """True if the episode ends and the agent must not bootstrap from next_state."""
        return self.outcome is StepOutcome.SESSION_COMPLETED or (
            self.termination_reason is TerminationReason.PATIENT_QUIT
        )

    @property
    def is_truncated(self) -> bool:
        """True if the episode ends but bootstrapping from next_state is allowed."""
        return self.termination_reason is TerminationReason.SAFETY_STOP

    @property
    def ends_episode(self) -> bool:
        """True if the episode ends after this step, terminal or truncated."""
        return self.is_terminal or self.is_truncated


def _require_int(name: str, value: object) -> int:
    """Return `value` if it is an int that is not a bool, else raise TypeError."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an int, got {value!r}")
    return value


def _check_set_numbers(next_set_number: object, sets_per_session: object) -> None:
    next_set_number = _require_int("next_set_number", next_set_number)
    sets_per_session = _require_int("sets_per_session", sets_per_session)
    if sets_per_session < 2:
        raise ValueError(f"sets_per_session must be >= 2, got {sets_per_session}")
    if not 2 <= next_set_number <= sets_per_session:
        raise ValueError(
            f"next_set_number must be between 2 and {sets_per_session}, got {next_set_number}"
        )


def make_transition(
    state: DifficultyState,
    executed_action: Action,
    config: DifficultyConfig,
    *,
    next_set_number: int,
    sets_per_session: int,
    patient_stopped_early: bool,
    safety_stop: bool,
) -> TransitionResult:
    """Classify one decision step.

    `next_set_number` is the set that is played with the new difficulty (2..N).
    Precedence: safety stop, then patient quit, then session completed, else continue.
    Raises InvalidActionError if the executed action is invalid in `state`.
    """
    _check_set_numbers(next_set_number, sets_per_session)
    for name, flag in (("patient_stopped_early", patient_stopped_early), ("safety_stop", safety_stop)):
        if not isinstance(flag, bool):
            raise TypeError(f"{name} must be a bool, got {flag!r}")

    next_state = apply_action(state, executed_action, config)

    reason: TerminationReason | None = None
    if safety_stop:
        outcome, reason = StepOutcome.EARLY_TERMINATION, TerminationReason.SAFETY_STOP
    elif patient_stopped_early:
        outcome, reason = StepOutcome.EARLY_TERMINATION, TerminationReason.PATIENT_QUIT
    elif next_set_number == sets_per_session:
        outcome = StepOutcome.SESSION_COMPLETED
    else:
        outcome = StepOutcome.CONTINUE

    return TransitionResult(state, executed_action, next_state, outcome, reason)
