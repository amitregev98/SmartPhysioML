# EDU-001: Review

Author: Reviewer

## Cycle 1: 2026-12-04

### Scope reviewed
- `learning/*.md` (7 files, 931 lines), `docs/DECISIONS.md` (D-032 "Alternatives"), `IMPLEMENTATION.md`.
- Fact-checked against `backend/**`, `experiments/demo_simulation.py`, `tests/test_package_boundaries.py`, `docs/*`, and `references/extracted/project_specification.txt`.
- `MORNING_REPORT.md` is out of scope (and does not exist).

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 seven files, no MORNING_REPORT | PASS | `ls learning` lists exactly ALGORITHM_GUIDE, CODE_MAP, DATA_FLOW, DEFENSE_QUESTIONS, DESIGN_DECISIONS, GLOSSARY, SYSTEM_OVERVIEW. |
| AC-2 Hebrew prose, English terms, intro and contents | PASS | Each file opens with an intro and a "תוכן עניינים"; identifiers and formulas are unchanged English. |
| AC-3 each item once, cross-referenced | PASS (minor note R-4) | Purpose: SYSTEM_OVERVIEW §3; key files, inputs, processing, outputs, connections, tests, limitations: CODE_MAP §2; why and alternatives: DESIGN_DECISIONS. Cross-references are used (for example "ראה DATA_FLOW §7"). Some short repeats exist (R-4). |
| AC-4 diagrams D1-D5 valid, planned vs implemented distinguished | PASS by inspection (not rendered) | D1 `flowchart` with `classDef future`, `:::future`, `-.->`; D2 `flowchart` with 10 links, so `linkStyle 7,8,9` hits exactly the three dashed "forbidden" links (indices 0-6 are the solid ones); D3 `flowchart`, every edge label quoted; D4 `sequenceDiagram` with valid participants, `->>`, `-->>`, `Note over`; D5 `flowchart` with `subgraph REP["..."]`, `direction TB`, a `{}` decision node and quoted labels. All Hebrew, parenthesis, slash and `<br/>` labels are quoted. No unbalanced brackets or quotes, and no `;` inside sequence messages. No renderer is available, so rendering was not tested. |
| AC-5 transition example, numbers match code | PASS | Re-derived by hand: (2·3+1)·4+1=29; (3·3+1)·4+1=41; (2·3+2)·4+1=33; (4·3+2)·4+3=59. Matches demo [2]/[3]. The override at (3,1,1) with `LevelRangeConstraint((0,1,0),(3,2,2))` matches `constraints.py` (distance_after=1 > 0, distance_before=0, so blocked) and demo [3]. Valid-action counts verified by my own script: `Counter({5: 24, 6: 22, 4: 8, 7: 6})`. |
| AC-6 simulator example, real output | PASS | I re-ran the snippet with `default_rng([2026, 5])`, `start_session()`, `perform_set(settings_for(DifficultyState(2,1,1)))`. Output is identical to DATA_FLOW §6: `session_capacity_deg=108.62345285171932`, `fatigue_end=0.08341163201085883`, accuracy 0.8, error 4.194191678047844, quality 0.9436487367458664, time 16.46266181061393. Demo [5] rows (16.46; 15.59; 17.19; fatigue 0.000->0.083, 0.042->0.126, 0.063->0.147) and the 8-session capacity rows match. The profile values equal `get_profile("intermediate")`. The formula table matches `patient.py` line by line (draw order, quit check before aim, `F <- (1-rho)F` from set 2). The derived `delta_0 ≈ -0.42` is labelled "derived". |
| AC-7 15-25 questions incl. the 5 tricky topics | PASS (minor R-1) | 22 questions. Markov Q3, determinism Q2, circularity Q7, safety vs spec Q10, tabular RL Q5. Content is correct apart from one imprecise sentence in Q10 (R-1). Markov limits (fatigue, day capacity, history) match `MDP_DESIGN` and spec §4.8 II (confirmed in the extraction). Q-Learning/Dyna-Q appear only as `[עתידי]`, not implemented. |
| AC-8 commands run | PASS | `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026` ran, exit 0, sections [1]-[7] as quoted. Pytest command ran (below). |
| AC-9 marking, Proposed, SIM, no clinical claim | PASS | `[מימוש]`/`[עתידי]`/`[SIM]` used consistently. D-020..D-032 are called Proposed; D-006/7/9/10/2 Preliminary and D-008 Proposed match DECISIONS.md; only D-016..D-019 called Approved. Spec figures alpha 0.1, gamma 0.9, N=100 (figure only) match RESEARCH_NOTES F-13 and MDP_DESIGN §13, and are presented as the spec's requirement with unknown alpha source (A-7). No invented references. Spec section numbers (§3.3, §4.4, §4.5, §4.8 II, §4.10) are copied from the docs. I confirmed only §4.8 II and the simulation stage in the extraction. |
| AC-10 D-032 wording fix | PASS | DECISIONS.md D-032 Alternatives now reads "deferred, DEV-004 PLAN §9; higher risk of circularity; within-session fatigue already reacts to the difficulty". The D-032 row and the status stay Proposed. The whole file is already uncommitted from earlier tasks, so the diff cannot isolate the EDU edit; the D-032 text is correct. |
| AC-11 no code or test change, suite passes | PASS | `git status` shows the modified `backend/*` and `tests/test_smoke.py` files that belong to DEV-002..004 (already in the working tree before EDU-001; `learning/` is the only new EDU path). No EDU change to `requirements.txt` or `pyproject.toml`. Full suite below. |

