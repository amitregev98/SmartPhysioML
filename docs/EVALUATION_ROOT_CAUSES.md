# Root causes of the web-agent evaluation results (ALG-003E Part 1)

> **SIMULATION-ONLY `[SIM]`.** Every number here comes from synthetic patients. Nothing is a clinical
> result, and no result changes a default, the reward, the guards, a profile or the deployed prior.
> The original metric (spec §4.9 IV as interpreted in `scripts/evaluate_web_agent.py`) is always reported
> first. Columns marked SENSITIVITY are not the spec metric (D-091, Proposed). R\* is a reference policy
> built to probe the metric's ceiling. It is not deployable. E4 patients are counterfactual patients, not
> simulator profiles.

Task: `workflow/tasks/ALG-003E/`. Code: `experiments/root_causes.py` (D-090, Proposed). Profile side:
`docs/PROFILE_AUDIT.md`. Raw outputs (git-ignored): `results/alg003e/root_causes/`.

## 1. The questions

`docs/WEB_AGENT_EVALUATION.md` reports four results for the published protocol (seed 77, 15 patients ×
20 sessions per profile):

- the guarded Dyna-Q ensemble (the deployed prior) is "appropriate" at about 68 % over all profiles;
- it is about 1 % on advanced;
- its completion is about 100 %;
- the rule baseline is about 86 %.

This document explains each number. It splits the explanation by cause, and for every cause it gives a
measured contribution or a proof.

## 2. The metric (as implemented)

At each logged decision t (after set t, t = 1..4), A_t is the target accuracy of set t and
dir(a) ∈ {−1, 0, +1} is the direction of the action that was actually executed (after the gate).

| Quantity | Definition (per profile, a ratio of sums over all decisions) | Code |
|---|---|---|
| needed | A_t is None or A_t < 0.6 (easier needed), or A_t ≥ 0.9 (harder needed) | `evaluate_web_agent.py` l.126-133 |
| appropriate | #(easier needed and dir < 0) + #(harder needed and dir > 0), divided by needed | l.128, l.132, l.137 |
| wrong_direction | #(easier needed and dir > 0) + #(harder needed and dir < 0), divided by needed | l.129, l.133, l.138 |
| completion | sessions not quit at set 1 and ending SESSION_COMPLETED, divided by 300 | l.121; `pretrain_web_agent._completed` |
| difficulty D | mean `difficulty_index(next_state)` over all steps | l.122, l.136 |
| "all" | unweighted mean of the six per-profile ratios | l.182-193 |

The thresholds 0.6 and 0.9 are `simulation_example_performance_config().medium_from` and `.high_from`.
The `None` branch was never reached: 0 of all logged decisions had no accuracy (the
`accuracy_none` column of `runs.csv` is 0 in every row; the run's final status also reports
`accuracy_none_total` = 0, but `e0.json` does not contain that field).

### 2.1 Threshold coupling

| Use | "too easy" | "too hard" | Code |
|---|---|---|---|
| metric "needed" | A ≥ 0.9 | A < 0.6 | `evaluate_web_agent.py` l.126, l.130 |
| rule baseline (D-041) | A ≥ 0.9 → harder order | A < 0.6 → easier order | `baselines.py` |
| guards D-048 / D-055 | A ≥ 0.9 → easier removed | A < 0.6 → harder removed | `constraints.py` |
| Model B level | HIGH ⇔ A ≥ 0.9 | LOW ⇔ A < 0.6 | `performance.py` |

The same two numbers and the same operators define all four. The metric therefore measures agreement
with the rule's direction on the decisions where the rule changes the difficulty.

## 3. Propositions (proofs and checks)

A needed decision is **infeasible** if no *valid* action exists in the needed direction. On the D-027
grid this happens only for "harder needed" at (4, 0, 3) and for "easier needed" at (0, 2, 0). Tests
derive these corners from `valid_actions`; they are not hard-coded.

