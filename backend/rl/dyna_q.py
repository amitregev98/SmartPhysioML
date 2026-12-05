"""Dyna-Q: Q-Learning plus planning with a learned model (DEV-007, D-039 Proposed).

EXPERIMENTAL and SIMULATION-ONLY. The number of planning steps and the model kind are
experimental settings, not clinically approved values and not claimed to be optimal.

Dyna-Q (Sutton and Barto, tabular Dyna-Q; specification section 4.5; Tsiakas et al., 2015)
does three things after EVERY real interaction (s, a, r, s'):

    1. direct RL:     one Q-Learning update from the real transition (inherited `update`)
    2. model update:  remember what happened:   Model(s, a) <- (r, s', ...)
    3. planning:      repeat n times
                          pick a previously observed pair (s, a) at random
                          look up its stored outcome (r, s') in the model
                          apply the SAME Q-Learning update to it

Planning only ever uses pairs that were really experienced, so an unobserved entry of the
Q-table keeps exactly Q0. With n = 0 nothing is planned and the agent behaves exactly like
`QLearningAgent` (same updates, same exploration draws).

Two model kinds (D-039):

- LAST_OBSERVATION (baseline): the model keeps only the latest outcome of each pair. This is
  the "deterministic environment" model of Tsiakas Fig. 2. Under Model A the next state is
  exactly f(s, a), so the error is only in the reward and the terminal flag.
- ALL_OUTCOMES (option): the model keeps every outcome; planning draws one uniformly, which
  is the empirical outcome distribution (no source in references/; a standard extension).

Random streams: exploration uses its own generator (inherited), planning uses a SEPARATE
`planning_rng`. Draw order of one planning update (fixed, so a test can replicate it):

    i = planning_rng.integers(len(observed_pairs))            -> pair (s, a)
    ALL_OUTCOMES only:  j = planning_rng.integers(#outcomes of (s, a))

This module imports only the standard library, NumPy and `backend.rl.q_learning`.
"""

from dataclasses import dataclass
from enum import Enum

import numpy as np

from backend.rl.q_learning import QLearningAgent, QLearningConfig, _is_plain_int


class ModelKind(Enum):
    """How the internal model stores the outcomes of an observed pair."""

    LAST_OBSERVATION = "last_observation"  # baseline: the newest outcome replaces the old one
    ALL_OUTCOMES = "all_outcomes"  # option: every outcome is kept and sampled uniformly


@dataclass(frozen=True)
class DynaQConfig:
    """Dyna-Q settings. Experimental values, not clinical settings."""

    planning_steps: int  # n >= 0 planning updates per real step (100 = spec Fig. 4 / Tsiakas setting)
    model_kind: ModelKind = ModelKind.LAST_OBSERVATION

    def __post_init__(self) -> None:
        if not _is_plain_int(self.planning_steps):
            raise TypeError(f"planning_steps must be an int, got {self.planning_steps!r}")
        if self.planning_steps < 0:
            raise ValueError(f"planning_steps must be >= 0, got {self.planning_steps}")
        if not isinstance(self.model_kind, ModelKind):
            raise TypeError(f"model_kind must be a ModelKind, got {self.model_kind!r}")


@dataclass(frozen=True)
class ModelOutcome:
    """What was observed after one real (s, a): the data a planning update needs."""

    reward: float
    next_state: int
    next_mask: np.ndarray | None  # read-only copy of the mask of s'; None iff terminal
    terminal: bool
    truncated: bool


