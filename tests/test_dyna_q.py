"""Tests of Dyna-Q (backend/rl/dyna_q.py, DEV-007). All numbers are [SIM] test values.

The hand examples D1-D3 are traced in workflow/tasks/DEV-007/PLAN.md section 4.6 on a toy MDP:
3 states, 3 actions, alpha = 0.1, gamma = 0.9, Q0 = 0,
masks M(0) = [T, T, F], M(1) = [T, T, T], M(2) = [T, F, T].
"""

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind, ModelOutcome
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import TrainingConfig, make_streams, run_training

TOL = 1e-12
M0 = np.array([True, True, False])
M1 = np.array([True, True, True])
M2 = np.array([True, False, True])
BOTH_KINDS = [ModelKind.LAST_OBSERVATION, ModelKind.ALL_OUTCOMES]


def toy_config(initial_q: float = 0.0, epsilon: float = 0.5) -> QLearningConfig:
    return QLearningConfig(0.1, 0.9, EpsilonSchedule(epsilon, 1.0, 0.0), initial_q)


def toy_agent(
    n: int = 0,
    kind: ModelKind = ModelKind.LAST_OBSERVATION,
    *,
    exploration_seed: int = 1,
    planning_seed: int = 2,
    initial_q: float = 0.0,
    n_states: int = 3,
) -> DynaQAgent:
    return DynaQAgent(
        n_states,
        3,
        toy_config(initial_q),
        DynaQConfig(n, kind),
        np.random.default_rng(exploration_seed),
        np.random.default_rng(planning_seed),
    )


def learn(agent: QLearningAgent, s: int, a: int, r: float, s2: int, mask: np.ndarray | None, kind: str = "normal") -> None:
    agent.learn(s, a, r, s2, mask, terminal=kind == "terminal", truncated=kind == "truncated")


# --- AC-1, AC-2: structure and validation ------------------------------------------------------


def test_dyna_q_subclasses_q_learning_and_overrides_only_learn() -> None:
    assert issubclass(DynaQAgent, QLearningAgent)
    overridden = {
        name
        for name in vars(DynaQAgent)
        if name in vars(QLearningAgent) and not (name.startswith("__") and name != "__init__")
    }
    assert overridden == {"__init__", "learn"}


def test_config_validation() -> None:
    assert DynaQConfig(0).model_kind is ModelKind.LAST_OBSERVATION
    for bad in (-1,):
        with pytest.raises(ValueError):
            DynaQConfig(bad)
    for bad_type in (1.5, True, "3", None):
        with pytest.raises(TypeError):
            DynaQConfig(bad_type)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int planning_steps must be rejected
    with pytest.raises(TypeError):
        DynaQConfig(1, "last")  # pyright: ignore[reportArgumentType]  # invalid-input: a string is not a ModelKind


def test_constructor_validation() -> None:
    explore = np.random.default_rng(1)
    with pytest.raises(ValueError):
        DynaQAgent(3, 3, toy_config(), DynaQConfig(1), explore, explore)  # same generator object
    with pytest.raises(TypeError):
        DynaQAgent(3, 3, toy_config(), DynaQConfig(1), explore, 5)  # pyright: ignore[reportArgumentType]  # invalid-input: an int is not a planning Generator
    with pytest.raises(TypeError):
        DynaQAgent(3, 3, toy_config(), 100, explore, np.random.default_rng(2))  # pyright: ignore[reportArgumentType]  # invalid-input: an int is not a DynaQConfig


def test_plan_pair_on_an_unobserved_pair_raises_key_error_and_plan_on_an_empty_model_raises_runtime_error() -> None:
    agent = toy_agent(0)
    with pytest.raises(KeyError):
        agent.plan_pair(0, 0)
    with pytest.raises(KeyError):
        agent.model_outcomes(0, 0)
    with pytest.raises(RuntimeError):
        agent.plan(1)
    agent.plan(0)  # nothing to do, nothing to fail
    assert agent.planning_updates == 0
    with pytest.raises(IndexError):
        agent.plan_pair(3, 0)
    with pytest.raises(TypeError):
        agent.plan(1.0)  # pyright: ignore[reportArgumentType]  # invalid-input: a float number of planning steps must be rejected
    with pytest.raises(ValueError):
        agent.plan(-1)


