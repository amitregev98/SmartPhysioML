# RES-003: Implementation Report

Author: Developer

## Cycle 1: 2026-12-06 (finished 2026-12-07 after a stream stall)

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `docs/REWARD_RESEARCH.md` | created (about 43 KB, 12 sections, PLAN §4 structure) | main deliverable |
| `experiments/reward_term_analysis.py` | created (optional script authorised by the gate, stdout only) | `reward_curves` covers only 3 demo cells; per-term, all-60-cell, Spearman, C1 one-step and break-even evidence was needed |
| `tests/test_reward_term_analysis.py` | created (10 tests) | smoke, determinism, no file written, pure helpers, kappa = 0 equals default |
| `workflow/tasks/RES-003/IMPLEMENTATION.md` | created | this report |

No change to `backend/**`, existing tests, `references/**`, recorded results, `.codex/`,
`AGENTS.md`, `docs/DECISIONS.md`, `docs/ADVISOR_QUESTIONS.md` or `learning/**`. The ownership
deviation was decided by the Orchestrator: QA-002 is editing `learning/` and `DECISIONS.md` in
parallel. The proposed D-047 text and journal text are given below for a later sequential call.

### Evidence commands (all outputs kept in the session scratch directory, not in the repo)

1. `.venv/Scripts/python.exe -m experiments.reward_curves --seed 2026` gave exit 0. Its
   sections [1]-[5] are identical to `RESEARCH_NOTES.md` §8.2/§8.4: E1 3.3750, E2 4.3750,
   E3 -2.8750, E4 -5.0000, E5 2.1250, E6 3.9500, E7 4.6167, E8 4.3750. Excerpt of the diagnostic:
   `limited 3.894 / 4.608 | 2.067 / 2.092 | -3.979 / -3.979`,
   `advanced 3.979 / 4.646 | 3.972 / 4.642 | 3.844 / 4.732`.
2. `.venv/Scripts/python.exe -m experiments.reward_term_analysis --seed 2026 --samples 200`
   gave exit 0 in about 6.5 s. Key output:
   - [1] Under the default reward the best cell is (0,2,0) with D = 0 for all six profiles.
     rho(D, total) is -0.708 / -0.773 / -0.874 / -0.801 / -0.698 / -0.748 for limited,
     intermediate, advanced, fatigue_sensitive, gradually_improving and variable. With the
     challenge term ON the best cells are (0,2,3), (0,1,3), (0,0,3), (0,1,3), (0,2,3), (0,1,3),
     always angle level 0 and repetitions level 3.
   - [2] Example, `limited` hardest cell: quit 0.960, acc 0.000, qual 0.238, time 0.235,
     comp 0.348, quitP 4.800, total -3.979. `advanced` time and completion are 1.000 in every
     cell (rho = nan).
   - [3] C1 one-step argmax D at kappa {0, .25, .5, 1, 2, 4}: limited 0/.333/.583/.75/.75/.75;
     intermediate 0/.667/.667/.833/.833/.833; advanced 0/1/1/1/1/1; fatigue_sensitive
     0/.5/.583/.75/.75/.833; gradually_improving 0/.333/.583/.75/.75/.75; variable
     0/.5/.667/.833/.833/.833.
   - [4] Break-even hazard h* (gamma 0.9, 4 decisions): x_hard 4.4 gives 0.0267, 5.0 gives
     0.0635, 6.0 gives 0.1179 and 8.0 gives 0.2065. With 1 decision: 0.0426, 0.1, 0.1818, 0.3077.
