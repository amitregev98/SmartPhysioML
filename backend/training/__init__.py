"""Training runner: wires configuration, safety gate, patient, reward and learning agent.

SIMULATION-ONLY. This package is the only place that knows all the other backend
packages at once (D-036). No other backend package imports it. The runner passes the
agent only integers, floats, booleans and boolean masks; it never reads hidden
simulator data.

Modules:

- `runner`: `run_episode`, `run_training`, `make_streams`, the log types and the
  mapping between episode outcomes and reward outcomes.
- `evaluation`: frozen-policy evaluation (DEV-008): policies, `run_policy_episode`,
  the seed key scheme, `evaluate_policy`, `greedy_path`.
- `baselines`: the rule-based adaptation baseline (DEV-008).
"""

from backend.training.baselines import (
    RuleBasedPolicy,
    RuleConfig,
    simulation_example_rule_config,
)
from backend.training.evaluation import (
    EvaluationPolicy,
    FixedPolicy,
    GreedyAgentPolicy,
    evaluate_policy,
    greedy_path,
    run_policy_episode,
    seed_sequence,
    session_generator,
    training_seed,
)
from backend.training.runner import (
    EpisodeLog,
    EpsilonDecayTrigger,
    LearningAgent,
    MaskMode,
    SessionPatient,
    StepRecord,
    TrainingConfig,
    TrainingLog,
    TrainingStreams,
    make_streams,
    mask_table,
    reward_outcome_of,
    run_episode,
    run_training,
    selection_mask,
)

__all__ = [
    "EpisodeLog",
    "EpsilonDecayTrigger",
    "EvaluationPolicy",
    "FixedPolicy",
    "GreedyAgentPolicy",
    "LearningAgent",
    "MaskMode",
    "RuleBasedPolicy",
    "RuleConfig",
    "SessionPatient",
    "StepRecord",
    "TrainingConfig",
    "TrainingLog",
    "TrainingStreams",
    "evaluate_policy",
    "greedy_path",
    "make_streams",
    "mask_table",
    "reward_outcome_of",
    "run_episode",
    "run_policy_episode",
    "run_training",
    "seed_sequence",
    "selection_mask",
    "session_generator",
    "simulation_example_rule_config",
    "training_seed",
]
