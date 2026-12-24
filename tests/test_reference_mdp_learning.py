"""ALG-001 Phase 1: reference MDPs with known optimal solutions (PLAN section 8.6).

Each reference MDP is defined here with integers and boolean masks, exactly what the real agent sees.
The optimum is computed in the test by value iteration with the SAME masked max and terminal rule as
`QLearningAgent.td_target`:

    Q_{k+1}(s, a) = sum over outcomes of p (r + gamma [not terminal] max_{a' in M(s')} Q_k(s', a'))

(a truncated transition bootstraps, so it is a continuing transition for value iteration), iterated until
max |delta| < 1e-12. alpha = 0.1 (EQ15), gamma = 0.9 (EQ17). Passing these tests shows that the agents
and the runners implement the Bellman target correctly on MDPs that satisfy the Markov assumption. It is
NOT evidence that the agent learns an appropriate policy for patients (that is Phase 2 and later).
"""

import itertools
import math
from dataclasses import replace

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.performance import simulation_example_performance_config
from backend.core.transitions import valid_actions
from backend.reward import RewardOutcome, reward_for_step
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig
from backend.rl.spaces import StateSpace
from backend.safety.constraints import NoEasierAfterHighAccuracyConstraint, NoHarderAfterLowAccuracyConstraint
from backend.safety.gate import SafetyGate
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import TrainingConfig, run_episode
from experiments.mdp_validation import ConstantPatient, r4_reward_config, valid_mask

ALPHA, GAMMA = 0.1, 0.9

# A transition list per permitted (s, a): (probability, reward, next state, kind), kind in
# "continue", "terminal", "truncated".
Outcomes = list[tuple[float, float, int, str]]


def _config(epsilon: float = 1.0, initial_q: float = 0.0) -> QLearningConfig:
    return QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(initial=epsilon), initial_q)


def value_iteration(model: dict[tuple[int, int], Outcomes], masks: np.ndarray) -> np.ndarray:
    """Q* of a masked MDP; forbidden entries are left at 0 (never read through a mask)."""
    q = np.zeros(masks.shape)
    while True:
        new = np.zeros(masks.shape)
        for (s, a), outcomes in model.items():
            new[s, a] = math.fsum(
                p * (r + (0.0 if kind == "terminal" else GAMMA * float(q[s2][masks[s2]].max())))
                for p, r, s2, kind in outcomes
            )
        delta = float(np.abs(new - q).max())
        q = new
        if delta < 1e-12:
            return q


def _optimal_policy(q: np.ndarray, masks: np.ndarray) -> tuple[np.ndarray, float]:
    """Greedy policy and the smallest action gap among permitted actions (inf for single-action states)."""
    policy = np.where(masks, q, -np.inf).argmax(axis=1)
    gaps = []
    for s in range(len(q)):
        values = np.sort(q[s][masks[s]])[::-1]
        if len(values) > 1:
            gaps.append(float(values[0] - values[1]))
    return policy, min(gaps)


# ----- R1: deterministic, episodic, masked ------------------------------------------------------------

# States 0..5 on a line; actions KEEP = 0, UP = 1, DOWN = 2. Bounds mask UP at 5 and DOWN at 0; a
# guard forbids DOWN at the non-boundary state 3. Reward = level[s'] - 0.25 [a != KEEP]. UP from 4 is
# TERMINAL with reward 3; KEEP at 1 is TRUNCATED (it bootstraps, like D-052 / a safety stop).
R1_MASKS = np.array([[1, 1, 0], [1, 1, 1], [1, 1, 1], [1, 1, 0], [1, 1, 1], [1, 0, 1]], dtype=bool)
R1_LEVEL = (0.0, 0.2, 0.5, 0.6, 1.0, 1.5)


def _r1_model() -> dict[tuple[int, int], tuple[float, int, str]]:
    model = {}
    for s, a in zip(*np.nonzero(R1_MASKS)):
        s, a = int(s), int(a)
        s2 = s if a == 0 else s + 1 if a == 1 else s - 1
        reward, kind = R1_LEVEL[s2] - (0.25 if a else 0.0), "continue"
        if (s, a) == (4, 1):
            reward, kind = 3.0, "terminal"
        if (s, a) == (1, 0):
            kind = "truncated"
        model[(s, a)] = (reward, s2, kind)
    return model