class DynaQAgent(QLearningAgent):
    """Q-Learning agent that also plans with a model of the transitions it has observed."""

    def __init__(
        self,
        n_states: int,
        n_actions: int,
        config: QLearningConfig,
        dyna: DynaQConfig,
        exploration_rng: np.random.Generator,
        planning_rng: np.random.Generator,
    ) -> None:
        super().__init__(n_states, n_actions, config, exploration_rng)
        if not isinstance(dyna, DynaQConfig):
            raise TypeError(f"dyna must be a DynaQConfig, got {dyna!r}")
        if not isinstance(planning_rng, np.random.Generator):
            raise TypeError(f"planning_rng must be a numpy.random.Generator, got {type(planning_rng).__name__}")
        if planning_rng is exploration_rng:
            raise ValueError("planning_rng must be a different generator than exploration_rng")
        self._dyna = dyna
        self._planning_rng = planning_rng
        # Model: (s, a) -> outcomes (one entry for LAST_OBSERVATION, all of them for ALL_OUTCOMES).
        self._model: dict[tuple[int, int], list[ModelOutcome]] = {}
        # Pairs in first-observation order: the population planning samples from.
        self._observed_pairs: list[tuple[int, int]] = []

    # ----- read-only views --------------------------------------------------------------

    @property
    def dyna_config(self) -> DynaQConfig:
        """The Dyna-Q settings."""
        return self._dyna

    @property
    def observed_pairs(self) -> tuple[tuple[int, int], ...]:
        """Pairs experienced so far, in first-observation order."""
        return tuple(self._observed_pairs)

    def model_outcomes(self, state: int, action: int) -> tuple[ModelOutcome, ...]:
        """Stored outcomes of a pair, oldest first (one entry for LAST_OBSERVATION).

        KeyError if the pair was never observed.
        """
        return tuple(self._model[(state, action)])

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
        """Learn from ONE REAL interaction: direct update, then model update, then planning."""
        # 1. Direct RL. Validates every argument first, so a bad call changes nothing below.
        super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)

        # 2. Model update: Model(s, a) <- (r, s', mask of s', terminal, truncated).
        # The mask is copied and frozen: the caller may reuse its array later. A terminal step
        # has no next decision, so no mask is stored.
        if terminal or next_mask is None:
            stored_mask = None
        else:
            stored_mask = next_mask.copy()
            stored_mask.setflags(write=False)
        outcome = ModelOutcome(float(reward), next_state, stored_mask, terminal, truncated)
        pair = (state, action)
        if pair not in self._model:
            self._observed_pairs.append(pair)
            self._model[pair] = [outcome]
        elif self._dyna.model_kind is ModelKind.LAST_OBSERVATION:
            self._model[pair] = [outcome]  # overwrite: only the latest outcome is remembered
        else:
            self._model[pair].append(outcome)  # keep every outcome

        # 3. Planning: n extra updates from the model.
        self.plan(self._dyna.planning_steps)

    def plan_pair(self, state: int, action: int) -> float:
        """One planning update of an OBSERVED pair. Returns delta = y - Q(s, a).

        With ALL_OUTCOMES one stored outcome is drawn uniformly from `planning_rng`.
        Uses the inherited `update`, so the TD rules are identical to a real step:
        y = r if terminal, else y = r + gamma * max over the allowed actions of s'.
        KeyError if the pair was never observed.
        """
        state = self._check_state("state", state)
        action = self._check_action(action)
        outcomes = self._model.get((state, action))
        if outcomes is None:
            raise KeyError(f"pair ({state}, {action}) was never observed")
        if self._dyna.model_kind is ModelKind.LAST_OBSERVATION:
            outcome = outcomes[0]  # the only stored outcome: no draw
        else:
            # ALL_OUTCOMES: j uniform over the stored outcomes = the empirical distribution
            # (always drawn, also for a single outcome, so the draw order is fixed).
            outcome = outcomes[int(self._planning_rng.integers(len(outcomes)))]
        delta = self.update(
            state,
            action,
            outcome.reward,
            outcome.next_state,
            outcome.next_mask,
            terminal=outcome.terminal,
            truncated=outcome.truncated,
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
            # Uniform over observed pairs (Tsiakas 2015, section 3: previously visited pairs).
            index = int(self._planning_rng.integers(len(self._observed_pairs)))
            state, action = self._observed_pairs[index]
            self.plan_pair(state, action)
