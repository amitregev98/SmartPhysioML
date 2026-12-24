# RES-003: Plan

Author: Planner · Revision: 1 · Date: 2026-12-06

## 1. Inputs reviewed
Read: `workflow/tasks/RES-003/TASK.md`; the Milestone 3 brief, PHASE 2 and PHASE 3 (appendix of `workflow/tasks/QA-002/TASK.md`, lines 247-356); `CLAUDE.md`; `backend/reward/set_reward.py` (whole file, line numbers below refer to it); `docs/MDP_DESIGN.md` §9-§10 and Model A size (line 91); `docs/RESEARCH_NOTES.md` §8 (reward, easy-bias measurement, lines 246-320); `docs/EXPERIMENTS.md` §8.2 (line 329, easy-bias in the runner results); `docs/DECISIONS.md` (D-034, D-037, D-042 and the reward-related entries); `references/extracted/project_specification.txt` (lines 114-121, 189) and `references/extracted/tsiakas_2015.txt` (reward text).
Not read in full (the developer must): `experiments/reward_curves.py` (CLI: `--seed`, `--svg-dir`), `docs/ADVISOR_QUESTIONS.md` (the Q-/A- numbering must be checked for the next free IDs), `backend/simulation/patient.py` (for P-1/P-2 monotonicity claims).
Availability of sources: `references/extracted/project_specification.txt` and `tsiakas_2015.txt` exist. No external scholarly access is assumed; no source other than Tsiakas et al. (2015) and the specification exists in `references/`. A grep of `docs/` and `references/` finds NO citation of Ng et al. (1999), Csikszentmihalyi or Vygotsky. They may be named only as "general background, not cited from the repository", and the developer must not give a year, title or theorem number from memory beyond "Ng et al. 1999, potential-based shaping". "Sutton and Barto" appears in `docs/DECISIONS.md` (D-039 area, line ~407) without bibliographic details; it may be mentioned as a textbook already named there, with no page claims.

## 2. Requirements

### Approved requirements (authorisation or specification)
- R1. Brief PHASE 2 (QA-002 TASK.md l.247-313): analyse the existing reward term by term; investigate reward hacking, objective misspecification, scaling, challenge vs success, improvement-relative reward, safe progression, potential-based shaping and its assumptions, immediate vs long-term, Markov effect of historical variables; deliver `docs/REWARD_RESEARCH.md` with equations, simulator evidence, >= 3 candidates, assumptions, weaknesses, circularity risks, experimental protocol, advisor/physiotherapist questions; four evidence classes separated; no invented papers or clinical values; the existing reward stays the unchanged baseline.
- R2. Specification EQ9 / §4.4.3: reward = Accuracy + Movement Quality + Time + Completion - Quit Penalty. Spec text (extracted l.117): the accuracy reward "encourage[s] an optimal level of challenge rather than effortless success"; too easy gives little reward. Spec §4.8 III (l.189) names the easy/hard bias risk. The specification defines no component function, weight or scale.
- R3. Brief PHASE 3 (l.317-356) is the consumer: >= 3 distinct, configurable strategies that do not replace the default, each with input contract, coefficients, breakdown, formula, assumptions, determinism, validation. This plan must therefore give equations precise enough to implement.
- R4. Project rules: reward separate from safety, action selection, hidden simulator variables (so the reward may read only the seven `ObservedSetPerformance` fields, plus, for candidates, the agent-visible state and the previous observation); all numbers [SIM] or "TBD - requires validation"; decisions Proposed.

### Preliminary decisions and proposals (not approved)
- D-034 (reward package, [SIM] weights), D-037 (update on executed action), D-042 (reward-independent metrics): all Proposed. The challenge band [0.6, 0.9] is [SIM], not clinical.
- Candidate formulations created by this task are engineering proposals only.

### Unresolved
Difficulty targets, success-rate band, what "effort" means, fatigue/pain signals, safe progression rate: clinical, see §6.

