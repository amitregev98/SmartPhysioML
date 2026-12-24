"""ALG-001 Phase 1: deterministic properties of the Model A MDP (PLAN section 8.1).

Exhaustive over the 60 states x 7 actions of the [SIM] configuration. Existing tests that cover
part of this are `tests/test_transitions.py` (count formula, corner sets) and `tests/test_spaces.py`
(index bijection); the checks below enumerate independently so the specification numbers of
ALG-001 (326 valid pairs, reachability, within-session unreachable states) are tested directly.
"""

import itertools
from collections import deque

import pytest

from backend.core.actions import Action, action_effect, difficulty_direction
from backend.core.difficulty import DIMENSIONS, DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action, is_valid_action, valid_actions
from backend.rl.spaces import StateSpace
from backend.safety.constraints import (
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
    SafetyContext,
)
from backend.safety.gate import SafetyGate

CONFIG = simulation_example_config()
SPACE = StateSpace(CONFIG)
COUNTS = CONFIG.level_counts  # (5, 3, 4)
START = DifficultyState(2, 1, 1)  # INITIAL_LEVELS of the experiments [SIM]
SETS_PER_SESSION = 5  # DEFAULT_SETS_PER_SESSION [SIM]: N - 1 = 4 decisions per session
INVERSE = {
    Action.INCREASE_ANGLE: Action.DECREASE_ANGLE,
    Action.DECREASE_ANGLE: Action.INCREASE_ANGLE,
    Action.INCREASE_ZONE: Action.DECREASE_ZONE,
    Action.DECREASE_ZONE: Action.INCREASE_ZONE,
    Action.INCREASE_REPS: Action.DECREASE_REPS,
    Action.DECREASE_REPS: Action.INCREASE_REPS,
}


def _all_states() -> list[DifficultyState]:
    return [DifficultyState(a, z, r) for a, z, r in itertools.product(*(range(n) for n in COUNTS))]


def _guarded_gate() -> SafetyGate:
    return SafetyGate(CONFIG, [NoHarderAfterLowAccuracyConstraint(0.6), NoEasierAfterHighAccuracyConstraint(0.9)])


def test_every_state_action_pair_follows_the_single_step_rule() -> None:
    """Valid iff the new level is in range; a valid move changes one coordinate by exactly one."""
    for state, action in itertools.product(_all_states(), Action):
        effect = action_effect(action)
        if effect is None:
            assert is_valid_action(state, action, CONFIG)
            assert apply_action(state, action, CONFIG) == state
            continue
        dimension, change = effect
        new_level = state.level(dimension) + change
        in_range = 0 <= new_level < CONFIG.level_count(dimension)
        assert is_valid_action(state, action, CONFIG) == in_range
        if not in_range:
            with pytest.raises(InvalidActionError):
                apply_action(state, action, CONFIG)
            continue
        after = apply_action(state, action, CONFIG)
        differences = [abs(after.level(d) - state.level(d)) for d in DIMENSIONS]
        assert sorted(differences) == [0, 0, 1]
        assert apply_action(after, INVERSE[action], CONFIG) == state  # inverse pair returns to s


def test_valid_pair_count_and_per_state_range_from_an_independent_count() -> None:
    """|Valid(s)| = 1 + #dims not at the top + #dims not at the bottom; sum 326; 8 corners have 4, 6 interior states 7."""
    sizes = {}
    for state in _all_states():
        expected = 1 + sum(state.level(d) < n - 1 for d, n in zip(DIMENSIONS, COUNTS)) + sum(
            state.level(d) > 0 for d in DIMENSIONS
        )
        sizes[state] = len(valid_actions(state, CONFIG))
        assert sizes[state] == expected
        assert Action.KEEP in valid_actions(state, CONFIG)
    assert sum(sizes.values()) == 326
    assert min(sizes.values()) == 4 and max(sizes.values()) == 7
    corners = [s for s in sizes if all(s.level(d) in (0, n - 1) for d, n in zip(DIMENSIONS, COUNTS))]
    interior = [s for s in sizes if all(0 < s.level(d) < n - 1 for d, n in zip(DIMENSIONS, COUNTS))]
    assert len(corners) == 8 and all(sizes[s] == 4 for s in corners)
    assert [s for s in sizes if sizes[s] == 4] == corners
    assert len(interior) == (5 - 2) * (3 - 2) * (4 - 2) == 6
    assert sorted(s for s in sizes if sizes[s] == 7) == sorted(interior)


