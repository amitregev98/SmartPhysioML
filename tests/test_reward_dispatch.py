"""Tests of the reward dispatch of the training loops (DEV-009, D-064 Proposed; recovered in INT-001).

Covers the INT-001 subset of DEV-009 (PLAN §4.8): the default path is the default reward
(AC-2), kappa = 0 gives the same StepRecords as the default on a full seeded run (AC-14 first
bullet), the discount guard (AC-15), the TrainingConfig validation of AC-7 and the CLI smoke of
AC-16. The change-cost forwarding of AUD-002 B-01 is checked here at the dispatch level.
All values are [SIM] examples, not clinical.
"""

from dataclasses import replace
import json
from pathlib import Path

import pytest

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import (
    STRATEGY_NAMES,
    ChallengeShapingConfig,
    DifficultyWeightedReward,
    GatedImprovementReward,
    PotentialShapingReward,
    RewardOutcome,
    reward_for_step,
    simulation_example_reward_config,
)
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training.reward_dispatch import advance_reference, initial_reference, step_reward
from backend.training.runner import TrainingConfig, TrainingLog, make_streams, run_training
from experiments import run_experiments, train_agent
from tests.test_reward_strategies import Obs

DIFFICULTY = simulation_example_config()
SPACE = StateSpace(DIFFICULTY)
REWARD = simulation_example_reward_config()
SPEC_LIKE = replace(
    REWARD,
    accuracy_weight=0.0,
    challenge=ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, floor=-1.0, ramp_high=0.1),
    change_cost=0.25,
)
START = DifficultyState(2, 1, 1)
OBS = Obs(5, 5, True, False, 0.8, 0.7, 25.0)


def config(**overrides: object) -> TrainingConfig:
    values: dict = dict(difficulty=DIFFICULTY, reward=REWARD, initial_state=START, sets_per_session=5, episodes=60)
    values.update(overrides)
    return TrainingConfig(**values)


# --- dispatch -------------------------------------------------------------------------------------


@pytest.mark.parametrize("changed", [False, True])
def test_default_path_is_the_default_reward_with_the_change_flag(changed: bool) -> None:
    for reward in (REWARD, SPEC_LIKE):
        training = config(reward=reward)
        got = step_reward(
            training, observation=OBS, outcome=RewardOutcome.CONTINUE, state=START,
            next_state=START, reference=None, difficulty_changed=changed,
        )
        assert got == reward_for_step(OBS, RewardOutcome.CONTINUE, reward, difficulty_changed=changed).total


def test_default_change_cost_zero_keeps_the_pre_int001_total_bit_for_bit() -> None:
    training = config()
    for changed in (False, True):
        got = step_reward(
            training, observation=OBS, outcome=RewardOutcome.CONTINUE, state=START,
            next_state=START, reference=None, difficulty_changed=changed,
        )
        assert got == reward_for_step(OBS, RewardOutcome.CONTINUE, REWARD).total


def test_strategy_path_forwards_the_change_flag() -> None:
    strategy = DifficultyWeightedReward(SPEC_LIKE, kappa=0.0)
    training = config(reward=SPEC_LIKE, reward_strategy=strategy)
    kept = step_reward(training, observation=OBS, outcome=RewardOutcome.CONTINUE, state=START,
                       next_state=START, reference=None, difficulty_changed=False)
    changed = step_reward(training, observation=OBS, outcome=RewardOutcome.CONTINUE, state=START,
                          next_state=START, reference=None, difficulty_changed=True)
    assert kept - changed == pytest.approx(0.25, abs=1e-12)


def test_references_are_none_without_a_history_strategy_and_scores_with_one() -> None:
    assert initial_reference(config(), OBS) is None
    assert advance_reference(config(), None, OBS) is None
    gated = GatedImprovementReward(REWARD)
    training = config(reward_strategy=gated)
    first = initial_reference(training, OBS)
    assert first is not None and 0.0 <= first <= 1.0
    assert advance_reference(training, first, Obs(5, 5, True, False, 0.4, 0.4, 25.0)) != first


# --- TrainingConfig validation (AC-7 subset) -------------------------------------------------------