## 3. Current state of the code
`backend/reward/set_reward.py` (427 lines; `backend/reward/__init__.py` re-exports). Facts the document must reproduce exactly (developer re-verifies each line number before writing; if a number differs, the code wins):
- Observation contract: Protocol `ObservedSetPerformance`, seven fields (l.73-95). `reward_for_step(observation, outcome, config)` (l.323-402) returns a `RewardBreakdown` (l.234-248). It takes NO state, NO action, NO difficulty and NO history: the reward is a function of the next set's observed performance and the step outcome only.
- Term equations (l.360-389): s_acc = A or 0 (l.361); s_q = Q or 0 (l.362); tau = T/m, s_time via `time_score` (l.251-262, piecewise linear, 1 up to tau_ok, 0 from tau_max); s_comp = m/R (l.365); bonus b only for SESSION_COMPLETED (l.381); optional challenge g(A) (`challenge_score` l.265-276; used at l.383-384); penalty P only for PATIENT_QUIT, never SAFETY_STOP (l.385). total = fsum(...) (l.387-389).
- Config: `RewardConfig` (l.177-231): `max_total` = fsum of the six positive weights (+ challenge weight), `min_total` = -P. [SIM] example (l.405-421): all weights 1, b = 1, P = 5, tau_ok = 4 s, tau_max = 12 s; challenge example (l.424-426): weight 1, band [0.6, 0.9], ramp 0.3.
- Consequences to derive in the document: CONTINUE step total lies in [0, 4]; SESSION_COMPLETED in [0, 5]; quit step in [-5, -1] (for 4 unit weights, P = 5, m < R so s_comp < 1; the developer must check the exact bound); nothing in the reward depends on the difficulty chosen except through the simulator's performance response.
- Caller: `backend/training/runner.py` l.294-334: the reward of decision t uses the observation of set t+1 played at `next_state`; `state`, `executed`, `next_state` and the previous `observation` are all available at the call site (l.296-320), but are not passed to the reward. This is the extension point for DEV-009 (candidates may read agent-visible state and the previous observation, never hidden simulator state). `evaluation.py` l.153 is a second call site (reward-independent metrics plus the return under the training reward).
- Model A: n = (5, 3, 4) levels, |S_A| = 60, 7 actions (KEEP plus one of three dimensions up/down), with a safety-permitted mask (`MDP_DESIGN.md` l.91, l.148). The state holds difficulty only: no performance, no fatigue, no history.
- Existing evidence (already in the repo, to be cited not re-invented): `RESEARCH_NOTES.md` §8.4 (first-set mean reward per profile at easy/medium/hard, prediction made before measurement, "advanced" margin 0.007 within noise); `EXPERIMENTS.md` §8.2 l.329-334 (fixed_easiest has the highest discounted return under default and challenge rewards when pooled).
- Sign-rule gap to analyse: spec Fig. 4 / `MDP_DESIGN.md` l.262-264 says too easy gives r near 0; the implemented reward gives about +4 per step at the easiest setting (RESEARCH_NOTES l.298-300). The document must state this as a simulator/spec finding, not a bug fix.

## 4. Design and implementation steps
Docs-only task. The Developer works in this order and saves after each step (long single writes stalled earlier attempts: write `docs/REWARD_RESEARCH.md` section by section, one Edit or Write of at most ~4-6 KB each).

1. Re-read `backend/reward/set_reward.py`; confirm every line number of §3. Run the evidence commands (step 3) first, into a scratch directory, and keep the raw outputs for IMPLEMENTATION.md.
2. Create `docs/REWARD_RESEARCH.md` with a header (SIMULATION-ONLY, research prototype, not clinical), an evidence-class legend (below) and the section skeleton, then fill one section at a time.
3. Evidence commands (all read-only; outputs only to stdout or to the session scratch directory or a git-ignored folder such as `results/`; verify with `git status --porcelain` that no new untracked file appears under `results/` etc.):
   - `.venv/Scripts/python.exe -m experiments.reward_curves --seed 2026` (curves, termination table, E1-E8, per-profile first-set diagnostic).
   - Optionally `--svg-dir <scratch>` (not committed).
   - If the existing output does not show the needed evidence (per-term contribution by difficulty cell; the same for the challenge-ON config; the Spearman/ordering of mean reward against difficulty index D), the developer may add ONE small deterministic script `experiments/reward_term_analysis.py` (seeded, uses only public APIs of `backend.simulation`, `backend.reward`, `backend.core`, no hidden state beyond what `reward_curves.py` already uses; writes only to stdout) plus ONE test `tests/test_reward_term_analysis.py` (smoke: runs with a tiny sample, deterministic for a fixed seed, valid output). No production code change.
4. Section content (see "Expected mathematical behaviour" for the required derivations and candidate equations).
5. `docs/DECISIONS.md`: append Proposed rows for the candidates and the research findings (next free ID from D-047; the Orchestrator assigns the final IDs). Append rows only; do not change any existing row or status.
6. `docs/ADVISOR_QUESTIONS.md` is NOT in the developer's list of files to change: the questions live in REWARD_RESEARCH.md §11 and are numbered `RQ-1...`. The Orchestrator may merge them later. (Reason: avoids ID collisions with parallel work.)
7. `learning/CURRENT_STATE.md` (must name the basename of every path in `git status --porcelain`, including `REWARD_RESEARCH.md`, `reward_term_analysis.py` and its test if created, `DECISIONS.md`, `DEVELOPMENT_JOURNAL.md`, `IMPLEMENTATION.md`, and every other already-modified/untracked path at that moment: run `git status --porcelain` last, after all other edits), `learning/DEVELOPMENT_JOURNAL.md` (short entry, no invented dates), `workflow/tasks/RES-003/IMPLEMENTATION.md`.
8. Full suite `.venv/Scripts/python.exe -m pytest` must stay green (baseline 1760 tests; QA-002 runs in parallel and may change the count).

