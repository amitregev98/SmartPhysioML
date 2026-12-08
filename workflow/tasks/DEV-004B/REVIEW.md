# DEV-004B: Review

Author: Reviewer

## Cycle 1: 2026-12-05

### Scope reviewed
- Diff / files: new `docs/EXERCISE_GEOMETRY.md` (340 lines, read in full); `git diff` of
  `docs/MDP_DESIGN.md` (geometry pointer after §3, Q-11/Q-12 cross-references, Q-17..Q-21),
  `docs/ADVISOR_QUESTIONS.md` (A-10..A-12, P-10..P-15), `docs/RESEARCH_NOTES.md` (F-16..F-19, A-8,
  2-D limitation), `docs/DECISIONS.md` (D-033 row + rationale), `docs/ROADMAP.md` (one line).
- Task records: TASK.md, PLAN.md (rev. 1), IMPLEMENTATION.md (Cycle 1).
- Sources used for fact-checking: `references/extracted/final_project_official.txt` (lines 75, 83,
  87, 107-108, 112, 137-138, 162-165, 199, 206-222), `media/spec_official/image3.png` (Fig. 1) and
  `image5.png` (Fig. 3), viewed; `physiotherapist_interview.txt` lines 23, 25, 40, 44-46 (Hebrew
  original, line numbers checked with `awk 'NR==…'`); `tsiakas_2015.txt` (no clock geometry).
