# EDU-002: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Planned jointly with DOC-001 (`workflow/tasks/DOC-001/PLAN.md`), because START_HERE,
CURRENT_STATE and DEVELOPMENT_JOURNAL cross-reference each other and one developer implements
both. The shared machinery (documentation test, reference conventions, privacy rules, call
split) is defined **here** and referenced from the DOC-001 plan.

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/EDU-002/TASK.md` | yes | Verbatim Phase 7 brief = binding requirements (R-1..R-9 below) |
| `workflow/tasks/DOC-001/TASK.md` | yes | Phase 8 brief; START_HERE / CURRENT_STATE / JOURNAL links |
| `CLAUDE.md` | yes | §7 already requires journal + CURRENT_STATE (Orchestrator change); §8 clinical rules; §4 boundaries |
| `workflow/STATUS.md`, `workflow/TASKS.md` | yes | 1570 tests after DEV-008; milestone 2 uncommitted; `.codex/`, `AGENTS.md` untracked, owner decision |
| `workflow/templates/PLAN.md` | yes | structure used here |
| `learning/SYSTEM_OVERVIEW.md` (133 l.), `DATA_FLOW.md` (218), `CODE_MAP.md` (169), `DESIGN_DECISIONS.md` (108), `ALGORITHM_GUIDE.md` (120), `DEFENSE_QUESTIONS.md` (94), `GLOSSARY.md` (92) | yes, in full | written in EDU-001 (milestone 1); many statements now outdated, see §3.2 |
| `workflow/tasks/EDU-001/IMPLEMENTATION.md` | yes | Mermaid was not rendered in EDU-001 either; scratch-script convention for real outputs |
| `backend/rl/q_learning.py`, `backend/rl/dyna_q.py`, `backend/rl/spaces.py` | yes, in full | symbols used in §4 |
| `backend/training/runner.py`, `evaluation.py`, `baselines.py`, `__init__.py` | yes, in full | `run_episode` is the backbone of CODE_WALKTHROUGH |
| `backend/reward/set_reward.py` | yes, in full | formulas, `simulation_example_reward_config` |
| `backend/core/actions.py`, `backend/core/difficulty.py` (config part) | yes | `Action` values KEEP = 0 .. DECREASE_REPS = 6 |
| other backend modules (`core/transitions.py`, `rl/episode.py`, `safety/*`, `simulation/*`) | symbol list only (grep of `class`/`def`) | contents already described in EDU-001 docs, re-verified by developer |
| `experiments/train_agent.py` | yes, in full | CLI flags: `--agent --planning-steps --model --profile --episodes --seed --sets-per-session --reward --mask --safety`; **no flag for alpha, gamma, epsilon or reward weights** |
| `experiments/*.py` (others) | symbol / argparse list | `demo_simulation --seed --sets`; `reward_curves --seed --svg-dir`; `run_experiments --quick --seed --out-dir --profiles --include-all-model --safety --no-svg` |
| `tests/test_package_boundaries.py` | relevant lines | `FORBIDDEN_IMPORTS` now covers core, rl, safety, reward, simulation, training rules |
| `docs/DECISIONS.md` | index table + section list | D-001..D-044 statuses (only D-016..D-019 Approved) |
| `docs/EXPERIMENTS.md` | yes, in full | numbers the EXPERIMENTS_GUIDE may quote |
| `docs/RESEARCH_NOTES.md` §8-§11 | yes | verified worked examples E1-E8 (reward), H1-H7 (Q-Learning), (1-alpha)^k and the fixed point ~39 vs ~13.3 (Dyna-Q) |
| `docs/MDP_DESIGN.md`, `docs/EXERCISE_GEOMETRY.md`, `docs/ADVISOR_QUESTIONS.md` | headings | section anchors for citations; ADVISOR_QUESTIONS headings contain a personal name (must not be copied) |
| `docs/ROADMAP.md`, `README.md` | yes | both contain stale status text (see DOC-001 plan RD-4) |
| `.gitignore`, `pyproject.toml` | yes | `results/*` is git-ignored (safe place for hands-on scratch files); pytest `filterwarnings = error`, `testpaths = tests`, `pythonpath = .` |
| `references/extracted/project_specification.txt` | **not read** | Not needed: this task restates existing, already-cited design docs; no new requirement is derived from the spec. Spec citations must be copied from `docs/` (as EDU-001 did), not re-derived. |

## 2. Requirements
| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| R-1 | Read and expand (not replace, not summarise generically) the 7 existing Hebrew documents based on the actual implementation | EDU-002 TASK.md, Phase 7 intro | Approved (milestone 2 brief) |
| R-2 | Add START_HERE, HANDS_ON_GUIDE, CODE_WALKTHROUGH, EXPERIMENTS_GUIDE (DEVELOPMENT_JOURNAL and CURRENT_STATE are planned in DOC-001) | Phase 7 "Add" | Approved |
| R-3 | Hebrew with English technical terms; owner must understand architecture and code flow without memorising lines | Phase 7; CLAUDE.md §7 | Approved |
| R-4 | CODE_WALKTHROUGH: 14 steps, real files/classes/functions, small real excerpts, data movement between modules, input/output examples, no invented names or functionality | Phase 7 "CODE_WALKTHROUGH" | Approved |
| R-5 | HANDS_ON_GUIDE: per exercise 7 fields (file, object, parameter, exact command, expected behaviour, interpretation, undo); topics: difficulty levels, profiles, seeds, reward weights, alpha, gamma, epsilon, planning steps, valid actions + safety; prefer configuration over core code edits | Phase 7 "HANDS_ON_GUIDE" | Approved |
| R-6 | ALGORITHM_GUIDE: 12 listed topics with manually traceable examples, equations linked to Python code | Phase 7 "ALGORITHM_GUIDE" | Approved |
| R-7 | DATA_FLOW: 7 listed Mermaid diagrams; implemented vs planned distinguished; validate/render where possible, report if not | Phase 7 "DATA_FLOW" | Approved |
| R-8 | DEFENSE_QUESTIONS: expand with implementation-grounded answers on 11 listed topics | Phase 7 "DEFENSE_QUESTIONS" | Approved |
| R-9 | Nothing may present Proposed decisions as approved, or simulation values as clinical; no invented thresholds or references | CLAUDE.md §8; TASK.md "Approved decisions"; DECISIONS.md | Approved |
| R-10 | No personal paths, no personal names (advisor, physiotherapist, partner, git author), no patient data, no e-mail | Orchestrator handoff, point 4; CLAUDE.md §8 | Approved |
| R-11 | Every name/excerpt exists in the code; every command runs; quoted experiment numbers match `docs/EXPERIMENTS.md`; worked examples are checked by a test | Orchestrator handoff, point 2 | Approved |
| R-12 | Mermaid structural validation and link/path checks by an automated test without new dependencies; state that real rendering is not performed | Orchestrator handoff, point 3 | Approved |
| R-13 | No change to `backend/**`; no new dependency; full suite passes with warnings as errors | CLAUDE.md §6, §9; TASK.md restrictions | Approved |
| P-1 | Conventions `path::symbol` and `# source:` excerpts (§4.1), checked by test | this plan | Proposed (routine, RD-3) |
| P-2 | Hands-on scratch scripts live in git-ignored `results/hands_on/` | this plan | Proposed (routine, RD-1) |

## 3. Current state

### 3.1 What exists
Seven Hebrew documents from EDU-001 describe milestone 1 (core, spaces, episode, safety,
simulator, demo). Milestone 2 added, all **Proposed** and SIM-only: `backend/reward/` (D-034),
`backend/rl/q_learning.py` (D-035, D-037, D-038), `backend/training/runner.py` (D-036),
`backend/rl/dyna_q.py` (D-039), `backend/training/evaluation.py` and `baselines.py`
(D-040..D-043), CLIs `experiments/reward_curves.py`, `train_agent.py`, `run_experiments.py`
(+ `analysis.py`, `svg_plot.py`), docs `EXERCISE_GEOMETRY.md` (D-033) and `EXPERIMENTS.md`.
No test touches `learning/` today.

### 3.2 Outdated statements the developer must correct (non-exhaustive; developer greps for more)
Mark each correction inline with `(עודכן ב-EDU-002)` and list it in IMPLEMENTATION.md.
| File | Outdated content |
|------|------------------|
| SYSTEM_OVERVIEW | §2 table: Q-Learning, Dyna-Q, reward shown as `[עתידי]`; no rows for `backend/reward`, `backend/training`, new CLIs; banner "D-020..D-032 Proposed" (now D-020..D-044); D1: RL agent drawn as future, no reward/training; D2: no `reward`/`training` nodes, `linkStyle 7,8,9` indices will shift when edges are added; §6 "855 tests" |
| DATA_FLOW | D4 participant "סוכן עתידי" and "בשלב הזה אין סוכן"; §1-§7 otherwise valid but numbers must be re-run (simulator gained `SimulationNumericalError` in DEV-005; values expected unchanged, must be verified) |
| CODE_MAP | §1 tree and §2 cards miss reward, q_learning, dyna_q, training/*, 4 experiments files; card 2.4 says "אין טבלת Q ואין אלגוריתם"; card 2.5 "אין עדיין reward"; §3 test map lists 12 files and "855"; `action_mask` missing from spaces card; `profile_at_session` missing from profiles card |
| DESIGN_DECISIONS | banner "D-022..D-032 Proposed"; no sections for D-033..D-044; §10 "ידוע שלא הוגדרו: פונקציית reward" (now an experimental, unapproved reward exists) |
| ALGORITHM_GUIDE | intro and §5 "לא ממומש"; §1 "R לא הוגדר"; §2 "טבלת Q עתידית" |
| DEFENSE_QUESTIONS | Q1, Q5, Q6, Q19 say reward/agent not implemented; Q22 still valid but should reference the training runner boundary |
| GLOSSARY | Q-table, Q-Learning, Dyna-Q, Planning step, epsilon-greedy, Reward marked `[עתידי]`; missing terms (TD target/error, mask, MaskMode, executed vs proposed action, ModelKind, frozen evaluation, replicate, bootstrap CI, difficulty index D, easy-bias, fixed point, open-loop, etc.) |

## 4. Design and implementation steps

### 4.1 Shared conventions (apply to all learning files, also DOC-001's)
1. **Status labels** (existing, keep): `[מימוש]`, `[עתידי]`, `[SIM]`. Add `[PROP]` = engineering proposal, not approved. Every file opens with the existing banner (research prototype, not a medical device; only D-016..D-019 Approved; D-001..D-015 Preliminary/Proposed; D-020..D-044 Proposed; numbers are `[SIM]`).
2. **Symbol references:** write `path::Symbol` or `path::Class.method` (e.g. `backend/rl/q_learning.py::QLearningAgent.update`) the first time a symbol appears in a section. Paths are relative to the project root. Short forms like `core/difficulty.py` (used by EDU-001) may stay; the test resolves them under `backend/`.
3. **Code excerpts copied from source** use a fenced `python` block whose first line is `# source: <path>`. Every other non-blank line must occur verbatim (after stripping leading/trailing whitespace) in that file; elision lines are exactly `...` or `# ...`. No Hebrew comments inside excerpts: explanations go below the block. Keep excerpts short (3-15 lines).
4. **Runnable snippets** (not excerpts) use a fenced `python` block whose first line is `# snippet` and are saved by the owner under `results/hands_on/` (git-ignored). They import only public names.
5. **No `file:line` references** (line numbers rot). If one is used anyway, the test checks it.
6. **Numbers:** experiment numbers are copied from `docs/EXPERIMENTS.md` with the section cited; simulator/demo outputs are re-run and pasted as real output with seed and "נכון לגרסת הקוד הזו"; derived numbers are labelled `(נגזר)`.
7. **Privacy:** no absolute paths, no user names, no personal names of advisor, physiotherapist, partner or git author, no e-mail, no patient data. Refer to "היועץ האקדמי", "הפיזיותרפיסט/ית", "השותף לפרויקט".
8. **Mermaid style (so the validator passes and Mermaid parses Hebrew):** every flowchart node label and edge label containing non-ASCII text or any of `( ) [ ] { } < > : ; | # ,` is in double quotes; no bare node id `end`; no bidi control characters (U+200E, U+200F, U+202A..U+202E, U+2066..U+2069) inside Mermaid blocks; future components use `classDef future stroke-dasharray: 5 5` and a legend line under the diagram; sequence-diagram message text contains no `;`.

### 4.2 Documentation test (new; no dependency) — `tests/test_learning_docs.py`
Pure standard library + `ast`. Scope: `learning/*.md` except `MORNING_REPORT.md` (Orchestrator-owned).
1. `test_mermaid_blocks_are_structurally_valid` (parametrised per block):
   - first non-empty line is an allowed header: `flowchart|graph` + `TB|TD|BT|RL|LR`, `sequenceDiagram`, `stateDiagram-v2`, `classDiagram`;
   - per line, outside double-quoted spans: balanced `[]`, `()`, `{}`; even number of `"`;
   - flowchart: labels/edge labels with non-ASCII or special characters are quoted (§4.1.8); `subgraph`/`end` balanced; no node id `end`; every `linkStyle` index < number of links (count `-->`, `---`, `-.->`, `==>`, `--x`, `--o` and labelled forms);
   - sequenceDiagram: block openers `alt|opt|loop|par|rect|critical|break` balanced with `end`; every arrow line has `:`; no `;` in message text; participants declared before use or used consistently;
   - no bidi control characters anywhere in the block.
2. `test_mermaid_validator_rejects_known_bad_samples`: negative controls (unquoted Hebrew label with parentheses, unbalanced bracket, `linkStyle` out of range, missing header, unbalanced `subgraph`, bidi mark) each produce an error; one known-good sample passes. This proves the checker is not vacuous.
3. `test_relative_links_resolve`: every Markdown link `[..](target)` whose target is not `http(s):`/`mailto:` resolves to an existing file relative to the linking file (anchor part ignored; documented limitation).
4. `test_referenced_paths_exist`: every backticked token that looks like a repository path (`backend/`, `experiments/`, `tests/`, `docs/`, `learning/`, `workflow/`, `scripts/`, or short `core|rl|safety|simulation|reward|training/…py`) exists; `results/` and `references/` (git-ignored) are allow-listed as "may not exist"; any `:N` / `:N-M` suffix must be within the file length.
5. `test_symbol_references_exist`: every `path::Name` or `path::Class.method` reference is defined in that file (via `ast`: module-level `def`/`class`/assignment, or a method/attribute in the named class, including properties and dataclass fields).
6. `test_source_excerpts_match_code`: every `# source:` block satisfies §4.1.3.
7. `test_no_private_data`: no `C:\Users`, `\Users\`, `/home/`, `/Users/`, no e-mail regex match, no bidi control characters inside headings. (Names are checked by the reviewer by grep, see §11, so that the names are never written into the repository.)
8. `test_no_approved_claim_for_proposals`: no line matches `D-0(0[1-9]|1[0-5]|2\d|3\d|4[0-4])` together with `Approved`/`מאושר`/`אושר` unless the same line also contains a negation (`לא אושר`, `not approved`, `Proposed`, `Preliminary`). Keep the rule simple and document its false-positive escape in the test docstring.
9. `test_required_files_and_sections` (EDU-002 + DOC-001 structure, see AC-1, AC-4, AC-7, AC-9, AC-11 and DOC-001 AC-2/AC-8): file list; CODE_WALKTHROUGH has exactly 14 `## שלב N` headings (N = 1..14); each HANDS_ON exercise has the 7 field labels; DATA_FLOW has headings DF-1..DF-7, each followed by a mermaid block; DEFENSE_QUESTIONS contains the 11-topic mapping table; journal/CURRENT_STATE checks as in the DOC-001 plan.

The test docstring states explicitly: **"Structural checks only. Mermaid diagrams are NOT rendered (mermaid-cli is not installed and installing it would be a new dependency). Passing this test does not guarantee that GitHub or VS Code renders the diagram."**

### 4.3 Worked-example test (new) — `tests/test_learning_examples.py`
Each test computes a value with the real code and asserts the constant quoted in the docs, and also asserts that the formatted constant string occurs in the named learning file (so doc and code cannot drift silently). Use `pytest.approx(..., abs=1e-12)` for floats. Required examples (the developer verifies every expected value below; if a value differs, the code wins and the doc uses the computed value):
| ID | Example | Code path | Expected (planner hand computation) | Doc |
|----|---------|-----------|-------------------------------------|-----|
| W-1 | state index `(2,1,1)`→29, `(3,1,1)`→41, `(2,2,1)`→33, `(4,2,3)`→59, `state_at(29)` | `StateSpace.index_of`, `state_at` | as listed (already in DATA_FLOW §5) | ALGORITHM_GUIDE, CODE_WALKTHROUGH step 2 |
| W-2 | reward E1: R=5, m=5, A=0.8, Q=0.7, T=25 s, CONTINUE | `reward_for_step` with `simulation_example_reward_config()` | time per rep 5 s → s_time = (12−5)/(12−4) = 0.875; total = 0.8+0.7+0.875+1 = **3.375**; SESSION_COMPLETED **4.375**; PATIENT_QUIT example E3 **−2.875** | ALGORITHM_GUIDE, CODE_WALKTHROUGH step 9 |
| W-3 | reward of the real simulator observation of DATA_FLOW §6 (A=0.8, Q=0.94364…, T=16.4626… s, 5/5, CONTINUE) | same | 16.46/5 ≈ 3.29 s ≤ 4 → s_time = 1; total ≈ 0.8 + 0.9436 + 1 + 1 = 3.7436 (developer computes exact value) | CODE_WALKTHROUGH steps 7-9 (chains simulator → reward) |
| W-4 | TD update on the real 60×7 table, alpha 0.1, gamma 0.9, Q0 0, all-True masks: (a) `learn(29, 1, 3.375, 41, mask)` → Q[29,1] = **0.3375**; (b) `learn(41, 2, 4.375, 29, None, terminal=True)` → Q[41,2] = **0.4375**; (c) again `learn(29, 1, 3.375, 41, mask)`: y = 3.375 + 0.9·0.4375 = 3.76875, Q[29,1] = 0.3375 + 0.1·(3.76875 − 0.3375) = **0.680625**; (d) contrast: (c) as terminal would give 0.3375 + 0.1·(3.375 − 0.3375) = 0.64125 | `QLearningAgent.learn` / `update` / `td_target` | as listed | ALGORITHM_GUIDE (Bellman, TD error, terminal), CODE_WALKTHROUGH step 10 |
| W-5 | Dyna-Q planning, n = 1, LAST_OBSERVATION, fresh agent: `learn(29, 1, 3.375, 41, mask)`: direct → 0.3375; the only observed pair is (29,1); planning target 3.375 + 0.9·max Q[41,·] = 3.375 → Q = 0.3375 + 0.1·(3.375 − 0.3375) = **0.64125** = (1 − 0.9²)·3.375; `planning_updates == 1`, `real_steps == 1` | `DynaQAgent.learn`, `plan`, `plan_pair` | as listed | ALGORITHM_GUIDE (Dyna-Q, real vs simulated), CODE_WALKTHROUGH steps 11-12 |
| W-6 | n = 0 equivalence: DynaQ(n=0) and QLearning with the same seeds give identical Q-table and draws after a few `learn`/`select_action` calls | both agents | property | DEFENSE "planning steps = 0" |
| W-7 | epsilon schedule `EpsilonSchedule(0.9, 0.9999, 0).value(k)` for k = 0, 300 | `EpsilonSchedule.value` | 0.9 and 0.9·0.9999^300 (developer computes, ≈0.873) | ALGORITHM_GUIDE epsilon section |
| W-8 | difficulty index D(2,1,1) = 4/9, D(0,2,0) = 0, D(4,0,3) = 1 | `experiments/analysis.py::difficulty_index` | as listed | EXPERIMENTS_GUIDE |
| W-9 | safety override: gate with `LevelRangeConstraint((0,1,0),(3,2,2))`, state (3,1,1), INCREASE_ANGLE, `SafetyContext(completed_sets=1)` → executed KEEP, overridden, reasons `("level_range",)` | `SafetyGate.review` | as in DATA_FLOW §5 | CODE_WALKTHROUGH step 5 |
Mark the format of quoted constants in the docs exactly as asserted (e.g. `0.680625`).

### 4.4 Per-file content outlines
Target sizes are guidance (±30 %); the developer justifies larger deviations. Detailed, no filler: one concept once, other files link to it.

**A. `learning/START_HERE.md` (new, 80-130 lines)**
1. מה זה הפרויקט בשלוש שורות + אזהרת אב-טיפוס.
2. מקרא סימונים (`[מימוש]`, `[עתידי]`, `[SIM]`, `[PROP]`, סטטוסי D-xxx) — the single canonical legend; other files link here.
3. סדרי קריאה: (a) 30 דקות לפני פגישה: START_HERE → SYSTEM_OVERVIEW → CURRENT_STATE → DEFENSE_QUESTIONS; (b) שעתיים להבנת הקוד: CODE_WALKTHROUGH → ALGORITHM_GUIDE → DATA_FLOW → HANDS_ON_GUIDE; (c) לפני הגנה: DESIGN_DECISIONS → EXPERIMENTS_GUIDE → DEFENSE_QUESTIONS → DEVELOPMENT_JOURNAL.
4. טבלת כל קבצי `learning/` עם שורה אחת "מתי לקרוא" ולינק (all 13 files, MORNING_REPORT marked as Orchestrator report).
5. שלוש פקודות ראשונות (pytest, demo_simulation, train_agent short run) — taken from HANDS_ON_GUIDE, same verified commands.
6. איפה המצב הנוכחי: link to CURRENT_STATE and `workflow/STATUS.md` (authoritative status).

**B. `learning/CODE_WALKTHROUGH.md` (new, 450-650 lines)**
Intro: the backbone is `backend/training/runner.py::run_episode` (training) and `backend/training/evaluation.py::run_policy_episode` (frozen evaluation, same loop without learning). One overview Mermaid sequence diagram mapping steps 1-14 to modules. Then **exactly 14 sections `## שלב N: <title>`**, each with: (i) which file/symbol (`path::symbol`), (ii) one `# source:` excerpt, (iii) input → output example (real values, `קלט:` / `פלט:` lines), (iv) "מאיפה מגיע / לאן הולך" (data hand-off to the next step), (v) one line of status (`[PROP]` D-xxx, `[SIM]`).
| Step (brief) | Real code to trace | I/O example |
|---|---|---|
| 1 Creating a difficulty configuration | `backend/core/difficulty.py::simulation_example_config`, `DifficultyConfig`, `.level_counts`, `.settings_for`; `TrainingConfig` in runner | → (5,3,4), 60 states; settings of (2,1,1) = 90°/10°/5 |
| 2 Creating a state | `DifficultyState`, `StateSpace.index_of`/`state_at`; `INITIAL_LEVELS` in `experiments/train_agent.py` | (2,1,1) ↔ 29 (W-1) |
| 3 Enumerating valid actions | `backend/core/transitions.py::valid_actions`, `is_valid_action`; `SafetyGate.permitted_actions`; `runner.py::selection_mask` → `spaces.py::action_mask`; `MaskMode` | (2,1,1): 7 valid; (4,2,3): 4; mask array of 7 booleans |
| 4 Selecting an action | `QLearningAgent.select_action` (draw order u, then uniform or tie-break); `action_at` | ε = 0.9 → mostly explore; greedy branch with ties |
| 5 Checking safety constraints | `SafetyGate.review` → `SafetyDecision`; `LevelRangeConstraint`; `FALLBACK_ACTION` | W-9 |
| 6 Applying a transition | `apply_action` (s' = f(s, a_executed)); `make_transition` → `TransitionResult` (`is_terminal`, `is_truncated`, `ends_episode`) | (2,1,1) + INCREASE_ANGLE → (3,1,1), index 41 |
| 7 Running a simulated patient set | `SyntheticPatient.start_session`, `perform_set(settings)` | real output of DATA_FLOW §6 snippet (re-run) |
| 8 Generating performance observations | `SetObservation` vs `LatentSnapshot`, `SetResult`; runner reads only `.observation` | field list with real values |
| 9 Calculating reward components | `runner.py::reward_outcome_of`, `reward_for_step` → `RewardBreakdown` fields; `time_score`; challenge term OFF by default | W-2, W-3 |
| 10 Updating the Q-table | `QLearningAgent.learn` → `update` → `td_target` (masked max, terminal y = r, truncated bootstraps) | W-4 |
| 11 Updating the Dyna-Q model | `DynaQAgent.learn` step 2, `ModelOutcome`, `observed_pairs`, `ModelKind` | stored outcome of W-5 |
| 12 Performing planning steps | `DynaQAgent.plan`, `plan_pair`, `planning_rng` separate stream (`make_streams`) | W-5 |
| 13 Choosing the next action | loop continues with `state = next_state`; next `SafetyContext(completed_sets=t+1)`, new mask, `select_action`; for evaluation `greedy_action` / `GreedyAgentPolicy.propose` | path t = 1..N−1 |
| 14 Completing or terminating the episode | `transition.ends_episode` break; `first_set_quit` path; `decay_epsilon` per `EpsilonDecayTrigger`; `EpisodeLog`, `TrainingLog`, `run_training` | outcome table CONTINUE / SESSION_COMPLETED / PATIENT_QUIT / SAFETY_STOP with terminal/truncated |
Closing section: "מה **לא** קורה בקוד" (no MediaPipe, no Model B, no safety-stop rule — `safety_stop_rule` is a test hook only, no set index in the state, update uses the executed action, Q-6 open). Note the two different `greedy_path` functions (`experiments/train_agent.py` returns a list of tuples; `backend/training/evaluation.py` returns states) so the owner does not confuse them.

**C. `learning/HANDS_ON_GUIDE.md` (new, 350-500 lines)**
Intro: how to run (PowerShell from the project root with the existing venv), the scratch folder `results/hands_on/` (git-ignored; create with `New-Item -ItemType Directory -Force results/hands_on`), running snippets with `$env:PYTHONPATH="."; .venv\Scripts\python.exe results/hands_on/<name>.py`, the rule "never edit `backend/**` for an exercise", and the final check `git status` (must show nothing new from exercises). Each exercise is a `### תרגיל N: <title>` with exactly these 7 bold labels in this order: **קובץ לפתוח**, **מה לבדוק** (class/config/function), **פרמטר לשינוי**, **פקודה**, **התנהגות צפויה**, **איך לפרש**, **איך לבטל**. "Expected behaviour" quotes real output recorded by the developer (short, with seed), plus a qualitative statement that survives seed changes.
| # | Topic (brief) | Mechanism (configuration-level) |
|---|---|---|
| 1 | Difficulty levels | snippet: `DifficultyConfig(...)` with 4 angles → `StateSpace(...).size` 48, valid-action counts change; compare with `simulation_example_config()`; also `demo_simulation --seed 2026` sections [1]-[2] |
| 2 | Patient profiles | `train_agent --profile limited` vs `--profile intermediate` (short episodes) — quits/first-set quits columns |
| 3 | Random seeds | same command with `--seed 2026` twice (identical output) and `--seed 7` (different); explain `make_streams` 3 streams |
| 4 | Reward weights | snippet: `dataclasses.replace(simulation_example_reward_config(), quit_penalty=…, time_weight=…)` on the E1 observation and in a short `run_training`; plus CLI `--reward challenge` |
| 5 | Learning rate alpha | snippet: `QLearningConfig(learning_rate=…, discount=0.9, epsilon=EpsilonSchedule(0.9, 0.9999, 0.0))` → `QLearningAgent` → `run_training`; observe Q-table range / W-4 recomputed with alpha 0.5 |
| 6 | Discount gamma | same snippet with `discount` 0.0 / 0.9; relate to r̄/(1−γ) |
| 7 | Exploration epsilon | same snippet with `EpsilonSchedule(initial=0.1, …)` vs 0.9; greedy path and override/visit counts |
| 8 | Dyna-Q planning steps | CLI `--agent dyna-q --planning-steps 0` vs `5` vs `100`, counters line `planning updates = n · real steps`; n = 0 equals Q-Learning |
| 9 | Valid actions | snippet: `valid_actions` at corner (0,0,0) and (4,2,3); `apply_action` invalid → `InvalidActionError` (show the message) |
| 10 | Safety constraints | CLI `--safety level-range` with `--mask permitted` (overrides 0) vs `--mask valid` (overrides > 0); interpret Q-6 |
| 11 (optional) | Dyna-Q model kind | `--model all` vs `last` |
| 12 (optional) | Mini experiment | `run_experiments --quick --out-dir results/quick` and where to read `summary.md` (link to EXPERIMENTS_GUIDE) |
Runtime rule: every command finishes in ≤ 60 s on the developer machine (use `--episodes 100` or less for Dyna-Q n = 100; measure and record). "How to undo": CLI changes need no undo; snippets: delete `results/hands_on/<file>`; never commit `results/`. A closing table maps the 9 brief topics to exercise numbers.

**D. `learning/EXPERIMENTS_GUIDE.md` (new, 200-300 lines)**
1. מה נשאל (H1, H2, H2b, H3) in plain Hebrew, with the honest answer summary copied from `docs/EXPERIMENTS.md` §9 (not re-interpreted).
2. איך הניסוי בנוי: training vs frozen evaluation (`evaluate_policy`, `GreedyAgentPolicy`, `FixedPolicy`, `RuleBasedPolicy`), seed key scheme (`seed_sequence`, families 0-3), replicate as unit, bootstrap CI, verdict rule (CI > 0 / < 0 / else).
3. מדדים: completion, quit, accuracy, quality, D (W-8), discounted return; why D is reported next to every reward number (easy-bias, RESEARCH_NOTES §8.4).
4. איך להריץ: quick and default commands with runtimes from EXPERIMENTS.md §2; output files and how to open `summary.md`, `eval_runs.csv`, `svg/`.
5. How to read one table row and one hypothesis cell (worked reading of one H2 row, numbers copied).
6. Key results table (a subset of §8.2, copied verbatim, source cited), "מה זה **לא** מראה" (§9.6, §10 caveats), Q-values not comparable across methods (~39 vs ~13.3).
Rule: every number with ≥ 3 decimals must occur verbatim in `docs/EXPERIMENTS.md` (test in §4.2, item 9 extension; lines containing `(נגזר)` exempt).

**E. Expanded `SYSTEM_OVERVIEW.md` (target 170-220 lines)**
Keep §1-§6. Update §2 table (all milestone-2 components `[מימוש]` + `[PROP]`/`[SIM]`; Model B, MediaPipe, API, DB, frontend `[עתידי]`), §3 add module paragraphs for `reward`, `training` and the new CLIs, update D1 (agent, reward, training implemented; camera/MediaPipe/API/DB/frontend future) and D2 (add `reward`, `training` and the forbidden edges from `FORBIDDEN_IMPORTS`; recompute `linkStyle` indices), §6 commands (add train_agent, reward_curves, run_experiments quick) and test count from the developer's final run (written as "בזמן הכתיבה"). Link START_HERE and CURRENT_STATE.

**F. Expanded `DATA_FLOW.md` (target 350-450 lines)**
Keep §1-§7 (re-verify all numbers by re-running; D3/D5 unchanged unless wrong; D4 updated: real agent, mask, learn call). Add a section with the 7 required diagrams, each under `### DF-n`:
| ID | Diagram (brief) | Type | Content |
|---|---|---|---|
| DF-1 | Current implemented architecture | flowchart | packages core, rl, safety, simulation, reward, training, experiments with real import directions (from `FORBIDDEN_IMPORTS` and actual imports); key symbols per node |
| DF-2 | Planned complete architecture | flowchart | DF-1 + camera, MediaPipe, motion analysis / geometry adapter (D-033), API, DB, frontend, Model B as `future` class; legend |
| DF-3 | Full simulation sequence | sequenceDiagram | `run_training` → `run_episode`: start_session, set 1, loop t = 1..N−1 (mask, select_action, review, apply_action, perform_set, make_transition, reward_for_step, learn), end/decay |
| DF-4 | Q-Learning update flow | flowchart | inputs (s, a_x, r, s', mask', flags) → `td_target` branches terminal / continue / truncated → masked max → `update` → counters in `learn` |
| DF-5 | Dyna-Q direct + planning | flowchart or sequence | direct update → model store (LAST vs ALL) → loop n: sample pair with `planning_rng` → `plan_pair` → same `update` |
| DF-6 | Safety override flow | flowchart | proposed action → valid? (no: `InvalidActionError`) → in every constraint's permitted set? → execute / fallback KEEP + reasons → learned action = executed (D-037) |
| DF-7 | Reward calculation flow | flowchart | observation fields validation → scores s_acc, s_q, s_time, s_comp → weights → bonus / penalty by `RewardOutcome` → challenge (OFF) → `fsum` total; missing → 0 |
Each diagram: 1-3 sentences below it on what is implemented vs planned and a pointer to CODE_WALKTHROUGH step numbers.

**G. Expanded `CODE_MAP.md` (target 280-350 lines)**
Keep the card format. Update tree; update cards 2.4, 2.5, 2.7 (`profile_at_session`), 2.8 (`SimulationNumericalError`); add cards: 2.10 `reward/set_reward.py`, 2.11 `rl/q_learning.py`, 2.12 `rl/dyna_q.py`, 2.13 `training/runner.py`, 2.14 `training/evaluation.py`, 2.15 `training/baselines.py`, 2.16 `experiments/train_agent.py`, 2.17 `experiments/reward_curves.py`, 2.18 `experiments/run_experiments.py` + `analysis.py` + `svg_plot.py`. §3 test map: add every new test file with its `test_` function count (developer counts) and the new `tests/test_learning_docs.py`, `tests/test_learning_examples.py`; total from the final run. §4 limitations: add DEV-005..DEV-008 review findings that remain open (developer reads the REVIEW files).

**H. Expanded `DESIGN_DECISIONS.md` (target 200-260 lines)**
Keep §1-§10; update banner and §10. Add one section per D-033..D-044 in the existing format (החלטה / סטטוס Proposed / למה / חלופות / בקוד / פתוח), content taken from `docs/DECISIONS.md` rationale sections, not invented. Add a short "החלטות שלא אושרו ולמה" table (which parameter, who must approve: advisor / physiotherapist / owner).

**I. Expanded `ALGORITHM_GUIDE.md` (target 300-420 lines)**
Keep §1-§4, §6. Replace §5 ("future") by implemented sections, keeping the old intuition text where still correct (mark updated). One subsection per brief topic, each with equation, Python link (`path::symbol` + short `# source:` excerpt) and a hand-traceable example:
| Topic (brief) | Section content | Example |
|---|---|---|
| State space and action space | Model A, |S| = 60, |A| = 7, `Action` values 0..6 | — |
| State indexing | existing §2 | W-1 |
| Transition semantics | deterministic f, stochastic patient outcome, executed vs proposed action | (2,1,1)+INCREASE_ZONE |
| Reward calculation | EQ9 components, formulas from `set_reward.py` docstring, sign rules per outcome | W-2, W-3 |
| Q-table structure | `np.full((n_states, n_actions), Q0)`, `update_counts`, masks | — |
| Bellman update | target y and update rule; masked max | W-4 |
| Temporal-difference error | δ = y − Q(s,a) returned by `update` | W-4 deltas |
| Epsilon-greedy exploration | draw order, tie-break, `greedy_action` vs `select_action`, schedule | W-7 |
| Dyna-Q internal model | `ModelOutcome`, LAST vs ALL, uniform over observed pairs | W-5 |
| Real versus simulated updates | `real_steps` vs `planning_updates`, (1−α)^k loss of averaging, fixed point r̄/(1−γ) ≈ 39 vs real ≈ 13.3 (RESEARCH_NOTES §10.3) | W-5 |
| Terminal-state behaviour | terminal y = r, truncated bootstraps, mask None on terminal; non-Markov termination (same (s,a) CONTINUE at t < N, terminal at N) | W-4(d) |
| Limitations of the Markov assumption | existing §1 text + latent fatigue/capacity, missing set index, open-loop greedy policy within a session | — |

**J. Expanded `DEFENSE_QUESTIONS.md` (target 200-280 lines)**
Keep questions 1-22 (fix outdated answers, mark updated). Add section ו (23+) with at least one question per brief topic and a mapping table "נושא מהבריף → מספר שאלה":
Why Dyna-Q; why tabular is sufficient; why an independent simulator; why safety separate from RL; what changes when planning steps = 0 (W-6, `dyna_q_n0` = `q_learning` sanity check in EXPERIMENTS §8.1); how rewards influence future actions (TD target → greedy argmax; easy-bias); how invalid actions are prevented (mask + `InvalidActionError` + gate); how stochastic behaviour affects the model (LAST_OBSERVATION bias, (1−α)^k, CRN limits R-2); why results do not establish clinical effectiveness; how the algorithm could later connect to MediaPipe and the frontend (D-033 adapter, `SessionPatient` protocol replaced by a camera-backed source producing the same observation fields, API layer depends on core/rl; all `[עתידי]`); which parameters remain unapproved and why (table: alpha, gamma, epsilon, Q0, N, start state, reward weights and thresholds, challenge band, rule thresholds, profile values, difficulty levels, level-range gate, planning steps; who approves). Each answer: 3-8 lines, cites `path::symbol` or a doc section, states the status.

**K. Expanded `GLOSSARY.md` (target 130-170 lines)**
Remove `[עתידי]` where implemented (mark updated); add a section "למידה ואימון" and "ניסויים" with the missing terms of §3.2, each with "איפה" pointing to a `path::symbol` or a learning section.

### 4.5 Implementation split (ordered developer calls; each self-contained)
Call 1 is DOC-001 part A (journal history, see DOC-001 plan). Calls 2-3 below are EDU-002; call 3 also finishes DOC-001.
- **Call 2 (EDU-002 A):** `tests/test_learning_docs.py`, `tests/test_learning_examples.py`; CODE_WALKTHROUGH, ALGORITHM_GUIDE, DATA_FLOW. Run the new tests on all `learning/*.md` (including the journal from call 1; fix any journal link/path issues found). Write `EDU-002/IMPLEMENTATION.md` "Cycle 1 — call 2".
- **Call 3 (EDU-002 B + DOC-001 B):** HANDS_ON_GUIDE (run every command), EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP, DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE; then DOC-001 part B (journal entries EDU-002 and DOC-001, CURRENT_STATE). Full suite. Append "Cycle 1 — call 3" to both IMPLEMENTATION files.
- If context pressure is visible, the Orchestrator may split call 3 into **3a** (HANDS_ON_GUIDE, EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP) and **3b** (DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE, DOC-001 B).

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `learning/START_HERE.md`, `CODE_WALKTHROUGH.md`, `HANDS_ON_GUIDE.md`, `EXPERIMENTS_GUIDE.md` | create | developer |
| `learning/SYSTEM_OVERVIEW.md`, `DATA_FLOW.md`, `CODE_MAP.md`, `DESIGN_DECISIONS.md`, `ALGORITHM_GUIDE.md`, `DEFENSE_QUESTIONS.md`, `GLOSSARY.md` | expand, correct outdated statements | developer |
| `tests/test_learning_docs.py`, `tests/test_learning_examples.py` | create | developer |
| `workflow/tasks/EDU-002/IMPLEMENTATION.md` | create (Cycle 1, per call) | developer |
| `tests/review/test_edu002_independent.py` (optional) | create | reviewer |
| `workflow/tasks/EDU-002/REVIEW.md` | create | reviewer |
| `learning/MORNING_REPORT.md`, `CLAUDE.md`, `backend/**`, `docs/**` | **no change** in EDU-002 | — |

### Expected mathematical behaviour
All formulas the documents state must equal the code: index `(a·n_z + z)·n_r + r`; `s' = f(s, a_executed)`; reward `fsum(w_a s_acc, w_q s_q, w_t s_time, w_c s_comp, b·[completed], challenge, −P·[quit])` with s_time piecewise linear between 4 s and 12 s per repetition `[SIM]`; TD target `y = r` (terminal) else `r + γ·max_{a'∈M(s')} Q(s',a')`; update `Q ← Q + α(y − Q)`, δ = y − Q; ε_k = max(ε_min, ε0·d^k); Dyna-Q planning reuses `update` on uniformly sampled observed pairs, never touches unobserved entries, n = 0 equals Q-Learning; repeated planning on one fixed target: `Q − y ← (1 − α)^k (Q − y)`. Edge cases to show: terminal mask None; truncated bootstraps; first-set quit has no step and no learning; KEEP always in every mask; invalid action raises, never silently KEEP.

## 5. Risks and dependencies
- **Depends on DOC-001 call 1** only for link targets (`DEVELOPMENT_JOURNAL.md`, `CURRENT_STATE.md`); START_HERE links are validated after call 3.
- **Doc tests couple docs to code** (intended): a later refactor will fail `test_symbol_references_exist` / `test_source_excerpts_match_code` until docs are updated. This enforces CLAUDE.md §7; documented in the test docstring.
- **Mermaid parsing is only approximated**; a diagram may pass the structural test and still fail in a renderer. Mitigation: conservative style rules (§4.1.8), negative controls, and an explicit owner action "open in VS Code/GitHub preview" in IMPLEMENTATION.md.
- **Hebrew + Mermaid**: unquoted Hebrew or bidi marks break parsing; the test forbids both.
- **Runtime of hands-on commands**: Dyna-Q n = 100 with 300 episodes may be slow; use ≤ 100 episodes and record measured times.
- **Outputs depend on seed and code version**; every pasted output states the seed and "נכון לגרסת הקוד הזו".
- **False positives** of the "Approved" grep rule; mitigated by the negation escape.
- **Scope creep**: adding CLI flags for alpha/gamma/epsilon is tempting; it is out of scope (RD-1).
- **Privacy**: names appear in `docs/ADVISOR_QUESTIONS.md` headings and in git metadata; must not be copied.

## 6. Decisions required (human approval)
All are routine and reversible (delegable to the Orchestrator under the milestone 2 authorization). None is clinical.
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| RD-1 | How do hands-on exercises change alpha, gamma, epsilon and reward weights, which have no CLI flag? | (a) runnable snippets saved under git-ignored `results/hands_on/`, building configs with public constructors / `dataclasses.replace`; (b) add CLI flags to `experiments/train_agent.py` (code change + tests, outside EDU-002 scope) | (a); (b) deferred | architectural (tooling) |
| RD-2 | Add two documentation tests to the normal suite (`tests/test_learning_docs.py`, `tests/test_learning_examples.py`) | (a) yes, in `tests/`; (b) a script in `scripts/` run manually | (a): mechanical review, drift detection, no dependency | architectural (tooling) |
| RD-3 | Adopt the `path::symbol` and `# source:` conventions in `learning/` | yes / no | yes | documentation convention |
| RD-4 | Mermaid: structural validation only, no rendering | (a) as planned; (b) install mermaid-cli (new dependency, network) | (a); state the limitation | dependency |
Not approvable by the Orchestrator and **not** to be resolved in the documents (document as open): Q-6 (learn from proposed vs executed action), Q-16 / A-5 (safety stop truncated), A-1 (decision per set), A-3 / D-008 (Model B), A-6 (reward definition and weights), A-7 (alpha/epsilon source), every `[SIM]` value, the challenge band and rule thresholds, the level-range gate, D-033 geometry representation.

## 7. Acceptance criteria
- **AC-1 Files.** The 11 files exist: 7 existing + `START_HERE.md`, `CODE_WALKTHROUGH.md`, `HANDS_ON_GUIDE.md`, `EXPERIMENTS_GUIDE.md`. `git diff --quiet -- learning/MORNING_REPORT.md CLAUDE.md backend/` succeeds (no change); the only permitted `docs/**` / `README.md` edits are the DOC-001 RD-4 status-line corrections (if approved), listed in DOC-001's IMPLEMENTATION.md.
- **AC-2 Preservation.** For each of the 7 existing files, every `##` heading of `git show 0c7b9c8:learning/<file>` still exists (renames listed in IMPLEMENTATION.md with reason) and the line count did not decrease. Existing numeric examples (DATA_FLOW §5-§6, valid-action counts) were re-run; IMPLEMENTATION.md pastes the new output and states "unchanged" or lists corrections.
- **AC-3 Outdated content corrected.** Every item in §3.2 is fixed and marked `(עודכן ב-EDU-002)`; `grep -n "855" learning/{SYSTEM_OVERVIEW,CODE_MAP}.md` returns nothing; no Q-Learning / Dyna-Q / reward / Q-table row or term is labelled `[עתידי]` in SYSTEM_OVERVIEW, ALGORITHM_GUIDE, GLOSSARY.
- **AC-4 CODE_WALKTHROUGH.** Exactly 14 `## שלב N:` headings in brief order; each contains ≥ 1 `path::symbol`, ≥ 1 `# source:` excerpt, a `קלט:` and a `פלט:` line, and a data hand-off sentence; an overview diagram exists; the "מה לא קורה בקוד" section exists.
- **AC-5 Symbols.** `test_symbol_references_exist` and `test_referenced_paths_exist` pass for all learning files; reviewer spot-checks ≥ 15 symbols with grep.
- **AC-6 Excerpts.** `test_source_excerpts_match_code` passes; ≥ 14 excerpts in CODE_WALKTHROUGH and ≥ 6 in ALGORITHM_GUIDE.
- **AC-7 HANDS_ON.** ≥ 10 exercises; each has the 7 labels in order (test); the topic table covers all 9 brief topics; IMPLEMENTATION.md records for **every** command: exact command, exit code, wall-clock time (≤ 60 s), and the output lines quoted in the guide; no exercise edits `backend/**`; `git status --porcelain` after the runs shows no new tracked change caused by exercises (scratch files only under `results/`).
- **AC-8 ALGORITHM_GUIDE.** One section per each of the 12 brief topics (mapping table at the top); each section has an equation and a `path::symbol`; worked examples W-1, W-2, W-4, W-5, W-7 appear with the exact constants asserted in `tests/test_learning_examples.py`.
- **AC-9 DATA_FLOW.** Headings `DF-1`..`DF-7`, each followed by a Mermaid block of the planned type; DF-1 shows only implemented packages and its edges agree with `FORBIDDEN_IMPORTS` and actual imports; DF-2 marks every non-implemented component with the `future` class and a legend.
- **AC-10 Mermaid.** `test_mermaid_blocks_are_structurally_valid` passes for every block in `learning/*.md` (except MORNING_REPORT) and `test_mermaid_validator_rejects_known_bad_samples` passes; IMPLEMENTATION.md says verbatim that rendering was not performed and why, and lists the diagrams for an owner preview check.
- **AC-11 DEFENSE_QUESTIONS.** Questions 1-22 kept; ≥ 11 new questions; the mapping table lists all 11 brief topics with a question number; each new answer cites a `path::symbol` or a doc section and a status label.
- **AC-12 EXPERIMENTS_GUIDE.** Sections 1-6 of §4.4.D exist; every number with ≥ 3 decimals occurs verbatim in `docs/EXPERIMENTS.md` (test), except lines marked `(נגזר)`; the caveats "not clinical" and "high reward is not benefit" appear.
- **AC-13 START_HERE.** Contains the canonical legend, 3 reading paths, a table linking all files of `learning/` (links resolve), and the verified first commands.
- **AC-14 Status honesty.** `test_no_approved_claim_for_proposals` passes; every new/expanded file carries the banner of §4.1.1 or links to the START_HERE legend; every numeric parameter in HANDS_ON / ALGORITHM / EXPERIMENTS guides is labelled `[SIM]`, `[REQ]` or `[PROP]`.
- **AC-15 Privacy.** `test_no_private_data` passes; reviewer grep for the names in the headings of `docs/ADVISOR_QUESTIONS.md`, the git author name and the partner name finds nothing in `learning/` (except MORNING_REPORT, out of scope).
- **AC-16 Tests.** Full suite `.venv/Scripts/python.exe -m pytest` passes (warnings are errors); count reported (was 1570); `requirements.txt` and `pyproject.toml` unchanged.
- **AC-17 Size.** Each file within its target size ±30 % or the deviation is justified in IMPLEMENTATION.md.

## 8. Test strategy
- **Developer tests:** `tests/test_learning_docs.py` (§4.2) and `tests/test_learning_examples.py` (§4.3); run the full suite after each call. Manual: run every HANDS_ON command, the DATA_FLOW §6 snippet, `demo_simulation --seed 2026`.
- **Independent reviewer tests (optional, `tests/review/test_edu002_independent.py`):** recompute W-2, W-4, W-5 from first principles (plain arithmetic, no agent code) and compare with the doc strings; randomly sample 10 `path::symbol` references and check with `inspect`; re-run 3 hands-on commands (one CLI, one snippet, one safety) and compare the quoted output.
- **Parallel test design allowed?** No: the reviewer writes after the developer's final call; ownership `tests/` (developer) vs `tests/review/` (reviewer).

## 9. Deferred (out of scope)
- CLI flags for alpha/gamma/epsilon/reward weights in `train_agent.py` (RD-1 b).
- Real Mermaid rendering (mermaid-cli), HTML/PDF export of learning material.
- Changes to `docs/**` content (except none here; DOC-001 RD-4 handles README/ROADMAP status lines).
- Any code change, MediaPipe, API, frontend, DB, auth, Model B, new experiments.
- Translating `docs/` into Hebrew.

## 10. Developer handoff prompts
Call 1 is in `workflow/tasks/DOC-001/PLAN.md` §10. Run calls in order 1 → 2 → 3.

### Call 2 (EDU-002 part A)
```
Task ID: EDU-002 (call 2 of 3; call 1 = DOC-001 part A is done)
Input files: workflow/tasks/EDU-002/{TASK,PLAN}.md (PLAN §4.1-§4.4 B, F, I are binding), CLAUDE.md,
  learning/{ALGORITHM_GUIDE,DATA_FLOW,SYSTEM_OVERVIEW,CODE_MAP}.md, learning/DEVELOPMENT_JOURNAL.md (from call 1),
  backend/** (read the code you cite), experiments/train_agent.py, docs/RESEARCH_NOTES.md §8-§10,
  docs/DECISIONS.md, tests/test_package_boundaries.py.
Approved decisions: milestone 2 authorization (routine reversible decisions pre-approved, gate A delegated);
  D-016..D-019 Approved; D-001..D-015 Preliminary/Proposed; D-020..D-044 Proposed. RD-1..RD-4 as decided by
  the Orchestrator (recorded in TASK.md approvals log).
Expected outputs: tests/test_learning_docs.py (PLAN §4.2), tests/test_learning_examples.py (PLAN §4.3, W-1..W-9);
  learning/CODE_WALKTHROUGH.md (new, §4.4 B), learning/ALGORITHM_GUIDE.md (expanded, §4.4 I),
  learning/DATA_FLOW.md (expanded, §4.4 F, DF-1..DF-7); workflow/tasks/EDU-002/IMPLEMENTATION.md "Cycle 1 — call 2".
Scope restrictions: write only learning/*.md (not MORNING_REPORT.md), the two test files and IMPLEMENTATION.md.
  No change to backend/**, docs/**, CLAUDE.md, requirements, pyproject. No new dependency. No commit.
  Hebrew prose with English technical terms; no personal names, paths, e-mails.
Acceptance criteria: EDU-002 AC-2 (for the 3 expanded files), AC-3 (their items), AC-4, AC-5, AC-6, AC-8, AC-9,
  AC-10, AC-14, AC-15, AC-16.
Instructions:
 1. Write the test files first, including the negative controls; run them against the current learning/ files
    (existing EDU-001 diagrams and the call-1 journal) and fix any violation in those files.
 2. Compute every worked example with the real code; if a planner value differs, the code wins: use the computed
    value and note the difference in IMPLEMENTATION.md.
 3. Re-run the DATA_FLOW §5/§6 snippets and demo sections; paste fresh output in IMPLEMENTATION.md.
 4. Every excerpt starts with "# source: <path>"; every symbol uses path::symbol; no file:line references.
 5. Keep all existing sections; mark corrections "(עודכן ב-EDU-002)"; do not invent function names or behaviour;
    say explicitly what is NOT implemented (Model B, safety-stop rule, set index, MediaPipe).
 6. State in IMPLEMENTATION.md that Mermaid rendering was not performed (no mermaid-cli; structural test only)
    and list the diagrams for an owner preview.
 7. Run .venv/Scripts/python.exe -m pytest; report the count. Report files changed and open issues.
```

### Call 3 (EDU-002 part B + DOC-001 part B)
```
Task ID: EDU-002 (call 3 of 3) and DOC-001 (part B)
Input files: workflow/tasks/EDU-002/{TASK,PLAN,IMPLEMENTATION}.md, workflow/tasks/DOC-001/{TASK,PLAN,IMPLEMENTATION}.md,
  CLAUDE.md, all learning/*.md, tests/test_learning_docs.py, tests/test_learning_examples.py, backend/**,
  experiments/*.py, docs/{EXPERIMENTS,DECISIONS,RESEARCH_NOTES,MDP_DESIGN,ADVISOR_QUESTIONS,ROADMAP}.md,
  workflow/STATUS.md, workflow/TASKS.md, .gitignore.
Approved decisions: as in call 2, plus the Orchestrator's answers to DOC-001 RD-4..RD-7.
Expected outputs: learning/HANDS_ON_GUIDE.md, EXPERIMENTS_GUIDE.md, START_HERE.md (new);
  SYSTEM_OVERVIEW.md, CODE_MAP.md, DESIGN_DECISIONS.md, DEFENSE_QUESTIONS.md, GLOSSARY.md (expanded) per EDU-002
  PLAN §4.4 A, C, D, E, G, H, J, K; DOC-001 part B per DOC-001 PLAN (journal entries EDU-002 and DOC-001,
  learning/CURRENT_STATE.md); extend tests/test_learning_docs.py with the structure checks of EDU-002 AC-7, AC-11,
  AC-12, AC-13 and DOC-001 AC-2, AC-4, AC-8; "Cycle 1 — call 3" in both IMPLEMENTATION.md files.
Scope restrictions: as in call 2. Hands-on scratch scripts only under results/hands_on/ (git-ignored), deleted or
  left untracked; never edit backend/** for an exercise.
Acceptance criteria: EDU-002 AC-1..AC-17; DOC-001 AC-1..AC-13.
Instructions:
 1. Run every HANDS_ON command yourself (PowerShell, project root, existing venv), each <= 60 s; record command,
    exit code, time and quoted output in IMPLEMENTATION.md; quote only real output.
 2. Copy experiment numbers verbatim from docs/EXPERIMENTS.md with section reference; mark derived numbers "(נגזר)".
 3. DESIGN_DECISIONS: D-033..D-044 from docs/DECISIONS.md rationale sections only; status Proposed.
 4. DEFENSE_QUESTIONS: keep 1-22, add >= 11 questions with the brief-topic mapping table.
 5. Write CURRENT_STATE last, after the full suite has passed, from `git status --porcelain`, `git branch --show-current`,
    `git log --oneline -n 10` taken at that moment.
 6. Run .venv/Scripts/python.exe -m pytest; then `git status`; report everything per CLAUDE.md §9.
```

## 11. Reviewer handoff prompt
```
Task ID: EDU-002 (reviewer: Sonnet; one review for the task, after developer call 3)
Input files: workflow/tasks/EDU-002/{TASK,PLAN,IMPLEMENTATION}.md, learning/*.md (not MORNING_REPORT.md),
  tests/test_learning_docs.py, tests/test_learning_examples.py, backend/**, experiments/*.py, docs/EXPERIMENTS.md,
  docs/DECISIONS.md, git baseline `git show 0c7b9c8:learning/<file>`.
Approved decisions: milestone 2 authorization; D-016..D-019 Approved; D-001..D-015 Preliminary/Proposed;
  D-020..D-044 Proposed; RD-1..RD-4 as recorded in TASK.md.
Expected outputs: workflow/tasks/EDU-002/REVIEW.md (Cycle 1) with verdict APPROVED / CHANGES_REQUIRED / BLOCKED;
  optional tests/review/test_edu002_independent.py.
Scope restrictions: write only REVIEW.md and tests/review/**. No commit.
Acceptance criteria: EDU-002 AC-1..AC-17 (PLAN §7). Check each one and state evidence.
Instructions:
 1. Run the full suite; then run the doc tests alone and read them: are the Mermaid checks and negative controls
    real (not vacuous)? Does the excerpt check really compare with source lines?
 2. Preservation: compare every original ## heading and line count with `git show 0c7b9c8:learning/<file>`.
 3. Pick >= 15 symbols and >= 5 excerpts at random and verify by hand (grep/inspect).
 4. Re-run >= 3 HANDS_ON commands (one CLI, one snippet, one safety/mask) and compare with the quoted output;
    confirm `git status` shows no tracked change from them.
 5. Recompute W-2, W-4, W-5 by hand.
 6. Check that no Proposed decision or [SIM] value is presented as approved or clinical, that open questions
    (Q-6, Q-16, A-1, A-3, A-6, A-7) are described as open, and that nothing invents functionality.
 7. Privacy: grep learning/ for absolute paths, e-mails, and for the personal names found in the headings of
    docs/ADVISOR_QUESTIONS.md, in `git log --format=%an`, and the partner's name if known; none may appear
    (MORNING_REPORT.md excluded). Do not write any such name into REVIEW.md.
 8. Note that Mermaid rendering is not performed; if a renderer is available to you, say so; otherwise state it.
 9. Findings as R-n with severity; at most 2 correction cycles for the task.
```
