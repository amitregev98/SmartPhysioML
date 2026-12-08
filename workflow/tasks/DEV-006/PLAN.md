# DEV-006: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Scope: a readable tabular Q-Learning agent (NumPy, from scratch) that works only on integer
indices and boolean action masks, plus a training runner that wires configuration, state,
safety gate, transition, synthetic patient, reward, episode outcome and agent update. Includes
five carried-over minor fixes from the DEV-004B and DEV-005 reviews. Dyna-Q is DEV-007 and is
designed so that it can subclass this agent.

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-006/TASK.md` | yes | Scope, restrictions, approvals (milestone 2, 2026-12-05) |
| `CLAUDE.md`, `workflow/TASKS.md` | yes | Package boundaries §4, coding and testing rules |
| `docs/MDP_DESIGN.md` §5, §6 (R-1), §8 (R-2), §10, §11, §12, §13, §14 | yes | Transitions, terminal/truncated, reward, cold start, safety, EQ1 |
| `docs/DECISIONS.md` | yes | Only D-016..D-019 Approved; D-020..D-034 Proposed. Next free ID: D-035 |
| `docs/EXERCISE_GEOMETRY.md` §5.2, §3, §7 | yes | Rule 2: the agent API takes n_states, n_actions, integer state, mask, float reward. Diagram B fix (a), F-18 label (b) |
| `docs/RESEARCH_NOTES.md` F-18, §6.6, §7, §8.4 | yes | Fixes (b), (d), (e); easy-bias |
| `docs/ADVISOR_QUESTIONS.md` A-5, P-13 | yes (grep) | Q-6 / Q-16 for the advisor; P-13 for fix (b) |
| `backend/core/{difficulty,actions,transitions}.py` | yes | `Action` (plain Enum, 7 members, KEEP=0), `valid_actions`, `apply_action` |
| `backend/rl/{spaces,episode}.py` | yes | `StateSpace.index_of/state_at`, `action_index/action_at`, `make_transition`, `is_terminal/is_truncated` |
| `backend/safety/{constraints,gate}.py` | yes | `SafetyGate.permitted_actions(state, ctx)`, `review(...)` -> `SafetyDecision` (proposed, executed, overridden, reasons) |
| `backend/reward/set_reward.py` | yes | `reward_for_step(obs, RewardOutcome, cfg).total`; R-1 overflow locations |
| `backend/simulation/{patient,profiles}.py` | yes | `SyntheticPatient(profile, rng)`, `start_session`, `perform_set(settings) -> SetResult(settings, observation, latent)` |
| `tests/test_package_boundaries.py` | yes | `rl` row currently forbids simulation, reward, CV/web/DB (not safety) |
| `tests/review/test_dev005_independent.py::test_huge_integers_fail_loudly` | yes | Accepts `OverflowError` OR `InvalidObservationError`/`ValueError`: fix (c) keeps it green |
| `workflow/tasks/DEV-005/PLAN.md`, `REVIEW.md` | yes | Easy-bias (RESEARCH_NOTES §8.4); RD-1 "train with both reward configs"; R-1, R-2, R-3 |
| `workflow/tasks/DEV-004/REVIEW.md` | yes | R-2: common random numbers pair only the first set |
| `references/extracted/final_project_official.txt` §3.3, §4.5, FR6, §4.10 | yes | Q-Learning/Dyna-Q, ε-greedy, planning after each real interaction |
| `references/extracted/final_project_official_equations.txt` | yes | EQ1 (Q update), EQ15 α = 0.1, EQ17 γ = 0.9 |
| `references/extracted/tsiakas_2015.txt` §3, §6 | yes | ε = 0.9 decreased by 0.01% after each successful session; N = 100; γ = 0.9; same start state each session |
| `experiments/demo_simulation.py` | yes | Style of an existing CLI demo; `SETS_PER_SESSION = 3` [SIM] there |

## 2. Requirements
| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| R-1 | Q update `Q(s,a) <- Q(s,a) + α[r + γ max_a' Q(s',a') - Q(s,a)]` | Spec §3.3, EQ1 | [REQ] (D-002 Preliminary) |
| R-2 | α = 0.1, γ = 0.9 | Spec §4.5, EQ15, EQ17 | [REQ] values; used experimentally, not approved as optimal; α has no source in Tsiakas (Q-15) |
| R-3 | ε-greedy exploration; schedule unspecified | Spec §4.5; Tsiakas §6 p.6 (ε0 = 0.9, "decrease by 0.01%" after each successful session) | [REQ] for ε-greedy; schedule [EVID, interpreted] |
| R-4 | Tabular, from scratch with NumPy, no RL library | CLAUDE.md §3; D-003 | Preliminary |
| R-5 | The agent works on integer state index, permitted-action mask, scalar reward, terminal/truncated flags only | `EXERCISE_GEOMETRY.md` §7 rule 2; D-033 | Proposed |
| R-6 | Never select or bootstrap over invalid actions; KEEP always valid | D-025; MDP_DESIGN §5 | Proposed |
| R-7 | Terminal: SESSION_COMPLETED, PATIENT_QUIT; truncated: SAFETY_STOP (bootstrap) | MDP_DESIGN §8 R-2; D-030; Q-16 open | Proposed |
| R-8 | Safety layer independent, final say; proposed and executed actions recorded | CLAUDE.md §3; D-010, D-026, D-031; Q-6 open | Preliminary / Proposed |
| R-9 | Reward attaches to the EXECUTED action and the performance of the set it produced | Task brief (milestone 2); MDP_DESIGN §10 timing | Task instruction; Q-6 remains open for the advisor |
| R-10 | No latent simulator data reaches the agent | TASK.md; D-032; MDP_DESIGN §7, §9 | Task requirement |
| R-11 | Reproducible randomness through explicit `numpy.random.Generator` | CLAUDE.md §5 | Project rule |
| R-12 | Decision per set; episode = session; same start state each session | D-006 (Preliminary), D-023; Tsiakas §6 p.6 [EVID] | Preliminary / Proposed |
| R-13 | Easy-bias of the default reward must be reported with any learning result; both reward configs available | DEV-005 REVIEW, RD-1; RESEARCH_NOTES §8.4 | Proposed |
| R-14 | `backend.rl` must not import simulation, reward, CV/web/DB | `tests/test_package_boundaries.py`; CLAUDE.md §4 | Enforced |

## 3. Current state of the code
- `backend.rl` has only `spaces.py` (state and action indexing) and `episode.py` (`TransitionResult`
  with `is_terminal`, `is_truncated`). No agent, no Q-table, no training loop.
- The safety gate, the reward and the simulator exist and are tested, but nothing wires them.
- `backend.rl` currently could import `backend.safety` (the boundary test does not forbid it),
  although no rl module does.
- No `backend.training` package exists. `experiments/` has two CLI scripts.

## 4. Design and implementation steps

### 4.1 Architecture and boundaries (D-035, D-036, Proposed)

```
backend.core ─┬─> backend.rl (spaces, episode, q_learning*)   *imports only numpy + stdlib
              ├─> backend.safety
              ├─> backend.simulation
backend.reward (imports nothing from backend)
backend.training ──> core, rl, safety, reward, simulation   (nothing imports training)
experiments/train_agent.py ──> backend.training, ...
```

**Decision: the agent does NOT import `backend.safety`; the runner passes masks in.**
Justification: (1) symmetric independence: the safety layer already must not import `rl`; with
`rl` not importing `safety` neither can reach into the other, so the agent cannot bypass or
second-guess the gate and any future safety layer works without agent changes; (2) D-033 /
EXERCISE_GEOMETRY §7 rule 2 say the agent sees only a mask; (3) the agent module stays a pure
algorithm, testable with a 3-state toy MDP. Enforced by adding `backend.safety` and
`backend.training` to the `rl` row of `FORBIDDEN_IMPORTS`, plus a stricter allow-list test for
`backend/rl/q_learning.py` (stdlib + `numpy` only; not even `backend.core`).

**Decision: the runner lives in a new package `backend/training/`** (not in `experiments/`),
so it is importable by tests, the CLI and DEV-008. It may import core, rl, safety, reward,
simulation. New boundary row `"training": CV_WEB_DB`; add `"backend.training"` to the rows of
core, rl, safety, reward and simulation (nothing depends on the runner). Reversible (one package).

### 4.2 Agent: `backend/rl/q_learning.py`

```python
@dataclass(frozen=True)
class EpsilonSchedule:
    initial: float              # ε0 in [0, 1]
    decay_factor: float = 1.0   # d in (0, 1]; 1.0 = constant ε
    minimum: float = 0.0        # ε_min in [0, initial]
    def value(self, decay_count: int) -> float   # max(ε_min, ε0 * d**k), k >= 0 int

@dataclass(frozen=True)
class QLearningConfig:
    learning_rate: float        # α in (0, 1]
    discount: float             # γ in [0, 1]
    epsilon: EpsilonSchedule
    initial_q: float = 0.0      # Q0, finite (documented option: optimistic or pessimistic init)

def spec_example_config() -> QLearningConfig
    # α = 0.1 (EQ15), γ = 0.9 (EQ17) [REQ]; ε = EpsilonSchedule(0.9, 0.9999, 0.0)
    # [EVID, interpreted: Tsiakas §6]; Q0 = 0. Docstring: experimental values, not approved as optimal.

class QLearningAgent:
    def __init__(self, n_states: int, n_actions: int, config: QLearningConfig,
                 exploration_rng: np.random.Generator) -> None
    n_states: int; n_actions: int; config: QLearningConfig      # read-only properties
    q_table -> np.ndarray          # read-only COPY, shape (n_states, n_actions), float64
    update_counts -> np.ndarray    # read-only copy, int64: real updates per (s, a)
    epsilon -> float               # current ε = schedule.value(decay_count)
    decay_count -> int
    real_steps -> int              # number of learn() calls (real interactions)
    planning_updates -> int        # always 0 here (DEV-007 overrides); for DEV-008 counters
    def select_action(self, state: int, mask: np.ndarray) -> int      # ε-greedy, §4.4
    def greedy_action(self, state: int, mask: np.ndarray) -> int      # lowest-index maximiser (reporting)
    def greedy_policy(self, masks: np.ndarray) -> np.ndarray          # masks (n_states, n_actions) -> int array
    def td_target(self, reward: float, next_state: int, next_mask: np.ndarray | None,
                  *, terminal: bool, truncated: bool) -> float        # §4.3, reads Q, no side effect
    def update(self, state: int, action: int, reward: float, next_state: int,
               next_mask: np.ndarray | None, *, terminal: bool, truncated: bool) -> float
        # one TD update, returns δ; does NOT touch counters (reused by DEV-007 planning)
    def learn(self, state: int, action: int, reward: float, next_state: int,
              next_mask: np.ndarray | None, *, terminal: bool, truncated: bool) -> None
        # one REAL interaction: update(...), update_counts[s, a] += 1, real_steps += 1
    def decay_epsilon(self) -> None   # decay_count += 1
```

Validation (all raise, nothing is clamped):
- `n_states`, `n_actions`: plain `int` (not bool) >= 1, else `TypeError`/`ValueError`.
- Config: α in (0, 1], γ in [0, 1], ε0 in [0, 1], d in (0, 1], ε_min in [0, ε0], Q0 finite;
  non-real or bool -> `TypeError`, out of range / NaN / inf -> `ValueError`.
- `exploration_rng` must be a `numpy.random.Generator` (`TypeError`).
- state / action: plain `int` in range (`TypeError` / `IndexError`), like `spaces.action_at`.
- mask: `np.ndarray`, dtype `bool`, shape `(n_actions,)` (`TypeError`/`ValueError`); an
  all-False mask raises `ValueError("empty action mask")`. It cannot happen in the runner
  (KEEP is always valid and always permitted, D-025, D-031), but the agent asserts it because it
  does not know about KEEP.
- reward: int or float (not bool), finite (`TypeError`/`ValueError`).
- `terminal` and `truncated`: bools; both True -> `ValueError` (exclusive by D-030 precedence).
- `next_mask`: required (validated) unless `terminal`; ignored (may be `None`) when terminal.
- The update result must be finite; otherwise `FloatingPointError` (defensive; cannot happen
  with validated inputs and α <= 1, see invariant I-4).

### 4.3 Expected mathematical behaviour (agent)

Notation: M(s) ⊆ {0..n_actions-1} is the mask passed for state s (True entries).

- **Masked max:** `V(s') = max_{a' in M(s')} Q(s', a')`, computed as `q[s'][mask].max()`.
  Masked-out entries are never read for the max and never returned by selection.
- **TD target (D-037):**

      y = r                         if terminal   (SESSION_COMPLETED, PATIENT_QUIT)
      y = r + γ · V(s')             if truncated  (SAFETY_STOP; D-030, Q-16 open)
      y = r + γ · V(s')             otherwise     (CONTINUE)

  Truncated bootstraps because the stop is imposed by the independent layer and is not part of
  the patient dynamics the agent learns (MDP_DESIGN §8 R-2). As a zero-valued terminal it would
  be an escape route from negative rewards; with a penalty the agent would be blamed for a stop it
  did not choose. Trade-off: if safety stops correlate with too high difficulty, that signal is
  hidden. Q-16 stays Open; switching is a flag change in the runner (pass `terminal=True`).
- **Update:** `δ = y - Q(s,a)`, `Q(s,a) <- Q(s,a) + α δ`, implemented literally as
  `q[s, a] = q[s, a] + alpha * (target - q[s, a])` so the hand example is reproducible.
- **Invariants:**
  - I-1 `update` changes exactly one entry, (s, a).
  - I-2 `select_action` and `greedy_action` return an index with `mask[a] == True`, never change Q.
  - I-3 Entries never updated keep exactly Q0.
  - I-4 Bound: if rewards lie in [r_min, r_max] with r_min <= 0 <= r_max, γ < 1 and α in (0, 1],
    then every entry stays in [L, U] = [min(Q0, r_min/(1-γ)), max(Q0, r_max/(1-γ))]. Proof sketch:
    y is in [r_min + γL, r_max + γU] ⊆ [L, U] (since L <= r_min/(1-γ) gives r_min + γL >= L, and
    symmetrically), terminal y = r is in [L, U], and Q <- (1-α)Q + αy is a convex combination.
    With the default reward (min_total = -5, max_total = 5) and γ = 0.9: [L, U] = [-50, 50].
- **ε schedule:** `ε_k = max(ε_min, ε0 · d^k)`, k = `decay_count`; computed from k, not by
  repeated multiplication, so there is no drift. Tsiakas "decrease by 0.01%" is read as the
  multiplicative factor d = 0.9999 [EVID, interpreted]; the subtractive reading (ε - 0.0001)
  is noted as the alternative. Example: ε0 = 0.9, d = 0.9999, k = 2 gives 0.899820009;
  k = 30000 gives about 0.0448.

### 4.4 ε-greedy selection: fixed draw order (needed for DEV-007 equivalence)
1. `u = exploration_rng.random()` (always drawn, also when ε = 0 or 1).
2. If `u < ε`: `allowed = np.flatnonzero(mask)`; return `int(allowed[exploration_rng.integers(len(allowed))])`.
3. Else: `best = np.flatnonzero(mask & (q[s] == q[s][mask].max()))`; if `len(best) == 1` return it
   (no further draw), else return `int(best[exploration_rng.integers(len(best))])`.

Random tie-breaking avoids a systematic bias toward KEEP (index 0) while Q is all zeros (Sutton &
Barto convention). `greedy_action` (reporting only) is deterministic: the lowest maximising index.
Exploration is uniform over the mask, including the greedy action (standard ε-greedy).

### 4.5 Hand-calculated example (verified exactly by a test, abs tolerance 1e-12)

Toy MDP, independent of Model A: n_states = 3, n_actions = 3, α = 0.1, γ = 0.9, Q0 = 0.
Masks: M(0) = [T, T, F], M(1) = [T, T, T], M(2) = [T, F, T].
Apply `learn(...)` seven times in this order:

| # | s | a | r | s' | flags | V(s') used | target y | δ | new Q(s,a) |
|---|---|---|---|----|-------|-----------|----------|---|-----------|
| H1 | 0 | 1 | 2.0 | 1 | normal | max(0,0,0) = 0 | 2.0 | 2.0 | Q(0,1) = 0.2 |
| H2 | 1 | 0 | 1.0 | 0 | normal | max over {0,1} of (0, 0.2) = 0.2 | 1.18 | 1.18 | Q(1,0) = 0.118 |
| H3 | 2 | 0 | -1.0 | 2 | normal | max over {0,2} = 0 | -1.0 | -1.0 | Q(2,0) = -0.1 |
| H4 | 2 | 2 | -2.0 | 2 | normal | max(-0.1, 0) = 0 | -2.0 | -2.0 | Q(2,2) = -0.2 |
| H5 | 1 | 2 | 0.5 | 2 | normal | max over {0,2} of (-0.1, -0.2) = -0.1 | 0.41 | 0.41 | Q(1,2) = 0.041 |
| H6 | 0 | 0 | 3.0 | 1 | terminal | not used | 3.0 | 3.0 | Q(0,0) = 0.3 |
| H7 | 0 | 1 | 1.0 | 1 | truncated | max(0.118, 0, 0.041) = 0.118 | 1.1062 | 0.9062 | Q(0,1) = 0.29062 |

Final table (rows s, columns a): `[[0.3, 0.29062, 0.0], [0.118, 0.0, 0.041], [-0.1, 0.0, -0.2]]`.
Q(2,1) stays exactly 0.0 (masked, never updated). `update_counts` =
`[[1,2,0],[1,0,1],[1,0,1]]`, `real_steps` = 7, `planning_updates` = 0.
`greedy_policy(masks)` = `[0, 0, 0]` (0.3 > 0.29062; 0.118 is the max of row 1; -0.1 > -0.2).

Contrasts the test also asserts (each proves one rule):
- H5 with an UNMASKED max would use Q(2,1) = 0, giving y = 0.5 and Q(1,2) = 0.05 (not 0.041).
- H6 if bootstrapped would give y = 3 + 0.9 · 0.118 = 3.1062, Q(0,0) = 0.31062 (not 0.3).
- H7 if treated as terminal would give y = 1, Q(0,1) = 0.2 + 0.1 · 0.8 = 0.28 (not 0.29062).
- `td_target(...)` for each row returns the y column (checked before each `learn`).

### 4.6 Training runner: `backend/training/runner.py`

```python
class MaskMode(Enum):
    PERMITTED = "permitted"   # default: mask = gate.permitted_actions(s, ctx)
    VALID = "valid"           # experimental (Q-6 study): mask = valid_actions(s); gate may override

class EpsilonDecayTrigger(Enum):
    SUCCESSFUL_EPISODE = "successful_episode"   # default, Tsiakas §6: after SESSION_COMPLETED
    EVERY_EPISODE = "every_episode"

@dataclass(frozen=True)
class TrainingConfig:
    difficulty: DifficultyConfig
    reward: RewardConfig
    initial_state: DifficultyState         # same start every session (Tsiakas §6) [SIM value]
    sets_per_session: int                  # N >= 2 [SIM]
    episodes: int                          # >= 1
    mask_mode: MaskMode = MaskMode.PERMITTED
    epsilon_decay_trigger: EpsilonDecayTrigger = EpsilonDecayTrigger.SUCCESSFUL_EPISODE

class LearningAgent(Protocol):     # satisfied by QLearningAgent and DEV-007's DynaQAgent
    n_states: int; n_actions: int; epsilon: float
    def select_action(self, state: int, mask: np.ndarray) -> int: ...
    def learn(self, state, action, reward, next_state, next_mask, *, terminal, truncated) -> None: ...
    def decay_epsilon(self) -> None: ...

class SessionPatient(Protocol):    # SyntheticPatient satisfies it; the runner reads only `.observation`
    def start_session(self) -> None: ...
    def perform_set(self, settings: ExerciseSettings) -> "HasObservation": ...

@dataclass(frozen=True)
class StepRecord:      # scalars, enums and tuples only (equality-comparable, no arrays)
    episode: int; decision: int            # decision t = 1..N-1 (after set t)
    state: DifficultyState; state_index: int; epsilon: float
    proposed_action: Action; executed_action: Action; overridden: bool; override_reasons: tuple[str, ...]
    next_state: DifficultyState; next_state_index: int
    observation: object                    # the observable set result of set t+1 (never latent)
    reward_outcome: RewardOutcome; reward: float; terminal: bool; truncated: bool

@dataclass(frozen=True)
class EpisodeLog:
    episode: int; first_set_quit: bool; steps: tuple[StepRecord, ...]
    total_reward -> float (math.fsum of rewards); outcome -> RewardOutcome | None (None if first-set quit)

@dataclass(frozen=True)
class TrainingLog:
    episodes: tuple[EpisodeLog, ...]
    real_steps: int; planning_updates: int; override_count: int; safety_stop_count: int

@dataclass(frozen=True)
class TrainingStreams:
    patient: np.random.Generator; exploration: np.random.Generator; planning: np.random.Generator

def make_streams(seed: int) -> TrainingStreams
    # children = np.random.SeedSequence(seed).spawn(3); index 0 patient, 1 exploration, 2 planning
def reward_outcome_of(step: TransitionResult) -> RewardOutcome      # mapping of MDP_DESIGN §10
def selection_mask(state, context, gate, config, mode) -> np.ndarray
def mask_table(space: StateSpace, gate: SafetyGate, context: SafetyContext, mode: MaskMode) -> np.ndarray
def run_episode(agent, patient, gate, config, episode: int, *, safety_stop_rule=None) -> EpisodeLog
def run_training(agent, patient, gate, config, *, safety_stop_rule=None) -> TrainingLog
```

Add to `backend/rl/spaces.py`: `action_mask(actions: Iterable[Action]) -> np.ndarray` (bool,
length `NUMBER_OF_ACTIONS`, True at `action_index(a)`). This is adapter code (D-033 names
`spaces` as part of the adapter); it imports only `backend.core` and NumPy.

`safety_stop_rule: Callable[[int, DifficultyState], bool] | None` gets (next_set_number,
next_state). It is a simulation/test hook for the truncation path only (no stopping rule exists
or is approved; D-031 consequences). Default `None` = never stop.

**Episode algorithm (one session):**
```
patient.start_session()
s = config.initial_state                                    # validated against config.difficulty
first = patient.perform_set(config.difficulty.settings_for(s))   # set 1, no decision, not learned from
if first.observation.early_termination: return EpisodeLog(first_set_quit=True, steps=())
for t in 1 .. N-1:
    ctx  = SafetyContext(completed_sets=t)
    mask = selection_mask(s, ctx, ...)               # assert mask[action_index(KEEP)]
    eps  = agent.epsilon
    a_p  = action_at(agent.select_action(space.index_of(s), mask))     # PROPOSED
    dec  = gate.review(s, a_p, ctx)                                    # gate has the final say
    a_x  = dec.executed_action                                         # EXECUTED
    s2   = apply_action(s, a_x, config.difficulty)
    res  = patient.perform_set(config.difficulty.settings_for(s2))     # set t+1
    stop = safety_stop_rule(t + 1, s2) if safety_stop_rule else False
    tr   = make_transition(s, a_x, config.difficulty, next_set_number=t + 1,
                           sets_per_session=N, patient_stopped_early=res.observation.early_termination,
                           safety_stop=stop)
    out  = reward_outcome_of(tr)
    r    = reward_for_step(res.observation, out, config.reward).total
    nmask = None if tr.is_terminal else selection_mask(s2, SafetyContext(completed_sets=t + 1), ...)
    agent.learn(space.index_of(s), action_index(a_x), r, space.index_of(s2), nmask,
                terminal=tr.is_terminal, truncated=tr.is_truncated)
    record StepRecord; if tr.ends_episode: break; s = s2
after the episode: decay ε per trigger (SUCCESSFUL_EPISODE: only if the last step is SESSION_COMPLETED)
```
`run_training` checks `agent.n_states == StateSpace(config.difficulty).size` and
`agent.n_actions == NUMBER_OF_ACTIONS`, runs `config.episodes` episodes on the SAME patient object
(per-patient learning across sessions, Spec §4.5/NFR5 interpreted; `gradually_improving` improves
with the session count), and reads `real_steps` / `planning_updates` from the agent
(`getattr(agent, "planning_updates", 0)`).

**Proposed vs executed (D-037).** The agent proposes, the gate decides, the update and the reward
use the EXECUTED action and the set it produced; the proposed action and the override reasons are
logged in `StepRecord` for later analysis. Q-6 stays Open (A-5): this is the planned stance of the
milestone brief, not an approved answer. Under Model A this keeps s' = f(s, a_exec) deterministic
(MDP_DESIGN §6 R-1).

**Which mask for selection and for the max over a' (D-037).** Both use the same mask, the
*selection mask* of the mode. Default `PERMITTED`: selection and bootstrap over
`gate.permitted_actions(s, ctx)`. Reasons: the executed policy from s' is supported only on
permitted actions, so Q-learning's target `max over permitted` estimates the value of the policy
that can actually run; bootstrapping over `valid` would read entries of actions the gate replaces
by KEEP, which are never updated (updates use executed actions) and keep Q0: "phantom" values
that become optimistic leaks when Q0 is high or rewards are negative. Cost: `permitted` may depend
on the context (set count) which is not in the state (mild non-stationarity; the SIM
`LevelRangeConstraint` is state-only). In `PERMITTED` mode the real gate never overrides (its
`review` and `permitted_actions` agree), so `override_count == 0`; the gate still reviews every
proposal (defence in depth). `VALID` mode is experimental, for the Q-6 study: the agent proposes
among valid actions, overrides happen, and the phantom-value limitation is documented.

**Next-state mask.** For a non-terminal step the runner passes the selection mask of s' at
`completed_sets = t + 1`, which is exactly the mask the agent will use at the next decision. For a
truncated step (episode ends) it is still computed, because the target bootstraps.

**No latent data (R-10).** The runner reads only `result.observation`; the agent receives only
ints, a float, bools and bool masks. `StepRecord.observation` keeps the observable record for
DEV-008; `LatentSnapshot` is never read or stored.

### 4.7 Runner-level trace (verified exactly by a test)
Fake patient (test double satisfying `SessionPatient`) returns, for any settings with R required
repetitions: completed R/R, accuracy 0.8, quality 0.7, time 5 s · R, no early termination (the
DEV-005 E1 observation): reward CONTINUE = 0.8 + 0.7 + 0.875 + 1 = 3.375, SESSION_COMPLETED =
4.375 (default reward config). Agent: `spec_example_config()` with ε schedule (0.0, 1.0, 0.0),
Q0 = 0; N = 3; initial (2,1,1); gate without constraints; one episode.
- Step 1 (t = 1, set 2, CONTINUE): y = 3.375 + 0.9 · 0 = 3.375 (all Q are 0 before the update),
  so Q[i0, a1] = 0.3375.
- Step 2 (t = 2, set 3 = N, SESSION_COMPLETED, terminal): y = 4.375. Q[i1, a2] = 0.4375 if
  (i1, a2) != (i0, a1), else 0.3375 + 0.1 · (4.375 - 0.3375) = 0.74125.
The test reads (i0, a1), (i1, a2) from the log and asserts the matching branch, `next_state_index`
of step 1 == `state_index` of step 2, rewards 3.375 / 4.375, terminal flags (False, True), and that
the next mask passed at step 2 was None (spy agent).

### 4.8 CLI demo: `experiments/train_agent.py`
Exact command:

    .venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026

Options: `--agent q-learning` (DEV-007 adds `dyna-q`), `--profile` (one of `PROFILE_NAMES`),
`--episodes` (default 300), `--seed` (2026), `--sets-per-session` (default 5 [SIM]),
`--reward default|challenge` (RD-1), `--mask permitted|valid`, `--safety none|level-range`
(level-range = the demo's SIM example (0,1,0)..(3,2,2)). Initial state (2,1,1) [SIM]. All [SIM]
defaults are module constants, fixed before any run, not tuned afterwards.
Output (stdout only, nothing written): header "SIMULATION-ONLY. Not clinically validated. Not a
medical device."; the configuration with labels ([REQ] α, γ; [EVID, interpreted] ε schedule;
[SIM] the rest); per block of 50 episodes: mean total reward, sessions completed, patient quits,
first-set quits, overrides; counters (real steps, planning updates); Q-table summary (pairs with
updates, min / max / mean of updated entries, the row of the initial state with action names);
the greedy policy for visited states (`greedy_action` with the mask at completed_sets = 1) and the
greedy difficulty path from the initial state over N-1 steps (difficulty only, no patient); a
closing caveat: "the default reward favours the easiest settings on this simulator
(RESEARCH_NOTES §8.4); a policy that moves toward easy settings reflects the reward, not a
clinical finding". Runtime target: under 5 s for the exact command.

### 4.9 Carried-over minor fixes (from APPROVED reviews)
- (a) `docs/EXERCISE_GEOMETRY.md` §5.2 diagram B: the action node lists 7 actions while the table
  says |A| = 1 + 2 · 4 = 9. Change the node to "actions: KEEP, plus or minus one level of
  direction, radius, zone or reps (9; direction has no difficulty order)".
- (b) `docs/EXERCISE_GEOMETRY.md` §3 (interview paragraph) and `docs/RESEARCH_NOTES.md` F-18:
  "enlarging the clock is an effort progression, not a range-of-motion progression" is an
  interpretation. Label it [PROP] (interpretation of interview line 46) and point to P-13.
- (c) `backend/reward/set_reward.py` (DEV-005 R-1): a Python int beyond float range raises a bare
  `OverflowError` from `math.isfinite` / division. Convert with `float(value)` inside
  `try/except OverflowError` in `_is_real`, `_config_real`, `_read_fraction` and the
  `completion_time_s` check, raising `InvalidObservationError` (observations, `time_score`) or
  `ValueError` (configuration). Regression tests in `tests/test_reward.py`: `10**400` as
  `completion_time_s`, `target_accuracy`, `movement_quality` -> `InvalidObservationError`;
  `time_score(10**400, cfg)` -> `InvalidObservationError`; `RewardConfig(10**400, ...)` and
  `TimeScoreConfig(10**400, ...)` -> `ValueError`. Results for all ordinary inputs unchanged
  (existing tests and reviewer oracle must still pass).
- (d) `docs/RESEARCH_NOTES.md` §6.6 (DEV-005 R-2): add "a capacity so small that theta / A_k
  overflows (about A0 < 1e-306 for theta = 150) now raises `SimulationNumericalError`; before the
  guard it produced an immediate-quit observation".
- (e) `docs/RESEARCH_NOTES.md` §8.4 (DEV-005 R-3): add that for `advanced` the default easy
  setting wins by only 0.007 (3.979 vs 3.972), within sampling noise.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/rl/q_learning.py` | new: `EpsilonSchedule`, `QLearningConfig`, `QLearningAgent`, `spec_example_config` | Developer |
| `backend/rl/spaces.py` | add `action_mask` (additive) | Developer |
| `backend/rl/__init__.py` | docstring mention only (optional) | Developer |
| `backend/training/__init__.py`, `backend/training/runner.py` | new package (§4.6) | Developer |
| `backend/reward/set_reward.py` | fix (c) only | Developer |
| `experiments/train_agent.py` | new CLI demo | Developer |
| `tests/test_q_learning.py` | new: agent unit, property and hand-example tests | Developer |
| `tests/test_training_runner.py` | new: wiring, safety, trace, determinism | Developer |
| `tests/test_train_agent_demo.py` | new: CLI demo | Developer |
| `tests/test_package_boundaries.py` | add rows/prefixes (§4.1) and the q_learning allow-list test; nothing removed | Developer |
| `tests/test_reward.py` | regression tests for (c) | Developer |
| `docs/MDP_DESIGN.md` | §8 and §13 implementation notes (TD rules, masks, executed action), §14 Q-6/Q-16 notes (status stays Open) | Developer |
| `docs/DECISIONS.md` | add D-035..D-038 as **Proposed** with rationale; no status changed | Developer |
| `docs/RESEARCH_NOTES.md` | new §9 "Tabular Q-Learning (DEV-006) [SIM]" (hand example, ε reading, limitations); fixes (b), (d), (e) | Developer |
| `docs/EXERCISE_GEOMETRY.md` | fixes (a), (b) | Developer |
| `docs/ROADMAP.md`, `README.md` | DEV-006 row; "Training demo" command, labelled simulation-only | Developer |
| `workflow/tasks/DEV-006/IMPLEMENTATION.md` | Cycle 1 | Developer |

New decisions (Developer writes them as **Proposed**):
- D-035 Tabular agent in `backend.rl` on integer indices and boolean masks; `q_learning.py`
  imports only stdlib + NumPy; `backend.rl` must not import `backend.safety` or `backend.training`.
- D-036 New package `backend.training` (runner) that may import all backend packages except
  CV/web/DB, and that no backend package imports.
- D-037 Learning targets: update on the executed action with the reward of the set it produced
  (proposed action logged; Q-6 open); selection and bootstrap over the same mask, safety-permitted
  by default (`VALID` experimental); terminal -> r, truncated -> bootstrap (D-030, Q-16 open).
- D-038 Exploration and seeding: ε-greedy with the fixed draw order and random tie-break; optional
  multiplicative ε schedule (Tsiakas reading, alternative noted); streams from
  `SeedSequence(seed).spawn(3)` = (patient, exploration, planning).

## 5. Risks and dependencies
- **Easy-bias (DEV-005):** with the default reward the learned greedy policy is expected to drift
  toward easy settings. This is a reward property on this simulator, not an agent bug and not a
  clinical result. Report it; do not tune anything to hide it. Both reward configs are available.
- **Non-Markov termination (MDP_DESIGN §6 R-1):** the same (s, a) is CONTINUE at set t < N and
  SESSION_COMPLETED (terminal, with bonus) at set N; the set index is not in Model A. Q-learning
  averages over the mix seen. Documented, not fixed (remedies need approval).
- **R-2 pairing (DEV-004 review):** one patient stream per run; two agents with the same seed see
  the same patient draws only until their actions differ. DEV-008 must not claim pathwise pairing.
- **Small sample:** 300 sessions x 4 decisions = 1200 updates over 420 entries; the demo is a
  smoke demonstration, not an evaluation (DEV-008).
- **ε = 0.9 for most of the demo:** with d = 0.9999 ε stays about 0.9; Q-learning is off-policy, so
  the greedy policy is still learned; behaviour during training is mostly random. Stated in output.
- **VALID mode phantom values** (§4.6): a forbidden proposal is replaced by KEEP and its Q entry is
  never updated; documented limitation of the experimental mode.
- Dependencies: none new (NumPy already pinned). DEV-007 depends on `update`, `learn`, counters and
  the draw order defined here.

## 6. Decisions required (human approval)
None blocking. The following stay open and are documented, not approved:
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| Q-6 | Learn from proposed or executed action | proposed / executed | Executed (task brief); log proposed; ask advisor (A-5) | mathematical |
| Q-16 | Safety stop terminal or truncated | terminal / truncated | Truncated (D-030); flag-only change | mathematical |
| — | [SIM] training values: sets per session 5, initial (2,1,1), 300 episodes, ε schedule reading | as listed | Keep as labelled [SIM]/[EVID, interpreted]; real use [APPROVAL] (Q-8) | clinical (for real use only) |

## 7. Acceptance criteria
- AC-1: `backend/rl/q_learning.py` provides the §4.2 API; it imports only stdlib and `numpy`
  (static allow-list test). `FORBIDDEN_IMPORTS` gains `backend.safety` and `backend.training` in
  the `rl` row, `backend.training` in core/safety/reward/simulation rows, and a `training` row
  (CV/web/DB); no existing prefix or assertion is removed; all boundary tests pass.
- AC-2: Every invalid input listed in §4.2 raises the stated exception type; nothing is clamped;
  `q_table` and `update_counts` return copies that cannot modify the agent.
- AC-3: `select_action` never returns a masked-out index (property test over >= 1000 random
  non-empty masks and Q tables, several seeds); ε = 0 returns a maximiser; ε = 1 returns every
  allowed index and only allowed ones; ties are broken among maximisers only; the result equals a
  replica of the §4.4 draw order run on an identical generator; Q is unchanged by selection.
- AC-4: `td_target` and `update` follow §4.3: masked max, terminal -> r, truncated -> bootstrap,
  both flags -> `ValueError`, `next_mask=None` accepted only when terminal; I-1 and I-3 hold.
- AC-5: The hand example H1-H7 reproduces every y, δ and Q value of §4.5 (abs 1e-12), the final
  table, `update_counts`, counters, greedy policy, and the three contrasts.
- AC-6: Same seeds give identical `TrainingLog` and Q tables (runner, 2 runs); a different seed
  gives a different log; no global random state is used (`np.random.seed`/legacy functions absent).
- AC-7: I-4 holds: across training runs on all six profiles (short runs, several seeds, both reward
  configs) every Q entry is finite and in [min(Q0, r_min/(1-γ)), max(Q0, r_max/(1-γ))] with
  r_min = `min_total`, r_max = `max_total`; NaN/inf rewards are rejected.
- AC-8: `EpsilonSchedule.value(k)` = max(ε_min, ε0 · d^k) (0.899820009 for (0.9, 0.9999, 0), k = 2);
  the runner decays once per successful episode (default) or per episode, never otherwise.
- AC-9: Runner wiring (§4.6): reward of step t computed from the observation of set t+1 with the
  mapped outcome; `learn` receives the executed action; the next mask is the selection mask at
  completed_sets = t+1, or None when terminal (spy agent); the §4.7 trace passes exactly; a
  first-set quit gives an episode with zero steps and no `learn` call.
- AC-10: Safety: in every step of every test run the executed action is in
  `gate.permitted_actions(state, ctx)`; in `PERMITTED` mode `override_count == 0` and proposed ==
  executed; in `VALID` mode with the SIM `LevelRangeConstraint` overrides occur, the executed
  action is KEEP when overridden, and `update_counts` increases at (s, KEEP), not at the proposal;
  starting inside the range, every visited state stays inside it.
- AC-11: No latent data: the runner works with a fake patient whose results have no `latent`
  attribute; a spy agent receives only ints, floats, bools, bool arrays and None; the word
  "latent" does not occur outside docstrings in `backend/training/`.
- AC-12: Truncation end-to-end: with a `safety_stop_rule` that fires at set 2, the step is
  SAFETY_STOP, truncated, carries no quit penalty, passes a non-None next mask, and ends the episode.
- AC-13: The exact §4.8 command exits 0 (also with `-W error`), prints the header, the Q summary,
  the greedy policy and the easy-bias caveat, writes no file, and two runs with the same seed print
  identical output; a test calls `main([...])` with few episodes.
- AC-14: Fixes (a)-(e) done as in §4.9; the reviewer test `test_huge_integers_fail_loudly` and the
  DEV-005 oracle tests still pass.
- AC-15: Docs: MDP_DESIGN §8/§13/§14 notes, RESEARCH_NOTES §9, D-035..D-038 **Proposed**; `git diff
  docs/DECISIONS.md` shows no changed status; all [SIM] values labelled.
- AC-16: `.venv/Scripts/python.exe -m pytest` passes fully (warnings as errors); `requirements.txt`
  and `pyproject.toml` unchanged.

## 8. Test strategy
- Developer tests:
  - Mathematical: hand example H1-H7 and contrasts; I-1..I-4; ε-greedy draw-order replica; masking
    properties; ε schedule values; terminal/truncated/both-flags; determinism under seed.
  - Functional: runner trace §4.7; first-set quit; truncation via rule; PERMITTED vs VALID with the
    SIM LevelRange gate; safety property over all six profiles (e.g. 30 episodes x 2 seeds each);
    Q finite and bounded; no-latent fake patient and spy agent; CLI smoke and determinism.
  - Regression: fix (c).
- Independent reviewer tests (`tests/review/test_dev006_independent.py`): an oracle Q-learner
  written from §4.3/§4.4 (pure Python) compared step by step with the agent on random toy MDPs;
  independent re-derivation of H1-H7 with `fractions.Fraction`; boundary and allow-list checks;
  safety and no-latent properties through the runner; review of fixes (a)-(e).
- Parallel test design allowed? Yes: the Reviewer may write `tests/review/` from this plan while the
  Developer implements; no shared files.

## 9. Deferred (out of scope)
- Dyna-Q (DEV-007); experiments, baselines, CSV/plots, multi-seed comparison (DEV-008).
- Difficulty carry-over between sessions (Q-5), Model B, a set index in the state.
- Any safety stopping rule or forced decrease (needs clinical approval); `safety_stop_rule` is a
  test hook only.
- Learning-rate schedules, other exploration strategies (softmax), eligibility traces.
- Persistence of Q-tables (database excluded), API.
- Hebrew learning material for this task (EDU-002).

## 10. Developer handoff prompt
```
Task ID: DEV-006 (Tabular Q-Learning baseline), milestone 2.
Input files: workflow/tasks/DEV-006/TASK.md and PLAN.md (this file, the contract);
  backend/core/{difficulty,actions,transitions}.py; backend/rl/{spaces,episode}.py;
  backend/safety/{constraints,gate}.py; backend/reward/set_reward.py;
  backend/simulation/{patient,profiles}.py; tests/test_package_boundaries.py;
  experiments/demo_simulation.py (style); docs/MDP_DESIGN.md §6, §8, §10, §13, §14;
  docs/DECISIONS.md; docs/RESEARCH_NOTES.md F-18, §6.6, §8.4; docs/EXERCISE_GEOMETRY.md §3, §5.2, §7.
Approved decisions: D-016..D-019 only. Milestone 2 pre-approves routine reversible engineering
  choices within scope. Everything else (D-020..D-034, and your new D-035..D-038) is Proposed.
Expected outputs: the files in PLAN §4 "Files to create or change"; IMPLEMENTATION.md Cycle 1 with
  files changed, test results, the exact CLI command and its full output, deviations, open items.
Scope restrictions: no Dyna-Q, no experiments framework, no new dependency, no change to the
  simulator, profiles, safety, transitions or episode modules (spaces.py: additive action_mask
  only; set_reward.py: fix (c) only). Do not change any decision status. Do not touch tests/review/
  or learning/. Do not commit.
Acceptance criteria: PLAN §7 AC-1..AC-16.
Instructions:
 1. Implement backend/rl/q_learning.py exactly per §4.2-4.4 (literal update formula, fixed draw
    order, random tie-break, validation list). Imports: stdlib + numpy only.
 2. Add action_mask to backend/rl/spaces.py; create backend/training/ per §4.6 (episode algorithm,
    MaskMode default PERMITTED, executed-action update, next mask at completed_sets = t+1, None when
    terminal, make_streams via SeedSequence(seed).spawn(3) in the order patient, exploration,
    planning). The runner reads only result.observation.
 3. Update tests/test_package_boundaries.py per §4.1 (additive) and add the q_learning allow-list test.
 4. Tests: hand example H1-H7 with all contrasts (§4.5), runner trace (§4.7), and every AC.
 5. CLI experiments/train_agent.py per §4.8; verify the exact command and paste its output.
 6. Carried-over fixes (a)-(e) per §4.9, with regression tests for (c).
 7. Docs per the files table; write D-035..D-038 as Proposed with context, alternatives and
    rationale; label [REQ]/[EVID]/[SIM]/[PROP]; state the easy-bias caveat next to any learning output.
 8. Run .venv/Scripts/python.exe -m pytest (full suite, warnings as errors) and report the result.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-006 (Tabular Q-Learning baseline), milestone 2.
Input files: workflow/tasks/DEV-006/TASK.md, PLAN.md, IMPLEMENTATION.md; the diff of backend/,
  tests/, experiments/, docs/ (git status / git diff); tests/review/ for earlier reviewer files.
Approved decisions: D-016..D-019 only; D-035..D-038 must be Proposed.
Expected outputs: tests/review/test_dev006_independent.py; REVIEW.md Cycle 1 with an AC table,
  findings and a verdict (APPROVED / CHANGES_REQUIRED / BLOCKED).
Scope restrictions: write only tests/review/** and workflow/tasks/DEV-006/REVIEW.md.
Acceptance criteria: PLAN §7 AC-1..AC-16.
Instructions:
 1. Re-derive H1-H7 (§4.5) with fractions.Fraction and compare with the agent; check the contrasts.
 2. Write an independent pure-Python oracle of §4.3/§4.4 and compare step by step (actions, Q) with
    QLearningAgent on random toy MDPs with random masks, flags and seeds (identical generators).
 3. Verify masking (selection and max), terminal/truncated targets, the both-flags error, and I-4
    bounds through the runner on all six profiles and both reward configs.
 4. Verify the runner: executed action learned, proposed logged, reward from set t+1, next mask at
    completed_sets = t+1 / None if terminal, first-set quit, truncation hook, PERMITTED (no
    overrides) and VALID (overrides, KEEP learned) with the SIM LevelRangeConstraint.
 5. Verify that no latent data reaches the agent or the runner (fake patient without latent, spy agent).
 6. Check boundaries: rl does not import safety/training/simulation/reward; q_learning imports only
    stdlib + numpy; nothing imports backend.training; no existing boundary assertion was weakened.
 7. Run the exact CLI command twice (also with -W error): exit 0, identical output, no files written,
    easy-bias caveat present.
 8. Check fixes (a)-(e), D-035..D-038 Proposed, no status changed, [SIM] labels, no new dependency.
 9. Run the full suite before and after adding your file; report both counts.
```
