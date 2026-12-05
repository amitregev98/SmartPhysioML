# SmartPhysioML
AI-powered physiotherapy system that uses machine learning and real-time pose estimation to analyze human movement, evaluate exercise quality, and provide corrective feedback for rehabilitation.


## Adaptive Shoulder Rehabilitation (backend)

Final-year Software Engineering project. The official project documents
(`FINAL PROJECT.docx`, the presentation and the physiotherapist interview) are
at the repository root.

A camera with **MediaPipe Pose** monitors shoulder rehabilitation exercises based
on the **Clock Exercise**. An adaptive mechanism based on a **Markov Decision
Process (MDP)** and **Dyna-Q** adjusts exercise difficulty to each patient's
performance.

> **Research prototype, not a medical device.** No clinical threshold or
> difficulty value in this repository has been clinically validated.

### Current status

Implemented and tested against **simulated patients only**: the Model A state and
action space, deterministic difficulty transitions, an independent safety gate, a
synthetic patient simulator, an experimental reward, tabular Q-Learning and Dyna-Q,
a training runner and one pre-registered simulation experiment (DEV-001 to DEV-008).
Milestone 2 work (DEV-004B to DEV-008, EDU-002, DOC-001) is not committed yet.
Not implemented: computer vision, MediaPipe, API, persistence, frontend and Model B.
All values are simulation-only and not clinically validated. See
[docs/ROADMAP.md](docs/ROADMAP.md), [workflow/STATUS.md](workflow/STATUS.md) (the
authoritative status) and [learning/START_HERE.md](learning/START_HERE.md) (owner learning material, Hebrew).

Development follows a multi-agent workflow (Planner → Developer → Reviewer with
human approval gates). See [workflow/WORKFLOW.md](workflow/WORKFLOW.md).

### Repository layout

```
backend/            Python backend (frontend-agnostic)
  core/             Domain types and configuration
  rl/               MDP, Q-Learning, Dyna-Q (independent of CV / API / DB)
  safety/           Independent safety gate and constraints (depends only on core)
  simulation/       Simulated patients
  reward/           Experimental set reward (simulation-only values)
  training/         Training runner, frozen-policy evaluation, baselines
tests/              Pytest test suite (tests/review/ = independent reviewer tests)
docs/               Design documentation and decision log
learning/           Owner learning material (Hebrew, English technical terms)
workflow/           Multi-agent workflow: status, task register, templates, per-task artifacts
scripts/            Development utilities (e.g. .docx text extraction)
.claude/            Claude Code subagents (planner, developer, reviewer) and hooks
experiments/        Experiment scripts (generated outputs are not committed)
results/            Generated results (not committed)
references/         Reference documents (local only, not committed)
CLAUDE.md           Persistent development instructions
```

### Responsibilities

- **Backend, RL, motion analysis, simulation, evaluation, testing:** this repository.
- **Frontend:** project partner. Technology not yet decided, so the backend
  makes no assumptions about it.

### Environment setup (Windows)

Requirements: Python 3.11.9.

```powershell
# 1. Create the virtual environment (only if .venv does not exist yet)
py -3.11 -m venv .venv

# 2. Install dependencies with the venv's Python
.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Run the tests
.venv\Scripts\python.exe -m pytest
```

In VS Code, select `.venv\Scripts\python.exe` as the interpreter
(*Python: Select Interpreter*).

### Dependencies

Kept to a minimum on purpose:

| Package | Purpose         |
|---------|-----------------|
| numpy   | Numerical core for tabular RL |
| pytest  | Testing         |

MediaPipe, OpenCV, web frameworks and databases will be added only in the
stages that need them.

### Simulation demo

Simulation-only demonstration (no learning agent, not clinical, not a medical device):

```
.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026
```

### Training demo

Simulation-only training of the tabular Q-Learning baseline against a synthetic patient
(not clinical, not a medical device; the default reward favours easy settings on this
simulator, so the result is a smoke demonstration, not an evaluation):

```
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026
```

The Dyna-Q agent adds planning updates from a learned model (`--planning-steps 100` is an
experimental setting, not an optimum; `--model last|all` selects the model):

```
.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 100 --model last --profile intermediate --episodes 300 --seed 2026
```

### Experiments (synthetic, non-clinical)

Reproducible comparison of fixed difficulty, a rule baseline, Q-Learning and Dyna-Q on the six
synthetic profiles (frozen-policy evaluation, CSV and SVG output under `results/dev008/`, which is
git-ignored). Everything is simulation-only; high reward is not evidence of rehabilitation benefit.
See [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).

```
.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir results/quick
.venv\Scripts\python.exe -m experiments.run_experiments --seed 2026 --out-dir results/dev008
```

### Documentation

- [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md): DEV-008 experiment protocol, schema and results

- [docs/MDP_DESIGN.md](docs/MDP_DESIGN.md): preliminary MDP model and open questions
- [docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md): research findings, assumptions, limitations
- [docs/ROADMAP.md](docs/ROADMAP.md): development stages
- [docs/DECISIONS.md](docs/DECISIONS.md): decision log
- [CLAUDE.md](CLAUDE.md): development rules

### Data protection

Patient data, camera recordings, generated results and reference documents are
excluded from Git (see `.gitignore`). Never commit identifiable patient data.
