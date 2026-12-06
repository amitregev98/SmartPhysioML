"""Tests of the frozen-policy evaluation protocol (DEV-008, AC-3 to AC-6). SIMULATION-ONLY.

Real agents are trained for a few episodes on profiles where quits occur; all seeds are fixed.
"""

import math
from dataclasses import replace

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.reward import simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile, profile_at_session
from backend.training import (
    FixedPolicy,
    GreedyAgentPolicy,
    MaskMode,
    RuleBasedPolicy,
    TrainingConfig,
    evaluate_policy,
    greedy_path,
    make_streams,
    mask_table,
    run_episode,
    run_policy_episode,
    run_training,
    seed_sequence,
    session_generator,
    simulation_example_rule_config,
    training_seed,
)
from backend.training.evaluation import FAMILY_CHECKPOINT, FAMILY_EVAL
from experiments.train_agent import build_gate

DIFFICULTY = simulation_example_config()
SPACE = StateSpace(DIFFICULTY)
GATE = SafetyGate(DIFFICULTY)
START = DifficultyState(2, 1, 1)


def config(episodes: int = 10, initial: DifficultyState = START) -> TrainingConfig:
    return TrainingConfig(
        difficulty=DIFFICULTY,
        reward=simulation_example_reward_config(),
        initial_state=initial,
        sets_per_session=5,
        episodes=episodes,
    )


def trained_agent(kind: str, profile: str, episodes: int = 40, seed: int = 11, planning: int = 5):
    """An agent trained for a few episodes; returns (agent, streams, patient)."""
    streams = make_streams(seed)
    if kind == "q":
        agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    else:
        agent = DynaQAgent(
            SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(),
            DynaQConfig(planning_steps=planning, model_kind=ModelKind.LAST_OBSERVATION),
            streams.exploration, streams.planning,
        )  # fmt: skip
    patient = SyntheticPatient(get_profile(profile), streams.patient)
    run_training(agent, patient, GATE, config(episodes))
    return agent, streams, patient


def agent_snapshot(agent: QLearningAgent, streams) -> dict[str, object]:
    """Everything evaluation must leave unchanged (I-2)."""
    snapshot: dict[str, object] = {
        "q": agent.q_table.tobytes(),
        "counts": agent.update_counts.tobytes(),
        "decay": agent.decay_count,
        "real": agent.real_steps,
        "planning": agent.planning_updates,
        "epsilon": agent.epsilon,
        "exploration": streams.exploration.bit_generator.state,
        "planning_rng": streams.planning.bit_generator.state,
    }
    if isinstance(agent, DynaQAgent):
        snapshot["pairs"] = agent.observed_pairs
        snapshot["model"] = {
            pair: [(o.reward, o.next_state, o.terminal, o.truncated) for o in agent.model_outcomes(*pair)]
            for pair in agent.observed_pairs
        }
    return snapshot


class FrozenAdapter:
    """Test double: the greedy policy as a `LearningAgent` whose learn and decay do nothing (I-1)."""

    def __init__(self, agent: QLearningAgent) -> None:
        self._agent = agent
        self.n_states = agent.n_states
        self.n_actions = agent.n_actions
        self.epsilon = 0.0

    def select_action(self, state: int, mask: np.ndarray) -> int:
        return self._agent.greedy_action(state, mask)

    def learn(self, *args: object, **kwargs: object) -> None:
        pass

    def decay_epsilon(self) -> None:
        pass


# ----- AC-3: policy episode ---------------------------------------------------------------


@pytest.mark.parametrize("profile", ["fatigue_sensitive", "limited", "intermediate"])
def test_policy_episode_equals_run_episode_with_a_frozen_agent(profile: str) -> None:
    agent, _, _ = trained_agent("q", profile)
    adapter = FrozenAdapter(agent)
    old_patient = SyntheticPatient(get_profile(profile), np.random.default_rng(5))
    new_patient = SyntheticPatient(get_profile(profile), np.random.default_rng(5))
    quits = 0
    for episode in range(25):
        old = run_episode(adapter, old_patient, GATE, config(), episode)
        new = run_policy_episode(GreedyAgentPolicy(agent, SPACE), new_patient, GATE, config(), episode)
        assert new == old  # field for field, StepRecord.epsilon = 0.0 on both sides
        ended_by_quit = bool(old.steps) and not old.steps[-1].observation.completed
        quits += old.first_set_quit or ended_by_quit
    assert quits > 0 or profile == "intermediate"  # the comparison also covered quits


