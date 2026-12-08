"""The safety gate: final say over the action proposed by the agent (SIMULATION-ONLY).

Permitted actions = (actions valid in the level range) intersected with the actions
permitted by every constraint. With no constraints, only the level bounds apply.

The gate fails closed: a constraint that returns something other than a frozenset of
actions, or that does not permit KEEP, raises `SafetyConfigurationError`.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from backend.core.actions import Action, ensure_action
from backend.core.difficulty import DifficultyConfig, DifficultyState
from backend.core.transitions import InvalidActionError, is_valid_action, valid_actions
from backend.safety.constraints import SafetyConstraint, SafetyContext

# Action executed when a valid proposal is not permitted.
FALLBACK_ACTION: Action = Action.KEEP


class SafetyConfigurationError(ValueError):
    """Raised when a safety constraint is misconfigured or misbehaves."""


@dataclass(frozen=True)
class SafetyDecision:
    """Result of reviewing one proposed action. Both actions are kept (open question Q-6)."""

    proposed_action: Action
    executed_action: Action
    overridden: bool
    reasons: tuple[str, ...]  # names of the constraints that rejected the proposal


class SafetyGate:
    """Combines constraints and reviews proposed actions. Holds no mutable state."""

    def __init__(self, config: DifficultyConfig, constraints: Sequence[SafetyConstraint] = ()) -> None:
        names = [constraint.name for constraint in constraints]
        if len(set(names)) != len(names):
            raise ValueError(f"constraint names must be unique, got {names}")
        self._config = config
        self._constraints = tuple(constraints)

    def _constraint_results(
        self, state: DifficultyState, context: SafetyContext
    ) -> list[tuple[str, frozenset[Action]]]:
        """Ask every constraint, checking that each answer is well formed."""
        results = []
        for constraint in self._constraints:
            permitted = constraint.permitted_actions(state, self._config, context)
            if not isinstance(permitted, frozenset) or not all(isinstance(a, Action) for a in permitted):
                raise SafetyConfigurationError(
                    f"constraint '{constraint.name}' must return a frozenset of Action, got {permitted!r}"
                )
            if FALLBACK_ACTION not in permitted:
                raise SafetyConfigurationError(
                    f"constraint '{constraint.name}' does not permit {FALLBACK_ACTION.name}"
                )
            results.append((constraint.name, permitted))
        return results

    def permitted_actions(self, state: DifficultyState, context: SafetyContext) -> frozenset[Action]:
        """Actions that are valid in `state` and permitted by every constraint."""
        permitted = frozenset(valid_actions(state, self._config))
        for _, constraint_permitted in self._constraint_results(state, context):
            permitted = permitted & constraint_permitted
        return permitted

    def review(self, state: DifficultyState, proposed_action: Action, context: SafetyContext) -> SafetyDecision:
        """Return the action to execute.

        An invalid proposal (level out of bounds) is an agent bug and raises
        InvalidActionError. A valid but not permitted proposal is replaced by
        `FALLBACK_ACTION`, and the rejecting constraint names are recorded.
        """
        ensure_action(proposed_action)
        if not is_valid_action(state, proposed_action, self._config):
            raise InvalidActionError(state, proposed_action)

        rejecting = tuple(
            name
            for name, permitted in self._constraint_results(state, context)
            if proposed_action not in permitted
        )
        if not rejecting:
            return SafetyDecision(proposed_action, proposed_action, False, ())
        return SafetyDecision(proposed_action, FALLBACK_ACTION, True, rejecting)
