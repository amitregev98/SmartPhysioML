"""Tabular Q-Learning with epsilon-greedy exploration (DEV-006, D-035, D-037, D-038).

EXPERIMENTAL and SIMULATION-ONLY. All numeric defaults are experimental values, not
clinically approved settings and not claimed to be optimal.

The agent is a pure algorithm. It sees only integers, a float and boolean arrays:

- a state index `s` in 0..n_states-1 and an action index `a` in 0..n_actions-1;
- a boolean MASK per state: True = the action may be selected and bootstrapped over.
  The caller (the training runner) builds the mask. The agent does not know what the
  actions mean, how the safety layer works, or what a patient is. This module imports
  only the standard library and NumPy (enforced by a test).

Algorithm (Sutton and Barto, tabular Q-Learning; specification EQ1):

    Q(s, a) <- Q(s, a) + alpha * [ y - Q(s, a) ]               (update)

    y = r                          if the step is TERMINAL      (no next state value)
    y = r + gamma * max_{a' in M(s')} Q(s', a')   otherwise     (CONTINUE or TRUNCATED)

where M(s') is the mask of the next state: the max is taken over allowed actions only,
so an invalid or forbidden action never influences a target.

Terminal versus truncated (open question Q-16, D-030): a terminal step ends the
episode because of the dynamics (the session was completed or the patient quit), so
the future value is 0. A truncated step ends the episode because an outside rule
stopped it; the next state still has a meaningful value, so the target bootstraps.

Epsilon-greedy selection with a FIXED draw order (so that DEV-007 can reproduce it):

    1. u = rng.random()                         always drawn
    2. if u < epsilon: pick uniformly among allowed actions   (one more draw)
    3. else: pick among the allowed maximisers of Q(s, .)     (one more draw only on ties)

Epsilon schedule: epsilon_k = max(eps_min, eps0 * d^k), k = number of decays so far.
"""

import math
from dataclasses import dataclass

import numpy as np


def _is_plain_int(value: object) -> bool:
    """True for an int that is not a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def _real(name: str, value: object) -> float:
    """Return a finite real number (int or float, not bool) as a float.

    TypeError for a non-number or a bool; ValueError for NaN or infinity.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {value!r}")
    try:
        number = float(value)
    except OverflowError:  # an int beyond float range
        raise ValueError(f"{name} must be finite, got a huge integer") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return number


@dataclass(frozen=True)
class EpsilonSchedule:
    """Exploration rate epsilon_k = max(minimum, initial * decay_factor ** k).

    `decay_factor` = 1.0 gives a constant epsilon. The value is computed from the number
    of decays k (not by repeated multiplication), so it has no accumulated rounding drift.
    """

    initial: float  # eps0 in [0, 1]
    decay_factor: float = 1.0  # d in (0, 1]
    minimum: float = 0.0  # eps_min in [0, eps0]

    def __post_init__(self) -> None:
        initial = _real("initial", self.initial)
        decay = _real("decay_factor", self.decay_factor)
        minimum = _real("minimum", self.minimum)
        if not 0.0 <= initial <= 1.0:
            raise ValueError(f"initial epsilon must be in [0, 1], got {initial}")
        if not 0.0 < decay <= 1.0:
            raise ValueError(f"decay_factor must be in (0, 1], got {decay}")
        if not 0.0 <= minimum <= initial:
            raise ValueError(f"minimum epsilon must be in [0, initial], got {minimum}")
        object.__setattr__(self, "initial", initial)
        object.__setattr__(self, "decay_factor", decay)
        object.__setattr__(self, "minimum", minimum)

    def value(self, decay_count: int) -> float:
        """Epsilon after `decay_count` decays: max(eps_min, eps0 * d^k)."""
        if not _is_plain_int(decay_count):
            raise TypeError(f"decay_count must be an int, got {decay_count!r}")
        if decay_count < 0:
            raise ValueError(f"decay_count must be >= 0, got {decay_count}")
        return max(self.minimum, self.initial * self.decay_factor**decay_count)


@dataclass(frozen=True)
class QLearningConfig:
    """Hyper-parameters of the agent. Experimental values, see `spec_example_config`."""

    learning_rate: float  # alpha in (0, 1]
    discount: float  # gamma in [0, 1]
    epsilon: EpsilonSchedule
    initial_q: float = 0.0  # Q0, the starting value of every table entry (finite)

    def __post_init__(self) -> None:
        alpha = _real("learning_rate", self.learning_rate)
        gamma = _real("discount", self.discount)
        initial_q = _real("initial_q", self.initial_q)
        if not 0.0 < alpha <= 1.0:
            raise ValueError(f"learning_rate must be in (0, 1], got {alpha}")
        if not 0.0 <= gamma <= 1.0:
            raise ValueError(f"discount must be in [0, 1], got {gamma}")
        if not isinstance(self.epsilon, EpsilonSchedule):
            raise TypeError(f"epsilon must be an EpsilonSchedule, got {self.epsilon!r}")
        object.__setattr__(self, "learning_rate", alpha)
        object.__setattr__(self, "discount", gamma)
        object.__setattr__(self, "initial_q", initial_q)