def test_a_failed_learn_changes_nothing() -> None:
    agent = toy_agent(3)
    with pytest.raises(ValueError):
        agent.learn(0, 1, 1.0, 1, None, terminal=False, truncated=False)  # mask missing
    assert agent.observed_pairs == () and agent.real_steps == 0 and agent.planning_updates == 0
    assert not agent.q_table.any()


# --- AC-6: hand examples D1, D2, D3 ------------------------------------------------------------


def test_d1_one_real_step_with_two_planning_steps() -> None:
    agent = toy_agent(2)
    learn(agent, 0, 1, 2.0, 1, M1)
    # direct 0.2, planning 0.2 + 0.1 * (2 - 0.2) = 0.38, planning 0.38 + 0.1 * (2 - 0.38) = 0.542
    assert agent.q_table[0, 1] == pytest.approx(0.542, abs=TOL)
    assert agent.q_table[0, 1] == pytest.approx(2 - 2 * 0.9**3, abs=TOL)  # closed form
    assert agent.real_steps == 1 and agent.planning_updates == 2
    assert agent.observed_pairs == ((0, 1),)
    assert agent.update_counts[0, 1] == 1  # planning does not count as a real update
    q = agent.q_table
    q[0, 1] = 0.0
    assert not q.any()  # no other entry was touched


def test_d1_intermediate_values_show_the_order_direct_then_model_then_planning() -> None:
    q_only = toy_agent(0)
    learn(q_only, 0, 1, 2.0, 1, M1)
    assert q_only.q_table[0, 1] == pytest.approx(0.2, abs=TOL)  # the direct update alone
    one = toy_agent(1)
    learn(one, 0, 1, 2.0, 1, M1)
    # planning already sees the stored outcome AND the direct value 0.2
    assert one.q_table[0, 1] == pytest.approx(0.38, abs=TOL)


def test_d2_explicit_planning_updates() -> None:
    agent = toy_agent(0)
    learn(agent, 2, 0, -1.0, 2, M2)  # (a) Q(2,0) = -0.1
    learn(agent, 1, 1, 3.0, 0, None, "terminal")  # (b) Q(1,1) = 0.3
    learn(agent, 2, 2, -2.0, 2, M2)  # (c) y = -2 + 0.9 * max(-0.1, 0) -> Q(2,2) = -0.2
    q = agent.q_table
    assert q[2, 0] == pytest.approx(-0.1, abs=TOL)
    assert q[1, 1] == pytest.approx(0.3, abs=TOL)
    assert q[2, 2] == pytest.approx(-0.2, abs=TOL)

    delta = agent.plan_pair(1, 1)  # terminal entry: y = r = 3, delta = 2.7
    assert delta == pytest.approx(2.7, abs=TOL)
    assert agent.q_table[1, 1] == pytest.approx(0.57, abs=TOL)

    delta = agent.plan_pair(2, 0)  # masked max over {0, 2} of (-0.1, -0.2): y = -1 - 0.09 = -1.09
    assert delta == pytest.approx(-0.99, abs=TOL)
    assert agent.q_table[2, 0] == pytest.approx(-0.199, abs=TOL)  # an unmasked max would give -0.19

    with pytest.raises(KeyError):
        agent.plan_pair(0, 0)
    assert agent.real_steps == 3 and agent.planning_updates == 2
    q = agent.q_table
    for untouched in ((2, 1), (0, 0), (0, 1), (0, 2), (1, 0), (1, 2)):
        assert q[untouched] == 0.0