def test_training_config_rejects_a_strategy_with_another_base_and_a_non_strategy() -> None:
    with pytest.raises(ValueError, match="base"):
        config(reward_strategy=DifficultyWeightedReward(SPEC_LIKE))
    with pytest.raises(TypeError, match="reward_strategy"):
        config(reward_strategy="difficulty_weighted")


# --- kappa = 0 full-run identity (AC-14 first bullet) ----------------------------------------------


def train(training: TrainingConfig, seed: int, *, dyna: bool) -> TrainingLog:
    streams = make_streams(seed)
    if dyna:
        agent: QLearningAgent = DynaQAgent(
            SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=5),
            streams.exploration, streams.planning,
        )
    else:
        agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    patient = SyntheticPatient(get_profile("intermediate"), streams.patient)
    return run_training(agent, patient, SafetyGate(DIFFICULTY), training)


@pytest.mark.parametrize("dyna", [False, True])
@pytest.mark.parametrize("seed", [2026, 7])
def test_kappa_zero_full_run_gives_the_same_step_records_as_the_default(seed: int, dyna: bool) -> None:
    default = train(config(), seed, dyna=dyna)
    identity = train(config(reward_strategy=DifficultyWeightedReward(REWARD, kappa=0.0)), seed, dyna=dyna)
    assert default.episodes == identity.episodes
    assert sum(len(e.steps) for e in default.episodes) > 0


def test_a_non_identity_strategy_changes_the_logged_rewards() -> None:
    default = train(config(), 2026, dyna=False)
    weighted = train(config(reward_strategy=DifficultyWeightedReward(REWARD, kappa=1.0)), 2026, dyna=False)
    assert [s.reward for e in default.episodes for s in e.steps] != [s.reward for e in weighted.episodes for s in e.steps]


# --- discount guard (AC-15) -----------------------------------------------------------------------


def test_potential_shaping_discount_must_equal_the_agent_discount() -> None:
    gamma = spec_example_config().discount
    with pytest.raises(ValueError, match="discount"):
        train(config(reward_strategy=PotentialShapingReward(REWARD, discount=gamma / 2)), 1, dyna=False)
    log = train(config(reward_strategy=PotentialShapingReward(REWARD, discount=gamma)), 1, dyna=False)
    assert log.episodes


# --- CLI smoke (AC-16) ----------------------------------------------------------------------------


@pytest.mark.parametrize("name", STRATEGY_NAMES)
def test_train_agent_runs_every_strategy_and_labels_only_non_default(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert train_agent.main(["--episodes", "3", "--reward-strategy", name]) == 0
    out = capsys.readouterr().out
    if name == "default":
        assert "reward strategy" not in out
    else:
        assert f"reward strategy: {name}" in out
        assert "EXPERIMENTAL" in out


def test_train_agent_default_flag_prints_the_same_as_no_flag(capsys: pytest.CaptureFixture[str]) -> None:
    assert train_agent.main(["--episodes", "3"]) == 0
    plain = capsys.readouterr().out
    assert train_agent.main(["--episodes", "3", "--reward-strategy", "default"]) == 0
    assert capsys.readouterr().out == plain


def test_unknown_strategy_is_an_argparse_error() -> None:
    for main in (train_agent.main, run_experiments.main):
        with pytest.raises(SystemExit) as raised:
            main(["--reward-strategy", "nope"])
        assert raised.value.code == 2


@pytest.mark.parametrize("name", STRATEGY_NAMES)
def test_run_experiments_quick_runs_every_strategy(name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_dir = tmp_path / name
    argv = ["--quick", "--no-svg", "--profiles", "intermediate", "--out-dir", str(out_dir), "--reward-strategy", name]
    assert run_experiments.main(argv) == 0
    manifest = json.loads((out_dir / "config.json").read_text(encoding="utf-8"))
    printed = capsys.readouterr().out
    if name == "default":
        assert "reward_strategy" not in manifest and "reward_strategy_caveat" not in manifest
        assert "Reward strategy" not in printed
    else:
        assert manifest["reward_strategy"] == name
        assert run_experiments.strategy_caveat(name) in printed