def test_fixed_policy_stays_at_the_initial_state_and_logs_epsilon_zero() -> None:
    for initial in (START, DifficultyState(0, 2, 0), DifficultyState(4, 0, 3)):
        logs = evaluate_policy(
            FixedPolicy(), get_profile("advanced"), GATE, config(initial=initial),
            master_seed=1, family=FAMILY_EVAL, profile_index=2, replicate=0, sessions=6, session_index=0,
        )  # fmt: skip
        for log in logs:
            assert all(step.state == initial and step.next_state == initial for step in log.steps)
            assert all(step.epsilon == 0.0 and not step.overridden for step in log.steps)


@pytest.mark.parametrize("gate_name", ["none", "level-range"])
def test_every_policy_executes_only_permitted_actions_on_all_profiles(gate_name: str) -> None:
    gate = build_gate(gate_name, DIFFICULTY)
    for index, name in enumerate(PROFILE_NAMES):
        agent, _, _ = trained_agent("dyna", name, episodes=30)
        policies = (FixedPolicy(), RuleBasedPolicy(simulation_example_rule_config()), GreedyAgentPolicy(agent, SPACE))
        for policy in policies:
            logs = evaluate_policy(
                policy, get_profile(name), gate, config(),
                master_seed=3, family=FAMILY_CHECKPOINT, profile_index=index, replicate=1, sessions=5, session_index=7,
            )  # fmt: skip
            for log in logs:
                for step in log.steps:
                    permitted = gate.permitted_actions(step.state, SafetyContext(completed_sets=step.decision))
                    assert step.executed_action in permitted
                    assert not step.overridden


def test_untrained_agent_greedy_policy_is_keep_everywhere() -> None:
    """I-4: with Q0 = 0 every row ties and the lowest index (KEEP) wins."""
    agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), np.random.default_rng(0))
    masks = mask_table(SPACE, GATE, SafetyContext(completed_sets=1), MaskMode.PERMITTED)
    assert (agent.greedy_policy(masks) == 0).all()
    untrained = evaluate_policy(
        GreedyAgentPolicy(agent, SPACE), get_profile("limited"), GATE, config(),
        master_seed=9, family=FAMILY_CHECKPOINT, profile_index=0, replicate=0, sessions=8, session_index=0,
    )  # fmt: skip
    fixed = evaluate_policy(
        FixedPolicy(), get_profile("limited"), GATE, config(),
        master_seed=9, family=FAMILY_CHECKPOINT, profile_index=0, replicate=0, sessions=8, session_index=0,
    )  # fmt: skip
    assert untrained == fixed


def test_greedy_path_has_n_states_and_matches_a_session_without_a_quit() -> None:
    agent, _, _ = trained_agent("q", "advanced", episodes=60)
    path = greedy_path(agent, config(), GATE, SPACE)
    assert len(path) == 5 and path[0] == START
    for earlier, later in zip(path, path[1:]):
        changed = sum(a != b for a, b in zip(earlier.as_tuple(), later.as_tuple()))
        assert changed <= 1
    logs = evaluate_policy(
        GreedyAgentPolicy(agent, SPACE), get_profile("advanced"), GATE, config(),
        master_seed=4, family=FAMILY_EVAL, profile_index=2, replicate=0, sessions=10, session_index=0,
    )  # fmt: skip
    complete = [log for log in logs if len(log.steps) == 4]
    assert complete, "the advanced profile should complete some sessions"
    for log in complete:
        assert tuple(step.next_state for step in log.steps) == path[1:]


# ----- AC-4: frozen evaluation -------------------------------------------------------------


@pytest.mark.parametrize("kind", ["q", "dyna"])
def test_evaluation_leaves_the_agent_and_its_generators_unchanged(kind: str) -> None:
    agent, streams, _ = trained_agent(kind, "fatigue_sensitive")
    before = agent_snapshot(agent, streams)
    evaluate_policy(
        GreedyAgentPolicy(agent, SPACE), get_profile("fatigue_sensitive"), GATE, config(),
        master_seed=2, family=FAMILY_EVAL, profile_index=3, replicate=0, sessions=30, session_index=40,
    )  # fmt: skip
    assert agent_snapshot(agent, streams) == before


