# Adaptive Shoulder Rehabilitation — Developer Guide

> Research prototype for a final-year Software Engineering project. **Not a medical device.**
> Every clinical threshold, difficulty value and simulation parameter in this repository is a
> simulation setting marked `[SIM]` and still needs validation by a qualified professional.

This guide describes the working tree as it is after the integration task **INT-001**
(2026-12-20). Nothing described here has been committed; see section 7.

---

## 1. Project Overview

Patients recovering from a shoulder injury repeat the **Clock Exercise**: they raise the arm to
targets drawn like the hours of a clock around the shoulder. Doing it alone at home has two problems:
nobody checks the movement, and the difficulty never adapts. If it is too hard the patient gives up;
if it is too easy there is no progress.

The system solves both:

- A **phone or laptop camera** with **MediaPipe Pose** tracks the arm and draws the clock around the
  patient, counts hits and misses, and measures movement quality (body lean, shoulder hiking).
- After each set, a **reinforcement-learning agent (Dyna-Q)** chooses the difficulty of the next set
  (target angle, size of the target zone, number of repetitions), based on how the patient performed.
- An **independent safety layer** always has the final say over the agent's choice.
- A **physiotherapist view** shows each connected patient's progress and *why* the agent made each
  decision.

Main features: camera-based exercise with voice guidance, per-arm adaptive difficulty, an agent that
keeps learning per patient and per arm, offline use (PWA), progress charts and CSV export, a demo
mode with simulated patients, an accuracy-test tool for the trial, and a Python research backend with
a patient simulator, experiments and roughly 2,400 automated tests.

## 2. System Architecture

The project has **two halves that share one mathematical model**:

