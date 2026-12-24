# ALG-002: Algorithmic validation, Phase 2: Q-Learning correctness and validation

Author: Orchestrator · Created: 2026-12-20 · Status: DONE (APPROVED in Review Cycle 2; not committed) · Program: ALG-001..ALG-003

## Task statement
This summarises two owner briefs: the Phase 2 brief and the resume brief of 2026-12-20. The full text
is in the conversation.

**1. Audit the Q-Learning implementation against the Bellman optimality update.**
- Update rule: Q(s,a) ← Q(s,a) + α[r + γ·max_{a′} Q(s′,a′) − Q(s,a)].
- On a terminal transition the target contains only r. On a truncated one it bootstraps.

Areas to check:
- Q-table initialisation; state and action indexing.
- α and γ.
- ε-greedy exploration and decay; tie-breaking.
- Valid and permitted action masking.
- Terminal and truncated transitions, episode truncation, reward propagation.
- Seeds and reproducibility.
- Q-table save/load (Python and JS).
- Training vs evaluation separation; accidental Q-table resets.
- Numerical stability.

**2. Independent tests.**
- Hand-calculated expected Q-values for single updates and for sequences of updates.
- An independent reference implementation, not the project's classes, used as an oracle.
- Small deterministic and stochastic reference environments with known optimal Q, computed by value
  iteration.

**3. Measurements on the reference environments**, over multiple seeds and with acceptance criteria
fixed in advance:
- Q-value estimation error.
- Agreement with the optimal policy, counting equivalent optimal actions as agreement.
- Convergence behaviour.
- State-action coverage.
- Sensitivity to initialisation.
- Effect of exploration.

Do not claim theoretical convergence without checking its assumptions: visits to every pair, the
Robbins–Monro step size (a constant α does not satisfy it), and a stationary MDP.

**4. Does Q-Learning learn *useful* policies under the project's simulator?** Answer with independent
outcome metrics, not the agent's own return.

**5. Fixes.** Fix confirmed bugs, each with a regression test that fails on the old code.

**6. Document everything in `ALGORITHM_AUDIT.md`** (Part 2): equations, numerical examples, plots and
actual results.

**7. Independent mathematical review**, ending in APPROVED.

The phase must answer:
- Does the Q-Learning implementation learn correctly?
- Are the Bellman updates correct?
- Does it recover the known optimal policy?
- Are the current hyperparameters justified?

## Scope
- In scope:
  - `backend/rl/q_learning.py`, `backend/rl/episode.py`;
  - the runners in `backend/training/*`, as far as they drive Q-Learning;
  - the JS port `docs/js/rl.js` and `docs/js/learner.js` (the Q-Learning part);
  - new tests under `tests/`;
  - opt-in experiments under `experiments/`, with outputs under `results/alg002/` (git-ignored).
- Reuse what Phase 1 already established, citing it rather than repeating it:
  - `tests/test_reference_mdp_learning.py` (R1–R4);
  - `experiments/mdp_validation.py`.
- Out of scope:
  - Dyna-Q planning and model questions (Phase 3, ALG-003);
  - reward redesign (Phase 4; **the default reward must not change**);
  - simulator redesign (Phase 5).

## Restrictions
Same as ALG-001 (see `workflow/tasks/ALG-001/TASK.md`):
- Git is read-only.
- No change to the production MDP, reward, learning defaults or clinical thresholds.
- Do not regenerate or overwrite `docs/js/model/dyna_q_prior.json`, `docs/js/model/model_a.js` or
  `docs/tests/golden/*`.
- No live Firebase.
- Do not weaken tests. Do not fabricate or selectively report results.
- Experimental alternatives are opt-in only.
- Decisions go to `docs/DECISIONS.md` as Proposed. Next free ID: see the end of `docs/DECISIONS.md`
  after ALG-001; D-068..D-074 are used by ALG-001.

## Inputs
- `references/extracted/final_project_official.txt` (`FINAL PROJECT.docx`, primary; §4.4, §4.5, §4.9 IV, §4.10)
- `ALGORITHM_AUDIT.md` (Part 1)
- `AMIT.md`, `CLAUDE.md`, `AGENTS.md`
- `docs/MDP_DESIGN.md`, `docs/DECISIONS.md`, `docs/REWARD_RESEARCH.md`, `docs/WEB_AGENT_EVALUATION.md`, `docs/EXPERIMENTS.md`
- `workflow/tasks/ALG-001/*`, `workflow/tasks/ALG-001A/REVIEW.md`

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-20 | Phase 2 brief and resume brief | Given by the owner | Run automatically after Phase 1; do not stop unless a genuine blocker needs the owner |
| 2026-12-20 | PLAN gate (Q-1..Q-7) and decision-ID allocation | Orchestrator under the owner resume brief | **ID allocation for the whole program** (avoids collisions between planners): ALG-001 D-068..D-076; **ALG-002 D-077..D-081** (PLAN's D-075→D-077, D-076→D-078, D-077→D-079, D-078→D-080, D-079→D-081); ALG-003 D-082..D-089; ALG-003E D-090..D-097. Q-1: pre-registration approved (recorded as Proposed D-077). Q-2: the **existing** metric IV definition stays primary; the 'feasible' variant is reported only as a labelled sensitivity analysis next to it (no metric manipulation). Q-3: no convergence theorem may be cited as verified. Kaelbling, Littman & Moore (1996), listed in FINAL PROJECT.docx's references, may be named as the candidate source with 'citation to be verified by the owner'; the assumptions (GLIE, Robbins–Monro, stationarity) must be checked explicitly. Q-4: no JS app change in ALG-002; findings documented, proposals Proposed (D-080). Q-5: confirmed bugs are fixed with a regression test only if no default, committed output or prior changes; otherwise they are documented as Proposed. Q-6: the developer drafts Part 2 in IMPLEMENTATION.md and the Orchestrator transfers it into ALGORITHM_AUDIT.md. Q-7: a two-process pool is allowed. Implementation starts after ALG-001 Cycle 2 ends, so developers run one at a time on the shared learning/DECISIONS files. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-20 | PLANNING | Planner launched while the Phase 1 review completes |
| 2026-12-20 | PLAN APPROVED | Queued: developer starts when ALG-001 Cycle 2 has finished |
| 2026-12-22 | IN_REVIEW | Developer Cycle 1 done (2655 passed; no implementation bug confirmed; reference run 4.7 h overrun disclosed, most likely the host was suspended). Independent reviewer launched |
| 2026-12-22 | DONE | Review Cycle 2 APPROVED (R-1..R-8 fixed; N-1 applied in ALGORITHM_AUDIT.md). The CURRENT_STATE alignment is carried over to the ALG-003E developer. Part 2 written by the Orchestrator |