Other checks:
- D2 import rules match `FORBIDDEN_IMPORTS` exactly (core: rl, simulation, safety, CV/web/DB; rl: simulation, CV/web/DB; safety: rl, simulation; simulation: rl, safety, backend.reward). Correctly no `rl -> safety` rule is drawn.
- CODE_MAP §3 test-function counts verified by grep: 22, 8, 10, 8, 7, 18, 13, 19, 4, 3, 5, 55, all correct.
- Episode precedence and terminal/truncated table match `episode.py`. Gate behaviour (invalid raises `InvalidActionError`, valid-but-forbidden falls back to KEEP, fail-closed) matches `gate.py`.
- Profile names and R-1/R-2/R-4 limitations are consistent with the DEV-004 review, and the s* values (0.5 vs 0.3) match `profiles.py`.

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| Scratch script (scratchpad, not in repo) | Re-run simulator example, count valid actions per state | Matches the docs exactly |
| None added in `tests/review/` | Docs task, none needed | n/a |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
855 passed in 14.20s
```

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `learning/DEFENSE_QUESTIONS.md` line 57 (Q10) | "`SafetyGate` תלוי רק ב-`core`, ולכן ל-`rl` אין דרך להשפיע עליו" is imprecise. The boundary test forbids `safety -> rl` and `safety -> simulation`, not `rl -> safety`. So independence means the gate has no dependency on the agent code; `rl` could still import or call it. A defender could be caught by this. SYSTEM_OVERVIEW §5 states it correctly. | open (optional) |
| R-2 | minor | `learning/DEFENSE_QUESTIONS.md` throughout (lines 22, 57, 74, 80) and `GLOSSARY.md` | Question IDs `Q-n`, `A-n`, `P-n` are used without one line saying where they are defined (`Q-n` = `docs/MDP_DESIGN.md` open questions, `A-n`/`P-n` = `docs/ADVISOR_QUESTIONS.md`). Only the glossary row "Advisor question" explains A/P. | open (optional) |
| R-3 | minor | `learning/DEFENSE_QUESTIONS.md` lines 48-52 | Questions 18 and 21 sit in group ב before 10-14, so the numbering is not sequential. The contents list explains this, but it is easy to lose a question when practising. | open (optional) |
| R-4 | minor | CODE_MAP §4, ALGORITHM_GUIDE §4, DEFENSE Q18/Q21; DATA_FLOW §7, DESIGN §2, DEFENSE Q15 | The CRN limitation (R-2) and the terminal/truncated reasoning each appear in 3 places. They are short and cross-referenced, so this is not a blocking duplication. | open (info) |
| R-5 | info | `IMPLEMENTATION.md`, AC-4 | Mermaid diagrams are not rendered by anyone yet. Checked by inspection only. A quick preview in an editor is advised. | open (info) |

No blocker or major findings.

### Verdict
`APPROVED`

The optional corrections for the Developer or the owner (non-blocking, can be done any time):
1. DEFENSE_QUESTIONS Q10: replace the claim about `rl` with "`SafetyGate` לא תלוי ב-`rl` (בדיקת הגבולות אוסרת `safety -> rl`), לכן הוא לא יכול להשתמש בקוד הסוכן או להיות מושפע ממנו".
2. Add one line to the DEFENSE_QUESTIONS intro defining the `Q-n`, `A-n`, `P-n` prefixes.
3. Optionally renumber questions in sequence.
4. Render D1-D5 once in a Markdown preview before the defence.

## Cycle 2: 2026-12-04

### Scope
Re-review of the correction cycle for R-1..R-3 (optional findings). Read `learning/DEFENSE_QUESTIONS.md` in full, `IMPLEMENTATION.md` Cycle 2, `SYSTEM_OVERVIEW.md` §5, `FORBIDDEN_IMPORTS` in `tests/test_package_boundaries.py`, and grepped `learning/*` for cross-references.

### Verification
- R-1: PASS. Q12 now says `SafetyGate` does not depend on `rl` (the boundary test forbids `safety -> rl`), so it cannot use agent code or be influenced by it. This matches `FORBIDDEN_IMPORTS["safety"] = ("backend.rl", "backend.simulation", ...)` and SYSTEM_OVERVIEW §5 (dashed arrow `safety -> rl`). The false claim about `rl` is gone.
- R-2: PASS. Line 8 defines Q-n (`docs/MDP_DESIGN.md`), A-n / P-n (`docs/ADVISOR_QUESTIONS.md`), F-n (`docs/RESEARCH_NOTES.md`), D-n (`docs/DECISIONS.md`).
- R-3: PASS. Questions run 1..22 in order, with no gaps or duplicates. The contents list (א 1-6, ב 7-11, ג 12-16, ד 17-19, ה 20-22) matches the section headings. Content spot-checked against the stated mapping (e.g. old Q18 is now Q10 with the CRN text; old Q10 is now Q12). Only the numbers moved.
- Cross-references: PASS. `learning/*` outside DEFENSE_QUESTIONS.md has one reference ("DEFENSE_QUESTIONS.md 5" in GLOSSARY), and Q5 did not move. The in-file "Q-16" and "R-2" mentions are other namespaces (MDP_DESIGN / simulator limitations), not question numbers.
- Scope: PASS. By file mtimes, only DEFENSE_QUESTIONS.md and IMPLEMENTATION.md changed after the Cycle 1 review; other `learning/*`, `backend/` and `tests/` files are older. (Files are untracked, so git diff is unavailable; mtimes are the evidence.)
- Full suite: `.venv/Scripts/python.exe -m pytest -q` -> `855 passed in 14.12s`.

### Findings status
| ID | Status |
|----|--------|
| R-1 | resolved |
| R-2 | resolved |
| R-3 | resolved |
| R-4 | open (info, accepted, no action) |
| R-5 | open (info, render Mermaid D1-D5 in a preview before the defence) |

No new findings.

### Verdict
`APPROVED`