R1 = _r1_model()
R1_Q = value_iteration({k: [(1.0, r, s2, kind)] for k, (r, s2, kind) in R1.items()}, R1_MASKS)
R1_POLICY, R1_GAP = _optimal_policy(R1_Q, R1_MASKS)


def _learn_r1(agent: QLearningAgent, s: int, a: int) -> tuple[int, bool]:
    reward, s2, kind = R1[(s, a)]
    agent.learn(s, a, reward, s2, None if kind == "terminal" else R1_MASKS[s2],
                terminal=kind == "terminal", truncated=kind == "truncated")
    return s2, kind == "terminal"


def _r1_episodes(agent: QLearningAgent, seed: int, episodes: int, tolerance: float | None = None) -> int | None:
    """Epsilon-greedy episodes from uniform starts (cap 30 steps). With `tolerance`, return the number of
    real steps after which max |Q - Q*| < tolerance (checked after each episode), else None."""
    rng = np.random.default_rng(seed)
    steps = 0
    for _ in range(episodes):
        s = int(rng.integers(len(R1_MASKS)))
        for _ in range(30):
            a = agent.select_action(s, R1_MASKS[s])
            assert R1_MASKS[s, a], "a forbidden action was selected"
            s, done = _learn_r1(agent, s, a)
            steps += 1
            if done:
                break
        if tolerance is not None and float(np.abs(agent.q_table - R1_Q)[R1_MASKS].max()) < tolerance:
            return steps
    return None


def test_r1_has_a_unique_optimal_policy_with_a_clear_gap() -> None:
    assert R1_GAP >= 0.2, f"action gap {R1_GAP:.4f}"
    assert any(kind == "terminal" for _, _, kind in R1.values()) and any(kind == "truncated" for _, _, kind in R1.values())


def test_r1_sample_driven_q_learning_reaches_q_star() -> None:
    """(a) Uniform permitted pairs, 60000 updates (about 3900 per pair). Budget: one update contracts the error
    of its entry by at least (1 - alpha (1 - gamma)) = 0.99 per round of updates of every pair; with |Q*| <= 16,
    0.99^k * 16 < 1e-6 needs k >= 1660 rounds, so 3900 expected updates per pair leaves a wide margin."""
    agent = QLearningAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(), np.random.default_rng(0))
    pairs = list(R1)
    rng = np.random.default_rng(5)
    for _ in range(60000):
        _learn_r1(agent, *pairs[int(rng.integers(len(pairs)))])
    error = float(np.abs(agent.q_table - R1_Q)[R1_MASKS].max())
    assert error < 1e-6, error
    assert np.array_equal(agent.greedy_policy(R1_MASKS), R1_POLICY)


def test_r1_optimistic_initial_q_needs_the_masked_max() -> None:
    """ALG-001 review R-5: with Q0 = 20 above every Q* (|Q*| <= 16) the forbidden entries stay at 20, so an
    unmasked max in the target would pull the permitted entries above Q*. Sample-driven, as in (a); the
    contraction bound 0.99^k * 20 < 1e-6 needs k >= 1673 rounds, about 3900 are expected per pair."""
    assert float(R1_Q[R1_MASKS].max()) < 20.0
    agent = QLearningAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(initial_q=20.0), np.random.default_rng(0))
    pairs = list(R1)
    rng = np.random.default_rng(6)
    for _ in range(60000):
        _learn_r1(agent, *pairs[int(rng.integers(len(pairs)))])
    assert float(np.abs(agent.q_table - R1_Q)[R1_MASKS].max()) < 1e-6
    assert (agent.q_table[~R1_MASKS] == 20.0).all()


def test_r1_episode_driven_q_learning_and_forbidden_entries() -> None:
    """(b) epsilon = 1 episodes from seeded uniform starts; (d) forbidden entries stay Q0 and are never selected."""
    agent = QLearningAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(initial_q=-7.5), np.random.default_rng(1))
    _r1_episodes(agent, seed=1, episodes=20000)
    q = agent.q_table
    assert float(np.abs(q - R1_Q)[R1_MASKS].max()) < 1e-3
    assert np.array_equal(agent.greedy_policy(R1_MASKS), R1_POLICY)
    assert (q[~R1_MASKS] == -7.5).all() and (agent.update_counts[~R1_MASKS] == 0).all()


