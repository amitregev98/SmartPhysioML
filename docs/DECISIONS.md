# Decision Log

Status values:

- **Approved:** confirmed by the project specification or by the advisor/partner.
- **Preliminary:** given as an engineering decision in the task brief; still to
  be checked against the specification.
- **Proposed:** suggested, not yet approved.
- **Rejected / Superseded:** kept for traceability.

> At DEV-001 the project specification was not available in `references/`.
> So no design decision is marked **Approved**. All decisions from the task brief
> are **Preliminary** until checked against the specification (DEV-002). The only
> Approved entries are the development-infrastructure decisions D-016 to D-019.
> D-045 (QA-001) is Approved for the development-only tool installation and
> Preliminary for its typing choices; it makes no design claim.

| ID | Decision | Status | Source |
|----|----------|--------|--------|
| D-001 | Python backend, independent of any frontend framework | Preliminary | DEV-001 brief |
| D-002 | Tabular Q-Learning and Dyna-Q | Preliminary | DEV-001 brief |
| D-003 | Implement RL from scratch with NumPy (no RL libraries) | Preliminary | DEV-001 brief |
| D-004 | Develop and test against simulated patients before camera input | Preliminary | DEV-001 brief |
| D-005 | `backend.rl` independent of MediaPipe, FastAPI, databases and frontend | Preliminary | DEV-001 brief |
| D-006 | Adapt difficulty at the end of each set | Preliminary | DEV-001 brief |
| D-007 | State Model A: angle, target zone size, repetitions | Preliminary | DEV-001 brief |
| D-008 | State Model B: Model A + fatigue/performance proxy | **Proposed** (pending academic approval) | DEV-001 brief |
| D-009 | Actions change one dimension by one level, or keep | Preliminary | DEV-001 brief |
| D-010 | Independent safety constraints with final say over agent actions | Preliminary | DEV-001 brief |
| D-011 | All clinical thresholds and difficulty values configurable; none treated as clinically approved | Preliminary | DEV-001 brief |
| D-012 | Minimal initial dependencies: NumPy and pytest only | Preliminary | DEV-001 brief |
| D-013 | Exact dependency pins in `requirements.txt`, compatible ranges in `pyproject.toml` | Proposed | DEV-001 implementation |
| D-014 | Reference documents, results, patient data and recordings excluded from Git | Proposed | DEV-001 implementation |
| D-015 | pytest treats warnings as errors; smoke test enforces RL import isolation | Proposed | DEV-001 implementation |
| D-016 | Multi-agent workflow: Orchestrator plus planner, developer and reviewer subagents, with human approval gates and at most 3 correction cycles | **Approved** (development infrastructure only) | DEV-001B brief; project owner, 2026-12-04 |
| D-017 | File ownership enforced by tool allowlists and a PreToolUse hook (Write/Edit only) | **Approved** (development infrastructure only, with the documented limitations) | DEV-001B implementation; project owner, 2026-12-04 |
| D-018 | Planner has no shell; the specification is read through a git-ignored text extraction | **Approved** (development infrastructure only) | DEV-001B implementation; project owner, 2026-12-04 |
| D-019 | Independent reviewer tests live in `tests/review/` and run with the normal suite | **Approved** (development infrastructure only) | DEV-001B implementation; project owner, 2026-12-04 |
| D-020 | Treat `FINAL PROJECT.docx` as the current wording of the specification; no substantive model difference from `references/project_specification.docx` | Proposed | RES-002 |
| D-021 | Milestone task renumbering: DEV-003 = MDP transition model plus simulation-only safety-constraint interface; DEV-004 = synthetic patient simulator plus CLI demo; EDU-001 = owner learning; reward function, Q-Learning, Dyna-Q and later stages move to DEV-005 onward. Supersedes the provisional titles in the earlier ROADMAP | Proposed | human milestone brief 2026-12-04 |
| D-022 | Separate the deterministic difficulty transition (s, a) to s' from the stochastic patient outcome (observations, termination) | Proposed | RES-002 |
| D-023 | Episode = one session (sequence of sets); outcomes CONTINUE / SESSION_COMPLETED / EARLY_TERMINATION; safety stops distinguished from patient quits; simulation step limits are truncation. Pending advisor confirmation | Proposed | RES-002 |
| D-024 | Action semantics: 7 actions with a single KEEP; names refer to the physical quantity (zone+1 = larger zone = easier); the harder direction per dimension is explicit configuration | Proposed | RES-002 |
| D-025 | Actions that would leave the level bounds are invalid: excluded by `valid_actions(state)` and rejected explicitly when applied, never silently converted to KEEP; KEEP is always valid | Proposed | RES-002 |
| D-026 | Safety-constraint interface (simulation-only in this milestone): independent of the agent, deterministic, configurable; permitted set is a non-empty subset of the valid actions; no clinical values; default configuration enforces level bounds only. The spec defines no safety layer | Proposed | RES-002 |
| D-027 | Simulation-only difficulty configuration (angles 30/60/90/120/150 deg, tolerances 5/10/15 deg, repetitions 3/5/7/10), not clinically validated; angle levels are not identified with clock positions or anatomical angles | Proposed | RES-002 |
| D-028 | Module placement for Model A: difficulty types and actions in `backend.core` (not `backend.rl`); integer indexing (`StateSpace`, action index) in `backend.rl` | Proposed | DEV-002 |
| D-029 | Deterministic transitions and valid-action logic in `backend.core.transitions`; new package `backend.safety` that depends only on `backend.core` | Proposed | DEV-003 |
| D-030 | Episode timing, precedence (safety stop, patient quit, session completed, continue) and terminal/truncated semantics: safety stop = truncation, patient quit = terminal (Q-16) | Proposed | DEV-003 |
| D-031 | Safety gate rules: an invalid proposal raises; a valid but not permitted proposal falls back to KEEP; every constraint must permit KEEP; misbehaving constraints fail closed | Proposed | DEV-003 |
| D-032 | Synthetic patient simulator design (simulation-only): capacity-versus-demand model, exogenous improvement, latent state separate from observation, physical settings as input, fixed common-random-number draw order | Proposed | DEV-004 |
| D-033 | Exercise geometry stays outside the RL engine: Model A (three dimensions, angular tolerance) remains the experimental baseline; the agent sees only a state index, permitted actions and a scalar reward; clock direction, radius, zone area and MediaPipe normalisation belong to a future geometry adapter that depends on `backend.core`; representations B and C are not adopted without advisor and physiotherapist approval; D1 is a documented interpretation only | Proposed | DEV-004B |
| D-034 | Experimental reward in a new package `backend/reward/` that imports nothing from `backend`: EQ9 components with [SIM] weights and thresholds, validated observations (fail loudly, never clamp), missing data scores 0, patient quit carries the penalty and a safety stop none, optional optimal-challenge term OFF by default; plus a read-only numerical guard in the simulator (`SimulationNumericalError`) | Proposed | DEV-005 |
| D-035 | Tabular Q-Learning agent in `backend/rl/q_learning.py` on integer state and action indices and boolean masks; the module imports only the standard library and NumPy; `backend.rl` must not import `backend.safety` or `backend.training` (the runner passes masks in) | Proposed | DEV-006 |
| D-036 | New package `backend/training/` (the runner) that may import core, rl, safety, reward and simulation but no CV, web or storage library, and that no backend package imports | Proposed | DEV-006 |
| D-037 | Learning targets: update on the EXECUTED action with the reward of the set it produced (proposed action logged; Q-6 open); selection and bootstrap over the same mask, safety-permitted by default (`VALID` experimental); terminal gives `y = r`, truncated bootstraps (D-030, Q-16 open) | Proposed | DEV-006 |
| D-038 | Exploration and seeding: epsilon-greedy with a fixed draw order and random tie-break among maximisers; optional multiplicative epsilon schedule (Tsiakas reading, subtractive alternative noted); random streams from `SeedSequence(seed).spawn(3)` = (patient, exploration, planning) | Proposed | DEV-006 |
| D-039 | Dyna-Q in `backend/rl/dyna_q.py` as a subclass of the Q-Learning agent overriding only `learn`; deterministic last-observation model as the baseline (Tsiakas Fig. 2) with an all-outcomes option; uniform sampling over observed pairs from the separate planning generator; the model stores (r, s', next mask, terminal, truncated); planning reuses the same TD rules; planning steps (0, 100, ...) are experimental settings | Proposed | DEV-007 |
| D-040 | Evaluation protocol: training and evaluation are separate; a frozen greedy policy (no learn, no select_action, no decay, no plan) is evaluated on fresh synthetic patients, one `SyntheticPatient` and one keyed generator per evaluation session; the patient is evaluated at its next session index (`profile_at_session`); one seed key scheme; pairing is exact only for the first set | Proposed | DEV-008 |
| D-041 | Comparison methods: fixed difficulty (start, easiest, hardest) and a closed-loop rule baseline (observation only, accuracy thresholds 0.9 and 0.6 reused from the [SIM] challenge band, fixed action orders), all going through the safety gate; thresholds and orders are [SIM]/[PROP], not clinical | Proposed | DEV-008 |
| D-042 | Metrics and statistics: reward-independent primary measures (completion, accuracy, quality, equal-weight difficulty index D), discounted return under the training reward, replicate as the unit of analysis, percentile bootstrap CIs with keyed generators, pre-registered verdict rules (H1, H2, H2b, H3), descriptive only | Proposed | DEV-008 |
| D-043 | Code placement: evaluation and baselines in `backend/training/` (`evaluation.py`, `baselines.py`), `profile_at_session` in `backend/simulation/profiles.py`, analysis, CLI and standard-library SVG in `experiments/`; no backend module imports `experiments` (tested) | Proposed | DEV-008 |
| D-044 | The pre-registered experiment uses the safety gate with level bounds only (no extra constraint); the SIM level-range gate stays a non-default sensitivity option (`--safety level-range`) | Proposed | DEV-008 |
| D-045 | QA-001 static analysis: pyright 1.1.414 as a development-only tool (`pyrightconfig.json`, basic mode; not pinned in `requirements.txt`), plus the QA-001 typing choices (generic `_as_tuple`, `ParameterSet`, `TypeError` on unreachable `None` paths, pre-existing ignores deferred) | **Approved** for the tool installation only (project owner, 2026-12-05); **Preliminary** for the typing choices (Orchestrator gate, owner review pending) | QA-001 |

> RES-002 notes (text only, statuses unchanged). **D-006:** the specification is
> ambiguous about the decision step (per attempt, set or session); see
> `RESEARCH_NOTES.md` F-5 and advisor question A-1. **D-008:** Model B appears in
> neither specification version, and the proxy is open; see F-8 and A-3.

> D-016 to D-019 were approved by the project owner when DEV-001B closed
> (2026-12-04), after the reviewer's verdict was APPROVED. They cover the
> **development infrastructure only**: they say nothing about the
> rehabilitation, MDP, RL or clinical design, and all limitations documented
> below and in `workflow/WORKFLOW.md` §8 still apply. Every other decision keeps
> its status above.

## Rationale for engineering decisions made in DEV-001

### D-013: Dependency pinning
- **Context:** results must be reproducible for academic evaluation.
- **Decision:** `requirements.txt` pins the exact versions verified in `.venv`
  (numpy 2.4.6, pytest 9.2.0). `pyproject.toml` declares compatible ranges
  (`numpy>=2.4,<3`, `pytest>=9.2,<10` as the `dev` extra) so the package metadata
  stays flexible.
- **Alternative:** ranges only. Rejected because installs would not be
  reproducible.

### D-014: Git exclusions
- **Context:** the project will handle patient data and camera recordings, and
  the reference documents may not be publishable.
- **Decision:** ignore `references/*`, `results/*`, data/recording folders and
  common media/array formats. Keep only `.gitkeep` placeholders so the folder
  layout is visible.
- **Consequence:** reference documents must be shared outside Git. To publish one
  with permission, force-add it (`git add -f`) on purpose.
- **Trade-off:** `*.npy`/`*.npz`/`*.pkl` are ignored everywhere. If a small fixture
  of that type is ever needed in `tests/`, add an explicit exception.

### D-015: Test strictness and architectural guard
- **Context:** D-005 requires RL isolation; numerical code can hide problems
  behind warnings (e.g. NumPy runtime warnings).
- **Decision:** `filterwarnings = ["error"]`, `--strict-markers`, `--strict-config`.
  A smoke test checks that importing `backend.rl` does not load MediaPipe,
  OpenCV, FastAPI, Starlette or SQLAlchemy.
- **Limitation:** the guard only checks package import time. Later tasks should
  extend it to each RL module.

## Rationale for engineering decisions made in DEV-001B

### D-017: Enforcing file ownership
- **Context:** the brief requires per-agent file ownership and says Markdown
  instructions alone are not enforceable.
- **Decision:** each agent has a `tools:` allowlist. Its frontmatter registers a
  `PreToolUse` hook that runs `.claude/hooks/enforce_file_ownership.py <role>`
  before every Write/Edit/NotebookEdit, and blocks (exit 2) any path outside the
  role's patterns or outside the project.
- **Alternatives:** separate git worktrees per agent (heavier, and it complicates
  review of one working tree); instructions only (not enforceable).
- **Fail-closed behaviour (DR-1, DEV-001B):** once the hook runs, it blocks
  (exit 2) on anything it cannot interpret: invalid UTF-8 or JSON, a non-object
  payload or `tool_input`, a missing, non-string or empty path, a NUL character
  in the path, an invalid project root, an unknown or missing role, and any
  unexpected exception while reading, deciding or reporting (for example,
  `RecursionError` on deeply nested JSON). It exits 0 only when the path matches
  the role's ownership patterns.
- **Limitations (accepted):**
  - If the hook cannot start at all (`.venv` missing, `$CLAUDE_PROJECT_DIR` not
    expanded, a syntax error in the script), Claude Code treats the error as
    non-blocking and the write proceeds. The infrastructure tests check that
    the interpreter and the script exist where the frontmatter expects them.
  - It guards only Write/Edit/NotebookEdit. Bash can still write files
    (Developer and Reviewer need Bash to run tests).
  - The main session (Orchestrator) is not restricted.
  - `except Exception` does not catch `KeyboardInterrupt` or `SystemExit`
    (outside interruption, not input).
  - Instruction-level only: the Developer could technically change decision
    statuses in `docs/DECISIONS.md` or add a `conftest.py` that affects
    `tests/review/`. The Reviewer checks both every cycle.
  - Known minor findings from the DEV-001B review: on Windows, `\\?\`
    extended-length paths are blocked with an inaccurate reason (R-2). The
    Developer may write an NTFS alternate data stream on the `tests/review`
    directory itself, such as `tests/review:x.py`, which creates no file inside
    it (R-3).
  - See `workflow/WORKFLOW.md` §8.

### D-018: Planner without a shell
- **Context:** a shell would let the Planner modify files outside the hook's
  reach, and the Read tool cannot open `.docx`.
- **Decision:** the Planner gets only Read/Glob/Grep/Write/Edit. The Orchestrator
  generates `references/extracted/project_specification.txt` with
  `scripts/extract_docx_text.py` (standard library only, git-ignored output).
- **Trade-off:** the Planner cannot run `git diff`. The Orchestrator passes Git
  context in the handoff when it is relevant. Images and equation objects in the
  specification are not extracted.

### D-019: Location of reviewer tests
- **Decision:** `tests/review/` is owned by the Reviewer and collected by the
  normal pytest run, so independent tests keep guarding against regressions in
  later tasks.

## Rationale for proposals made in RES-002 (all Proposed)

None of D-020 to D-027 is in force until the project owner or advisor decides.
They are a working basis for simulation-only milestone code.

### D-020: Specification version
- **Context:** `CLAUDE.md` names `references/project_specification.docx`; the
  newer official file is `FINAL PROJECT.docx`.
- **Finding:** no substantive difference (`RESEARCH_NOTES.md` §4).
- **Alternative:** keep the older file as the reference. No impact on this milestone
  either way. Only the Orchestrator may change `CLAUDE.md`, after a human decision.

### D-021: Task renumbering
- **Context:** the milestone brief of 2026-12-04 fixed the order RES-002, DEV-002,
  DEV-003, DEV-004, EDU-001 with new titles.
- **Decision:** adopt those titles; later stages start at DEV-005 (`ROADMAP.md`).
- **Consequence:** the earlier provisional titles for DEV-003 to DEV-011 are
  superseded. Reversible, documentation only.

### D-022: Deterministic difficulty transition plus stochastic outcome
- **Context:** EQ10 defines T = P(s'|s,a), but under Model A the next difficulty is
  fixed by (s, a) (`MDP_DESIGN.md` §6).
- **Rationale:** separating the two keeps the transition testable and puts
  randomness where it belongs (patient outcome, termination).
- **Alternative:** one stochastic kernel over difficulty. Rejected for now: it
  would hide that performance enters only through the reward.

### D-023: Episode semantics
- **Decision:** episode = session; CONTINUE / SESSION_COMPLETED / EARLY_TERMINATION;
  safety stops carry their own reason.
- **Rationale:** Fig. 4 terminal states; a Quit Penalty must not punish the agent for
  a safety stop. Needs advisor confirmation (A-2).

### D-024: Action semantics
- **Decision:** 7 actions, names refer to physical quantities, harder direction is
  configuration.
- **Rationale:** avoids the hazard that `zone+1` is easier. Alternative: name
  actions by difficulty (HARDER/EASIER per dimension), which hides the physical
  quantity from the configuration.

### D-025: Invalid actions
- **Decision:** out-of-bounds actions are excluded by `valid_actions(state)` and
  raise an explicit error when applied.
- **Rationale:** silently turning them into KEEP would corrupt learning signals.

### D-026: Safety-constraint interface
- **Context:** the spec has no safety layer (F-12); D-010 is Preliminary.
- **Decision:** interface shape in `MDP_DESIGN.md` §12; default enforces bounds only;
  no clinical values. Simulation-only in this milestone.

### D-027: Simulation difficulty configuration
- **Decision:** the milestone-brief values are used for simulation only and are
  labelled [SIM] everywhere. Clinical values remain TBD, requires validation.

## Rationale for proposals made in DEV-002 and DEV-003 (all Proposed)

### D-028: Placement of the Model A types
- **Context:** the simulator and the safety layer need the state and action types,
  and neither may depend on `backend.rl` (D-010, D-026).
- **Decision:** `DifficultyState`, `DifficultyConfig` and `Action` live in
  `backend.core`. Only the integer indexing for the Q-table (`StateSpace`,
  `action_index`, `action_at`) lives in `backend.rl`.
- **Alternative rejected:** everything in `backend.rl`. The safety layer and the
  simulator would then import RL code.
- **Consequence:** `tests/test_package_boundaries.py` checks the imports statically.

### D-029: Transitions in core, new safety package
- **Context:** the deterministic difficulty change is the "Difficulty Adaptation
  Module" (Spec §4.3.5) and the safety layer needs `valid_actions`.
- **Decision:** `backend.core.transitions` holds `is_valid_action`, `valid_actions`
  and `apply_action`. `backend.safety` is a new package that imports only
  `backend.core` (CLAUDE.md §4 allows new packages that depend on core).

### D-030: Episode semantics
- **Decision:** see `MDP_DESIGN.md` §8 (R-2). A safety stop is truncation (bootstrapping
  allowed), a patient quit is terminal, a safety stop wins over a patient quit.
- **Rationale:** a stop imposed by the independent layer is not part of the patient
  dynamics the agent learns; as a terminal state without penalty it could look like
  an escape route from negative rewards. Trade-off: it can hide that difficulty was
  too high. Open as Q-16 and A-5 for the advisor; easy to change (flag only).

### D-031: Safety gate rules
- **Decision:** invalid proposals (level out of bounds) are an agent bug and raise
  `InvalidActionError`. A valid but not permitted proposal is replaced by KEEP
  (`FALLBACK_ACTION`), with both actions and the rejecting constraint names recorded.
  Every constraint must permit KEEP, so the permitted set is never empty; a constraint
  that does not return a frozenset of actions, or omits KEEP, raises
  `SafetyConfigurationError` (fail closed).
- **Consequence:** forcing a decrease (for example on pain) is not possible yet and
  needs clinical approval. `LevelRangeConstraint` is a SIMULATION-ONLY example.

### D-032: Synthetic patient simulator design (simulation-only)
- **Context:** the algorithm must be developed and evaluated on simulated patients
  (Spec §4.10), and the evaluation must not be circular (the reward will later be
  computed from simulated observations).
- **Decision:** `SyntheticPatient` generates performance only from latent parameters
  (capacity, precision, fatigue, noise) versus the physical settings it receives
  (`ExerciseSettings`, not levels or actions). Improvement over sessions is exogenous
  (depends on the session count only). Observable output (`SetObservation`) and hidden
  state (`LatentSnapshot`) are separate types; fatigue is only latent. A quit ends the
  session. The random draw order is fixed (one normal per session start; per repetition
  one uniform then three normals, all drawn before the quit check) so that
  common-random-number comparisons are exact. `backend.simulation` must not import
  `backend.rl` or `backend.safety` (tested). Formulas and values: RESEARCH_NOTES §6.
- **Alternatives:** an adaptive patient that reacts to the difficulty history
  (deferred, DEV-004 PLAN §9; higher risk of circularity; within-session fatigue
  already reacts to the difficulty); sampling observations directly from a success rate per
  difficulty level (rejected: encodes an "optimal" difficulty).
- **Consequence:** all profile values are [SIM] and not clinical; evaluation stays
  model-based. Metric definitions remain [APPROVAL].
- **Note (DEV-005, text only, status unchanged):** a numerical guard was added to the
  simulator (`SimulationNumericalError`, review finding R-1). It only reads values; the
  draw order and all results for ordinary profiles are unchanged (see D-034).

## Rationale for proposals made in DEV-004B (Proposed)

### D-033: Exercise geometry outside the RL engine
- **Context:** the specification says each clock position "corresponds to a different shoulder
  angle" but defines no mapping, plane, unit, centre, side or completion rule. Seven different
  quantities hide behind that sentence (`EXERCISE_GEOMETRY.md` §2). The code models the zone as
  an angular tolerance, and `backend.rl` contains no geometry but is structure-coupled to the three
  dimensions of Model A.
- **Decision:** Model A stays the experimental baseline. The agent sees only a state index,
  permitted action indices, a scalar reward and terminal/truncated flags. Clock direction,
  radius, zone area and MediaPipe normalisation belong to a future geometry adapter package that
  depends on `backend.core`, never the reverse. The reward consumes unit-free observations.
  Interpretation D1 (target angle as lateral-half elevation, h = (180 - theta)/30, zone as an
  arc-equivalent disc at rho = 1) is documented as an interpretation, not a mapping.
- **Alternatives:** (B) explicit direction plus radius: 180 states, 9 actions, 1620 Q entries,
  needs a 2-D simulator and breaks the increase/decrease-difficulty action semantics for
  direction; (C) direction as context and radius as difficulty: 36 or 180 states, replaces
  target_angle, fits the band variant rather than the free-arm text; a generic N-dimensional
  state space now: premature, no approved second model.
- **Consequences:** no code change. B and C need advisor (A-10, A-11) and physiotherapist
  (P-10..P-15) answers first. If B were adopted, `core.difficulty`, `core.actions`,
  `core.transitions`, `rl.spaces`, `safety.constraints` and the simulator would change.

## Rationale for proposals made in DEV-005 (Proposed)

### D-034: Experimental reward package and simulator numerical guard
- **Context:** EQ9 gives the reward components (accuracy, movement quality, time,
  completion, quit penalty) but no definitions, weights or scales (Q-4). The DEV-004 review
  (R-1) found that extreme valid profile values overflow or divide by zero in the simulator.
- **Decision:** (1) a new package `backend/reward/` that imports nothing from `backend`, so
  `backend.rl` stays free of metric semantics (Spec Fig. 2 puts reward computation in the
  Performance Evaluation Module; D-033 keeps the agent at "state index, permitted actions,
  scalar reward"). It reads only seven observable fields through a structural type and has its
  own outcome enum; the mapping from `TransitionResult` is documented and tested. (2) All
  weights and thresholds are [SIM] placeholders. (3) Observations are validated and bad data
  raises; it is never clamped or coerced, because a reward computed from corrupted data would
  silently corrupt the Q-table. (4) A missing measurement scores 0 and is named (a neutral fill
  would reward doing nothing). (5) A patient quit carries the quit penalty, a safety stop does
  none (D-030, Q-16), the session bonus only applies to a completed session. (6) An optional
  optimal-challenge term exists but is OFF by default and EXPERIMENTAL. (7) The simulator
  raises `SimulationNumericalError` for non-finite or overflowing quantities; the checks only
  read values, so ordinary results are byte-identical (pinned SHA-256 digest).
- **Alternatives rejected:** `backend/rl/reward.py` (observation semantics inside the learning
  engine); clamping instead of raising; a neutral fill for missing data; a constant per-step
  offset (a negative offset makes a patient quit an escape route, as in D-030); multiplicative
  gating by the challenge score (an accurate set would score about 0); clamping inside the
  simulator (changes the model silently); stricter profile validation (could break the
  reviewer's tests that construct extreme profiles).
- **Consequences:** on the simulator the default reward is highest at the easiest settings
  (measured, `RESEARCH_NOTES.md` §8.4), the Spec §4.8 III risk made concrete; "too easy gives
  r near 0" is not implemented because it needs an approved reference (A-13, P-16). Results of
  later learning tasks must be read together with this, ideally with both configurations
  reported side by side (RD-1). Reversible: one package and one guard.

## Rationale for proposals made in DEV-006 (Proposed)

### D-035: Tabular agent on indices and masks, without a dependency on the safety layer
- **Context:** the specification requires tabular Q-Learning (EQ1) and ε-greedy exploration.
  D-033 says the agent sees only a state index, the permitted actions and a scalar reward.
- **Decision:** `backend/rl/q_learning.py` holds `EpsilonSchedule`, `QLearningConfig`,
  `QLearningAgent` and `spec_example_config`. It works on integers and boolean masks, imports
  only the standard library and NumPy, and does not import `backend.core` or `backend.safety`.
  The runner builds the masks. The boundary tests forbid `backend.safety` and
  `backend.training` in `backend.rl` and check the allow-list of the module.
- **Alternatives rejected:** the agent calling the gate itself (the agent could then bypass
  or second-guess the final say of the safety layer, and the two packages would depend on each
  other); a generic RL library (CLAUDE.md §3, D-003).
- **Consequences:** the agent is testable with a 3-state toy MDP (the hand example); DEV-007
  can subclass it. The mask is the only channel through which safety reaches the agent.
  Reversible: one module.

### D-036: A separate `backend.training` package for the runner
- **Context:** something must wire configuration, state, gate, transition, patient, reward
  and agent. `backend.rl` may not import the simulator, the reward or the safety layer.
- **Decision:** a new package `backend/training/` (module `runner.py`) that may import core,
  rl, safety, reward and simulation, but no CV, web or storage library, and that no backend
  package imports (boundary tests).
- **Alternatives rejected:** the loop inside `experiments/` (not importable by tests and by
  DEV-008); the loop inside `backend.rl` (would need forbidden imports).
- **Consequences:** a single place knows every package. Reversible: one package.

### D-037: What is learned from, and over which actions
- **Context:** Q-6 (learn from the proposed or the executed action) and Q-16 (safety stop as
  terminal or truncated) are open; Model A needs `s' = f(s, a)` to be deterministic.
- **Decision:** (1) the update uses the executed action and the reward of the set it produced;
  the proposed action and the override reasons are logged in `StepRecord`. (2) Selection and
  the max over `a'` use the same mask, by default the actions the gate permits in that state
  (`MaskMode.PERMITTED`); `MaskMode.VALID` is experimental. (3) Terminal (completed, quit)
  gives `y = r`; truncated (safety stop) gives `y = r + gamma * max Q(s', .)`. Q-6 and Q-16
  stay Open.
- **Alternatives:** learn from the proposed action (credits the agent for an action that did
  not happen; the next state would not be `f(s, a_proposed)`); bootstrap over valid actions
  (reads entries of actions the gate replaces by KEEP; those entries are never updated and
  keep Q0, "phantom values"); truncation as terminal (a zero-valued escape from negative
  rewards, see D-030).
- **Consequences:** in `PERMITTED` mode the gate never overrides, so overrides are zero
  by construction; the gate still reviews every proposal (defence in depth). The permitted set
  may depend on the context (set count), which is not in the state: a mild non-stationarity
  (the SIM level-range constraint is state-only). The non-Markov termination of §6 R-1 stays.
  Both questions go to the advisor (A-5). Reversible: a mode and a flag.

### D-038: Exploration and seeding
- **Context:** the specification names ε-greedy but no schedule; Tsiakas (2015, §6) uses
  ε = 0.9 decreased by 0.01% after each successful session. Dyna-Q (DEV-007) must be able to
  reproduce the same selection draws.
- **Decision:** a fixed draw order (one uniform draw always; a second draw only for exploring
  or for a tie), random tie-break among maximisers, `ε_k = max(ε_min, ε0 d^k)` computed from
  the number of decays k, "decrease by 0.01%" read as `d = 0.9999` [EVID, interpreted] with the
  subtractive reading noted. Streams come from `SeedSequence(seed).spawn(3)`: patient,
  exploration, planning.
- **Alternatives rejected:** lowest-index tie-break (biases toward KEEP while Q is all zero);
  one shared generator (a planning draw would change the patient's random numbers); global
  `numpy.random` state.
- **Consequences:** same seed, same run; two agents with the same seed see the same patient
  draws only until their actions differ (DEV-004 review R-2), so DEV-008 must not claim
  pathwise pairing. The schedule values are experimental, not approved.

## Rationale for the proposal made in DEV-007 (Proposed)

### D-039: Dyna-Q as a subclass with a last-observation baseline model
- **Context:** the specification (section 3.3, 4.5, FR6) requires planning on previous
  experience; Tsiakas (2015) samples only visited pairs, uses N = 100 and a deterministic model
  (Fig. 2, cited via MDP_DESIGN §13). Under Model A the next state is deterministic, so the model
  error is in the reward and the terminal flag.
- **Decision:** `DynaQAgent(QLearningAgent)` overrides only `learn` (direct update, model update,
  planning). Baseline model: last observation. Option: all outcomes (empirical distribution, a
  standard extension with no source in `references/`). Planning draws a pair uniformly from the
  observed pairs with `planning_rng.integers`, then, for all outcomes, an outcome index. Stored:
  reward, next state, a read-only copy of the next mask (None if terminal), terminal, truncated.
  n = 100 is an experimental value, not an optimum.
- **Alternatives rejected:** composition (duplicates the agent API for the runner); sampling a
  state then an action as in Sutton and Barto (Tsiakas wording is pair-based; difference
  documented); model forgetting, Dyna-Q+ and prioritized sweeping (out of scope).
- **Consequences:** n = 0 equals Q-Learning exactly (tested at agent and runner level); with
  n > 0 the effective step size on revisited pairs grows, `(1 - alpha)^k` (RESEARCH_NOTES §10.3),
  and the non-Markov terminal flag can be replayed (§10.4). Dyna-Q may learn worse than
  Q-Learning here; that is a legitimate DEV-008 result. Reversible: a model kind and a count.

## Rationale for the proposals made in DEV-008 (all Proposed)

All five decisions are routine, reversible engineering choices under the milestone 2 authorization
(gate A delegated to the Orchestrator). None is a clinical value. The experiment itself is
documented in `EXPERIMENTS.md`; its hypotheses and rules were fixed before the first run.

### D-040: Frozen-policy evaluation with keyed per-session generators
- **Context:** during training epsilon stays near 0.9 (RESEARCH_NOTES §9.5), so behaviour is mostly
  random and the training reward says little about the learned policy. The simulator pairs two
  patients exactly only for the first set (DEV-004 review R-2).
- **Decision:** after each training chunk the greedy policy is frozen and played on fresh
  `SyntheticPatient` objects, one per evaluation session, each with its own generator from
  `SeedSequence(master, spawn_key=(family, profile, replicate, session))`. Evaluation only calls
  `greedy_action` (deterministic). The evaluated patient is the one that would start session n
  (`profile_at_session`), n = c at a checkpoint after c sessions and n = E at the end.
- **Alternatives rejected:** evaluating on the training patient (it changes the training stream and
  its state); a fixed benchmark patient at n = 0 (would test `gradually_improving` policies on a
  patient they rarely trained on); per-set generators (needs a simulator API change, deferred).
- **Consequences:** every method of a replicate meets the same patient-days; set 1 is exactly paired,
  later sets are not (stated in every output). The `gradually_improving` capacity grows without bound
  (a simulator limitation, RESEARCH_NOTES §6.5). Reversible.

### D-041: Fixed and rule-based baselines
- **Context:** the task asks for fixed difficulty and a simple rule baseline (MDP_DESIGN Q-10: baselines
  open). A runner decision only exists after a completed set, so the rule must work on accuracy.
- **Decision:** `fixed_start`, `fixed_easiest`, `fixed_hardest` always propose KEEP. `rule_based` reads
  the last accuracy A: harder if A >= 0.9, easier if A < 0.6, otherwise KEEP, trying fixed action orders
  and falling back to KEEP when blocked. The band reuses the [SIM] band of the challenge reward term, so
  no new number is introduced. All proposals go through the safety gate.
- **Alternatives rejected:** a rule on completion (always 1 at a decision); thresholds tuned on results
  (forbidden, AC-15).
- **Consequences:** the rule targets the same band as the challenge term (stated in the caveats). The
  thresholds are not a clinical success target. Reversible (a configuration object).

### D-042: Metrics, statistics and verdict rules
- **Context:** high reward is not evidence of benefit, and the default reward favours easy settings
  (RESEARCH_NOTES §8.4).
- **Decision:** primary measures are reward-independent (completion, quit, accuracy, quality, and an
  equal-weight difficulty index D in [0, 1], descriptive). The discounted return (gamma = 0.9) under the
  training reward is secondary (Tsiakas evaluated discounted reward). The unit of analysis is the
  replicate; CIs are percentile bootstraps with generators keyed by indices into fixed lists; verdicts
  are `CI > 0`, `CI < 0` or inconclusive, with a majority rule over profiles; H3 is judged on
  (completion, D).
- **Alternatives rejected:** judging H3 on accuracy and quality (they fall mechanically with difficulty on
  this simulator and would double-count the easy direction); multiple-comparison corrections (descriptive
  verdicts instead, stated).
- **Consequences:** D has no clinical meaning; verdicts are descriptive with 10 replicates. Reversible.

### D-043: Placement
- **Decision:** `backend/training/evaluation.py` and `baselines.py` (they need core, rl, safety, reward and
  simulation, allowed by D-036); `profile_at_session` next to the capacity formula in
  `backend/simulation/profiles.py` (no behaviour change; the pinned digest test passes); analysis, CLI and
  SVG in `experiments/`, where `svg_plot.py` imports only the standard library. A boundary test checks that
  no backend module imports `experiments`.
- **Alternatives rejected:** analysis inside `backend` (it is experiment code, not production logic); a
  plotting dependency (matplotlib is not installed and not needed).
- **Consequences:** none for `backend.rl`. Reversible.

### D-044: Gate for the pre-registered run
- **Decision:** `SafetyGate(difficulty)` with level bounds only. The SIM level-range constraint
  (0,1,0)-(3,2,2) is an arbitrary demo range that would exclude the hardest reference state and truncate the
  easy end of the zone and repetition axes, hiding exactly the drift H2 asks about. With `MaskMode.PERMITTED`
  overrides are 0 by construction under either gate; the gate still reviews every proposal.
- **Alternatives rejected:** the level-range gate as a pre-registered condition (kept as `--safety
  level-range`, a non-default sensitivity option outside the pre-registered analysis).
- **Consequences:** results describe an experiment without any extra safety constraint; no safety claim is
  made. Reversible.

## Rationale for the decision made in QA-001 (mixed status)

QA-001 is a maintenance task: it changed no formula, algorithm or experimental result (29 files in both
runs; 28 are SHA-256 identical; the only differing file is `quick/timing.csv` (wall-clock timings), excluded by design).
The plan-local labels D-1 to D-5 below are the numbering of `workflow/tasks/QA-001/PLAN.md`, not
decision-log IDs.

### D-045: Static analysis tool and QA-001 typing choices
- **Context:** the editor (Pylance, basic mode) reported 104 errors in 21 files although the whole test
  suite passed. Pylance cannot be run from the command line, so the same checker was needed as a
  repeatable command.
- **Decision (tool, Approved by the project owner, 2026-12-05):** install pyright 1.1.414 into the
  existing `.venv` as a **development-only** static analysis tool. It is **not** pinned in
  `requirements.txt` and **not** declared in `pyproject.toml`, because the product does not need it at run
  time. Configuration: `pyrightconfig.json`, `basic` mode, covering `backend`, `experiments`, `tests`,
  `scripts` and `.claude/hooks`. Command: `.venv\Scripts\python.exe -m pyright` (the module form is used
  because `pyright.exe` is blocked by Windows Application Control; the policy was not circumvented).
  Result: 104 errors before, 0 errors and 0 warnings after (71 files). On the baseline the Pyright and
  Pylance sets were identical; Pylance itself was not re-run at the end.
- **Decision (typing choices, Preliminary, Orchestrator gate, owner review pending):**
  - D-1: pre-existing `# type: ignore[...]` comments are left in place and only audited. With
    `enableTypeIgnoreComments` disabled on a scratch copy, 117 diagnostics on 89 distinct lines were hidden
    behind 108 `# type: ignore` lines (26 diagnostics in production code, 91 in tests); none was a bug. Converting them is an optional follow-up.
  - D-2: three unreachable `None` paths now raise `TypeError` (the exception class the code raised before)
    instead of being filtered silently.
  - D-3: `_as_tuple` in `backend/core/difficulty.py` is generic (`Iterable[_T] -> tuple[_T, ...]`), so the
    plain `later > earlier` comparison is type-correct. `operator.gt` was tried first and still failed with
    the current typeshed.
  - D-4: `list[ParameterSet]` (from `_pytest.mark.structures`) for parametrize helpers, with narrowing in
    the tests that read `ParameterSet.values`.
  - D-5: the hook `.claude/hooks/enforce_file_ownership.py` is unchanged (the `sys.stderr.reconfigure`
    diagnostic seen earlier did not reproduce in basic mode).
  - Two narrow suppressions (S-1, S-2), both in negative tests with deliberately invalid input; nine
    obsolete `# type: ignore` comments removed; no `Any`, `cast` or file-level directive added.
- **Alternatives rejected:** pinning pyright in `requirements.txt` (a runtime dependency that is not one);
  switching to strict mode or excluding files (would hide or inflate diagnostics); silencing with `Any` or
  `cast`; converting all pre-existing ignores in this task (large, unrelated to the 104 diagnostics).
- **Consequences:** one real latent bug fixed (`scripts/extract_docx_text.py` under `python -OO`,
  regression test T-1 in `tests/test_qa001_regressions.py`). Reversible: the tool can be uninstalled and
  `pyrightconfig.json` deleted without any effect on the product.

## Rationale for the web app integration (Proposed)

### D-046: Web app uses Model A through a generated file, with the D1 geometry
- **Status:** Proposed (project partner and Claude, 2026-12-08). Awaiting the owner's and the advisor's review.
- **Context:** the web app in `docs/` (camera, MediaPipe, Firebase) had its own difficulty levels
  (4 angles, 3 zone sizes where a higher level meant a smaller zone, 3 repetition counts) and a hand-written
  rule. The backend's Model A uses different values and the opposite zone direction (D-024), so the two
  could not share an agent or a Q-table.
- **Decision (proposal):**
  1. Single source of truth. `scripts/export_web_model.py` reads the backend configuration
     (`simulation_example_config`, `Action`, `INITIAL_LEVELS`, `DEFAULT_SETS_PER_SESSION`,
     `simulation_example_rule_config`) and generates `docs/js/model/model_a.js`. The app never hard-codes
     Model A values. `tests/test_web_model_export.py` fails if the generated file is stale.
  2. Cross-language equivalence. The same script writes `docs/tests/golden/model_a_golden.json` (index,
     valid actions, next state and rule proposal for all 60 states), computed by the real backend. The
     JavaScript port (`docs/js/difficulty.js`, `docs/js/adapt.js`) is tested against it.
  3. Geometry: interpretation D1 of `docs/EXERCISE_GEOMETRY.md` §5.4 for rendering only: hour
     h = (180 - theta) / 30 on the arm's side of the mirrored display, zone disc r_z = 2 sin(tau / 2) arm
     lengths, hand point = wrist. All repetitions of a set target the set's angle theta (Model A has one
     angle per state). The backend is unchanged.
  4. Until Dyna-Q is ported, the app's adaptation is the JavaScript port of the rule baseline (D-041)
     followed by a level-range-only safety gate (`SafetyGate` with no constraints).
- **Alternatives considered:** keeping two models (rejected: no shared agent); a Python server that the
  app calls (more moving parts and hosting; decisions happen once per set, so running in the browser is
  enough); copying numbers by hand into JavaScript (rejected: silent drift).
- **Limitations:** D1's equivalence between the area zone and the angular tolerance holds only at
  rho = 1 (`docs/EXERCISE_GEOMETRY.md` §5.4); Q-11, Q-17 to Q-21, A-10 and P-10 to P-15 stay open. All
  values remain [SIM], not clinical.

### D-047: Model B (performance level in the state) and online Dyna-Q in the web app
- **Status:** Proposed (project owner and Claude, 2026-12-08). Awaiting the partner's and the advisor's review.
  Model B was already listed as "pending academic approval" (CLAUDE.md §3); this entry does not approve it.
- **Context:** Model A's state holds only the difficulty levels. Its greedy policy is therefore open-loop:
  in the frozen evaluation every simulated profile followed the same path (mean difficulty index
  D = 0.389 for all six profiles), so the agent did not adapt to the patient.
- **Decision (proposal):**
  1. State = Model A state + p, the level of the last set's target accuracy: LOW < 0.6 <= MEDIUM < 0.9
     <= HIGH (None counts as LOW). Index_B = index_A * 3 + p, 180 states. [SIM] thresholds, the same as
     the rule baseline's (D-041); not clinical. Motivated by the exercise-correctness state variable of
     Tsiakas et al. (2015) (`references/tsiakas_2015.pdf`). Code: `backend/core/performance.py`,
     `backend/rl/model_b.py`, `backend/training/model_b_runner.py` (same timing, gate, reward and
     terminal rules as `run_episode`; the Model A runner is unchanged).
  2. Agent: Dyna-Q, n = 100 planning steps, LAST_OBSERVATION model, alpha 0.1, gamma 0.9; reward with
     the challenge term (D-034 weights).
  3. Pre-training: `scripts/pretrain_web_agent.py`, 5000 sessions per profile round-robin (30,000 in
     total), seed 2026, writes `docs/js/model/dyna_q_prior.json`. The first run used 1000 per profile; it
     was raised after Model B looked under-trained. Disclosed here because the setting was changed after
     seeing a result.
  4. Online learning: each patient arm has its own agent (Firestore `users/{uid}/agents/{side}`),
     initialised from the prior and updated after every set; exploration epsilon = 0.05 constant [SIM].
     Leaving a session early is PATIENT_QUIT (terminal, quit penalty). movement_quality is None until
     compensation is measured; a missed repetition counts as the 8 s miss time in T.
  5. JavaScript port (`docs/js/reward.js`, `docs/js/rl.js`, `docs/js/learner.js`) is tested against
     golden values from the Python code (21 reward cases, performance levels, Model B indices, a Dyna-Q
     learning/planning trace compared Q-value by Q-value).
- **Evaluation (frozen greedy, 300 new simulated patients per profile, seed 77; completion / mean D):**

  | Profile | Model B | Model A | Rule baseline | Fixed start |
  |---|---|---|---|---|
  | limited | 0.913 / 0.213 | 0.917 / 0.389 | 0.573 / 0.184 | 0.320 / 0.444 |
  | intermediate | 1.000 / 0.494 | 1.000 / 0.389 | 0.987 / 0.418 | 1.000 / 0.444 |
  | advanced | 1.000 / 0.527 | 1.000 / 0.389 | 1.000 / 0.672 | 1.000 / 0.444 |
  | fatigue_sensitive | **0.623** / 0.422 | 0.993 / 0.389 | 0.243 / 0.403 | 0.460 / 0.444 |
  | gradually_improving | 0.997 / 0.211 | 0.997 / 0.389 | 0.947 / 0.177 | 0.723 / 0.444 |
  | variable | 1.000 / 0.394 | 1.000 / 0.389 | 0.997 / 0.439 | 1.000 / 0.444 |

  Model B adapts difficulty to the profile (D from 0.21 to 0.53) where Model A does not, but it completes
  far fewer sessions for the fatigue-sensitive profile (0.62 vs 0.99). This is a single training seed and
  a simulated population; it is not evidence about real patients.
- **Alternatives considered:** Model A only (completes more, but no per-patient adaptation); a fatigue
  proxy from repetition times (no validated signal yet); more training or a struggle guard in the safety
  gate (open, see below).
- **Open:** whether to add a safety constraint for repeated LOW sets; whether epsilon 0.05 is acceptable
  with real patients; several seeds for the evaluation. All values are [SIM], not clinical.

### D-048: Low-accuracy safety guard (no harder action after a low set)
- **Status:** Proposed (project owner and Claude, 2026-12-08). Awaiting the partner's and the advisor's review.
- **Context:** the specification's functional test 3 (section 4.10) expects that after repeated misses the
  system makes the exercise easier. Checking the D-047 prior state by state showed that after a LOW set
  the greedy agent chose an easier action in 31 of the 60 difficulty states, KEEP in 21, and a harder
  action in 8 (all of them visited in training). The reward is never negative except for quitting, so the
  agent does not always learn that "too hard" is bad (spec 4.4.3 asks for a negative reward there; open).
- **Decision (proposal):**
  1. New constraint `NoHarderAfterLowAccuracyConstraint(threshold)` in `backend/safety/constraints.py`:
     when the last set's target accuracy is below the threshold, every harder action is removed; KEEP and
     easier actions stay. `SafetyContext` gains an optional `last_target_accuracy` (None = constraint
     inactive), so Model A code is unchanged. The Model B runner passes the accuracy.
  2. Threshold 0.6 [SIM], equal to the Model B LOW threshold, so the action mask is a function of the
     Model B state. Not a clinical value.
  3. The prior is trained without the guard (unchanged from D-047) and the guard is enforced at run time
     by the app's safety gate (`docs/js/learner.js`, golden-tested on 360 cases against `SafetyGate`).
- **Seed check** (`scripts/check_low_accuracy_guard.py`; completion on 300 new patients per profile):

  | Training seed | Variant | limited | fatigue_sensitive | gradually_improving |
  |---|---|---|---|---|
  | 2026 | trained with guard | 0.65 | 0.62 | 0.92 |
  | 2026 | run-time guard (chosen) | 0.91 | 0.62 | 1.00 |
  | 2026 | no guard | 0.91 | 0.62 | 1.00 |
  | 11 | trained with guard | 0.91 | 0.26 | 1.00 |
  | 11 | run-time guard (chosen) | 0.91 | 0.63 | 1.00 |
  | 11 | no guard | 0.91 | 0.61 | 1.00 |
  | 12 | trained with guard | 0.91 | 0.86 | 1.00 |
  | 12 | run-time guard (chosen) | 0.91 | 0.82 | 1.00 |
  | 12 | no guard | 0.90 | 0.67 | 0.99 |

  The run-time guard was never worse than no guard; training with the guard was unstable across seeds.
  The variant was chosen after seeing seed 2026, then checked on seeds 11 and 12.
- **Finding:** the guard does not fix the fatigue-sensitive weakness. Those patients quit in sets 4–5
  from accumulated fatigue, typically after sets with good accuracy, so an accuracy rule cannot see it
  coming. Results also vary strongly between training seeds (fatigue_sensitive 0.61–0.82 without the
  guard), so single-seed numbers must not be over-interpreted. A fatigue signal (for example slowing
  repetition times) would be needed; this is the simulation-to-reality challenge of spec 4.8 (II).
- **Alternatives considered:** a two-consecutive-low-sets rule (weaker: test 3 could still fail after one
  low set); shaping the reward to be negative when too hard (changes D-034, left open).

### D-049: Movement quality from compensation (web app)
- **Status:** Proposed (project owner and Claude, 2026-12-08). Awaiting the partner's and the advisor's review;
  the definition answers open advisor question P-9 only provisionally.
- **Context:** the specification's reward includes Movement Quality (EQ9, FR4). The web app passed
  `movement_quality = None`, while the simulator that produced the D-047 prior always reports a quality
  proxy in [0, 1]. Real sessions therefore got rewards up to 1 point lower than in training.
- **Decision (proposal):** `docs/js/quality.js` measures two compensations during each reach, relative to
  the posture recorded during calibration (which cancels a tilted phone and body differences):
  trunk lean (angle of mid-hips → mid-shoulders) and shoulder hike (rise of the exercising shoulder
  relative to the other, in shoulder widths). Per repetition
  q = min(score(max lean; ok 5°, zero 20°), score(max hike; ok 0.10, zero 0.30)), linear between ok and zero;
  the set's quality is the mean over measured repetitions (same aggregation as the simulator). A lasting
  compensation (400 ms) triggers one spoken reminder per repetition. If the other side of the body is not
  visible, quality is not measured (None), as before.
- **Values:** all thresholds are [SIM] app values, not clinical — TBD, requires validation by a
  physiotherapist. Normal scapulohumeral rhythm raises the shoulder landmark when the arm goes overhead,
  so the hike threshold is lenient and must be checked on real users.
- **Alternatives considered:** movement control (hold steadiness, overshoot), or both combined; the owner
  chose compensation because it is the common clinical check and allows spoken feedback.
- **Limitations:** the spec also asks that effortless movement score low; compensation does not measure
  effort. The simulator's quality proxy (exp(-strain)) and this measurement are different quantities on
  the same scale; the prior was not retrained.

### D-050: Spec-aligned reward for the web agent (optimal challenge + change cost)
- **Status:** Proposed (project owner and Claude, 2026-12-08). Awaiting the partner's and the advisor's review.
- **Context:** the multi-seed evaluation (`docs/WEB_AGENT_EVALUATION.md`) showed the agent often made the
  exercise easier after very successful sets and rarely kept the difficulty (oscillation). The spec
  (4.4.3) asks that accuracy be rewarded as optimal challenge (high when accurate but effortful, near
  zero when too easy, negative when too hard), and (4.4.4) that the difficulty be kept when it fits.
- **Decision (proposal):** two opt-in options in `backend/reward/set_reward.py`, defaults unchanged:
  `ChallengeShapingConfig.floor` / `ramp_high` (the challenge score may go negative below the band and
  falls faster above it) and `RewardConfig.change_cost` with `reward_for_step(..., difficulty_changed=)`.
  The web agent's reward ("spec" in `scripts/pretrain_web_agent.py`): accuracy weight 0, challenge band
  0.6–0.9 with score 1 at 0.6 → 0 at 0.3 → −1 at 0.0 and 1 at 0.9 → 0 at 1.0, change cost 0.25, other
  D-034 weights unchanged. All [SIM]; values fixed before the first run with them.
- **Result alone** (single-session training, 5 seeds): wrong-direction adjustments 0.38 → 0.26, completion
  unchanged (0.93), appropriate adjustments 0.54 → 0.45 (the agent kept the difficulty more often).
  The remaining problem was the train/app mismatch fixed by D-051 and D-052.

### D-051: Train and evaluate the web agent on courses of sessions
- **Status:** Proposed (project owner and Claude, 2026-12-08).
- **Context:** in the web app each session starts at the level the previous one ended at (saved per
  arm), but pre-training restarted every session at the initial level, so the agent could not learn
  to move a patient towards a hard level over several sessions.
- **Decision (proposal):** a simulated patient does a course of 20 sessions [SIM], each starting at the
  previous session's final level; then a new patient starts at the initial level. Used for pre-training
  and for the evaluation of every policy (300 sessions per profile = 15 patients × 20 sessions).
- **Result alone** (with D-050, sessions still terminal): completion 0.92, the same as the rule baseline,
  wrong direction 0.21; the rule baseline now separated profiles much more (D 0.13 limited vs 0.98 advanced).

### D-052: A completed session is not terminal for learning (web agent)
- **Status:** Proposed (project owner and Claude, 2026-12-13). Changes D-023's terminal semantics for the
  web agent only; `run_episode_model_b(..., continue_across_sessions=False)` keeps D-023.
- **Context:** with D-051 the next session continues from this one's level, but the last step of a
  completed session was terminal, so the agent got no value for leaving the patient at a good level.
- **Decision (proposal):** the last learning step of a completed session bootstraps (truncated) from
  the state after the last set, with that state's mask; quitting stays terminal with the quit penalty.
  Applied in pre-training and in the app's online learning (`docs/js/learner.js`).
- **Result** (D-050 + D-051 + D-052, 5 seeds; `docs/WEB_AGENT_EVALUATION.md`): completion 0.96 (rule
  baseline 0.92), fatigue_sensitive 0.79 (rule 0.69), wrong-direction adjustments 0.06, appropriate
  adjustments 0.57 (rule 0.86; spec target 0.9 not met). The shipped prior (seed 2026, fixed in advance)
  completes 0.99–1.00 on every profile except fatigue_sensitive (0.95). Seed variance stays large
  (appropriate 0.10–0.80); single-seed numbers must not be reported alone.

### D-053: Ensemble prior with longer training
- **Status:** Rejected (project owner and Claude, 2026-12-13), after evaluation.
- **Proposal:** make the web agent less dependent on one training seed by averaging the Q-tables of five
  Model B agents (seeds 2026, 11, 12, 13, 14) and training each for 60,000 sessions instead of 30,000
  (the learning curve was still rising), evaluated on fresh patients (evaluation seed 2027).
- **Result** (`scripts/evaluate_web_agent.py`, courses, 300 sessions per profile): with longer training
  every agent converged to the same policy — move to one easy level (D 0.28 for every profile) and keep
  it. Completion 1.00 on every profile, but appropriate adjustments 0.02 for the ensemble (0.15 for
  single seeds) and no personalisation. Under the D-050 reward the long-run optimum is "safe and easy":
  the challenge term does not outweigh completion, time and quit risk.
- **Consequence** (superseded by D-056, which uses the ensemble at 30,000 sessions): the app kept the
  D-052 prior (seed 2026, 30,000 sessions). Re-checked on the fresh
  patients of evaluation seed 2027 it gives completion 0.99, wrong-direction adjustments 0.08 and
  appropriate adjustments 0.43, the same as on evaluation seed 77. Its behaviour is that of a partly
  trained agent (effectively early stopping), which must be stated when presenting it.
- **Open:** a reward in which optimal challenge outweighs safety (for example a larger challenge
  weight) so that the converged policy personalises; not tested. `QLearningAgent.load_q_table` and
  `train_ensemble` stay for experiments.

### D-054: Larger optimal-challenge weight
- **Status:** Rejected (project owner and Claude, 2026-12-13), after evaluation.
- **Proposal:** after D-053, raise the challenge weight of the "spec" reward from 1 to 3 so that the
  converged policy keeps patients in the 0.6–0.9 band (`scripts/experiment_challenge_weight.py`).
- **Result** (3 seeds, 30,000 and 60,000 sessions, fresh patients of evaluation seed 2027): completion
  0.98–1.00, appropriate adjustments 0.20–0.75, wrong-direction adjustments 0.13–0.38, and in some seeds
  advanced patients got easier sessions than limited ones. No better than D-052.
- **Finding:** in the simulator advanced patients succeed at nearly every level, so their accuracy stays
  above the band and no reward weight gives the agent a signal that a harder level is worth it.

### D-055: No easier action after a high-accuracy set
- **Status:** Proposed (project owner and Claude, 2026-12-13).
- **Context:** the agent sometimes made the exercise easier after a set at or above 0.9 accuracy, which
  the spec rules out (4.4.4: when performance shows the difficulty is too low, move to a more
  challenging state or keep it) and which looks wrong to a patient or a physiotherapist.
- **Decision (proposal):** `NoEasierAfterHighAccuracyConstraint(0.9)` in `backend/safety/constraints.py`,
  the mirror of D-048: after a set at or above the threshold every easier action is removed; KEEP and
  harder actions stay. Enforced at run time with D-048 (`make_gate(guard=True)`, `docs/js/learner.js`,
  golden-tested on 480 cases). Threshold [SIM], equal to the Model B HIGH level.
- **Result** (the D-052 prior, fresh patients, evaluation seeds 77 and 2027): wrong-direction adjustments
  0.08 → 0.00; advanced patients' difficulty 0.47 → 0.77 while limited patients stay at 0.44;
  completion 0.99 → 0.96, fatigue_sensitive 0.94 → 0.80 (rule baseline 0.69).

### D-056: Ensemble prior (mean of five agents, 30,000 sessions each)
- **Status:** Proposed (project owner and Claude, 2026-12-13).
- **Context:** single-seed results vary strongly (for example fatigue_sensitive completion 0.37–0.92).
- **Decision (proposal):** the app's prior is the mean Q-table of five Model B agents (seeds 2026, 11, 12,
  13, 14), each trained as in D-047…D-052 for 30,000 sessions (`train_ensemble`,
  `QLearningAgent.load_q_table`), run with both direction guards (D-048, D-055).
