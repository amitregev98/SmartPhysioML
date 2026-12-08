# DEV-007: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Scope: Dyna-Q on top of the DEV-006 agent: direct RL update, model update, n planning updates
sampled reproducibly from previously observed (s, a) pairs with a separate random stream. A
deterministic last-observation model is the baseline; a stochastic all-outcomes model is an
option. Dyna-Q with n = 0 must equal Q-Learning exactly. **Prerequisite: DEV-006 implemented and
approved** (this plan relies on its `QLearningAgent.update`, `learn`, counters, draw order,
`backend.training` runner and `make_streams`).

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-007/TASK.md` | yes | Scope, restrictions |
| `workflow/tasks/DEV-006/PLAN.md` (Revision 1) | yes (written together) | Agent API §4.2-4.4, runner §4.6, streams, hand example |
| `docs/MDP_DESIGN.md` §6 (R-1), §8, §13 | yes | Deterministic difficulty transition; model content is mainly reward and termination; Tsiakas Fig. 2 deterministic assumption |
| `docs/RESEARCH_NOTES.md` §7 (F-13) | yes | "deterministic last-outcome model ... planning may amplify model error" |
| `docs/DECISIONS.md` | yes | Next free ID after DEV-006: D-039 |
| `references/extracted/final_project_official.txt` §3.3, §4.5, FR6, §4.10 | yes | Dyna-Q combines direct learning with planning on previous experience; planning steps after each real interaction |
| `references/extracted/tsiakas_2015.txt` §3 (p.3), §6 (pp.6-7) | yes | Samples only previously experienced pairs; N = 100; 30 000 interactions. Fig. 2 is an image (not in the text); its "assuming deterministic environment" is cited via MDP_DESIGN §13 |
| `backend/rl/episode.py`, `backend/core/transitions.py` | yes | s' = f(s, a_exec) deterministic |
| `workflow/tasks/DEV-004/REVIEW.md` R-2 | yes | Pairing only for the first set |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Dyna-Q: learn from real experience and plan with an internal model after each real interaction | Spec §3.3, §4.5, FR6 | [REQ] (D-002 Preliminary) |
| R-2 | Planning uses only previously experienced (s, a) pairs | Tsiakas §3 p.3 [EVID] | Evidence |
| R-3 | N = 100 planning steps | Spec Fig. 4 only; Tsiakas §6 p.6 [EVID] | Experimental setting, not approved as optimal |
| R-4 | Model `M(s,a) <- (r, s')`, deterministic environment assumed | Tsiakas Fig. 2 p.3 via MDP_DESIGN §13 [EVID] | Evidence |
| R-5 | Same TD rules and masks as DEV-006 (terminal r, truncated bootstrap, masked max) | DEV-006 PLAN §4.3; D-030 | Proposed |
| R-6 | Reproducible planning from a separate generator; n = 0 equals Q-Learning | TASK.md | Task requirement |
| R-7 | Document model limitations under stochastic and non-stationary patients | TASK.md; RESEARCH_NOTES §7 F-13 | Task requirement |

## 3. Current state of the code
After DEV-006: `QLearningAgent` with `update` (one TD update, no counters), `learn` (real step:
update + counters), `planning_updates` (0), the ε-greedy draw order on `exploration_rng`, and a
runner that calls only `select_action`, `learn`, `decay_epsilon` and reads `planning_updates`. No
model, no planning.

## 4. Design and implementation steps

### 4.1 Composition or subclass
**Subclass** `DynaQAgent(QLearningAgent)`: it reuses selection, `update`, validation and counters
unchanged and overrides only `learn`. This is the most readable option (the Dyna-Q pseudocode is
literally "Q-learning step, then model, then planning") and it makes n = 0 equivalence structural:
with n = 0 the only extra work is storing the model. Composition (a wrapper holding a
`QLearningAgent`) would duplicate the agent API for the runner. Module: `backend/rl/dyna_q.py`,
imports only stdlib, `numpy` and `backend.rl.q_learning`.

### 4.2 Model analysis and choice (D-039, Proposed)

| | Last observation (deterministic) | All outcomes (stochastic, empirical) |
|---|---|---|
| Stores per (s,a) | the latest (r, s', next_mask, terminal, truncated) | every observed tuple, in order |
| Planning draws | pair only | pair, then one stored outcome uniformly (= count-weighted empirical distribution) |
| Source | Sutton & Barto tabular Dyna-Q; Tsiakas Fig. 2 "assuming deterministic environment" | standard extension (sample model); no source in `references/` [PROP] |
| Stationary stochastic patient | biased toward the last sample; high variance | consistent: planning fixed point uses the empirical mean target |
| Non-stationary patient | tracks recent outcomes of revisited pairs; rarely revisited pairs replay stale outcomes | weighs old and new equally: slow to track improvement |
| Memory | O(#pairs) | O(#real steps) (thousands here: fine) |

**Baseline: last observation** (fidelity to the spec's citation of Tsiakas and to Fig. 2).
**Option: all outcomes** (`ModelKind.ALL_OUTCOMES`) for DEV-008 comparison. Both are spec-compatible:
the spec only says planning uses "previously acquired experience" (§4.5).

Quantified bias of the last-observation model [PROP, analysis]: planning k times on a pair with a
fixed target y gives `Q - y <- (1 - α)^k (Q - y)`. With n planning steps over P observed pairs,
k ≈ n / P per real step. α = 0.1, n = 100: P = 1 gives (0.9)^100 ≈ 2.66e-5 (Q equals the last
sample's target, the α-averaging is lost); P = 50 gives k ≈ 2, (0.9)^2 = 0.81. So early in
learning Dyna-Q's effective step size approaches 1 and Q follows the most recent noisy reward.

Model content under Model A: s' = f(s, a_exec) is deterministic (MDP_DESIGN §6), so the stored s'
is exact for every pair. Model error is only in r and the terminal flag. Important consequence
(non-Markov termination, MDP_DESIGN §6 R-1): the same (s, a) is CONTINUE at set t < N and
SESSION_COMPLETED (terminal, with bonus b) at set N. The last-observation model replays whichever
came last, so planning can treat a pair as terminal with bonus for many updates; the all-outcomes
model mixes the contexts in proportion to how the behaviour policy visited them. Neither fixes the
missing set index (remedies need approval). Quits make the flag and r stochastic in the same way.

### 4.3 API: `backend/rl/dyna_q.py`

```python
class ModelKind(Enum):
    LAST_OBSERVATION = "last_observation"   # baseline
    ALL_OUTCOMES = "all_outcomes"           # option

@dataclass(frozen=True)
class DynaQConfig:
    planning_steps: int                     # n >= 0, plain int; 100 = spec/Tsiakas experimental setting
    model_kind: ModelKind = ModelKind.LAST_OBSERVATION

@dataclass(frozen=True)
class ModelOutcome:
    reward: float; next_state: int
    next_mask: np.ndarray | None            # read-only copy (setflags(write=False)); None iff terminal
    terminal: bool; truncated: bool

class DynaQAgent(QLearningAgent):
    def __init__(self, n_states: int, n_actions: int, config: QLearningConfig, dyna: DynaQConfig,
                 exploration_rng: np.random.Generator, planning_rng: np.random.Generator) -> None
        # planning_rng must be a Generator and must NOT be the same object as exploration_rng (ValueError)
    dyna_config -> DynaQConfig
    observed_pairs -> tuple[tuple[int, int], ...]     # first-observation order
    def model_outcomes(self, state: int, action: int) -> tuple[ModelOutcome, ...]
        # LAST_OBSERVATION: 1-tuple; ALL_OUTCOMES: all, oldest first; KeyError if unobserved
    planning_updates -> int                            # overrides the base property
    def learn(self, state, action, reward, next_state, next_mask, *, terminal, truncated) -> None
    def plan_pair(self, state: int, action: int) -> float     # one planning update on an observed pair; returns δ
    def plan(self, steps: int) -> None                         # `steps` sampled planning updates
```

The model stores `next_mask` because the agent is geometry-independent and cannot compute the
mask of s' itself; storing the observed mask is the faithful "last observation" and keeps
planning on the same mask rule as the direct update (DEV-006 §4.6: the mask is the selection mask
at the next decision).

### 4.4 Algorithm and expected mathematical behaviour

`learn(s, a, r, s', m', terminal, truncated)`:
1. Direct RL: `super().learn(...)` (validates, one `update`, `update_counts[s,a] += 1`,
   `real_steps += 1`).
2. Model update: `o = ModelOutcome(r, s', copy(m') or None, terminal, truncated)`. If (s, a) is new,
   append it to `observed_pairs`. LAST_OBSERVATION: `model[(s,a)] = [o]`; ALL_OUTCOMES: append o.
3. Planning: `plan(dyna.planning_steps)`.

`plan(k)`: repeat k times:
1. `i = planning_rng.integers(len(observed_pairs))`; `(s, a) = observed_pairs[i]` (uniform over
   observed pairs, Tsiakas §3 wording "randomly selects previously visited state-action pairs").
   Note: Sutton & Barto sample a state, then an action taken in it; the difference is documented.
2. LAST_OBSERVATION: `o = model[(s,a)][0]` (no draw). ALL_OUTCOMES:
   `o = model[(s,a)][planning_rng.integers(len(model[(s,a)]))]`.
3. `update(s, a, o.reward, o.next_state, o.next_mask, terminal=o.terminal, truncated=o.truncated)`
   and `planning_updates += 1`.
`plan(k)` with an empty model and k > 0 raises `RuntimeError` (cannot happen from `learn`, which
stores before planning). `plan_pair(s, a)` performs step 3 for a given observed pair (step 2 draw
for ALL_OUTCOMES) and raises `KeyError` for an unobserved pair; `plan` calls it.

Invariants:
- P-1 Planning uses the same `update` (same TD rules: terminal -> r, truncated -> bootstrap, masked
  max) as direct learning.
- P-2 Unobserved pairs are never sampled; their Q entries stay exactly Q0 (`update_counts == 0`
  implies `Q == Q0`, also after planning).
- P-3 `planning_updates == planning_steps · real_steps` after any sequence of `learn` calls.
- P-4 `plan`/`plan_pair` never touch `exploration_rng`; `select_action` never touches `planning_rng`.
- P-5 I-4 bound of DEV-006 holds (planning targets are built from observed rewards).
- P-6 ε is unaffected by planning; ε decay stays per episode in the runner.

### 4.5 Random streams and n = 0 equivalence
Streams come from DEV-006 `make_streams(seed)`: `SeedSequence(seed).spawn(3)` -> patient (0),
exploration (1), planning (2). `QLearningAgent` uses exploration; `DynaQAgent` uses exploration
and planning; the patient uses patient. With n = 0, `plan(0)` draws nothing, so:
- **Agent level:** for the same scripted experience stream (s, a, r, s', mask, flags) and
  identically seeded exploration generators, `select_action` results and `q_table` are bitwise
  equal (`np.array_equal`) after every step; `planning_rng.bit_generator.state` is unchanged.
- **Runner level:** `run_training` with `QLearningAgent` and with `DynaQAgent(n = 0)` built from
  `make_streams(seed)` (fresh streams for each run) gives equal `TrainingLog` (episodes, steps) and
  equal Q tables. This works because the patient stream is consumed only by the patient and the
  actions are identical. For n > 0 the actions differ after a while, so the patient stream is no
  longer paired (DEV-004 R-2).

### 4.6 Hand-traced examples (verified exactly, abs 1e-12)
Same toy MDP as DEV-006 §4.5: 3 states, 3 actions, α = 0.1, γ = 0.9, Q0 = 0,
M(0) = [T,T,F], M(1) = [T,T,T], M(2) = [T,F,T].

**D1: one real step with n = 2 (LAST_OBSERVATION).** With a single observed pair the sampled index
is always 0, so the result is independent of the planning seed.
| Update | Pair | Target y | Q(0,1) after |
|--------|------|----------|--------------|
| direct (s=0, a=1, r=2, s'=1, normal) | (0,1) | 2 + 0.9 · max Q(1,·) = 2 | 0.2 |
| planning 1 | (0,1) | 2 (Q(1,·) still 0) | 0.2 + 0.1 · 1.8 = 0.38 |
| planning 2 | (0,1) | 2 | 0.38 + 0.1 · 1.62 = 0.542 |
Closed form: 2 - 2 · 0.9^3 = 0.542. Counters: `real_steps` = 1, `planning_updates` = 2,
`observed_pairs` = ((0,1),). Q-learning alone would stop at 0.2.

**D2: explicit planning updates with `plan_pair` (n = 0 agent, LAST_OBSERVATION).**
Real steps via `learn`: (a) s=2, a=0, r=-1, s'=2, normal -> Q(2,0) = -0.1; (b) s=1, a=1, r=3,
s'=0, terminal -> Q(1,1) = 0.3; (c) s=2, a=2, r=-2, s'=2, normal: y = -2 + 0.9 · max(-0.1, 0) = -2
-> Q(2,2) = -0.2. Then:
- `plan_pair(1, 1)` (terminal entry): y = 3, δ = 2.7, Q(1,1) = 0.57.
- `plan_pair(2, 0)` (masked max): y = -1 + 0.9 · max over {0,2} of (-0.1, -0.2) = -1.09,
  δ = -0.99, Q(2,0) = -0.199. With an unmasked max (Q(2,1) = 0) it would be y = -1, Q(2,0) = -0.19.
- `plan_pair(0, 0)` raises `KeyError` (unobserved).
Counters: `real_steps` = 3, `planning_updates` = 2. Q(2,1), Q(0,·), Q(1,0), Q(1,2) stay 0.0.

**D3: last observation overwrites (LAST_OBSERVATION) vs keeps (ALL_OUTCOMES).** `learn` (0,0,r=1,
s'=1, terminal) then (0,0, r=3, s'=1, terminal) with n = 0: `model_outcomes(0,0)` has one entry with
reward 3 (LAST) or two entries (1, then 3) (ALL). Then `plan_pair(0,0)` on the LAST agent from
Q(0,0) = 0.1 + 0.1 · (3 - 0.1) = 0.39 gives 0.39 + 0.1 · 2.61 = 0.651.

### 4.7 Runner and CLI
- Runner: no change needed (it calls `learn` and reads `planning_updates`). Add a test that it works
  with `DynaQAgent`.
- `experiments/train_agent.py`: add `--agent dyna-q`, `--planning-steps` (default 100, labelled
  "spec Fig. 4 / Tsiakas setting, experimental"), `--model last|all` (default last). Print
  `planning_updates` and the model size (#observed pairs). Exact command:

      .venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 100 --profile intermediate --episodes 300 --seed 2026

  Same output rules as DEV-006 §4.8 (header, Q summary, greedy policy, easy-bias caveat, nothing
  written, deterministic). Runtime target under 30 s for the exact command (about 120 000 planning
  updates); tests use few episodes and small n.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/rl/dyna_q.py` | new (§4.3-4.4) | Developer |
| `experiments/train_agent.py` | extend with dyna-q options | Developer |
| `tests/test_dyna_q.py` | new: D1-D3, P-1..P-6, equivalence, sampling, validation | Developer |
| `tests/test_training_runner.py`, `tests/test_train_agent_demo.py` | add Dyna-Q cases (additive) | Developer |
| `tests/test_package_boundaries.py` | allow-list for `dyna_q.py` (stdlib, numpy, `backend.rl.q_learning`) | Developer |
| `docs/MDP_DESIGN.md` §13 | implementation note, model choice, equivalence | Developer |
| `docs/RESEARCH_NOTES.md` | new §10 "Dyna-Q model (DEV-007) [PROP]/[SIM]": table §4.2, (1-α)^k numbers, terminal-flag issue, R-2, S&B vs Tsiakas sampling; update §7 F-13 pointer | Developer |
| `docs/DECISIONS.md` | add D-039 **Proposed** (or the next free ID) | Developer |
| `docs/ROADMAP.md`, `README.md` | DEV-007 row; demo command | Developer |
| `workflow/tasks/DEV-007/IMPLEMENTATION.md` | Cycle 1 | Developer |

D-039 (Proposed): Dyna-Q as a subclass of the DEV-006 agent; deterministic last-observation model
as the baseline (Tsiakas Fig. 2) with an all-outcomes option; uniform sampling over observed
pairs from a separate planning generator; model stores (r, s', next mask, terminal, truncated);
planning uses the same TD rules; planning steps (0, 100, ...) are experimental settings.

## 5. Risks and dependencies
- Depends on DEV-006 being approved without API changes; if DEV-006 changes `update`/`learn` or the
  streams, revise this plan first.
- Model bias (§4.2) and the non-Markov terminal flag can make Dyna-Q with n = 100 learn worse or
  noisier than Q-learning on this simulator. That is a legitimate result for DEV-008, not a defect;
  do not tune the simulator or reward to favour Dyna-Q.
- Easy-bias of the default reward applies equally (DEV-005).
- Runtime: n = 100 multiplies updates by 101; keep tests small.
- No new dependency.

## 6. Decisions required (human approval)
None blocking. Model kind baseline and planning steps are experimental settings documented as
Proposed (D-039). Q-6 and Q-16 remain Open as in DEV-006.

## 7. Acceptance criteria
- AC-1: `DynaQAgent` subclasses `QLearningAgent` and overrides only `learn` and `planning_updates`
  (plus new members); `dyna_q.py` imports only stdlib, `numpy`, `backend.rl.q_learning` (static test).
- AC-2: Validation: `planning_steps` plain int >= 0; `model_kind` a `ModelKind`; `planning_rng` a
  Generator and not the same object as `exploration_rng`; `plan_pair` on an unobserved pair raises
  `KeyError`; `plan(k>0)` with an empty model raises `RuntimeError`.
- AC-3: Order in `learn`: direct update, then model update, then planning (a test shows that
  planning in D1 already sees the stored outcome and the direct update value 0.2).
- AC-4: Model semantics: LAST overwrites, ALL appends in order (D3); stored masks are read-only
  copies (mutating the caller's array afterwards does not change the model); terminal entries store
  `next_mask = None`; `observed_pairs` in first-observation order.
- AC-5: P-1..P-6 hold: planning update equals `update` with the stored outcome; unobserved pairs
  never sampled (property over long random runs) and keep exactly Q0; `planning_updates ==
  n · real_steps`; exploration generator state unchanged by `plan`; planning generator unchanged by
  `select_action`; ALL_OUTCOMES sampling frequencies follow the stored counts (fixed seed, e.g. 3:1
  outcomes, 4000 draws, frequency within 0.75 ± 0.03).
- AC-6: Hand examples D1, D2, D3 reproduce every value of §4.6 (abs 1e-12) and the counters.
- AC-7: n = 0 equivalence at agent level (bitwise Q, identical actions, planning generator state
  unchanged) and at runner level (equal `TrainingLog` and Q tables) for at least three seeds and two
  profiles, for both model kinds.
- AC-8: Determinism: same seed gives identical logs and Q for n > 0; a different planning seed with
  the same exploration and patient seeds changes Q for n > 0 (planning is really random and uses its
  own stream).
- AC-9: Functional: short training with n = 100 (and n = 5, both model kinds) on all six profiles:
  the executed action is always permitted, Q finite and within the DEV-006 I-4 bounds.
- AC-10: The exact §4.7 command exits 0 (also with `-W error`), prints planning counters, Q summary,
  greedy policy and the caveat, writes nothing, and is deterministic; the DEV-006 command still works.
- AC-11: Docs: model analysis table, the (1-α)^k numbers (2.66e-5, 0.81), the terminal-flag issue,
  pairing (R-2), sampling note (Tsiakas vs Sutton & Barto); D-039 Proposed; no status changed.
- AC-12: Full suite passes (warnings as errors); no new dependency.

## 8. Test strategy
- Developer tests: D1-D3; P-1..P-6 properties; equivalence (agent and runner); sampling replica with
  an identical planning generator (sequence of sampled pairs equals `integers(len(pairs))` draws);
  validation; functional runs; CLI.
- Independent reviewer tests (`tests/review/test_dev007_independent.py`): an oracle Dyna-Q in pure
  Python written from §4.4 (same draw order) compared step by step with `DynaQAgent` on random toy
  MDPs for both model kinds and several n; Fraction re-derivation of D1-D3; independent n = 0
  equivalence through the runner; stream-isolation checks.
- Parallel test design allowed? Yes (`tests/review/` only for the Reviewer).

## 9. Deferred (out of scope)
- Prioritized sweeping, Dyna-Q+ (exploration bonus), model decay/forgetting for non-stationarity.
- Two-stage sampling (state then action) as in Sutton & Barto (documented difference only).
- Experiments comparing n settings and model kinds (DEV-008).
- Hebrew learning material (EDU-002).

## 10. Developer handoff prompt
```
Task ID: DEV-007 (Dyna-Q), milestone 2. Start only after DEV-006 is approved.
Input files: workflow/tasks/DEV-007/TASK.md and PLAN.md (the contract); workflow/tasks/DEV-006/PLAN.md
  §4.2-4.8; backend/rl/q_learning.py; backend/training/runner.py; experiments/train_agent.py;
  docs/MDP_DESIGN.md §6, §13; docs/RESEARCH_NOTES.md §7; docs/DECISIONS.md.
Approved decisions: D-016..D-019 only. Milestone 2 pre-approves routine reversible engineering
  choices within scope. D-035..D-038 (DEV-006) and your D-039 are Proposed.
Expected outputs: files in PLAN §4 "Files to create or change"; IMPLEMENTATION.md Cycle 1 with test
  results and the exact CLI command and output.
Scope restrictions: do not change QLearningAgent behaviour or the runner semantics (additive changes
  only, and only if strictly necessary; report any); no new dependency; no change to simulator,
  reward, safety; do not touch tests/review/ or learning/; no decision status changes; no commit.
Acceptance criteria: PLAN §7 AC-1..AC-12.
Instructions:
 1. Implement backend/rl/dyna_q.py per §4.3-4.4: subclass, learn = direct, model, planning; planning
    sampling with planning_rng.integers(len(observed_pairs)) (and an outcome draw for ALL_OUTCOMES);
    planning calls the inherited update with the stored outcome; counters per P-3.
 2. Store next_mask as a read-only copy (None when terminal); reject identical generator objects.
 3. Tests: D1-D3 exactly, P-1..P-6, agent- and runner-level n = 0 equivalence for both model kinds,
    sampling replica, determinism, functional runs with n = 5 and n = 100 (few episodes).
 4. Extend experiments/train_agent.py (--agent dyna-q, --planning-steps, --model); verify the exact
    command and paste its output.
 5. Docs: RESEARCH_NOTES §10 with the §4.2 analysis and numbers; MDP_DESIGN §13 note; D-039 Proposed.
 6. Run .venv/Scripts/python.exe -m pytest (full suite) and report.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-007 (Dyna-Q), milestone 2.
Input files: workflow/tasks/DEV-007/TASK.md, PLAN.md, IMPLEMENTATION.md; DEV-006 PLAN/REVIEW;
  git diff of backend/, tests/, experiments/, docs/.
Approved decisions: D-016..D-019 only; D-039 must be Proposed.
Expected outputs: tests/review/test_dev007_independent.py; REVIEW.md Cycle 1 with AC table,
  findings, verdict.
Scope restrictions: write only tests/review/** and workflow/tasks/DEV-007/REVIEW.md.
Acceptance criteria: PLAN §7 AC-1..AC-12.
Instructions:
 1. Write a pure-Python Dyna-Q oracle from PLAN §4.4 (same draw order, both model kinds) and compare
    actions, Q and counters step by step with DynaQAgent on random toy MDPs and several n.
 2. Re-derive D1-D3 with fractions.Fraction.
 3. Verify n = 0 equivalence with QLearningAgent at agent and runner level (bitwise), and stream
    isolation (exploration vs planning generator states).
 4. Verify unobserved pairs are never sampled and keep Q0; planning_updates == n * real_steps;
    stored masks immutable; terminal entries not bootstrapped; truncated entries bootstrapped.
 5. Run short trainings with n = 100 on all profiles: safety never violated, Q finite and bounded.
 6. Check that QLearningAgent and the runner were not changed in behaviour (DEV-006 tests and
    reviewer tests unchanged and passing).
 7. Run both CLI commands (DEV-006 and DEV-007) twice: exit 0, identical output, no files written.
 8. Check docs (model analysis, numbers, limitations), D-039 Proposed, no new dependency.
 9. Run the full suite before and after adding your file; report both counts.
```