def test_evaluation_never_calls_learn_select_action_decay_or_plan() -> None:
    streams = make_streams(5)

    class SpyAgent(DynaQAgent):
        armed = False

        def _forbidden(self, name: str) -> None:
            if self.armed:
                raise AssertionError(f"{name} called during evaluation")

        def learn(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            self._forbidden("learn")
            return super().learn(*args, **kwargs)

        def select_action(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            self._forbidden("select_action")
            return super().select_action(*args, **kwargs)

        def decay_epsilon(self) -> None:
            self._forbidden("decay_epsilon")
            super().decay_epsilon()

        def plan(self, steps: int) -> None:
            self._forbidden("plan")
            super().plan(steps)

    agent = SpyAgent(
        SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=3),
        streams.exploration, streams.planning,
    )  # fmt: skip
    patient = SyntheticPatient(get_profile("limited"), streams.patient)
    run_training(agent, patient, GATE, config(20))  # training may call everything
    agent.armed = True
    logs = evaluate_policy(
        GreedyAgentPolicy(agent, SPACE), get_profile("limited"), GATE, config(),
        master_seed=6, family=FAMILY_EVAL, profile_index=0, replicate=0, sessions=15, session_index=20,
    )  # fmt: skip
    assert len(logs) == 15
    agent.armed = False
    run_training(agent, patient, GATE, config(1))  # the spy itself works when training


# ----- AC-5: checkpoints do not perturb training -------------------------------------------


@pytest.mark.parametrize("kind", ["q", "dyna"])
def test_chunked_training_with_checkpoint_evaluation_equals_one_call(kind: str) -> None:
    def build(seed: int):
        streams = make_streams(seed)
        if kind == "q":
            agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
        else:
            agent = DynaQAgent(
                SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=7),
                streams.exploration, streams.planning,
            )  # fmt: skip
        return agent, streams, SyntheticPatient(get_profile("fatigue_sensitive"), streams.patient)

    one_agent, one_streams, one_patient = build(21)
    one = run_training(one_agent, one_patient, GATE, config(50))

    agent, streams, patient = build(21)
    chunk_steps = []
    for chunk in range(5):
        log = run_training(agent, patient, GATE, config(10))
        for episode in log.episodes:  # renumber the episodes with the offset
            chunk_steps += [replace(step, episode=chunk * 10 + episode.episode) for step in episode.steps]
        evaluate_policy(
            GreedyAgentPolicy(agent, SPACE), get_profile("fatigue_sensitive"), GATE, config(),
            master_seed=21, family=FAMILY_CHECKPOINT, profile_index=3, replicate=0, sessions=6, session_index=chunk * 10,
        )  # fmt: skip

    assert chunk_steps == [step for episode in one.episodes for step in episode.steps]
    assert agent.q_table.tobytes() == one_agent.q_table.tobytes()
    assert agent.update_counts.tobytes() == one_agent.update_counts.tobytes()
    assert (agent.epsilon, agent.decay_count) == (one_agent.epsilon, one_agent.decay_count)
    assert (agent.real_steps, agent.planning_updates) == (one_agent.real_steps, one_agent.planning_updates)
    assert streams.patient.bit_generator.state == one_streams.patient.bit_generator.state
    assert streams.exploration.bit_generator.state == one_streams.exploration.bit_generator.state
    assert streams.planning.bit_generator.state == one_streams.planning.bit_generator.state


# ----- AC-6: evaluation streams and pairing -------------------------------------------------


def draws(generator: np.random.Generator) -> list[float]:
    return generator.random(4).tolist()


def test_session_generator_is_a_pure_function_of_its_key() -> None:
    base = draws(session_generator(7, FAMILY_EVAL, 2, 3, 4))
    assert draws(session_generator(7, FAMILY_EVAL, 2, 3, 4)) == base
    variants = [
        session_generator(8, FAMILY_EVAL, 2, 3, 4),  # master seed
        session_generator(7, FAMILY_CHECKPOINT, 2, 3, 4),  # family
        session_generator(7, FAMILY_EVAL, 1, 3, 4),  # profile
        session_generator(7, FAMILY_EVAL, 2, 2, 4),  # replicate
        session_generator(7, FAMILY_EVAL, 2, 3, 5),  # session
    ]
    assert all(draws(g) != base for g in variants)
    # Independent re-derivation of the key scheme.
    expected = np.random.default_rng(np.random.SeedSequence(7, spawn_key=(1, 2, 3, 4)))
    assert draws(session_generator(7, FAMILY_EVAL, 2, 3, 4)) == draws(expected)
    assert seed_sequence(7, 1, 2, 3, 4).spawn_key == (1, 2, 3, 4)


def test_training_seed_depends_only_on_master_profile_and_replicate() -> None:
    assert training_seed(1, 2, 3) == training_seed(1, 2, 3)
    seeds = {training_seed(1, p, r) for p in range(6) for r in range(10)}
    assert len(seeds) == 60
    assert training_seed(2, 2, 3) != training_seed(1, 2, 3)
    assert isinstance(training_seed(1, 0, 0), int) and 0 <= training_seed(1, 0, 0) < 2**32
    expected = int(np.random.SeedSequence(1, spawn_key=(0, 2, 3)).generate_state(1)[0])
    assert training_seed(1, 2, 3) == expected