- **Result, fresh patients (evaluation seed 2027), against the single seed-2026 agent:** completion 1.00
  vs 0.96, fatigue_sensitive 0.99 vs 0.80, appropriate adjustments 0.69 vs 0.36, wrong direction 0.00 vs
  0.00, difficulty limited 0.38 vs 0.43 and advanced 0.45 vs 0.77. The ensemble is more reliable and
  meets the spec metrics better, but challenges advanced patients less; it keeps them at a level more
  often. The owner chose it for reliability and safety (a patient who finishes at a slightly easy level
  keeps training; quitting is what the project tries to prevent). The variant was compared after the
  seed-77 evaluation and confirmed on the fresh seed-2027 patients.

### D-057: Positioning before calibration (the whole clock must be visible)
- **Status:** Approved by the project owner (2026-12-13). UI behaviour, no clinical values.
- **Decision:** during calibration the clock is drawn around the patient and the arm is measured only
  while the whole clock fits on screen: the numbers, the sides and the lowest target (30°) above the
  bottom panel. Otherwise calibration restarts and the patient hears one instruction (step back, step
  closer, move left or right in the patient's own frame, or centre the phone). The position must hold
  for 500 ms. `docs/js/positioning.js`, tested in `docs/tests/logic.test.mjs`.

### D-058: Demo mode
- **Status:** Approved by the project owner (2026-12-13).
- **Decision:** Settings → Demo mode runs three sessions of a simulated demo patient (four types) with the
  app's real agent, safety gate and online learning, and shows the difficulty per set, the hit rate and
  the agent's explanation. Nothing is saved. The demo patient (`docs/js/demo.js`) is a simple
  illustrative model, separate from the backend's simulator and not clinical.

### D-059: "Agent decisions" view for the physiotherapist
- **Status:** Approved by the project owner (2026-12-13). Read-only UI.
- **Decision:** the physiotherapist's patient screen shows, for the last five sessions of the chosen arm,
  every set (level, targets reached, movement quality) and the agent's decision after it with its
  explanation. Tags show when a direction rule limited the options (D-048 "No-harder rule", D-055
  "No-easier rule"), when the gate overrode the agent, and when the agent explored. Saved text is
  escaped. Sessions saved before this change still render. `docs/js/decisions.js`; the session record
  now also stores `highGuardActive`.

### D-060: Robustness — offline use, pauses and speech
- **Status:** Approved by the project owner (2026-12-13).
- **Decision:**
  1. Firestore uses a persistent local cache (`data.js`): data loads without a connection, and a
     session saved offline stays on the phone and uploads when the connection returns. Saving no longer
     blocks: both writes are queued at once and the summary appears after at most 6 s
     (`settle.js`), with a message when the save is still pending. Previously the level update waited
     for the session write and never ran offline.
  2. A service worker (`docs/sw.js`) keeps a copy of the app (network first, so updates arrive) and of
     the pinned Firebase, MediaPipe and pose-model files (cache first). After one online visit the app,
     including demo mode, opens without a connection. Firebase sign-in and database traffic is not
     intercepted.
  3. Leaving the app mid-exercise (a call, another app) pauses the session; if another app takes the
     camera, the session pauses and "Keep going" restarts the camera. No misses are counted while paused.
  4. Speech uses an English voice explicitly (phones set to Hebrew may default to a Hebrew voice) and
     waits briefly after cancelling an utterance (a Safari issue).
  5. Connection-aware messages when offline.

### D-061: Trial tools — accuracy test, CSV export and analysis
- **Status:** Approved by the project owner (2026-12-13). Measurement tooling; the operational
  definitions marked TBD in `docs/TRIAL_PROTOCOL.md` need the advisor's approval.
- **Decision:** every session now saves its frame statistics (`perf`: frames, detection rate, mean and
  95th-percentile processing time; `docs/js/metrics.js`). Settings → Accuracy test lets an examiner
  compare the app's shoulder angle (median of the last second) with a goniometer reading, per
  participant, arm, lighting and position; captures stay on the device until exported. Sessions export
  as CSV from the patient's Progress screen and the physiotherapist's patient screen
  (`docs/js/export.js`). `scripts/analyze_trial.py` computes spec metrics I–III from the files
  (standard library only); `docs/TRIAL_PROTOCOL.md` describes the stage-1 trial and the metric-V
  questionnaire.
- **Interpretations (TBD):** metric I counts a participant × lighting scenario as tracked at a mean
  detection rate of at least 90 %; metric III uses the per-frame processing time, a lower bound of the
  movement-to-feedback delay.

### D-062: Mixed targets within a set
- **Status:** Proposed (project owner and Claude, 2026-12-14). Changes the meaning of the target-angle
  dimension of D-046 for the web agent; the backend default is unchanged.
- **Context:** in D-046 every repetition of a set used the level's angle, which under interpretation D1
  is one clock number, so a whole set (and often a whole session) asked for the same number. The
  owner, testing the app, asked for a mix, as in the clinical Clock Exercise.
- **Decision (proposal):** the level's angle is the hardest target of a set. Odd repetitions go to it,
  even repetitions cycle through the lower angles from the highest down (120° with five repetitions:
  120°, 90°, 120°, 60°, 120°); at the lowest level every repetition uses it. No repetition is harder
  than the level, and the level's angle appears in at least half of them.
  `repetition_target_angles` and `DifficultyConfig(mixed_targets=True)` in `backend/core/difficulty.py`;
  the simulator uses each repetition's angle (`ExerciseSettings.angle_of_repetition`); the app uses the
  same rule (`repetitionAngles` in `docs/js/difficulty.js`, golden-tested). The screens show
  "up to X°". The agent was retrained with mixed targets (five seeds, D-056).
- **Result** (ensemble with both guards): evaluation seed 77 — completion 1.00, wrong direction 0.00,
  appropriate 0.65 (single targets 0.68), difficulty limited 0.35 and advanced 0.60 (single targets
  0.38 and 0.44). Fresh patients (seed 2027) — completion 0.99, fatigue_sensitive 0.92 (0.99),
  appropriate 0.56 (0.69), wrong direction 0.00, difficulty 0.36 and 0.60. Clearer personalisation and
  realistic sets, at the cost of a lower metric-IV score.

### D-063: Progression rule in the decision layer
- **Status:** Proposed (project owner and Claude, 2026-12-14).
- **Context:** after very good sets the agent often kept the level instead of making it harder (most
  metric-IV misses), and in demo mode an advanced demo patient stayed at an easy level through three
  sessions. A safety constraint cannot require a harder action: every constraint must permit KEEP, the
  gate's fallback (`SafetyConfigurationError`), and forcing difficulty is not a safety concern anyway.
- **Decision (proposal):** a rule of the agent's decision layer, `backend/rl/progression.py`: after two
  consecutive sets in a session at or above the high accuracy threshold (0.9, [SIM]), the agent chooses
  and bootstraps only among the permitted harder actions; if none is permitted (hardest level), its
  choice is unchanged. The gate is untouched and still has the final say. `SafetyContext` carries the
  streak (`high_streak`); `run_episode_model_b(..., progression=True)`; the app's `choiceMask` in
  `docs/js/learner.js` (golden-tested on 300 cases). Applied at run time, not in training. The
  physiotherapist's view tags these decisions "Progression rule".
- **Result** (the D-062 prior, no retraining; evaluation seeds 77 / 2027): appropriate adjustments
  0.65 → 0.81 / 0.56 → 0.78, difficulty for advanced patients 0.60 → 0.85 / 0.88 while limited patients
  stay at 0.35 / 0.36, completion 1.00 / 0.99 unchanged, fatigue_sensitive 1.00 → 0.98 / 0.92 → 0.93,
  wrong direction 0.00.