**M1 (rule identity).** For the rule under the plain or the guarded gate,
appropriate·needed = needed − infeasible and wrong = 0, exactly.
*Proof.* At a needed decision the rule proposes the first mask-permitted action in its order for the
needed direction. Under the plain gate the mask is the set of valid actions. Under the guarded gate,
D-048 removes harder actions only when A < 0.6, which is exactly when easier is needed. D-055 removes
easier actions only when A ≥ 0.9, which is exactly when harder is needed. So no guard ever removes an
action in the needed direction, and the permitted set in that direction equals the valid set. If that
set is non-empty, the rule executes an action in the needed direction (appropriate). Otherwise it keeps
(neither appropriate nor wrong). It never moves in the opposite direction. ∎
*Check:* exact integer identity in all 60 rule cells (2 gates × 6 profiles × 5 evaluation seeds)
(`e1_identities.csv`, HE-1 holds). Corollary: on its own trajectories no policy can beat the rule. A
policy can score higher only by visiting fewer infeasible decisions.

**M2 (structural zero).** Under the guarded gate, every policy has wrong_direction = 0.
*Proof.* A wrong move is a harder move when A < 0.6 (removed by D-048) or an easier move when A ≥ 0.9
(removed by D-055). Accuracy is never None at a decision (count 0). ∎ *Check:* guarded wrong = 0 for
every guarded policy and seed, including a seeded random-proposal policy (test). Unguarded, the prior has
wrong > 0 for every profile (HE-2 holds). **The 0.00 wrong-direction column is not learned.**

**M3 (fixed).** `fixed_start` always keeps, so appropriate = wrong = 0 whenever needed > 0. ∎ Checked.

**M4 (Model A excluded).** The published Model A numbers predate the AUD-002 B-01 fix and cannot be
reproduced with the current code. They are excluded from every check here.

**M5 (room bound).** Let room(d) be the L1 distance from d to the hardest corner (4, 0, 3), and
room(2, 1, 1) = 5. Each executed harder move uses one unit of room, and each executed easier move
returns at most one. In a course, #harder ≤ room_start + #easier, so

  appropriate_course ≤ (room_start + E + appropriate_easier) / needed_course,

where E is the number of executed easier moves. ∎
*Check:* the bound holds in all 2250 courses (5 policies × 5 seeds × 6 profiles × 15 courses;
`e1_m5_courses.csv`).

For the **five evaluated policies**, the bound on advanced stays below 0.9 in every course. Its maximum
is 0.241 for the rule, 0.340 for the prior and 0.625 for R\* (HE-3 holds). The bound depends on E, the
policy's own easier moves, so it caps only policies that make few easier moves. **It does not cap a
policy that regains room by easier moves at MEDIUM sets.** The reviewer's exploratory long-run
approximation (`tests/review/alg003e_metric_ceiling.py`) finds a guarded policy near 0.904 on advanced.

## 4. E0 reproduction gate: passed

- **E0a.** Committed prior (guarded), rule and fixed_start, seed 77: all 84 published cells match to 2
  decimals (`e0a_reproduction.csv`): ensemble all 0.676 → 0.68, advanced 0.011 → 0.01; rule all 0.857 →
  0.86, advanced 0.140 → 0.14; fixed completion 0.781 → 0.78.
- **E0b.** The mean of the five retrained deployed-seed tables (30,000 sessions) against the committed
  prior: max |ΔQ| = 4.996e-7 ≤ 5e-7, and the greedy guarded action is identical in all 180 states.
- The prior's SHA-256 was the same before and after the run
  (`521d8da0…8518`).

The published numbers and the prior are therefore reproducible from the code.

## 5. Results (original metric first; 5 evaluation seeds unless stated; 95 % CI)

**E1: fixed policies.** Cluster bootstrap over courses, 10,000 resamples.

| Policy | all appropriate | advanced appropriate | all wrong | all completion | all D | advanced infeasible share | SENSITIVITY S1 all | SENSITIVITY S2 all |
|---|---|---|---|---|---|---|---|---|
| prior, guarded (deployed) | 0.688 [0.679, 0.696] | 0.018 [0.011, 0.025] | 0 | 0.997 | 0.438 | 0.000 | 0.688 | 0.614 |
| prior, unguarded | 0.738 [0.734, 0.742] | 0.148 [0.137, 0.158] | 0.108 | 0.999 | 0.485 | 0.000 | 0.738 | 0.744 |
| rule (plain = guarded) | 0.855 [0.853, 0.856] | 0.128 [0.119, 0.138] | 0 | 0.910 | 0.369 | 0.872 | 1.000 | 0.875 |
| fixed_start | 0 | 0 | 0 | 0.780 | 0.444 | 0.000 | 0 | 0 |
| R\* (constructed, non-deployable) | 0.906 [0.904, 0.909] | 0.440 [0.425, 0.455] | 0 | 0.921 | 0.336 | 0.560 | 1.000 | 0.911 |

