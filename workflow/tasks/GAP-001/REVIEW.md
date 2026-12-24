# GAP-001: Review

Author: Reviewer

## Cycle 1: 2026-12-24

### Scope reviewed
- `SPEC_IMPLEMENTATION_GAP.md` (untracked, project root) against the draft
  `workflow/tasks/GAP-001/PLAN.md` (sections 1-5, revision 1), `workflow/tasks/GAP-001/TASK.md`
  (DR-G1..DR-G7 approvals log), `ALGORITHM_AUDIT.md` Parts 1, 2, §3A and §3B,
  `docs/EVALUATION_ROOT_CAUSES.md`, `docs/PROFILE_AUDIT.md`, `docs/DECISIONS.md` (D-073, D-079, D-080
  and its ALG-003 note, D-083, D-084, D-086, D-087), `references/extracted/final_project_official.txt`,
  `results/alg003e/root_causes/e1_breakdown.csv` (git-ignored) and `experiments/root_causes.py`.
- Method for item 3: a cell-level comparison of PLAN.md lines 45-336 with SPEC_IMPLEMENTATION_GAP.md
  lines 1-292 (both 292 lines), now pinned by `tests/review/test_gap001_independent.py`.

### Verification by the Orchestrator's checklist

**1. Filled-in numbers against their sources.** Every number below was found verbatim (or as a
direct sum) in the cited source.

| Row | Checked against | Result |
|---|---|---|
| MDP-1 | AUDIT §1.4, §1.5, §1.8 (326 / 978; TV 0.614; HR-1..HR-3 inconclusive; BO +0.129 [0.047, 0.191]; DR-8) | match |
| MDP-4 | §1.5 (10⁻¹², χ² at α = 10⁻⁴), §1.8 (HR-5, HR-6) | match. HR-6 is labelled "trade-off" in the table and "clearly worse than D-052" in the text; the row's "worse" follows the text |
| M-4 | §1.4, §1.8, §2.6, §3A.4 (H0 rejected) | match; see R-3 for the C-12 attribution |
| DQ-1 | §1.6, §2.4 (78-89 %), §2.7 ("default not contradicted in this screen", 3 seeds), D-079 | match |
| DQ-2 | §1.6 R4 (35 ± 0.5); remaining-work cell from §2.9 | match; see R-5 (no ALG-002 citation in the evidence cell) |
| DQ-3 | §2.4 (GLIE; Σε = 9000), §2.7 (constant ε = 0.05 worse on at least one) | match |
| DQ-4 | §3A.2 (C-1, C-5), §3A.3 E1/E4/E6 (0.668 vs 0.476; TV 0.012 vs 0.535), §3A.4 (H1-H5, H0), D-086 | match |
| FR6 | §1.7 R-6 (57 / 9 of 180), §2.6 (0.990 vs 0.783; 0.146), §3A.3 E4 (−0.111; −0.366 [−0.423, −0.313]), §3A.5 (C-9 fixed, C-10/C-12 open) | numbers match; see R-1 (status) and R-2 (classification) |
| NFR5 | §3B.3 (0.018 [0.011, 0.025]); §3B.5 (P = 0.995); §3B.4 (−0.253 / −0.252; 88.5 %); EVAL_ROOT_CAUSES E4 (σ = 5: 0.792 [0.770, 0.815]) | match; the 88.5 % wording equals EVAL_ROOT_CAUSES §7 item 4 |
| CH-II, G-C7 | PROFILE_AUDIT (78 values "assumption, no source"; 3 of 60; 165° at n = 19; ν, λ identical) | match |
| CH-IV | AUDIT §1.4 (TV 0.518-1.0); EVAL_ROOT_CAUSES E3 (64.3 %), E4 | number matches; wording imprecise (R-7) |
| SM-IV | §3B.2 (M1, M2), §3B.3 (0.688 [0.679, 0.696]; R* 0.906), EVAL_ROOT_CAUSES §5 table (S1 0.688 / 1.000; S2 0.614 / 0.875) | match; stale draft text (R-4) |
| EV-2 | §2.4 (A1, A3, GLIE; 9-14 %), §2.5 (RA-1..RA-5), §3A | numbers match; one overstatement (R-6) |
| FT-3 | e1_breakdown.csv (recomputed, item 2) | match |
| G-B3 | §1.7 R-6, §1.6 R2, §3A.3 E4 (0.683 vs 0.907; +0.079) and E5 (37.7 vs 3.96), D-084 | match |
| G-B4 | §1.5 (39 of 180; 5 pairs; state 27); EVAL_ROOT_CAUSES E7 (4 pairs, 1 state), E5 (+0.123, 3 seeds "below the 5-seed rule"; −0.045) | match; see R-5 (ALG-002 placeholder dropped) |
| G-B7 | §2.4 (78-89 %, 100 %, +0.30 to +0.58; Kaelbling, Littman & Moore 1996 as candidate) | match |
| G-B8 | EVAL_ROOT_CAUSES E6 (0.011 vs 0.105; D 0.441 vs 0.602; 38.3 %) | match |
| G-B10 | §3B.2 (60/60, 450/450; five policies; ≈ 0.904); "a ceiling near 0.9 is not excluded" is verbatim EVAL_ROOT_CAUSES §7 item 6 | match; stale draft text (R-4) |
| G-B11 | §1.7 R-12 (7,188), EVAL_ROOT_CAUSES E3 (+0.009 [−0.044, 0.048], wording verbatim), §3B.5, E4 (0.792) | match |
| G-D1 | §1.8 (Bt, BF, BH inconclusive; 5 seeds; BO only; DR-8) | match |
| G-D3 | §3A (budgets 0-100; last vs emp; D-083, D-086) | match |
| G-D7 | EVAL_ROOT_CAUSES §5 (S1, S2; S3 "changes no conclusion", prior 0.684 / 0.699) | match |