@pytest.mark.parametrize("kind", list(ModelKind))
def test_r1_dyna_q_with_zero_planning_equals_q_learning_bit_for_bit(kind: ModelKind) -> None:
    """(c) n = 0 (the general equivalence is also in tests/test_dyna_q.py, at agent and runner level)."""
    plain = QLearningAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(), np.random.default_rng([7, 0]))
    dyna = DynaQAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(), DynaQConfig(0, kind), np.random.default_rng([7, 0]), np.random.default_rng([7, 1]))
    _r1_episodes(plain, seed=7, episodes=300)
    _r1_episodes(dyna, seed=7, episodes=300)
    assert np.array_equal(plain.q_table, dyna.q_table)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_r1_planning_reaches_q_star_with_fewer_real_steps(seed: int) -> None:
    """(c) Dyna-Q with n = 10 (both model kinds; the environment is deterministic, so both models are exact)
    reaches max |Q - Q*| < 1e-3 with fewer real steps than Q-Learning on the same episodes."""
    plain = QLearningAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(), np.random.default_rng([seed, 0]))
    plain_steps = _r1_episodes(plain, seed, episodes=20000, tolerance=1e-3)
    assert plain_steps is not None
    for kind in ModelKind:
        dyna = DynaQAgent(R1_MASKS.shape[0], R1_MASKS.shape[1], _config(), DynaQConfig(10, kind), np.random.default_rng([seed, 0]),
                          np.random.default_rng([seed, 1]))
        dyna_steps = _r1_episodes(dyna, seed, episodes=20000, tolerance=1e-3)
        assert dyna_steps is not None and dyna_steps < plain_steps, (kind, dyna_steps, plain_steps)
        assert np.array_equal(dyna.greedy_policy(R1_MASKS), R1_POLICY)


# ----- R2: stochastic rewards and transitions -------------------------------------------------------

# 3 states x 2 actions, no terminal. Next state ~ R2_P[s, a]; reward = R2_MEAN[s, a] +- 0.5 (fair coin).
R2_P = np.array([[[0.7, 0.2, 0.1], [0.1, 0.3, 0.6]], [[0.3, 0.4, 0.3], [0.2, 0.2, 0.6]], [[0.5, 0.25, 0.25], [0.1, 0.1, 0.8]]])
R2_MEAN = np.array([[1.5, 0.2], [0.3, 1.6], [1.4, 0.1]])
R2_MASKS = np.ones((3, 2), dtype=bool)
R2_Q = value_iteration(
    {(s, a): [(float(R2_P[s, a, s2]), float(R2_MEAN[s, a]), s2, "continue") for s2 in range(3)] for s in range(3) for a in range(2)},
    R2_MASKS,
)
R2_POLICY, R2_GAP = _optimal_policy(R2_Q, R2_MASKS)


def _r2_tolerance() -> float:
    """4 standard deviations of the common-mode error of constant-alpha Q-Learning.

    The target y = r + gamma V*(s') has standard deviation sd_y (exact from the model: Var r = 0.25 plus
    gamma^2 Var V*(s')). An error shared by all entries follows e' = (1 - alpha (1 - gamma)) e + alpha xi, whose
    stationary standard deviation is alpha sd_y / sqrt(1 - (1 - alpha (1 - gamma))^2) (about 0.354 here)."""
    v = R2_Q.max(axis=1)
    sd_y = max(math.sqrt(0.25 + GAMMA**2 * float(R2_P[s, a] @ v**2 - (R2_P[s, a] @ v) ** 2)) for s in range(3) for a in range(2))
    contraction = 1.0 - ALPHA * (1.0 - GAMMA)
    return 4.0 * ALPHA * sd_y / math.sqrt(1.0 - contraction**2)


def _r2_train(agent: QLearningAgent, seed: int, steps: int) -> QLearningAgent:
    rng = np.random.default_rng(seed)
    for _ in range(steps):
        s, a = int(rng.integers(3)), int(rng.integers(2))
        s2 = int(rng.choice(3, p=R2_P[s, a]))
        reward = float(R2_MEAN[s, a]) + (0.5 if rng.random() < 0.5 else -0.5)
        agent.learn(s, a, reward, s2, R2_MASKS[s2], terminal=False, truncated=False)
    return agent


