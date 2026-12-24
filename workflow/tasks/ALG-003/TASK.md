# ALG-003: Algorithmic validation, Phase 3: Dyna-Q validation

Author: Orchestrator · Created: 2026-12-20 · Status: DONE · Program: ALG-001..ALG-003

## Task statement
Faithful summary of the owner's Phase 3 brief and resume brief of 2026-12-20 (full text in the conversation).

**1. Audit the three components:**
- direct RL;
- model learning;
- planning.

Follow the whole execution sequence: observe → act → receive (r, s′) → direct update → model update →
sample observed pairs → simulate → planning updates.

**2. Investigate:**
- **The model itself:** its representation and initialisation; whether it keeps only the last
  transition, and whether that is appropriate for a stochastic environment; how reward and next state
  are stored and estimated; terminal transitions; unobserved pairs; invalid actions; stochastic
  modelling and model bias.
- **Planning:** the planning-step count; the sampling strategy; how planning interacts with exploration.
- **Over time:** seeds; adaptation to changing patient behaviour; model persistence and resets.

**3. Phase 1 findings to follow up:**
- the last-observation model and its bias on a stochastic MDP (ALG-001 R2: Q error 1.244, against
  0.282 with an all-outcomes model);
- 100 planning updates driven by a single observation; the online app starts with an empty model, so
  after one step only 0.9^101 of the prior remains for that pair (ALG-001A R-6);
- pre-training vs online learning;
- whether the model persists across sessions;
- Python vs JS differences.

**4. Comparison experiments:**
- **Planning budgets:** 0, 1, 5, 10, 20, 50, 100 (the deployed value is 100).
- **Learners:** standard Q-Learning; the current Dyna-Q (last-observation model); an **experimental Dyna-Q
  with an empirical transition distribution**.
- **Fairness:** identical real-interaction budgets, independent seeds, all six profiles, and
  deterministic, stochastic and changing environments.
- **Equivalence check:** Dyna-Q with 0 planning steps must match Q-Learning under matched random streams.

**5. Metrics:**
- sample efficiency, learning speed and convergence;
- policy quality on independent metrics; cumulative reward;
- computational cost;
- adaptation speed;
- model prediction error;
- difficulty progression;
- safety violations;
- sensitivity to unusual observations.

**6. Rules:**
- Find out whether the 100-step budget is justified by evidence.
- Do not assume more planning is better. Do not assume Dyna-Q beats Q-Learning.
- Fix confirmed defects. Evaluate alternative model representations separately, before any default changes.

**7. Outputs:**
- graphs, tables and conclusions in `ALGORITHM_AUDIT.md` Part 3;
- an independent review.

**The phase must answer:**
- Is this a correct Dyna-Q implementation?
- Does planning actually improve learning?
- Which planning budget works best under each condition?
- Does model bias harm the learned policy?
- Does Dyna-Q beat Q-Learning under fair conditions?

**Persistence checks** (from the resume brief): the Q-table and the Dyna-Q model must be correctly
serialised, restored and isolated between patients, between left and right arms, and between sessions.
- Use local tests. The Firebase Emulator is **not available**: no firebase CLI and no `firebase.json`,
  and installing it is a new global tool that needs approval. Use node tests of the real `docs/js`
  serialisation code against an in-memory fake of the Firestore calls instead.
- Never touch live Firebase.

## Scope
- In scope:
  - `backend/rl/dyna_q.py`, `docs/js/rl.js`, `docs/js/learner.js`, and `docs/js/session.js` / `main.js`
    as far as they load and save agents;
  - `scripts/pretrain_web_agent.py` (read-only, to understand it);
  - new tests under `tests/` and `docs/tests/`;
  - opt-in experiments under `experiments/`, with outputs under `results/alg003/`.
- Out of scope:
  - default changes (no change to the deployed n = 100, model type, prior or reward);
  - Phase 4 reward redesign.

## Restrictions
As in ALG-001 and ALG-002:
- read-only git;
- do not regenerate or overwrite `docs/js/model/*`;
- no live Firebase;
- preserve the frontend design;
- do not weaken tests;
- no fabricated or selective results;
- experimental alternatives are opt-in only;
- decisions are Proposed and use the next free D-number.

## Inputs
- `references/extracted/final_project_official.txt` (§4.5 Dyna-Q configuration, §4.9 IV, §4.10)
- `ALGORITHM_AUDIT.md` Parts 1–2
- `workflow/tasks/ALG-001*/`, `workflow/tasks/ALG-002/`
- `docs/DECISIONS.md` (D-052, D-056 and the web-agent decisions)
- `docs/WEB_AGENT_EVALUATION.md`

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-20 | Phase 3 brief and resume brief | Given by the owner | Run automatically after Phase 2 |
| 2026-12-20 | Decision-ID allocation | Orchestrator | This task uses D-082..D-089; renumber any other numbers in PLAN.md at handoff |
| 2026-12-20 | PLAN gate DR-1..DR-9 | Orchestrator under the owner resume brief | DR-1: the pre-registered protocol is approved (recorded as Proposed D-082). DR-2: as planned; the (r, s′, terminal, truncated) outcome and the mean-reward variant run on the reference MDPs only. DR-3 (decided once for ALG-002 Q-4/D-080 and ALG-003): a **confirmed defect** in `docs/js` agent load/save may be fixed with node regression tests and no UI or design change. This covers C-9 (a NaN in a stored agent crashes `afterSet`) and C-12 (save under the wrong uid). A wrong-length stored agent may be an intended migration from an older format: check the git history of learner.js read-only. If it is intended, document it only (Proposed, D-080 note); do not change behaviour. DR-4: no other docs/js change. DR-5: no; the developer drafts Part 3 in IMPLEMENTATION.md and the Orchestrator writes ALGORITHM_AUDIT.md. DR-6: the Emulator is not installed; the in-memory fake is the substitute, documented as a limitation. DR-7: the definitions are approved: band = share of sets 2..N with accuracy in [0.6, 0.9); adaptation speed as defined in the plan. DR-8: yes, the prior is read-only. DR-9: changing the deployed n or model kind is deferred; the results inform Proposed D-086 only. If a JS change touches `docs/sw.js`-cached files, bump the SW cache version. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-20 | PLANNING | Planner launched early; read-only. Implementation starts only after Phase 2 review |
| 2026-12-20 | PLAN APPROVED | Implementation queued after the ALG-002 review verdict |
| 2026-12-24 | IMPLEMENTED (C1) | Developer Cycle 1 complete (2844 passed); experiment run 2 complete (H0 rejected) |
| 2026-12-24 | CHANGES_REQUIRED | Review Cycle 1: R-1 blocking (verdict-label mismatch), R-2..R-8 minor; R-7 (42.3 min wall time) waived by the Orchestrator |
| 2026-12-24 | DONE | Developer Cycle 2 (re-analysis from raw.pkl, no verdict changed); review Cycle 2 APPROVED (2909 passed, node 76/14/7, pyright 10, prior SHA unchanged). ALGORITHM_AUDIT.md §3A and §3C written by the Orchestrator |
