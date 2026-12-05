# EDU-001 PLAN: Owner learning and defence material (Hebrew)

Author: Planner · Date: 2026-12-04 · Source: TASK.md (all requirements), code read in full for
`backend/core`, `backend/rl`, `backend/safety`, `backend/simulation`, `experiments/demo_simulation.py`.
Documentation task: no production code. Nothing here is a clinical claim.

## 1. Scope and language rules
- Create `learning/` with exactly 7 files. `MORNING_REPORT.md` is NOT in scope (Orchestrator).
- Hebrew prose; English technical terms, identifiers, file paths, formulas unchanged. Concise, no essays.
- Mark every component `[מימוש]` (implemented) or `[עתידי]` (future). Every SIM number: `[SIM]` "simulation-only, לא ערך קליני".
- Mark every decision with its status from `docs/DECISIONS.md`. D-020..D-032 are Proposed, not approved.
- Each topic lives in ONE file; elsewhere only a link ("ראה CODE_MAP §3").
- Every claim must match the code. Do not paraphrase from docs without checking the code.

## 2. Files, purpose, outline
Per-module items (problem, why needed, inputs, processing, outputs, connections, key
files/classes/functions, why this implementation, alternatives, tests, limitations) are split so each
appears once: CODE_MAP = key files, inputs/processing/outputs, connections, tests, limitations;
DESIGN_DECISIONS = why this implementation, alternatives, trade-offs; SYSTEM_OVERVIEW = problem and why needed.

### 2.1 SYSTEM_OVERVIEW.md (big picture, English terms)
1. The problem: Clock Exercise, adaptive difficulty, why MDP/Dyna-Q (spec §4; cite section). Research prototype, not a medical device.
2. What is built versus future: table of the modules `core`, `rl` (spaces, episode), `safety`, `simulation`, `experiments` as [מימוש]; and Q-Learning, Dyna-Q, reward, Model B, MediaPipe, API, DB, frontend as [עתידי].
3. Per-module "problem and why needed", 2-3 lines each (6 modules).
4. **Diagram D1 (planned architecture, flowchart):** camera, MediaPipe, motion analysis, performance metrics, RL agent (Q/Dyna-Q), safety gate, difficulty config, API, DB, frontend. Dashed style for future.
5. **Diagram D2 (implemented architecture, flowchart):** package boxes with arrows showing allowed dependencies (`core` has no dependencies; `rl`, `safety`, `simulation` depend on `core`; `simulation` imports neither `rl` nor `safety`; `experiments` depends on all). Ground it in `tests/test_package_boundaries.py` and `CLAUDE.md` §4.
6. Commands (table): demo, full suite, one test file.

### 2.2 DATA_FLOW.md (how data moves)
1. Model A state = 3 levels, state to ExerciseSettings through `DifficultyConfig` (levels never carry physical values themselves).
2. **Diagram D3 (state/action relationships):** the 60 states as a grid, 7 actions, deterministic arrows `s -> f(s,a)`, plus the direction of each dimension (angle up = harder, zone up = easier, reps up = harder). Show the naming hazard D-024.
3. **Diagram D4 (state transition flow, sequenceDiagram):** agent proposes, `SafetyGate.review`, `apply_action`, patient plays the next set, `make_transition` classifies the outcome (precedence: safety stop, patient quit, session completed, continue). Timing per `episode.py` (set 1 has no decision; none after set N).
4. **Diagram D5 (simulator data flow, flowchart):** `PatientProfile` + seed `np.random.Generator` -> `SyntheticPatient.start_session` (C_n) -> `perform_set(ExerciseSettings)` -> per repetition (draw u, z_e, z_q, z_t; strain; quit check; reach; hit; quality; time; fatigue) -> `SetObservation` (observable) and `LatentSnapshot` (hidden, not in Model A).
5. Worked numerical transition example (§3 below).
6. Worked simulator example (§4 below).
7. Terminal versus truncated table (from `episode.py`), marked Proposed (Q-16).

