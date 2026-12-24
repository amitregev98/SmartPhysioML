"""Experimental Dyna-Q with an EMPIRICAL (count-based) transition model (ALG-003, D-083 Proposed).

OPT-IN and SIMULATION-ONLY. Nothing in `backend/` imports this module; the deployed agent (Python
pre-training and the web app) keeps the last-observation model of `backend.rl.dyna_q` (D-039).

Model. For every observed pair (s, a) the agent keeps an insertion-ordered table

    outcome key -> count N(s, a, key)        key = (r, s', terminal, truncated, mask bits of s')

with r the exact float reward and the mask bits a tuple of bools (None for a terminal outcome); one
read-only copy of the mask is stored per key. The mask is part of the key (ALG-003 Cycle 1 change,
reported as a deviation from PLAN §4.3.1): within one gate the mask is a function of s' (D-072), but
an agent trained with the unguarded pre-training gate and then used online with the guarded gate sees
the same (r, s') with a different mask (F-8). ALL_OUTCOMES also stores the mask per outcome, so the
identity below is unaffected. Planning draws an outcome with probability

    P(key | s, a) = N(s, a, key) / N(s, a)

which is the empirical distribution of the observed outcomes (Sutton and Barto's "sample model";
no source in references/, a standard extension, D-083).

Mean-reward variant (`mean_reward=True`, DR-2: reference MDPs only): the key omits r,
key = (s', terminal, truncated, mask bits), and the key's reward is the running mean of the rewards observed with it.

Draw order of one planning update (fixed, so tests can replicate it):

    i = planning_rng.integers(m)            m = number of observed pairs (first-observation order)
    j = planning_rng.integers(N(s, a))      the key whose cumulative-count interval contains j
                                            (keys in first-observation order)

With every outcome distinct this is bit-identical to `DynaQAgent` with `ModelKind.ALL_OUTCOMES`
under the same streams (ALL_OUTCOMES draws j uniformly over the stored list). Memory is the number
of DISTINCT keys, not the number of real steps. The simulator's rewards are continuous, so on the
simulator almost every outcome is distinct and this learner behaves like ALL_OUTCOMES.

This module imports only the standard library, NumPy and `backend.rl.q_learning`.
"""

from dataclasses import dataclass

import numpy as np

from backend.rl.q_learning import QLearningAgent, QLearningConfig, _is_plain_int

MaskBits = tuple[bool, ...] | None
OutcomeKey = tuple[float, int, bool, bool, MaskBits] | tuple[int, bool, bool, MaskBits]


@dataclass
class _KeyStats:
    """Count, reward (exact or running mean) and the frozen mask of s' (None iff terminal) of one key."""

    count: int
    reward: float
    next_state: int
    next_mask: np.ndarray | None
    # Named is_* so the F-10 scan (tests/test_mdp_episode_semantics.py) does not mistake them for StepRecord flags.
    is_terminal: bool
    is_truncated: bool


