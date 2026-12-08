# Questions for the Advisor and the Physiotherapist

Prioritised, highest first. IDs in brackets point to findings (F-n) in
`RESEARCH_NOTES.md` or open questions (Q-n) in `MDP_DESIGN.md`. Until answered,
the project uses labelled simulation-only assumptions. Nothing here is a clinical
value.

## Academic advisor (Dr. Anat Dahan)

| ID | Question | Reference |
|----|----------|-----------|
| A-1 | Decision step: per set (our working assumption), per attempt (Fig. 4 "next attempt") or per session? | F-5, Q-9 |
| A-2 | Episode = one session, Q-table kept per patient across sessions. Does difficulty carry over between sessions? | F-6, Q-5 |
| A-3 | Markov limitation of Model A: accept it as a documented approximation, or approve Model B, and with which proxy? | F-4, F-8, Q-3 |
| A-4 | May we describe T = P(s' given s, a) as a deterministic difficulty change plus a stochastic patient outcome and termination? | F-3 |
| A-5 | Is an independent safety layer (not in the spec) acceptable, and should learning use the proposed or the executed action? Is a safety stop terminal or truncated for learning (our proposal: truncated, so no bootstrapping is lost and no Quit Penalty applies)? | F-12, Q-6, Q-7, Q-16 |
| A-6 | Is EQ9 intentionally unweighted; may components be normalised or weighted in the later reward task? | F-10, Q-4 |
| A-7 | What is the source of alpha = 0.1 (not found in Tsiakas) and the epsilon schedule? | F-13, Q-15 |
| A-8 | How should success metric IV ("90% of cases where a change is required") be operationalised in simulation? | Spec §4.9 IV, Q-10 |
| A-9 | Which specification file is authoritative, and can the editorial issues be fixed (missing and uncited references, stale "Section 3.5", dangling sentence before Fig. 4)? | F-15, Q-14 |
| A-10 | May EQ8's target_angle be implemented as an elevation level with a documented clock mapping (D1 in `EXERCISE_GEOMETRY.md`), keeping three dimensions? | Q-11, Q-17 |
| A-11 | Would a direction plus radius state (B or C) be an acceptable deviation from EQ8, given 3 to 4 times more Q-table entries? | Q-19, D-033 |
| A-12 | What is the expected measured angle in test 1, "the user reaches toward the number 3"? | Spec §4.10, Q-17 |
| A-13 | Which reference may define "too easy gives r near 0" (Fig. 4): an effort signal, a target success band, or a difficulty level? Is it acceptable that the optimal-challenge term is OFF by default, given that without it the reward is highest at the easiest settings on the simulator? | Q-4, F-10, D-034 |

## Physiotherapist

| ID | Question | Reference |
|----|----------|-----------|
| P-1 | Which movement and plane does the clock exercise train? Do clock positions map to anatomical shoulder angles? Is a larger angle always harder? | F-1, F-2, Q-11 |
| P-2 | What are reasonable numbers of levels and ranges for angle, tolerance and repetitions? (Our simulation values are not clinical.) | Q-1 |
| P-3 | Is the target zone an angular tolerance or a spatial radius? Is "enlarging the clock" (interview line 46) a separate difficulty dimension? | F-1, Q-12 |
| P-4 | Which variant is meant: free arm reach in front of a camera, or the resistance-band version from the interview (line 44)? | F-1 |
| P-5 | What is the starting difficulty for a new patient, and the per-patient maximum levels (post-surgical protocols)? | F-11, Q-8 |
| P-6 | May the system ask for a 0-10 pain rating, and how should pain change the session? | F-9, F-12, Q-7 |
| P-7 | Which observable signs distinguish "hard" from "too hard or painful"? Should fatigue reduce difficulty, pause, or neither? | F-8, Q-3 |
| P-8 | How many sets per session, how much rest between sets, and what is the largest acceptable change within one session? | F-6, Q-13 |
| P-9 | Which compensatory movements (for example trunk lean, shoulder hike) indicate poor movement quality? | F-9 |
| P-10 | Clock centre and plane for the free-arm exercise; which arm or arms? | Q-17, Q-18 |
| P-11 | Which clock positions are used per arm; are cross-body positions in scope? | Q-17 |
| P-12 | Zone as an area: what size relative to arm length? | Q-19 |
| P-13 | Is reaching further (a larger radius) a meaningful progression without a band? | F-18 |
| P-14 | What counts as one completed repetition? | Q-20 |
| P-15 | Is a higher elevation (for example 150 degrees) harder than 90 degrees, given that the arm's weight acts most at 90 degrees: range-of-motion demand versus load? | F-16, Q-11 |
| P-16 | Which observable signs show effortful but controlled movement (versus effortless, or too hard), so a reward could tell "optimal" from "too easy"? | Q-4, F-10 |
