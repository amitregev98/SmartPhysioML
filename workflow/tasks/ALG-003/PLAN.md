# ALG-003: Plan (Phase 3: Dyna-Q validation, persistence and isolation)

Author: Planner · Revision: 1 · Date: 2026-12-20

> Research prototype, not a medical device. Every threshold, level, weight, profile parameter and budget
> below is a simulation or experimental setting `[SIM]`, not a clinical value. Nothing in this plan approves
> a clinical assumption. Implementation starts only after the Phase 2 (ALG-002) review (TASK.md, status
> history) and after the decisions in section 6 that are marked as gates.

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/ALG-003/TASK.md` | yes | Binding. Scope, restrictions, five questions, persistence brief. |
| `workflow/tasks/ALG-002/TASK.md` | yes | Q-Learning Phase 2 (Bellman, ε, masks, Q save/load in Python and JS). |
| `workflow/tasks/ALG-002/PLAN.md` | targeted (grep + §5.8-5.9) | Written after this plan's first draft (Orchestrator note). Its tests: `tests/test_alg002_{bellman_oracle,exploration_ties,persistence_resets,js_q_learning,reference_experiment,usefulness_experiment}.py`, `tests/js/alg002_rl_checks.mjs`; experiments `experiments/q_learning_{validation,usefulness}.py`. Its §5.8 already covers the agent-level JS `toJSON`/`fromJSON` round trip (Q ≤ 5e-7, model order/flags/counters, idempotent second trip), `makeAgent` with a wrong Q length, `fromJSON` with null/NaN (its C-10), and Python `load_q_table`; its D-078 item (b) is the proposal for fixing the JS load robustness. ALG-003 cites these and does not repeat them. ALG-002 also cites `references/extracted/final_project_official_equations.txt` (α = 0.1 EQ15, γ = 0.9 EQ17) and `references/extracted/tsiakas_2015.txt` §6 (N = 100); not re-read by this Planner. |
| `workflow/tasks/ALG-003E/TASK.md` | yes | Parallel sub-task: evaluation root causes incl. "Dyna-Q planning" and "pre-training vs run time". Overlap rules in §5 R-2. |
| `references/extracted/final_project_official.txt` | yes | §3.3 (l.58-63), §4.5 (l.143-156), FR6 (l.170-171), §4.9 IV (l.201), §4.10 (l.203-207). α, γ (l.145-149) and Fig. 4 are images that are **not in the extracted text**; the spec text gives **no numeric planning budget** ("a number of planning steps", l.152). |
| `ALGORITHM_AUDIT.md` (Part 1) | headings + intro | Part 3 is the target of this task. Evidence rules (l.11-17) apply to Part 3. |
| `workflow/tasks/ALG-001/IMPLEMENTATION.md` | relevant sections | R1/R2/R4 (l.242-261), Python↔JS table (l.218-234), F-8 (l.231, 296), prior analysis (l.236-240). |
| `workflow/tasks/ALG-001A/REVIEW.md` | §1, §4-6 | R-6 (l.252), T4 numbers (l.210-215), T5 (l.216-218), R-9 (l.255), answer 3(c) (l.279). |
| `workflow/tasks/ALG-001/PLAN.md` | listed only | Not re-read in full; Phase 1 results taken from IMPLEMENTATION/REVIEW. |
| `docs/DECISIONS.md` | D-039, D-047, D-052..D-056, D-068..D-074 | Last entry D-074 (l.1057). Numbering assumption in §6. |
| `docs/RESEARCH_NOTES.md` | §10, §11 | §10.3 (1-α)^k analysis, §10.4 terminal-flag replay, DEV-008 findings (§11). |
| `docs/WEB_AGENT_EVALUATION.md` | full | Frozen evaluation only; "Limitations" l.121-125: online learning not evaluated. |
| `docs/README.md` | grep | l.149: agent document = "Q table and Dyna-Q model" (documented persistence). |
| `docs/MDP_DESIGN.md` | grep | l.292 R-11: Q-table persists per patient. |
| `backend/rl/dyna_q.py`, `backend/rl/q_learning.py` | full | §3.1. |
| `backend/training/model_b_runner.py`, `backend/training/runner.py` | relevant parts | Masks, D-052 flags, `make_streams`. |
| `scripts/pretrain_web_agent.py` | l.1-240 | Read-only. |
| `scripts/evaluate_web_agent.py` | l.1-175 | Definition of `appropriate` / `wrong_direction` (l.19-23, 123-133). |
| `experiments/mdp_validation.py` | l.1-290 + defs | Exact set kernel to reuse. |
| `experiments/analysis.py` | statistics part | `bootstrap_ci`, `paired_verdict`, `overall_verdict` to reuse. |
| `docs/js/rl.js`, `learner.js`, `session.js`, `data.js` (l.1-140), `main.js` (l.270-330, 655-667, 730-795), `model/model_a.js` (l.118-126) | yes | §3.2, §3.3. |
| `docs/tests/logic.test.mjs` | imports + Dyna-Q tests | Existing JS coverage (l.267-294, 789-800). |
| `firestore.rules` | full | Agents path rule (l.31-35). |
| `references/tsiakas_2015.pdf` | **not read** | Its N = 100 setting is cited here only through D-039 and RESEARCH_NOTES §10 (l.415-416); not re-verified by the Planner. |

## 2. Requirements

| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| RQ-1 | Dyna-Q combines direct learning with planning based on an internal model of states, actions and rewards. | spec §3.3 (l.59, 63) | Approved (spec) |
| RQ-2 | After each real interaction the algorithm performs "a number of planning steps" using previously acquired experience. **No value is given in the text.** | spec §4.5 (l.152) | Approved (spec); the value n = 100 is **Proposed/experimental** (D-039, D-047 item 2) |
| RQ-3 | The system uses Dyna-Q to learn continuously from user performance. | spec FR6 (l.170-171) | Approved (spec) |
| RQ-4 | ≥ 90 % appropriate difficulty adjustment when a change is required. | spec §4.9 IV (l.201) | Approved (spec); its operational definition (`evaluate_web_agent.py` l.19-23) is an **interpretation** (WEB_AGENT_EVALUATION finding 3) |
| RQ-5 | Simulation evaluation of the learning process, adaptation to performance, convergence toward a stable policy. | spec §4.10 (l.206) | Approved (spec) |
| RQ-6 | Audit direct RL, model learning, planning; full execution sequence. | TASK.md §1 | Owner brief |
| RQ-7 | Planning budgets {0, 1, 5, 10, 20, 50, 100}; learners Q-Learning / current Dyna-Q / experimental empirical-distribution Dyna-Q; fair real budgets; independent seeds; six profiles; deterministic, stochastic, changing environments; n = 0 ≡ Q-Learning under matched streams. | TASK.md §4 | Owner brief |
| RQ-8 | Metrics of TASK.md §5. | TASK.md §5 | Owner brief |
| RQ-9 | Do not assume more planning is better or that Dyna-Q beats Q-Learning; find out whether n = 100 is justified. | TASK.md §6 | Owner brief |
| RQ-10 | Q-table and Dyna-Q model correctly serialised, restored, isolated between patients, arms and sessions; local node tests with an in-memory Firestore fake; never live Firebase. | TASK.md "Persistence checks" | Owner brief |
| RQ-11 | No default changes (n, model kind, prior, reward); no prior regeneration; opt-in experiments; no live Firebase; preserve frontend design; do not weaken tests; no selective results; Proposed decisions with next free D-number. | TASK.md "Scope", "Restrictions" | Owner brief |
| RQ-12 | Separate exploration and planning streams; n = 0 equals Q-Learning. | D-039 | Proposed (implemented) |
| RQ-13 | Model B + online Dyna-Q per patient arm, initialised from the prior; ε = 0.05 online. | D-047 items 2, 4 | Proposed |
| RQ-14 | Completed session bootstraps (truncated) in pre-training and online. | D-052 | Proposed |
| RQ-15 | Prior = mean Q of five agents (seeds 2026, 11, 12, 13, 14), 30 000 sessions each; guards at run time. | D-056, D-048, D-055 | Proposed |
| RQ-16 | Agent document per arm stores Q table and Dyna-Q model. | `docs/README.md` l.149; `rl.js` l.121-138; D-047 item 4 | Documented behaviour (Proposed design) |
| RQ-17 | A stored agent that could not be read is never overwritten (S-01). | `session.js` l.113-128; INT-001W | Implemented, reviewed |

## 3. Current state of the code (Dyna-Q as implemented)

### 3.1 Python (`backend/rl/dyna_q.py`, `backend/rl/q_learning.py`)

**Execution sequence of one real step** (`DynaQAgent.learn`, dyna_q.py l.126-160):

1. *Act* (outside the agent): `select_action(s, mask)` (q_learning.py l.259-283). Draw order: `u = rng.random()` always; if `u < ε` one uniform draw over allowed actions; else the greedy allowed action with one draw only on ties. Uses the **exploration** generator only.
2. *Observe* (runner): `model_b_runner.py` l.135-157 plays the set, computes reward, the next Model B index and the next mask with `selection_mask(..., config.mask_mode)` (default `MaskMode.PERMITTED`, runner.py l.55-59, 242-263).
3. *Direct RL*: `super().learn(...)` (dyna_q.py l.139 → q_learning.py l.370-384): validates all arguments first, then one TD update (l.342-368) with `y = r` if terminal, else `y = r + γ·max_{a'∈M(s')} Q(s',a')` (l.306-340); increments `update_counts[s,a]` and `real_steps`.
4. *Model update* (dyna_q.py l.141-157): `ModelOutcome(r, s', mask', terminal, truncated)` (l.68-76). The mask is **copied and frozen** (`setflags(write=False)`, l.147-148); `None` if terminal. New pair → appended to `_observed_pairs` (first-observation order, l.151-153). LAST_OBSERVATION → **overwrites** (l.154-155). ALL_OUTCOMES → appends (l.156-157).
5. *Planning* (`plan(n)`, l.193-205): `n` iterations; each draws `i = planning_rng.integers(m)` with m = number of observed pairs (uniform over **pairs**, l.203), then `plan_pair` (l.162-191): LAST_OBSERVATION uses the stored outcome with **no draw** (l.175-176); ALL_OUTCOMES draws `j = planning_rng.integers(#outcomes)` (l.180) = empirical distribution. The update is the inherited `update` (same TD rule, stored mask, stored flags). `planning_updates += 1` (l.190).

**Model representation.** `dict[(s,a)] → list[ModelOutcome]`; one element for LAST_OBSERVATION; all for ALL_OUTCOMES (memory O(real steps)).
**Terminal / truncated.** Stored verbatim; terminal outcome has `next_mask = None`; truncated (D-052 completed session, `model_b_runner.py` l.152-166) stores the mask of s' and bootstraps in planning.
**RNG streams.** Exploration = `exploration_rng`; planning = a **separate** `planning_rng`, required to be a different object (dyna_q.py l.94-97). `make_streams(seed)` = `SeedSequence(seed).spawn(3)` → patient, exploration, planning (runner.py l.212-227).
**Unobserved pairs.** Never planned (`plan_pair` raises `KeyError`, l.172-174); their Q keeps its initial value (Q0, or the loaded table).
**Invalid pairs.** Never observed if the runner only executes permitted actions, so never planned; `plan_pair` validates indices (l.170-171). Planning targets use the **stored** mask of s', i.e. the mask the runner passed at observation time.
**Empty model.** `plan(steps>0)` raises (l.199-200); unreachable from `learn` because the pair is stored first.
**Persistence.** Python has **no model serialisation**. `load_q_table` (q_learning.py l.202-210) replaces Q only. Pre-training (`pretrain_web_agent.py` l.163-170) trains with `make_streams(SEED)`; `train_ensemble` (l.211-229) averages five Q-tables into a fresh agent (l.221-226) and **discards all models**; the exported prior contains `q` but no `model` (grep of `docs/js/model/dyna_q_prior.json`: keys `nStates`, `nActions`, per-seed `realSteps`/`planningUpdates`, no `model`).

### 3.2 JavaScript (`docs/js/rl.js`, `learner.js`, `session.js`, `main.js`, `data.js`)

**Agent** (`rl.js`): `key(s,a) = s*1000 + a` (l.19). Constructor copies Q rows (`Float64Array.from`, l.35), so the prior object is not aliased; `model = Map`, `observedPairs = []` (l.37-38); one `random` source, default `Math.random` (l.34).
**Sequence** (`learn`, l.93-101): `update` (l.83-90, TD target l.72-80) → `realSteps += 1` → outcome `{r, s2, mask2 (slice copy, null if terminal), terminal, truncated}` → new pair appended → `model.set` **overwrite** (LAST_OBSERVATION only; `modelKind` in `model_a.js` l.123 is informational, `rl.js` has no other kind) → `plan(planningSteps)`.
**Planning** (l.104-119): `observedPairs[floor(random()*m)]`, then `planPair` → `update` with stored outcome. **Exploration and planning share one `random`** (l.48, 53-59, 116).
**Validation**: mask shape/non-empty (l.43-46); terminal∧truncated (l.73); finite result (l.87). No index range checks, no reward type checks (Python validates all, q_learning.py l.234-255, 322-330).
**Online use** (`learner.js`): `AGENT_SETTINGS` n = 100, α 0.1, γ 0.9 (l.61-68; `model_a.js` l.118-126). `makeAgent(saved, prior, random)` (l.78-83): if `saved.q` is an array of length 180·7 → `DynaQAgent.fromJSON` (Q **and model** restored); else a fresh agent from `prior.q` with an **empty model**. `SessionLearner._learnPending` (l.117-128): D-052 flags (l.120-121); next mask = `permittedMask(nextDifficulty, accuracy)` with both guards (l.124, 55-59), so online **targets and planning use the permitted (guarded) mask**; ε = 0.05 constant (l.107; no decay).
**Build / persist / reset** (`main.js`, `session.js`, `data.js`):
- `beginSession` → `prepareLearner(side)` (main.js l.288, 315-326): prior fetched once and cached in `state.prior` (l.317); `loadSavedAgent(() => data.loadAgent(side))` (session.js l.118-124); `makeAgent(saved, state.prior)` **without a random argument → `Math.random`** (main.js l.320).
- `data.loadAgent(side, uid = currentUid())` reads `users/{uid}/agents/{side}` (data.js l.132-135); `data.saveAgent(side, json)` writes `{...json, side, updatedAt}` to `users/{currentUid()}/agents/{side}` (l.136-137) — the uid is read **at save time**.
- `finishSession` (main.js l.778-786): `agentToSave(ses)` (session.js l.127-128) returns `agent.toJSON()` unless the load failed (S-01) or there is no learner; nothing is saved when no set was done (main.js l.745).
- `toJSON` (rl.js l.126-138): `v: 1`, Q flattened and **rounded to 1e-6**, model flattened as 6-tuples `[s, a, r, s2, maskBits (−1 = null), flags (1 terminal | 2 truncated)]` (Firestore has no nested arrays), counters. `fromJSON` (l.140-152): **no validation** of `v`, Q values, indices, duplicate pairs or trailing elements.
- Consequences: the model **persists across sessions** (documented, docs/README.md l.149) and is **reset to empty** only (a) for a new arm/patient, (b) when the stored Q has the wrong length (silent fallback to the prior, then the stored document is overwritten at session end), (c) when the read fails (in memory only; not saved, S-01).
- `endSet` (main.js l.662-667) calls `closeSet` without try/catch; a learning exception would escape there (relevant to corrupt documents, C-9).
- Firestore rules: agents are written only by their owner, `side ∈ {left, right}` (firestore.rules l.31-35). The rules are **not testable without the emulator** (§5 R-6).

### 3.3 Pre-training vs online

| Aspect | Pre-training (`pretrain_web_agent.py`) | Online app (`learner.js`, `main.js`) |
|---|---|---|
| Start | Q0 = 0, empty model | prior Q (mean of 5), **empty model** in the first session; persisted model afterwards |
| Real steps | 30 000 sessions × ≈4 per seed (l.67), 5 seeds (l.70) | ≈4 per session per arm |
| n, model | 100, LAST_OBSERVATION (l.71, 167) | 100, LAST_OBSERVATION (`model_a.js` l.122-123) |
| ε | 0.9·0.9999^k, decayed per completed session | 0.05 constant |
| Mask in targets/planning | gate without guards = valid within bounds (l.207 `guard=False`) | permitted with both guards (`learner.js` l.124) — F-8 |
| Patients | six profiles round robin, courses of 20 (l.85, 174-192) | one real patient per arm |
| RNG | `make_streams(seed)`: separate exploration and planning | single `Math.random` |
| Model at the end | discarded (ensemble averages Q only) | saved with Q |

### 3.4 Python vs JS difference table

| # | Item | Python (file:line) | JS (file:line) | Consequence / test |
|---|---|---|---|---|
| X-1 | RNG streams | exploration and planning separate (dyna_q.py l.94-99; runner.py l.212-227) | one `random` (rl.js l.34, 48, 116) | Paths agree only with n = 0 and no ties (ALG-001A T5). Characterise (C-8). |
| X-2 | Integer draw | `Generator.integers(m)` | `floor(random()*m)` | Different streams; not comparable draw-by-draw. |
| X-3 | Model kinds | LAST_OBSERVATION, ALL_OUTCOMES (l.45-49) | last observation only (rl.js l.99) | JS cannot run the alternative; out of scope to add. |
| X-4 | Argument validation | full, before any change (q_learning.py l.234-255, 322-336) | mask only + non-finite result (rl.js l.43-46, 73, 87) | Corrupt input behaves differently (C-9). |
| X-5 | Stored mask | copy, read-only (l.147-148) | `slice()` copy (rl.js l.96) | Aliasing test both sides (C-2). |
| X-6 | Counters | `update_counts`, `real_steps`, `planning_updates` | `realSteps`, `planningUpdates` (persisted) | Counts only. |
| X-7 | ε | schedule with decay (q_learning.py l.66-98) | constant argument (learner.js l.107) | Intended difference (D-047 item 4). |
| X-8 | Persistence | none for the model; `load_q_table` for Q | `toJSON`/`fromJSON` with Q rounded to 1e-6 and the model (rl.js l.126-152) | P-tests; rounding bound C-11. |
| X-9 | Bootstrap mask | as passed by the runner (pre-training: valid) | permitted with guards (learner.js l.124) | F-8; C-2. |
| X-10 | TD target, terminal/truncated, masked max, tie-breaking of greedy | q_learning.py l.285-340 | rl.js l.63-80 | Identical (golden trace `logic.test.mjs` l.267-276; ALG-001A T5). |

### 3.5 Existing coverage to reuse, not duplicate

- `tests/test_reference_mdp_learning.py`: R1 (deterministic, n = 0 ≡ Q-Learning bit for bit for both kinds, l.172; planning needs fewer real steps, l.182), R2 (stochastic; last-observation error 1.2438 vs ALL_OUTCOMES 0.2815 at seed 1), R4.
- ALG-001A review tests: `test_planning_on_a_single_observed_pair_leaves_weight_0_9_power_n_plus_1_on_the_old_value` (m = 1 only), Python↔JS session cross-check (`tests/review/alg001a_session_crosscheck.mjs`).
- `docs/tests/logic.test.mjs`: golden Dyna-Q trace (l.267), toJSON/fromJSON on a 4-state agent (l.278-286), S-01 (l.789-800).
- ALG-002 (`workflow/tasks/ALG-002/PLAN.md`): Bellman oracle, ε/tie-breaking, masks, accidental resets (§5.9), and the
  agent-level persistence round trips of §5.8 (Python `load_q_table`; JS `toJSON`/`fromJSON` incl. the model rows,
  idempotency, wrong-length `makeAgent`, null/NaN in `fromJSON`). ALG-003 must not repeat those; it covers planning,
  the model's semantics, and the **session- and Firestore-level** path (`data.js` → `makeAgent` → `SessionLearner` →
  save), which ALG-002 does not exercise. Revision 1 note: an earlier draft of this section was written before the ALG-002
  plan existed; it has been aligned (see P-1, P-2, P-8, C-9, C-10, DR-3).