### Required structure of docs/REWARD_RESEARCH.md
Each claim carries one of four tags, visibly: **[LIT]** literature-supported (only Tsiakas et al. 2015 and the specification, with section/page, or explicitly "general background, not cited from the repository"); **[SIM]** simulator finding (command, seed, number); **[HYP]** engineering hypothesis (testable, untested); **[CLIN]** unresolved clinical assumption (listed in §11 questions). Sections: 1 Scope and evidence classes; 2 Current reward, term by term (equations, file:line); 3 Why it favours easy difficulty (derivation plus [SIM] evidence); 4 Failure modes (reward hacking, misspecification, scaling, challenge vs success, quit penalty, missing-as-zero); 5 Improvement, safe progression, immediate vs long-term; 6 Potential-based shaping and its assumptions; 7 Markov property and history; 8 Candidate formulations C1-C4; 9 Circularity risks; 10 Experimental protocol; 11 Questions RQ-1.. for advisor and physiotherapist; 12 Limitations and what this document does not claim.

### Files to create or change
| File | Action |
|------|--------|
| `docs/REWARD_RESEARCH.md` | create (main deliverable, target 25-40 KB) |
| `docs/DECISIONS.md` | append Proposed rows only (next free ID from D-047) |
| `learning/CURRENT_STATE.md`, `learning/DEVELOPMENT_JOURNAL.md` | update (coupled test for CURRENT_STATE) |
| `workflow/tasks/RES-003/IMPLEMENTATION.md` | create |
| `experiments/reward_term_analysis.py`, `tests/test_reward_term_analysis.py` | OPTIONAL, only if needed for the evidence |
| NOT touched | everything in `backend/**`; `q_learning.py`, `episode.py`, `baselines.py`, `run_experiments.py` and their tests (QA-002 owns them); `.codex/`, `AGENTS.md`; `references/**`; any recorded results |

### Expected mathematical behaviour

#### A. Derivations the document must contain (Developer verifies each against code and simulator; claims not verifiable are tagged [HYP])
Notation: d = difficulty (angle level, tolerance level, repetition level; Model A), p(d) = distribution of the observed set performance at d, a(d) = mean accuracy, q(d) = mean quality, m(d)/R(d) = mean completion fraction, h(d) = quit probability.
1. Expected one-step reward at difficulty d (CONTINUE, challenge OFF): E[r | d] = w_a a(d) + w_q q(d) + w_t E[s_time(d)] + w_c E[m/R](d) - P h(d) (+ b on the last step). Every term is a non-negative weight times a performance score; there is no term that rewards difficulty itself.
2. Easy-bias argument: if a(d), q(d), E[s_time], E[m/R] are non-increasing and h(d) non-decreasing in d, then E[r | d] is non-increasing in d, so the one-step-greedy optimum is the easiest cell. The simulator is built so that a larger zone never lowers accuracy (P-1) and a smaller angle never completes fewer repetitions (P-2) (`RESEARCH_NOTES.md` §8.4, `patient.py`); this monotonicity is a SIMULATOR property, which makes "easy wins" partly circular (state it). Extend to the discounted return: if the per-step reward is pointwise ordered in d and the easier next state has a value no lower than the harder one (the value-monotonicity of V*, [HYP], testable on the converged table), then Q*(s, easier) >= Q*(s, harder) for every s. The document may show the weaker, fully provable statement (one-step ordering) and tag the multi-step extension [HYP].
3. Normalisation hides volume: s_comp = m/R and s_time use per-repetition or per-fraction scores, so a harder repetition count R (e.g. 10 vs 3) earns no more reward than an easy one; the reward is scale-free in the exercise dose. Accuracy A is the in-zone fraction for the CURRENT zone, so shrinking the tolerance lowers A (cost) but enlarging it raises A (free gain): A is difficulty-confounded, not an effort measure.
4. Ceiling/saturation: at the easy cell for strong profiles A, Q, s_time, s_comp are near 1, so the total sits near its cap (4, or 5 on the bonus step) and the gradient toward harder cells is about zero (advanced: 3.979 vs 3.972, noise) - the reward cannot tell "comfortably easy" from "optimally challenging" there. Conversely for weak profiles the hard cell gives -3.98: the P = 5 quit penalty plus low scores dominate.
5. Sign-rule check (spec Fig. 4): too easy should give r near 0; implemented easy-cell reward is about +4. Quantify with the E1-E8 and §8.4 numbers.
6. Scale: with all weights 1, the four components contribute equally, the quit penalty equals 1.25 of the cap per step, and one quit erases about 1.25 easy steps of reward; with gamma < 1 a late quit costs gamma^k * P. Derive the break-even quit probability (reward per step vs P) as a function of gamma and session length and show it with a table. All values [SIM].
7. Reward-hacking candidates to analyse (tag [HYP] unless measured): (a) enlarge tolerance (free accuracy); (b) minimise repetitions (completion and quit-risk); (c) move slowly or quickly to sit inside the time plateau (tau <= tau_ok gives full score; slow movement is not penalised until tau_max, and the time threshold is a simulator-scale choice); (d) missing = 0 means a first-set quit is not distinguishable by the reward from a very poor set except for -P; (e) a SAFETY_STOP carries no penalty, so a truncated episode is cost-free to the agent; (f) challenge-ON band: shrinking the zone or accuracy-tuning to land inside [band_low, band_high] without raising load (RESEARCH_NOTES §8.5).
8. Misspecification catalogue: the reward measures success, the clinical goal is therapeutic load plus safe progression plus adherence; success rate is a proxy, difficulty index D (equal-weight, D-042) is a proxy; none is clinically validated.

