"""ALG-001 Phase 1: the Markov property of Model A and Model B on the simulator (PLAN sections 4 and 8.4).

Every claim below is shown EXACTLY with the reference kernel (no sampling), on [SIM] profile variants
with `session_variability_sd = 0`. Each assertion compares two exact distributions with a margin taken
from the exact values (printed in the message); the margin is below the exact gap, so the test checks
the mechanism, not a sampled number. Effects that are not mathematically implied (H-3 history beyond
p, H-4 profile mixing) are measured by `experiments/mdp_validation.py` and are NOT asserted here.

Notation: d = difficulty (Model A state), p = Model B level, j = set index, F = latent fatigue.
"""

from dataclasses import dataclass

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import simulation_example_performance_config
from backend.reward import RewardOutcome, reward_for_step, simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.episode import StepOutcome, make_transition
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import NoEasierAfterHighAccuracyConstraint, NoHarderAfterLowAccuracyConstraint
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile, profile_at_session
from backend.training.evaluation import FixedPolicy, run_policy_episode
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import TrainingConfig, make_streams, run_episode
from experiments.mdp_validation import exact_session_outcomes, exact_set_outcome, no_variability, total_variation

CONFIG = simulation_example_config()
PERFORMANCE = simulation_example_performance_config()
START = DifficultyState(2, 1, 1)


def _settings(levels: tuple[int, int, int]) -> ExerciseSettings:
    return CONFIG.settings_for(DifficultyState(*levels))


def test_set_index_changes_the_outcome_of_the_same_state_and_action() -> None:
    """H-1/H-2 (M-1): fatigue_sensitive, KEEP at (2, 1, 1): set 2 vs set 5 (each given the earlier sets completed)."""
    variant = no_variability(get_profile("fatigue_sensitive"))
    sets = exact_session_outcomes(variant, variant.reach_capacity_deg, [_settings((2, 1, 1))] * 5, PERFORMANCE)
    second, fifth = sets[1].as_array(), sets[4].as_array()
    gap = total_variation(second, fifth)
    assert gap > 0.5, f"exact TV {gap:.4f}; set 2 {second.round(4)}, set 5 {fifth.round(4)}"
    assert fifth[0] - second[0] > 0.3, f"P(quit) set 2 {second[0]:.4f}, set 5 {fifth[0]:.4f}"


def test_set_index_decides_the_terminal_flag_and_the_bonus_deterministically() -> None:
    """H-1: the same (s, a) and the same observation is CONTINUE before the last set and SESSION_COMPLETED
    (terminal, bonus b) at the last set; neither model contains j."""
    continue_step = make_transition(START, Action.KEEP, CONFIG, next_set_number=3, sets_per_session=5,
                                    patient_stopped_early=False, safety_stop=False)
    last_step = make_transition(START, Action.KEEP, CONFIG, next_set_number=5, sets_per_session=5,
                                patient_stopped_early=False, safety_stop=False)
    assert continue_step.outcome is StepOutcome.CONTINUE and not continue_step.is_terminal
    assert last_step.outcome is StepOutcome.SESSION_COMPLETED and last_step.is_terminal

    @dataclass(frozen=True)
    class _Observation:
        required_repetitions: int = 5
        completed_repetitions: int = 5
        completed: bool = True
        early_termination: bool = False
        target_accuracy: float | None = 0.8
        movement_quality: float | None = 0.7
        completion_time_s: float = 15.0

    reward = simulation_example_reward_config()
    middle = reward_for_step(_Observation(), RewardOutcome.CONTINUE, reward).total
    final = reward_for_step(_Observation(), RewardOutcome.SESSION_COMPLETED, reward).total
    assert final - middle == pytest.approx(reward.session_completion_bonus)


def test_difficulty_history_aliases_model_a_and_model_b_states() -> None:
    """H-2: two histories reach d = (2, 1, 1) after set 3 with every set completed; KEEP plays set 4.
    History E: 60, 60, then +angle to 90 deg. History H: 120, 120, then -angle to 90 deg (both single steps).
    Model A sees the same state; the exact set-4 distributions differ through F.
    Model B: F after set 3 does not depend on the hits (the F recursion has no random term), so the
    set-4 distribution given (d, p_3 = MEDIUM) equals the one given completion alone, and the same
    (d, MEDIUM) has two different successors as long as p_3 = MEDIUM has positive probability in both."""
    variant = no_variability(get_profile("fatigue_sensitive"))
    easy = [_settings((1, 1, 1))] * 2 + [_settings((2, 1, 1))] * 2
    hard = [_settings((3, 1, 1))] * 2 + [_settings((2, 1, 1))] * 2
    after_easy = exact_session_outcomes(variant, variant.reach_capacity_deg, easy, PERFORMANCE)
    after_hard = exact_session_outcomes(variant, variant.reach_capacity_deg, hard, PERFORMANCE)
    gap = total_variation(after_easy[3].as_array(), after_hard[3].as_array())
    assert gap > 0.3, f"exact TV {gap:.4f}: {after_easy[3].as_array().round(4)} vs {after_hard[3].as_array().round(4)}"
    assert after_easy[3].terms.fatigue[0] != after_hard[3].terms.fatigue[0]
    assert after_easy[2].medium > 0.1 and after_hard[2].medium > 0.1  # p_3 = MEDIUM is reachable in both