## 4. Design and implementation steps

### 4.1 Candidate defects and risks (each decided by a planned test)

Verdict labels (as Part 1): **IMPLEMENTATION BUG**, **MODELLING LIMITATION**, **DOC INCONSISTENCY**,
or **refuted**. "Characterised" = behaviour pinned by a test and reported; a change needs a decision.

| ID | Candidate | Hypothesis to test | Planned test (file → name) | Fix policy |
|---|---|---|---|---|
| C-1 | R-6 overwrite of the prior online | After one real step with an empty model, the weight left on the old Q of that pair is exactly (1-α)^(n+1); with m observed pairs and a fixed target it is (1-α)^(1+K), K = number of planning draws of the pair, K ~ Bin(n, 1/m) | Python `tests/test_dyna_q_validation.py::test_planning_weight_on_old_value_matches_replayed_draw_count` (terminal outcomes so the target is fixed; K reconstructed from a clone of `planning_rng`; m ∈ {1, 2, 5, 10}, n ∈ budgets) and `::test_expected_weight_matches_binomial_formula` (Monte Carlo over 2000 planning seeds, 4σ); JS `docs/tests/dyna_validation.test.mjs` same identity with a scripted `random` | MODELLING LIMITATION (design). No default change; options → D-084 |
| C-2 | Planning with the permitted vs valid mask | (a) The planning target of a pair equals the direct target for the same stored outcome (same mask); (b) the stored mask equals `selection_mask(s')` recomputed from s' (mask is a function of the Model B state, D-072); (c) mutating the caller's mask after `learn` does not change the model | Python `::test_planning_target_uses_the_stored_mask`, `::test_stored_mask_is_a_function_of_the_next_state_under_the_guarded_gate` (seeded runs, six profiles), `::test_model_mask_is_not_aliased`; JS same (a) and (c); static: `experiments/dyna_validation.py` reports per state V_valid − V_permitted of the prior | Expected: refuted as a planning bug; the valid/permitted mismatch is F-8 (pre-training vs run time), reported, not fixed here |
| C-3 | Repeated planning on a single observation | With m = 1 all n updates hit the same pair; with m pairs the updates per pair per real step are Bin(n, 1/m) | Python `::test_planning_draw_counts_per_pair_are_uniform` (chi-square, α = 1e-4, 20 000 draws) | Characterised |
| C-4 | Effective learning rate for large n | α_eff(n, m) = 1 − (1−α)(1−α/m)^n for a fixed target; ≈ 1 for small m and large n | covered by the C-1 tests; table in Part 3 | Characterised (RESEARCH_NOTES §10.3 extended from m = 1 to m pairs) |
| C-5 | n = 0 vs Q-Learning under matched streams | With `make_streams(seed)`, `run_episode_model_b` gives bit-identical Q, update counts, logs and exploration-RNG state for Q-Learning and Dyna-Q n = 0 (LAST, ALL, empirical); the planning-RNG state is untouched | Python `::test_dyna_n0_equals_q_learning_at_runner_level` (six profiles × 3 seeds × 50 sessions, guarded and unguarded gate, D-052 on) | Refute, or fix as a bug |
| C-6 | Terminal / truncated storage and replay | Terminal outcomes stored without a mask and replayed with y = r; truncated (D-052) stored with the mask and replayed with a bootstrap; one pair can hold both kinds over time | Python `::test_terminal_and_truncated_outcomes_replay_with_the_right_target` (both kinds + empirical); JS same | Refute, or fix |
| C-7 | Last-observation replay of a non-Markov flag / outcome (RESEARCH_NOTES §10.4, ALG-001 R2) | The last-observation model's outcome distribution is a point mass, so its expected TV to the true kernel is 1 − Σ_c p_c²; the empirical model's TV → 0 | E6 (§4.3) and `tests/test_dyna_validation_experiment.py::test_last_observation_expected_tv_matches_formula` | MODELLING LIMITATION, measured |
| C-8 | JS single RNG stream | In JS each `learn` with n > 0 consumes exactly n `random()` values for planning, shifting the exploration sequence; Python's exploration stream is unaffected by n | JS `planning consumes n random draws`; Python `::test_exploration_stream_is_independent_of_planning` | Characterised (intended), documented |
| C-9 | Corrupt stored agent: invalid values (extends ALG-002 C-10, which pins only the agent-level null → 0 / NaN → NaN behaviour) | `fromJSON` accepts null/NaN/string Q values, out-of-range model indices, duplicate pairs and trailing elements. ALG-003 adds the **session-level consequences**. Hypotheses: NaN Q → `selectAction` returns `undefined` → `afterSet` throws at `ACTIONS[undefined]` → escapes `endSet` (main.js l.662-667); duplicate model pairs → duplicated `observedPairs` (biased sampling); out-of-range s → TypeError at the first planning step | JS `docs/tests/persistence.test.mjs` corrupt-document matrix (P-8) | If confirmed: IMPLEMENTATION BUG (robustness). Fix only after **DR-3** |
| C-10 | Corrupt stored agent: wrong Q length (the `makeAgent` fallback itself is ALG-002 C-10) | ALG-003 adds: the corrupt document is **overwritten** at the end of the session through the real `data.saveAgent` (`agentLoadFailed` false); S-01 does not cover this | P-8 | Characterised; any behaviour change only after **DR-3** |
| C-11 | Q rounding on save (1e-6) | After a round trip `|ΔQ| ≤ 5e-7`; later identical updates never enlarge the difference (non-expansive update). The ≤ 5e-7 bound and idempotency are ALG-002 §5.8 | JS P-2 (continuation only) | Characterised |
| C-12 | uid read at save time | `saveAgent` writes to `currentUid()` at save time, not to the uid the agent was loaded for; a user switch between load and save would write one patient's agent into another's document | JS P-12 with the fake auth | Characterised; severity assessed in Part 3 (no known UI path; the rules check only the writer's own uid, so they would not block it) |
| C-13 | No model exported with the prior | The first online session always starts with an empty model (root of R-6) | Python `::test_prior_has_no_model` (read-only) + JS P-6 | Documented; option in D-084 |
| C-14 | Unobserved pairs | Planning never changes a never-observed pair: online, every unobserved pair keeps its **prior** value exactly | Python and JS `unobserved pairs keep the prior exactly` after one app-like session with n = 100 | Refute, or fix |
| C-15 | Interaction with exploration (Python) | Planning never draws from the exploration generator | Python `::test_exploration_stream_is_independent_of_planning` (generator state compared) | Refute, or fix |
| C-16 | Sampling population | Uniform over observed **pairs** (Tsiakas wording, RESEARCH_NOTES §10.5), not state-then-action (Sutton and Barto) | covered by C-3 | Documented difference, no change |

### 4.2 Expected mathematical behaviour (invariants asserted by the tests)

Notation: α = 0.1, γ = 0.9 (experimental values of `spec_example_config`; the spec's own values are images at
l.146/149 that are not in the extracted text), n = planning steps, m = number of observed pairs after the
model update of the current real step.

1. **Same TD rule.** Each planning update is `Q(s,a) ← Q(s,a) + α (y − Q(s,a))` with `y = r` (terminal) or
   `y = r + γ max_{a'∈M̂(s')} Q(s',a')`, where (r, s', M̂, flags) is a stored outcome.
2. **Draw counts.** m is fixed during planning (the model update comes first); draws are i.i.d. uniform over
   m pairs, so K_(s,a) ~ Binomial(n, 1/m).
3. **Fixed-target contraction.** If y is constant during the step (terminal outcome, or values of s'
   unchanged), `Q_after − y = (1−α)^{1+K} (Q_before − y)` up to float rounding (relative tolerance 1e-12).
   So `E[weight on Q_before] = (1−α)(1−α/m)^n`. Planner's arithmetic, **to be verified by the tests**:
   n = 100 gives ≈ 2.39e-5 for m = 1 (ALG-001A T4 measured 2.391e-05), ≈ 0.329 for m = 10, ≈ 0.737 for m = 50.
4. **n = 0.** No planning draw; bit-identical to `QLearningAgent` with the same exploration stream (D-039).
5. **Unobserved pairs** keep their initial value exactly (Q0 or the loaded prior), for any n.
6. **Model content.** LAST_OBSERVATION holds the latest outcome. Empirical: P(draw o | s,a) = N(s,a,o)/N(s,a).
7. **Last-observation prediction error.** For a stationary pair with outcome distribution p,
   `E[TV(δ_last, p)] = 1 − Σ_c p_c²`; the empirical model's TV is O(N^{-1/2}).
8. **Non-expansive update.** If `max|Q_A − Q_B| ≤ e` and both get identical inputs, one update keeps the
   difference ≤ e (convex combination of Q and r + γ·max, γ ≤ 1). Used for C-11.
9. **Safety.** The executed action is always in the gate's permitted set; with the guarded gate no harder
   action follows accuracy < 0.6 and no easier action follows accuracy ≥ 0.9 ([SIM] thresholds, D-048,
   D-055). Counts must be 0 in every run.
10. **Edge cases:** `plan(0)` draws nothing; `plan(k>0)` on an empty model raises; `plan_pair` on an
    unobserved pair raises `KeyError`; a terminal outcome stores no mask, a truncated one does; a pair that
    is first terminal and later continuing (and the reverse); identical outcomes merge in the empirical counts;
    m changes only between real steps.

### 4.3 Experimental design (pre-registered)

All experiments live in an **opt-in** module `experiments/dyna_validation.py` (CLI:
`.venv\Scripts\python.exe -m experiments.dyna_validation --seed 2026 --out-dir results/alg003 [--pilot]`),
with the experimental learner in `experiments/empirical_dyna.py`. Nothing in `backend/` imports them (D-043
pattern). Outputs in `results/alg003/` (git-ignored): `dyna_validation.json` (all per-replicate values, config,
seeds, timings, applied reductions), `summary.md`, `*.csv`, `*.svg` (via `experiments.svg_plot`).

The protocol below is fixed **before any run**. The Developer copies it into `ALGORITHM_AUDIT.md` Part 3
("Pre-registration") before the full run, and IMPLEMENTATION.md records that order. Any deviation is reported
as a deviation, with its reason.

#### 4.3.1 Learners

| Key | Learner | Notes |
|---|---|---|
| `ql` | `QLearningAgent` | the n = 0 reference |
| `last_n{n}` | `DynaQAgent`, LAST_OBSERVATION, n ∈ {1, 5, 10, 20, 50, 100} | the current implementation; n = 100 is deployed |
| `emp_n{n}` | `EmpiricalDynaQAgent` (new, `experiments/empirical_dyna.py`), n ∈ {1, 5, 10, 20, 50, 100} | counts per (s, a) → outcome key, see below |
| `last_n0`, `emp_n0` | n = 0 | only in the equivalence tests and E1 (must equal `ql`); not repeated in the large grids |

**Empirical-distribution model** (`EmpiricalDynaQAgent(QLearningAgent)`): per observed pair an insertion-ordered
dict `outcome_key → count`, key = `(r, s', terminal, truncated)` with r as the exact float, plus one read-only
mask of s' per key (the mask is a function of s', C-2b). Planning: `i = planning_rng.integers(m)` for the pair
(as `DynaQAgent`), then `j = planning_rng.integers(N(s,a))`; the outcome is the key whose cumulative-count
interval contains j (keys in first-observation order). Fixed, documented draw order. Tests: counts; the draw
distribution equals counts / N (chi-square); **with all outcomes distinct it is bit-identical to
`DynaQAgent(ALL_OUTCOMES)` under the same streams**; memory = number of distinct keys. Simulator rewards are
continuous, so on the simulator this learner is expected to behave like ALL_OUTCOMES; Part 3 must say so. A
"mean-reward" variant (key without r, running mean of r) is DR-2; by default it runs **only in E1** as a
secondary arm `empmean_n{n}`.

#### 4.3.2 Environments

| ID | Environment | Why | Exact reference |
|---|---|---|---|
| ENV-D | R1 deterministic reference MDP (same definition as `tests/test_reference_mdp_learning.py::_r1_model`; a test asserts the copy reproduces the action gap 0.375) | sample efficiency where the last-observation model is exact | Q* by value iteration |
| ENV-S | R2 stochastic reference MDP (same definition; gap 1.2606 asserted) | model bias | Q* by value iteration |
| ENV-C | R2 with its outcome probabilities swapped at real step T/2 | adaptation with an exact target before and after | Q* of both phases |
| SIM-B | project simulator, Model B, pre-training protocol of `pretrain_web_agent.py` (spec reward, courses of 20, six profiles round robin, D-052 on, unguarded training gate as l.207), reduced real budget | learning on the real problem | exact set kernel for E6 |
| SIM-SW | online from the prior, guarded gate, ε = 0.05, D-052; one patient course with a **profile switch** at session 20 (limited → advanced and advanced → limited; 40 sessions) | adaptation to a change | — |
| SIM-GI | as SIM-SW with `gradually_improving` for 40 sessions (capacity grows with the session index) | slow drift | — |

The six profiles are the `[SIM]` profiles of `backend/simulation/profiles.py`, unchanged. If ALG-002 has by then
created a shared reference-MDP module that reproduces R1/R2 exactly, import it instead of copying (never edit
ALG-002 files).

#### 4.3.3 Experiments

**E0 timing pilot.** One seed, every learner, 10 % of each budget; wall time per real step per (learner, n);
projection of the full run → `results/alg003/pilot.json`.

**E1 reference MDPs (ENV-D, ENV-S, ENV-C).**
- E1a *paired data stream*: behaviour ε = 1 (uniform over allowed actions), environment from its own
  generator. Under ε = 1 every learner draws exploration identically, so all learners of a seed see the
  **same real transition sequence** (exact pairing). Checkpoints T ∈ {100, 300, 1000, 3000} real steps.
  Metrics: max and RMS |Q − Q*| over valid pairs; greedy agreement with π* (equivalent optimal actions count
  as agreement); first checkpoint from which agreement stays 1.
- E1b *on-policy*: ε = 0.1 constant, episodic; cumulative reward per real step and the same Q metrics (paths
  diverge; pairing partial, stated).
- ENV-C: errors against the **current** phase's Q*; adaptation = real steps after the switch until RMS error
  is back below its value at T/2 ("not within budget" otherwise).
- 10 independent seeds per environment (`SeedSequence(2026, spawn_key=(1, env, seed))`).

**E2 simulator learning (SIM-B).**
- Budget = agent real steps; training stops at the first session boundary at or after each checkpoint
  B ∈ {1000, 3000, 10000}; the overshoot (≤ 4 steps) is recorded. Identical patient-stream seeds for every
  learner (paths diverge after the first different action; pairing is by seed only, RESEARCH_NOTES §10.5).
- At each checkpoint a **frozen greedy evaluation** with the **guarded** gate (as the app) on new patients
  (separate seed family), courses of 20 sessions, 60 sessions per profile (3 patients × 20).
- Metrics per profile and pooled: completion; `appropriate` and `wrong_direction` exactly as
  `scripts/evaluate_web_agent.py` l.123-133 (accuracy None or < 0.6 → easier needed; ≥ 0.9 → harder needed);
  mean difficulty index D (`experiments.analysis.difficulty_index`); **time in the challenge band** = share of
  sets 2..N with target accuracy in [0.6, 0.9) (the D-050 band, [SIM]); **difficulty progression** = mean D per
  session index 0..19 of the course; safety violations (§4.2 item 9).
- Training side: cumulative reward; online completion during training (per 500 real steps); convergence =
  share of visited states whose greedy action changed between consecutive checkpoints, and ‖ΔQ‖ between them;
  wall and CPU time per real step.
- 10 seeds.
- Optional long cell (only if the pilot projects the whole run ≤ 25 min with it): B = 30000 for `ql`,
  `last_n10`, `last_n100`, `emp_n10`, `emp_n100`, 5 seeds.

**E3 changing patient (SIM-SW, SIM-GI).** Committed prior (read-only, `load_q_table`), empty model, guarded gate,
ε = 0.05 constant (`EpsilonSchedule(0.05, 1.0)`), D-052, model kept across sessions (as the app). Learners `ql`,
`last_n{1..100}`, `emp_n{1..100}`; 20 patients (independent seeds) per scenario. Per session (online, as
experienced, exploration included): completion, appropriate, wrong direction, D, time in band. **Adaptation
speed** = sessions after the switch until the 3-session rolling mean of D first reaches 90 % of the change
between the pre-switch mean (sessions 15-19) and the post-switch plateau (sessions 35-39); "not adapted" if never.
SIM-GI: slope of D over sessions (descriptive).

**E4 online from the prior (the app setting).** Same start as E3; per profile 30 patients × one course of
20 sessions; checkpoints k ∈ {1, 5, 20}. Extra arm `last_n100_reset`: model emptied at every session start
("does persisting the model matter"). Metrics:
- online during the k sessions: completion, appropriate, wrong direction, D, time in band;
- **retention of the prior**: share of states whose greedy action over the permitted mask is unchanged,
  (i) all 180 states, (ii) states visited online; mean and max |ΔQ| on executed pairs; greedy flips
  (repeats the ALG-001A T4 protocol as a consistency check, not an exact match);
- **improvement**: frozen guarded evaluation of Q_k vs the unchanged prior on the same fresh patients of the
  same profile (paired by evaluation seed), 20 sessions each: Δ of every metric.

**E5 outlier sensitivity.** Base agents: (a) prior + model from one normal session, (b) prior with an empty model,
(c) the E2 agent of seed 1 at the largest checkpoint, for each learner. Set 1 of the next session is played and
its decision taken normally; then two **twins** are made with `copy.deepcopy` (agent and every generator). The
*control* twin learns the real observation; the *outlier* twin an injected one: (O1) quit with 0 repetitions
(terminal), (O2) a completed set with 0 hits (continue, next p = LOW). Rewards come from `reward_for_step` with the
pre-training reward config (no invented numbers). For every n: ΔQ(s,a), ‖Q_out − Q_ctl‖∞ and ‖·‖₁, number of
states whose greedy action differs; then both twins continue with identical inputs for r ∈ {1, 5} normal
sessions and the metrics are recomputed (persistence). 10 seeds × 6 profiles.

**E6 model prediction error.** Controlled data, not the agents' trajectories: per profile a fresh patient per
session (session index 0, stationary kernel), KEEP at each difficulty of `mdp_validation.REPORTED_DIFFICULTIES`,
5 sets. Transitions of ((d, p_t), KEEP) go to a last-observation model and to the empirical model (n = 0; only the
model content matters). Exact target over c ∈ {QUIT, LOW, MEDIUM, HIGH} × {continue, truncated}, the
visit-weighted mixture over set positions t = 1..4, computed with `exact_session_outcomes` and `capacity_nodes`:

    P(c | d, L) = Σ_t Σ_i w_i R_t(C_i) P_t(L | C_i) P_{t+1}(c | C_i)  /  Σ_t Σ_i w_i R_t(C_i) P_t(L | C_i)

with R_t(C) = Π_{j<t} completion_j(C), P_t(L | C) = P(set t completed with level L | C), and "truncated" iff
t + 1 = 5 and the set is completed (D-052). After N ∈ {1, 5, 20, 100, 1000} observations: TV(model, target),
terminal-probability error, and the reward-model error against a Monte Carlo reference (10^5 draws, labelled
"measured"; the reward has no closed form). 10 seeds. Test-level checks: the target sums to 1 within 1e-12;
agrees with simulation within 4σ; mean last-observation TV agrees with 1 − Σ p_c² within 4σ.

**E7 safety** (inside E2-E5): executed-outside-permitted and guard-direction violation counts, expected 0; any
non-zero count is reported as a defect, never filtered.

**E8 cost**: wall and CPU time per real step per (learner, n) from E2 and E4, with the machine stated;
microbenchmark of `plan(100)` for m ∈ {1, 10, 100}.

#### 4.3.4 Statistics

- Replication unit: seed (E1, E2), patient (E3, E4), seed × profile (E5, E6).
- Mean and 95 % percentile bootstrap CI (`experiments.analysis.bootstrap_ci`, 2000 resamples, keyed generators
  `default_rng([seed, 99, experiment, cell...])`).
- Comparisons **paired** by seed/patient: CI of per-replicate differences → `paired_verdict`; across profiles
  `overall_verdict` (favourable if ≥ 4 of 6 profiles favourable and none unfavourable).
- No multiple-comparison correction (descriptive, as DEV-008); the number of comparisons is stated with the
  verdicts. Every cell is reported, including unfavourable and inconclusive ones.

#### 4.3.5 Primary metrics and hypotheses (decision rules fixed in advance)

Primary metrics: E1 RMS |Q − Q*| at T = 1000 plus agreement; E2 pooled **completion** and **appropriate** at the
largest checkpoint; E4 online completion and appropriate over k = 20, and retention (i) at k = 1. All else secondary.

| H | Statement | Decision rule |
|---|---|---|
| H1 | On ENV-D, planning improves sample efficiency | Supported if for every n ≥ 5 the paired CI of (RMS_ql − RMS_last_n) at T = 1000 is > 0; refuted if any is < 0 |
| H2 | On ENV-S, the last-observation model harms Q accuracy relative to Q-Learning and to the empirical model | Supported if for every n ≥ 10, CI(RMS_last − RMS_ql) > 0 and CI(RMS_last − RMS_emp) > 0 at T = 3000 |
| H3 | On SIM-B, planning improves the learned policy | Per n: `overall_verdict` of (last_n − ql) on each primary; "improves" if favourable on ≥ 1 and unfavourable on none |
| H4 | Dyna-Q beats Q-Learning under fair conditions | As H3 for the best n of each family, **chosen on E2 seeds 1-5 and confirmed on seeds 6-10** (no choosing and testing on the same data); with fewer than 10 seeds after a reduction, reported as exploratory |
| H5 | The empirical model improves on last-observation | Per n, `overall_verdict` of (emp_n − last_n) on the E2 and E4 primaries |
| H6 | Online planning erodes the prior (R-6) | Confirmed if the paired CI of retention(i) at k = 1 for (last_n100 − ql) is < 0 |
| H7 | Larger n adapts faster after a switch | Supported if sessions-to-adapt decrease with n for last (Spearman ρ, bootstrap CI < 0); emp reported separately |
| H8 | Larger n is more sensitive to one outlier | Supported if ‖Q_out − Q_ctl‖∞ right after injection increases with n for last (ρ CI > 0); emp reported separately |
| **H0** | **"n = 100 is justified by the evidence."** | **Rejected** if any of: (a) in E2 last_n100 is unfavourable vs ql on a primary; (b) in E2 some n < 100 is favourable vs last_n100 on one primary and not unfavourable on the other; (c) in E4 last_n100 is unfavourable vs ql on online completion or appropriate, or H6 is confirmed **and** E4 improvement for last_n100 is favourable on no primary. **Supported** if last_n100 is favourable vs ql on ≥ 1 E2 primary and ≥ 1 E4 primary and (a)-(c) all fail. Otherwise **not contradicted / inconclusive**. |

Best budget per condition (question 3): for each environment and learner family, the n with the best mean
primary metric plus the set of budgets whose paired CI against it is inconclusive ("indistinguishable from the
best"). No single winner is claimed when that set has more than one element.

#### 4.3.6 Compute budget and reduction rule

- Target: the full run (E1-E8, without E0) ≤ 30 min wall time on the owner's machine; at most 2 worker processes
  (as `evaluate_web_agent.py`); the pilot runs first.
- Planner's rough expectation (the pilot replaces it): planning dominates the cost; Σn over the budgets = 186
  planning updates per real step per planning family.
- **Reduction rule, applied in this order until the projection is ≤ 28 min:** (1) drop the optional E2 long
  cell; (2) E1 seeds 10 → 5; (3) E2 seeds 10 → 7; (4) E3/E4 patients 20/30 → 15/20; (5) E2 largest checkpoint
  10000 → 6000; (6) E2 seeds 7 → 5. Never below 5 seeds; never drop a planning budget, learner, profile or
  environment. Still above after (6): stop and report a blocker; no further cuts.
- Applied reductions and measured wall time go into `dyna_validation.json` and Part 3.
- No production code may be changed for speed.

### 4.4 Persistence and isolation test plan

**Substitute for the Firebase Emulator.** The emulator is unavailable (no firebase CLI, no `firebase.json`);
installing it is a new global tool and needs **[APPROVAL]** (DR-6). This task drives the **real** `docs/js/data.js`,
`session.js`, `learner.js` and `rl.js` against an **in-memory fake** of the three Firebase modules. That verifies the
app's serialisation, paths and isolation logic. It does **not** verify the Firestore SDK, its offline cache, or
`firestore.rules`.

**Mechanism.** `data.js` imports three `https://www.gstatic.com/firebasejs/10.12.2/...` URLs (l.21-30). Preferred: a
node module-customisation hook (`node:module` `register`, built in) in `docs/tests/fakes/register.mjs` + `hooks.mjs`
that resolves exactly those three specifiers to `docs/tests/fakes/firebase-{app,auth,firestore}.mjs` and **throws for
any other `http:`/`https:` specifier** (fail closed). Run: `node --import ./docs/tests/fakes/register.mjs
docs/tests/persistence.test.mjs`. The Developer records `node --version`. If `register` is unavailable, fallback: read
`data.js` as text, rewrite only the import specifiers to absolute `file:` URLs (fakes and the real local modules),
write it under `os.tmpdir()`, import that, and assert that every non-import line is byte-identical to the original.
Fakes live under `docs/tests/fakes/`, never `docs/js/` (the service-worker file-list test reads `docs/js`).

**Fake behaviour.** `initializeApp`, `initializeFirestore`, `getFirestore`, `persistentLocalCache`,
`persistentMultipleTabManager` return inert objects; `getAuth` exposes a settable `currentUser`; `doc`, `collection`,
`getDoc`, `setDoc`, `updateDoc`, `addDoc`, `getDocs`, `query`, `where`, `orderBy`, `writeBatch` work on a
`Map<path, object>`. Writes store a **deep clone** and reject what Firestore rejects (nested arrays, `undefined`);
this contract is documented in the fake. Reads return clones with `exists()`/`data()`. A call log records each
operation and path; an injectable failure makes `getDoc` throw. `globalThis.fetch` is replaced by a throwing stub; the
prior is passed from `readFileSync` (as `logic.test.mjs` l.296).

| ID | Test | Asserts |
|---|---|---|
| P-1 | Round trip via the real `data.saveAgent` / `data.loadAgent` / `makeAgent` (the agent-level `toJSON`/`fromJSON` checks are ALG-002 §5.8 and are not repeated) | the document survives the Firestore path: stored at `users/{uid}/agents/{side}`, extra fields `side`, `updatedAt` present in the store and ignored on load, and the restored agent equals one restored directly from `toJSON` (one equality, not a re-test of each field) |
| P-2 | Continuation equivalence (C-11; idempotency is ALG-002 §5.8) | in-memory agent vs saved/restored agent, same scripted transitions and same seeded `random`: max |ΔQ| ≤ 1e-6 after 50 further steps with n = 100 (non-expansive bound, §4.2 item 8) |
| P-3 | Isolation between patients | two fake users; A's save does not create or alter B's document; B starts from the prior with an empty model; A's document deep-equal before and after B's session |
| P-4 | Isolation between arms | right trained and saved; left without a document → prior + empty model; each arm's document unchanged by the other arm's session |
| P-5 | Prior immutability | after sessions on both arms of two users and a demo run, the cached prior is deep-equal to a fresh parse of `dyna_q_prior.json` |
| P-6 | Across sessions (documented, docs/README.md l.149) | session 1 of a new arm starts with an empty model and saves a non-empty one; session 2 restores exactly that model, can draw session-1 pairs in planning, counters continue; no reset between sessions |
| P-7 | Read failure (S-01) end to end | `getDoc` throws → `agentLoadFailed`; learner from the prior; **no** write to the agents path at the end |
| P-8 | Corrupt documents (C-9, C-10; session level, beyond ALG-002 §5.8) | matrix: wrong Q length; Q with null / NaN / string; model length not a multiple of 6; out-of-range s, a, s2; duplicate pairs; missing `model`; unknown `v`. For each: load behaviour, one session (does `afterSet` throw?), what is written at the end. Documented behaviour asserted; undocumented behaviour pinned as characterisation and reported |
| P-9 | No live Firebase | only the three mapped specifiers were resolved; no other remote specifier; `fetch` never called; the fake's call log is non-empty |
| P-10 | Firestore format | saved document has no nested arrays or `undefined`; a full model (every valid Model B pair) is below 1 MiB of JSON |
| P-11 | Mask encoding | all 127 non-empty 7-action masks and `null` round-trip through `maskBits`; flags round-trip |
| P-12 | uid at save time (C-12) | switching the fake `currentUser` between load and save writes to the new uid's path (characterisation) |
| P-13 | Rules text check (not an emulator test) | `firestore.rules` still limits agent writes to `isMe(uid)` and `side in ['left','right']`; labelled a static text check |

**Python persistence.**
- PY-1 `pickle` and `copy.deepcopy` round trip of `DynaQAgent` (both kinds) and `EmpiricalDynaQAgent` with both
  generators: original and copy, given identical inputs, stay bit-identical (Q, model, counters, generator states).
- PY-2 Prior: `docs/js/model/dyna_q_prior.json` read-only → `load_q_table` → `q_table` equal exactly; the JSON has no
  `model` (C-13); the bytes of every file in `docs/js/model/` are unchanged after the test.
- PY-3 Cross-language model state: a test helper (in `tests/`, not production) writes a Python model built from a
  scripted trace (terminal, truncated and continuing outcomes, several masks) in the JS 6-tuple format; a small node
  script restores it with `DynaQAgent.fromJSON` and applies the same explicit `planPair` sequence as Python;
  max |Q_py − Q_js| ≤ 1e-12. Skipped when node is missing.
- Q-table-only round trips (`load_q_table`, rounding of the prior export, rejects of shape/NaN/inf) belong to ALG-002
  §5.8 and are not repeated; PY-2 only adds the "no model in the prior" and byte-unchanged checks.

### 4.5 Implementation steps (in order)

1. Wait for the ALG-002 review verdict (TASK.md status history). Re-read the end of `docs/DECISIONS.md` and any
   ALG-002 test/experiment files (`workflow/tasks/ALG-002/PLAN.md` §4.6-equivalent file list, l.811-813); use only
   D-082..D-089 (§6).
2. Write the Python candidate-defect tests (§4.1) **against the unchanged code first**; record which pass and which
   fail. A failing test that reveals a real bug → minimal fix + the test as its regression (mutation evidence: the
   test fails on the old code). No other `backend/` change.
3. Implement `experiments/empirical_dyna.py` and its tests (AC-5).
4. Implement the JS tests (`docs/tests/dyna_validation.test.mjs`, `docs/tests/persistence.test.mjs`, fakes) and the
   pytest wrappers; run them on the unchanged `docs/js`. Record each C-9/C-10 result. **Stop and report to the
   Orchestrator** if C-9/C-10 are confirmed and DR-3 is unresolved; do not change `docs/js` without DR-3.
5. Implement `experiments/dyna_validation.py` with a `--pilot` and a reduced `--smoke` mode used by the tests.
6. Write the pre-registration (§4.3) into `ALGORITHM_AUDIT.md` Part 3 (subject to DR-5) **before** the full run.
7. Run E0, apply the reduction rule, run the full experiment once; never re-run with changed settings to obtain a
   different result. If a bug forces a rerun, report both runs and the reason.
8. Write Part 3 (§4.7), the Proposed decisions, the docs notes and the learning material; run the full Python suite
   and `node docs/tests/logic.test.mjs`.

### 4.6 Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `experiments/empirical_dyna.py` | new: `EmpiricalDynaQAgent` (opt-in, imports only stdlib, NumPy, `backend.rl.q_learning`) | developer |
| `experiments/dyna_validation.py` | new: opt-in CLI, E0-E8, reference MDPs (or import from ALG-002), exact pair target, metrics, statistics, outputs to `results/alg003/` | developer |
| `tests/test_dyna_q_validation.py` | new: C-1..C-6, C-8 (Python side), C-13..C-15, PY-1, PY-2 | developer |
| `tests/test_empirical_dyna.py` | new: AC-5 | developer |
| `tests/test_dyna_validation_experiment.py` | new: reference-MDP copies, exact target checks, metric definitions (incl. equality of the `appropriate` rule with `evaluate_web_agent.py` constants), safety counting, twin pairing, determinism, `--smoke` run and JSON schema | developer |
| `tests/test_alg003_web.py` | new: pytest wrappers that run the two node test files and the PY-3 node script; skipped without node | developer |
| `tests/test_cli_console_encoding.py` | add `dyna_validation` to the CLI list (as ALG-001 did for `mdp_validation`) | developer |
| `docs/tests/dyna_validation.test.mjs` | new: JS C-1, C-2(a,c), C-6, C-8, C-14 | developer |
| `docs/tests/persistence.test.mjs` | new: P-1..P-13 | developer |
| `docs/tests/fakes/{register,hooks,firebase-app,firebase-auth,firebase-firestore}.mjs` | new: fake Firebase and the fail-closed resolver | developer |
| `docs/tests/py3_model_import.mjs` (or under `tests/`) | new: PY-3 node side | developer |
| `docs/js/rl.js`, `docs/js/learner.js` | **only if DR-3 approves a fix**: input validation of stored agents; no other change, no design change | developer |
| `ALGORITHM_AUDIT.md` | Part 3 (pre-registration, results, findings, answers); status table row 3. Ownership to be confirmed (DR-5) | developer (if DR-5) |
| `docs/DECISIONS.md` | append Proposed D-082..D-086 (allocated range D-082..D-089, §6); an addendum note to ALG-002's D-078 item (b) only if C-9/C-10 add session-level evidence | developer |
| `docs/RESEARCH_NOTES.md` §10 | short note pointing to Part 3 (m-pair formula, measured results) | developer |
| `docs/WEB_AGENT_EVALUATION.md` | one note under "Limitations": the online learner is evaluated in ALGORITHM_AUDIT Part 3 | developer |
| `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` | entries (CLAUDE.md §7) | developer |
| `workflow/tasks/ALG-003/IMPLEMENTATION.md` | Cycle 1 report | developer |
| `tests/review/**`, `workflow/tasks/ALG-003/REVIEW.md` | independent tests and verdict | reviewer |
| **Must NOT change** | `backend/**` defaults (`DynaQConfig`, `spec_example_config`, profiles, reward, gate), `docs/js/model/*`, `docs/tests/golden/*`, `scripts/pretrain_web_agent.py`, `scripts/evaluate_web_agent.py`, `firestore.rules`, frontend HTML/CSS, ALG-002 / ALG-003E files | — |

### 4.7 Structure of `ALGORITHM_AUDIT.md` Part 3

3.1 Purpose and process · 3.2 Dyna-Q as implemented (Python, JS, difference table; from §3 of this plan, re-checked
against the code) · 3.3 Pre-registration (verbatim §4.3) · 3.4 Candidate defects and verdicts (C-1..C-16) ·
3.5 Exact results (weights, formula table α_eff(n, m)) · 3.6 Experiment results E1-E8 (tables with CIs, SVG links,
applied reductions, wall time) · 3.7 Persistence and isolation (P-1..P-13, PY-1..PY-3, emulator limitation) ·
3.8 Hypotheses and H0 verdict · 3.9 Answers to the five questions · 3.10 Limitations and decisions · 3.11 How to reproduce.

## 5. Risks and dependencies

- **R-1 ALG-002 coordination.** ALG-002 (`workflow/tasks/ALG-002/PLAN.md`) owns Q-Learning correctness, accidental
  resets (§5.9) and agent-level persistence (§5.8, incl. the JS model rows and the wrong-length / null / NaN load cases).
  ALG-003 starts after its review, reuses its reference environments (`experiments/q_learning_validation.py`) if they
  reproduce R1/R2 exactly, and does not repeat its tests. If ALG-002 finds a
  Q-Learning bug, ALG-003 results must use the fixed code (re-run the pilot).
- **R-2 ALG-003E overlap.** ALG-003E measures root causes of the frozen-evaluation numbers, including planning and
  pre-training vs run time. ALG-003 owns the Dyna-Q experiments; ALG-003E may cite them. Neither edits the other's files;
  output directories differ (`results/alg003` vs `results/alg003e`).
- **R-3 Compute.** Python planning updates are slow (validation on each call). Mitigated by the pilot and the
  pre-registered reduction rule; budgets are far below pre-training (≈ 120 000 real steps per seed), so E2 answers a
  **low-budget** question. Part 3 must say so and must not extrapolate to the deployed prior's training regime.
- **R-4 Pairing.** Only E1a and the E5 twins are exactly paired. E2-E4 are paired by seed only; stated with results.
- **R-5 Metric validity.** `appropriate` shares its thresholds with the rule baseline (WEB_AGENT_EVALUATION finding 3;
  ALG-003E examines this). ALG-003 uses it unchanged as one primary metric, labelled as an interpretation of §4.9 IV.
- **R-6 Fake vs real Firestore.** The fake cannot test the SDK, the offline cache, write ordering, or the rules. Any
  claim in Part 3 is limited to the app's own code paths.
- **R-7 Node version.** `module.register` needs a recent node; fallback defined in §4.4.
- **R-8 Non-stationarity and POMDP** (ALG-001A R-1..R-5, R-9). Model error on the simulator mixes model bias with
  aliasing; E6 isolates the model by using a controlled KEEP data stream and the exact kernel.
- **R-9 Reproducibility of the app.** The app uses `Math.random`; online behaviour is not reproducible per patient. The
  experiments use seeded Python agents with separate streams, which is a modelling choice (X-1), stated in Part 3.
- **R-10 Ownership of `ALGORITHM_AUDIT.md`** (root file) is not listed in the Developer's paths in CLAUDE.md §10 (DR-5).
- **R-11 Results are synthetic.** No statement about real patients or clinical suitability.

## 6. Decisions required (human approval)

**D-number allocation (central, from the Orchestrator).** ALG-001: D-068..D-076; ALG-002: D-077..D-081;
**ALG-003: D-082..D-089**; ALG-003E: D-090..D-097. This plan uses only D-082..D-086; D-087..D-089 stay spare for findings
that arise during implementation. No other number may be used by ALG-003. (Revision 1 note: an earlier draft assumed
D-081..D-086 before the central allocation; replaced.)

Proposed decision entries (all **Proposed**, none changes a default):
- **D-082** ALG-003 protocol: opt-in modules, pre-registered design, budgets, seeds, reduction rule.
- **D-083** Empirical-distribution Dyna-Q model as an isolated experimental alternative (not deployed).
- **D-084** Online overwrite of the prior (R-6/C-1/C-13): findings and options (fewer planning steps online; planning only
  on pairs with ≥ k observations; empirical model; exporting a model or counts with the prior). Decision deferred to the
  owner after the results.
- **D-085** In-memory Firebase fake with a fail-closed resolver as the test substitute for the emulator (test-only).
- **D-086** Recorded verdict on n = 100 (H0) and the best-budget table; any change of the deployed n is a separate, later
  default-change decision.
- Corrupt stored agents: **no new ALG-003 number**. The fix proposal is ALG-002's **D-078 item (b)**; if C-9/C-10 add
  session-level evidence (e.g. `afterSet` throws, the corrupt document is overwritten), the Developer appends a dated
  "ALG-003 note on D-078" (status unchanged), as ALG-001 did for D-047. If a distinct decision is needed it uses D-087.

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| DR-1 | Approve the pre-registered protocol (§4.3: budgets, learners, environments, seeds, primary metrics, hypotheses, H0 rule, 30-min cap, reduction rule) | approve / amend | Approve before implementation; any amendment before the pilot | mathematical |
| DR-2 | Empirical model key | (a) `(r, s', terminal, truncated)` as the brief says, mean-reward variant only in E1 (planned); (b) mean-reward variant also on the simulator; (c) only one variant | (a); (b) only if the pilot leaves budget | mathematical |
| DR-3 | If C-9/C-10 are confirmed: fix in `docs/js`? (Same question as ALG-002 Q-4 / D-078 item (b); decide once for both phases) | (a) validate the stored agent in `makeAgent`/`fromJSON`; an invalid document is treated like a read failure (prior in memory, **not overwritten**, warning); (b) validate and fall back to the prior, overwriting at the end (current C-10 behaviour made explicit); (c) characterise only, no code change | (a): it matches S-01's principle that a patient's stored agent is never silently replaced. Changes app behaviour, so it needs the owner | architectural |
| DR-4 | Is any `docs/js` change acceptable in Phase 3 apart from DR-3? | no / yes | No | architectural |
| DR-5 | May the Developer write `ALGORITHM_AUDIT.md` (root file, not in the Developer's listed paths)? | yes (as in Phase 1) / Orchestrator writes it | Confirm as in Phase 1 | process |
| DR-6 | Install the Firebase Emulator for rules and SDK tests? | no (fake only, planned) / yes ([APPROVAL]: new global tool) | No for Phase 3; list as Deferred | architectural (new tool) |
| DR-7 | Definitions used as metrics: "time in the challenge band" = share of sets 2..N with accuracy in [0.6, 0.9); "adaptation speed" rule of E3 | approve / amend | Approve; both [SIM], not clinical | mathematical |
| DR-8 | Using the committed prior read-only as the start of E3-E5 | approve / no | Approve (read-only, bytes checked) | process |
| DR-9 | After the results: change the deployed n, the model kind, or export a model with the prior | out of scope here | Decide after Part 3; requires prior regeneration rules (D-073) and a new evaluation | architectural / mathematical |

No clinical decision is made or needed in this task; all thresholds stay `[SIM]`, `TBD, requires validation` for any
clinical use.

## 7. Acceptance criteria

- **AC-1** Part 3 §3.2 documents the Python and JS execution sequence, model representation, terminal/truncated handling,
  sampling, RNG streams, unobserved/invalid pairs, online build/persist/reset, pre-training vs online, and the difference
  table, with file:line references that match the code at implementation time.
- **AC-2** Every candidate C-1..C-16 has a verdict (confirmed / refuted / characterised, with the label) and the test(s)
  that decide it. Every confirmed IMPLEMENTATION BUG fixed in this task has a regression test shown to fail on the old
  code (mutation or pre-fix run recorded in IMPLEMENTATION.md); bugs needing a decision are reported, not fixed.
- **AC-3** The fixed-target identity `(1−α)^{1+K}` holds with K replayed from the planning stream, for m ∈ {1, 2, 5, 10}
  and every n in the budgets (Python), and for m ∈ {1, 3} and n ∈ {0, 1, 100} (JS); the Monte Carlo mean matches
  `(1−α)(1−α/m)^n` within 4σ.
- **AC-4** Runner-level equivalence: Q-Learning ≡ Dyna-Q n = 0 (LAST, ALL, empirical) bit for bit on all six profiles,
  3 seeds, 50 sessions, guarded and unguarded gates, D-052 on; planning-generator state unchanged.
- **AC-5** `EmpiricalDynaQAgent`: counts correct; draw distribution passes chi-square (α = 1e-4) against counts/N;
  bit-identical to ALL_OUTCOMES when all outcomes are distinct; terminal/truncated/mask stored; unobserved pairs
  untouched; `plan_pair` on an unobserved pair raises; nothing in `backend/` imports it.
- **AC-6** E6 exact target: sums to 1 within 1e-12 for every profile and reported difficulty; agrees with simulation within
  4σ; the last-observation mean TV matches 1 − Σ p_c² within 4σ.
- **AC-7** Pre-registration in Part 3 written before the full run (order recorded); pilot, projection, applied reductions,
  command, seeds and wall time recorded; full run ≤ 30 min target (hard stop at 35 min reported as a deviation).
- **AC-8** Every (environment, learner, n, metric) cell is reported with mean and bootstrap CI; tables and SVGs exist in
  `results/alg003/`, and Part 3 summarises them without omitting unfavourable cells.
- **AC-9** Safety: 0 executed actions outside the permitted set and 0 guard-direction violations in every guarded run;
  asserted by a test on the `--smoke` run and reported for the full run.
- **AC-10** JS persistence: P-1..P-13 implemented with the real `docs/js` modules and the fake; no network (P-9);
  the pytest wrapper skips cleanly without node; `node docs/tests/logic.test.mjs` still passes unchanged.
- **AC-11** Python persistence: PY-1, PY-2, PY-3 pass; bytes of `docs/js/model/*` and `docs/tests/golden/*` unchanged.
- **AC-12** No default change: `git diff` shows no change to backend defaults, profiles, reward, gate, `docs/js/model/*`,
  `docs/tests/golden/*`, the two scripts, `firestore.rules`; `docs/js` unchanged unless DR-3 approved a fix (then only
  validation code, with tests).
- **AC-13** Part 3 answers the five questions (below), each with evidence references and an explicit verdict label, and
  states the H0 verdict with the pre-registered rule.
- **AC-14** Proposed decisions appended within the allocated range D-082..D-089 only (D-082..D-086 as planned; any extra
  from D-087..D-089, listed in IMPLEMENTATION.md); any D-078 addendum marked "status unchanged"; RESEARCH_NOTES and
  WEB_AGENT_EVALUATION notes added; `learning/DEVELOPMENT_JOURNAL.md` and `learning/CURRENT_STATE.md` updated.
- **AC-15** The full suite passes with warnings as errors (`.venv\Scripts\python.exe -m pytest`), including any
  static-analysis tests already in the suite.

**The five questions Phase 3 must answer** (TASK.md), and where the evidence comes from:
1. *Is this a correct Dyna-Q implementation?* → C-1..C-16, AC-3, AC-4, AC-5, X-table, P/PY tests.
2. *Does planning actually improve learning?* → H1, H3, E4 improvement, per environment.
3. *Which planning budget works best under each condition?* → best-budget table with indistinguishable sets (§4.3.5).
4. *Does model bias harm the learned policy?* → H2, H5, E6, E5 (last vs emp), R2 follow-up.
5. *Does Dyna-Q beat Q-Learning under fair conditions?* → H4 (choose on seeds 1-5, confirm on 6-10), H1, E4.

## 8. Test strategy

- **Developer tests:** the files of §4.6; fixed seeds; property checks rather than fragile values, except exact
  identities (§4.2 items 3-5) checked to 1e-12; chi-square at α = 1e-4; Monte Carlo at 4σ; `--smoke` run of the CLI in
  a temporary directory checks the JSON schema, the determinism (two runs equal), safety counts = 0, and that
  `results/` is not written by tests.
- **Independent reviewer tests** (`tests/review/test_alg003_independent.py` and `.mjs`): an independent Dyna-Q oracle
  written from the algorithm (not the project's classes) replays a Model B session and must match the project agent
  given the same draws; independent re-derivation of the E6 target for one profile; re-run of a sample of E1/E2 cells
  from the CLI with the recorded seeds to confirm reported numbers; an independent check that the Firestore fake is
  really in the import graph and that `data.js` is unmodified; mutation checks on two fixes or identities.
- **Parallel test design allowed?** Yes: the Reviewer may design its tests from this plan in parallel, writing only to
  `tests/review/**` and `REVIEW.md`; it runs them only after the Developer's Cycle 1.

## 9. Deferred (out of scope)

- Changing the deployed n, model kind, ε, prior or reward; regenerating the prior; exporting a model with the prior (DR-9).
- Adding ALL_OUTCOMES or the empirical model to the JS app.
- Dyna-Q+, prioritized sweeping, model forgetting/decay, expected (full-distribution) planning updates, state-then-action
  sampling (D-039 rejected/deferred list).
- Firebase Emulator and real security-rules tests (DR-6); SDK offline-cache ordering.
- Reward redesign (Phase 4) and simulator redesign (Phase 5); per-profile priors (ALG-001A R-4).
- Training with the guarded mask (F-8) and the course-boundary fix (D-073).

## 10. Developer handoff prompt

```
Task ID: ALG-003 (Phase 3: Dyna-Q validation, persistence and isolation)
Input files: workflow/tasks/ALG-003/{TASK,PLAN}.md (binding: PLAN §3-§7); workflow/tasks/ALG-002/{PLAN,IMPLEMENTATION,
  REVIEW}.md (wait for its review verdict; reuse, do not repeat, its Q-Learning tests and its §5.8 agent-level
  persistence tests: tests/test_alg002_*.py, tests/js/alg002_rl_checks.mjs); workflow/tasks/ALG-003E/TASK.md (no file
  overlap); ALGORITHM_AUDIT.md Part 1-2; workflow/tasks/ALG-001/IMPLEMENTATION.md; workflow/tasks/ALG-001A/REVIEW.md
  (R-6, T4, T5); docs/DECISIONS.md (D-039, D-047..D-056, D-068..end); docs/RESEARCH_NOTES.md §10-11;
  docs/WEB_AGENT_EVALUATION.md; references/extracted/final_project_official.txt (§3.3, §4.5, §4.9 IV, §4.10);
  backend/rl/{dyna_q,q_learning}.py; backend/training/{model_b_runner,runner}.py; experiments/{mdp_validation,analysis,
  svg_plot}.py; scripts/{pretrain_web_agent,evaluate_web_agent}.py (read-only); docs/js/{rl,learner,session,data,main}.js;
  docs/js/model/model_a.js; docs/tests/logic.test.mjs; firestore.rules; tests/test_reference_mdp_learning.py.
Approved decisions: only those recorded as approved in TASK.md's approvals log and DR-1..DR-8 outcomes the Orchestrator
  passes with this prompt. Everything else is Proposed. If DR-3 is unresolved and C-9/C-10 are confirmed, stop and report.
Expected outputs: the files of PLAN §4.6; results in results/alg003/ (git-ignored); ALGORITHM_AUDIT.md Part 3 (if DR-5);
  Proposed decisions D-082..D-086 (only the range D-082..D-089; PLAN §6); docs notes; learning journal and CURRENT_STATE;
  IMPLEMENTATION.md "Cycle 1" with: files changed, test results (pytest + node), node --version, pilot numbers, applied
  reductions, full-run command and wall time, verdict per C-n, P-n, H-n, the five answers, deviations.
Scope restrictions: numpy, pytest, stdlib and node only (no new dependency). No default changes (n, model kind, ε, prior,
  reward, profiles, gate). Do not write docs/js/model/*, docs/tests/golden/*, the two scripts, firestore.rules, or frontend
  HTML/CSS. docs/js only for an approved DR-3 fix. No live Firebase, no network. Read-only git. Experiments opt-in.
  Do not weaken or delete existing tests. No fabricated or selective results; report every cell.
Acceptance criteria: AC-1..AC-15 (PLAN §7).
Instructions:
  1. Follow PLAN §4.5 in order. Write the candidate-defect tests against the unchanged code first and record outcomes.
  2. Use the exact invariants of PLAN §4.2; RL tests use fixed seeds and properties, plus the exact identities.
  3. Implement the empirical model exactly as PLAN §4.3.1 (fixed draw order) and prove the ALL_OUTCOMES identity.
  4. Persistence: fake Firebase via the fail-closed resolver (PLAN §4.4); fakes under docs/tests/fakes/ only.
  5. Write the pre-registration into Part 3 before the full run; run the pilot; apply the reduction rule exactly; one
     full run. Never tune settings on results.
  6. Mark every number as exact / measured with its seed and sample size; [SIM] for every simulator value; no clinical
     claims. State the low-budget limitation of E2.
  7. Run `.venv\Scripts\python.exe -m pytest` and `node docs/tests/logic.test.mjs`; all must pass.
```

## 11. Reviewer handoff prompt

```
Task ID: ALG-003 (Phase 3: Dyna-Q validation, persistence and isolation)
Input files: workflow/tasks/ALG-003/{TASK,PLAN,IMPLEMENTATION}.md; ALGORITHM_AUDIT.md Part 3; results/alg003/*;
  backend/rl/{dyna_q,q_learning}.py; experiments/{empirical_dyna,dyna_validation,mdp_validation}.py;
  docs/js/{rl,learner,session,data,main}.js; docs/tests/{dyna_validation,persistence}.test.mjs and docs/tests/fakes/*;
  the new tests in tests/; docs/DECISIONS.md (new Proposed entries); firestore.rules.
Approved decisions: as recorded in TASK.md's approvals log and the DR outcomes in IMPLEMENTATION.md.
Expected outputs: tests/review/test_alg003_independent.py (+ .mjs if needed) and workflow/tasks/ALG-003/REVIEW.md
  "Cycle N" with verdict APPROVED / CHANGES_REQUIRED / BLOCKED.
Scope restrictions: write only tests/review/** and REVIEW.md. No live Firebase, no network, read-only git, no new
  dependency, do not modify the Developer's files.
Acceptance criteria: AC-1..AC-15 (PLAN §7); check each explicitly.
Instructions:
  1. Verify the Part 3 description of Dyna-Q (Python and JS) against the code line by line; check every file:line.
  2. Write an independent Dyna-Q oracle (not the project's classes) and replay a Model B session with the same draws;
     check the (1−α)^{1+K} identity and the binomial mean yourself.
  3. Re-derive the E6 exact target for one profile and difficulty independently; compare with the reported values.
  4. Re-run a sample of cells (at least one E1 and one E2 cell, one E4 profile) with the recorded seeds; numbers must match.
  5. Check pre-registration integrity: Part 3 protocol equals PLAN §4.3; reductions follow the rule; no cell omitted;
     H0 and H1-H8 verdicts follow the stated decision rules from the reported CIs.
  6. Check the persistence tests really import the unmodified docs/js modules, that the resolver fails closed, and that
     no network or live Firebase is reachable; run node tests and pytest.
  7. Check no default changed (git diff), docs/js/model/* and docs/tests/golden/* byte-identical, no clinical claims,
     every simulator value marked [SIM], decisions Proposed and numbered only within D-082..D-089.
  8. Check that ALG-003 does not duplicate ALG-002 tests (Q-Learning, agent-level toJSON/fromJSON) and that the
     session/Firestore-level tests add what PLAN §4.4 claims beyond ALG-002 §5.8.
  9. Classify findings (IMPLEMENTATION BUG / MODELLING LIMITATION / DOC INCONSISTENCY) with severity and evidence.
```