### 2.3 CODE_MAP.md (where is what)
1. Tree of files with one line each (includes `tests/` mapping to modules).
2. Per module a fixed 6-row card: key files/classes/functions; inputs; processing; outputs; connections (who imports it); tests (file names); limitations. Modules:
   `core/difficulty.py` (Dimension, DifficultyState, ExerciseSettings, DifficultyConfig, simulation_example_config),
   `core/actions.py` (Action, action_effect, difficulty_direction, ensure_action),
   `core/transitions.py` (is_valid_action, valid_actions, apply_action, InvalidActionError),
   `rl/spaces.py` (StateSpace, action_index/action_at),
   `rl/episode.py` (StepOutcome, TerminationReason, TransitionResult, make_transition),
   `safety/constraints.py` + `gate.py` (SafetyContext, LevelRangeConstraint, SafetyGate, SafetyDecision, FALLBACK_ACTION, SafetyConfigurationError),
   `simulation/profiles.py` (PatientProfile, get_profile, six names), `simulation/patient.py` (SyntheticPatient, SetObservation, LatentSnapshot, SetResult),
   `experiments/demo_simulation.py` (sections [1]-[7]).
3. Test map: test file to module to what it checks (property tests, boundaries, review tests `tests/review/`).
4. Known limitations table (from reviews): DEV-004 R-1 (overflow at extreme parameters), R-2 (common random numbers pair only the first set), R-4 (`gradually_improving` is not `limited` plus improvement).

### 2.4 DESIGN_DECISIONS.md (why, alternatives)
One entry per decision, fixed shape: decision, status (Proposed/Approved), why, alternatives and trade-off, where in code, open question. Cover: D-022 (deterministic transition + stochastic outcome), D-023/D-030 (episode semantics, Q-16), D-024 (action naming), D-025 (invalid is an error, not KEEP), D-026/D-031 (gate: fail-closed, KEEP fallback, a constraint must permit KEEP), D-027 (SIM config), D-028/D-029 (module placement), D-032 (simulator), plus indexing row-major, plain `Enum` not `IntEnum`, frozen dataclasses, `valid_actions` masking. Closing section "Open questions" linked to `docs/ADVISOR_QUESTIONS.md`.
Avoiding circular validation is explained HERE, in full (the six points from `patient.py` docstring).

### 2.5 ALGORITHM_GUIDE.md (the maths)
1. MDP recap: S, A, f, outcome kernel, why Markov with Model A, what is not yet defined (reward [עתידי]).
2. State index formula, inverse, size n_a*n_z*n_r (derivation, link to §3 example).
3. Valid actions and the safety gate as set intersection; `distance_to_range` rule inside/outside the range.
4. Simulator formulas, one per line with meaning (symbols match `profiles.py`): C_n, F update, A_k, d_k, s_k, p_k, aim, e_k, err_k, hit_k, q_k, t_k, fatigue growth. Draw order and common random numbers.
5. Intuition for tabular Q-Learning and Dyna-Q [עתידי]: Q-table 60x7, update rule, planning steps. Marked as NOT implemented; just orientation so the owner can read the next stage.
6. Reproducibility: seed, `default_rng([seed, section])` in the demo.

### 2.6 DEFENSE_QUESTIONS.md
Q&A in Hebrew: question, short answer (3-6 lines), pointer to file/section. 15-25 questions, list in §5 below. Group by topic. Each answer says what is implemented, what is proposed, what is open.

### 2.7 GLOSSARY.md
Table term (English) | Hebrew explanation | where used. About 40 terms: MDP, state, action, transition, episode, terminal, truncated, Q-table, Dyna-Q, epsilon-greedy [עתידי], reward [עתידי], Model A/B, safety gate, constraint, fail-closed, latent state, observation, common random numbers, circular validation, sim-to-real gap, tolerance zone, strain, fatigue, capacity, SIM-only, etc.