def test_d3_last_observation_overwrites_and_all_outcomes_keeps() -> None:
    last, every = toy_agent(0, ModelKind.LAST_OBSERVATION), toy_agent(0, ModelKind.ALL_OUTCOMES)
    for agent in (last, every):
        learn(agent, 0, 0, 1.0, 1, None, "terminal")
        learn(agent, 0, 0, 3.0, 1, None, "terminal")
    assert [o.reward for o in last.model_outcomes(0, 0)] == [3.0]
    assert [o.reward for o in every.model_outcomes(0, 0)] == [1.0, 3.0]  # oldest first
    assert last.observed_pairs == every.observed_pairs == ((0, 0),)  # a pair is listed once
    assert last.q_table[0, 0] == pytest.approx(0.39, abs=TOL)  # 0.1 + 0.1 * (3 - 0.1)
    last.plan_pair(0, 0)
    assert last.q_table[0, 0] == pytest.approx(0.651, abs=TOL)  # 0.39 + 0.1 * 2.61


# --- AC-4: model semantics ---------------------------------------------------------------------


def test_stored_masks_are_read_only_copies_and_terminal_entries_store_none() -> None:
    agent = toy_agent(0)
    mask = M1.copy()
    learn(agent, 0, 1, 1.0, 1, mask)
    mask[:] = False  # the caller reuses its array
    stored = agent.model_outcomes(0, 1)[0]
    assert isinstance(stored, ModelOutcome)
    assert stored.next_mask is not None and stored.next_mask.tolist() == [True, True, True]
    assert not stored.next_mask.flags.writeable
    with pytest.raises(ValueError):
        stored.next_mask[0] = False
    learn(agent, 1, 1, 1.0, 0, M0.copy(), "terminal")  # a mask passed with a terminal step is dropped
    assert agent.model_outcomes(1, 1)[0].next_mask is None
    learn(agent, 2, 0, 1.0, 2, M2, "truncated")
    truncated = agent.model_outcomes(2, 0)[0]
    assert truncated.truncated and not truncated.terminal and truncated.next_mask is not None


def test_observed_pairs_are_in_first_observation_order() -> None:
    agent = toy_agent(0)
    for s, a in ((2, 0), (0, 1), (2, 0), (1, 1), (0, 1)):
        learn(agent, s, a, 0.5, 1, M1)
    assert agent.observed_pairs == ((2, 0), (0, 1), (1, 1))
    assert agent.real_steps == 5


def test_truncated_entries_bootstrap_and_terminal_entries_do_not_during_planning() -> None:
    agent = toy_agent(0)
    learn(agent, 1, 0, 0.0, 2, M2, "truncated")
    learn(agent, 2, 0, 5.0, 2, M2)  # Q(2,0) = 0.5
    before = agent.q_table[1, 0]
    delta = agent.plan_pair(1, 0)  # y = 0 + 0.9 * max over {0, 2} of Q(2, .) = 0.45
    assert delta == pytest.approx(0.45 - before, abs=TOL)


# --- AC-5: properties P-1 .. P-6 ---------------------------------------------------------------


@pytest.mark.parametrize("kind", BOTH_KINDS)
def test_p1_planning_update_equals_the_inherited_update_with_the_stored_outcome(kind: ModelKind) -> None:
    agent, twin = toy_agent(0, kind), QLearningAgent(3, 3, toy_config(), np.random.default_rng(1))
    for args in ((0, 1, 2.0, 1, M1, "normal"), (1, 2, -1.0, 2, M2, "truncated"), (2, 0, 4.0, 0, None, "terminal")):
        learn(agent, *args)
        learn(twin, *args)
    for s, a in agent.observed_pairs:
        (o,) = agent.model_outcomes(s, a)
        expected = twin.update(s, a, o.reward, o.next_state, o.next_mask, terminal=o.terminal, truncated=o.truncated)
        assert agent.plan_pair(s, a) == expected
        assert np.array_equal(agent.q_table, twin.q_table)


