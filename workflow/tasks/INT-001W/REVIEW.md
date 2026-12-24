# INT-001W: Review

Author: Reviewer

## Cycle 1: 2026-12-20

### Scope reviewed
- Diff against `main` (`0f1b6f4`): `git diff main -- docs/js docs/sw.js docs/tests` (6 files, +248/-71) plus
  the untracked `docs/js/session.js`. Read in full: `session.js`, the `main.js` diff and the surrounding
  wiring (`beginSession`, `prepareLearner`, `pauseSession`, visibility handler, `btn-end-confirm`,
  `resumeFromPause`, `stopAll`, `startSet`, `endSet`, `showRest`, `resumeAfterRest`, `btn-skip`/`btn-finish`,
  `finishSession`), `progress.js`, `decisions.js`, `export.js`, `sw.js`, the 12 new tests in
  `docs/tests/logic.test.mjs`, `learner.js` (`makeAgent`, `SessionLearner`, `observationOf`), `data.js`
  (`loadAgent`), every `innerHTML` sink in `docs/js`.
- Inputs: INT-001W/TASK.md, INT-001/TASK.md "Audit triage", AUD-001/REVIEW.md (F-01, F-02, F-03, S-01,
  S-04), INT-001W/IMPLEMENTATION.md Cycle 1, DECISIONS D-047 (item 4), D-059, D-060, D-061.
- Layout: `git diff main --stat -- docs/index.html docs/css docs/manifest.json docs/img firestore.rules`
  is empty. The HTML templates in `progress.js` / `decisions.js` keep the same structure and classes; only
  the interpolated values changed. Visual design unchanged.
- Scope: only files owned by INT-001W changed in `docs/js`, `docs/sw.js`, `docs/tests`. `docs/README.md`
  (listed as stale by the Developer) has since been updated in the working tree (75 tests, `session.js`
  line), so that note is resolved.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| F-01 fixed at root cause, regression test | PASS | `session.js:73-92` closes a full unclosed set with `closeSet` before the quit; quit only if `sets.length < setsPerSession`; all learning in try/catch. `main.js` `finishSession` calls `endSessionEarly` before the `sets.length === 0` check; `pauseSession` and `btn-end-confirm` use `savedSetCount`. AUD-001 reproduction rerun: the main-code path throws `/earlyTermination/`, `endSessionEarly` gives `learningError=null`, 2 sets saved, log `CONTINUE, PATIENT_QUIT` (review test "F-01 AUD-001 reproduction"). Every position k=1..5, Dyna-Q and rule baseline: set saved, quit recorded only for k<5, SESSION_COMPLETED for k=5 (review test). |