## 3. Worked transition example (numbers verified against the code)
Config `simulation_example_config()` [SIM]: angles (30,60,90,120,150), zone tolerances (5,10,15), repetitions (3,5,7,10).
Level counts (5,3,4), |S| = 60, |A| = 7.
- State s = (2,1,1). Index = (2*3+1)*4+1 = 29 (`StateSpace.index_of`; demo [2] prints index 29). Inverse: r=29 mod 4=1; z=(29 div 4) mod 3=7 mod 3=1; a=29 div 12=2.
- Physical settings: 90 deg, tolerance 10 deg, 5 repetitions.
- Valid actions: all 7 (every level is interior: a=2 in 0..4, z=1 in 0..2, r=1 in 0..3).
- Applied action INCREASE_ANGLE: (2,1,1) -> (3,1,1); index (3*3+1)*4+1 = 41; settings 120 deg, 10 deg, 5 reps. `difficulty_direction` = +1 (harder).
- Contrast INCREASE_ZONE: (2,1,1) -> (2,2,1), index (2*3+2)*4+1 = 33, tolerance 15, `difficulty_direction` = -1 (easier): the naming hazard.
- Rejected boundary action: (4,2,3) has index (4*3+2)*4+3 = 59 (last state). INCREASE_ANGLE would give level 5 > 4, so `is_valid_action` is False and `apply_action` raises `InvalidActionError` (not KEEP). Valid actions there: KEEP, DECREASE_ANGLE, DECREASE_ZONE, DECREASE_REPS.
- Safety override: `LevelRangeConstraint(lowest=(0,1,0), highest=(3,2,2))` [SIM], state (3,1,1) (index 41), proposal INCREASE_ANGLE. The action is valid in the level range (4 <= 4) but would leave the constraint range (angle level 4 > 3, distance 1 > 0), so the gate returns `executed_action=KEEP`, `overridden=True`, `reasons=("level_range",)`. At (2,1,1) the same proposal is executed (new angle level 3 is inside). Both match demo section [3].
- Developer: add a short `python -c` or test-like check that reproduces every number above, and put the actual printed output in the file only after running it. If any number differs, the code is the truth: correct the text.

## 4. Worked simulator example (input to output)
- Input: profile `intermediate` [SIM] (A0=110, sigma=5, phi=0.02, rho=0.5, kappa=0.2, nu=1, g=0, sigma_day=0.03, T0=3, sigma_T=0.1, sigma_q=0.05, s*=0.5, lam=0.2); state (2,1,1) -> settings theta=90, tau=10, R=5; seed 2026 with `np.random.default_rng([2026, 5])` (same as demo section [5]).
- Symbolic trace of repetition 1 of set 1: C_0 = 110*exp(0.03*delta_0); F=0 so A=C_0, d=90/C_0 (about 0.82 if delta_0 is near 0, so no demand beyond capacity), s=max(0,d-1)+F=0, p=min(1, 0.2*max(0, 0-0.5))=0 so no quit; aim=min(90,C_0)=90; e=90+5*z_e; hit iff |e-90|<=10 i.e. |z_e|<=2; q=clip(exp(-0)+0.05*z_q,0,1); t=3*max(1,d)*(1+0)*exp(0.1*z_t); F becomes min(1, 0.02*d). Then repetitions 2..5 with F > 0; between sets F <- 0.5*F.
- Output: `SetObservation` (completed reps, accuracy, mean error, quality, time, early_termination) and `LatentSnapshot` (C_n, fatigue_start/end).
- Command for real numbers: `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026` (section [5] prints the 3-set trace), and a short `python -c` snippet the developer writes that builds `SyntheticPatient(get_profile("intermediate"), np.random.default_rng([2026,5]))`, calls `start_session()` and `perform_set(config.settings_for(DifficultyState(2,1,1)))`, printing `result.latent.session_capacity_deg` and every `SetObservation` field. The developer inserts the REAL printed values next to the symbolic formulas. No invented numbers; state that they hold for this seed and code version only.

## 5. Defence questions (to answer, 22)
1. Why an MDP, and what exactly are S, A, f (Model A)? 2. Why is the difficulty transition deterministic while the patient is stochastic (D-022)? 3. Is the process really Markov? What hidden variables break it (fatigue, day-to-day capacity, session history)? 4. Why is fatigue not in Model A, and what is Model B (D-008, pending approval)? 5. Why tabular RL and not deep RL (60x7 table, interpretability, little data)? 6. Why Dyna-Q on top of Q-Learning, and why simulation first? 7. How do you avoid circular validation in the simulator (six points)? 8. Why do results on the simulator not prove clinical benefit (sim-to-real gap, spec §4.8)? 9. Where do the profile values come from, and are they clinical (no)? 10. The specification has no safety layer: why add one, and why is it independent of the agent (D-026)? 11. Why KEEP as fallback and why must every constraint permit KEEP? 12. Why is an invalid action an error and not a silent KEEP (D-025)? 13. Why one dimension, one level per action (spec §4.4)? 14. Why is "INCREASE_ZONE" easier (naming)? 15. Terminal versus truncated: why is a safety stop truncated and a patient quit terminal (Q-16)? 16. Why is the decision at the end of each set and who plays set 1? 17. What is not decided yet: reward function, thresholds, what "target angle" means (Q-11)? 18. How is reproducibility ensured (seed, draw order, common random numbers) and what are its limits (R-2)? 19. Why plain `Enum`, frozen dataclasses, and `StateSpace` index (row-major)? 20. How do the tests (`test_package_boundaries.py`, `test_smoke.py`) protect the package architecture? 21. What are the known limitations of the simulator (R-1, R-4, exogenous improvement, quit model)? 22. What would you change to connect real camera input (MediaPipe) without touching `rl`?