Advanced under the prior (HE-4 holds): of 5661 needed decisions, 99.66 % are harder-needed, all at angle
level ≤ 2, and 98.23 % are executed as KEEP. SENSITIVITY S3 (t = 1..3 vs t = 4) changes no conclusion
(prior all: 0.684 / 0.699).

**E2: guards at evaluation, committed prior.**

| Gate | all appropriate | advanced appropriate | all wrong | share of advanced decisions where the guard changed the greedy action |
|---|---|---|---|---|
| none | 0.738 | 0.148 | 0.108 | — |
| D-048 only | 0.741 | 0.148 | 0.075 | 0.000 |
| D-055 only | 0.701 | 0.018 | 0.072 | 0.885 |
| both (deployed) | 0.688 | 0.018 | 0 | 0.885 |

Removing the guards raises appropriate (+0.050 [0.041, 0.059] all, +0.130 [0.116, 0.144] advanced).
They also bring wrong moves back, so HG-1 fails as stated. D-055 alone produces the whole advanced drop.
On advanced's guarded trajectory, the unguarded greedy action is an easier action in 88.5 % of decisions.
D-055 removes it, and the best permitted action left is KEEP.

**E3: one-step expected training reward at advanced's visited states (exact kernel; time term by Monte
Carlo, family 32).** The cross-check against the real simulator plus `reward_for_step` is within 4 SE in
3 of 3 cells (z = −0.58, 0.36, 0.87).
- HR-a holds. INCREASE_ANGLE has a negative gain over KEEP in all 27 cells, and the largest is −0.2455,
  about the 0.25 change cost. At the start state (2,1,1) HIGH, t = 1: INCREASE_ANGLE −0.253,
  INCREASE_REPS −0.252, DECREASE_ZONE **+0.154** for advanced alone.
- HR-c holds in all 12 cells. Weighted by the profiles' shares of real training updates, the gain of
  DECREASE_ZONE is negative, for example −0.016 to −0.129 at (2,1,1) HIGH. There, other profiles
  provide 66.0 % of the DECREASE_ZONE updates. At that state the prior has Q(KEEP) − Q(DECREASE_ZONE) =
  +0.41. This gap is a multi-step value: the one-step mixture gain at t = 1 (−0.016) explains only a small
  part of it, and E3 does not measure the continuation value.
- HR-b fails as stated. It holds at (1,1,1) and (2,1,1) but not at (0,1,2) (the prior already ranks
  DECREASE_ZONE above KEEP) or at (2,1,0) (advanced-only gain −0.005 to −0.010).
- HS-3 holds. At the states where advanced makes needed decisions, other profiles provide 64.3 % of the
  real updates. This figure is the mean of the per-state shares, weighted by advanced's needed decisions
  (the pre-registered rule). Pooled over those states, the share is 74.6 %.
- ALG-002 E-R12a (cited, not re-run): the advanced high-minus-low reward-optimal difficulty is
  +0.009 [−0.044, 0.048].

**E4: counterfactual advanced patients (single swaps to intermediate's value; the stop rule removed the
2^4 design).**

| Swap | prior advanced appropriate | rule advanced appropriate | rule advanced infeasible share |
|---|---|---|---|
| none | 0.018 | 0.128 | 0.872 |
| σ 3 → 5 | **0.792** [0.770, 0.815] | 0.896 | 0.104 |
| A0 160 → 110 | 0.022 | 1.000 (D 0.284) | 0.000 |
| φ 0.01 → 0.02 | 0.024 | 0.308 | 0.692 |
| T0 2.5 → 3.0 | 0.018 | 0.128 | 0.872 |

HS-1 holds: σ is the decisive simulator value. HS-2 fails: advanced's set-1 P(MEDIUM) is highest at zone
level 0, but it is not below intermediate's at every difficulty with zone level ≥ 1.

**E5: training arms.** Single agents, the mean over the deployed seeds. Evaluation is guarded at seed 77
unless stated. CIs are over training seeds.

