# EDU-002: Review

Author: Reviewer

## Cycle 1: 2026-12-05

### Scope reviewed
- Learning files: `learning/` (13 files; `MORNING_REPORT.md` out of scope), `START_HERE.md`, `CODE_WALKTHROUGH.md`, `HANDS_ON_GUIDE.md`, `EXPERIMENTS_GUIDE.md` (new) and the 7 expanded files.
- Tests: `tests/test_learning_docs.py` (read in full, 1114 lines), `tests/test_learning_examples.py` (read the W-1..W-6 part).
- Sources checked: `backend/**`, `experiments/*.py`, `docs/EXPERIMENTS.md`, `docs/DECISIONS.md`, `docs/ADVISOR_QUESTIONS.md`, `workflow/tasks/*`, `git show 0c7b9c8:learning/<file>`, `git log --all`, `git status --porcelain`.
- Not reviewed here: DEVELOPMENT_JOURNAL and CURRENT_STATE (DOC-001 review).

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 Files | PASS | All 13 files exist (`test_required_files_exist`, empty `PENDING_FILES`). `git diff --quiet -- learning/MORNING_REPORT.md` succeeds. `git diff --quiet -- backend/` and `CLAUDE.md` differ, but the diffs pre-date this task: no file under `backend/` or `experiments/` is newer than the DEV-008 REVIEW.md (`find ... -newer`), and CLAUDE.md was last written 08:32 (Orchestrator). `README.md` and `docs/ROADMAP.md` diffs are the RD-4 status/layout edits plus the DEV-006/DEV-008 command additions that those tasks' IMPLEMENTATION.md list (`DEV-006 IMPLEMENTATION.md:25`, `DEV-008 IMPLEMENTATION.md:26`). |
| AC-2 Preservation | PASS | Every `##` heading of `git show 0c7b9c8:learning/<file>` is present in all 7 files, except one documented relabel (ALGORITHM_GUIDE `## 5. אינטואיציה ל-Q-Learning ול-Dyna-Q` lost its `[עתידי]` tag, now `[מימוש]`; the title is intact). Line counts: 133->170, 218->457, 169->303, 108->224, 120->369, 93->161, 92->147 (none shorter). Independent test `test_original_headings_preserved_and_file_not_shorter` passes for all 7. |
| AC-3 Outdated content | PASS | `grep -n 855` in SYSTEM_OVERVIEW and CODE_MAP: no match. 59 `(עודכן ב-EDU-002)` markers. `test_implemented_terms_are_not_future` passes over ALGORITHM_GUIDE, SYSTEM_OVERVIEW, GLOSSARY. |
| AC-4 CODE_WALKTHROUGH | PASS | 14 `## שלב N:` headings in order, overview sequence diagram, "מה לא קורה בקוד" section; `test_code_walkthrough_has_fourteen_steps` passes. I read steps 5, 6, 12, 13, 14: input/output and hand-off sentences are present and the numbers are real (see sampled claims). |
| AC-5 Symbols | PASS | Independent test imports 40 randomly sampled distinct `path::symbol` references (seed fixed) and resolves each with `importlib`/`getattr`: all resolve. Developer's `test_symbol_references_exist` passes for all files. |
| AC-6 Excerpts | PASS | `test_source_excerpts_match_code` passes. 18 excerpts in CODE_WALKTHROUGH (>=14), 9 in ALGORITHM_GUIDE (>=6). Independent test tampers with a real excerpt in memory and the check fails. Limitation noted in R-3. |
| AC-7 HANDS_ON | PASS | 12 exercises, 7 labels in order (test). Topic table covers the 9 topics. IMPLEMENTATION.md records command, exit code, time and quoted output per exercise. No exercise edits `backend/**`. I saved 6 snippets as files and ran them from the scratchpad (outside the project) with `PYTHONPATH=.`: ex01, ex04, ex05, ex06, ex07, ex09 all exit 0 and print exactly the guide's quoted lines (e.g. ex01 `standard ... states = 60 ... [(4, 8), (5, 24), (6, 22), (7, 6)]`; ex04 `CONTINUE = 3.3750 PATIENT_QUIT = -2.8750`; ex05 `alpha = 1.0: Q[29, 1] = 3.375`, `max = 22.866`; ex07 `final epsilon = 0.8971 ... real steps = 249`; ex09 `InvalidActionError: action INCREASE_ANGLE is invalid in state (4, 2, 3): level out of bounds`). CLI re-runs: `train_agent --agent q-learning --profile limited --episodes 100 --seed 2026` (real steps 249, 0.44 s); `dyna-q --planning-steps 5` (268 steps, 1340 planning updates, min -3.641 max 10.595) and `100` (260, 26000, max 38.326); `--safety level-range --mask valid` (44 overrides). All match. `git check-ignore -v results/hands_on/x.py` confirms the folder is ignored; `git status --porcelain` was 66 entries before and after (my own added test file makes it 67). Process caveat of the developer (stdin runs) is resolved by my file-based runs. |
| AC-8 ALGORITHM_GUIDE | PASS | `test_algorithm_guide_covers_twelve_topics` passes. W-2, W-4, W-5 recomputed by hand in `test_w2_reward_by_hand_is_quoted_in_the_guide` and `test_w4_and_w5_by_hand`: 3.375, 4.375, -2.875, 0.3375, 0.680625, 0.64125 = (1-0.9^2)*3.375, all as quoted. State indices 29/41/33/59 follow (a*3+z)*4+r. |
| AC-9 DATA_FLOW | PASS | `test_data_flow_has_seven_diagrams`, `test_df1_edges_match_the_real_imports_and_the_forbidden_list`, `test_df2_marks_every_unimplemented_component_as_future` pass. I read DF-1..DF-3 and the legend: implemented and `future` components are separated; "not rendered" stated. |
| AC-10 Mermaid | PASS (structural only) | No renderer available to me either (`mmdc` not installed; nothing installed). 17 blocks in `learning/` all pass the validator; negative controls exist (14 bad samples, each must be rejected). My test mutates every real block (drop one quote; drop the header) and the validator rejects every mutation. I also scanned all blocks for risky characters (`#` outside colours, `;`, backslash, HTML tags, `&`): none. By reading, I found no unquoted brackets inside labels. DATA_FLOW.md (line 225), CODE_WALKTHROUGH.md (after the diagram), `tests/test_learning_docs.py` docstring and EDU-002 IMPLEMENTATION.md state that rendering was not performed and ask for an owner preview. |
| AC-11 DEFENSE_QUESTIONS | PASS | Questions 1-36 numbered continuously; 14 new; the section ז table maps all 11 topics to a new question; each new answer has a status label and a citation (tests pass). Non-vacuity: my test deletes a topic row and repoints a row to an old question; the helper detects both. Numbers of Q23, Q24, Q28, Q30, Q31, Q34, Q35, Q36 all verified against `docs/EXPERIMENTS.md` (see below). H1 not robust, H3 mixed, easy-bias, Q-levels not comparable and "no clinical effectiveness" are all stated, not softened. |
| AC-12 EXPERIMENTS_GUIDE | PASS | Sections 1-6, "לא קליני" caveat and "reward גבוה אינו הוכחה" present; number test passes with >= 30 numbers checked verbatim against `docs/EXPERIMENTS.md`; the test has a negative control (`test_number_check_is_not_vacuous`). |
| AC-13 START_HERE | PASS | Legend (all 8 labels), 3 reading paths, links to every `learning/*.md` and `../workflow/STATUS.md`, three commands. Independent test breaks one link in memory and the check fails. |
| AC-14 Status honesty | PASS | `test_no_approved_claim_for_proposals` passes for all files with a negative control; my test injects "D-036 מאושר" and "D-041 was Approved" and both are flagged. Banner or START_HERE link in every file. DESIGN_DECISIONS section 12 states that no parameter was approved and who would have to approve it; D-033..D-044 each carry "Proposed" and their rationale matches `docs/DECISIONS.md` (D-044 compared line by line, D-041/D-042 compared with EXPERIMENTS.md section 4). Open items Q-6, Q-16, A-1, A-3, A-5, A-6, A-7 are described as open. No [SIM] value is called clinical. |
| AC-15 Privacy | PASS | Grep of `learning/*.md` (MORNING_REPORT excluded), `README.md`, `docs/ROADMAP.md`, `tests/test_learning_*.py` for absolute paths, cloud-folder name, e-mail pattern: none. Name check: the git author names and e-mail parts (read at run time by the independent test, never written to a file), the advisor name from `docs/ADVISOR_QUESTIONS.md` and the Hebrew forms of the owner and partner first names: no whole-word match (the only substring hits were inside ordinary Hebrew words such as "נשענת", "טענת"). |
| AC-16 Tests | PASS | Full suite `1745 passed` (1722 plus my 23); `requirements.txt` and `pyproject.toml` have no diff. |
| AC-17 Size | PASS | START_HERE 79 (target 80-130, one below), DEFENSE_QUESTIONS 161 (200-280 minus 30 % = 140, inside), DESIGN_DECISIONS 224, GLOSSARY 147; deviation justified in IMPLEMENTATION.md. |