@pytest.mark.parametrize("kind", BOTH_KINDS)
def test_p2_unobserved_pairs_are_never_sampled_and_keep_q0(kind: ModelKind) -> None:
    rng = np.random.default_rng(7)
    agent = toy_agent(20, kind, initial_q=0.5, n_states=6)
    allowed = [(s, a) for s in range(6) for a in range(3) if (s + a) % 3 == 0]  # six pairs of eighteen
    for _ in range(300):
        s, a = allowed[int(rng.integers(len(allowed)))]
        agent.learn(s, a, float(rng.normal()), int(rng.integers(6)), np.ones(3, dtype=bool), terminal=False, truncated=False)
    q, counts = agent.q_table, agent.update_counts
    seen = set(agent.observed_pairs)
    assert seen == set(allowed)
    for s in range(6):
        for a in range(3):
            if (s, a) not in seen:
                assert q[s, a] == 0.5 and counts[s, a] == 0  # exactly Q0


@pytest.mark.parametrize("n", [0, 1, 7, 100])
def test_p3_planning_updates_equal_n_times_real_steps(n: int) -> None:
    agent = toy_agent(n)
    for k in range(6):
        learn(agent, k % 3, 1, 1.0, (k + 1) % 3, M1)
        assert agent.planning_updates == n * agent.real_steps == n * (k + 1)


@pytest.mark.parametrize("kind", BOTH_KINDS)
def test_p4_planning_and_exploration_streams_are_isolated(kind: ModelKind) -> None:
    agent = toy_agent(5, kind)
    learn(agent, 0, 1, 1.0, 1, M1)
    learn(agent, 1, 0, 1.0, 2, M2)  # two pairs: a draw over a single pair would consume no random bits
    explore_state = agent._rng.bit_generator.state
    planning_state = agent._planning_rng.bit_generator.state
    agent.plan(10)
    assert agent._rng.bit_generator.state == explore_state  # planning never touches exploration
    assert agent._planning_rng.bit_generator.state != planning_state  # and does use its own stream
    planning_state = agent._planning_rng.bit_generator.state
    for _ in range(20):
        agent.select_action(0, M1)
    assert agent._planning_rng.bit_generator.state == planning_state  # selection never touches planning
    assert agent._rng.bit_generator.state != explore_state


def test_p5_q_values_stay_within_the_reward_bound() -> None:
    rng = np.random.default_rng(3)
    agent = toy_agent(25, ModelKind.ALL_OUTCOMES)
    for _ in range(400):
        kind = ("normal", "terminal", "truncated")[int(rng.integers(3))]
        mask = None if kind == "terminal" else M1
        learn(agent, int(rng.integers(3)), int(rng.integers(3)), float(rng.uniform(-2, 3)), int(rng.integers(3)), mask, kind)
    bound = 3.0 / (1 - 0.9)  # max |r| / (1 - gamma) with Q0 = 0
    assert np.isfinite(agent.q_table).all() and np.abs(agent.q_table).max() <= bound


def test_p6_planning_does_not_change_epsilon_or_the_decay_count() -> None:
    agent = toy_agent(50)
    agent.decay_epsilon()
    epsilon, decays = agent.epsilon, agent.decay_count
    learn(agent, 0, 1, 1.0, 1, M1)
    agent.plan(20)
    assert agent.epsilon == epsilon and agent.decay_count == decays == 1


class SpyAgent(DynaQAgent):
    """Records every planned pair and every TD update."""

    def __init__(
        self,
        n_states: int,
        n_actions: int,
        config: QLearningConfig,
        dyna: DynaQConfig,
        exploration_rng: np.random.Generator,
        planning_rng: np.random.Generator,
    ) -> None:
        super().__init__(n_states, n_actions, config, dyna, exploration_rng, planning_rng)
        self.planned: list[tuple[int, int]] = []
        self.rewards: list[float] = []

    def plan_pair(self, state: int, action: int) -> float:
        self.planned.append((state, action))
        return super().plan_pair(state, action)

    def update(self, state, action, reward, next_state, next_mask, *, terminal, truncated) -> float:
        self.rewards.append(reward)
        return super().update(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)


