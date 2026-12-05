# DEV-004B: Implementation Report

Author: Developer

## Cycle 1: 2026-12-05

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `docs/EXERCISE_GEOMETRY.md` | new, sections 1-9 of PLAN §4.1 (seven quantities, sources, frames, representations A/B/C/D with Mermaid diagrams and consequence tables, hazards, interface boundary and current-code check, recommendation, open questions) | AC-1..AC-5, AC-8 |
| `docs/MDP_DESIGN.md` | "Geometry (DEV-004B)" pointer after §3; Q-17..Q-21 (Open) in §14; cross-references added to Q-11 and Q-12 (status unchanged) | AC-7 |
| `docs/ADVISOR_QUESTIONS.md` | A-10..A-12, P-10..P-15 | AC-7 |
| `docs/RESEARCH_NOTES.md` | F-16..F-19, assumption A-8, 2-D projection limitation | AC-7 |
| `docs/DECISIONS.md` | one table row D-033 (Proposed) and a rationale section; no existing status touched | AC-7 |
| `docs/ROADMAP.md` | one status line for DEV-004B | optional item of the plan |

No file under `backend/`, `tests/`, `experiments/`, `scripts/` or `learning/` was changed.

### Acceptance criteria mapping
| AC | Implemented in | Verified by | Status |
|----|----------------|-------------|--------|
| AC-1 | `EXERCISE_GEOMETRY.md` §1-§9; §2 table (seven quantities with symbol, unit, frame, definer, label) and the angular-tolerance statement with `difficulty.py:97-117`, `patient.py:169-170` | reading; line numbers checked against the files | Done |
| AC-2 | §5.1 A, §5.2 B, §5.3 C (C1, C2), §5.4 D1/D2/D3: Mermaid diagrams and consequence tables (state, sizes, transition example, simulator, reward, MediaPipe, frontend, EQ8) | reading | Done |
| AC-3 | §4, §5 numbers | throwaway Python session, see below | Done |
| AC-4 | §6 (two arguments against "larger angle is harder", reach is not ROM, mirroring, aspect ratio, 2-D projection, FR2 landmarks, Fig. 1 ambiguity) | reading | Done |
| AC-5 | §7 interface diagram, four rules, current-code check with file:line, files a representation B would change | reading | Done |
| AC-6 | no change outside `docs/` and this report | `git status` | Done |
| AC-7 | MDP_DESIGN, ADVISOR_QUESTIONS, RESEARCH_NOTES, DECISIONS edits | `git diff docs/` | Done |
| AC-8 | every claim labelled; MediaPipe statements marked [PROP], to verify; interview material called clinician input; no invented reference or clinical number | reading | Done |
| AC-9 | no code or test change | full suite: 855 passed (same as baseline) | Done |

### Verified numbers (throwaway Python session, not committed)
- tau = 5, 10, 15 deg: r_z = 2 sin(tau/2) = 0.0872, 0.1743, 0.2611 (4 d.p.); round trip
  2 arcsin(r_z/2) returns 4.998, 9.999, 15.003 deg (rounding of r_z).
- Off-circle counterexample rho = 0.8, 3 deg: d = sqrt(1.64 - 1.6 cos 3 deg) = 0.2054087 L > 0.0872 L.
- Hours: (180 - alpha)/30 for alpha = 30, 60, 90, 120, 150 gives 5, 4, 3, 2, 1; 128 deg gives 1.7333.
- Sizes: A 60/7/420; B 5*3*3*4 = 180, |A| = 1 + 2*4 = 9, 1620 entries (1620/420 = 3.857, "3.9 times");
  C1 36/7/252; C2 180/7/1260; D1 60/7/420.
- sin 30 = sin 150 = 0.5 (0.49999999999999994 in floating point), sin 90 = 1.
- atan2(p_x, -p_y): (0,-1) 0, (1,0) 90, (0,1) 180, (-1,0) -90.

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q`
```
855 passed in 37.34s
```

### Significant decisions
- D-033 recorded in `docs/DECISIONS.md` as Proposed. No existing status changed.

### Deviations from the plan / unresolved issues
- None. Mermaid diagrams use quoted labels; they were not rendered here (no renderer available), so
  the reviewer should check the syntax by eye. The plan's "optional" ROADMAP line was added.
- Interview lines 44-46 were paraphrased from the Hebrew text as the plan describes them; the
  reviewer may wish to re-read lines 23, 25, 44-46.
- `EXERCISE_GEOMETRY.md` cites `patient.py:169-170`; DEV-005 adds a guard to `patient.py`, so those
  lines shift (the document says "line numbers as of DEV-004B").

### Reviewer prompt
```
Task ID: DEV-004B
Cycle: 1
What changed: documentation only. New docs/EXERCISE_GEOMETRY.md; additions to docs/MDP_DESIGN.md
  (pointer, Q-17..Q-21), ADVISOR_QUESTIONS.md (A-10..A-12, P-10..P-15), RESEARCH_NOTES.md (F-16..F-19,
  A-8, limitation), DECISIONS.md (D-033 Proposed + rationale), ROADMAP.md (one line).
Files to inspect: those files; git diff docs/DECISIONS.md (only additions; no status changed).
Acceptance criteria to verify: AC-1..AC-9 in PLAN §7.
Risky areas: Fig. 1 reading (1-2 o'clock, 128, "Shoulder flexion"), interview lines 44-46 paraphrase,
  Mermaid syntax validity, arithmetic of AC-3, any mapping accidentally worded as approved.
How to run tests: .venv/Scripts/python.exe -m pytest -q (expect 855 passed).
Earlier findings addressed: n/a.
```