- Code lines cited by the document, checked at HEAD and in the working tree.
- Note: the working tree also holds DEV-005 (backend/reward, patient.py guard, tests). Those
  changes are reviewed in `workflow/tasks/DEV-005/REVIEW.md`. `CLAUDE.md`, `workflow/STATUS.md`,
  `workflow/TASKS.md` are Orchestrator changes. The untracked `.codex/` and `AGENTS.md` are not
  attributable to either task (see DEV-005 R-4).

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | `EXERCISE_GEOMETRY.md` §1-§9 present, English. §2 table (lines 39-47) has all seven quantities with symbol, unit, frame, definer, label. Lines 49-56 state the zone is an angular tolerance and cite `difficulty.py:97-117` (checked: `ExerciseSettings` with the three fields and validation) and `patient.py:169-170` (checked at HEAD 0c7b9c8: `error = abs(reached - theta)` and `hits += …`; they are now lines 212-213 after DEV-005, which the doc anticipates: "line numbers as of DEV-004B"). `difficulty.py:9-10` quote verified verbatim. |
| AC-2 | PASS | §5.1 A, §5.2 B, §5.3 C1/C2, §5.4 D1 (Mermaid + consequence tables), D2 and D3 (text; the plan's "at least" list does not require tables for D2/D3). Every table has state, \|S\|/\|A\|/Q, transition example, simulator, reward, MediaPipe, frontend and EQ8 rows. Minor inconsistency in the B diagram, R-1. |
| AC-3 | PASS | Re-derived independently (throwaway `python -c`, output): r_z = 2 sin(tau/2) → `[0.0872, 0.1743, 0.2611]`; and a hand on the unit circle at angle tau lies exactly at distance r_z from P* (`abs(d - rz) < 1e-15` for 5, 10, 15). Off-circle: law of cosines d² = 1 + rho² − 2 rho cos Δ → `0.2054` > 0.0872, so hit under the angular rule (3 ≤ 5) and miss under the area rule. Hours (180 − alpha)/30 → `[5, 4, 3, 2, 1, 1.7333]`. atan2(p_x, −p_y) → `[0, 90, 180, −90]`. sin 30/90/150 → `[0.5, 1.0, 0.5]`. Sizes: A 5·3·4 = 60, 7, 420; B 5·3·3·4 = 180, 1 + 2·4 = 9, 1620 (1620/420 = 3.857 ≈ "3.9×"); C1 3·3·4 = 36, 1 + 2·3 = 7, 252; C2 5·36 = 180, 7, 1260; D1 60/7/420. All match the doc and PLAN. Gravity claim: moment of a straight uniform arm about the shoulder = m g (L/2) sin(alpha) with alpha measured from arm-down: correct elementary statics, labelled [PROP]. |
| AC-4 | PASS | §6: "larger angle is harder" is argued against with two reasons (hours wrap and medial positions cross the body; load ∝ sin alpha peaks at 90° while ROM demand rises), not assumed; `HARDER_DIRECTION` left as the spec states (§4.4.4, spec line 137 confirmed). "Reach = ROM" argued false (compensations, projection; ROM measured clinically, interview line 25). Mirroring, aspect ratio, 2-D projection, FR2 landmarks and Fig. 1 ambiguity all listed. |
| AC-5 | PASS | §7: Mermaid boundary diagram, four rules, current-code check. Verified: `spaces.py:84-90` is `index_of` with the index formula; `actions.py:25-31` are the seven members; `grep -i "clock\|pixel\|landmark\|degree\|_deg" backend/rl` returns nothing. States geometry-free but structure-coupled; lists files B would change (core.difficulty, core.actions, core.transitions, rl.spaces, safety.constraints, simulation). |
| AC-6 | PASS | DEV-004B changed only `docs/` (IMPLEMENTATION; consistent with the suite: without the three new DEV-005 test files the suite has 857 = 855 baseline + 2 new DEV-005 boundary tests). No change under `learning/`, `scripts/`. The doc says Model A stays the experimental baseline (lines 5-6, §8) and no representation is adopted. |
| AC-7 | PASS | MDP_DESIGN: pointer (§3), Q-17..Q-21 all "Open", Q-11/Q-12 cross-referenced with status still "Open". ADVISOR_QUESTIONS: A-10..A-12, P-10..P-15 present. RESEARCH_NOTES: F-16..F-19, A-8, 2-D limitation present. DECISIONS: `git diff` shows only additions; D-033 row "Proposed" + rationale; no existing status line changed. |
| AC-8 | PASS (with R-2) | Labels present throughout; MediaPipe statements explicitly "[PROP], to be verified" (§1, §4); interview called "clinician input"; no invented reference, anthropometric or clinical number (all distances in arm lengths). Source checks: Fig. 1 (viewed) shows "TARGET: 1-2 O'CLOCK", "SHOULDER ANGLE 128°", joint angles (right) 128/164/178, chart "PROGRESS – SHOULDER FLEXION (°)", back view, right arm raised laterally-upward: description accurate. Fig. 3 (viewed): clock drawn around the figure, arm pivoting at the shoulder pointing at 2, caption "The user's arm acts as the clock hand…": accurate. Interview line 23 (external focus, "clock of points", "reach for number 8"), line 25 ("how much he can raise the arm"), line 44 (band, strong hand at the chest = clock centre, weak hand = moving hand), line 45 (writing ID/phone digits; "how far he took the hand and to which angle he moved the shoulder"), line 46 (small clock first, "enlarge the clock", "work harder to reach the numbers"): paraphrases faithful. One interpretive sentence is stated as fact, R-2. |
| AC-9 | PASS | Full suite passes (see Test run). DEV-004B adds no test; 855 before DEV-005 is consistent with the 857 count above. |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| (none committed) | PLAN §8: documentation task; arithmetic re-derived in a throwaway Python session (AC-3 evidence) | all numbers reproduced |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q` (full suite, after adding the DEV-005 reviewer tests)
```
1053 passed in 28.50s
```
(Before the reviewer file was added: `1012 passed in 33.50s`, matching IMPLEMENTATION.md of DEV-005.)

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `docs/EXERCISE_GEOMETRY.md` §5.2, Mermaid node `ActB` (line 173) | The diagram label lists "KEEP, plus or minus one level of radius, zone or reps (direction: no difficulty order)", i.e. 7 actions without direction, while the table directly below gives \|A\| = 1 + 2 × 4 = 9 (direction ±1 included, as PLAN prescribes). The diagram and table disagree. | open (non-blocking) |
| R-2 | minor | `docs/EXERCISE_GEOMETRY.md` §3 lines 90-92; `docs/RESEARCH_NOTES.md` F-18 | "'enlarging the clock' is an effort progression (band tension), not a range-of-motion progression" is stated as fact. Interview line 46 only says a larger clock makes the patient "work harder to reach the numbers"; with a band a larger clock also means reaching further, so excluding ROM is the reviewer's/planner's interpretation, not clinician input. It should be labelled [PROP] or softened; P-13 already asks the question. | open (non-blocking) |
| R-3 | note | `docs/EXERCISE_GEOMETRY.md` Mermaid blocks | Not rendered (no renderer). By inspection the syntax is valid: `flowchart LR`, unique node IDs, all labels quoted (parentheses, commas and `<=` inside quotes), `<-->` is a valid bidirectional link in current Mermaid. `<=` inside an HTML-label could in principle be sanitised by some renderers; low risk. | note |
| R-4 | note | `docs/EXERCISE_GEOMETRY.md` line 53 | `patient.py:169-170` now points to other lines (212-213) after DEV-005; the document says "line numbers as of DEV-004B", so this is acceptable. A function-name reference would age better. | note |

### Verdict
`APPROVED`

All nine acceptance criteria pass. R-1 and R-2 are minor wording issues that do not change any
conclusion, mapping status or decision; they may be fixed in a later documentation pass (e.g. DOC-001)
without another review cycle.

### Recommended follow-ups (non-blocking)
1. R-1: in `docs/EXERCISE_GEOMETRY.md` §5.2 change the `ActB` label to list nine actions, e.g.
   "actions (9): KEEP, plus or minus one level of direction, radius, zone or reps; direction has no
   difficulty order". Expected: diagram and table agree.
2. R-2: in `docs/EXERCISE_GEOMETRY.md` §3 and `RESEARCH_NOTES.md` F-18 rephrase to "the clinician
   describes enlarging the clock as requiring more effort; whether it also raises the ROM demand is
   open [PROP] (P-13)". Expected: no unlabelled interpretation attributed to the interview.
