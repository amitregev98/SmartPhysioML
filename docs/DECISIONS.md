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