def spec_example_config() -> QLearningConfig:
    """Example configuration with the values named in the specification.

    - alpha = 0.1 (EQ15) and gamma = 0.9 (EQ17): [REQ] values from the specification.
    - epsilon: eps0 = 0.9 decreased by 0.01 % after each successful session
      (Tsiakas et al., 2015, section 6), read as the factor d = 0.9999 [EVID, interpreted];
      the subtractive reading (eps - 0.0001) is the alternative.
    - Q0 = 0.

    These are EXPERIMENTAL values, not approved as optimal and not clinical settings.
    """
    return QLearningConfig(
        learning_rate=0.1,
        discount=0.9,
        epsilon=EpsilonSchedule(initial=0.9, decay_factor=0.9999, minimum=0.0),
        initial_q=0.0,
    )


class QLearningAgent:
    """Tabular Q-Learning agent over integer states and actions with boolean masks."""

    def __init__(
        self,
        n_states: int,
        n_actions: int,
        config: QLearningConfig,
        exploration_rng: np.random.Generator,
    ) -> None:
        for name, value in (("n_states", n_states), ("n_actions", n_actions)):
            if not _is_plain_int(value):
                raise TypeError(f"{name} must be an int, got {value!r}")
            if value < 1:
                raise ValueError(f"{name} must be >= 1, got {value}")
        if not isinstance(config, QLearningConfig):
            raise TypeError(f"config must be a QLearningConfig, got {config!r}")
        if not isinstance(exploration_rng, np.random.Generator):
            raise TypeError(f"exploration_rng must be a numpy.random.Generator, got {type(exploration_rng).__name__}")
        self._n_states = n_states
        self._n_actions = n_actions
        self._config = config
        self._rng = exploration_rng
        # Q(s, a) = Q0 for every pair; entries that are never updated keep exactly Q0.
        self._q = np.full((n_states, n_actions), config.initial_q, dtype=np.float64)
        self._update_counts = np.zeros((n_states, n_actions), dtype=np.int64)
        self._decay_count = 0
        self._real_steps = 0
        # Planning (Dyna-Q, DEV-007) updates are counted separately from real ones.
        self._planning_updates = 0

    # ----- read-only views --------------------------------------------------------------

    @property
    def n_states(self) -> int:
        """Number of states (rows of the Q-table)."""
        return self._n_states

    @property
    def n_actions(self) -> int:
        """Number of actions (columns of the Q-table)."""
        return self._n_actions

    @property
    def config(self) -> QLearningConfig:
        """The hyper-parameters."""
        return self._config

    @property
    def q_table(self) -> np.ndarray:
        """A COPY of the Q-table, shape (n_states, n_actions). Changing it does not change the agent."""
        return self._q.copy()

    @property
    def update_counts(self) -> np.ndarray:
        """A copy of the number of real updates per (state, action)."""
        return self._update_counts.copy()

    def load_q_table(self, values: np.ndarray) -> None:
        """Replace the Q-table with a copy of `values` (D-053: e.g. the mean of several trained
        tables). The shape must match and every value must be finite. Update counts are kept."""
        table = np.asarray(values, dtype=np.float64)
        if table.shape != self._q.shape:
            raise ValueError(f"Q-table must have shape {self._q.shape}, got {table.shape}")
        if not np.isfinite(table).all():
            raise ValueError("Q-table values must be finite")
        self._q[...] = table

    @property
    def epsilon(self) -> float:
        """Current exploration rate, epsilon_k with k = decay_count."""
        return self._config.epsilon.value(self._decay_count)

    @property
    def decay_count(self) -> int:
        """How many times `decay_epsilon` was called."""
        return self._decay_count

    @property
    def real_steps(self) -> int:
        """Number of real interactions learned from (calls of `learn`)."""
        return self._real_steps

    @property
    def planning_updates(self) -> int:
        """Number of planning updates. Always 0 for plain Q-Learning (Dyna-Q overrides it)."""
        return self._planning_updates

    # ----- validation helpers -----------------------------------------------------------

    def _check_state(self, name: str, index: object) -> int:
        if not _is_plain_int(index):
            raise TypeError(f"{name} must be an int, got {index!r}")
        if not 0 <= index < self._n_states:  # type: ignore[operator]
            raise IndexError(f"{name} {index} is outside 0..{self._n_states - 1}")
        return index  # type: ignore[return-value]

    def _check_action(self, index: object) -> int:
        if not _is_plain_int(index):
            raise TypeError(f"action must be an int, got {index!r}")
        if not 0 <= index < self._n_actions:  # type: ignore[operator]
            raise IndexError(f"action {index} is outside 0..{self._n_actions - 1}")
        return index  # type: ignore[return-value]

    def _check_mask(self, mask: object) -> np.ndarray:
        if not isinstance(mask, np.ndarray) or mask.dtype != np.bool_:
            raise TypeError("mask must be a numpy array of dtype bool")
        if mask.shape != (self._n_actions,):
            raise ValueError(f"mask must have shape ({self._n_actions},), got {mask.shape}")
        if not mask.any():
            raise ValueError("empty action mask: at least one action must be allowed")
        return mask

    # ----- action selection -------------------------------------------------------------

    def select_action(self, state: int, mask: np.ndarray) -> int:
        """Choose an action with epsilon-greedy exploration among the allowed actions.

        Draw order (fixed): u = rng.random(); if u < epsilon a uniform draw over the
        allowed actions; otherwise the greedy action, with a uniform draw only if several
        allowed actions tie for the maximum. Q is never changed here.
        """
        state = self._check_state("state", state)
        mask = self._check_mask(mask)

        u = self._rng.random()  # always drawn, even when epsilon is 0 or 1
        if u < self.epsilon:
            # Explore: uniform over the allowed actions (the greedy one included).
            allowed = np.flatnonzero(mask)
            return int(allowed[self._rng.integers(len(allowed))])

        # Exploit: argmax over allowed actions. best_value = max_{a in mask} Q(s, a).
        row = self._q[state]
        best_value = row[mask].max()
        best = np.flatnonzero(mask & (row == best_value))
        if len(best) == 1:
            return int(best[0])
        # Random tie-break among the maximisers: avoids a systematic bias toward index 0
        # while the table is still all equal.
        return int(best[self._rng.integers(len(best))])

    def greedy_action(self, state: int, mask: np.ndarray) -> int:
        """Deterministic greedy action for reporting: the lowest allowed index that maximises Q."""
        state = self._check_state("state", state)
        mask = self._check_mask(mask)
        row = self._q[state]
        return int(np.flatnonzero(mask & (row == row[mask].max()))[0])

    def greedy_policy(self, masks: np.ndarray) -> np.ndarray:
        """Greedy action of every state. `masks` has shape (n_states, n_actions), bool."""
        if not isinstance(masks, np.ndarray) or masks.dtype != np.bool_:
            raise TypeError("masks must be a numpy array of dtype bool")
        if masks.shape != (self._n_states, self._n_actions):
            raise ValueError(f"masks must have shape {(self._n_states, self._n_actions)}, got {masks.shape}")
        if not masks.any(axis=1).all():
            raise ValueError("empty action mask: every state needs at least one allowed action")
        # Forbidden entries become -inf so they can never win; argmax returns the first
        # (lowest) index among equal maxima.
        return np.where(masks, self._q, -np.inf).argmax(axis=1).astype(np.int64)

    # ----- learning ---------------------------------------------------------------------

    def td_target(
        self,
        reward: float,
        next_state: int,
        next_mask: np.ndarray | None,
        *,
        terminal: bool,
        truncated: bool,
    ) -> float:
        """The TD target y of one transition. Reads Q, changes nothing.

            y = r                                         if terminal
            y = r + gamma * max_{a' in M(s')} Q(s', a')   otherwise (continue or truncated)

        `next_mask` is required unless the step is terminal (then it is ignored).
        """
        if isinstance(reward, bool) or not isinstance(reward, (int, float)):
            raise TypeError(f"reward must be a real number, got {reward!r}")
        reward = _real("reward", reward)
        for name, flag in (("terminal", terminal), ("truncated", truncated)):
            if not isinstance(flag, bool):
                raise TypeError(f"{name} must be a bool, got {flag!r}")
        if terminal and truncated:
            raise ValueError("terminal and truncated are mutually exclusive")
        next_state = self._check_state("next_state", next_state)

        if terminal:
            return reward  # y = r: nothing follows a terminal step
        if next_mask is None:
            raise ValueError("next_mask is required unless the step is terminal")
        next_mask = self._check_mask(next_mask)
        # Masked max: V(s') = max over the allowed actions of s' only.
        next_value = float(self._q[next_state][next_mask].max())
        # y = r + gamma * V(s')
        return reward + self._config.discount * next_value

    def update(
        self,
        state: int,
        action: int,
        reward: float,
        next_state: int,
        next_mask: np.ndarray | None,
        *,
        terminal: bool,
        truncated: bool,
    ) -> float:
        """One TD update of the single entry (state, action). Returns delta = y - Q(s, a).

        Does NOT touch any counter, so Dyna-Q planning can reuse it.
        """
        state = self._check_state("state", state)
        action = self._check_action(action)
        target = self.td_target(reward, next_state, next_mask, terminal=terminal, truncated=truncated)

        old_value = float(self._q[state, action])
        delta = target - old_value  # TD error: delta = y - Q(s, a)
        # Q(s, a) <- Q(s, a) + alpha * (y - Q(s, a))
        new_value = old_value + self._config.learning_rate * (target - old_value)
        if not math.isfinite(new_value):
            raise FloatingPointError(f"Q update produced a non-finite value: {new_value!r}")
        self._q[state, action] = new_value
        return delta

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
        """Learn from ONE REAL interaction: a TD update plus the bookkeeping counters."""
        self.update(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)
        self._update_counts[state, action] += 1
        self._real_steps += 1

    def decay_epsilon(self) -> None:
        """Advance the epsilon schedule by one decay step (k <- k + 1)."""
        self._decay_count += 1
