"""ALG-002 reference-environment validation of tabular Q-Learning (PLAN section 6). Opt-in experiment.

SIMULATION-ONLY. The environments E1-E3 are small synthetic MDPs with a KNOWN optimal Q* (value
iteration), built to test the project's `QLearningAgent` against ground truth. They are not models of
patients, and nothing here is a clinical result.

What is fixed before any learning run (pre-registration, D-077 Proposed; PLAN section 6):
- the environments E1 (deterministic lattice), E2 (stochastic lattice), E3 (small stochastic MDP);
- the conditions (behaviour x Q0), the budget T = 100 000 real updates, checkpoints every 1000;
- the acceptance rules RA-1..RA-5 (below, `acceptance_rows`).
`--prereg-only` writes `config.json` with Q*, the action gaps and the neighbourhood bound B of every
environment and exits, so the record exists before the first learning run.

E3 redesign (PLAN 6.2 pre-registration rule, applied before any learning run): with the PLAN's original
rewards the minimum action gap is g = 0.232 and B = 19.69 (the 50 % terminal row (2, 1) has a target sd of
6.95), so g < 2B. Scaling the rewards cannot fix this (g and B are both linear in the reward scale). The
mean rewards were therefore changed, keeping every transition probability: optimal rows (0,0), (1,1),
(2,0) have mean reward H = 2.0, the other rows L = -1.5, and the terminal reward of (2, 1) is
T = L + gamma * H / (1 - gamma) = 16.5 (equal to the continuation value, so the terminal/continue mixture
adds no variance). Then V* = 20 in every state, g = 3.5, sd_y = 0.5, B = 1.418, 2B = 2.835 < g. The
original definition is kept as `make_e3_original` for the record.

The oracle (`oracle_update`) and the value iteration import nothing from `backend.rl`; the agent under test
is the production `QLearningAgent` with `EpsilonSchedule`.

    python -m experiments.q_learning_validation [--seed 2026] [--out-dir results/alg002/reference]
        [--workers 2] [--quick] [--no-svg] [--prereg-only] [--pilot]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig  # noqa: E402
from experiments.svg_plot import BarGroup, Series, bar_chart, line_chart, write_svg  # noqa: E402

BANNER = "SIMULATION-ONLY. Synthetic reference MDPs with known Q*; not patient models, not clinical results."
TAG = 2002  # spawn-key tag of ALG-002 (keeps the streams disjoint from DEV-008)
DEFAULT_SEED = 2026
DEFAULT_OUT_DIR = Path("results") / "alg002" / "reference"
ALPHA = 0.1  # production value (spec EQ15)
GAMMA = 0.9  # production value (spec EQ17)
STEPS = 100_000
EVERY = 1000
SEEDS = 10
QUICK_STEPS = 1000
QUICK_EVERY = 250
QUICK_SEEDS = 2
OPT_TOL = 1e-9  # Opt(s) = {a: Q*(s,a) >= V*(s) - 1e-9}
E1_TOL = 1e-3  # conv_step tolerance on E1

# E1 / E2 actions
KEEP, X_PLUS, X_MINUS, Y_PLUS, Y_MINUS = range(5)
ACTION_NAMES = ("KEEP", "X+", "X-", "Y+", "Y-")
NX, NY = 4, 3


@dataclass(frozen=True)
class Outcome:
    """One outcome of a (state, action): probability, mean reward, +-noise (fair coin), next state, terminal.

    The terminal flag is named `ends_episode` so that the F-10 scan of ALG-001
    (`tests/test_mdp_episode_semantics.py`, no reader of a logged `StepRecord` terminal flag) stays exact.
    """

    probability: float
    reward: float
    noise: float
    next_state: int
    ends_episode: bool


@dataclass(frozen=True)
class TabularEnv:
    """A finite MDP with action masks. Only `decision_states` are scored."""

    name: str
    masks: np.ndarray  # (n_states, n_actions) bool
    decision_states: tuple[int, ...]
    outcomes: Mapping[tuple[int, int], tuple[Outcome, ...]]
    horizon: int  # episode cut (TRUNCATED, bootstraps)

    @property
    def n_states(self) -> int:
        """Number of states."""
        return int(self.masks.shape[0])

    @property
    def n_actions(self) -> int:
        """Number of actions."""
        return int(self.masks.shape[1])

    def decision_pairs(self) -> list[tuple[int, int]]:
        """Permitted pairs of the decision states, in (state, action) order."""
        return [(s, a) for s in self.decision_states for a in range(self.n_actions) if self.masks[s, a]]


# ----- environments ------------------------------------------------------------------------------


def _xy(s: int) -> tuple[int, int]:
    return divmod(s, NY)


def _move(s: int, a: int) -> int | None:
    x, y = _xy(s)
    dx, dy = {KEEP: (0, 0), X_PLUS: (1, 0), X_MINUS: (-1, 0), Y_PLUS: (0, 1), Y_MINUS: (0, -1)}[a]
    x2, y2 = x + dx, y + dy
    if not (0 <= x2 < NX and 0 <= y2 < NY):
        return None
    return x2 * NY + y2


def _utility(s: int) -> float:
    x, y = _xy(s)
    return 1.0 - 0.25 * abs(x - 2) - 0.25 * abs(y - 1)


def lattice_masks() -> np.ndarray:
    """Valid moves of the 4 x 3 lattice; Y- is forbidden at (2, 2) (the extra guard)."""
    masks = np.zeros((NX * NY, 5), dtype=bool)
    for s in range(NX * NY):
        for a in range(5):
            masks[s, a] = _move(s, a) is not None
    masks[2 * NY + 2, Y_MINUS] = False
    return masks


def _decision_states() -> tuple[int, ...]:
    return tuple(s for s in range(NX * NY) if _xy(s)[0] <= 2)


def make_e1() -> TabularEnv:
    """E1, deterministic lattice (PLAN 6.2). Entering x = 3 is a terminal quit with r = -2."""
    masks = lattice_masks()
    outcomes: dict[tuple[int, int], tuple[Outcome, ...]] = {}
    for s in _decision_states():
        for a in range(5):
            if not masks[s, a]:
                continue
            s2 = _move(s, a)
            assert s2 is not None
            if _xy(s2)[0] == 3:
                outcomes[(s, a)] = (Outcome(1.0, -2.0, 0.0, s2, True),)
            else:
                outcomes[(s, a)] = (Outcome(1.0, _utility(s2) - 0.1 * (a != KEEP), 0.0, s2, False),)
    return TabularEnv("E1", masks, _decision_states(), outcomes, horizon=10)


def _e2_landing(s_from: int, s2: int, moved: bool, p: float) -> list[Outcome]:
    """Outcomes of landing in s2 with probability p (quit risks of E2)."""
    x2 = _xy(s2)[0]
    reward = _utility(s2) - 0.1 * moved
    if x2 == 3:
        return [Outcome(p, -2.0, 0.0, s2, True)]
    if x2 == 2:
        return [Outcome(p * 0.05, -2.0, 0.0, s2, True), Outcome(p * 0.95, reward, 0.5, s2, False)]
    return [Outcome(p, reward, 0.5, s2, False)]


def make_e2() -> TabularEnv:
    """E2, stochastic lattice (PLAN 6.2): slips 0.2, quit 0.05 at x' = 2, quit 1 at x' = 3, reward noise +-0.5.

    A slip keeps s' = s with reward u(s) - 0.1 (the change cost still applies).
    """
    masks = lattice_masks()
    outcomes: dict[tuple[int, int], tuple[Outcome, ...]] = {}
    for s in _decision_states():
        for a in range(5):
            if not masks[s, a]:
                continue
            s2 = _move(s, a)
            assert s2 is not None
            if a == KEEP:
                outs = _e2_landing(s, s, False, 1.0)
            else:
                outs = _e2_landing(s, s2, True, 0.8) + _e2_landing(s, s, True, 0.2)
            outcomes[(s, a)] = tuple(outs)
    return TabularEnv("E2", masks, _decision_states(), outcomes, horizon=10)


_E3_P = {
    (0, 0): (0.8, 0.2, 0.0),
    (0, 1): (0.1, 0.2, 0.7),
    (1, 0): (0.5, 0.5, 0.0),
    (1, 1): (0.0, 0.3, 0.7),
    (2, 0): (0.6, 0.2, 0.2),
}


def _e3(name: str, means: Mapping[tuple[int, int], float], terminal_reward: float, continue_reward: float) -> TabularEnv:
    outcomes: dict[tuple[int, int], tuple[Outcome, ...]] = {}
    for (s, a), probs in _E3_P.items():
        outcomes[(s, a)] = tuple(Outcome(p, means[(s, a)], 0.5, s2, False) for s2, p in enumerate(probs) if p > 0)
    outcomes[(2, 1)] = (Outcome(0.5, terminal_reward, 0.5, 2, True), Outcome(0.5, continue_reward, 0.5, 2, False))
    return TabularEnv(name, np.ones((3, 2), dtype=bool), (0, 1, 2), outcomes, horizon=50)


def make_e3_original() -> TabularEnv:
    """E3 as first written in PLAN 6.2 (rejected by the pre-registration rule g >= 2B; kept for the record)."""
    means = {(0, 0): 1.0, (0, 1): 0.0, (1, 0): 0.2, (1, 1): 1.5, (2, 0): 2.0}
    return _e3("E3-original", means, terminal_reward=-1.0, continue_reward=0.5)


E3_HIGH = 2.0
E3_LOW = -1.5


def make_e3() -> TabularEnv:
    """E3 after the pre-registered redesign (module docstring): H = 2.0, L = -1.5, terminal reward 16.5."""
    means = {(0, 0): E3_HIGH, (0, 1): E3_LOW, (1, 0): E3_LOW, (1, 1): E3_HIGH, (2, 0): E3_HIGH}
    terminal = E3_LOW + GAMMA * E3_HIGH / (1.0 - GAMMA)
    return _e3("E3", means, terminal_reward=terminal, continue_reward=E3_LOW)


def make_envs() -> tuple[TabularEnv, TabularEnv, TabularEnv]:
    """E1, E2, E3 (index 0, 1, 2 in the seed keys)."""
    return make_e1(), make_e2(), make_e3()


# ----- exact solution (no backend.rl import) -----------------------------------------------------


def _masked_max(row: Sequence[float], mask: Sequence[bool]) -> float:
    best = -math.inf
    for value, allowed in zip(row, mask):
        if allowed and value > best:
            best = value
    return best


def value_iteration(env: TabularEnv, gamma: float, tol: float = 1e-12) -> np.ndarray:
    """Q* by value iteration with the same masked max and terminal rule as the TD target.

    Q(s,a) = sum_o p_o * (r_o + [not terminal_o] * gamma * max_{a' in M(s')} Q(s', a')). Pairs without
    outcomes (non-decision states) stay 0 and are never scored. The noise has mean 0 and does not enter.
    """
    q = np.zeros((env.n_states, env.n_actions))
    for _ in range(100_000):
        new = np.zeros_like(q)
        values = [_masked_max(q[s], env.masks[s]) for s in range(env.n_states)]
        for (s, a), outs in env.outcomes.items():
            new[s, a] = math.fsum(o.probability * (o.reward + (0.0 if o.ends_episode else gamma * values[o.next_state])) for o in outs)
        change = float(np.max(np.abs(new - q)))
        q = new
        if change < tol:
            return q
    raise RuntimeError("value iteration did not converge")


def optimal_sets(q_star: np.ndarray, masks: np.ndarray, states: Sequence[int], tol: float = OPT_TOL) -> dict[int, frozenset[int]]:
    """Opt(s) = {a in M(s): Q*(s,a) >= V*(s) - tol} for every decision state."""
    result = {}
    for s in states:
        v = _masked_max(q_star[s], masks[s])
        result[s] = frozenset(a for a in range(masks.shape[1]) if masks[s, a] and q_star[s, a] >= v - tol)
    return result


def action_gaps(q_star: np.ndarray, env: TabularEnv) -> dict[int, float]:
    """Per decision state: V* minus the best NON-optimal permitted value (inf if every action is optimal)."""
    opt = optimal_sets(q_star, env.masks, env.decision_states)
    gaps = {}
    for s in env.decision_states:
        v = _masked_max(q_star[s], env.masks[s])
        others = [q_star[s, a] for a in range(env.n_actions) if env.masks[s, a] and a not in opt[s]]
        gaps[s] = v - max(others) if others else math.inf
    return gaps


def target_sd(env: TabularEnv, q_star: np.ndarray, gamma: float) -> dict[tuple[int, int], float]:
    """Exact standard deviation of the TD target y = r + gamma V*(s') under Q*, per decision pair."""
    values = [_masked_max(q_star[s], env.masks[s]) for s in range(env.n_states)]
    result = {}
    for (s, a), outs in env.outcomes.items():
        mean = q_star[s, a]
        var = 0.0
        for o in outs:
            base = o.reward + (0.0 if o.ends_episode else gamma * values[o.next_state])
            for e in (-o.noise, o.noise):
                var += 0.5 * o.probability * (base + e - mean) ** 2
        result[(s, a)] = math.sqrt(max(var, 0.0))
    return result


def neighbourhood_bound(env: TabularEnv, q_star: np.ndarray, alpha: float, gamma: float) -> float:
    """B = 4 alpha sd_y / sqrt(1 - (1 - alpha (1 - gamma))^2), sd_y = the largest exact target sd (PLAN 6.2)."""
    sd = max(target_sd(env, q_star, gamma).values())
    return 4.0 * alpha * sd / math.sqrt(1.0 - (1.0 - alpha * (1.0 - gamma)) ** 2)


# ----- independent oracle --------------------------------------------------------------------------


def oracle_update(
    q: list[list[float]],
    s: int,
    a: int,
    r: float,
    s2: int,
    mask2: Sequence[bool] | None,
    terminal: bool,
    truncated: bool,
    alpha: float,
    gamma: float,
) -> float:
    """Pure-Python Q-Learning update on a list-of-lists table; returns delta = y - Q(s, a).

    y = r if terminal, else r + gamma * max_{a' : mask2[a']} q[s2][a'] (continue and truncated alike);
    q[s][a] = old + alpha * (y - old). Written independently of `QLearningAgent` (no shared code).
    """
    if terminal and truncated:
        raise ValueError("terminal and truncated are mutually exclusive")
    if terminal:
        y = float(r)
    else:
        if mask2 is None:
            raise ValueError("mask2 is required unless terminal")
        best = None
        for value, allowed in zip(q[s2], mask2):
            if allowed and (best is None or value > best):
                best = value
        if best is None:
            raise ValueError("empty mask")
        y = float(r) + gamma * best
    old = q[s][a]
    q[s][a] = old + alpha * (y - old)
    return y - old


# ----- conditions and runs -------------------------------------------------------------------------


@dataclass(frozen=True)
class Condition:
    """A behaviour x Q0 condition (PLAN 6.3)."""

    name: str
    index: int
    behaviour: str  # "gen", "eps", "oracle_rm", "oracle_trunc"
    epsilon: tuple[float, float]  # (eps0, decay factor) for "eps"
    q0: str  # "zero", "opt", "pess"
    production: bool  # the production QLearningAgent is the learner


CONDITIONS = (
    Condition("GEN-0", 0, "gen", (0.0, 1.0), "zero", True),
    Condition("GEN-opt", 1, "gen", (0.0, 1.0), "opt", True),
    Condition("GEN-pess", 2, "gen", (0.0, 1.0), "pess", True),
    Condition("EPS0.1-0", 3, "eps", (0.1, 1.0), "zero", True),
    Condition("EPS0.1-opt", 4, "eps", (0.1, 1.0), "opt", True),
    Condition("EPS0.1-pess", 5, "eps", (0.1, 1.0), "pess", True),
    Condition("EPS1-0", 6, "eps", (1.0, 1.0), "zero", True),
    Condition("SCHED-0", 7, "eps", (0.9, 0.9999), "zero", True),
    Condition("FAST-0", 8, "eps", (0.9, 0.999), "zero", True),
    Condition("ORACLE-RM", 9, "oracle_rm", (1.0, 1.0), "zero", False),
    Condition("ORACLE-TRUNC-AS-TERMINAL", 10, "oracle_trunc", (1.0, 1.0), "zero", False),
)
CONDITION_BY_NAME = {c.name: c for c in CONDITIONS}
Q0_LEVELS = {"E1": {"zero": 0.0, "opt": 10.0, "pess": -20.0}, "E2": {"zero": 0.0, "opt": 15.0, "pess": -20.0}, "E3": {"zero": 0.0}}
ENV_CONDITIONS = {
    "E1": tuple(c.name for c in CONDITIONS[:9]) + ("ORACLE-TRUNC-AS-TERMINAL",),
    "E2": tuple(c.name for c in CONDITIONS[:10]),
    "E3": ("GEN-0", "EPS0.1-0"),
}
ENV_INDEX = {"E1": 0, "E2": 1, "E3": 2}


@dataclass(frozen=True)
class Job:
    """One run: environment, condition, seed, budget."""

    env: str
    condition: str
    seed: int
    master_seed: int
    steps: int
    every: int
    keep_log: bool


@dataclass
class RunResult:
    """Curves, final table and the RA-4 replay outcome of one run."""

    job: Job
    curve: list[dict[str, float]] = field(default_factory=list)
    final_q: list[list[float]] = field(default_factory=list)
    final_counts: list[list[int]] = field(default_factory=list)
    replay_equal: bool | None = None
    seconds: float = 0.0


def _greedy_lowest(row: np.ndarray, mask: np.ndarray) -> int:
    best = row[mask].max()
    return int(np.flatnonzero(mask & (row == best))[0])


def checkpoint_metrics(
    q: np.ndarray, counts: np.ndarray, env: TabularEnv, q_star: np.ndarray, opt: Mapping[int, frozenset[int]]
) -> dict[str, float]:
    """PLAN 6.4 metrics on the decision pairs/states of `env`."""
    pairs = env.decision_pairs()
    errors = np.array([q[s, a] - q_star[s, a] for s, a in pairs])
    agree = agree_set = 0
    loss = 0.0
    for s in env.decision_states:
        mask = env.masks[s]
        g = _greedy_lowest(q[s], mask)
        agree += g in opt[s]
        best = q[s][mask].max()
        maximisers = set(np.flatnonzero(mask & (q[s] == best)).tolist())
        agree_set += maximisers <= opt[s]
        v_star = _masked_max(q_star[s], mask)
        loss = max(loss, v_star - q_star[s, g])
    n_states = len(env.decision_states)
    c = np.array([counts[s, a] for s, a in pairs])
    return {
        "max_err": float(np.abs(errors).max()),
        "mean_err": float(np.abs(errors).mean()),
        "signed_err": float(errors.mean()),
        "agreement": agree / n_states,
        "agreement_set": agree_set / n_states,
        "value_loss": float(loss),
        "coverage_1": float((c >= 1).mean()),
        "coverage_10": float((c >= 10).mean()),
    }


class _Sampler:
    """Samples outcomes of an env with one generator; returns (reward, next_state, terminal)."""

    def __init__(self, env: TabularEnv, rng: np.random.Generator) -> None:
        self._rng = rng
        self._table = {}
        for key, outs in env.outcomes.items():
            cum = np.cumsum([o.probability for o in outs])
            cum[-1] = 1.0
            self._table[key] = (cum, outs)

    def sample(self, s: int, a: int) -> tuple[float, int, bool]:
        cum, outs = self._table[(s, a)]
        u = self._rng.random()
        o = outs[int(np.searchsorted(cum, u, side="right"))] if len(outs) > 1 else outs[0]
        reward = o.reward
        if o.noise:
            reward = o.reward + (o.noise if self._rng.random() < 0.5 else -o.noise)
        return reward, o.next_state, o.ends_episode


def _streams(job: Job) -> tuple[np.random.Generator, np.random.Generator]:
    seq = np.random.SeedSequence(job.master_seed, spawn_key=(TAG, ENV_INDEX[job.env], CONDITION_BY_NAME[job.condition].index, job.seed))
    env_seq, explore_seq = seq.spawn(2)
    return np.random.default_rng(env_seq), np.random.default_rng(explore_seq)


def run_job(job: Job) -> RunResult:
    """Run one (env, condition, seed). Picklable entry point for the process pool."""
    start = time.perf_counter()
    env = {"E1": make_e1, "E2": make_e2, "E3": make_e3}[job.env]()
    q_star = value_iteration(env, GAMMA)
    opt = optimal_sets(q_star, env.masks, env.decision_states)
    condition = CONDITION_BY_NAME[job.condition]
    q0 = Q0_LEVELS[job.env][condition.q0]
    env_rng, explore_rng = _streams(job)
    sampler = _Sampler(env, env_rng)
    pairs = env.decision_pairs()
    result = RunResult(job)
    log: list[tuple[int, int, float, int, bool, bool]] = []

    if condition.production:
        eps0, decay = condition.epsilon
        config = QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(eps0, decay, 0.0), q0)
        agent = QLearningAgent(env.n_states, env.n_actions, config, explore_rng)

        def table() -> np.ndarray:
            return agent.q_table

        def counts() -> np.ndarray:
            return agent.update_counts

        def epsilon() -> float:
            return agent.epsilon

        def select(s: int) -> int:
            return agent.select_action(s, env.masks[s])

        def learn(s: int, a: int, r: float, s2: int, terminal: bool, truncated: bool) -> None:
            agent.learn(s, a, r, s2, None if terminal else env.masks[s2], terminal=terminal, truncated=truncated)

        def end_episode() -> None:
            agent.decay_epsilon()
    else:
        oq = [[q0] * env.n_actions for _ in range(env.n_states)]
        oc = [[0] * env.n_actions for _ in range(env.n_states)]
        mask_lists = env.masks.tolist()

        def table() -> np.ndarray:
            return np.array(oq)

        def counts() -> np.ndarray:
            return np.array(oc)

        def epsilon() -> float:
            return 1.0

        def select(s: int) -> int:
            allowed = np.flatnonzero(env.masks[s])
            return int(allowed[explore_rng.integers(len(allowed))])

        def learn(s: int, a: int, r: float, s2: int, terminal: bool, truncated: bool) -> None:
            oc[s][a] += 1
            alpha = oc[s][a] ** -0.8 if condition.behaviour == "oracle_rm" else ALPHA
            if condition.behaviour == "oracle_trunc" and truncated:
                terminal, truncated = True, False  # the time-limit cut treated as terminal (descriptive bias)
            oracle_update(oq, s, a, r, s2, None if terminal else mask_lists[s2], terminal, truncated, alpha, GAMMA)

        def end_episode() -> None:
            return None

    def record(step: int) -> None:
        row = {"step": float(step), "epsilon": epsilon()}
        row.update(checkpoint_metrics(table(), counts(), env, q_star, opt))
        result.curve.append(row)

    record(0)
    done = 0
    if condition.behaviour == "gen":
        while done < job.steps:
            s, a = pairs[int(env_rng.integers(len(pairs)))]
            r, s2, terminal = sampler.sample(s, a)
            learn(s, a, r, s2, terminal, False)
            if job.keep_log:
                log.append((s, a, r, s2, terminal, False))
            done += 1
            if done % job.every == 0:
                record(done)
    else:
        while done < job.steps:
            s = env.decision_states[int(env_rng.integers(len(env.decision_states)))]
            for t in range(env.horizon):
                a = select(s)
                r, s2, terminal = sampler.sample(s, a)
                truncated = (not terminal) and t == env.horizon - 1
                learn(s, a, r, s2, terminal, truncated)
                if job.keep_log:
                    log.append((s, a, r, s2, terminal, truncated))
                done += 1
                if done % job.every == 0:
                    record(done)
                if terminal or done >= job.steps:
                    break
                s = s2
            end_episode()
    final = table()
    result.final_q = final.tolist()
    result.final_counts = counts().tolist()
    if job.keep_log and condition.production:
        replay = [[q0] * env.n_actions for _ in range(env.n_states)]
        mask_lists = env.masks.tolist()
        for s, a, r, s2, terminal, truncated in log:
            oracle_update(replay, s, a, r, s2, None if terminal else mask_lists[s2], terminal, truncated, ALPHA, GAMMA)
        result.replay_equal = bool(np.array_equal(np.array(replay), final))
    result.seconds = time.perf_counter() - start
    return result


