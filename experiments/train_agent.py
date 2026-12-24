"""Command-line training demo: tabular agent against a synthetic patient (SIMULATION-ONLY).

Run from the repository root:

    .venv\\Scripts\\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026

One episode is one session of N sets. The agent adapts the difficulty after each set,
the independent safety gate has the final say, and the experimental reward scores each
step. Output goes to stdout only; nothing is written to disk.

This is a smoke demonstration of the training loop, NOT an evaluation: one seed, one
patient, a few hundred sessions. Every number is a simulation assumption, not a clinical
value, and this is not a medical device.

Dyna-Q (DEV-007) is selected with `--agent dyna-q`; `--planning-steps` and `--model` set its
experimental options:

    .venv\\Scripts\\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 100 --model last --profile intermediate --episodes 300 --seed 2026

Adding an agent: write a builder with the signature of `build_q_learning` and register it
in `AGENT_BUILDERS`; nothing else changes.
"""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial

import numpy as np

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.core.transitions import apply_action
from backend.reward import (
    STRATEGY_NAMES,
    RewardConfig,
    RewardOutcome,
    RewardStrategy,
    make_strategy,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import (
    MaskMode,
    TrainingConfig,
    TrainingLog,
    TrainingStreams,
    make_streams,
    mask_table,
    run_training,
)
from experiments.console import use_utf8_output

# [SIM] values. Fixed before any run and not tuned afterwards.
DEFAULT_EPISODES = 300
DEFAULT_SEED = 2026
DEFAULT_SETS_PER_SESSION = 5  # N, sets per session [SIM]
INITIAL_LEVELS = (2, 1, 1)  # same start state every session (Tsiakas 2015) [SIM value]
DEFAULT_PLANNING_STEPS = 100  # n: spec Fig. 4 / Tsiakas 2015 setting, EXPERIMENTAL, not an optimum
BLOCK_SIZE = 50  # episodes per progress line
STATES_SHOWN = 8  # most visited states in the policy table
# The SIM example safety range of the demo in experiments/demo_simulation.py (not a clinical limit).
LEVEL_RANGE_LOWEST = (0, 1, 0)
LEVEL_RANGE_HIGHEST = (3, 2, 2)

AgentBuilder = Callable[[int, int, TrainingStreams], QLearningAgent]


def build_q_learning(n_states: int, n_actions: int, streams: TrainingStreams) -> QLearningAgent:
    """Tabular Q-Learning with the specification values (see `spec_example_config`)."""
    return QLearningAgent(n_states, n_actions, spec_example_config(), streams.exploration)


def build_dyna_q(
    n_states: int,
    n_actions: int,
    streams: TrainingStreams,
    *,
    planning_steps: int = DEFAULT_PLANNING_STEPS,
    model_kind: ModelKind = ModelKind.LAST_OBSERVATION,
) -> DynaQAgent:
    """Dyna-Q: the same Q-Learning values plus planning from the separate planning stream."""
    dyna = DynaQConfig(planning_steps=planning_steps, model_kind=model_kind)
    return DynaQAgent(n_states, n_actions, spec_example_config(), dyna, streams.exploration, streams.planning)


# Registry of selectable agents (the Dyna-Q options are bound in `main`).
AGENT_BUILDERS: dict[str, AgentBuilder] = {"q-learning": build_q_learning, "dyna-q": build_dyna_q}

# Description of each selection-mask mode for the configuration printout.
MASK_DESCRIPTIONS = {
    MaskMode.PERMITTED: "safety-permitted mask",
    MaskMode.VALID: "valid-action mask (the gate may override a proposal)",
}


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return value


def _sets_per_session(text: str) -> int:
    value = int(text)
    if value < 2:
        raise argparse.ArgumentTypeError("must be >= 2")
    return value


def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return value


def build_gate(name: str, difficulty: DifficultyConfig) -> SafetyGate:
    """The safety gate: level bounds only, or the SIM example level-range constraint."""
    if name == "none":
        return SafetyGate(difficulty)
    constraint = LevelRangeConstraint(DifficultyState(*LEVEL_RANGE_LOWEST), DifficultyState(*LEVEL_RANGE_HIGHEST))
    return SafetyGate(difficulty, [constraint])


def build_reward(name: str) -> RewardConfig:
    """The default reward, or the same reward plus the EXPERIMENTAL optimal-challenge term."""
    reward = simulation_example_reward_config()
    if name == "challenge":
        reward = replace(reward, challenge=simulation_example_challenge_config())
    return reward


def build_strategy(name: str, reward: RewardConfig) -> RewardStrategy | None:
    """The experimental reward strategy (DEV-009, D-064), or None for the default reward.

    The discount of potential shaping is the learner's own gamma (`spec_example_config`).
    """
    discount = spec_example_config().discount if name == "potential_shaping" else None
    return make_strategy(name, reward, discount=discount)


def print_strategy(strategy: RewardStrategy) -> None:
    """One configuration line for a non-default strategy; nothing is printed for the default."""
    parameters = ", ".join(f"{key} = {value}" for key, value in vars(strategy).items() if key != "base")
    print(f"  reward strategy: {strategy.name} ({parameters}) [SIM, EXPERIMENTAL, TBD - requires validation]")


def print_configuration(args: argparse.Namespace, agent: QLearningAgent, config: TrainingConfig, space: StateSpace) -> None:
    """Configuration with the evidence label of every value."""
    q_config = agent.config
    eps = q_config.epsilon
    print("Configuration")
    print(f"  agent: {args.agent}   patient profile: {args.profile} [SIM]   seed: {args.seed}")
    print(f"  |S| = {space.size} states, |A| = {NUMBER_OF_ACTIONS} actions, episodes = {config.episodes} [SIM]")
    print(f"  sets per session N = {config.sets_per_session} [SIM]   initial state = {config.initial_state.as_tuple()} [SIM]")
    print(f"  alpha = {q_config.learning_rate} [REQ, EQ15]   gamma = {q_config.discount} [REQ, EQ17]   Q0 = {q_config.initial_q} [SIM]")
    print(
        f"  epsilon: eps0 = {eps.initial}, decay factor = {eps.decay_factor} per successful session, "
        f"minimum = {eps.minimum} [EVID, interpreted from Tsiakas 2015 section 6]"
    )
    print(f"  reward: {args.reward} [SIM]   safety: {args.safety} [SIM]   mask mode: {config.mask_mode.value} [SIM]")
    if config.reward_strategy is not None:
        print_strategy(config.reward_strategy)
    print(
        f"  update: executed action, {MASK_DESCRIPTIONS[config.mask_mode]}; "
        "terminal = completed or quit, truncated = safety stop"
    )
    if isinstance(agent, DynaQAgent):
        dyna = agent.dyna_config
        label = (
            "EXPERIMENTAL; spec Fig. 4 / Tsiakas 2015 setting, not an optimum"
            if dyna.planning_steps == DEFAULT_PLANNING_STEPS
            else "EXPERIMENTAL"
        )
        print(
            f"  Dyna-Q: planning steps n = {dyna.planning_steps} per real step "
            f"[{label}]   model: {dyna.model_kind.value} [PROP]"
        )
    print()


def print_blocks(log: TrainingLog) -> None:
    """Progress per block of BLOCK_SIZE episodes."""
    print(f"Training progress (blocks of {BLOCK_SIZE} episodes)")
    print("  episodes     mean_reward  completed  patient_quits  first_set_quits  overrides")
    for start in range(0, len(log.episodes), BLOCK_SIZE):
        block = log.episodes[start : start + BLOCK_SIZE]
        steps = [step for episode in block for step in episode.steps]
        mean_reward = sum(episode.total_reward for episode in block) / len(block)
        completed = sum(episode.outcome is RewardOutcome.SESSION_COMPLETED for episode in block)
        quits = sum(episode.outcome is RewardOutcome.PATIENT_QUIT for episode in block)
        first_quits = sum(episode.first_set_quit for episode in block)
        overrides = sum(step.overridden for step in steps)
        label = f"{start + 1}-{start + len(block)}"
        print(f"  {label:<12}{mean_reward:12.3f}{completed:11d}{quits:15d}{first_quits:17d}{overrides:11d}")
    print()


def print_counters(log: TrainingLog, agent: QLearningAgent) -> None:
    """Interaction counters and the exploration rate reached."""
    print("Counters")
    print(f"  real steps (learn calls) = {log.real_steps}   planning updates = {log.planning_updates}")
    print(f"  overrides by the safety gate = {log.override_count}   safety stops = {log.safety_stop_count}")
    if isinstance(agent, DynaQAgent):
        print(f"  model size: {len(agent.observed_pairs)} observed (state, action) pairs ({agent.dyna_config.model_kind.value})")
    print(f"  epsilon decays = {agent.decay_count}   final epsilon = {agent.epsilon:.4f}")
    print("  (epsilon stays high in a short run: behaviour while training is mostly exploratory;")
    print("   Q-Learning is off-policy, so the greedy policy below is still learned from that data)")
    print()


def print_q_summary(agent: QLearningAgent, space: StateSpace, initial: DifficultyState) -> None:
    """Q-table summary: coverage, range of the updated entries, and the row of the initial state."""
    q, counts = agent.q_table, agent.update_counts
    updated = counts > 0
    print("Q-table summary")
    print(f"  pairs with at least one update: {int(updated.sum())} of {q.size}")
    if updated.any():
        values = q[updated]
        print(f"  updated entries: min = {values.min():.3f}   max = {values.max():.3f}   mean = {values.mean():.3f}")
    print(f"  row of the initial state {initial.as_tuple()} (index {space.index_of(initial)}):")
    row, row_counts = q[space.index_of(initial)], counts[space.index_of(initial)]
    for index in range(NUMBER_OF_ACTIONS):
        print(f"    {action_at(index).name:<15} Q = {row[index]:8.3f}   updates = {int(row_counts[index])}")
    print()


def greedy_path(
    agent: QLearningAgent,
    config: TrainingConfig,
    gate: SafetyGate,
    space: StateSpace,
) -> list[tuple[int, DifficultyState, Action]]:
    """Greedy difficulty path from the initial state over N-1 decisions (difficulty only, no patient)."""
    path = []
    state = config.initial_state
    for t in range(1, config.sets_per_session):
        masks = mask_table(space, gate, SafetyContext(completed_sets=t), config.mask_mode)
        index = space.index_of(state)
        action = action_at(agent.greedy_action(index, masks[index]))
        path.append((t, state, action))
        state = apply_action(state, action, config.difficulty)
    return path


def print_policy(
    agent: QLearningAgent,
    config: TrainingConfig,
    gate: SafetyGate,
    space: StateSpace,
) -> None:
    """Greedy policy of the most visited states and the greedy path from the start state."""
    counts = agent.update_counts.sum(axis=1)
    masks = mask_table(space, gate, SafetyContext(completed_sets=1), config.mask_mode)
    visited = [int(i) for i in np.argsort(-counts, kind="stable") if counts[i] > 0][:STATES_SHOWN]
    print(f"Greedy policy of the {len(visited)} most visited states (mask at completed_sets = 1)")
    print("  state (angle, zone, reps)   updates  greedy action")
    for index in visited:
        state = space.state_at(index)
        action = action_at(agent.greedy_action(index, masks[index]))
        print(f"  {str(state.as_tuple()):<27} {int(counts[index]):7d}  {action.name}")
    print("Greedy difficulty path from the initial state (difficulty only, no patient)")
    net = 0
    for t, state, action in greedy_path(agent, config, gate, space):
        direction = {1: "harder", -1: "easier", 0: "unchanged"}[difficulty_direction(action)]
        net += difficulty_direction(action)
        print(f"  decision {t}: {state.as_tuple()} --{action.name}--> {direction}")
    print(f"  net difficulty steps along the path (harder = +1, easier = -1): {net:+d}")
    print()


def print_caveats(reward_name: str, strategy: RewardStrategy | None = None) -> None:
    """The closing caveats. The easy-bias line is always printed (RESEARCH_NOTES section 8.4)."""
    print("Caveats")
    print(
        "  The default reward favours the easiest settings on this simulator (RESEARCH_NOTES 8.4):"
        " a policy that moves toward easy settings reflects the reward, not a clinical finding."
    )
    if reward_name == "challenge":
        print("  The challenge reward is EXPERIMENTAL: its success band is an unapproved difficulty target.")
    if strategy is not None:
        print(
            f"  The reward strategy {strategy.name} is EXPERIMENTAL and non-default: its coefficients are simulation"
            " placeholders, not clinical values (TBD - requires validation)."
        )
        if strategy.uses_history:
            print("  It is history-dependent (not Markov under Model A): results are descriptive only.")
        if strategy.name == "potential_shaping":
            print("  Policy invariance is only expected in an idealised stationary MDP, not claimed for Model A.")
    print("  One seed and one patient: this is a smoke demonstration of the training loop, not an evaluation.")
    print("  All values are simulation assumptions. Not clinically validated. Not a medical device.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the demo and return the exit code (0 on success)."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="Training demo with a synthetic patient (SIMULATION-ONLY).")
    parser.add_argument("--agent", choices=sorted(AGENT_BUILDERS), default="q-learning", help="learning agent")
    parser.add_argument(
        "--planning-steps",
        type=_non_negative_int,
        default=None,
        help="Dyna-Q planning updates per real step (default 100: spec Fig. 4 / Tsiakas setting, experimental)",
    )
    parser.add_argument(
        "--model",
        choices=("last", "all"),
        default=None,
        help="Dyna-Q model: last = last observation (baseline, default), all = all outcomes (option)",
    )
    parser.add_argument("--profile", choices=PROFILE_NAMES, default="intermediate", help="synthetic patient profile")
    parser.add_argument("--episodes", type=_positive_int, default=DEFAULT_EPISODES, help="number of sessions")
    parser.add_argument("--seed", type=_non_negative_int, default=DEFAULT_SEED, help="seed of all random streams")
    parser.add_argument("--sets-per-session", type=_sets_per_session, default=DEFAULT_SETS_PER_SESSION)
    parser.add_argument("--reward", choices=("default", "challenge"), default="default", help="reward configuration")
    parser.add_argument(
        "--reward-strategy",
        choices=STRATEGY_NAMES,
        default="default",
        help="EXPERIMENTAL non-default reward strategy (DEV-009); default = the unchanged default reward",
    )
    parser.add_argument("--mask", choices=("permitted", "valid"), default="permitted", help="selection mask mode")
    parser.add_argument("--safety", choices=("none", "level-range"), default="none", help="safety constraints")
    args = parser.parse_args(argv)
    if args.agent == "q-learning" and (args.planning_steps is not None or args.model is not None):
        parser.error("--planning-steps and --model apply only to --agent dyna-q")
    if args.planning_steps is None:
        args.planning_steps = DEFAULT_PLANNING_STEPS
    if args.model is None:
        args.model = "last"

    difficulty = simulation_example_config()
    space = StateSpace(difficulty)
    reward = build_reward(args.reward)
    strategy = build_strategy(args.reward_strategy, reward)
    config = TrainingConfig(
        difficulty=difficulty,
        reward=reward,
        initial_state=DifficultyState(*INITIAL_LEVELS),
        sets_per_session=args.sets_per_session,
        episodes=args.episodes,
        mask_mode=MaskMode(args.mask),
        reward_strategy=strategy,
    )
    gate = build_gate(args.safety, difficulty)
    streams = make_streams(args.seed)
    builder = AGENT_BUILDERS[args.agent]
    if args.agent == "dyna-q":
        model_kind = ModelKind.LAST_OBSERVATION if args.model == "last" else ModelKind.ALL_OUTCOMES
        builder = partial(build_dyna_q, planning_steps=args.planning_steps, model_kind=model_kind)
    agent = builder(space.size, NUMBER_OF_ACTIONS, streams)
    patient = SyntheticPatient(get_profile(args.profile), streams.patient)

    print("=== Adaptive Shoulder Rehabilitation: training demo ===")
    print("SIMULATION-ONLY. Not clinically validated. Not a medical device.")
    print()
    print_configuration(args, agent, config, space)
    log = run_training(agent, patient, gate, config)
    print_blocks(log)
    print_counters(log, agent)
    print_q_summary(agent, space, config.initial_state)
    print_policy(agent, config, gate, space)
    print_caveats(args.reward, strategy)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