def test_pairs_are_sampled_uniformly_with_integers_of_the_planning_generator() -> None:
    agent = SpyAgent(
        3, 3, toy_config(), DynaQConfig(0), np.random.default_rng(1), np.random.default_rng(42)
    )
    for s, a in ((0, 1), (2, 0), (1, 1), (2, 2)):
        learn(agent, s, a, 1.0, 1, M1)
    replica = np.random.default_rng(42)
    expected = [agent.observed_pairs[int(replica.integers(4))] for _ in range(50)]
    agent.plan(50)
    assert agent.planned == expected
    assert len(set(agent.planned)) == 4  # all four pairs are reached (seeded, 50 draws)


def test_all_outcomes_draws_follow_the_stored_counts() -> None:
    agent = SpyAgent(3, 3, toy_config(), DynaQConfig(0, ModelKind.ALL_OUTCOMES), np.random.default_rng(1), np.random.default_rng(5))
    for reward in (1.0, 1.0, 1.0, 0.0):  # three outcomes of reward 1, one of reward 0
        learn(agent, 0, 0, reward, 1, None, "terminal")
    agent.rewards.clear()
    for _ in range(4000):
        agent.plan_pair(0, 0)
    assert abs(np.mean(np.array(agent.rewards) == 1.0) - 0.75) < 0.03


# --- AC-7: n = 0 equivalence with QLearningAgent -----------------------------------------------


@pytest.mark.parametrize("kind", BOTH_KINDS)
@pytest.mark.parametrize("seed", [0, 1, 2026])
def test_n0_agent_level_equivalence_is_bitwise(kind: ModelKind, seed: int) -> None:
    q_agent = QLearningAgent(3, 3, toy_config(), np.random.default_rng(seed))
    dyna = DynaQAgent(3, 3, toy_config(), DynaQConfig(0, kind), np.random.default_rng(seed), np.random.default_rng(99))
    planning_state = dyna._planning_rng.bit_generator.state
    world = np.random.default_rng(seed + 1000)  # scripted experience, the same for both agents
    masks = (M0, M1, M2)
    state = 0
    for _ in range(300):
        a_q, a_d = q_agent.select_action(state, masks[state]), dyna.select_action(state, masks[state])
        assert a_q == a_d
        next_state = int(world.integers(3))
        kind_of_step = ("normal", "normal", "normal", "terminal", "truncated")[int(world.integers(5))]
        mask = None if kind_of_step == "terminal" else masks[next_state]
        reward = float(world.normal())
        learn(q_agent, state, a_q, reward, next_state, mask, kind_of_step)
        learn(dyna, state, a_d, reward, next_state, mask, kind_of_step)
        assert np.array_equal(q_agent.q_table, dyna.q_table)
        state = next_state
    assert dyna.planning_updates == 0 and dyna.real_steps == q_agent.real_steps == 300
    assert np.array_equal(q_agent.update_counts, dyna.update_counts)
    assert dyna._planning_rng.bit_generator.state == planning_state  # nothing was drawn