| Arm, 30,000 sessions | all appropriate | advanced appropriate | all completion | all D |
|---|---|---|---|---|
| B0 (deployed configuration), n = 5 | 0.518 [0.290, 0.730] | 0.105 [0.017, 0.245] | 0.947 | 0.516 |
| Q0 (planning 0), n = 5 | 0.213 [0.057, 0.436] | 0.084 [0.009, 0.211] | 0.997 | 0.400 |
| G-train (guards in training), n = 3 (below the 5-seed rule) | 0.271 [0.181, 0.324] | 0.255 [0.125, 0.446] | 0.910 | 0.522 |

Paired contrasts:
- Q0 − B0: all −0.305 [−0.634, 0.023], inconclusive (HQ-1); completion +0.050 [0.019, 0.083].
- G-train − B0 rests on **3 seeds, below the 5-seed rule**:
  - all-profile appropriate −0.138 [−0.421, 0.194], inconclusive (HG-2);
  - advanced appropriate +0.123 (paired differences 0.066, 0.111, 0.193). The interval [0.066, 0.193] is
    just the range of these 3 values, not a 95 % interval, so the result is indicative only;
  - completion −0.045 [−0.083, −0.002].
- HB-1 as registered (30,000 vs 7,500 sessions) **cannot be tested**: stop step 2 dropped the 7,500
  checkpoint. A substitute contrast, B0 advanced 30,000 − 15,000, gives +0.051 [−0.079, 0.223]
  (inconclusive).

**E6: ensemble averaging (deployed ensemble vs its 5 members; descriptive, one ensemble).**

| Quantity | ensemble | mean of members | difference |
|---|---|---|---|
| all appropriate | 0.676 | 0.518 | +0.158 |
| advanced appropriate | 0.011 | 0.105 | −0.094 |
| advanced D | 0.441 | 0.602 | −0.161 |
| all completion | 0.998 | 0.947 | +0.051 |

The ensemble's greedy guarded action differs from the majority vote of its members in 38.3 % of states.
On the Dyna-Q tables, 78 (s, a) pairs are updated in some members but not all, and 28 of them are a
member's greedy action but not the ensemble's. ALG-002 E-R12c (cited) found 152 of 978 such pairs for
pure Q-Learning tables. HN-1 and HN-2 hold on this single ensemble. The new-seed ensembles were dropped
by the stop rule.

**E7: untrained permitted pairs.** For B0 single seeds there are 25-35 untrained permitted pairs, and
2-4 states with no trained permitted action. The summed ensemble has 4 such pairs and 1 such state
(state 27). For G-train it is 27-31 pairs, and the summed ensemble has 3 pairs and 0 states.
G-train's guarded and unguarded evaluations were identical in every cell.

**E8: state representation (cited from `results/alg001/state_representation/differences.csv`, B_max
26,400, not re-run).** The original metric (M3i) for every arm vs B0, guarded, all profiles:
- Bt +0.172 [0.067, 0.242], positive;
- BF +0.114 [−0.107, 0.312], inconclusive;
- BH +0.181 [−0.007, 0.368], inconclusive;
- BO (oracle, not deployable) −0.007 [−0.177, 0.152], inconclusive.

On advanced every guarded M3i contrast is inconclusive. Only the feasible-only variant M3ii for Bt is
positive.

## 6. Attribution table

Δ is the change in the original metric when only this factor is switched. "All" is the all-profile
appropriate, "adv" is advanced appropriate.

