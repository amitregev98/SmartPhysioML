# AUD-002: Review (audit of the Python side, parent INT-001)

Author: Reviewer

## Cycle 1: 2026-12-20

### Scope
- `main` at `0f1b6f4` (working tree has only the Orchestrator's untracked or modified `workflow/`, `.codex/`
  and `AGENTS.md` files; no backend, script or test changes).
- Read in full: `backend/core/{actions,difficulty,performance,transitions}.py`, `backend/rl/{q_learning,dyna_q,
  spaces,episode,model_b}.py`, `backend/reward/set_reward.py`, `backend/safety/{constraints,gate}.py`,
  `backend/simulation/{patient,profiles}.py`, `backend/training/{runner,evaluation,baselines,model_b_runner}.py`,
  `scripts/{pretrain_web_agent,export_web_model,evaluate_web_agent,check_low_accuracy_guard,
  experiment_challenge_weight,analyze_trial}.py`. Spot-checked `experiments/*` (CLIs, `difficulty_index`).
- Specs compared: `docs/MDP_DESIGN.md`, `docs/DECISIONS.md` (D-047..D-056), `docs/WEB_AGENT_EVALUATION.md`.
- Audit only. No tests written (as instructed). No project file other than this report was written. The
  Write hook blocks files outside the project, so every reproduction below was run as an inline script on
  stdin (`python -I -`) with the scratch directory
  `C:\Users\amitr\AppData\Local\Temp\claude\s\599804019705\scratchpad\aud002\` as cwd. Experiment outputs
  went to subdirectories of that directory. Git was used read-only (`status`, `log`, `rev-parse`).

### Commands run and actual results
| Command | Result |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` | `2 failed, 2201 passed in 910.95s (0:15:10)`. Failures: `tests/review/test_edu002_doc001_independent.py::test_no_git_author_names_or_emails_in_public_files` (known) and `::test_current_state_porcelain_list_matches_git_except_new_review_files` (new; depends on the working tree, see B-07) |
| `.venv/Scripts/python.exe -m pyright` (1.1.414, no project config) | `18 errors, 0 warnings`. **0 in `backend/`**. 12 in `scripts/` (module-attribute monkey-patching, `RecordingPatient \| None`, `object` indexing, `SimpleNamespace` vs Protocol), 5 in `tests/test_spec_reward.py` (`SimpleNamespace` vs Protocol; `"QLearningAgent"` string annotation not imported at module level). Static typing only: none fails at run time |
| `python -m experiments.{demo_simulation,reward_curves,run_experiments,train_agent} --help` (from root, documented `-m` form) | all exit 0 |
| `python -m experiments.demo_simulation --sets 5`; `reward_curves --svg-dir <scratch>/rc`; `train_agent --agent dyna-q --planning-steps 5 --episodes 20`; `train_agent --episodes 5 --safety level-range --mask valid --reward challenge`; `run_experiments --quick --no-svg --out-dir <scratch>/rq` | all exit 0, with and without `-X utf8`; `rq/` holds README.txt, checkpoints.csv, config.json, eval_runs.csv, hypotheses.csv, summary.csv, summary.md, timing.csv, training_blocks.csv |
| `python -I experiments/<x>.py --help` (path form, cwd = scratch) | `ModuleNotFoundError: No module named 'backend'`. Not a bug: the documented form is `python -m experiments.<x>` from the root |
| `python scripts/extract_docx_text.py --help` | exit 0 |
| `python scripts/analyze_trial.py --help` with stdout to a pipe or file | **exit 1, `UnicodeEncodeError: 'charmap' codec can't encode character '\u2192'`** (B-06). Exit 0 with `-X utf8` |
| `python -I scripts/analyze_trial.py` (no inputs, piped) | exit 0, but `–` and `°` come out as `?`-bytes (stdout encoding `cp1255`) |
| In memory (no file written): `pretrain_web_agent.pretrain("B"/"A")` with 40 sessions per profile, `evaluate()`, `evaluate_web_agent._evaluate(...)`, `export_web_model.render(build_model())` and `render_golden(build_golden())` compared with the committed `docs/js/model/model_a.js` and `docs/tests/golden/model_a_golden.json` | all ran; export output **identical** to both committed files (`True`, `True`); `git status` unchanged afterwards |
| `pretrain_web_agent.py`, `export_web_model.py`, `evaluate_web_agent.py`, `check_low_accuracy_guard.py`, `experiment_challenge_weight.py` as CLIs | **not run**: they have no argument parser, so `--help` would start the full job and (for the first two) rewrite committed files in `docs/` (B-05) |