#### B. Candidate formulations (the four below are the required minimum of three plus one conditional). Notation: s = state before the action, s' = state after the executed action, a = executed action, o' = observation of the next set, r_base = the unchanged default total, D(s) in [0, 1] = equal-weight difficulty index of D-042 (D = mean of the three level fractions; the Developer checks `backend/training/evaluation.py` for the exact definition), A' = o'.target_accuracy, all weights [SIM], "TBD - requires validation".
Common rule for all candidates: r = r_cand(...) only changes the SCALAR; the default `reward_for_step` stays untouched and each candidate re-uses its breakdown (r_perf = w_a s_acc + w_q s_q + w_t s_time + w_c s_comp, b, P exactly as in the code). Quit penalty and bonus semantics stay as D-034 unless stated. Candidates read only agent-visible state (s, s'), the executed action and the observation(s); never hidden simulator state.

**C1 - Difficulty-weighted success (challenge-aware, level-based; Tsiakas-style).** r = M(s') * r_perf + b*1[SESSION_COMPLETED] - P*1[PATIENT_QUIT], with M(s') = 1 + kappa * D(s'), kappa >= 0 (kappa = 0 reproduces the default exactly: required regression test). Parameters: kappa [SIM] 1.0, TBD - requires validation; the choice of D (equal weights) [CLIN]. Information: s' (difficulty after the action) + o'. Markov: yes for Model A (reward is a function of s' and the next observation; no extra memory). Literature link: Tsiakas §4.4 p.4 uses a reward that grows with the exercise level (`MDP_DESIGN.md` l.269) [LIT]; the exact form here is ours [HYP]. Easy-bias effect: E[r|d] = (1 + kappa D(d)) * perf(d) - P h(d); an interior or hard optimum appears only if perf falls slower than M rises, so the outcome depends on the simulator's performance curve and on kappa: report the break-even kappa per profile as a [SIM] finding. Weaknesses: scalar multiplication also amplifies noise and quality/time terms at hard levels; the agent may chase hard cells for weak profiles unless P grows with M (variant C1b: P' = M(s') P, optional, [HYP]). Circularity: kappa tuned until the agent climbs is circular; kappa must be fixed before runs (protocol §10). Does not distinguish "hard because the patient can" from "hard regardless".

**C2 - Gated performance-improvement reward (history).** Composite performance S(o) = (w_a s_acc + w_q s_q + w_c s_comp) / (w_a + w_q + w_c) in [0, 1] (time left out: simulator-scale dependent). r = r_base + lambda_I * clip(S(o') - S_ref, -c, +c) * 1[D(s') >= D(s)], where S_ref = S(o_prev) (previous set) or the exponentially weighted baseline B_t = (1 - beta) B_{t-1} + beta S(o_t), beta in (0, 1]. Parameters (all [SIM], TBD - requires validation): lambda_I 1.0, c 0.5, beta 0.5, reference mode {previous, EWMA}. Gate: no improvement credit for getting better by getting easier; a drop is penalised only if difficulty did not fall (the document also shows the ungated variant and why it rewards oscillation: hard-to-easy swings pay twice). Information: previous observation or B_t = HISTORY. Markov: NO for Model A (reward law depends on S_ref, which is not in s); this is the central test of §7. Options for the document: (i) keep Model A and treat the reward as history-dependent (documented as a violation, results descriptive only); (ii) add a discretised S_ref bin (K bins) to the state: |S| = 60 K (not Model A: a new representation, needs approval, D-033 says B/C are not adopted without it). Weaknesses: noisy differences (variance of a difference of two noisy scores is about twice that of one), regression to the mean makes a bad set followed by a normal one look like improvement, patient learning (the simulator has `gradually_improving`) confounds agent credit with the patient's own trend [HYP]; plateau penalised. Circularity: the simulator's improvement model decides what pays.

**C3 - Safe-progression reward (balanced success and difficulty change).** Let dD = D(s') - D(s) (positive = harder; it is zero for KEEP, nonzero for one dimension per action), and "acceptable" = o'.completed and A' >= theta_A and no early termination. r = r_base + lambda_up * dD * 1[acceptable] - lambda_fail * max(0, dD) * 1[not acceptable]; a decrease (dD < 0) earns nothing and costs nothing. Parameters: lambda_up 1.0, lambda_fail 2.0 (asymmetric: failing after a progression costs more than succeeding gains), theta_A (acceptability threshold) placeholder 0.6 taken from the existing [SIM] challenge-band low edge; all [SIM], TBD - requires validation; theta_A is a clinical threshold: [CLIN]. Information: (s, s') + o' only. Markov: yes for Model A (function of s, a, s' and the next observation). Literature link: none direct; it is an engineering reading of the safety principle that progression should follow tolerated performance (physiotherapist interview, `references/extracted/physiotherapist_interview.txt`: the developer must find and cite the exact lines or drop the claim; if no support is found it is [HYP]). Weaknesses: acts like a hand-written rule inside the reward (hides the policy in the reward); ratcheting (up when robust patient, then KEEP forever is reward-neutral, so exploration is not pushed back down); dD has no rest-cost, so oscillation up/down earns +lambda_up each upward step if acceptable (net oscillation gain is positive: a hacking path to analyse, mitigation: pay only on net new maximum of D, which needs history, or subtract lambda_up*dD when a decrease follows, which needs history). Circularity: theta_A and lambda choose the progression the agent "discovers".

**C4 - Potential-based shaping (control, not a fix).** F(s, s') = gamma * Phi(s') - Phi(s), added to the default reward: r = r_base + F, with Phi(s) = lambda_Phi * D(s) (progress potential), Phi(terminal) = 0. Parameters: lambda_Phi 1.0 [SIM], gamma = the learner's gamma exactly (read from the training config, never a separate value). Information: s, s' only. Markov: yes (state-only potential). Assumptions of the policy-invariance result (Ng et al. 1999, general background, NOT cited from the repository) that the document must list and check against this project: (1) F is of the form gamma Phi(s') - Phi(s) with the same gamma as the learner; (2) Phi depends on the state only; (3) the underlying MDP is stationary and Markov, which Model A is not strictly (hidden fatigue, patient adaptation, `MDP_DESIGN.md` §7) so invariance holds only for the idealised MDP; (4) episodic handling of terminal states: Phi = 0 at terminal states or a consistent treatment; truncation by the fixed `n_sets` horizon and by safety stops is not a true terminal state, so invariance is approximate; (5) the executed action (after masking/safety) defines the transition (D-037), so invariance is stated for that MDP; (6) it concerns optimal policies, not learning speed or finite-sample behaviour, where shaping DOES change the outcome. Key conclusion [HYP, follows from the theorem under the assumptions]: shaping cannot remove the easy-bias because the bias is in r_base and the optimal policy of r_base + F equals that of r_base; C4 is a validation control (converged greedy policies must agree up to noise and ties) and a possible exploration aid, never an objective change. Weakness: if gamma differs from the learner's, or the potential depends on the action or time, it silently changes the objective.

| Cand. | Equation family | History needed | Markov under Model A (60 states, 7 actions) | Main weakness | Changes the optimal policy |
|-------|-----------------|----------------|----------------------------------------------|---------------|----------------------------|
| C1 | M(s') * r_perf | no | yes | kappa tuning circular | yes (kappa > 0) |
| C2 | r_base + gated clipped improvement | previous obs or EWMA | no (needs state augmentation to be Markov) | noise, regression to mean, oscillation | yes |
| C3 | r_base + progression credit/penalty | no | yes | embeds a rule and a clinical threshold | yes |
| C4 | r_base + gamma Phi(s') - Phi(s) | no | yes | cannot fix bias (control only) | no (ideal case) |

Recommended DEV-009 scope: all four as separate, selectable strategies (C1, C2, C3 strategies; C4 as a control), each exposing a breakdown that contains the default components plus the added term. C1b and the C3 net-maximum variants are optional extras the Developer may list as Deferred.

#### C. Content required for the sections on Markov property, improvement, protocol
- Markov analysis (document §7): Model A state = difficulty only. Any reward whose expected value given (s, a, s') depends on a variable outside s (previous set, baseline, fatigue, session position) makes the process non-Markov in that representation. The default reward already reads performance that depends on hidden patient state, so Model A is only approximately Markov (spec §4.8 II; F-4 in `RESEARCH_NOTES.md`); the document compares the size of that existing violation with the added one. Remedies: state augmentation (|S| grows multiplicatively: 60 x K), a sufficient-statistic summary (EWMA bin), or accept and report as descriptive. Q-learning convergence guarantees are for MDPs; with history rewards the tabular update may converge to a quantity that depends on the visitation distribution [HYP]. Model B/C are not adopted without approval (D-033).
- Immediate vs long-term (document §5): the reward is per set; the long-term objective (therapeutic benefit, adherence over sessions) is not observable in a short episode. Discount gamma and the `n_sets` horizon define the "long term" here (value from the training config). Distinguish "performance now" (what r_base measures) from "capacity gain over sessions" (needs a persistent latent in the simulator, `gradually_improving` is the only profile with it) [HYP]. Reward-independent evaluation measures stay as in D-042 so that no candidate is judged by its own reward.
- Scaling and normalisation (document §4): report per-term range, variance and effective share of the total at each difficulty cell; recommend that candidate terms be bounded and expressed as fractions of `max_total` so that coefficients are comparable; no clipping of invalid data (D-034 rule kept).
- Experimental protocol (document §10; for DEV-009 and later): pre-register, before any run, the candidate parameters (the [SIM] values above) and the verdict rules. Factors: reward in {default, C1, C2, C3, C4}, profile (the six simulator profiles), method (q_learning, dyna_q_n0, dyna_q_n5, dyna_q_n100; fixed_easiest, fixed_hardest, fixed_start, rule_based as references), >= the replicate count of DEV-008 (the developer reads `EXPERIMENTS.md`), seeds from `SeedSequence` as in DEV-008. Primary measures are REWARD-INDEPENDENT (D-042: completion, quit, accuracy, quality, difficulty index D, adjustments); the training reward is secondary. Predicted outcomes written in advance, with falsifiers: P-C1 (D of learned policies rises with kappa and is monotone in kappa on `advanced`); P-C2 (no robust change, high variance); P-C3 (rises toward the acceptable boundary, quit rate not above default); P-C4 (greedy policies equal the default's up to tie-breaking, learning curves may differ). A negative result is reported as such. Sensitivity: kappa, lambda_I, theta_A swept AFTER the first pre-registered run and flagged as post-hoc. Circularity guard: no simulator constant is changed in response to a reward result; profile definitions are frozen; the evaluation never uses the training reward as primary evidence; any sweep that picks a parameter on the same seeds as the report is labelled exploratory.
- Circularity risks (document §9): simulator monotonicity (P-1, P-2) builds the easy-bias in; the time thresholds (4 s, 12 s) come from the simulator's time scale; the band and theta_A come from the same [SIM] placeholders; D (difficulty index) is an equal-weight convention; choosing kappa to make the agent climb is fitting the reward to the desired answer; candidate wins on the simulator say nothing about patients.

## 5. Risks and dependencies
| # | Risk | Mitigation |
|---|------|------------|
| K1 | Invented citation (Ng et al., flow theory, rehabilitation papers) | Only Tsiakas 2015 and the specification are cited with sections; everything else is "general background, not cited from the repository" with no year/page/theorem number beyond "Ng et al. 1999, potential-based shaping"; reviewer greps every citation |
| K2 | Clinical claims creeping in (thresholds, "safe" progression rates, success band as therapeutic target) | All values [SIM] / TBD - requires validation; class [CLIN]; reviewer greps for numbers presented without a tag |
| K3 | Equation transcribed wrongly from code | Each equation with file:line; reviewer checks against code; worked examples E1-E8 recomputed |
| K4 | Circular evidence (simulator built so easy wins, then used to show easy wins) | State explicitly in §3 and §9 of the document; separate [SIM] from [LIT]; no simulator or seed change |
| K5 | Candidates not implementable (need information the runner does not pass) | §4B lists the information per candidate; call-site facts in §3 (runner l.294-334); DEV-009 needs a reward context (s, s', executed action, previous observation) |
| K6 | Evidence run changes the working tree (SVGs, results) | Scratch or git-ignored output only; check `git status --porcelain` |
| K7 | Parallel QA-002 edits `q_learning.py`, `episode.py`, `baselines.py`, `run_experiments.py`, tests | RES-003 touches none; the optional script imports only public APIs; if the suite count changes because of QA-002, that is not a RES-003 failure |
| K8 | Stalled long writes | Section-by-section writing |
| K9 | CURRENT_STATE coupled test fails because a path is not named | Run `git status --porcelain` as the last step before the final suite |

Dependencies: none external. Consumer: DEV-009 (candidate equations). No new runtime dependency.

## 6. Decisions required (human approval)
Human (Proposed items, nothing is approved by this task):
- HD-1. Whether the candidates C1-C4 are accepted as the experimental set for DEV-009 (the Orchestrator may proceed with them as experimental, non-default strategies under the brief; the human confirms they are not adopted).
- HD-2. C2 and Markov: accept a history-dependent reward as a documented, descriptive-only experiment on Model A, or require a new state representation (60 x K states), which is an architecture change (D-033) and an approval gate.
- HD-3. [CLIN] Clinical meaning of "acceptable performance" (theta_A), the difficulty index D (equal weights vs clinician weights), and any target success band: advisor/physiotherapist, see RQ list. Placeholders stay [SIM].
- HD-4. Whether a difficulty-aware reward (C1/C3) is acceptable in principle given the specification's "optimal challenge" wording (spec l.117) and the sign rule (Fig. 4).
Routine (the Orchestrator decides and records): analysis script yes/no; next free DECISIONS IDs from D-047; where RQ questions are merged into `ADVISOR_QUESTIONS.md`; whether C1b / C3 variants are listed as Deferred.

## 7. Acceptance criteria
- AC-1. `docs/REWARD_RESEARCH.md` exists with the twelve sections of §4, English only, header stating SIMULATION-ONLY / not clinical.
- AC-2. Every term of the current reward (accuracy, quality, completion, time, session bonus, quit penalty, safety stop, optional challenge, missing-as-zero) has its equation, range and `set_reward.py:line` reference, and each equation matches the code.
- AC-3. The easy-bias explanation contains the one-step derivation, the stated simulator assumptions (P-1, P-2), the saturation and sign-rule points, the scale/break-even table, and [SIM] evidence from commands actually run (command line, seed, output excerpt recorded in IMPLEMENTATION.md).
- AC-4. Reward hacking, misspecification, scaling, challenge vs success, improvement, safe progression, potential-based shaping with its assumptions, immediate vs long-term, and Markov implications are each treated in a distinct subsection.
- AC-5. At least three candidates (C1-C4) with exact equations, parameter lists ([SIM] / "TBD - requires validation"), required information/history, Model A Markov verdict with justification, assumptions, weaknesses, circularity risks; equations precise enough for DEV-009 (kappa = 0 reproduces the default is stated for C1).
- AC-6. Four evidence classes are visibly tagged ([LIT], [SIM], [HYP], [CLIN]) and no claim is untagged; every [LIT] points to Tsiakas (section/page) or the specification (section), or is labelled "general background, not cited from the repository".
- AC-7. Experimental protocol with pre-registered predictions and falsifiers, reward-independent primary measures, circularity guards.
- AC-8. Questions RQ-1.. for the advisor and the physiotherapist (at least 8, each linked to a [CLIN] item).
- AC-9. No change to `backend/**`, tests of existing code, `references/**`, recorded results, `.codex/`, `AGENTS.md`; the default reward and `RewardConfig` are unchanged (`git diff --stat` shows docs/learning/workflow files, plus the optional script and its test).
- AC-10. `docs/DECISIONS.md` gains Proposed rows only (next free ID from D-047), no existing row changed.
- AC-11. `learning/CURRENT_STATE.md` names every basename of `git status --porcelain`; `DEVELOPMENT_JOURNAL.md` has a short entry without invented dates; IMPLEMENTATION.md lists commands and outputs.
- AC-12. Full suite green (`.venv/Scripts/python.exe -m pytest`), warnings as errors, pyright unaffected (if the script is added it is typed).

## 8. Test strategy
- Documentation task: the main verification is review-by-reconstruction. Reviewer re-derives the term equations from the code and recomputes E1-E8 by hand or with a throwaway script in `tests/review/` or scratch; re-runs `python -m experiments.reward_curves --seed 2026` and compares quoted numbers (descriptive numbers must match to the printed precision).
- If `experiments/reward_term_analysis.py` is added: `tests/test_reward_term_analysis.py` with a fixed seed, a tiny sample, determinism (two runs identical), output contains the expected headers, no file written, no import of forbidden libraries.
- Existing coupled tests (CURRENT_STATE basename test, doc-consistency tests, if any) must pass: the developer greps `tests/` for tests that read `docs/` or `learning/` (e.g. markers, test counts) before editing those files.
- No mutation of existing tests.

## 9. Deferred (out of scope)
- Implementing any candidate (DEV-009), configs, runner integration.
- Changing the default reward or `RewardConfig`; re-tuning the [SIM] values.
- State augmentation (60 x K) or Model B/C; fatigue or pain signals.
- C1b (scaled quit penalty), net-maximum variant of C3, learned reward, inverse RL, multi-objective/constrained RL (named in the document as possible future work, [HYP]).
- Clinical validation, real data.
- Merging RQ questions into `ADVISOR_QUESTIONS.md` (Orchestrator).

## 10. Developer handoff prompt
```
Task RES-003 (Milestone 3, Phase 2: reward function research), role: developer. Docs-only task.
Read first: workflow/tasks/RES-003/TASK.md and PLAN.md (this plan, sections 3, 4, 7 are binding),
the PHASE 2 text in workflow/tasks/QA-002/TASK.md (l.247-313), CLAUDE.md,
backend/reward/set_reward.py, backend/training/runner.py l.280-335, docs/MDP_DESIGN.md §9-10,
docs/RESEARCH_NOTES.md §8, docs/EXPERIMENTS.md §8.2, docs/DECISIONS.md (D-034, D-037, D-042),
references/extracted/tsiakas_2015.txt and project_specification.txt.
Produce: docs/REWARD_RESEARCH.md (sections and evidence tags exactly as in PLAN.md §4), Proposed
rows in docs/DECISIONS.md (next free ID from D-047; append only), a short entry in
learning/DEVELOPMENT_JOURNAL.md, learning/CURRENT_STATE.md update, workflow/tasks/RES-003/IMPLEMENTATION.md
(Cycle 1: commands run with outputs, line-number check list, decisions). Optional:
experiments/reward_term_analysis.py + tests/test_reward_term_analysis.py only if the existing
reward_curves output cannot show the needed evidence.
Working method (mandatory): write the document section by section; each Write/Edit at most about 4-6 KB;
save after every section; never compose the whole document at once.
Rules: do not change backend/**, the default reward, RewardConfig, existing tests, references/**,
recorded results, .codex/, AGENTS.md. Do not touch q_learning.py, episode.py, baselines.py,
run_experiments.py or their tests (QA-002 owns them). No commit or push. No new dependency.
Citations: only Tsiakas et al. 2015 (cite section and PDF page) and the specification (section).
Ng et al. 1999, flow theory, etc. are "general background, not cited from the repository": no year/page/theorem
beyond what PLAN.md gives; never invent a reference. All numeric values are [SIM] or "TBD - requires validation";
no clinical thresholds, no clinical advice. Existing code is the truth: if a line number or formula in the plan
differs from the code, use the code and note the difference in IMPLEMENTATION.md.
Every claim carries one tag: [LIT], [SIM], [HYP], [CLIN]. The simulator evidence must come from commands you ran
(.venv/Scripts/python.exe -m experiments.reward_curves --seed 2026 etc.); write outputs only to stdout or the scratch
directory; check git status --porcelain for stray files.
Candidates C1-C4 must be written with the exact equations of PLAN.md §4B (you may improve wording, not meaning;
report any equation you change and why), including parameters, history needs, Model A Markov verdict, assumptions,
weaknesses, circularity risk, and a DEV-009 implementation note (inputs the strategy needs from the runner).
Finish: run git status --porcelain LAST, make learning/CURRENT_STATE.md name the basename of every listed path,
then run the full suite (.venv/Scripts/python.exe -m pytest) and report the result.
Report: files changed, commands run, test result, git status, open questions, equations you changed.
```

## 11. Reviewer handoff prompt
```
Task RES-003, role: reviewer. Independent verification of a docs-only deliverable; write only
workflow/tasks/RES-003/REVIEW.md (and tests/review/** if you need a throwaway check).
Inputs: PLAN.md (AC-1..AC-12), IMPLEMENTATION.md, docs/REWARD_RESEARCH.md, docs/DECISIONS.md diff,
backend/reward/set_reward.py, runner.py.
Verify, with evidence in REVIEW.md:
1. Every equation and file:line in §2 of REWARD_RESEARCH.md against the code; recompute E1-E8 (RESEARCH_NOTES §8.2).
2. Re-run the evidence commands (reward_curves --seed 2026, and the optional script) and compare each quoted number.
3. The easy-bias derivation: assumptions explicit, one-step claim correct, multi-step claim tagged [HYP];
   check the candidate algebra (C1 kappa = 0 equals default; C3 sign and gating; C4 uses the learner's gamma, terminal
   potential 0; the claim that shaping cannot remove easy-bias is stated with its assumptions).
4. Markov verdicts per candidate are justified; the assumptions list for potential-based shaping is complete.
5. Citations: grep every named source; each [LIT] resolves to Tsiakas (section/page) or the specification, or is labelled
   "general background, not cited from the repository"; flag any invented year, page, theorem, author claim.
6. Evidence classes visibly separated; no untagged claim; no clinical threshold or advice presented as fact; all values [SIM]/TBD.
7. git diff --stat: no change to backend/**, references/**, existing tests, recorded results, .codex/, AGENTS.md, QA-002 files;
   DECISIONS.md changed only by appended Proposed rows; learning/CURRENT_STATE.md names every git status --porcelain basename.
8. Full suite green (.venv/Scripts/python.exe -m pytest); pyright clean for the optional script.
Verdict: APPROVED / CHANGES_REQUIRED / BLOCKED, with numbered findings (severity, file, evidence, required change).
Do not fix the deliverable yourself.
```