| Cause | Experiment | Contrast | Δ all [CI] | Δ adv [CI] | Δ rule | Δ completion | Classification | Label |
|---|---|---|---|---|---|---|---|---|
| Metric definition | E1, M1/M2/M5 | identities; rule ceiling | — | M5 bound < 0.9 in every advanced course of the 5 evaluated policies (not a cap for all policies) | rule = 1 − infeasible/needed; advanced infeasible 0.872 | — | **structural** | MODELLING LIMITATION |
| Safety constraints (evaluation) | E2 | no guards − both | +0.050 [0.041, 0.059] | +0.130 [0.116, 0.144] | 0 (M1) | +0.002 | **contributes** (appropriate); **structural** for wrong = 0 (M2) | RESEARCH ASSUMPTION |
| Simulator assumptions | E4 | σ 3 → 5 (counterfactual) | — | +0.774 [0.750, 0.798] | +0.768 | 0 | **contributes** (largest single factor for advanced) | RESEARCH ASSUMPTION |
| Ensemble averaging | E6 | ensemble − mean of members | +0.158 | −0.094 | — | +0.051 | descriptive (one ensemble, no CI) | MODELLING LIMITATION |
| Reward design | E3 (+ E-R12a cited) | one-step gains per action | — | mechanism: angle/reps −0.25, zone +0.15 alone, < 0 in the mixture | — | — | mechanism evidence, no ablation (Phase 4) | MODELLING LIMITATION |
| State representation (aliasing) | E3/E5 visits + E8 cited | HS-3; ALG-001 arms | Bt +0.172 [0.067, 0.242]; BO −0.007 [−0.177, 0.152] | all inconclusive | — | — | contributes through aliasing (HR-c, HS-3); representation arms mostly inconclusive | MODELLING LIMITATION |
| Dyna-Q planning | E5 | Q0 − B0 | −0.305 [−0.634, 0.023] | −0.021 [−0.058, 0.016] | — | +0.050 [0.019, 0.083] | **no measurable contribution** on appropriate (CI width 0.66); contributes to completion | — |
| Pre-training vs run-time | E5/E7 | G-train − B0 | −0.138 [−0.421, 0.194] | +0.123 [0.066, 0.193] | — | −0.045 [−0.083, −0.002] | advanced: contributes (3 seeds, indicative only; the interval is the range of 3 paired differences); all-profile: no measurable contribution (width 0.62) | PROPOSED IMPROVEMENT (not adopted; not recommended on this evidence): the advanced gain comes with −0.138 all-profile appropriate and −0.045 completion (point estimates) |
| Q-Learning updates | ALG-002 (cited) | update rule correctness | — | — | — | — | no IMPLEMENTATION BUG found by ALG-002 (under review); not assessed here | — |
| Training budget | E5 | registered HB-1 (30k vs 7.5k) not testable after stop step 2; substitute 30k − 15k | — | +0.051 [−0.079, 0.223] | — | — | no measurable contribution (substitute contrast) | — |

No IMPLEMENTATION BUG was found: E0 reproduces both the published numbers and the prior.

## 7. Answers

**Why 86 % for the rule.** By M1, the rule's appropriate equals 1 − infeasible/needed exactly. On five
profiles it has almost no infeasible decisions, so it scores ≈ 1.00. On advanced it climbs to the
hardest corner (D 0.98), where 86-87 % of its needed decisions are "harder needed" with no harder action
left. That gives 0.14 at seed 77, so the "all" score is (5 × 1 + 0.14)/6 = 0.857. Feasible-only (S1), the
rule scores exactly 1.000.

**Does the metric unfairly favour the rule?** Structurally, yes. The metric uses the rule's own
thresholds and operators, so on the rule's own trajectories no policy can beat it (M1). The guards make
wrong = 0 for every guarded policy (M2), so that column cannot separate policies. The bias is not uniform,
though. On advanced the same metric penalises the rule through the grid corner. The constructed R\*,
which also moves easier at MEDIUM sets, scores 0.906 overall and 0.44 on advanced, so the rule is not an
upper bound once trajectories differ. The metric measures agreement with a threshold rule. It does not
measure adaptation quality. This is a MODELLING LIMITATION and an advisor question (DR-1).

**Why 68 % for the prior.** It is the macro mean (0.71, 0.85, 0.01, 0.86, 0.80, 0.82)/6 = 0.676. The gap
to 1.0 is 0.324, and advanced alone accounts for (1 − 0.011)/6 = 0.165 of it. On the other five
profiles, the prior keeps instead of moving at 14-29 % of needed decisions. Two causes contribute:
- the guards turn the unguarded prior's choices into KEEP: +0.050 all-profile appropriate without the
  guards, at the price of wrong moves;
- the prior's general conservatism, which the ensemble mean reinforces.

The 0 % wrong is structural (M2).

**Why ≈ 1 % for advanced.** The evidence forms a chain:
1. The profile is HIGH at the start with P ≈ 0.995 (PROFILE_AUDIT C-adv-2), so 99.7 % of its needed
   decisions are "harder needed".
