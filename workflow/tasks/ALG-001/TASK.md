# ALG-001: Algorithmic validation, Phase 1: MDP validation

Author: Orchestrator · Created: 2026-12-20 · Status: DONE (APPROVED in Review Cycle 2; not committed)

## Task statement
The owner has started a phased algorithmic validation of the RL system. The goal is to establish whether
it is mathematically correct, actually learns, adapts to different patients and produces meaningful policies.
Each phase runs only when the owner sends it; this task is **Phase 1 only**.

Owner brief for Phase 1 (faithful summary; the full text is in the conversation):

1. Reconstruct the complete MDP for Model A and Model B: S, A, P(s'|s,a), R(s,a,s'), γ, the initial-state
   distribution, terminal conditions, episode boundaries and safety constraints. Identify the actual
   purpose of each model and how they differ.
2. Validate the Markov property. Check whether hidden variables violate it (fatigue, previous
   performance, previous difficulty, ability, pain/discomfort, session history, recovery between
   sessions, consecutive successes/failures, patient-specific traits), considering only variables that
   matter in this implementation. Classify the problem as an MDP, a POMDP or a non-stationary
   environment.
3. Validate the transition model: probability normalisation, valid and reachable states, impossible
   transitions, boundaries, terminal handling, whether discretisation keeps the relevant information,
   and training/inference consistency.
4. Write automated mathematical tests: deterministic examples, stochastic transition tests, boundary
   cases, state aliasing. Where feasible, build a small reference MDP with a known optimal solution and
   compare the implementation's behaviour against it.
5. Fix confirmed implementation bugs. For conceptual modelling problems, document proposed alternatives
   and implement isolated experiments where useful. Do **not** silently redefine the production MDP.
6. Write a complete MDP specification into the cumulative root document `ALGORITHM_AUDIT.md`:
   equations, state/action tables, transition examples, assumptions, limitations, conclusions.
   An independent review is required before Phase 1 is complete.

The phase must answer explicitly:
- Is the current MDP formulation mathematically appropriate?
- What information is missing?
- Can the agent learn an appropriate policy from these states?
- What modelling limitations remain?

Required loop: Planner plan → Developer corrections → Reviewer validation → Developer resolves findings →
Reviewer final verification → Orchestrator documentation.

## Scope
- In scope:
  - analysis of `backend/core`, `backend/rl`, `backend/reward`, `backend/safety`, `backend/simulation`
    and `backend/training`, and of the web port (`docs/js/*.js`) where it matters for
    training/inference consistency;
  - new mathematical tests;
  - fixes for confirmed implementation bugs, each with a regression test;
  - isolated experiments (opt-in; the defaults stay unchanged);
  - documentation.
- Out of scope:
  - Q-Learning/Dyna-Q convergence studies, reward redesign, personalisation experiments and other
    later phases, except where Phase 1 needs them as evidence;
  - frontend design changes;
  - regenerating the committed web model files (`docs/js/model/*`, `docs/tests/golden/*`) unless a
    confirmed bug requires it, which needs the Orchestrator's approval first.

## Restrictions
- **Git:**
  - Read-only only. No commit, push, staging, branch creation or switch, merge, rebase,
    cherry-pick, reset or clean.
  - No stash apply/pop/drop/clear.
  - No remote changes. Backups (`backup-before-main`, `stash@{0}`) stay intact.
- **Methodology:**
  - Do not change the production MDP, reward, learning rules, clinical thresholds or the research
    methodology silently. Changes go to `docs/DECISIONS.md` as **Proposed**; the next free ID is
    **D-068** (D-065..D-067 are reserved for DEV-010..012).
  - Do not weaken or delete tests. Do not fabricate results.
  - Every number reported must come from an actual run with a recorded command and seed.
  - Keep experimental alternatives isolated from the default model (opt-in flags or separate
    modules/scripts).
  - Label each finding as one of:
    - **implementation bug**
    - **modelling / research limitation**
    - **documentation inconsistency**
  - Unit tests passing is not evidence of learning.
- **Ownership:**
  - `ALGORITHM_AUDIT.md` (project root) is written by the Orchestrator from the agents' reports.
  - The Developer puts the full technical MDP specification draft in `IMPLEMENTATION.md`.
  - `learning/CURRENT_STATE.md` must name every `git status --porcelain` path. The porcelain test
    requires this, and new files include `ALGORITHM_AUDIT.md`.

## Inputs
- `AMIT.md`, `CLAUDE.md`, `AGENTS.md`
- `docs/MDP_DESIGN.md`, `docs/DECISIONS.md`, `docs/REWARD_RESEARCH.md`, `docs/RESEARCH_NOTES.md`,
  `docs/EXPERIMENTS.md`, `docs/WEB_AGENT_EVALUATION.md`, `docs/EXERCISE_GEOMETRY.md`
- `references/extracted/project_specification.txt` (primary requirements),
  `references/notebooklm_mdp_research.txt` (proposals only)
- Code: `backend/**`, `docs/js/{reward,rl,learner,difficulty}.js`, `scripts/pretrain_web_agent.py`
- Independent parallel analysis: `workflow/tasks/ALG-001A/REVIEW.md`, once it is available

## Approved decisions that apply
- Every Approved/Preliminary decision in `docs/DECISIONS.md`, in particular:
  - adaptation at the end of each set;
  - actions change one dimension by one level, or KEEP;
  - the safety gate is independent and always final;
  - α = 0.1 and γ = 0.9 come from the specification;
  - D-048 and D-055 accuracy guards;
  - D-050 change cost and challenge term;
  - D-052 a completed session is not terminal for learning;
  - D-056 ensemble prior;
  - Model B stays experimental.