| Part | Technology | Where | Role |
|---|---|---|---|
| Web app (frontend, the team's work) | Plain JavaScript ES modules, HTML/CSS, MediaPipe Pose, Firebase Auth + Firestore, Service Worker | `docs/` | What the patient and physiotherapist use. Runs fully in the browser. |
| Research backend (Amit's work) | Python 3.11, NumPy, pytest | `backend/`, `experiments/`, `scripts/`, `tests/` | The reference implementation of the MDP, reward, Q-Learning/Dyna-Q, safety rules and the patient simulator; trains the agent the app starts from. |

**There is no HTTP API between them.** They communicate through **generated files**:

```
backend/ (Python)                       docs/ (web app)
  core/difficulty.py ──export_web_model.py──►  js/model/model_a.js          (levels, actions)
                                          └─►  tests/golden/model_a_golden.json (expected values)
  rl/model_b.py + training/model_b_runner.py
                    ──pretrain_web_agent.py──►  js/model/dyna_q_prior.json   (pre-trained Q-table)
```

The JavaScript files `reward.js`, `rl.js`, `learner.js` and `difficulty.js` are ports of the Python
code. `docs/tests/logic.test.mjs` checks them against the golden file, so the two sides cannot drift
apart silently. **Never edit `docs/js/model/*` by hand**; regenerate them from Python.

Folder structure:

```
AdaptiveShoulderRehabilitation/
├── backend/                 Python research backend (no web framework, no database)
│   ├── core/                difficulty levels, actions, transitions, performance levels (Model B)
│   ├── reward/              set reward (EQ9 + optimal challenge + change cost) and experimental strategies
│   ├── rl/                  state spaces, Q-Learning, Dyna-Q, Model B, episode semantics
│   ├── safety/              independent safety gate and constraints (incl. accuracy direction guards)
│   ├── simulation/          synthetic patients and six profiles
│   └── training/            training runners (Model A, Model B), evaluation, rule baseline, reward dispatch
├── experiments/             CLI experiments (training demo, pre-registered experiment, reward analysis)
├── scripts/                 web-model export, pre-training, evaluation, trial analysis, docx extraction
├── tests/                   pytest suite; tests/review/ = independent reviewer tests
├── docs/                    web app (index.html, js/, css/, sw.js, tests/) AND design docs (*.md)
├── learning/                owner learning material (Hebrew), development journal, current state
├── workflow/                multi-agent workflow: STATUS, TASKS, per-task records
├── firestore.rules          Firestore security rules (publish via the Firebase Console)
├── .claude/                 agent definitions (planner, developer, reviewer) and the ownership hook
├── CLAUDE.md, AGENTS.md     development instructions (AGENTS.md / .codex/ = Codex port, owner's files)
└── AMIT.md                  this guide
```

Layering rules (enforced by tests): `backend.rl` imports no CV/web/database library; `core` depends on
nothing else in `backend`; safety is independent of the learning agent.

## 3. How to Run the System

All commands are for **Windows PowerShell**, run from the project root. They were run on this
machine during INT-001 (see section 9).

### 3.1 Prerequisites

- Python **3.11** (the project venv uses 3.11.9). The `.venv` folder already exists; do not recreate it.
- Node.js (only for the web-app logic tests; v24.16.0 was used).
- A modern browser (Chrome/Edge) with a webcam for the real exercise.
- Internet access on first load (Firebase, MediaPipe from CDN). Afterwards the app works offline.

### 3.2 Open the project in VS Code

```powershell
cd "C:\Users\amitr\OneDrive\Desktop\תקייה עמית\פרוייקט סוף\AdaptiveShoulderRehabilitation"
code .
```

In VS Code: `Ctrl+Shift+P` → **Python: Select Interpreter** → `.venv\Scripts\python.exe`.
Open a terminal with `` Ctrl+` `` (PowerShell).

### 3.3 Activate the virtual environment and install dependencies

```powershell
.\.venv\Scripts\Activate.ps1
# If PowerShell blocks the script: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install -r requirements.txt     # numpy==2.4.6, pytest==9.2.0
```

You can also skip activation and call `.venv\Scripts\python.exe` directly, as every command below does.

### 3.4 Environment variables

**None are required.** The Firebase project identifiers are in `docs/js/firebase-config.js`. Firebase
web keys are public client identifiers; access is protected by `firestore.rules`.

### 3.5 Start the web app (the "frontend")

The app is static files; any static server works. The camera only works on `https://` or `localhost`,
so do not open `index.html` as a file.

```powershell
.venv\Scripts\python.exe -m http.server 8000 --directory docs
```

Open **http://localhost:8000** in Chrome or Edge and allow the camera. After you change JS files, press
**Ctrl+F5**; the service worker caches the app (cache name `smartphysio-app-v3` after INT-001).

On a phone the app is published by GitHub Pages from `main` / folder `/docs` (repository Settings →
Pages). No `start.bat` exists, although `docs/README.md` mentions one.

### 3.6 The "backend"

The Python backend is **not a server** and does not need to run for the app to work. You use it to
train, evaluate and export the agent:

```powershell
# Training demo with a simulated patient (prints the learned policy)
.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --profile intermediate --episodes 300

# Quick version of the pre-registered experiment (writes to results\dev008 unless --out-dir is given)
.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir results\quick

# Check that the web app's generated Model A file matches the Python model (no writing)
.venv\Scripts\python.exe scripts\export_web_model.py --check

# Every script explains itself; --help never starts a job
.venv\Scripts\python.exe scripts\pretrain_web_agent.py --help
```

`scripts\export_web_model.py` (without `--check`) and `scripts\pretrain_web_agent.py` **overwrite the
committed files in `docs\js\model\`**. Run them only when you mean to change what the app ships.
Pre-training takes a long time (5 agents × 30,000 simulated sessions).

### 3.7 Start a rehabilitation session

1. Open http://localhost:8000, create an account (patient) or sign in.
2. **Home** → choose the arm → **Start**.
3. Stand so the whole clock is visible; follow the voice prompts ("Take a step back", ...). Calibration
   starts automatically when you are in position.
4. Raise the arm to each target and hold for 0.6 s. Five sets with a 30 s rest; the rest screen shows
   the agent's decision and why it was made.
5. The summary is saved to Firestore together with the arm's new level and its agent.

Without a camera: **Settings → Demo mode** runs a simulated patient through 3 sessions with the real
agent (nothing is saved).

### 3.8 Stop and restart

- Stop a session: **End** button → confirm. Leaving the app pauses the session automatically.
- Stop the web server: press **Ctrl+C** in the terminal that runs `http.server`.
- Restart: run the same `http.server` command again and reload with **Ctrl+F5**.
- If the browser keeps an old version: DevTools → Application → Service Workers → *Unregister*, then reload.

## 4. How the System Works

**Session flow.** Home → positioning + calibration → 3-2-1 → set 1 → rest → set 2 … → set 5 → summary →
save. A **repetition** is one target on the clock: hold 0.6 s = hit; 8 s without reaching it = miss.

**Difficulty (Model A).** Three dimensions, each with discrete levels (`[SIM]` values):

| Dimension | Levels |
|---|---|
| Target angle | 30°, 60°, 90°, 120°, 150° |
| Target zone tolerance | ±5°, ±10°, ±15° (larger zone = easier) |
| Repetitions per set | 3, 5, 7, 10 |

That gives 5 × 3 × 4 = **60 difficulty states**. Each arm of each patient has its own level.

**Actions.** 7 actions: **KEEP**, or change **one** dimension by **one** level (angle ±, zone ±, reps ±).

**Performance after each set.** Hit rate (accuracy), movement quality (compensation score 0–1), time per
repetition, completed or quit. The web agent adds a **performance level** to the state:
LOW (< 0.6), MEDIUM (0.6–0.9), HIGH (≥ 0.9) → Model B, **180 states**.

**Reward.** Computed per set from the observed performance (spec §4.4.3): accuracy, movement quality,
time, completion, a quit penalty, an **optimal-challenge** term (highest when accuracy is in the 60–90%
band, negative when far too hard, about zero when too easy; D-050) and a small **cost for every change**
of difficulty (avoid unnecessary changes; D-050).

**Decision and progression.** At the end of every set the agent proposes an action, the safety gate
filters it, and the next set uses the resulting level. The level reached at the end of a session is
where the next session of that arm starts.

**Safety (independent of the agent, always final).**
- Levels never leave their valid range.
- After a set below 60% accuracy, no action that makes the exercise harder (D-048).
- After a set at or above 90% accuracy, no action that makes it easier (D-055).
- If the agent cannot be loaded, the app falls back to a simple rule baseline (`adapt.js`).

## 5. Reinforcement Learning

**The problem as an MDP.** *State*: the current difficulty (Model A) plus, in the app, the last
performance level (Model B). *Action*: one of the 7 adjustments. *Reward*: the set reward above.
*Episode*: one session of 5 sets; in the app learning continues across sessions (a completed session is
not terminal for learning, D-052).

**Q-Learning.** A table `Q[state, action]` estimates the long-term value of each action. After each
set: `Q(s,a) ← Q(s,a) + α [ r + γ · max_a' Q(s',a') − Q(s,a) ]` with α = 0.1 and γ = 0.9 (values from
the specification). Actions are chosen ε-greedily (explore with probability ε, otherwise pick the best
permitted action). At run time only actions permitted by the safety gate can be chosen or bootstrapped. The committed prior, however, was pre-trained without the accuracy guards (bootstrapping over all valid actions), so a few state-action pairs the guarded app can reach were never trained (ALG-001A R-7, see `ALGORITHM_AUDIT.md`).

**Dyna-Q.** Q-Learning plus a learned model of "what happened last time I did this". After every real
set it replays 100 simulated updates from that model (planning). This makes learning much faster —
important because a real patient only produces a few sets per day.

**Training.** Real patients are too few and too valuable to learn from scratch, so the agent is first
trained on a **simulator**: six synthetic patient profiles (limited, intermediate, advanced,
fatigue-sensitive, gradually improving, variable) with fatigue, noise and learning effects. The app's
starting table (`dyna_q_prior.json`) is the mean of five agents trained for 30,000 simulated sessions
each (D-056). On the phone the agent keeps learning per patient and per arm (ε = 0.05) and is saved to
Firestore.

**Evaluation.** Frozen policies are evaluated on fresh simulated patients with metrics that do not depend
on the reward (completion rate, wrong-direction adjustments, correct change when needed, difficulty
reached), compared against a rule baseline and fixed-difficulty policies, with bootstrap confidence
intervals over several seeds (`docs/EXPERIMENTS.md`, `docs/WEB_AGENT_EVALUATION.md`).

**Experimental reward strategies (recovered local work, DEV-009, Proposed D-064).** Four non-default
strategies for research only, selectable with `--reward-strategy` in `experiments.train_agent` and
`experiments.run_experiments`: difficulty-weighted success, gated improvement, safe progression and
potential-based shaping. The default reward is unchanged. The motivation (the default reward prefers the
easiest settings on the simulator) is in `docs/REWARD_RESEARCH.md` (D-063).

**Role in the application.** The agent only chooses the next set's difficulty. It never overrides
safety, and it makes no clinical decision.

## 6. Features and Functionality

| Feature | How to use it |
|---|---|
| Accounts (patient / physiotherapist) | Sign up on the first screen; choose the role |
| Camera Clock Exercise with voice guidance | Home → choose arm → Start |
| Positioning check before calibration | Automatic; follow the spoken instructions |
| Movement quality (compensation) | Automatic; one voice reminder if compensation persists |
| Adaptive difficulty per arm (Dyna-Q + safety gate) | Automatic after every set; shown on the rest screen |
| End / pause | **End** button with confirmation; leaving the app pauses |
| Progress view, chart, CSV export | **Progress** tab |
| Physiotherapist view + **Agent decisions** | Sign in as physiotherapist; patients connect with her code (Settings) |
| Demo mode (simulated patient, no camera) | Settings → Demo mode |
| Accuracy test for the trial (goniometer comparison) | Settings → Accuracy test; export CSV |
| Trial analysis (spec success metrics I–III) | `.venv\Scripts\python.exe scripts\analyze_trial.py --accuracy <csv> --sessions <csv>` |
| Offline use | Automatic after the first online visit |
| Backend training / experiments / exports | Section 3.6 |

## 7. Manual Integration Summary

**Situation found.** `main` (`0f1b6f4`) contained the merged PR with the backend at `15925d3` (QA-001),
plus the team's web app and later web-agent work. The owner's newer local work was **not** on `main`:

| Source (all left intact) | Content |
|---|---|
| Branch `backup-before-main` (`e5208ab`) | 42 changed tracked files: QA-002 (type-suppression clean-up), RES-003 docs, DEV-009 in-progress code |
| `stash@{0}` "Backup before pulling main" | Tracked part identical to `e5208ab`; its untracked-files commit (`c1b8d20`) holds 21 new files and task records |
| Untracked files | `.codex/agents/*.toml` and `AGENTS.md` (only inside the stash; the `.codex/agents` folder was empty) |

**What was missing from `main`:** the QA-002 typing work and its policy test, the RES-003 reward
research, the DEV-009 experimental reward strategies (`backend/reward/strategies.py`,
`backend/training/reward_dispatch.py`, `difficulty_index` in `backend/core`), `experiments/reward_term_analysis.py`,
the `--reward-strategy` CLI options, updated learning docs and the milestone-3 task records.

**How it was integrated.** File by file, with read-only git (`git show <rev>:<path>`), never `stash
apply`, merge or cherry-pick:
- Files `main` never touched were restored byte-exact and verified against the backup blob.
- Two files changed on both sides were merged by hand: `backend/rl/q_learning.py` (main's
  `load_q_table` + the local `TypeGuard` typing) and `docs/DECISIONS.md` (main's text unchanged, local
  entries appended).
- **Decision-ID collision resolved:** the local work used D-046/D-047/D-048, which `main` already used
  for web-app decisions. They were renumbered **D-062 (QA-002), D-063 a–f (RES-003), D-064 (DEV-009)**;
  the DEV-010..012 reservations moved to D-065..D-067. Historical task records keep their text with a note.
- The recovered code was adapted to `main`'s newer backend (change cost and challenge floor in the reward,
  accuracy guards in the safety context, Model B runner, `load_q_table`); main's 7 `# type: ignore`
  comments were replaced by proper typing so the recovered suppression policy passes.
- The default reward, learning rules, seeds and the web app's generated model files are unchanged;
  default experiment outputs are byte-identical to `main`.

**Files changed** — see `git status` for the authoritative list; main groups:
- Backend: `core/difficulty.py`, `reward/__init__.py`, `reward/set_reward.py`, `reward/strategies.py` (new),
  `rl/q_learning.py`, `rl/episode.py`, `safety/constraints.py`, `simulation/profiles.py`,
  `training/runner.py`, `training/evaluation.py`, `training/baselines.py`, `training/model_b_runner.py`,
  `training/reward_dispatch.py` (new).
- Experiments / scripts: `experiments/analysis.py`, `run_experiments.py`, `train_agent.py`,
  `reward_term_analysis.py` (new); all web scripts in `scripts/`.
- Web app: `docs/js/session.js` (new), `main.js`, `progress.js`, `decisions.js`, `export.js`, `docs/sw.js`,
  `docs/tests/logic.test.mjs`.
- Docs: `docs/DECISIONS.md`, `MDP_DESIGN.md`, `WEB_AGENT_EVALUATION.md`, `README.md`, `REWARD_RESEARCH.md`
  (new), `QA_002_SUPPRESSION_INVENTORY.md` (new); `learning/*`; `workflow/*`; `AMIT.md`.
- Tests: about 20 recovered test files, 5 new developer test files, 3 new reviewer test files.

**Still open from the local plan:** DEV-009 stays *In progress* (it needs its own formal review);
DEV-010 to DEV-014 and EDU-003 were planned but never started and were not implemented.

## 8. Bugs Found and Fixed

| # | Bug | Root cause | Affected files | Solution | Verification |
|---|---|---|---|---|---|
| 1 | Ending a session right after the last repetition lost the whole session (nothing saved, unhandled error) | The full-but-unclosed set was treated as unfinished; the quit observation then broke the reward's consistency check and the throw skipped the save | `docs/js/main.js`, new `docs/js/session.js` | Close such a set like a normal end of set; record a quit only if sets remain; never let a learning error block the save | Node tests; independent review (all set positions, mutation check) |
| 2 | Next set could start while the app was in the background → a miss the patient never attempted | The 30 s rest timer kept running while the page was hidden | `docs/js/main.js`, `session.js` | Rest countdown stands still while hidden | Node tests (countdown logic); real-device behaviour not tested |
| 3 | Stored XSS: a patient could inject script into the physiotherapist's screen | Stored session fields were inserted into `innerHTML` unescaped | `docs/js/progress.js`, `decisions.js` | Escape text; show numbers only if finite | Node tests with >200 malicious values |
| 4 | A failed read of a patient's agent led to overwriting the stored personal Q-table | A read error was treated like "no agent yet" | `docs/js/main.js`, `session.js` | Distinguish failure from absence; do not save over an agent that failed to load | Node tests; reviewer confirmed |
| 5 | CSV export open to spreadsheet formula injection | Text cells written verbatim | `docs/js/export.js` | Prefix `'` to text starting with `= + - @`/tab/CR; numbers unchanged | Node tests |
| 6 | D-050 change cost silently ignored by the Model A runner and evaluation | `reward_for_step` called without `difficulty_changed` | `backend/training/runner.py`, `evaluation.py`, `reward_dispatch.py` | Pass `difficulty_changed = action is not KEEP`; recorded Model A numbers annotated, not regenerated | Regression tests fail on old code |
| 7 | Accuracy safety guards (D-048/D-055) inert in Model A runs | `SafetyContext` built without `last_target_accuracy` | `runner.py`, `evaluation.py`, `scripts/pretrain_web_agent.py` | Pass the accuracy; pre-training of Model A pinned to `guard=False` (unchanged results) | Tests incl. negative control |
| 8 | `--help` started long jobs and could overwrite `docs/js/model/*` | Five scripts had no argument parser | `scripts/*.py` | `argparse`; `--help` has no side effects | Subprocess tests |
| 9 | Scripts crashed with `UnicodeEncodeError` on a Windows console/pipe | Non-ASCII output with the cp1255 code page | all 7 `scripts/*.py` CLIs and 5 `experiments` CLIs; new `experiments/console.py` | Switch stdout/stderr to UTF-8 (`errors="replace"`) at the start of every `main` | `tests/test_cli_console_encoding.py`: `--help` of every CLI under `PYTHONIOENCODING=cp1252`, exit 0, nothing written |
| 10 | Huge numbers raised `OverflowError` instead of `ValueError` | Integer→float conversion overflow not caught | `backend/reward/set_reward.py`, `backend/safety/constraints.py` | Validate and raise `ValueError` | Regression tests |
| 11 | `MDP_DESIGN.md` said Model B was not implemented; Model B runner docstring wrong | Docs not updated with the web-agent work | `docs/MDP_DESIGN.md`, `model_b_runner.py` | Updated | Review |
| 12 | Decision-ID collision between local work and `main` | Two branches allocated IDs independently | `docs/DECISIONS.md`, code comments, docs, tests | Renumbered to D-062..D-064 | Grep check + reviewer test |
| 13 | Test `test_no_git_author_names_or_emails_in_public_files` failed on `main` | Commit author "Claude" turned every mention of `CLAUDE.md` into an "author name" | `tests/review/test_edu002_doc001_independent.py` | Skip bot identities; strip file names/paths; self-tests prove real names are still caught | Passes |
| 14 | `main`'s `# type: ignore` comments violated the recovered suppression policy | Written after QA-002 on a different branch | 3 scripts, 1 runner, tests | Proper typing | Policy test passes |
| 15 | CSV export crashed on a malformed stored `setResults` or `decisions` | Not checked to be an array | `docs/js/export.js` | Treat non-arrays as empty | Node test |
| 16 | Reward rescoring in experiment analysis ignored the change cost | Same omission as #6 | `experiments/analysis.py` | Pass `difficulty_changed` | Default outputs byte-identical |

## 9. Testing and Validation

Commands (PowerShell, project root):

```powershell
.venv\Scripts\python.exe -m pytest -q                    # full Python suite (about 2 minutes)
.venv\Scripts\python.exe -m pytest -q tests\review       # independent reviewer tests only
node docs\tests\logic.test.mjs                            # web-app logic tests
.venv\Scripts\python.exe -m pyright                       # static types (dev tool, optional)
.venv\Scripts\python.exe scripts\export_web_model.py --check
```

Results actually obtained:

| Run | Result |
|---|---|
| Baseline on `main` before any change (Orchestrator) | pytest: 2202 passed, 1 failed (bug #13); node: 63/63 passed |
| Final run after INT-001 (Orchestrator) | pytest: **2412 passed**, 0 failed (90 s); `node docs\tests\logic.test.mjs`: **76/76 passed**; reviewer web tests `tests/review/int001w_web.test.mjs`: 16 passed, 1 skipped (needs a `main` copy), 0 failed; pyright: 10 errors (`main`: 18), all in `scripts/`; `export_web_model.py --check`: up to date |
| Web app served locally | `index.html`, all JS modules, `sw.js`, `manifest.json`, the prior: HTTP 200 |

Not tested (needs hardware or a live account): the camera and MediaPipe in a real browser, behaviour in
the background on a phone, Firebase reads/writes against the live project (including a real read
failure and a real physiotherapist account), installation of the updated PWA from the cache, and full
re-training of the prior (hours of computation; the generated files were left unchanged).

Note: `tests/review/test_edu002_doc001_independent.py` checks that `learning/CURRENT_STATE.md` names
every file in `git status`. Whenever you add or change a file, update `CURRENT_STATE.md` or that test fails.

## 10. Known Issues and Limitations

- **No real patient or clinical validation.** All thresholds (60% / 90%, the challenge band, the
  levels) are `[SIM]` and need a physiotherapist's approval.
- **Recorded Model A comparison numbers** in `docs/WEB_AGENT_EVALUATION.md` were produced before bug #6 was
  fixed (without the change cost). They are annotated, not regenerated. Re-run `scripts\evaluate_web_agent.py`
  if you want current numbers.
- **DEV-009** (experimental reward strategies) has no formal review of its own yet; no strategy is
  approved, and the default reward is still the one used everywhere.
- **The default reward favours easy settings in the simulator** (D-063), and the simulator has no link from
  difficulty to long-term improvement, so long-term benefits of harder training cannot be shown in simulation.
- **Corrupt or old-format stored agent** is replaced by the prior and overwritten at the end of the
  session (`docs/js/learner.js`); this looks like intended migration but has no decision record.
- If the camera track ends while on the rest screen, the session is not paused (needs a device to confirm).
- If account creation succeeds but writing the profile fails, the user can get stuck on the sign-up screen.
- `firestore.rules` do not type-check the fields of session documents (the app now escapes them on display).
- With D-052, the bootstrap state of the last step differs slightly from the next session's first state
  (an accepted approximation).
- 10 remaining pyright errors, all type-only, in `scripts/` (none in `backend/` or `tests/`).
- `docs/README.md` mentions a `start.bat` that does not exist.
- Decision summary table in `docs/DECISIONS.md` has no one-line rows for D-046..D-061 (full sections exist).

## 11. Future Improvements

1. **Clinical validation** of the thresholds, levels and challenge band with a physiotherapist; record
   the approvals in `docs/DECISIONS.md`.
2. **Review and finish DEV-009**, then run the reward-strategy experiments with the pre-registered
   predictions in `docs/REWARD_RESEARCH.md`.
3. **Regenerate the web-agent evaluation** (`scripts\evaluate_web_agent.py`) now that the change cost is
   charged consistently in Model A.
4. **Real-device test pass** of the fixes for bugs #1, #2 and #4 on Android/iOS, and of the
   camera-ended-on-rest-screen case.
5. **Harden `firestore.rules`** with type checks on session documents.
6. Implement the planned milestone-3 tasks: learning persistence (DEV-010), patient personalisation
   (DEV-011), session management (DEV-012), advanced evaluation (DEV-013), integration contract (DEV-014).
7. Add pyright to the test gate and fix the 10 remaining script errors.
8. A simulator in which chosen difficulty influences future ability, so the long-term value of progression
   can be studied.

## 12. Multi-Agent Development Report

The main session acted as **Orchestrator** following `workflow/WORKFLOW.md`. It delegated to the
project's existing custom agents in `.claude/agents/` (planner, developer, reviewer); no replacement
agents were created. The `.codex/agents/*.toml` definitions are a Codex port and cannot be invoked from
Claude Code; their roles are the same three and were covered by the Claude agents. Every row below is
an agent run that actually happened. Agents with the same role ran as separate instances on disjoint files.

| Agent | Responsibility | Assigned tasks | Issues discovered | Changes implemented | Files affected | Verification results | Completion status |
|---|---|---|---|---|---|---|---|
| Orchestrator (main session) | Coordination, git analysis, approvals, final integration and verification | Read-only comparison of `main`, `backup-before-main`, `stash@{0}` and untracked files; byte-exact restore of records; triage; status; AMIT.md | Decision-ID collision; baseline test failure on `main` (#13); `evaluate_web_agent --help` crash (#9) | Restored `AGENTS.md`, `.codex/`, QA-002/RES-003/DEV-009..EDU-003 task records, STATUS/TASKS; created INT-001, INT-001W, AUD-001, AUD-002 task records; approval/triage decisions; this file | `workflow/**` (Orchestrator files), `AGENTS.md`, `.codex/**`, `AMIT.md` | Baseline 2202 passed / 1 failed; final 2412 passed, node 76/76; local web server: all app files HTTP 200; `--help` side-effect checks | Done |
| planner | Repository analysis and integration plan | INT-001 PLAN | Recovery table of 180 local hunks; ID collision (DR-2); `# type: ignore` conflict; 11 compatibility risks C-1..C-11 | `workflow/tasks/INT-001/PLAN.md` (AC-1..AC-12, handoffs) | `workflow/tasks/INT-001/PLAN.md` | Plan used as the review baseline by R1 | Done |
| reviewer (AUD-001) | Independent web-app / safety audit | Read-only audit of `docs/` app, Firestore rules, service worker | 3 confirmed (#1, #2, #3) + 4 suspected (S-01..S-04) | Report only | `workflow/tasks/AUD-001/REVIEW.md` | JS state/action encodings match Python; all cached files exist | Done |
| reviewer (AUD-002) | Independent backend / RL / safety audit | Read-only audit of reward, Model A/B, guards, Q-Learning/Dyna-Q, scripts | 7 confirmed (B-01..B-07 → #6..#10, #13) + 4 suspected | Report only | `workflow/tasks/AUD-002/REVIEW.md` | Reward invariants, Model B indexing and RL update maths verified correct | Done |
| developer (INT-001W) | Frontend fixes | F-01, F-02, F-03, S-01, S-04 | — | New pure `session.js`; fixes in `main.js`, `progress.js`, `decisions.js`, `export.js`; SW cache v3; 12 new node tests | `docs/js/*.js`, `docs/sw.js`, `docs/tests/logic.test.mjs` | node 75/75 | Done |
| reviewer (INT-001W) | Independent frontend review | Review INT-001W | R-1 (pre-existing, documented), R-2 (CSV non-array), R-3 (decision note), R-5 (rules) | Independent tests | `tests/review/int001w_web.test.mjs`, `tests/review/test_int001w_independent.py`, `workflow/tasks/INT-001W/REVIEW.md` | 16 passed / 1 skipped; SW 33/33 files | **APPROVED** |
| reviewer (INT-001 R0) | Test recovery and test-bug fix | Restore local review tests; fix #13 (DR-3) | Author-name false positive | 7 review test files restored; DR-3 fix with self-tests | `tests/review/*` | Baseline failure resolved | Done |
| developer (INT-001, Cycles 1-2) | Manual code recovery, backend, RL, safety, scripts, docs, learning material | Recover local work file by file; fix B-01..B-06; Cycle 2: R-3, R-4, R-5, web R-2/R-3 | Stale D-IDs; `# type: ignore` violations (#14) | Hand-merged `q_learning.py`, `DECISIONS.md` (+163/−0); restored reward strategies/dispatch/difficulty index; bug fixes #6–#12, #14–#16; `experiments/console.py`; 6 new test files | `backend/**`, `experiments/**`, `scripts/**`, `tests/**` (not review), `docs/*.md`, `learning/*` | Cycle 1: 2357 passed; Cycle 2: 2412 passed, node 76/76, pyright 10. Stopped once at its turn limit and once at the API usage limit; resumed both times with no lost work | Done |
| reviewer (INT-001 R1, R2) | Independent code review, QA and regression tests | Review Cycle 1 and Cycle 2 | R1: 4 findings (porcelain, stale IDs, `--help` crash, analysis rescoring) | 36 independent tests incl. no-loss and mutation checks | `tests/review/test_int001_independent.py`, `workflow/tasks/INT-001/REVIEW.md` | No-loss: 167/180 local hunks verbatim, rest as planned; 30 fix tests fail on old code; R2: 2412 passed, generated files byte-identical to `main` | R1 CHANGES_REQUIRED → R2 **APPROVED** |

Documentation (this file) was written by the Orchestrator: the developer agent is not permitted to write
root-level files other than `README.md`, so a separate documentation agent run was not possible within
the project's ownership rules. Its content was checked against the agents' reports and the final run.

**Git restrictions were respected by every agent:** only read-only git commands (`status`, `diff`,
`log`, `show`, `ls-tree`, `cat-file`, `hash-object`) were used. No commit, push, branch creation or
switch, merge, rebase, cherry-pick, reset, clean, stash pop/drop/clear/apply, or staging was performed.
The branch `backup-before-main`, `stash@{0}` and all other branches are unchanged.