def test_index_is_row_major_and_a_bijection() -> None:
    for index, state in enumerate(_all_states()):
        a, z, r = state.as_tuple()
        assert SPACE.index_of(state) == (a * COUNTS[1] + z) * COUNTS[2] + r == index
        assert SPACE.state_at(index) == state


def _shortest_decisions(start: DifficultyState) -> dict[DifficultyState, int]:
    """Breadth-first search over s' = f(s, a), a in Valid(s)."""
    distance = {start: 0}
    queue = deque([start])
    while queue:
        state = queue.popleft()
        for action in valid_actions(state, CONFIG):
            after = apply_action(state, action, CONFIG)
            if after not in distance:
                distance[after] = distance[state] + 1
                queue.append(after)
    return distance


def test_reachability_from_the_start_state_equals_the_l1_distance() -> None:
    """All 60 states are reachable; the minimum number of decisions is the L1 distance in level space."""
    distance = _shortest_decisions(START)
    assert len(distance) == SPACE.size == 60
    for state, steps in distance.items():
        assert steps == sum(abs(x - y) for x, y in zip(state.as_tuple(), START.as_tuple()))


def test_states_unreachable_within_one_session_from_the_start() -> None:
    """F-14: one session has N - 1 = 4 decisions; exactly the 4 states at L1 distance 5 need two sessions."""
    distance = _shortest_decisions(START)
    far = sorted(state.as_tuple() for state, steps in distance.items() if steps > SETS_PER_SESSION - 1)
    # Independent enumeration: |a - 2| <= 2, |z - 1| <= 1, |r - 1| <= 2, so L1 = 5 needs a in {0, 4},
    # z in {0, 2} and r = 3.
    assert far == [(0, 0, 3), (0, 2, 3), (4, 0, 3), (4, 2, 3)]


def test_accuracy_guards_do_not_change_reachability() -> None:
    """At a MEDIUM accuracy both guards are inactive, so the guarded mask equals Valid(s) everywhere."""
    gate = _guarded_gate()
    for state in _all_states():
        context = SafetyContext(completed_sets=1, last_target_accuracy=0.75)
        assert gate.permitted_actions(state, context) == frozenset(valid_actions(state, CONFIG))


def test_worked_transition_examples() -> None:
    """The examples of the ALG-001 MDP specification (IMPLEMENTATION.md, section 5)."""
    assert apply_action(START, Action.INCREASE_ANGLE, CONFIG) == DifficultyState(3, 1, 1)
    easier = apply_action(START, Action.INCREASE_ZONE, CONFIG)
    assert easier == DifficultyState(2, 2, 1) and difficulty_direction(Action.INCREASE_ZONE) == -1
    with pytest.raises(InvalidActionError):
        apply_action(DifficultyState(0, 0, 0), Action.DECREASE_ANGLE, CONFIG)
    assert set(valid_actions(DifficultyState(4, 2, 3), CONFIG)) == {
        Action.KEEP, Action.DECREASE_ANGLE, Action.DECREASE_ZONE, Action.DECREASE_REPS,
    }


def test_model_a_mask_with_accuracy_guards_depends_on_an_accuracy_outside_the_state() -> None:
    """F-5 / H-6: the same Model A index gets three different permitted sets for three accuracies."""
    gate = _guarded_gate()
    masks = {
        accuracy: gate.permitted_actions(START, SafetyContext(completed_sets=1, last_target_accuracy=accuracy))
        for accuracy in (0.5, 0.75, 0.95)
    }
    assert len(set(masks.values())) == 3
    assert all(difficulty_direction(a) <= 0 for a in masks[0.5])
    assert all(difficulty_direction(a) >= 0 for a in masks[0.95])
    assert masks[0.75] == frozenset(valid_actions(START, CONFIG))
    assert SPACE.index_of(START) == 2 * 3 * 4 + 1 * 4 + 1  # one index, three masks