Independent property checks (inline scripts, results pasted):
- Reward: 323,740 random valid (observation, outcome, difficulty_changed) cases under three configs (default;
  default + challenge; the web "spec" reward with floor -1, ramp_high 0.1, change_cost 0.25):
  `checked 323740 violations 0` for "components sum to `total`" and "`min_total <= total <= max_total`".
  `min/max`: `-5.0 5.0`, `-5.0 6.0`, `-6.25 5.0` (correct by hand: -P - change_cost + w*floor; sum of positive
  weights). `challenge_score` at 0.0/0.3/0.6/0.9/0.95/1.0 = `[-1.0, 0.0, 1.0, 1.0, 0.5, 0.0]` (matches D-050).
- Model B index: `ModelB roundtrip ok, size 180` (all 180 indices).
- Safety guards in the Model B runner, gate = level bounds + D-048(0.6) + D-055(0.9), epsilon 1, six
  profiles x 200 sessions: `Model B guarded steps 4706 guard violations 0`.
- Boundaries (from code): D-048 forbids harder only if `accuracy < threshold` (0.6 is not low), D-055 forbids
  easier if `accuracy >= threshold` (0.9 is high); `performance_level` puts 0.6 in MEDIUM and 0.9 in HIGH. The two
  rules agree at both edges, and `6/10 == 0.6` and `9/10 == 0.9` hold exactly in IEEE doubles.