| `closeSet` behaviour-identical to main's `endSet` | PASS | Review test compares `closeSet` with a literal copy of main's `endSet` body over 60 seeded Dyna-Q sessions (result, before, decision, `sets`, `decisions`, `difficulty`, `learner.log`, full agent JSON) and 40 rule-baseline sessions: identical. `endSet` in `main.js` keeps the same `finishSession()` / `showRest(result, before, decision)` calls. |
| Partial set / rest-screen quit unchanged | PASS | Review test: for a partial set or a closed set (rest screen), `endSessionEarly` gives the same log, Q-table, sets and decisions as main's `finishSession` quit branch (40 seeds). |
| F-02 no phantom miss | PASS (logic) / NOT VERIFIED (device) | `RestCountdown.tick(hidden)` never returns true while hidden and needs exactly `REST_SEC` visible ticks, the same as the old `left--` timer (200 seeded random hidden/visible sequences). Wiring `countdown.tick(document.hidden)` in `showRest` confirmed by reading and by a static check. If the page hides after the set starts, the existing `CAMERA_MODES` pause covers it and `resumeFromPause` restarts the target. Not run on a phone. |
| F-03 escaped / coerced in progress.js, decisions.js and every other sink | PASS | AUD-001 reproduction rerun: `progress view contains raw tag: false count 0`, `decisions view contains raw tag: false`. Review fuzz: 12 payload kinds (tags, attribute break-outs, objects with `toString`, arrays, numeric strings, NaN/Infinity, null) in every top-level, `setResults` and `decisions` field, plus non-array lists: no raw tag, no attribute break-out in either view (over 200 cases). Other `innerHTML` sinks in `main.js` read: patient list escaped; `pd-level`/arm cards via `normalizeState`; `armSegmented` sides limited to the `SIDES` constant; the rest are static or local session data. Valid data renders byte-identically to main (30 random histories, progress, decisions and CSV compared with main's modules). |
| S-01 checked and fixed | PASS | Confirmed by reading: `data.loadAgent` (`data.js:132-135`) lets read errors propagate; main caught them as "no agent". Now `loadSavedAgent` separates `loadFailed` from `null`; `agentToSave` returns null after a failed read, and the agent JSON when there is no saved agent (new patient). `data.saveAgent` is called once in `main.js`, only with `agentToSave(ses)`. Review test covers async reject, sync throw, null and a stored object. End-to-end Firestore failure NOT VERIFIED (no Firebase). |
| S-04 formula cells neutralised, numbers kept | PASS | `export.js` `cell`: `'` added before text starting with `= + - @ \t \r`, then RFC 4180 quoting. Review test parses the CSV: each prefix gets `'`, negative numbers (`-5.3`, `-3.6`, `-0.5`) stay unprefixed, ordinary text (`Dana Levi`, `a = b`) unchanged, column count unchanged. |
| SW cache bumped, list complete | PASS | `APP_CACHE` `smartphysio-app-v3`; review test: every file under `docs/js` (recursive) is in `APP_FILES` and every entry exists. HTTP: `python -m http.server 8813 --bind 127.0.0.1 --directory docs`, curl of every `APP_FILES` entry plus `sw.js`: `checked 33 failed 0`, `session.js 200 application/javascript`. Server PID 18436 stopped with `taskkill //PID 18436 //F`; next curl `000`, `no listener`. |
| `node docs/tests/logic.test.mjs` | PASS | `All 75 tests passed ✔` (node v24.16.0). |
| `pytest tests/test_web_model_export.py` | PASS | `3 passed in 0.28s`. |
| New tests fail on main's code | PASS | Scratch copies in `C:\Users\amitr\AppData\Local\Temp\claude\s\599804019705\scratchpad\int001w_review\`. `logic.test.mjs` with main's `progress.js`: `AssertionError: progress view contains raw markup`; with main's `decisions.js`: `decisions view contains raw markup`; with main's `export.js`: fails on the S-04 row `"=HYPERLINK(""http://x"")",…,@SUM(A1),"+1, -1",…`. Review script against main's `docs/js`: `1 passed, 1 skipped, 15 failed` (session.js missing, F-03 `progress sets: raw tag`, S-04 `"="`, SW cache name still v2). |
| main.js wiring / imports | PASS | `node --check main.js` and `session.js` OK. Review test: every named import in `main.js` is exported by its module; the removed imports (`decide`, `observationOf`, `setQuality`) are not used; `state.setStats = null` is set before the new session object in `beginSession`. `stopAll` does not touch `setStats`, so reading it after `stopAll()` in `finishSession` is the same as main reading it before. |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| `tests/review/int001w_web.test.mjs` (17 checks) | closeSet vs main endSet (Dyna-Q and rule), F-01 reproduction and k=1..5, partial/rest-quit equivalence with main, learner errors contained, savedSetCount edges, RestCountdown property and wiring, F-03 field fuzz and sink count, S-01 load/save rules and wiring, S-04 CSV parse, SW completeness, main.js imports and state reset, byte equality of valid rendering with main (only when `INT001W_MAIN_DIR` is set) | `16 passed, 1 skipped, 0 failed`; with `INT001W_MAIN_DIR` set to the main copy: `17 passed, 0 skipped, 0 failed` |
| `tests/review/test_int001w_independent.py` | pytest wrapper that runs the node script (skips if node is missing) | `1 passed in 0.83s` |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
```
FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
1 failed, 2357 passed in 592.73s (0:09:52)
```
The failure lists exactly `['tests/review/int001w_web.test.mjs', 'tests/review/test_int001w_independent.py']`:
my two new untracked review files are not yet named in `learning/CURRENT_STATE.md`. This is workspace
state, not an INT-001W code defect (see R-4). Also run: `node docs/tests/logic.test.mjs` → 75 passed;
`pytest -q -p no:cacheprovider tests/test_web_model_export.py` → 3 passed.

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor (pre-existing, non-blocking) | `docs/js/learner.js:78-83` with `main.js` `finishSession` | A stored agent that is read but has the wrong shape (corrupt or older model) still falls back to the prior and is overwritten at the end of the session. Different from S-01 (read failure); the overwritten copy cannot be used by the app, but it is lost. Reasonable as a migration path; needs an owner decision or a known-issue entry. | open (owner decision) |
| R-2 | minor (robustness, out of triaged scope) | `docs/js/export.js` `sessionsCsv` (`(s.setResults \|\| []).forEach`) | A stored session whose `setResults` is not an array makes the CSV export throw a TypeError. Not an injection issue; the views already handle it (`list()` in decisions.js). | open (follow-up) |
| R-3 | info | `session.js` `endSessionEarly` vs D-047 item 4 | After an early End with a full unclosed set, the decision made when that set closes is saved and sets the next session's level. D-047.4 does not say this, but it matches main's rest-screen Finish and `resumeFromPause` → `endSet`. Accepted; should be noted in `docs/DECISIONS.md` (not owned by INT-001W). | open (documentation, INT-001/Orchestrator) |
| R-4 | info | `learning/CURRENT_STATE.md` | Full suite: 1 failure, the porcelain test, caused only by the two new review files. INT-001 must list `tests/review/int001w_web.test.mjs` and `tests/review/test_int001w_independent.py` in CURRENT_STATE.md (or the Orchestrator accounts for it when closing INT-001). | open (INT-001) |
| R-5 | info | `firestore.rules:221` | The optional type checks on session `create` (AUD-001 F-03) were not added; outside INT-001W's files. The client-side fix is complete by itself. | open (optional) |

### Earlier findings (cycle > 1)
n/a (Cycle 1).

### Verdict
`APPROVED`

R-1 to R-5 do not block: every acceptance criterion passes, and none of these findings is a defect introduced or left unfixed by INT-001W's triaged scope. R-4 must be handled before INT-001 is closed.

### Correction instructions for the Developer (if CHANGES_REQUIRED)
None.

### Human input needed (if BLOCKED)
- n/a. The project owner should decide on R-1 (keep overwriting wrong-shape stored agents, or keep them)
  and record R-3 in DECISIONS.md.
