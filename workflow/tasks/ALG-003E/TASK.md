# ALG-003E: Evaluation root causes and simulator profile audit

Author: Orchestrator · Created: 2026-12-20 · Status: DONE (APPROVED in Review Cycle 2; not committed) · Parent: ALG-003 (program ALG-001..ALG-003)

## Task statement
This summarises the owner's resume brief of 2026-12-20, sections "Important research findings" and
"Patient simulator".

**1. Root causes of the evaluation results.** The spec (§4.9 IV) sets a 90 % target for appropriate
difficulty adjustment. `docs/WEB_AGENT_EVALUATION.md` reports:
- about 68 % appropriate adjustment overall;
- about 1 % for advanced patients;
- about 100 % session completion;
- 86 % for the rule baseline.

For each candidate cause, measure whether it contributes and how much:
- state representation;
- Q-Learning updates;
- Dyna-Q planning;
- reward design;
- simulator assumptions;
- safety constraints;
- how the evaluation metric is defined, including whether it unfairly favours the rule baseline (for
  example, if the "change needed" definition shares thresholds with the rule baseline);
- ensemble averaging (D-056);
- pre-training vs run-time differences (guards; ALG-001 F-8).

Rules:
- **Do not manipulate the metric to reach 90 %.** Alternative metric definitions may be reported only as
  clearly labelled sensitivity analyses, next to the original.
- **Do not change the default reward.** Reward redesign is Phase 4.
- Ablations must be opt-in and must not touch the deployed prior.

**2. Profile audit.** For the six synthetic profiles, document every simulation parameter:
- its mathematical role;
- its source or justification (from `docs/DECISIONS.md`, `docs/RESEARCH_NOTES.md` and the code; mark
  "assumption" where none exists, and never invent a source);
- whether it rests on evidence or is an assumption;
- its effect on simulated behaviour.

Then verify with controlled simulations that each profile behaves as intended. Phase 5 (simulator
redesign) is out of scope.

## Scope
- In scope: read-only analysis; opt-in experiments under `experiments/` with outputs under
  `results/alg003e/`; tests under `tests/`; documentation.
- Out of scope: changes to defaults, reward, metric definitions, the prior or simulator parameters.

## Restrictions
Same as ALG-001..ALG-003.

## Inputs
- `docs/WEB_AGENT_EVALUATION.md`, `scripts/evaluate_web_agent.py`, `scripts/pretrain_web_agent.py`
- `backend/simulation/{patient,profiles}.py`, `backend/training/baselines.py`
- `references/extracted/final_project_official.txt` (§4.8 II and IV, §4.9 IV, §4.10)
- `ALGORITHM_AUDIT.md`
- ALG-001A R-12: the frozen guarded prior never goes above 90° for any profile.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-20 | Resume brief | Given by the owner | Part of the Phases 1–3 program |
| 2026-12-20 | Decision-ID allocation | Orchestrator | This task uses D-090..D-097; renumber any other numbers in PLAN.md at handoff |
| 2026-12-20 | PLAN gate DR-1..DR-7 | Orchestrator under the owner resume brief (reversible, experiment-only) | DR-1: the existing §4.9 IV metric stays primary; its operational definition stays an advisor question (noted in SPEC_IMPLEMENTATION_GAP.md). DR-2: the E4 counterfactual 'advanced' patients are allowed inside the experiment only. They are labelled counterfactual and use only values that already exist in other profiles; no new numbers. DR-3: S4 is not run (no owner or advisor thresholds). DR-4: if the stop rule runs out, stop and report. DR-5: profile claims that fail become Phase 5 inputs only, with no value changes. DR-6: missing upstream results are marked 'pending', with no substitute run. DR-7: the constructed reference policy is reported and labelled non-deployable. Results go to docs/EVALUATION_ROOT_CAUSES.md and docs/PROFILE_AUDIT.md (developer-owned); the Orchestrator links them from ALGORITHM_AUDIT.md Part 3. Implementation is queued after ALG-002 (it needs the R-12 results). |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-20 | PLANNING | Planner launched; read-only |
| 2026-12-20 | PLAN APPROVED | Queued after ALG-002 implementation (needs E-R12 results) |
| 2026-12-22 | IMPLEMENTING | Developer launched (E0 gate first). Runs alongside the ALG-002 review |
| 2026-12-23 | IN_REVIEW | Developer Cycle 1 done: E0 passed; no implementation bug; the M1 identity explains the rule baseline's 86 %; several causes compound for advanced patients; the 75,735 s wall time (host suspended about 20.5 h) was disclosed and flagged by the watchdog. Independent reviewer launched |
| 2026-12-24 | DONE | Review Cycle 2 APPROVED. R-9 (new tests take about 50 s against a 30 s target) accepted by the Orchestrator and disclosed. The stale 'pending' cells in attribution.csv are accepted (code fixed; no re-run). The CURRENT_STATE R-1 wording is carried over to the ALG-003 developer |