- Q-Learning / Dyna-Q (code review against MDP_DESIGN §9 and Sutton and Barto): terminal gives `y = r`,
  truncated bootstraps, the bootstrap max is over the mask of s', epsilon is drawn first in a fixed order, Dyna-Q
  planning replays stored (r, s', mask, terminal, truncated) through the same `update`, and planning uses its own
  generator. No error found.
- Layering: `backend.core` imports nothing from rl/safety/training; `backend.rl` imports only core, NumPy and
  itself; `backend.reward` imports nothing from `backend`; `backend.simulation` imports only core.
- Seeding: every random source takes an explicit `numpy.random.Generator` (patient, exploration, planning;
  `make_streams` uses `SeedSequence.spawn(3)`); the frozen evaluation reads only `greedy_action`.

### Confirmed findings
| ID | Severity | Location | Evidence | Reproduction | Proposed fix |
|----|----------|----------|----------|--------------|--------------|
| B-01 | major | `backend/training/runner.py:320`, `backend/training/evaluation.py:153` (call sites); impact on `scripts/pretrain_web_agent.py:177` and `scripts/evaluate_web_agent.py:143` | `run_episode` and `run_policy_episode` call `reward_for_step(observation, outcome, config.reward)` **without `difficulty_changed`**, so `RewardConfig.change_cost` (D-050) is silently ignored by the Model A learning runner and the frozen evaluation. Only `run_episode_model_b` (`model_b_runner.py:99-100`) passes it. Consequences: (1) `pretrain("A")` trains the "Model A, same reward" comparison agent with change_cost 0 while the config declares 0.25 (`pretrain_web_agent.py:125`). The recorded `dyna_q_model_a` results in `docs/js/model/dyna_q_prior.json` (`settings.reward == "spec"`) and `docs/WEB_AGENT_EVALUATION.md:12` ("same reward") therefore come from a different reward. (2) The `model_b_runner.py:3` docstring says "Same ... reward ... rules as `run_episode`", which is no longer true. (3) Logged `StepRecord.reward` / `EpisodeLog.total_reward` are wrong for any config with change_cost > 0. | Inline script: config = example reward with `change_cost=10.0`, policy always `INCREASE_REPS`. Output: `run_policy_episode INCREASE_REPS logged 3.9857 expected -6.0143` (3 of 3 steps differ by exactly 10). `run_episode` with an exploring agent: the steps happened to be KEEP, so they matched. The code path is the same line without the argument. | In both functions pass `difficulty_changed=executed is not Action.KEEP` (the same expression as `model_b_runner.py:99`). Add a regression test per runner (change_cost > 0, a policy or agent that changes the difficulty: logged reward = EQ9 sum - change_cost). DEV-008 results are unaffected (no experiment config sets change_cost; grep confirms). **Decision needed (INT-001 forbids changing recorded results):** after the fix, the Model A comparison numbers in `dyna_q_prior.json` / `WEB_AGENT_EVALUATION.md` no longer match the code. Either regenerate them (human approval) or keep them and add a note that they were produced with the change cost not applied to Model A. |
| B-02 | major (safety, fail-open) | `backend/training/runner.py:295` and `:327`, `backend/training/evaluation.py:132`, `:241` | The Model A runner, the frozen evaluation and `greedy_path` build `SafetyContext(completed_sets=t)` without `last_target_accuracy`. Constraints that need the accuracy (D-048 `NoHarderAfterLowAccuracyConstraint`, D-055 `NoEasierAfterHighAccuracyConstraint`) then permit every action (`constraints.py:115`, `:142`, by design for `None`). A gate built with these guards and passed to a Model A runner is silently inert: the safety layer does not have the final say. A script comment documents this (`pretrain_web_agent.py:146-147`: "for Model A it has no effect"), but the runner and evaluation APIs do not, and nothing rejects the combination. `pretrain("A")` uses the default `guard=True` (`evaluate_web_agent.py:143`, `pretrain_web_agent.py:278`). | Inline script: guarded gate (0.6 / 0.9) + `run_episode`, "limited" profile, epsilon 1, 200 sessions. Output: `Model A run_episode with guarded gate: harder actions after a set < 0.6: 72`. The same gate with `run_episode_model_b`: `guard violations 0`. | Pass `last_target_accuracy=<accuracy of the set just played>` in `run_episode` (t = 1: `first.observation`; next mask: `observation`) and in `run_policy_episode` (`last_observation`), as `model_b_runner.py:75/107` does. Note: with the guard, the Model A mask is no longer a function of the Model A state alone. That is acceptable for the gate (it has the final say), and D-037 already learns the executed action. To keep the recorded Model A comparison unchanged, call `pretrain("A", guard=False)` explicitly (the same effective behaviour as today). Regression test: guarded gate + `run_episode` / `run_policy_episode` never executes a harder action after accuracy < threshold or an easier one at >= high threshold. |
| B-03 | minor (stale docs) | `docs/MDP_DESIGN.md:111`, `:172`; `docs/WEB_AGENT_EVALUATION.md:12`; `backend/training/model_b_runner.py:3-4` | MDP_DESIGN still says Model B "is not implemented in this milestone" (l.111) and that the remedies (set index, Model B) "are not implemented" (l.172). `backend/rl/model_b.py`, `backend/core/performance.py` and `backend/training/model_b_runner.py` exist (D-047, Proposed). MDP_DESIGN does not mention D-047/D-048/D-050/D-052/D-055 at all (`grep` returns nothing), although D-052 changes the D-023 terminal semantics for the web agent and D-050 adds reward terms. CLAUDE.md §7 requires MDP_DESIGN to follow design changes. WEB_AGENT_EVALUATION "same reward" is false (B-01). | `grep -n "model_b\|D-047\|D-050\|D-048\|D-055\|change cost" docs/MDP_DESIGN.md` gives no output. | Update MDP_DESIGN §4 (Model B as implemented, still Proposed/[APPROVAL], Q-3 open), §10 reward (optional floor/ramp_high/change_cost, defaults unchanged), §6/§8 (D-052 option, D-048/D-055 guards as [SIM] Proposed constraints). Fix the WEB_AGENT_EVALUATION line and the model_b_runner docstring once B-01 is resolved. Do not change any decision status. |
| B-04 | minor | `backend/reward/set_reward.py:176`; `backend/safety/constraints.py:39`, `:105`, `:132` | These validators call `math.isfinite(value)` directly. For a huge int this raises a bare `OverflowError` instead of the documented `TypeError`/`ValueError`. The same defect was fixed elsewhere in DEV-005 review R-1 (`_is_finite_number`, `set_reward.py:102-112`, which the floor check does not use). | Inline: `ChallengeShapingConfig(1.0,0.6,0.9,0.3,floor=10**400)` → `OverflowError`; `SafetyContext(1, 10**400)` → `OverflowError`; `NoHarderAfterLowAccuracyConstraint(10**400)` → `OverflowError`. | Use `_is_finite_number`-style checks (catch OverflowError, then raise ValueError) at these four places. Regression tests with `10**400`. |
| B-05 | minor | `scripts/pretrain_web_agent.py:317-321`, `scripts/export_web_model.py:322-327`, `scripts/evaluate_web_agent.py:250`, `scripts/check_low_accuracy_guard.py:59`, `scripts/experiment_challenge_weight.py:54` | No argument parser and `sys.argv` ignored: any invocation, including `--help` or a mistyped flag, starts the full job. `pretrain_web_agent` (5 x 30,000 sessions) and `export_web_model` then **overwrite committed files** (`docs/js/model/dyna_q_prior.json`, `docs/js/model/model_a.js`, `docs/tests/golden/model_a_golden.json`). The export is deterministic: the in-memory output equals the committed files. | Code reading (`grep -n "argparse\|sys.argv" scripts/*.py`: only `analyze_trial.py` and `extract_docx_text.py`). Not executed on purpose. | Add a minimal `argparse` (description from the docstring; for the two writers an optional `--output`/`--check` (dry run) flag) so that `--help` exits 0 without side effects. Test: `main(["--help"])` raises `SystemExit(0)` and writes nothing. |
| B-06 | minor | `scripts/analyze_trial.py:121` (help text = module docstring with `→`, l.4-5); `report()` output with `–`, `°`, `×` | On Windows with stdout redirected (pipe or file, encoding `cp1255` here), `--help` crashes with `UnicodeEncodeError` (`\u2192`). The report prints mojibake for `–`/`°`. Exported trial results piped to a file are then corrupted. | `python -I scripts/analyze_trial.py --help \| tail` → `UnicodeEncodeError ... '\u2192'`, exit 1. With `-X utf8`, exit 0. | At the start of `main`, `sys.stdout.reconfigure(encoding="utf-8")` (guarded with `hasattr`), or replace the non-ASCII characters with ASCII. Test: run `main(["--help"])` with a cp1252 `TextIOWrapper` as stdout. |
| B-07 | minor (test defects, Reviewer-owned) | `tests/review/test_edu002_doc001_independent.py:213-230` and `:248-259` | (a) **Root cause of the known failure:** the test collects tokens from `git log --all --format=%an%n%ae`. Since PRs #7-#9, commits are authored by `Claude <noreply@anthropic.com>`, so the token set is `['amit','anthropic','claude','noreply','omerzilca','regev']`. Every `learning/*.md` reference to the file name `CLAUDE.md` matches `\bclaude\b`: `Counter({'claude': 12})`, the only token hit. No person's name or e-mail is leaked; it is a false positive. (b) The second failure is environment-dependent: every path in `git status --porcelain` must appear in `learning/CURRENT_STATE.md`, so it fails whenever the Orchestrator restores or creates untracked `workflow/tasks/*` directories (now AUD-001, AUD-002, DEV-010..014, EDU-003, INT-001, ...). | Pytest output above; the inline token analysis printed the token list and the Counter. | (a) Exclude tool/bot identities from the tokens (`claude`, `anthropic`, `noreply`, `github`) or remove file-name mentions such as `CLAUDE.md` before matching; keep the check for human author names and e-mails. Owner: Reviewer (`tests/review/**`), in a later cycle. (b) Will pass once INT-001 updates `CURRENT_STATE.md` (Developer). Otherwise restrict the test to tracked changes, or document it as a "state snapshot" test. Neither is a weakening: the privacy intent stays. |

### Suspected (not confirmed, need a decision or more evidence)
- S-1 D-052 bootstrap state differs from the next decision state: with `continue_across_sessions` the last step
  bootstraps from `(next_state, p_last)` with the mask from the last set's accuracy. In the next session the first
  decision is taken in `(next_state, p_1')` after a fresh set 1. The target is an approximation of the true
  continuation value. D-052 accepts this as a design choice, so it is not reported as a bug. It should be stated
  in MDP_DESIGN (see B-03).
- S-2 `run_episode_model_b` checks `agent.n_states` but not `agent.n_actions` (unlike `run_training`). A
  wrong-width agent fails later inside `_check_mask` with a less clear error. Low impact.
- S-3 `performance_level(None)` is LOW, but the guards permit everything for `None`. The claim "the mask is a
  function of the Model B state" therefore fails for `None`. In the backend this is unreachable: `None` needs 0
  performed repetitions, which is an early termination and ends the session before any decision. It may be
  reachable in the web app (AUD-001 scope).
- S-4 Pyright reports 18 type errors in `scripts/` and `tests/`. There is no pyright configuration, so the type
  check is not part of the project gate. Fix this only if the team adopts pyright.

### Not bugs (intended or documented behaviour)
- The quit penalty is not applied on SAFETY_STOP, and safety stop takes precedence over a patient quit
  (`episode.py:230-233`, D-030).
- `make_streams` / separate planning generator; Dyna-Q `n = 0` behaves like Q-Learning.
- The Model B prior is trained without guards and run with them (D-048 §3, documented).
- The Model A comparison runs without guards (`WEB_AGENT_EVALUATION.md:12`). The silent inertness of a guarded
  gate in the Model A runners is still reported as B-02.
- `min_total`/`max_total` are correct (fuzz above); `RewardBreakdown` components sum exactly to `total`.
- The `experiments/*.py` path invocation fails by design; `-m` is documented.
- The difficulty-index formula and the "appropriate / wrong direction" bookkeeping in `evaluate_web_agent.py`
  (accuracy of set t for decision t, `accuracies[decision-1]`) are correct.

### Untestable / not executed
- Full runs of `pretrain_web_agent.py`, `export_web_model.py` (as a CLI), `evaluate_web_agent.py`,
  `check_low_accuracy_guard.py`, `experiment_challenge_weight.py`: they would overwrite committed files or run
  5-15 minutes (B-05). Their functions were exercised in memory with small sizes instead. The recorded numbers in
  `dyna_q_prior.json` / `WEB_AGENT_EVALUATION.md` were not regenerated and not verified.
- `scripts/extract_docx_text.py` real conversion was not run (it would write `references/extracted/`, which the
  Orchestrator owns).
- The web app side (`docs/js`) is out of scope (AUD-001).

### Verdict
`CHANGES_REQUIRED`

### Correction instructions for the Developer (INT-001)
1. B-01: pass `difficulty_changed=executed is not Action.KEEP` in `runner.py:320` and `evaluation.py:153`, and add a
   regression test for each runner. Before regenerating or annotating the Model A comparison results, ask the
   Orchestrator, who decides with the human.
2. B-02: pass `last_target_accuracy` in `run_episode` (both contexts) and `run_policy_episode`; call
   `pretrain("A", guard=False)` explicitly in `pretrain_web_agent.py` / `evaluate_web_agent.py` so the recorded
   behaviour is preserved. Add a regression test that a guarded gate is never violated in the Model A runners.
3. B-03: update `docs/MDP_DESIGN.md` (Model B, D-050 options, D-048/D-055, D-052) and the WEB_AGENT_EVALUATION /
   model_b_runner wording; do not change any decision status.
4. B-04: overflow-safe finiteness checks at `set_reward.py:176`, `constraints.py:39/105/132`, with tests.
5. B-05: argparse with side-effect-free `--help` in the five scripts (a dry-run/`--output` option for the two
   writers), with tests.
6. B-06: UTF-8-safe stdout in `analyze_trial.py`, with a test.
7. B-07(b): update `learning/CURRENT_STATE.md` at the end of INT-001. B-07(a) is fixed by the Reviewer in
   `tests/review/` in a later cycle.