# ----- orchestration -------------------------------------------------------------------------------


def make_jobs(master_seed: int, steps: int, every: int, seeds: int) -> list[Job]:
    """All 220 runs (or the quick subset) in a fixed order."""
    jobs = []
    for env_name, names in ENV_CONDITIONS.items():
        for name in names:
            for seed in range(seeds):
                jobs.append(Job(env_name, name, seed, master_seed, steps, every, keep_log=(seed == 0)))
    return jobs


def prereg_record() -> dict[str, object]:
    """Q*, V*, Opt sets, gaps, target sds and B of every environment (written before any learning run)."""
    record: dict[str, object] = {}
    for env in (make_e1(), make_e2(), make_e3(), make_e3_original()):
        q_star = value_iteration(env, GAMMA)
        opt = optimal_sets(q_star, env.masks, env.decision_states)
        gaps = action_gaps(q_star, env)
        finite = [g for g in gaps.values() if math.isfinite(g)]
        sds = target_sd(env, q_star, GAMMA)
        record[env.name] = {
            "n_decision_pairs": len(env.decision_pairs()),
            "horizon": env.horizon,
            "q_star": {f"{s},{a}": q_star[s, a] for s, a in env.decision_pairs()},
            "v_star": {str(s): _masked_max(q_star[s], env.masks[s]) for s in env.decision_states},
            "optimal_actions": {str(s): sorted(opt[s]) for s in env.decision_states},
            "min_gap": min(finite) if finite else math.inf,
            "max_target_sd": max(sds.values()),
            "bound_B": neighbourhood_bound(env, q_star, ALPHA, GAMMA),
        }
    return record


