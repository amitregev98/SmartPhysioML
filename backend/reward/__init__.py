"""Experimental reward function (EQ9 components), SIMULATION-ONLY (DEV-005, D-034 Proposed).

Placed outside `backend.rl` on purpose: the specification puts reward computation in the
Performance Evaluation Module (Fig. 2), and the learning engine should only see a scalar
reward (docs/EXERCISE_GEOMETRY.md section 7). This package imports nothing from
`backend`. All weights and thresholds are placeholders: not clinical, not approved.

`strategies.py` (DEV-009, D-064 Proposed) adds four experimental, non-default reward
strategies next to the default; the default path does not use them.
"""

from backend.reward.set_reward import (
    ChallengeShapingConfig,
    InvalidObservationError,
    ObservedSetPerformance,
    RewardBreakdown,
    RewardConfig,
    RewardOutcome,
    TimeScoreConfig,
    challenge_score,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
    time_score,
)
from backend.reward.strategies import (
    STRATEGY_NAMES,
    DefaultStrategyReward,
    DifficultyWeightedReward,
    GatedImprovementReward,
    ImprovementReference,
    PotentialShapingReward,
    RewardContext,
    RewardStrategy,
    SafeProgressionReward,
    StrategyBreakdown,
    make_strategy,
)

__all__ = [
    "STRATEGY_NAMES",
    "ChallengeShapingConfig",
    "DefaultStrategyReward",
    "DifficultyWeightedReward",
    "GatedImprovementReward",
    "ImprovementReference",
    "InvalidObservationError",
    "ObservedSetPerformance",
    "PotentialShapingReward",
    "RewardBreakdown",
    "RewardConfig",
    "RewardContext",
    "RewardOutcome",
    "RewardStrategy",
    "SafeProgressionReward",
    "StrategyBreakdown",
    "TimeScoreConfig",
    "make_strategy",
    "challenge_score",
    "reward_for_step",
    "simulation_example_challenge_config",
    "simulation_example_reward_config",
    "time_score",
]