## 6. Acceptance criteria
- AC-1: All 7 files exist in `learning/`; `MORNING_REPORT.md` untouched.
- AC-2: Hebrew prose, English terms and identifiers unchanged; each file has a short intro and a contents list.
- AC-3: Each implemented module has the 11 required items, each item in exactly one file, with cross-references (no duplicated paragraphs).
- AC-4: Five Mermaid diagrams (D1-D5) in the places given in §2, syntactically valid, planned and implemented clearly distinguished.
- AC-5: The transition example contains every §3 element, and every number matches the code (index 29, 41, 33, 59; settings; valid actions; override).
- AC-6: The simulator example uses real outputs from a run of the stated command; the developer reports the command and the output.
- AC-7: 15-25 defence questions grounded in the implementation, including the 5 tricky topics (Markov, determinism, circularity, safety versus spec, tabular RL).
- AC-8: Commands for the demo and the tests are given and run successfully.
- AC-9: Implemented versus future is marked; D-020..D-032 are labelled Proposed; every SIM value is labelled simulation-only; no clinical claim or invented citation.
- AC-10: D-032 wording fix done (§7), status still Proposed; no other change in `docs/`.
- AC-11: No change to `backend/`, `tests/`, `requirements.txt`, `pyproject.toml`; the full suite still passes.

## 7. Developer handoff prompt
Task EDU-001. Read `workflow/tasks/EDU-001/TASK.md` and this PLAN, then `CLAUDE.md`, the code under `backend/` and `experiments/`, `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md` §6, `docs/DECISIONS.md` D-016..D-032, `docs/ADVISOR_QUESTIONS.md`, and the DEV-002/003/004 REVIEW.md files.
Write the 7 files in `learning/` following §2 (outline, one topic per file, Mermaid diagrams D1-D5), §3 and §4 (run the code and use the real values), and §5 (defence questions; refine wording, keep 15-25). Hebrew prose, English technical terms. Do not write `MORNING_REPORT.md`. Do not modify code or tests.Carried-over fix (DEV-004 review R-3), wording only: in `docs/DECISIONS.md`, rationale of D-032, "Alternatives", replace the text rejecting "an adaptive patient that reacts to the difficulty history" as "rejected: circular" with "deferred (DEV-004 PLAN §9); higher risk of circularity; within-session fatigue already reacts to the difficulty". Keep the status Proposed and change nothing else in `docs/`.
Run the demo and the full suite (`.venv\Scripts\python.exe -m pytest`); report files changed, commands run, and any number in the code that disagrees with this PLAN (the code wins). Write IMPLEMENTATION.md. No commits.

## 8. Reviewer handoff prompt
Task EDU-001. Verify AC-1..AC-11 independently. Re-run the demo and the full suite. Re-derive by hand every number of the transition example (index formula, settings, valid actions, boundary rejection, gate override) and re-run the simulator snippet to compare the printed numbers with the file. Check: no number or claim in `learning/` that contradicts code or `docs/DECISIONS.md`; no duplicated sections across files; implemented/future marking; SIM labels; no clinical claims, no invented references; Mermaid syntax; the D-032 edit is wording-only with status Proposed; `git diff` shows no change to code or tests. You may only write `workflow/tasks/EDU-001/REVIEW.md` (and `tests/review/` if a check is needed). Verdict APPROVED / CHANGES_REQUIRED / BLOCKED.

## 9. Risks and decisions
- Risk: documentation drifts from code; mitigated by the reviewer's re-derivation.
- Risk: the simulator trace is seed- and version-specific; the file must say so.
- Decision required (human): none new. Open items remain with the advisor (Q-11, Q-16, Model B, reward, thresholds); the docs list them as open, not decided.
- Deferred: English version of the material, slides, a visual notebook.