def acceptance_rows(results: Sequence[RunResult], bounds: Mapping[str, float], seeds: int) -> list[dict[str, object]]:
    """RA-1..RA-5 (PLAN 6.5), evaluated at T. Every row is reported, pass or fail."""
    final = {(r.job.env, r.job.condition, r.job.seed): r.curve[-1] for r in results}
    tables = {(r.job.env, r.job.condition, r.job.seed): np.array(r.final_q) for r in results}
    rows: list[dict[str, object]] = []

    def count(env: str, cond: str, test) -> tuple[int, list[float]]:
        vals = [final[(env, cond, s)] for s in range(seeds)]
        return sum(bool(test(v)) for v in vals), [v["max_err"] for v in vals]

    for cond in ("GEN-0", "GEN-opt", "GEN-pess"):
        n, errs = count("E1", cond, lambda v: v["max_err"] < 1e-6 and v["agreement"] == 1.0)
        rows.append({"rule": "RA-1", "env": "E1", "condition": cond, "passed_seeds": n, "required": seeds,
                     "pass": n == seeds, "detail": f"max_err at T: max {max(errs):.3e}"})
    for cond in ("EPS1-0", "EPS0.1-0"):
        if cond == "EPS1-0":
            n, errs = count("E1", cond, lambda v: v["agreement"] == 1.0 and v["max_err"] < 1e-2)
        else:
            n, errs = count("E1", cond, lambda v: v["agreement"] == 1.0)
        rows.append({"rule": "RA-2", "env": "E1", "condition": cond, "passed_seeds": n, "required": seeds,
                     "pass": n == seeds, "detail": f"max_err at T: min {min(errs):.3e} max {max(errs):.3e}"})
    b = bounds["E3"]
    need = seeds - 1 if seeds >= 10 else seeds
    for cond in ("GEN-0", "EPS0.1-0"):
        n, errs = count("E3", cond, lambda v: v["agreement"] == 1.0 and v["max_err"] <= b)
        rows.append({"rule": "RA-3", "env": "E3", "condition": cond, "passed_seeds": n, "required": need,
                     "pass": n >= need, "detail": f"B = {b:.4f}; max_err at T: max {max(errs):.4f}"})
    replays = [r for r in results if r.replay_equal is not None]
    equal = sum(r.replay_equal is True for r in replays)
    rows.append({"rule": "RA-4", "env": "all", "condition": "seed 0 of every production condition", "passed_seeds": equal,
                 "required": len(replays), "pass": equal == len(replays) and len(replays) > 0,
                 "detail": "oracle replay of the logged transitions is bit-equal to the final table"})
    env = make_e1()
    pairs = env.decision_pairs()
    diffs = []
    for s in range(seeds):
        a_tab, b_tab = tables[("E1", "GEN-opt", s)], tables[("E1", "GEN-pess", s)]
        diffs.append(max(abs(a_tab[p] - b_tab[p]) for p in pairs))
    n = sum(d < 2e-6 for d in diffs)
    rows.append({"rule": "RA-5", "env": "E1", "condition": "GEN-opt vs GEN-pess", "passed_seeds": n, "required": seeds,
                 "pass": n == seeds, "detail": f"max |Q_T(opt) - Q_T(pess)| = {max(diffs):.3e}"})
    return rows