2. The training reward gives no one-step gain for a harder angle or more repetitions. Both cost the
   0.25 change cost and nothing else (HR-a). Only a tighter zone has a gain for advanced (+0.15).
3. The Model B state (2,1,1) HIGH is shared with the other profiles. At that state they provide 66.0 %
   of the DECREASE_ZONE updates. Over all states where advanced makes needed decisions, their share is
   64.3 % (decision-weighted mean of per-state shares) or 74.6 % (pooled). For the training mixture, the
   one-step gain of the zone move is negative (−0.016 to −0.129) (HR-c, HS-3; state aliasing). The
   prior's Q(KEEP) − Q(DECREASE_ZONE) = 0.41 is consistent with this. That gap, however, is mostly
   continuation value, which E3 does not measure, so the aliasing is a plausible contributor and not a
   demonstrated cause of the gap.
4. Where the unguarded prior would move easier (88.5 % of advanced decisions), D-055 removes that move,
   and KEEP remains.
5. The averaged ensemble scores lower on advanced than its members' mean: 0.011 vs 0.105. This is
   descriptive, from one ensemble only. The member values are 0.000, 0.014, 0.058, 0.070 and 0.381, so
   the mean is driven by one seed (2026).
6. For the **five evaluated policies**, the M5 bound stays below 0.9 in every advanced course (bound
   maxima: rule 0.241, prior 0.340, R\* 0.625). Their achieved advanced appropriate is lower still: rule
   0.128, R\* 0.440, prior 0.018. M5 does **not** cap a policy that regains room by easier moves at MEDIUM
   sets. The reviewer's exploratory long-run approximation of the guarded MDP
   (`tests/review/alg003e_metric_ceiling.py`) ignores fatigue, set index and course restarts. It finds a
   stationary guarded policy that reaches about 0.904 on advanced. So a ceiling near 0.9 is not
   excluded, and the ≈ 1 % is not explained by a metric ceiling.

The deciding simulator value is σ = 3. With σ = 5 (counterfactual), the same prior scores 0.79 on
advanced.

**Why ≈ 100 % completion.** The prior stays close to the start (D 0.438 vs 0.444) and moves limited and
fatigue_sensitive easier (limited D 0.386). Nobody quits. fixed_start, at the same start difficulty,
completes only 0.78, and the rule, which climbs, completes 0.91. The quit penalty (D-052) outweighs the
±1 challenge term (ALG-001A T3). Completion therefore trades off against challenge. It is not evidence of
adaptation.

## 8. Limitations

- Five training seeds give coarse CIs, and G-train has only 3 seeds (stop rule step 4). Fixed-policy CIs
  reflect patient sampling only.
- The E3 KEEP-history approximation applies to fatigue at t > 1. The cross-check passed on 3 cells.
- The pilot projected 2,682.7 s for the full pre-registered design. The stop rule then applied all four
  reductions in order: 2,012.6 → 1,948.2 → 1,906.2 → 1,646.7 s. The reductions were:
  - dropping the new B0 seeds;
  - dropping the 7,500 checkpoint, which makes the registered HB-1 untestable;
  - E4 with single swaps only;
  - G-train with 3 seeds.
- The main run lasted 75,735 s of wall time. The machine was apparently suspended for about 20.5 hours
  during two E5 runs. This is inferred from the timings of the concurrent runs and was not logged. The
  watchdog flagged those two runs, "E5|B0|14" and "E5|G-train|2026", at 74,275-74,286 s against a
  ceiling of 2,594 s. Every other run stayed within its ceiling. Excluding the suspension, compute time
  is estimated at **about 1,750-2,000 s**, since the sibling runs put the suspension at 73,740-73,990 s.
  It may therefore have exceeded the 1,800 s cap. The results are deterministic and were not affected:
  E0b, which uses B0|14's table, passed.
- `attribution.csv` from the 2026-12-22 run reads "pending" in the state-representation row's
  confidence-interval columns. This was a label-matching bug: the ALG-001 arm label is
  "BO (oracle: not deployable, upper bound)". It was fixed in the code in Cycle 2 without a re-run. The
  cited E8 values are in `e8_state_representation.csv` and in §5 and §6 above. E8 is not pending.