No simulation result is presented as clinical; the rows that carry new numbers say `[SIM]`, cite
the simulator, or state the counterfactual. "Plausible contributor" is used for aliasing and
ensemble averaging, as in §3B.5 and EVAL_ROOT_CAUSES E3/E6; no contributor is called a cause.

**2. FT-3 recomputed.** `experiments/root_causes.py` l.405 takes `accuracy = patient.accuracies[step.decision - 1]`,
where `decision = t` is "the decision taken after set t" (`backend/training/runner.py` l.152,
`model_b_runner.py` l.171) and `accuracies` is appended once per set played and reset per session
(l.269-278). The level is `performance_level(accuracy)` (l.411), LOW iff accuracy < `medium_from` = 0.6
(`backend/core/performance.py` l.50-51, l.66-72; `None` is written as `NONE`, l.473, and no row has it).
So `level` is the accuracy level of the set just played. Every `prior_guarded`/LOW row has `needed = -1`.
Recomputed: easier 8,600, KEEP 698, harder 0, total 9,298 (0.925 / 0.075); limited KEEP 361 of 1,849;
gradually_improving 260 of 1,902 (the two largest KEEP counts and shares). **Exact match.**

**3. Sections 1-4 unchanged apart from placeholders and remaining-work cells.** Confirmed: the only
changed cells are column 8 (evidence) and 9 (remaining work) in section 2 and column 4 (source / evidence)
in section 3, plus line 11 (fill-in date) and lines 64-65 (evidence-term bullets, which referred to the
placeholders). Sections 0 and 6-10 are not published. Section 5 is rewritten, as the Orchestrator stated.
No `[EVIDENCE` marker remains.

**4. Consistency with ALGORITHM_AUDIT.md and FINAL PROJECT.** No contradiction of a number. FINAL PROJECT
l.171 (FR6) asks to "improve future difficulty adaptation decisions"; the row's own evidence shows the
opposite on the simulator, but the status still says "Implemented; Exceeds spec" (R-1). The spec's
rationale for Dyna-Q (l.59, l.63, l.152: planning accelerates learning) is reported against, not
contradicted, by DQ-4 (H0 rejected), which is correct.

**5. Pending decisions.** DR-G1 (M-4, MDP-1), DR-G2 (FT-5, G-A9), DR-G3 (FT-3), DR-G4 (SM-IV), DR-G5
(SM-I), DR-G6 (CH-I) are used as TASK.md records them. D-073 (Proposed, deferred), D-079 (Proposed,
citation to be verified), D-084 (Proposed, deferred to owner), D-086 (Proposed, no default changed) are
cited correctly. D-080 (b) is correct for C-10 but not for C-12 (R-3). DR-G1..DR-G6 and DR-8 are not
defined anywhere in the published document (R-8).

**6. Documentation tests.** `learning/CURRENT_STATE.md` l.173 names `SPEC_IMPLEMENTATION_GAP.md`.