def test_r2_stochastic_mdp_q_learning_and_all_outcomes_dyna_q() -> None:
    assert R2_GAP >= 1.0, R2_GAP
    tolerance = _r2_tolerance()
    assert tolerance < 1.5
    plain = _r2_train(QLearningAgent(3, 2, _config(), np.random.default_rng(0)), seed=1, steps=40000)
    dyna = _r2_train(DynaQAgent(3, 2, _config(), DynaQConfig(10, ModelKind.ALL_OUTCOMES), np.random.default_rng(0),
                                np.random.default_rng(1)), seed=1, steps=8000)
    for agent in (plain, dyna):
        assert np.array_equal(agent.greedy_policy(R2_MASKS), R2_POLICY)
        assert float(np.abs(agent.q_table - R2_Q).max()) < tolerance


def test_r2_last_observation_model_still_recovers_the_policy_when_the_gap_is_large() -> None:
    """LAST_OBSERVATION replays one stale sample per pair (a biased model of a stochastic outcome); only the
    policy is asserted. Its larger Q error is reported in IMPLEMENTATION.md, not asserted."""
    dyna = _r2_train(DynaQAgent(3, 2, _config(), DynaQConfig(10, ModelKind.LAST_OBSERVATION), np.random.default_rng(0),
                                np.random.default_rng(1)), seed=1, steps=8000)
    assert np.array_equal(dyna.greedy_policy(R2_MASKS), R2_POLICY)


# ----- R3: time aliasing (the hidden set index, F-1) ----------------------------------------------

# Base states 0, 1, 2 (easy .. hard), actions KEEP / UP / DOWN (masked at the bounds), H = 3 decisions.
# Step reward u[s'] - 0.1 [a != KEEP]; the LAST decision also pays a completion bonus B[s'] (3 for ending
# in the hard state). So the best action in a base state depends on the time t, which is hidden.
R3_H = 3
R3_MASKS = np.array([[1, 1, 0], [1, 1, 1], [1, 0, 1]], dtype=bool)
R3_U, R3_BONUS, R3_COST = (1.0, 0.7, 0.2), (0.0, 0.0, 3.0), 0.1


def _r3_step(s: int, a: int, t: int) -> tuple[float, int]:
    s2 = s if a == 0 else s + 1 if a == 1 else s - 1
    return R3_U[s2] - (R3_COST if a else 0.0) + (R3_BONUS[s2] if t == R3_H else 0.0), s2


def _r3_augmented() -> tuple[dict[tuple[int, int], Outcomes], np.ndarray]:
    """The Markov MDP on (s, t), index s * H + (t - 1); the step at t = H is terminal."""
    masks = np.repeat(R3_MASKS, R3_H, axis=0)
    model = {}
    for s, t in itertools.product(range(3), range(1, R3_H + 1)):
        for a in np.flatnonzero(R3_MASKS[s]):
            reward, s2 = _r3_step(s, int(a), t)
            kind = "terminal" if t == R3_H else "continue"
            model[(s * R3_H + t - 1, int(a))] = [(1.0, reward, s2 * R3_H + min(t, R3_H - 1), kind)]
    return model, masks


R3_MODEL, R3_AUG_MASKS = _r3_augmented()
R3_Q = value_iteration(R3_MODEL, R3_AUG_MASKS)


def _stationary_value(policy: tuple[int, ...] | np.ndarray, start: int) -> float:
    """Exact discounted value of a stationary policy on base states, played for H decisions from `start`."""
    s, total = start, 0.0
    for t in range(1, R3_H + 1):
        reward, s = _r3_step(s, int(policy[s]), t)
        total += GAMMA ** (t - 1) * reward
    return total


def test_r3_optimal_action_depends_on_the_hidden_time() -> None:
    best = [[int(np.where(R3_AUG_MASKS[s * R3_H + t], R3_Q[s * R3_H + t], -np.inf).argmax()) for t in range(R3_H)] for s in range(3)]
    assert len(set(best[1])) > 1, best  # base state 1: a different optimal action at different t


def test_r3_every_stationary_policy_is_strictly_suboptimal() -> None:
    """(i) Enumerate all stationary deterministic policies on the base states (permitted actions only)."""
    optimum = float(R3_Q[1 * R3_H][R3_MASKS[1]].max())  # V*(s = 1, t = 1)
    best_stationary = max(
        _stationary_value(policy, 1) for policy in itertools.product(*(np.flatnonzero(m).tolist() for m in R3_MASKS))
    )
    assert optimum - best_stationary > 0.5, (optimum, best_stationary)