3. Scratch one-off (`python -c` importing the script's helpers, no file in the repo). The C1
   chosen cells at kappa = 1 are limited (1,0,3) acc 0.44, intermediate (2,0,3),
   advanced (4,0,3), fatigue_sensitive (1,0,3), gradually_improving (1,0,3), variable (2,0,3),
   all with quit rate 0. Cells within 0.05 of the best default mean: limited 4, intermediate 11,
   advanced 40, fatigue_sensitive 5, gradually_improving 4, variable 11.
4. `git status --porcelain` after each run shows no new untracked file except the three
   created files.

### Line-number check (PLAN §3 versus code)
All `set_reward.py` line numbers of PLAN §3 match the code: 73-95, 323-402, 234-248, 361,
362, 251-262, 365, 381, 265-276, 383-384, 385, 387-389, 177-231, 405-421 and 424-426.
Runner: the reward is computed at `runner.py:320` (`apply_action` `:304`, set played `:307`,
first set `:287`). Evaluation calls the reward at `evaluation.py:153`. D is defined at
`experiments/analysis.py:46-62`. Spec lines: 110 (gradual), 112-118 (reward text). In the
extracted text the section is numbered 3.4.3 and the challenges section 3.8; the official
version uses 4.4.3 and 4.8.

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 | REWARD_RESEARCH.md: header SIMULATION-ONLY, sections 1-12, English | review | met |
| AC-2 | §2.3 term table with `set_reward.py:line` references; §2.4 exact ranges; missing-as-zero, safety stop, challenge | reviewer recomputation; E1-E8 re-run | met |
| AC-3 | §3.1 one-step claim and proof, P-1/P-2/P-3; §3.2 normalisation; §3.3 saturation and sign rule; §3.5 scale and break-even table; §3.4 [SIM] tables from commands actually run (listed above) | `tests/test_reward_term_analysis.py` (helpers); outputs above | met |
| AC-4 | §4.1 hacking, §4.2 misspecification, §4.3 scaling, §4.4 challenge vs success, §4.5 quit penalty, §5.1 improvement, §5.2 safe progression, §5.3 immediate vs long-term, §6 shaping, §7 Markov | review | met |
| AC-5 | §8 C1-C4: equations, parameters, information, Markov verdict, weaknesses, circularity, summary table; "kappa = 0 reproduces the default" stated (and checked for first-set means) | `test_cell_statistics_ranges_and_c1_kappa_zero_equals_default` | met |
| AC-6 | tags [LIT]/[SIM]/[HYP]/[CLIN] in §1 legend and on claims; [LIT] limited to the spec (lines) and Tsiakas §4.4 p.4; Ng et al. 1999 labelled "general background, not cited from the repository"; interview cited as clinician input [CLIN] | review (grep) | met, reviewer to verify |
| AC-7 | §10 pre-registration, factors, reward-independent primary measures, predictions P-C1..P-M with falsifiers, sensitivity post-hoc, circularity guards | review | met |
| AC-8 | §11 RQ-1..RQ-12, each linked to a [CLIN] item | review | met |
| AC-9 | no change to backend, existing tests, references, results, .codex, AGENTS.md | `git status --porcelain` | met |
| AC-10 | DECISIONS.md not edited in this call (Orchestrator deviation); proposed D-047 text below | n/a | deferred to sequential call |
| AC-11 | CURRENT_STATE / DEVELOPMENT_JOURNAL not edited in this call (Orchestrator deviation); journal text below; commands and outputs above | n/a | deferred to sequential call |
| AC-12 | new test file 10 passed; pyright on the new files 0 errors; full suite: see Test results | pytest, pyright | see below |

### Test results
Command: `.venv/Scripts/python.exe -m pytest tests/test_reward_term_analysis.py -q`
```
10 passed in 1.94s
```
Command: `.venv/Scripts/python.exe -m pyright experiments/reward_term_analysis.py tests/test_reward_term_analysis.py`
```
0 errors, 0 warnings, 0 informations
```
Full suite: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` (2026-12-07)
```
FAILED tests/test_learning_docs.py::test_referenced_paths_exist[CURRENT_STATE.md]
  CURRENT_STATE.md: ['line 126: `workflow/tasks/QA-002/IMPLEMENTATION.md` does not exist']
1 failed, 1785 passed in 624.05s (0:10:24)
```
The single failure comes from the parallel QA-002 work: QA-002's in-progress edit of
`learning/CURRENT_STATE.md` names a QA-002 report that does not exist yet. It is not caused by
RES-003, which did not touch `learning/`. The CURRENT_STATE basename test passed in this run.
All RES-003 tests pass. Pyright on the two new files reports 0 errors.

### Significant decisions
- To be recorded as D-047 (Proposed) by a later sequential call; text below.
- The analysis script reuses the common-random-number scheme of `reward_curves.py`
  (generator `[seed, profile_index, sample]`), so differences between cells are paired.

### Deviations from the plan / unresolved issues
1. Ownership (Orchestrator decision): DECISIONS.md, DEVELOPMENT_JOURNAL.md and CURRENT_STATE.md
   were not edited. Their texts are below. CURRENT_STATE must also name `REWARD_RESEARCH.md`,
   `reward_term_analysis.py`, `test_reward_term_analysis.py` and `IMPLEMENTATION.md` when updated.
2. PLAN §3 said a CONTINUE step lies in [0, 4]. The code gives [1, 4], because CONTINUE requires
   a completed set, so s_comp = 1. The quit step is [-5, -1 - 1/R], at most -1.1 with R <= 10.
   The code wins (REWARD_RESEARCH §2.4).
3. Equation changed, C3: PLAN §4B wrote `lambda_up * dD * 1[acceptable]`, which is negative for
   a decrease and contradicts the plan's own text ("a decrease earns nothing and costs nothing").
   The document uses `lambda_up * max(0, dD) * 1[acceptable]`, which implements the stated
   meaning.
4. Clarifications added (not changes of meaning): C2 initial reference = first set of the
   session (`runner.py:287`), EWMA B_1 = S(o_1), missing scores count as 0. C4 uses
   r_base - Phi(s) on terminal steps (Phi(terminal) = 0), and SAFETY_STOP (truncated)
   uses the non-terminal form. C1 adds the challenge term unscaled if it is ON (DEV-009 must
   state this).
5. The interview has no progression rule. C3's link to it is [CLIN]/[HYP] (gradualness,
   line 13), not support.
6. The RQ numbering is local. `workflow/tasks/DEV-008/PLAN.md` and `experiments/analysis.py:24`
   use "RQ-12" for an unrelated item. This is noted in §11. The Orchestrator may renumber
   when merging into ADVISOR_QUESTIONS.md.
7. New [SIM] findings beyond the plan: with the challenge term ON, and under C1, D rises
   through the zone and repetition dimensions, not the angle. The simulator has no link from
   difficulty to future capacity (§5.3, §9 item 2). Both are worth the owner's attention.

### Proposed text for docs/DECISIONS.md (append verbatim; ID assigned by the Orchestrator)

```
### D-047: Reward research findings and experimental candidate rewards (RES-003)
- **Status:** Proposed (nothing approved; the default reward of D-034 stays the unchanged baseline).
- **Context:** the default reward ranks the easiest cell first on the simulator (RESEARCH_NOTES §8.4,
  EXPERIMENTS §8.2). RES-003 analysed why and proposed alternatives. Full analysis:
  `docs/REWARD_RESEARCH.md`. Evidence: `experiments/reward_term_analysis.py --seed 2026 --samples 200`.
- **Findings [SIM]:**
  - F-a: every positive term of the default reward is a performance score; no term rewards difficulty.
    Under the simulator's monotonicity (P-1..P-3) the one-step optimum is the easiest cell. Over all 60
    cells the easiest cell has the highest mean first-set reward for all six profiles
    (Spearman rho(D, total) -0.70 to -0.87). The multi-step extension is a hypothesis.
  - F-b: the completion term is constant 1 on every CONTINUE step; the reward does not depend on dose
    (repetitions); accuracy depends on the zone setting.
  - F-c: the specification's sign rule ("too easy gives r near 0") is not met: about +3.9 to +4.0 at the
    easiest cell.
  - F-d: with the challenge term ON the first-set optimum always keeps the smallest angle (level 0) and
    10 repetitions (level 3); the zone depends on the profile: largest (level 2) for limited and
    gradually_improving, middle (level 1) for intermediate, fatigue_sensitive and variable, smallest
    (level 0) only for advanced. The band is met through repetitions and, for stronger profiles, a
    smaller zone, never through the angle. (Text corrected in Cycle 2, review R-1.)
  - F-e: the simulator has no link from chosen difficulty to future capacity, so a long-term benefit of
    harder exercise cannot emerge from it (circularity).
- **Proposed sub-items (experimental, non-default strategies for DEV-009, all coefficients [SIM],
  TBD - requires validation):**
  - D-047a: C1 difficulty-weighted success, r = (1 + kappa D(s')) r_perf + b 1[completed] - P 1[quit],
    kappa = 1.0; kappa = 0 must reproduce the default exactly.
  - D-047b: C2 gated improvement, r = r_base + lambda_I clip(S(o') - S_ref, -c, c) 1[D(s') >= D(s)],
    lambda_I 1.0, c 0.5, beta 0.5, reference {previous, EWMA}; non-Markov under Model A, results
    descriptive only (gate HD-2); no state augmentation.
  - D-047c: C3 safe progression, r = r_base + lambda_up max(0, dD) 1[acceptable]
    - lambda_fail max(0, dD) 1[not acceptable], lambda_up 1.0, lambda_fail 2.0, theta_A 0.6 (a [SIM]
    placeholder; a clinical threshold, open).
  - D-047d: C4 potential-based shaping as a control, Phi = lambda_Phi D(s), lambda_Phi 1.0, gamma = the
    learner's gamma, Phi(terminal) = 0; expected not to change the optimal policy.
  - D-047e: candidates read only agent-visible data (s, executed action, s', observation(s)) through a
    reward context passed by the runner; never hidden simulator state.
  - D-047f: evaluation of candidates uses the reward-independent measures of D-042 as primary evidence,
    with the pre-registered predictions of REWARD_RESEARCH §10.
- **Alternatives:** keep only the default (no way to study the bias); change the default (not authorised);
  state augmentation for C2 (architecture change, D-033); learned or multi-objective rewards (Deferred).
- **Open:** HD-3 (theta_A, D weights, target band) and HD-4 (difficulty-aware reward in principle) are
  owner or clinical questions, RQ-1..RQ-12 in REWARD_RESEARCH §11.
```

### Proposed text for learning/DEVELOPMENT_JOURNAL.md (Hebrew, append as a new entry)

```
## RES-003: מחקר על פונקציית התגמול (reward function research)

תאריך: 2026-12-06 עד 2026-12-07 (לפי רשומות המשימה; שעות לא ידועות).

### 1. מה היה קיים לפני
תגמול ניסיוני (DEV-005, `backend/reward/set_reward.py`): סכום של accuracy, movement quality, time ו-completion,
בונוס לסיום session וקנס על quit. מדידה קודמת (RESEARCH_NOTES §8.4, EXPERIMENTS §8.2) הראתה שהתגמול מעדיף את הרמה הקלה ביותר.

### 2. הבעיה שנפתרה
להסביר מתמטית למה התגמול מעדיף קושי נמוך, ולהציע חלופות ניסיוניות (לא default) ל-DEV-009.

### 3. איך תוכנן הפתרון
משימת מחקר ותיעוד בלבד. המסמך `docs/REWARD_RESEARCH.md` נכתב סעיף אחר סעיף. כל טענה מתויגת:
[LIT] (רק האפיון ו-Tsiakas 2015), [SIM] (תוצאת סימולטור), [HYP] (השערה), [CLIN] (שאלה קלינית פתוחה).

### 4. קבצים ורכיבים שנוצרו או שונו
`docs/REWARD_RESEARCH.md` (חדש), `experiments/reward_term_analysis.py` (חדש, פלט ל-stdout בלבד),
`tests/test_reward_term_analysis.py` (חדש, 10 בדיקות), `workflow/tasks/RES-003/IMPLEMENTATION.md`. קוד ה-backend לא שונה.

### 5. למה נבחר המימוש
הסקריפט הקיים `reward_curves` בודק רק 3 תאים. הסקריפט החדש בודק את כל 60 התאים של Model A, ומחשב לכל רכיב בתגמול את
Spearman מול מדד הקושי D, את הבחירה החמדנית (one-step) של C1 ואת טבלת break-even של הסתברות quit.

### 6. חלופות שנשקלו
לשנות את התגמול ה-default (לא מורשה); להוסיף היסטוריה ל-state (60 x K מצבים, שינוי ארכיטקטורה, D-033); תגמול נלמד (נדחה לעתיד).

### 7. החיבור לקוד הקיים
הסקריפט משתמש רק ב-API ציבורי: `reward_for_step`, `SyntheticPatient`, `difficulty_index` (D-042).
המועמדים C1-C4 צריכים מה-runner את s, הפעולה שבוצעה, s' והתצפית הקודמת (`runner.py:294-320`).

### 8. זרימת הנתונים
מצב קושי -> `settings_for` -> סט ראשון בסימולטור -> תצפית -> `reward_for_step` -> ממוצע לכל רכיב בכל תא -> טבלאות.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m experiments.reward_term_analysis --seed 2026 --samples 200`

### 10. איך נבדק
`tests/test_reward_term_analysis.py`: דטרמיניזם, אין כתיבת קבצים, Spearman ידוע, נוסחה סגורה ל-discounted value,
ו-kappa = 0 משחזר את ה-default. pyright: 0 שגיאות.

### 11. מגבלות שנותרו
רק סטים ראשונים (ללא עייפות); הממצאים תלויים בסימולטור (מעגליות: המונוטוניות בנויה בתוכו);
אין בסימולטור קשר בין קושי לשיפור עתידי; כל הערכים [SIM], TBD - requires validation.

### 12. היכן נעצר הפיתוח
המסמך הושלם; D-047 (Proposed) והעדכון ל-CURRENT_STATE ממתינים לקריאה סדרתית; ממתין ל-review.

### 13. במה תלויה המשימה הבאה
DEV-009 מממש את C1-C4 כאסטרטגיות ניסיוניות. HD-3 ו-HD-4 (theta_A, משקלי D, תגמול מודע-קושי) הן שאלות לבעלים ולפיזיותרפיסטית.
```

### Reviewer prompt
```
Task ID: RES-003 (reward function research), docs-only plus one optional analysis script.
Cycle: 1
What changed: new docs/REWARD_RESEARCH.md (12 sections); new experiments/reward_term_analysis.py
  (stdout only) and tests/test_reward_term_analysis.py (10 tests). No backend, existing-test,
  references, DECISIONS, learning or results change (DECISIONS/journal/CURRENT_STATE texts are
  proposed in this file for a later sequential call, by Orchestrator decision).
Files to inspect: docs/REWARD_RESEARCH.md, experiments/reward_term_analysis.py,
  tests/test_reward_term_analysis.py, backend/reward/set_reward.py, backend/training/runner.py
  (l.287-320), backend/rl/episode.py (l.64-79), experiments/analysis.py (l.46-62),
  references/extracted/project_specification.txt (l.110-118, 189), physiotherapist_interview.txt
  (l.13, 40, 49, 50).
Acceptance criteria to verify: PLAN.md AC-1..AC-9, AC-12; AC-10/AC-11 deferred by the
  Orchestrator (check the proposed texts here instead).
Risky areas / edge cases:
  - §2.4 ranges: CONTINUE [1, 4] (differs from PLAN [0, 4]); quit step [-5, -1 - 1/R].
  - §3.1 one-step claim and its premises; claim 3.2 tagged [HYP].
  - Every number in §3.4, §3.5 and §8 C1 table against a re-run of
    `python -m experiments.reward_term_analysis --seed 2026 --samples 200`; the "40 of 60 cells"
    and C1 kappa = 1 cell details came from a scratch one-off using the script's helpers
    (re-derivable with analyse_profile + c1_one_step_value).
  - C3 equation changed to max(0, dD) in the credit term (deviation 3); C4 terminal handling.
  - Citations: only the spec and Tsiakas §4.4 p.4 as [LIT]; Ng et al. 1999 labelled general
    background; interview lines tagged [CLIN]; check no untagged claim or clinical value.
  - break_even_hazard bisection and the closed-form one-step check h = (x - 4)/(x + 5).
How to run tests: .venv/Scripts/python.exe -m pytest tests/test_reward_term_analysis.py;
  full suite .venv/Scripts/python.exe -m pytest (about 10 min; 1 failure expected from QA-002's
  in-progress CURRENT_STATE.md, see Test results); .venv/Scripts/python.exe -m pyright.
Earlier findings addressed (if cycle > 1): n/a
```

## Cycle 2: 2026-12-07

### Changes (only docs/REWARD_RESEARCH.md and this file)
| Finding | Fix |
|---------|-----|
| R-1 (Medium) | I checked against my own output (`reward_term_analysis --seed 2026 --samples 200`, section [1]). With the challenge term ON the best cells are (0,2,3) for limited and gradually_improving, (0,1,3) for intermediate, fatigue_sensitive and variable, and (0,0,3) for advanced. §4.1 f now says that angle level 0 and 10 repetitions are constant and that the zone varies by profile. The band is met through repetitions and, for stronger profiles, a smaller zone, never through the angle. I made the same correction in the §3.4 bullet and in §4.4 (both had said "zone and repetition dimensions"), and in the D-047 F-d text above (marked "corrected in Cycle 2"). The C1 statement in §8 ("smallest zone and 10 repetitions" at kappa = 1, for every profile except advanced) is correct per the scratch check: (1,0,3), (2,0,3), (1,0,3), (1,0,3), (2,0,3). It is unchanged. Cycle 1 deviation 7 ("D rises through the zone and repetition dimensions") is kept as written. It is accurate for C1 but not for the challenge term, where the zone moves only for some profiles. |
| R-2 (Low) | §2.3: "must be `None` when m = 0" (the check at `set_reward.py:354-355` is one-directional). |
| R-3 (Low) | §1 legend: a new paragraph says that code facts and the derivations from them are tagged [SIM], and that a mixed paragraph tags each sentence. §4.2: the double tag is split into "[SIM] The reward measures ... [LIT] The clinical goal named in the specification ...". |
| R-4 (Info) | §4.5: the line wrapping is repaired. The §4.1 f [HYP] line is also rewrapped. |

### Test results
Command: `.venv/Scripts/python.exe -m pytest tests/test_reward_term_analysis.py tests/review/test_res003_independent.py -q -p no:cacheprovider`
```
19 passed in 1.28s
```
No Python file changed in this cycle, so I did not rerun the full suite and pyright. The
Cycle 1 results still apply.

### Deviations / unresolved
None new. learning/**, docs/DECISIONS.md and tests/review/** were not touched.

## Orchestrator-requested close-out (2026-12-07)

RES-003 is APPROVED (REVIEW.md). The Orchestrator asked for the deferred AC-10 and AC-11 items
to be inserted sequentially. Nothing else was changed.

| File | Insertion |
|------|-----------|
| `docs/DECISIONS.md` | D-047 (Proposed): one table row after D-046, and a section "Rationale for the decision made in RES-003 (Proposed)" at the end, in the D-046 format. Text is the Cycle 1 proposal with the Cycle 2 corrected F-d. No status was set to Approved. |
| `learning/DEVELOPMENT_JOURNAL.md` | Hebrew entry "RES-003" after the QA-002 entry, with the same header table (links only to files that exist: TASK, PLAN, IMPLEMENTATION, REVIEW, `docs/REWARD_RESEARCH.md`) and the 13 fixed subsections. Section 12 now says the task is APPROVED and D-047 is Proposed (it said "waiting for review"). |
| `learning/CURRENT_STATE.md` | D-046 and D-047 in the pending decisions list; a bullet in section 7 with the RES-003 status. |
| `tests/test_learning_docs.py` | `JOURNAL_ENTRY_ORDER` gained `"RES-003"` (the entry-order test matches headings of the form `ABC-123:` and would otherwise fail). Coverage was extended, nothing was weakened. |

Tests run: `tests/test_learning_docs.py` and `tests/review/test_edu002_doc001_independent.py`
(results in the DEV-009 Cycle 1 report, run after the final edit of `CURRENT_STATE.md`).