def test_gradually_improving_kernel_is_non_stationary_across_sessions() -> None:
    """H-5: set 1 at (2, 1, 1) in session 0 versus session 19 (C = 70 vs 70 + 19 * 5 = 165 deg)."""
    variant = no_variability(get_profile("gradually_improving"))
    later = profile_at_session(variant, 19)
    first = exact_set_outcome(variant, variant.reach_capacity_deg, 0.0, _settings((2, 1, 1)), PERFORMANCE).as_array()
    last = exact_set_outcome(later, later.reach_capacity_deg, 0.0, _settings((2, 1, 1)), PERFORMANCE).as_array()
    gap = total_variation(first, last)
    assert gap > 0.8, f"exact TV {gap:.4f}: {first.round(4)} vs {last.round(4)}"


@pytest.mark.parametrize(("name", "margin"), [("fatigue_sensitive", 0.5), ("intermediate", 0.05)])
def test_d052_bootstrap_state_differs_from_the_next_session_start(name: str, margin: float) -> None:
    """H-8 / M-4: after 5 completed KEEP sets at (2, 1, 1), D-052 bootstraps from (d, p_5) as if a sixth set
    followed with F = (1 - rho) F_end; the next session really starts with F = 0. Exact TVs: about 0.644
    (fatigue_sensitive) and 0.077 (intermediate, the default profile); the margins are below them."""
    variant = no_variability(get_profile(name))
    sets = exact_session_outcomes(variant, variant.reach_capacity_deg, [_settings((2, 1, 1))] * 5, PERFORMANCE)
    carried = (1.0 - variant.recovery_between_sets) * sets[4].fatigue_end
    as_if_continuing = exact_set_outcome(variant, variant.reach_capacity_deg, carried, _settings((2, 1, 1)), PERFORMANCE)
    next_session = exact_set_outcome(variant, variant.reach_capacity_deg, 0.0, _settings((2, 1, 1)), PERFORMANCE)
    gap = total_variation(as_if_continuing.as_array(), next_session.as_array())
    assert gap > margin, f"exact TV {gap:.4f} (carried F {carried:.4f})"


class _RecordingPatient:
    """Wraps a SyntheticPatient and keeps every played set (the runners only read `observation`)."""

    def __init__(self, inner: SyntheticPatient) -> None:
        self.inner = inner
        self.played: list[SetResult] = []

    def start_session(self) -> None:
        self.inner.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self.inner.perform_set(settings)
        self.played.append(result)
        return result


def test_no_decision_ever_sees_a_missing_accuracy() -> None:
    """H-10 / F-6: in seeded runs of both runners and the frozen evaluation (all six profiles, guarded gate),
    every set that is followed by a decision was completed and has an accuracy."""
    gate = SafetyGate(CONFIG, [NoHarderAfterLowAccuracyConstraint(0.6), NoEasierAfterHighAccuracyConstraint(0.9)])
    config = TrainingConfig(difficulty=CONFIG, reward=simulation_example_reward_config(), initial_state=START,
                            sets_per_session=5, episodes=1)
    for profile_index, name in enumerate(PROFILE_NAMES):
        streams = make_streams(300 + profile_index)
        agent_a = QLearningAgent(StateSpace(CONFIG).size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
        agent_b = DynaQAgent(ModelBStateSpace(CONFIG).size, NUMBER_OF_ACTIONS, spec_example_config(),
                             DynaQConfig(planning_steps=0), np.random.default_rng([1, profile_index]), streams.planning)
        recorders = [_RecordingPatient(SyntheticPatient(get_profile(name), streams.patient)) for _ in range(3)]
        decisions = 0
        for episode in range(15):
            log_a = run_episode(agent_a, recorders[0], gate, config, episode)
            log_b, _ = run_episode_model_b(agent_b, recorders[1], gate, config, PERFORMANCE, episode,
                                           continue_across_sessions=True)
            log_e = run_policy_episode(FixedPolicy(), recorders[2], gate, config, episode)
            decisions += len(log_a.steps) + len(log_b.steps) + len(log_e.steps)
        assert decisions > 0
        for recorder in recorders:
            for result in recorder.played:
                observation = result.observation
                if not observation.early_termination:
                    assert observation.target_accuracy is not None