def training_setup(profile: str, seed: int, agent_kind: str, n: int = 0, kind: ModelKind = ModelKind.LAST_OBSERVATION):
    difficulty = simulation_example_config()
    space = StateSpace(difficulty)
    streams = make_streams(seed)
    if agent_kind == "q":
        agent: QLearningAgent = QLearningAgent(space.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    else:
        agent = DynaQAgent(
            space.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(n, kind), streams.exploration, streams.planning
        )
    patient = SyntheticPatient(get_profile(profile), streams.patient)
    config = TrainingConfig(
        difficulty=difficulty,
        reward=simulation_example_reward_config(),
        initial_state=DifficultyState(2, 1, 1),
        sets_per_session=5,
        episodes=40,
    )
    return agent, patient, SafetyGate(difficulty), config


@pytest.mark.parametrize("kind", BOTH_KINDS)
@pytest.mark.parametrize("profile", ["intermediate", "fatigue_sensitive"])
@pytest.mark.parametrize("seed", [0, 7, 2026])
def test_n0_runner_level_equivalence(kind: ModelKind, profile: str, seed: int) -> None:
    q_agent, q_patient, gate, config = training_setup(profile, seed, "q")
    d_agent, d_patient, _, _ = training_setup(profile, seed, "dyna", 0, kind)
    q_log = run_training(q_agent, q_patient, gate, config)
    d_log = run_training(d_agent, d_patient, gate, config)
    assert q_log == d_log  # episodes, steps and counters
    assert np.array_equal(q_agent.q_table, d_agent.q_table)
    assert np.array_equal(q_agent.update_counts, d_agent.update_counts)


# --- AC-8: determinism and a really separate planning stream -----------------------------------


@pytest.mark.parametrize("kind", BOTH_KINDS)
def test_same_seed_gives_identical_results_for_n_greater_than_zero(kind: ModelKind) -> None:
    first = training_setup("intermediate", 5, "dyna", 10, kind)
    second = training_setup("intermediate", 5, "dyna", 10, kind)
    log_a, log_b = run_training(*first), run_training(*second)
    assert log_a == log_b and np.array_equal(first[0].q_table, second[0].q_table)
    assert log_a.planning_updates == 10 * log_a.real_steps > 0


def test_another_planning_seed_changes_q_with_the_same_exploration_and_patient_seeds() -> None:
    agent_a, patient_a, gate, config = training_setup("intermediate", 5, "dyna", 5)
    streams = make_streams(5)
    other = DynaQAgent(
        agent_a.n_states,
        agent_a.n_actions,
        spec_example_config(),
        DynaQConfig(5),
        streams.exploration,  # same exploration seed
        np.random.default_rng(12345),  # different planning seed
    )
    patient_b = SyntheticPatient(get_profile("intermediate"), streams.patient)  # same patient seed
    run_training(agent_a, patient_a, gate, config)
    run_training(other, patient_b, gate, config)
    assert not np.array_equal(agent_a.q_table, other.q_table)


# --- AC-9: functional runs ---------------------------------------------------------------------


@pytest.mark.parametrize("profile", PROFILE_NAMES)
@pytest.mark.parametrize(
    ("n", "kind"),
    [(5, ModelKind.LAST_OBSERVATION), (5, ModelKind.ALL_OUTCOMES), (100, ModelKind.LAST_OBSERVATION), (100, ModelKind.ALL_OUTCOMES)],
)
def test_short_training_is_safe_finite_and_bounded(profile: str, n: int, kind: ModelKind) -> None:
    agent, patient, gate, config = training_setup(profile, 3, "dyna", n, kind)
    log = run_training(agent, patient, gate, config)
    steps = [step for episode in log.episodes for step in episode.steps]
    assert steps
    for step in steps:
        permitted = gate.permitted_actions(step.state, SafetyContext(completed_sets=step.decision))
        assert step.executed_action in permitted  # the safety layer has the final say
    q = agent.q_table
    max_reward = max(abs(step.reward) for step in steps)
    assert np.isfinite(q).all() and np.abs(q).max() <= max_reward / (1 - 0.9) + 1e-9
    assert log.planning_updates == n * log.real_steps


# --- R-3 (DEV-006 review): per-run counters in TrainingLog -------------------------------------


def test_training_log_counters_are_per_run_for_a_reused_agent() -> None:
    agent, patient, gate, config = training_setup("intermediate", 9, "dyna", 3)
    first = run_training(agent, patient, gate, config)
    second = run_training(agent, patient, gate, config)
    steps_second = sum(len(episode.steps) for episode in second.episodes)
    assert second.real_steps == steps_second  # not the running total
    assert second.planning_updates == 3 * steps_second
    assert first.real_steps + second.real_steps == agent.real_steps
    assert first.planning_updates + second.planning_updates == agent.planning_updates


def test_training_log_counters_for_a_reused_q_learning_agent() -> None:
    agent, patient, gate, config = training_setup("intermediate", 9, "q")
    first = run_training(agent, patient, gate, config)
    second = run_training(agent, patient, gate, config)
    assert second.real_steps == sum(len(episode.steps) for episode in second.episodes)
    assert first.real_steps + second.real_steps == agent.real_steps
    assert first.planning_updates == second.planning_updates == 0