### Acceptance criteria verification (PLAN.md §7)
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 (41 rows) | PASS | M-1..M-5, MDP-1..4, DQ-1..4, FR1-6, NFR1-6, CH-I..IV, SM-I..V, EV-1..2, FT-1..5 present |
| AC-2 (nine columns filled) | PASS | column count unchanged in every row (test) |
| AC-3 (legend statuses) | PASS | unchanged from draft |
| AC-4 (paths resolve; numbers match) | PASS | `test_cited_repository_paths_exist`; table above. The FT-3 CSV is git-ignored (R-9) |
| AC-5 (every issue classified; every ID defined) | FAIL | C-9, C-10, C-12 not in §3 (R-2); DR-G*/DR-8 undefined in the published file (R-8) |
| AC-6 (no clinical claim / invented evidence) | PASS, with R-1 | FR6 status overclaims relative to its own evidence |
| AC-7 (ambiguities) | PASS | S-5, S-12 |
| AC-8 (section 4) | PASS | unchanged |
| AC-9 (section 5) | PASS, with R-5 | rewritten as evidence status; Phase 2 row lists G-B4 but omits DQ-2 |
| AC-10 (workflow sections not copied) | PASS | `test_workflow_sections_not_published` |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `tests/review/test_gap001_independent.py::test_no_placeholder_left` | no `[EVIDENCE` left | pass |
| `::test_workflow_sections_not_published` | AC-10 | pass |
| `::test_sections_1_to_4_unchanged_outside_evidence_cells` | item 3, cell-level | pass |
| `::test_cited_repository_paths_exist` | AC-4 for every backticked path with a slash | pass |
| `::test_ft3_tabulation_matches_csv` | item 2 (skips if the git-ignored CSV is absent) | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
```
FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
1 failed, 2913 passed in 232.23s (0:03:52)
```
The one failure is `AssertionError: ['tests/review/test_gap001_independent.py']`: the porcelain test
requires `learning/CURRENT_STATE.md` to list every untracked file, and my new review test file is not
listed yet. It is not a defect of the gap document. Targeted run
`pytest -q -p no:cacheprovider tests/review/test_gap001_independent.py tests/test_learning_docs.py tests/review/test_edu002_doc001_independent.py tests/review/test_int001_independent.py`:
`1 failed, 220 passed` (the same failure).

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | major | FR6, Status column | "Implemented; Exceeds spec" claims FR6 is met, but FR6 (spec l.171) requires learning that "improve[s] future difficulty adaptation decisions", and the row's own evidence says online learning lowers "appropriate" for every learner and usefulness of Q-Learning is "not shown" | open |
| R-2 | major | §3.1 / §3.4; rows M-4, FR6 | C-9 (implementation bug, fixed, D-087 Proposed), C-10 (implementation bug, open, D-080 (b)) and C-12 (open, labelled PROPOSED IMPROVEMENT in AUDIT §3A.2) are named in section 2 but classified nowhere in section 3 (AC-5); the document's "confirmed bugs" list is therefore incomplete | open |
| R-3 | minor | M-4, Remaining work | "fixes C-10 and C-12 (D-080 (b))": D-080 (b) covers C-10 only; no decision covers C-12 | open |
| R-4 | minor | SM-IV Differences; G-B10 Limitation | stale draft text now contradicted by the filled evidence: "(ALG-003E PLAN §3.3 M2; to be verified)" and "Hypothesised consequences:" although M1/M2 are proved and re-checked | open |
| R-5 | minor | G-B4 Source; DQ-2 Evidence; §5 Phase 2 row | the G-B4 ALG-002 placeholder was replaced without ALG-002 content, yet §5 credits Phase 2 for G-B4; DQ-2's remaining-work cell cites ALG-002 results that its evidence cell does not, and §5 omits DQ-2 | open |
| R-6 | minor | EV-2, Evidence | "planning improves learning on a deterministic MDP only" omits ENV-C (R2, stochastic, switched), where last n50 adapts in 25 vs 360 steps (AUDIT §3A.3) | open |
| R-7 | minor | CH-IV, Evidence | "supplies 64.3 % of advanced's real updates from other profiles" misstates the quantity (share of the real updates at advanced's needed-decision states that come from other profiles) | open |
| R-8 | minor | whole document, §1.4 | DR-G1..DR-G6 and DR-8 are used but defined only in unpublished workflow files (PLAN §6, TASK.md, ALG-001 PLAN) | open |
| R-9 | minor | FT-3, Evidence | the cited CSV is git-ignored; the row does not say how to regenerate it | open |

### Verdict
`CHANGES_REQUIRED`

Every quoted number matches its source and the FT-3 tabulation is exact. Two content problems
block approval: one status claim (R-1) and the missing classification (R-2). R-1 and R-4 change cells
outside the evidence and remaining-work columns. The Orchestrator should record these as deliberate
deviations from the verbatim draft, and `test_sections_1_to_4_unchanged_outside_evidence_cells` must
then be relaxed for exactly those cells in the next review cycle; I own that test.

### Correction instructions (for the Orchestrator, owner of SPEC_IMPLEMENTATION_GAP.md)
1. **R-1, FR6 Status.** Replace `Implemented; Exceeds spec` with
   `Partially implemented (continuous learning implemented; improvement of future adaptation not shown in simulation)`.
   Keep "Exceeds spec" only in the Improvements column. Optionally apply the same qualifier check to M-4
   ("select the most appropriate action").
2. **R-2, classification.** Add to §3.1:
   `G-A12 | ALG-003 C-9: a stored agent with a non-finite Q value or an invalid model row was accepted; the session threw and the document was overwritten | FR6, NFR6 | **Fixed** (D-087, Proposed) | ALGORITHM_AUDIT.md §3A.2; docs/tests/persistence.test.mjs P-8`
   and
   `G-A13 | ALG-003 C-10: a stored Q of the wrong length silently falls back to the prior and the document is overwritten at session end | FR6, M-4 | **Open** (D-080 (b), Proposed) | ALGORITHM_AUDIT.md §3A.2, §3A.5`.
   Add C-12 to §3.4 as
   `G-D10 | ALG-003 C-12: capture the uid at session start so an auth change that is not a logout cannot write into another patient's documents (not shown to be unreachable; not reproduced in a browser) | FR6, NFR6 | open; no decision recorded`.
   In M-4 and FR6 refer to G-A13 / G-D10 next to C-10 / C-12.
3. **R-3, M-4 Remaining work.** Change `fixes C-10 and C-12 (D-080 (b))` to
   `fix C-10 (D-080 (b)) and C-12 (no decision recorded yet)`.
4. **R-4.** SM-IV Differences: change `(ALG-003E PLAN §3.3 M2; to be verified)` to
   `(proposition M2, proved and re-checked; ALGORITHM_AUDIT.md §3B.2)`. G-B10 Limitation: change
   `Hypothesised consequences:` to `Consequences (M1, M2, proved):`.
5. **R-5.** G-B4 Source: add `ALG-002 F2-4: at the state-27 tie, frozen evaluation picks the lowest index and the app picks at random (ALGORITHM_AUDIT.md §2.8)`.
   Alternatively, remove G-B4 from the §5 Phase 2 row. DQ-2 Evidence: add
   `ALG-002 (ALGORITHM_AUDIT.md §2.7): specification value, horizon about 10 decisions (about 2.5 sessions under D-052); γ = 0.99 worse on at least one metric in the 3-seed screen`,
   and add DQ-2 to the §5 Phase 2 row.
6. **R-6, EV-2.** Change `planning improves learning on a deterministic MDP only` to
   `planning improves learning on the deterministic reference MDP and speeds adaptation after a change on ENV-C, but is not shown on the simulator`.
7. **R-7, CH-IV.** Change `the shared state supplies 64.3 % of advanced's real updates from other profiles` to
   `at the states where advanced makes needed decisions, other profiles provide 64.3 % of the real updates (decision-weighted; 74.6 % pooled)`.
8. **R-8.** Add a bullet to §1.4 "Evidence terms":
   `DR-G1..DR-G7 are the GAP-001 owner/advisor questions (workflow/tasks/GAP-001/TASK.md approvals log); DR-8 is the ALG-001 academic decision on adopting a state representation (workflow/tasks/ALG-001/PLAN.md).`
9. **R-9, FT-3.** After the CSV name, add `(git-ignored; regenerated by .venv\Scripts\python.exe -m experiments.root_causes)`.
10. **Housekeeping (not a document finding).** Add `tests/review/test_gap001_independent.py` and
    `workflow/tasks/GAP-001/REVIEW.md` (if required by the porcelain test) to `learning/CURRENT_STATE.md`
    so that `test_current_state_porcelain_list_matches_git_except_new_review_files` passes again.

## Cycle 2: 2026-12-24

### Scope reviewed
- `SPEC_IMPLEMENTATION_GAP.md` after the Orchestrator's Cycle 1 corrections; the approvals-log entry of
  2026-12-24 in `workflow/tasks/GAP-001/TASK.md` (l.54), which records the deliberate deviations (R-1, R-2 new
  rows, R-4, R-8); `learning/CURRENT_STATE.md` (housekeeping).
- Method: a difflib alignment of the draft (PLAN.md l.45-336) against the published sections 1-4. The only
  differences are the Cycle 1 evidence/remaining-work cells, plus these changes: FR6 column 5 (Status),
  SM-IV column 7, G-B10 column 2, four inserted lines (the §1.4 DR bullet and rows G-A12, G-A13, G-D10), and
  lines 11/64/65. Nothing else changed.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1..AC-4, AC-6..AC-10 | PASS | unchanged from Cycle 1; FR6 overclaim removed (R-1); path and FT-3 tests pass |
| AC-5 | PASS | C-9, C-10, C-12 now classified (G-A12, G-A13, G-D10); DR-G1..DR-G7 and DR-8 defined in §1.4 |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `test_gap001_independent.py::test_sections_1_to_4_unchanged_outside_evidence_cells` (updated) | now allows exactly the recorded deviations: FR6 col 5, SM-IV col 7, G-B10 col 2, and the four inserted lines identified by their prefixes; fails on any other change | pass |
| `::test_cycle1_corrections_present` (new) | each R-1..R-9 fragment is present; the stale "to be verified)" in SM-IV and "fixes C-10 and C-12 (D-080 (b))" are gone; the §5 Phase 2 row lists DQ-2 and G-B4 | pass |
| the other four tests from Cycle 1 | unchanged | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
```
2915 passed in 181.59s (0:03:01)
```
`tests/review/test_gap001_independent.py` alone: `6 passed in 0.07s`. The porcelain/CURRENT_STATE test now passes.
Pyright follow-up: the `sorted(..., key=keep_share.get)` call at l.143 of my test caused 2 reportCallIssue errors. I replaced it with `key=lambda p: keep_share[p]` (no `# type: ignore`). `.venv/Scripts/pyright` now reports `10 errors`, the baseline count; the file itself has `0 errors`. The re-run gives `6 passed in 0.08s`.

### Findings
None new.

### Earlier findings
| ID | Status now | Evidence |
|----|-----------|----------|
| R-1 | resolved | FR6 Status = "Partially implemented (continuous learning implemented; improvement of future adaptation not shown in simulation)"; "Exceeds spec" kept in the Improvements column; deviation recorded in TASK.md l.54 |
| R-2 | resolved | G-A12 (C-9, Fixed, D-087 Proposed) and G-A13 (C-10, Open, D-080 (b) Proposed) in §3.1; G-D10 (C-12, open, no decision) in §3.4. M-4 and FR6 cite them. The labels match `ALGORITHM_AUDIT.md` §3A.2 and `docs/DECISIONS.md` D-080/D-087 |
| R-3 | resolved | M-4: "fix C-10 (G-A13; D-080 (b)) and C-12 (G-D10; no decision recorded yet)" |
| R-4 | resolved | SM-IV: "(proposition M2, proved and re-checked; `ALGORITHM_AUDIT.md` §3B.2)"; G-B10: "Consequences (M1, M2, proved):" |
| R-5 | resolved | G-B4 cites F2-4 (§2.8), which matches the audit; DQ-2 evidence cites §2.7 (horizon about 10 decisions, about 2.5 sessions; γ = 0.99 worse on at least one metric), which matches the audit; DQ-2 is in the §5 Phase 2 row |
| R-6 | resolved | EV-2 wording as instructed; it matches §3A.3 ENV-C |
| R-7 | resolved | CH-IV: "64.3 % … (decision-weighted; 74.6 % pooled)", which matches EVALUATION_ROOT_CAUSES E3 |
| R-8 | resolved | §1.4 bullet defines DR-G1..DR-G7 (TASK.md) and DR-8 (ALG-001 PLAN.md l.810) |
| R-9 | resolved | FT-3 states that the CSV is git-ignored and how to regenerate it |

### Verdict
`APPROVED`