### Sampled accuracy checks (>= 15 claims, all found in their sources)
1. Q23: `dyna_q_n100` supported under the default reward, 4 of 6 positive, none negative; n=5, n=20 inconclusive; challenge: all three inconclusive. Source `EXPERIMENTS.md` 8.6 verdict table (lines 647-648) and section 9.1. Correct. Minor over-generalisation: see R-1.
2. Q24: `np.full((60, 7), Q0)` = 420 entries; Q-Learning greedy path stays at KEEP in 9 or 10 of 10 replicates in 5 of 6 profiles (`EXPERIMENTS.md` 8.3 and 9.3). Correct. Model B state count 180 and 1620 entries: D-033 alternative B in `DECISIONS.md` (180 states, 9 actions, 1620). Correct.
3. Q26: 44 overrides with `--mask valid` and the level-range gate. I ran the command: `overrides by the safety gate = 44`. Correct.
4. Q27/exercise 8: planning updates 0, 1340, 26000. I ran n=5 and n=100: 1340 and 26000. Correct.
5. Q28: `fixed_easiest` discounted return 14.206, highest of all methods (`EXPERIMENTS.md` 8.2 table). Correct. W-4 first step 0.3375. Correct.
6. Q30: modal-path share 0.1-0.3 for n=20 and 100 versus 0.6-1.0 for Q-Learning (`EXPERIMENTS.md` 8.3 text). Correct. The `(1-alpha)^k` expression is the correct algebra of k updates toward a fixed target. The all-outcomes model is opt-in and not in the default run (`EXPERIMENTS.md` section 4 table). Correct.
7. Q31: H3 mixed or inconclusive for 8 of 8 overall verdicts; about one percentage point of completion in some "better" cells (`EXPERIMENTS.md` 8.6 and 9.5). Correct.
8. Q34/Q36: H2 supported for n20 and n100 only and confounded; Q fixed point about 39 versus about 13.3 (`EXPERIMENTS.md` section 10 caveat 5). Correct.
9. Q35: 252.9 s, one run, hypotheses pre-registered (`EXPERIMENTS.md` line 38 and section 6). Correct. `experiments/analysis.py::paired_verdict` exists (line 346); D-042 is "Metrics, statistics and verdict rules". Correct.
10. Q29: `action_mask` exists (`backend/rl/spaces.py:47`), `InvalidActionError` message verified by running ex09.
11. CODE_WALKTHROUGH step 14: epsilon after 3 successful sessions 0.9 * 0.9999^3 = 0.8997300269991 (recomputed). Correct. Step 13 table rows sum to 15.3927 against the quoted 15.3926 (rounding of unrounded rewards; the test file asserts the exact values).
12. CODE_WALKTHROUGH "no safety stop rule": `safety_stop_rule` is a hook with default `None` (`backend/training/runner.py:274,309`). Correct.
13. DATA_FLOW DF-1: edges equal the actual package imports (test) and respect `FORBIDDEN_IMPORTS`.
14. DESIGN_DECISIONS D-044: rationale (arbitrary demo range excludes the hardest reference state, truncates easy axes, hides the drift H2 asks about) matches `DECISIONS.md:469-477`. Correct.
15. DESIGN_DECISIONS section 12 question IDs (A-1, A-5, A-6, A-7, A-13, P-1, P-5, P-16, Q-7) all exist in `docs/ADVISOR_QUESTIONS.md` / `docs/MDP_DESIGN.md` with the quoted subject.
16. HANDS_ON exercise 8: "fixed point about 39 (r_bar/(1-gamma))" with `derived` marked, and the real value about 13.3: matches RESEARCH_NOTES 10.3 as cited by EXPERIMENTS.md caveat 5.
No invented function, number, date, rationale or approval found.

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `tests/review/test_edu002_doc001_independent.py::test_w2_reward_by_hand_is_quoted_in_the_guide`, `test_w4_and_w5_by_hand`, `test_state_index_formula_matches_documented_indices` | Recompute W-1, W-2, W-4, W-5 from plain arithmetic, compare with the guide | pass |
| `test_random_symbol_sample_resolves_by_import` | 40 random `path::symbol` references resolved by import, not by the developer's ast helper | pass |
| `test_defense_topic_table_detects_a_missing_row`, `test_start_here_link_check_detects_a_missing_link`, `test_legend_check_detects_a_missing_label` | Mutation controls on the new call 3b tests | pass (each mutation is detected) |
| `test_mermaid_validator_rejects_mutated_real_diagrams` | Mutate all real diagrams; validator must fail | pass |
| `test_excerpt_check_detects_an_altered_real_excerpt`, `test_approval_rule_detects_an_injected_claim`, `test_code_map_count_check_would_detect_drift` | Mutation controls for the excerpt, approval and CODE_MAP count checks | pass |
| `test_original_headings_preserved_and_file_not_shorter[7 files]` | Preservation against `git show 0c7b9c8:` | pass |
| `test_no_git_author_names_or_emails_in_public_files` | Names/e-mails from git absent in learning/, README, ROADMAP (names read at run time) | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
1745 passed in 30.34s
```
Before adding my file: `1722 passed in 27.66s`. My file alone: `23 passed in 0.78s`. Warnings are errors; none raised.

### Review of the shell-append process breach (orchestrator note 2)
The developer appended 5 test functions to `tests/test_learning_docs.py` with a shell heredoc. I read lines 977-1114 in full. All regexes and escapes are as intended: `STATUS_MARKER_RE` (raw string, literal backticks and brackets escaped correctly), `CITATION_RE`, `topic_rows` cell splitting, the `\| \`(tests/[\w/]+\.py)\` \((\d+)\)` pattern of the CODE_MAP count test (it finds >= 20 rows; guarded against vacuity by an `assert len(rows) >= 20`), the START_HERE path regex `^\*\*\([אבג]\)`, and `CURRENT_STATE_SECTIONS` titles. There are no stray backslash or encoding defects, no NUL or CR. My mutation tests show each new check can fail. The functional content is correct, so there is no content defect. The breach itself is a real rule violation (developer instructions forbid Bash file writes; the hook cannot see it), and it was disclosed honestly in IMPLEMENTATION.md. Severity: minor (process). No rework of the file is required.

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `learning/DEFENSE_QUESTIONS.md` Q23 ("אצל `limited` התכנון דווקא מוריד את ה-AUC") | Unqualified. `EXPERIMENTS.md` 8.6 shows `limited` significantly negative only for `dyna_q_n5` and `dyna_q_n20` (default and challenge); for `dyna_q_n100` it is inconclusive (-0.253 [-0.602, +0.048]). The sentence should name n = 5 and n = 20. Not misleading about the main conclusion. | open (non-blocking) |
| R-2 | minor (process) | `tests/test_learning_docs.py` lines 977-1114, IMPLEMENTATION.md call 3b | Five test functions appended through a Bash heredoc, against the "no Bash file writes" rule. Content verified correct (see above); disclosed by the developer. | open (recorded, no rework needed) |
| R-3 | minor | `tests/test_learning_docs.py::excerpt_problems`, `test_journal_dates_have_sources` | `# source:` check tests that each stripped line occurs somewhere in the cited file (set membership), not that lines are contiguous or in order; the journal date check accepts a date that occurs anywhere in the corpus. Weak but real checks (my tamper test fails as intended). Suggest a note in a later task; no action required now. | open (non-blocking) |
| R-4 | note | `learning/HANDS_ON_GUIDE.md`, EDU-002 IMPLEMENTATION | Developer ran snippets via stdin. I saved and ran 6 of them from files and compared; identical. Resolved by this review. | resolved |
| R-5 | note | all Mermaid blocks | Not rendered (no `mmdc`; nothing installed by me). 17 blocks pass a structural validator only. The owner preview remains necessary and is stated in the documents. | open (owner action) |

### Verdict
`APPROVED`

All 17 acceptance criteria pass; no blocking finding. R-1 and R-3 are optional wording or test-strength improvements; R-2 is a recorded process breach without content defect.

### Correction instructions for the Developer
None required. Optional (non-blocking): R-1, change Q23 to "אצל `limited` תכנון עם n = 5 ו-n = 20 מוריד את ה-AUC, ועם n = 100 התוצאה לא חד-משמעית". If this is edited, rerun `tests/test_learning_docs.py`.
