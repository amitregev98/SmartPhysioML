"""Reviewer tool (ALG-001 review, cycle 1): in-memory mutation checks of the ALG-001 tests.

Not a pytest module (no `test_` prefix). It NEVER edits a file: each mutant replaces one function
in memory (directly, or by re-executing the module source with one textual replacement in the
module's own namespace) BEFORE pytest imports the test modules, then runs the given tests.
Exit code 0 = the tests still pass (mutant SURVIVED); non-zero = the tests caught the mutant.

Usage, from the project root:

    .venv/Scripts/python.exe tests/review/alg001_mutation_harness.py <mutant> <pytest args...>
    .venv/Scripts/python.exe tests/review/alg001_mutation_harness.py --list
"""

from __future__ import annotations

import inspect
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402


def _rewrite(module: ModuleType, old: str, new: str) -> None:
    """Re-execute `module`'s source with one replacement, in the module's own namespace."""
    source = inspect.getsource(module)
    if source.count(old) != 1:
        raise SystemExit(f"mutation anchor not found exactly once in {module.__name__}: {old!r}")
    exec(compile(source.replace(old, new), str(module.__file__), "exec"), module.__dict__)


def level_strict() -> None:
    """performance_level uses > instead of >= at both thresholds."""
    import backend.core.performance as module

    _rewrite(module, "value >= config.high_from", "value > config.high_from")


def level_strict_medium() -> None:
    import backend.core.performance as module

    _rewrite(module, "value >= config.medium_from", "value > config.medium_from")


def td_ignores_terminal() -> None:
    """td_target bootstraps even when terminal (over every action of s' when no mask is given)."""
    import backend.rl.q_learning as module

    _rewrite(module, "            return reward  # y = r: nothing follows a terminal step\n",
             "            next_mask = np.ones(self._q.shape[1], dtype=bool) if next_mask is None else next_mask\n")


def td_unmasked_max() -> None:
    """td_target takes the max over ALL actions of s' instead of the masked max."""
    import backend.rl.q_learning as module

    _rewrite(module, "next_value = float(self._q[next_state][next_mask].max())",
             "next_value = float(self._q[next_state].max())")


def td_wrong_discount() -> None:
    """td_target uses gamma = 0.85 instead of the configured 0.9."""
    import backend.rl.q_learning as module

    _rewrite(module, "return reward + self._config.discount * next_value",
             "return reward + 0.85 * next_value")


def guard_inclusive() -> None:
    """D-048 guard fires at accuracy == threshold too (<= instead of <)."""
    import backend.safety.constraints as module

    _rewrite(module, "if accuracy is None or accuracy >= self.threshold:\n            return frozenset(Action)\n"
                     "        return frozenset(action for action in Action if difficulty_direction(action) <= 0)",
             "if accuracy is None or accuracy > self.threshold:\n            return frozenset(Action)\n"
             "        return frozenset(action for action in Action if difficulty_direction(action) <= 0)")


def d071_noop() -> None:
    """The D-071 validation does nothing (the pre-ALG-001 behaviour)."""
    import backend.training.model_b_runner as module

    _rewrite(module, "    if not observation.early_termination and observation.target_accuracy is None:\n",
             "    if False:\n")


def quit_bootstraps_under_d052() -> None:
    """Under D-052 a PATIENT_QUIT is also learned as truncated (bootstrapped)."""
    import backend.training.model_b_runner as module

    _rewrite(module,
             "bootstrap_completed = continue_across_sessions and outcome is RewardOutcome.SESSION_COMPLETED",
             "bootstrap_completed = continue_across_sessions and outcome in "
             "(RewardOutcome.SESSION_COMPLETED, RewardOutcome.PATIENT_QUIT)")


def d052_ignored() -> None:
    """continue_across_sessions has no effect (the completed last step stays terminal)."""
    import backend.training.model_b_runner as module

    _rewrite(module,
             "bootstrap_completed = continue_across_sessions and outcome is RewardOutcome.SESSION_COMPLETED",
             "bootstrap_completed = False")


def kernel_no_recovery() -> None:
    """Exact kernel: no between-set recovery F <- (1 - rho) F."""
    import experiments.mdp_validation as module

    _rewrite(module, "fatigue = (1.0 - profile.recovery_between_sets) * fatigue",
             "fatigue = 1.0 * fatigue")


def kernel_aim_shift() -> None:
    """Exact kernel: aim uses 1.02 C instead of C (a 2 % capacity error)."""
    import experiments.mdp_validation as module

    _rewrite(module, "mean_error = min(theta, capacity) - theta", "mean_error = min(theta, 1.02 * capacity) - theta")


def kernel_strain_scale() -> None:
    """Exact kernel: strain uses 1.1 F instead of F."""
    import experiments.mdp_validation as module

    _rewrite(module, "strain = max(0.0, demand - 1.0) + fatigue  # s_k",
             "strain = max(0.0, demand - 1.0) + 1.1 * fatigue  # s_k")


def simulator_no_recovery() -> None:
    """Simulator: no between-set recovery (the kernel is unchanged)."""
    import backend.simulation.patient as module

    _rewrite(module, "self._fatigue = (1.0 - p.recovery_between_sets) * self._fatigue",
             "self._fatigue = 1.0 * self._fatigue")


def none() -> None:
    """No mutation (control run)."""


MUTANTS: dict[str, Callable[[], None]] = {
    f.__name__: f for f in (
        level_strict, level_strict_medium, td_ignores_terminal, td_unmasked_max, td_wrong_discount,
        guard_inclusive, d071_noop, quit_bootstraps_under_d052, d052_ignored, kernel_no_recovery,
        kernel_aim_shift, kernel_strain_scale, simulator_no_recovery, none,
    )
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] == "--list":
        for name, function in MUTANTS.items():
            print(f"{name}: {function.__doc__}")
        return 0
    MUTANTS[argv[0]]()
    return int(pytest.main(["-q", "-p", "no:cacheprovider", *argv[1:]]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