def test_r3_q_learning_on_the_augmented_state_recovers_the_optimum() -> None:
    """(ii) The same agent with t in the state (the Markov representation) finds pi* exactly."""
    agent = QLearningAgent(R3_AUG_MASKS.shape[0], R3_AUG_MASKS.shape[1], _config(), np.random.default_rng(2))
    rng = np.random.default_rng(12)
    pairs = list(R3_MODEL)
    for _ in range(20000):
        s, a = pairs[int(rng.integers(len(pairs)))]
        _, reward, s2, kind = R3_MODEL[(s, a)][0]
        agent.learn(s, a, reward, s2, None if kind == "terminal" else R3_AUG_MASKS[s2],
                    terminal=kind == "terminal", truncated=False)
    assert float(np.abs(agent.q_table - R3_Q)[R3_AUG_MASKS].max()) < 1e-6
    optimal, _ = _optimal_policy(R3_Q, R3_AUG_MASKS)
    assert np.array_equal(agent.greedy_policy(R3_AUG_MASKS), optimal)


def _greedy_time_dependent_value(q_aug: np.ndarray, start: int) -> float:
    """Exact discounted value of playing the augmented greedy policy (lowest index among maximisers)."""
    s, total = start, 0.0
    for t in range(1, R3_H + 1):
        row = s * R3_H + t - 1
        a = int(np.where(R3_AUG_MASKS[row], q_aug[row], -np.inf).argmax())
        reward, s = _r3_step(s, a, t)
        total += GAMMA ** (t - 1) * reward
    return total


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_r3_same_episodes_augmented_learner_reaches_v_star_aliased_learner_cannot(seed: int) -> None:
    """(iii) ALG-001 review R-1: both learners see the SAME seeded episodes (uniform behaviour from s = 1,
    t = 1; the aliased agent gets s, the augmented agent gets (s, t)). Learner-specific assertions that can
    fail: (a) the augmented agent's greedy play reaches V*(1, 1) exactly; (b) the aliased agent's greedy
    play is worse than V*(1, 1) by more than 0.5 (the enumeration margin of (i) is 0.8); (c) the aliased
    Q-row of base state 1 does not equal Q*(1, t, .) for ANY t (max error > 0.1 at every t), i.e. one row
    cannot hold the time-dependent values. (b) alone would follow from (i); (a) and (c) depend on what was
    learned."""
    aliased = QLearningAgent(3, 3, _config(), np.random.default_rng([seed, 0]))
    augmented = QLearningAgent(R3_AUG_MASKS.shape[0], R3_AUG_MASKS.shape[1], _config(), np.random.default_rng([seed, 1]))
    rng = np.random.default_rng([seed, 2])
    for _ in range(3000):
        s = 1
        for t in range(1, R3_H + 1):
            a = int(rng.choice(np.flatnonzero(R3_MASKS[s])))
            reward, s2 = _r3_step(s, a, t)
            last = t == R3_H
            aliased.learn(s, a, reward, s2, None if last else R3_MASKS[s2], terminal=last, truncated=False)
            row, row2 = s * R3_H + t - 1, s2 * R3_H + min(t, R3_H - 1)
            augmented.learn(row, a, reward, row2, None if last else R3_AUG_MASKS[row2], terminal=last, truncated=False)
            s = s2
    optimum = float(R3_Q[1 * R3_H][R3_MASKS[1]].max())
    assert abs(_greedy_time_dependent_value(augmented.q_table, 1) - optimum) < 1e-9
    assert _stationary_value(aliased.greedy_policy(R3_MASKS), 1) < optimum - 0.5
    row_errors = [float(np.abs(aliased.q_table[1] - R3_Q[1 * R3_H + t])[R3_MASKS[1]].max()) for t in range(R3_H)]
    assert min(row_errors) > 0.1, row_errors


# ----- R4: the real runners against a known optimum -----------------------------------------------

CONFIG = simulation_example_config()
PERFORMANCE = simulation_example_performance_config()
GATE = SafetyGate(CONFIG, [NoHarderAfterLowAccuracyConstraint(0.6), NoEasierAfterHighAccuracyConstraint(0.9)])