- INT-001 outcome: the working tree is the baseline (2412 Python tests passed; node tests 76/76).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-20 | Phase 1 brief | Given by the owner | Execute Phase 1 only; do not start Phase 2 automatically |
| 2026-12-20 | Phases 2–5 briefs (Q-Learning, Dyna-Q, reward, simulator) | Given by the owner in one message | They become ALG-002..ALG-005. They run strictly in order, each starting only after the previous phase's final review. A phase report follows each phase. No phase beyond 5 is started |

| 2026-12-20 | PLAN.md rev 1 gate + reconciliation with ALG-001A | Orchestrator under the owner brief: only reversible, documentation or test-only decisions. Nothing here changes the production MDP | **Reconciliation:** the plan and ALG-001A agree that no implementation bug is confirmed and that the problem is partially observable, time-dependent and non-stationary. ALG-001A adds measured evidence: R-1..R-12, TV values and the Python/JS exact match. ALG-001A R-5 (D-052 bootstrap state) and R-6 (online Dyna planning with an empty model overwrites the prior) are recorded as major modelling findings; R-6 is carried into Phase 3 (Dyna-Q). R-7 (untrained pairs reachable under the guards, ties) and R-12 are carried into Phase 2. **D-068:** record the POMDP / time-dependent / non-stationary framing as a *Proposed* decision and use it in ALGORITHM_AUDIT.md (description only; the model is unchanged). **D-069:** do not run the E-2 set-index learning experiment in Phase 1; reference MDP R3 and the ALG-001A measurements cover the mechanism. **D-070:** fatigue and history proxies are research proposals only. **D-071:** if the developer confirms F-6, add input validation (raise `ValueError` for a completed set with no accuracy on the Python Model B path) with a regression test. Allowed only if no default output changes; otherwise leave it as Proposed. **D-072:** the test-only threshold-equality check is approved. **D-073:** the F-9 course-boundary fix is deferred and stays *Proposed*: it needs the prior regenerated, so the human must decide. **D-074:** no new golden file. The Python/JS session cross-check is covered by ALG-001A's `tests/review/alg001a_session_crosscheck.mjs`; a committed golden trace stays *Proposed*. **F-11:** correct the comment in `reward.js` only (no behaviour change), plus a tolerance test if useful. **F-23 (AMIT.md):** the Orchestrator fixes it. |  |
| 2026-12-20 | Owner resume brief (after the usage limit) | Given by the owner | Authorises finishing Phase 1 and continuing automatically through Phases 2 and 3; stop only for genuine blockers; Phase 4 needs explicit approval. Primary spec for this program: `FINAL PROJECT.docx`. Its extract `references/extracted/final_project_official.txt` was verified byte-identical to a fresh extraction on 2026-12-20; sections 4.3–4.10. **Supersedes D-069 (deferral):** the owner asks for isolated experiments comparing the current state with alternatives (set index, fatigue proxy, capacity/profile information, session-boundary handling) and for measuring policy quality. These become ALG-001 Cycle 2 (opt-in only; defaults and the deployed prior unchanged). Additional deliverables: SPEC_IMPLEMENTATION_GAP.md, a root-cause investigation of the evaluation results (68 % appropriate adjustment, about 1 % for advanced patients, rule baseline 86 %), an audit of the six profiles' parameters, and checks that Q-table and model persistence is isolated (patient / arm / session; no live Firebase writes). |
| 2026-12-20 | PLAN rev 2 gate (state-representation experiment) | Orchestrator under the owner resume brief | Approved as pre-registered (arms B0, Bt, BF, BH, BO oracle, B0-term, B0-true; frozen evaluation without guards as primary, guarded as secondary). D-075 is recorded as Proposed. **D-076** (optional `state_encoder=None` hook in the production runner) may be used only if the experiment copy cannot be kept bit-identical, and only with a byte-identical default checksum; it stays Proposed. D-069 is marked *Superseded by the owner brief of 2026-12-20*; the Orchestrator owns that approval-status edit. DR-8: adopting any representation remains an academic decision. If the budget rule gives fewer than 6,000 sessions, the developer stops and reports. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-20 | PLANNING | Task created; planner (ALG-001) and independent analysis (ALG-001A) launched in parallel |
| 2026-12-20 | PLAN APPROVED | PLAN rev 1 + ALG-001A (APPROVED, 12 findings, no bug) reconciled; developer launched |
| 2026-12-20 | IN_REVIEW | Developer Cycle 1 done (2525 passed; pyright 14 = 10 old + 4 in ALG-001A reviewer files). Reviewer Cycle 1 interrupted by the API usage limit (wrote `tests/review/alg001_mutation_harness.py`, `test_alg001_independent.py`; no REVIEW.md yet); resumed |
| 2026-12-20 | CHANGES_REQUIRED → IMPLEMENTING | Review Cycle 1: CHANGES_REQUIRED (wording and evidence strength only: R-1..R-4, R-6; maths re-derived independently, 12 of 13 mutants caught, pyright back to 10). Developer Cycle 2 launched: corrections + PLAN rev 2 experiment |
| 2026-12-21 | IN_REVIEW | Developer Cycle 2 done (corrections + state-representation experiment, 2579 passed) |
| 2026-12-21 | DONE | Review Cycle 2 APPROVED (R-9 interval-method caveat and R-10 boundary caveat recorded in ALGORITHM_AUDIT.md §1.8). Part 1 of ALGORITHM_AUDIT.md finalised by the Orchestrator |