class RecordingPatient:
    """Wraps a patient and keeps every played set (settings, observation, hidden capacity)."""

    def __init__(self, inner: SyntheticPatient) -> None:
        self._inner = inner
        self.sets: list[SetResult] = []

    def start_session(self) -> None:
        self._inner.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self._inner.perform_set(settings)
        self.sets.append(result)
        return result


def test_first_set_is_paired_across_methods_for_the_same_session() -> None:
    """I-7: the same session key gives identical set-1 observations and capacities for every policy."""
    agent, _, _ = trained_agent("dyna", "fatigue_sensitive")
    policies = {
        "fixed": FixedPolicy(),
        "rule": RuleBasedPolicy(simulation_example_rule_config()),
        "greedy": GreedyAgentPolicy(agent, SPACE),
    }
    profile = get_profile("fatigue_sensitive")
    recorded: dict[str, list[RecordingPatient]] = {name: [] for name in policies}
    for name, policy in policies.items():
        for k in range(12):
            patient = RecordingPatient(
                SyntheticPatient(profile_at_session(profile, 30), session_generator(5, FAMILY_EVAL, 3, 2, k))
            )
            run_policy_episode(policy, patient, GATE, config(), k)
            recorded[name].append(patient)
    for k in range(12):
        first_sets = {name: recorded[name][k].sets[0] for name in policies}
        reference = first_sets["fixed"]
        for name in ("rule", "greedy"):
            assert first_sets[name].observation == reference.observation
            assert first_sets[name].latent == reference.latent
    # Honest limit: pairing is not claimed after the actions differ. The sessions of different
    # methods are only guaranteed to agree on set 1, so nothing else is asserted here.


def test_evaluation_sessions_do_not_depend_on_method_or_call_order() -> None:
    kwargs = dict(master_seed=8, family=FAMILY_EVAL, profile_index=1, replicate=2, sessions=6, session_index=0)
    forward = evaluate_policy(FixedPolicy(), get_profile("intermediate"), GATE, config(), **kwargs)  # type: ignore[arg-type]
    evaluate_policy(FixedPolicy(), get_profile("limited"), GATE, config(), **kwargs)  # type: ignore[arg-type]
    again = evaluate_policy(FixedPolicy(), get_profile("intermediate"), GATE, config(), **kwargs)  # type: ignore[arg-type]
    assert forward == again


# ----- I-9: profile_at_session ---------------------------------------------------------------


def test_profile_at_session_zero_and_constant_profiles_are_unchanged() -> None:
    for name in PROFILE_NAMES:
        profile = get_profile(name)
        assert profile_at_session(profile, 0) == profile
        if profile.improvement_per_session_deg == 0.0:
            assert profile_at_session(profile, 300) == profile


def test_profile_at_session_grows_the_capacity_linearly() -> None:
    profile = get_profile("gradually_improving")
    grown = profile_at_session(profile, 300)
    assert grown.reach_capacity_deg == 70.0 + 5.0 * 300
    assert replace(grown, reach_capacity_deg=profile.reach_capacity_deg) == profile  # nothing else changed


def test_fresh_patient_of_profile_at_session_has_the_capacity_of_session_n() -> None:
    first_set = DIFFICULTY.settings_for(DifficultyState(0, 2, 0))

    def capacity(patient: SyntheticPatient) -> float:
        patient.start_session()
        return patient.perform_set(first_set).latent.session_capacity_deg

    # sigma_day = 0: the capacity is exactly A0 + g n, with or without the helper.
    steady = replace(get_profile("gradually_improving"), session_variability_sd=0.0)
    n = 17
    veteran = SyntheticPatient(steady, np.random.default_rng(3))
    for _ in range(n):
        veteran.start_session()
    assert capacity(veteran) == capacity(SyntheticPatient(profile_at_session(steady, n), np.random.default_rng(99)))
    # sigma_day > 0: C = (A0 + g n) exp(sigma_day delta) with delta the first normal draw of the generator.
    noisy = get_profile("gradually_improving")
    fresh = capacity(SyntheticPatient(profile_at_session(noisy, n), np.random.default_rng(4)))
    delta = float(np.random.default_rng(4).standard_normal())
    assert math.isclose(fresh, (70.0 + 5.0 * n) * math.exp(noisy.session_variability_sd * delta), rel_tol=1e-12)


@pytest.mark.parametrize("bad", [True, -1, 1.5, "3", None])
def test_profile_at_session_rejects_bad_indices(bad: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        profile_at_session(get_profile("limited"), bad)  # type: ignore[arg-type]
