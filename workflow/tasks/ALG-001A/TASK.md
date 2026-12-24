# ALG-001A: Independent MDP analysis (parallel to ALG-001 planning)

Author: Orchestrator · Created: 2026-12-20 · Status: DONE (analysis delivered, verdict APPROVED; findings reconciled in ALG-001/TASK.md) · Parent: ALG-001

## Task statement
This is a read-only, independent analysis by a reviewer instance, run in parallel with the ALG-001
planner, so that two separate analyses of the MDP can be compared. Questions:

1. **Reconstruct the MDP from the code, not from the docs**, for Model A and Model B:
   - S, A, the transition structure and the reward;
   - γ, the initial state and terminal/episode handling;
   - the safety constraints.
2. **Markov property.** For each candidate hidden variable, find whether it really exists in the
   simulator or the app and whether it affects the next state or the reward given (s, a): fatigue
   within and across sets, set index, previous performance, ability and its improvement, noise,
   variability, quit probability, and accuracy feeding the safety guards. Classify the problem as an
   MDP, a POMDP or a non-stationary environment, separately for the simulator and for the app.
3. **Empirical evidence where it is cheap.** For example, with fixed seeds, collect (s, a) → (s',
   performance level, reward) samples from the simulator, condition on extra history (set index,
   previous level) and measure whether the distributions differ. Report the commands, seeds and the
   actual numbers. Write scripts to the scratchpad or as tests under `tests/review/`.
4. **Transition-model checks:**
   - probability normalisation of the Model B performance-level transitions, if any are estimated or used;
   - reachability of states from the initial states;
   - impossible transitions and boundaries;
   - consistency between training and inference: the Python runners against the web port in
     `docs/js/`, including state encoding, permitted actions, guards and bootstrapping (D-052).

Each finding must be labelled as an implementation bug, a modelling/research limitation, or a
documentation inconsistency, with evidence (file:line, run output).

## Restrictions
- Read-only git.
- Write only `tests/review/**` (optional) and `workflow/tasks/ALG-001A/REVIEW.md`.
- No production code changes.
- No fabricated numbers.
- No clinical claims.

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-20 | IN_REVIEW | Launched in parallel with the ALG-001 planner |
