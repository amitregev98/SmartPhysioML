"""`difficulty_index` moved to `backend.core.difficulty` (DEV-009, D-064; recovered in INT-001).

AC-15 / C-7: the function is the same object in `experiments.analysis` (main's web-agent
scripts import it from there) and its values on all 60 states equal a literal re-implementation
of the D-042 formula D = (h_angle + h_zone + h_reps) / 3.
"""

from fractions import Fraction

from backend.core.difficulty import DIMENSIONS, HARDER_DIRECTION, difficulty_index, simulation_example_config
from backend.rl.spaces import StateSpace
import experiments.analysis

CONFIG = simulation_example_config()
SPACE = StateSpace(CONFIG)


def literal_index(levels: tuple[int, ...]) -> float:
    """D-042 by hand, per dimension h = level/(n-1) (harder up) or (n-1-level)/(n-1) (harder down)."""
    total = 0.0
    for dimension, level in zip(DIMENSIONS, levels):
        count = CONFIG.level_count(dimension)
        if count == 1:
            part = 0.0
        elif HARDER_DIRECTION[dimension] == +1:
            part = level / (count - 1)
        else:
            part = (count - 1 - level) / (count - 1)
        total += part
    return total / len(DIMENSIONS)


def test_experiments_analysis_re_exports_the_same_function_object() -> None:
    assert experiments.analysis.difficulty_index is difficulty_index


def test_values_on_all_60_states_equal_the_literal_formula_bit_for_bit() -> None:
    assert SPACE.size == 60
    for index in range(SPACE.size):
        state = SPACE.state_at(index)
        assert difficulty_index(state, CONFIG) == literal_index(state.as_tuple())


def test_index_range_and_extremes() -> None:
    values = [difficulty_index(SPACE.state_at(i), CONFIG) for i in range(SPACE.size)]
    assert min(values) == 0.0 and max(values) == 1.0
    assert all(0.0 <= v <= 1.0 for v in values)
    # Exact rational check: D(s) equals the exact mean of the three level fractions up to one rounding.
    for index in range(SPACE.size):
        state = SPACE.state_at(index)
        exact = Fraction(0)
        for dimension, level in zip(DIMENSIONS, state.as_tuple()):
            count = CONFIG.level_count(dimension)
            up = HARDER_DIRECTION[dimension] == +1
            exact += Fraction(level if up else count - 1 - level, count - 1)
        assert abs(Fraction(difficulty_index(state, CONFIG)) - exact / 3) < Fraction(1, 10**12)