def conv_step(curve: Sequence[Mapping[str, float]], key: str, ok) -> float | None:
    """First checkpoint step after which `ok(curve[key])` holds at every later checkpoint (None = censored)."""
    first = None
    for row in curve:
        if ok(row[key]):
            if first is None:
                first = row["step"]
        else:
            first = None
    return first


def _fmt(value: object) -> str:
    if isinstance(value, float):
        return repr(value)
    if value is None:
        return "censored"
    return str(value)


def _write_csv(path: Path, columns: Sequence[str], rows: Sequence[Mapping[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow([_fmt(row.get(c)) for c in columns])


CURVE_COLUMNS = ("env", "condition", "seed", "step", "max_err", "mean_err", "signed_err", "agreement", "agreement_set",
                 "value_loss", "coverage_1", "coverage_10", "epsilon")
FINAL_COLUMNS = ("env", "condition", "seed", "max_err", "mean_err", "signed_err", "agreement", "agreement_set", "value_loss",
                 "coverage_1", "coverage_10", "epsilon", "conv_step", "policy_conv_step", "q_min_decision", "q_max_decision",
                 "exact_tie_states", "designed_tie_exact", "designed_tie_max_absdiff")
E1_DESIGNED_TIES = {1 * NY + 0: (X_PLUS, Y_PLUS), 0 * NY + 0: (X_PLUS, Y_PLUS), 0 * NY + 2: (X_PLUS, Y_MINUS)}


def final_rows(results: Sequence[RunResult], bounds: Mapping[str, float]) -> list[dict[str, object]]:
    """One row per run at T, with conv_step (tol 1e-3 E1, B for E2/E3) and tie diagnostics (C-15)."""
    envs = {e.name: e for e in make_envs()}
    rows = []
    for r in results:
        env = envs[r.job.env]
        q = np.array(r.final_q)
        tol = E1_TOL if r.job.env == "E1" else bounds[r.job.env]
        row: dict[str, object] = {"env": r.job.env, "condition": r.job.condition, "seed": r.job.seed}
        row.update({k: v for k, v in r.curve[-1].items() if k != "step"})
        row["conv_step"] = conv_step(r.curve, "max_err", lambda v, tol=tol: v <= tol)
        row["policy_conv_step"] = conv_step(r.curve, "agreement", lambda v: v == 1.0)
        vals = [q[s, a] for s, a in env.decision_pairs()]
        row["q_min_decision"], row["q_max_decision"] = float(min(vals)), float(max(vals))
        ties = 0
        for s in env.decision_states:
            m = env.masks[s]
            ties += int(np.sum(m & (q[s] == q[s][m].max())) > 1)
        row["exact_tie_states"] = ties
        if r.job.env == "E1":
            diffs = [abs(q[s, a1] - q[s, a2]) for s, (a1, a2) in E1_DESIGNED_TIES.items()]
            row["designed_tie_exact"] = sum(d == 0.0 for d in diffs)
            row["designed_tie_max_absdiff"] = float(max(diffs))
        rows.append(row)
    return rows


def _median(values: Sequence[float]) -> float:
    return float(statistics.median(values))


def _log10(value: float) -> float:
    return math.log10(max(value, 1e-16))


def write_plots(out_dir: Path, results: Sequence[RunResult]) -> list[str]:
    """SVG plots (PLAN 6.6). Median over seeds as the line, min..max over seeds as the shaded band."""
    by_key: dict[tuple[str, str], list[RunResult]] = {}
    for r in results:
        by_key.setdefault((r.job.env, r.job.condition), []).append(r)
    written = []

    def series(env: str, cond: str, key: str, transform=lambda v: v, dashed: bool = False) -> Series | None:
        runs = by_key.get((env, cond))
        if not runs:
            return None
        points, band = [], []
        for i, row in enumerate(runs[0].curve):
            vals = [transform(run.curve[i][key]) for run in runs]
            x = row["step"]
            points.append((x, _median(vals)))
            band.append((x, min(vals), max(vals)))
        return Series(f"{cond}", points, band, dashed)

    groups = {
        "q0": ("GEN-0", "GEN-opt", "GEN-pess", "EPS0.1-0", "EPS0.1-opt", "EPS0.1-pess"),
        "eps": ("EPS1-0", "EPS0.1-0", "SCHED-0", "FAST-0"),
    }
    for env in ("E1", "E2", "E3"):
        for group, names in groups.items():
            lines = [s for s in (series(env, n, "max_err", _log10) for n in names) if s is not None]
            if lines:
                path = out_dir / f"{env}_log10_max_err_{group}.svg"
                write_svg(path, line_chart(f"{env}: log10 max |Q - Q*| over decision pairs ({group})", "real updates",
                                           "log10 max_err (median; band = min..max over seeds)", lines))
                written.append(path.name)
                lines = [s for s in (series(env, n, "mean_err", _log10) for n in names) if s is not None]
                path = out_dir / f"{env}_log10_mean_err_{group}.svg"
                write_svg(path, line_chart(f"{env}: log10 mean |Q - Q*| ({group})", "real updates",
                                           "log10 mean_err (median; band = min..max)", lines))
                written.append(path.name)
        names = [n for n in ENV_CONDITIONS[env] if CONDITION_BY_NAME[n].production]
        lines = [s for s in (series(env, n, "agreement") for n in names) if s is not None]
        path = out_dir / f"{env}_agreement.svg"
        write_svg(path, line_chart(f"{env}: agreement with an optimal action (ties count)", "real updates",
                                   "share of decision states (median; band = min..max)", lines))
        written.append(path.name)
        lines = [s for s in (series(env, n, "coverage_1") for n in names) if s is not None]
        lines += [s for s in (series(env, n, "coverage_10", dashed=True) for n in names) if s is not None]
        lines = [Series(s.name + (" >=10" if s.dashed else " >=1"), s.points, s.band, s.dashed) for s in lines]
        path = out_dir / f"{env}_coverage.svg"
        write_svg(path, line_chart(f"{env}: share of decision pairs updated >= 1 (solid) and >= 10 (dashed)", "real updates",
                                   "coverage (median)", [Series(s.name, s.points, (), s.dashed) for s in lines]))
        written.append(path.name)
    lines = [s for s in (series("E2", n, "max_err", _log10) for n in ("ORACLE-RM", "EPS1-0")) if s is not None]
    if lines:
        path = out_dir / "E2_oracle_rm_vs_constant_alpha.svg"
        write_svg(path, line_chart("E2: Robbins-Monro step (oracle, alpha_n = n^-0.8) vs constant alpha = 0.1, uniform behaviour",
                                   "real updates", "log10 max_err (median; band = min..max)", lines))
        written.append(path.name)
    lines = [s for s in (series("E1", n, "max_err", _log10) for n in ("ORACLE-TRUNC-AS-TERMINAL", "EPS1-0")) if s is not None]
    if lines:
        path = out_dir / "E1_truncation_as_terminal.svg"
        write_svg(path, line_chart("E1: time-limit cut treated as terminal (oracle) vs bootstrapped (production), uniform behaviour",
                                   "real updates", "log10 max_err (median; band = min..max)", lines))
        written.append(path.name)
    categories = [f"{e}:{c}" for e in ("E1", "E2", "E3") for c in ENV_CONDITIONS[e] if (e, c) in by_key]
    means, intervals = [], []
    for cat in categories:
        e, c = cat.split(":", 1)
        vals = [run.curve[-1]["signed_err"] for run in by_key[(e, c)]]
        means.append(statistics.fmean(vals))
        intervals.append((min(vals), max(vals)))
    path = out_dir / "signed_err_at_T.svg"
    write_svg(path, bar_chart("Signed error mean(Q - Q*) at T (bars: mean over seeds; whiskers: min..max)",
                              "signed error", categories, [BarGroup("signed_err", means, intervals)], width=1400))
    written.append(path.name)
    return written


def _summary_md(out_dir: Path, prereg: Mapping[str, object], ra: Sequence[Mapping[str, object]],
                finals: Sequence[Mapping[str, Any]], settings: Mapping[str, object], plots: Sequence[str]) -> None:
    lines = ["# ALG-002 reference-environment validation of Q-Learning", "", BANNER, "",
             f"Settings: {json.dumps(settings, sort_keys=True)}", "", "## Pre-registered environments (from config.json)", "",
             "| env | decision pairs | min gap g | max target sd | B | 2B < g |", "|---|---|---|---|---|---|"]
    for name, rec in prereg.items():
        assert isinstance(rec, dict)
        g, b = rec["min_gap"], rec["bound_B"]
        lines.append(f"| {name} | {rec['n_decision_pairs']} | {g:.4f} | {rec['max_target_sd']:.4f} | {b:.4f} | {2 * b < g} |")
    lines += ["", "## Acceptance rules (fixed before the runs)", "", "| rule | env | condition | passed | required | result | detail |",
              "|---|---|---|---|---|---|---|"]
    for row in ra:
        lines.append(f"| {row['rule']} | {row['env']} | {row['condition']} | {row['passed_seeds']} | {row['required']} | "
                     f"{'PASS' if row['pass'] else 'FAIL'} | {row['detail']} |")
    lines += ["", "## Final metrics at T (median over seeds [min, max])", "",
              "| env | condition | max_err | mean_err | signed_err | agreement | agreement_set | value_loss | coverage_10 | conv_step (median) | policy_conv_step (median) |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    groups: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for row in finals:
        groups.setdefault((str(row["env"]), str(row["condition"])), []).append(row)

    def cell(rows: Sequence[Mapping[str, Any]], key: str) -> str:
        vals = [float(r[key]) for r in rows]
        return f"{_median(vals):.3e} [{min(vals):.3e}, {max(vals):.3e}]"

    def steps(rows: Sequence[Mapping[str, Any]], key: str) -> str:
        vals = [r[key] for r in rows]
        done = [float(v) for v in vals if v is not None]
        censored = len(vals) - len(done)
        return (f"{_median(done):.0f}" if done else "-") + (f" ({censored} censored)" if censored else "")

    for (env, cond), rows in groups.items():
        lines.append(f"| {env} | {cond} | {cell(rows, 'max_err')} | {cell(rows, 'mean_err')} | {cell(rows, 'signed_err')} | "
                     f"{cell(rows, 'agreement')} | {cell(rows, 'agreement_set')} | {cell(rows, 'value_loss')} | "
                     f"{cell(rows, 'coverage_10')} | {steps(rows, 'conv_step')} | {steps(rows, 'policy_conv_step')} |")
    lines += ["", "Plots: " + ", ".join(plots), "",
              "Convergence caveat: constant alpha violates Robbins-Monro, so on stochastic environments Q fluctuates in a "
              "neighbourhood of Q*; the project's epsilon schedule is not GLIE (sum of epsilon is finite). See IMPLEMENTATION.md "
              "(ALG-002) for the assumption analysis.", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run(out_dir: Path, master_seed: int, quick: bool, workers: int, svg: bool, prereg_only: bool = False) -> int:
    """Write config.json first, then run every job, then write the outputs. Returns 0 if every RA row passed."""
    out_dir.mkdir(parents=True, exist_ok=True)
    steps, every, seeds = (QUICK_STEPS, QUICK_EVERY, QUICK_SEEDS) if quick else (STEPS, EVERY, SEEDS)
    prereg = prereg_record()
    settings = {"master_seed": master_seed, "steps": steps, "every": every, "seeds": seeds, "alpha": ALPHA, "gamma": GAMMA,
                "quick": quick, "tag": TAG, "conditions": {e: list(c) for e, c in ENV_CONDITIONS.items()},
                "q0_levels": Q0_LEVELS, "e3_redesign": {"high": E3_HIGH, "low": E3_LOW,
                                                        "terminal": E3_LOW + GAMMA * E3_HIGH / (1.0 - GAMMA)}}
    config = {"banner": BANNER, "settings": settings, "environments": prereg,
              "acceptance_rules": {"RA-1": "E1 GEN-0/opt/pess: max_err < 1e-6 and agreement = 1 at T in 10/10 seeds",
                                   "RA-2": "E1 EPS1-0 and EPS0.1-0: agreement = 1 at T in 10/10; EPS1-0 also max_err < 1e-2",
                                   "RA-3": "E3 GEN-0 and EPS0.1-0: agreement = 1 and max_err <= B at T in >= 9/10",
                                   "RA-4": "seed 0 of every production condition: oracle replay bit-equal",
                                   "RA-5": "E1 GEN: max |Q_T(opt) - Q_T(pess)| < 2e-6 per seed"}}
    (out_dir / "config.json").write_text(json.dumps(config, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    if prereg_only:
        return 0
    jobs = make_jobs(master_seed, steps, every, seeds)
    started = time.perf_counter()
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run_job, jobs))
    else:
        results = [run_job(job) for job in jobs]
    wall = time.perf_counter() - started
    bounds = {name: float(rec["bound_B"]) for name, rec in prereg.items() if isinstance(rec, dict)}
    curve_rows = [dict(env=r.job.env, condition=r.job.condition, seed=r.job.seed, **row) for r in results for row in r.curve]
    for row in curve_rows:
        row["step"] = int(row["step"])
    _write_csv(out_dir / "curves.csv", CURVE_COLUMNS, curve_rows)
    finals = final_rows(results, bounds)
    _write_csv(out_dir / "final.csv", FINAL_COLUMNS, finals)
    ra = acceptance_rows(results, bounds, seeds)
    _write_csv(out_dir / "acceptance.csv", ("rule", "env", "condition", "passed_seeds", "required", "pass", "detail"), ra)
    plots = write_plots(out_dir, results) if svg else []
    _summary_md(out_dir, prereg, ra, finals, settings, plots)
    timing = [{"env": r.job.env, "condition": r.job.condition, "seed": r.job.seed, "seconds": round(r.seconds, 3)} for r in results]
    timing.append({"env": "all", "condition": f"wall (workers={workers})", "seed": -1, "seconds": round(wall, 3)})
    _write_csv(out_dir / "timing.csv", ("env", "condition", "seed", "seconds"), timing)
    print(BANNER)
    for row in ra:
        print(f"{row['rule']:5s} {row['env']:4s} {row['condition']:40s} {'PASS' if row['pass'] else 'FAIL'} "
              f"({row['passed_seeds']}/{row['required']}) {row['detail']}")
    print(f"wall time {wall:.1f} s; outputs in {out_dir}")
    return 0 if all(row["pass"] for row in ra) else 1


def pilot(master_seed: int) -> dict[str, float]:
    """Time seed 0 of one condition per behaviour kind at the full budget; returns seconds per run."""
    timings = {}
    for env, cond in (("E1", "GEN-0"), ("E2", "EPS0.1-0"), ("E2", "SCHED-0"), ("E3", "EPS0.1-0"), ("E2", "ORACLE-RM")):
        result = run_job(Job(env, cond, 0, master_seed, STEPS, EVERY, keep_log=True))
        timings[f"{env}:{cond}"] = result.seconds
    return timings


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--no-svg", action="store_true")
    parser.add_argument("--prereg-only", action="store_true", help="write config.json (Q*, gaps, B) and exit")
    parser.add_argument("--pilot", action="store_true", help="time 5 representative runs and print the projection")
    args = parser.parse_args(argv)
    if args.pilot:
        timings = pilot(args.seed)
        per_run = statistics.fmean(timings.values())
        n_jobs = len(make_jobs(args.seed, STEPS, EVERY, SEEDS))
        print(json.dumps(timings, indent=1))
        print(f"projection: {n_jobs} runs x {per_run:.2f} s / {args.workers} workers = {n_jobs * per_run / args.workers / 60:.1f} min")
        return 0
    return run(args.out_dir, args.seed, args.quick, args.workers, not args.no_svg, args.prereg_only)


if __name__ == "__main__":
    raise SystemExit(main())