def _r0() -> float:
    """Per-step reward of the ConstantPatient under the R4 reward (accuracy 0.8, quality 0.7, 3 s per rep)."""
    observation = ConstantPatient().perform_set(CONFIG.settings_for(DifficultyState(2, 1, 1))).observation
    middle = reward_for_step(observation, RewardOutcome.CONTINUE, r4_reward_config()).total
    last = reward_for_step(observation, RewardOutcome.SESSION_COMPLETED, r4_reward_config()).total
    assert middle == last  # bonus 0: the reward does not depend on t
    return middle


def test_r4_model_a_runner_with_one_decision_learns_q_star_exactly() -> None:
    """(a) N = 2: the single decision is always terminal, so Q*(s, a) = r0 - c [a != KEEP]. From Q0 = 0 a pair
    updated k times holds (1 - (1 - alpha)^k) Q*, so k >= m = ceil(ln(1e-6 / |Q*|_max) / ln(0.9)) gives < 1e-6."""
    r0, cost = _r0(), r4_reward_config().change_cost
    m = math.ceil(math.log(1e-6 / r0) / math.log(1.0 - ALPHA))
    config = TrainingConfig(difficulty=CONFIG, reward=r4_reward_config(), initial_state=DifficultyState(2, 1, 1),
                            sets_per_session=2, episodes=1)
    agent = QLearningAgent(StateSpace(CONFIG).size, len(Action), _config(), np.random.default_rng(4))
    starts = (DifficultyState(2, 1, 1), DifficultyState(0, 0, 0), DifficultyState(4, 2, 3), DifficultyState(1, 1, 2))
    for start in starts:
        for episode in range(1200):
            run_episode(agent, ConstantPatient(), GATE, replace(config, initial_state=start), episode)
    space, q, counts = StateSpace(CONFIG), agent.q_table, agent.update_counts
    checked = 0
    for start in starts:
        index = space.index_of(start)
        for action in valid_actions(start, CONFIG):
            if counts[index, action.value] >= m:
                expected = r0 - (cost if action is not Action.KEEP else 0.0)
                assert abs(q[index, action.value] - expected) < 1e-6
                checked += 1
        assert agent.greedy_action(index, valid_mask(start, CONFIG)) == Action.KEEP.value
    assert checked >= 10, f"only {checked} pairs reached m = {m} updates"


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_r4_model_b_runner_with_d052_prefers_keep(seed: int) -> None:
    """(b) N = 5 with continue_across_sessions: every step bootstraps, Q*(s, KEEP) = r0 / (1 - gamma) and
    Q*(s, change) = Q*(s, KEEP) - c. Dyna-Q (n = 100, epsilon = 1) for 300 sessions (each starting where the
    last one ended), then 60000 extra planning updates (the LAST_OBSERVATION model is exact here). Greedy is
    KEEP at every state whose valid actions were all observed. The remaining max |Q - Q*| over observed
    pairs (about gamma * c, from successors whose KEEP was never observed) is reported, not asserted."""
    config = TrainingConfig(difficulty=CONFIG, reward=r4_reward_config(), initial_state=DifficultyState(2, 1, 1),
                            sets_per_session=5, episodes=1)
    agent = DynaQAgent(180, len(Action), _config(), DynaQConfig(100), np.random.default_rng([seed, 0]),
                       np.random.default_rng([seed, 1]))
    state = config.initial_state
    for episode in range(300):
        log, _ = run_episode_model_b(agent, ConstantPatient(), GATE, replace(config, initial_state=state), PERFORMANCE,
                                     episode, continue_across_sessions=True)
        state = log.steps[-1].next_state
    agent.plan(60000)
    q, counts = agent.q_table, agent.update_counts
    well = 0
    for index_a, difficulty in enumerate(StateSpace(CONFIG)):
        index_b = index_a * 3 + 1  # accuracy 0.8 is always MEDIUM
        mask = valid_mask(difficulty, CONFIG)
        if (counts[index_b][mask] >= 1).all():
            well += 1
            assert agent.greedy_action(index_b, mask) == Action.KEEP.value, difficulty
            assert q[index_b, Action.KEEP.value] == pytest.approx(_r0() / (1 - GAMMA), abs=0.5)
    assert well >= 30, well