class EmpiricalDynaQAgent(QLearningAgent):
    """Q-Learning agent that plans with the empirical outcome distribution of each observed pair."""

    def __init__(
        self,
        n_states: int,
        n_actions: int,
        config: QLearningConfig,
        planning_steps: int,
        exploration_rng: np.random.Generator,
        planning_rng: np.random.Generator,
        *,
        mean_reward: bool = False,
    ) -> None:
        super().__init__(n_states, n_actions, config, exploration_rng)
        if not _is_plain_int(planning_steps):
            raise TypeError(f"planning_steps must be an int, got {planning_steps!r}")
        if planning_steps < 0:
            raise ValueError(f"planning_steps must be >= 0, got {planning_steps}")
        if not isinstance(planning_rng, np.random.Generator):
            raise TypeError(f"planning_rng must be a numpy.random.Generator, got {type(planning_rng).__name__}")
        if planning_rng is exploration_rng:
            raise ValueError("planning_rng must be a different generator than exploration_rng")
        if not isinstance(mean_reward, bool):
            raise TypeError(f"mean_reward must be a bool, got {mean_reward!r}")
        self._planning_steps = planning_steps
        self._planning_rng = planning_rng
        self._mean_reward = mean_reward
        self._model: dict[tuple[int, int], dict[OutcomeKey, _KeyStats]] = {}
        self._totals: dict[tuple[int, int], int] = {}
        self._observed_pairs: list[tuple[int, int]] = []

    # ----- read-only views --------------------------------------------------------------

    @property
    def planning_steps(self) -> int:
        """n, the planning updates per real step."""
        return self._planning_steps

    @property
    def mean_reward(self) -> bool:
        """True for the mean-reward variant (key without r)."""
        return self._mean_reward

    @property
    def observed_pairs(self) -> tuple[tuple[int, int], ...]:
        """Pairs experienced so far, in first-observation order."""
        return tuple(self._observed_pairs)

    def model_counts(self, state: int, action: int) -> tuple[tuple[OutcomeKey, int], ...]:
        """(key, count) of a pair in first-observation order. KeyError if never observed."""
        return tuple((key, stats.count) for key, stats in self._model[(state, action)].items())

    def model_entry(self, state: int, action: int, key: OutcomeKey) -> tuple[float, int, np.ndarray | None, bool, bool]:
        """(reward, s', mask of s', terminal, truncated) stored for one key."""
        stats = self._model[(state, action)][key]
        return stats.reward, stats.next_state, stats.next_mask, stats.is_terminal, stats.is_truncated

    def distinct_outcomes(self) -> int:
        """Number of stored keys over all pairs (the memory of the model)."""
        return sum(len(keys) for keys in self._model.values())

    # ----- learning ---------------------------------------------------------------------

    def learn(
        self,
        state: int,
        action: int,
        reward: float,
        next_state: int,
        next_mask: np.ndarray | None,
        *,
        terminal: bool,
        truncated: bool,
    ) -> None:
        """Learn from ONE REAL interaction: direct update, then count update, then planning."""
        super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)
        if terminal or next_mask is None:
            stored_mask = None
        else:
            stored_mask = next_mask.copy()
            stored_mask.setflags(write=False)
        reward = float(reward)
        bits: MaskBits = None if stored_mask is None else tuple(bool(x) for x in stored_mask)
        key: OutcomeKey = (
            (next_state, terminal, truncated, bits) if self._mean_reward else (reward, next_state, terminal, truncated, bits)
        )
        pair = (state, action)
        if pair not in self._model:
            self._observed_pairs.append(pair)
            self._model[pair] = {}
            self._totals[pair] = 0
        keys = self._model[pair]
        stats = keys.get(key)
        if stats is None:
            keys[key] = _KeyStats(1, reward, next_state, stored_mask, terminal, truncated)
        else:
            stats.count += 1
            if self._mean_reward:
                stats.reward += (reward - stats.reward) / stats.count  # running mean of r for this key
        self._totals[pair] += 1
        self.plan(self._planning_steps)

    def plan_pair(self, state: int, action: int) -> float:
        """One planning update of an OBSERVED pair with an outcome drawn from N(s, a, .) / N(s, a).

        Returns delta = y - Q(s, a). KeyError if the pair was never observed.
        """
        state = self._check_state("state", state)
        action = self._check_action(action)
        keys = self._model.get((state, action))
        if keys is None:
            raise KeyError(f"pair ({state}, {action}) was never observed")
        j = int(self._planning_rng.integers(self._totals[(state, action)]))  # always drawn: fixed draw order
        chosen: _KeyStats | None = None
        for stats in keys.values():  # cumulative-count interval in first-observation order
            if j < stats.count:
                chosen = stats
                break
            j -= stats.count
        if chosen is None:  # unreachable: j < N(s, a) = sum of the counts
            raise RuntimeError("empirical model draw out of range")
        delta = self.update(
            state,
            action,
            chosen.reward,
            chosen.next_state,
            chosen.next_mask,
            terminal=chosen.is_terminal,
            truncated=chosen.is_truncated,
        )
        self._planning_updates += 1
        return delta

    def plan(self, steps: int) -> None:
        """Run `steps` planning updates on pairs sampled uniformly from the observed pairs."""
        if not _is_plain_int(steps):
            raise TypeError(f"steps must be an int, got {steps!r}")
        if steps < 0:
            raise ValueError(f"steps must be >= 0, got {steps}")
        if steps > 0 and not self._observed_pairs:
            raise RuntimeError("cannot plan: the model is empty (no real step has been learned)")
        for _ in range(steps):
            index = int(self._planning_rng.integers(len(self._observed_pairs)))
            state, action = self._observed_pairs[index]
            self.plan_pair(state, action)
