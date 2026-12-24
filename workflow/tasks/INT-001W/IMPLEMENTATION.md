# INT-001W: Implementation Report

Author: Developer

## Cycle 1: 2026-12-20

Scope: AUD-001 F-01, F-02, F-03, S-01 and S-04, as triaged in `INT-001/TASK.md` ("Audit triage").
Only `docs/js/**`, `docs/sw.js`, `docs/tests/**` and this report were edited. No layout, CSS, Markdown,
backend, model or golden files were touched. No dependencies were added, there is no build step, and no
clinical values were added. Git was used read-only.

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `docs/js/session.js` (new) | Pure, DOM-free session bookkeeping: `setResultOf`, `isFullUnclosedSet`, `savedSetCount`, `closeSet`, `endSessionEarly`, `RestCountdown`, `loadSavedAgent`, `agentToSave` | Moves the logic behind F-01, F-02 and S-01 into a module that node can test. `closeSet` is the old body of `endSet`, unchanged in behaviour |
| `docs/js/main.js` | `endSet` calls `closeSet`. `finishSession({quit})` calls `endSessionEarly` before it counts sets, and learning errors are caught and logged, so the session is still saved. `pauseSession` and the `btn-end-confirm` handler count a full set that is not yet closed (`savedSetCount`). The rest timer uses `RestCountdown.tick(document.hidden)`. `prepareLearner` returns `{learner, agentLoadFailed}` through `loadSavedAgent`. `finishSession` saves the agent only if `agentToSave(ses)` is not null. `beginSession` resets `state.setStats = null`. Unused imports removed (`decide`, `observationOf`, `setQuality`) | F-01, F-02, S-01 |
| `docs/js/progress.js` | Adds `esc`, `num` (finite numbers only), `shown` ("–" when a value is not a finite number) and a guarded `pct`. Every stored field written into HTML now goes through them: `date` (escaped), `durationSec`, `sets`, `level`, `maxAngle`, `successRate`, the gain, the average and the chart points (non-numeric points are dropped; no points means no chart) | F-03 |
| `docs/js/decisions.js` | Adds `num` and `list` (arrays only). `sessionRows` turns `hits`, `reps` and `quality` into finite numbers or `null`, and ignores `setResults` or `decisions` that are not arrays. The HTML shows `null` counts as "–" | F-03 (`hits`/`reps` were not escaped) |
| `docs/js/export.js` | `cell()` puts `'` in front of a non-number cell that starts with `=`, `+`, `-`, `@`, a tab or CR. It does this before CSV quoting. Numbers are never changed | S-04 |
| `docs/sw.js` | `APP_CACHE` `smartphysio-app-v2` → `-v3`; `./js/session.js` added to `APP_FILES` | Installed PWAs replace the cached app files; the new module is cached for offline use |
| `docs/tests/logic.test.mjs` | 12 new tests (63 → 75) that import the real modules | Regression tests for each finding |

### Finding → fix mapping
| Finding | Root cause (confirmed by reading the code) | Fix |
|---------|--------------------------------------------|-----|
| F-01 | `finishSession({quit:true})` treated a set with `done === target` that had not yet run `endSet` (still waiting for the arm to be lowered) as a partial set. `observationOf(quit:true)` then gives `earlyTermination=false`, and `rewardForStep(PATIENT_QUIT)` throws after `stopAll()`, so nothing was saved. In addition, if the first set was in that state, `btn-end-confirm` saw `sets.length === 0` and discarded it | `endSessionEarly` first closes a full but unclosed set with `closeSet`. That is the same bookkeeping as `endSet`, including `learner.afterSet` with CONTINUE, or SESSION_COMPLETED after set 5. Then, only if sets remain, it records PATIENT_QUIT with the partial set, or with 0 repetitions of the next difficulty if no set has started (the same as quitting on the rest screen). All learning sits in a try/catch and errors are returned, so `finishSession` always saves. `savedSetCount` counts the full unclosed set in the End dialog and in the confirm handler |
| F-02 | The rest `setInterval` kept counting while the page was hidden, and mode `rest` is not one of `CAMERA_MODES`, so the visibility handler did not pause it. `resumeAfterRest` → `startSet` then started a set while the page was hidden. On the first visible frame the target had already timed out, so a miss was recorded | `RestCountdown.tick(hidden)` does not count down while `document.hidden`, so the rest can only end while the app is visible. The Skip button cannot be pressed while the page is hidden. A set is therefore never started while the page is hidden |
| F-03 | `progress.js` put `maxAngle`, `level`, `sets`, `durationSec` and `successRate` into `innerHTML` without escaping; `decisions.js` did the same with `hits` and `reps` | Numeric fields are shown only if they are finite numbers ("–" otherwise), and text fields are escaped. Every other `innerHTML` sink in `docs/js` was checked: `main.js` arm cards, the patient's `pd-level` and the summary all go through `normalizeState`, computed numbers or local session data. `renderPatientList` already escapes its values. The rest are static strings. No other sink is fed raw Firestore data |
| S-01 | **Confirmed.** In `prepareLearner`, `try { saved = await data.loadAgent(side) } catch { … }` treated "could not be read" the same as "no agent". `makeAgent(null, prior)` then built an agent from the prior, and `finishSession` always called `saveAgent`, which overwrote the stored personal Q-table | `loadSavedAgent` tells `loadFailed` apart from `null`. The session keeps `agentLoadFailed`, and `agentToSave` returns `null` in that case, so `saveAgent` is skipped (with a console warning). The session still adapts with the in-memory agent, and the session record (including `learning`) is still saved |
| S-04 | `cell()` quoted values but did not neutralise leading `=`, `+`, `-`, `@` | A `'` is added in front of such text cells. `typeof v === "number"` cells are left unchanged. The existing test that expects `-3.6` as an error value still passes |

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| F-01 fixed at its root cause, with a regression test | `session.js` `closeSet`/`endSessionEarly`/`savedSetCount`; `main.js` `endSet`, `finishSession`, `pauseSession`, `btn-end-confirm` | "F-01 root cause…", "F-01: ending right after the last repetition…", "…of the LAST set…", "…a set that is not full…", "…a learning error never escapes…", "…the first set full but not closed…", "closeSet stores the same set result…" | Met |
| F-02 fixed, no phantom miss | `session.js` `RestCountdown`; `main.js` `showRest` | "F-02: the rest countdown does not move while the app is hidden…" | Met (the browser part was not run on a phone, see below) |
| F-03 escaped and numbers coerced in progress.js, decisions.js and any other sink | `progress.js`, `decisions.js` | "F-03: patient-controlled session fields never reach…" (fails on the original modules: "progress view contains raw markup"); "F-03: valid sessions render the same values as before" | Met |
| S-01 checked by reading the code; fixed if confirmed | `session.js` `loadSavedAgent`/`agentToSave`; `main.js` `prepareLearner`, `beginSession`, `finishSession` | "S-01: an agent that could not be read is not overwritten…" | Confirmed and fixed |
| S-04 formula cells neutralised, numbers kept | `export.js` `cell` | "S-04: CSV text cells that start like a formula stay text…" (fails on the original `export.js`); existing "measurements CSV" test (`-3.6`) | Met |
| SW cache version bumped | `sw.js` | "service worker keeps a copy of every app file" (covers `session.js`) | Met |
| `node docs/tests/logic.test.mjs` passes | n/a | see below: 75/75 | Met |
| `pytest -q tests/test_web_model_export.py` passes | n/a | 3 passed | Met |
| Every SW-cached file returns 200 | n/a | http.server check below | Met |

### Test results
1. `node docs/tests/logic.test.mjs` (node v24.16.0):
   ```
   ✓ F-01 root cause: a quit observation of a full set is rejected by the reward (why the full set must be closed first)
   ✓ F-01: ending right after the last repetition of a set closes it as completed, then records the quit
   ✓ F-01: ending after the last repetition of the LAST set completes the session (no quit)
   ✓ F-01: a set that is not full still ends as before (partial observation, PATIENT_QUIT, not saved as a set)
   ✓ F-01: a learning error never escapes, so the session is still saved
   ✓ F-01: the first set full but not closed counts as a saved set; the rule baseline also closes it
   ✓ closeSet stores the same set result main.js always saved
   ✓ F-02: the rest countdown does not move while the app is hidden, so no set starts while the patient is away
   ✓ F-03: patient-controlled session fields never reach the progress or decisions HTML as markup
   ✓ F-03: valid sessions render the same values as before
   ✓ S-01: an agent that could not be read is not overwritten at the end of the session
   ✓ S-04: CSV text cells that start like a formula stay text; numbers stay numbers

   All 75 tests passed ✔
   ```
   (All 63 earlier tests pass unchanged.)
2. Regression check against the original code: a scratchpad copy of `docs/` with the `HEAD` versions of
   `progress.js`/`decisions.js` stops at `AssertionError: progress view contains raw markup`. With the
   `HEAD` `export.js` it stops at the S-04 assertion; the row printed was
   `"=HYPERLINK(""http://x"")",…,@SUM(A1),"+1, -1",…`. The project tree was not modified for this check.
3. `.venv/Scripts/python.exe -m pytest -q tests/test_web_model_export.py`: `3 passed in 0.28s`.
4. `node --check docs/js/main.js` and `docs/js/session.js`: OK. `main.js` uses the DOM at the top level,
   so node cannot import it.
5. Static server: `.venv/Scripts/python.exe -m http.server 8791 --bind 127.0.0.1 --directory docs`. I
   parsed every entry of `APP_FILES` from `sw.js` and requested it with `curl`, plus `sw.js` itself:
   `checked 33, failed 0`; `js/session.js 200 application/javascript`. The server (PID 97560) was stopped
   with `taskkill /PID 97560 /F`. A later `curl` returned `000` and no process was listening.
6. I did not run the full Python suite. This sub-task changes no Python, and INT-001 runs the full suite.

### Not testable without a phone, camera or Firebase
- F-02 in a real browser: the hidden-page behaviour (requestAnimationFrame paused, intervals throttled) and
  the patient's return to the rest screen. The countdown logic is tested; the wiring in `showRest`
  (`countdown.tick(document.hidden)`) was checked by reading the code only.
- F-01 end to end: tapping End → "End session" right after the last repetition, before the arm is lowered.
  Not run on a device. The bookkeeping and learning path are tested with the real `SessionLearner`.
- S-01 end to end: a real Firestore read failure (offline without a cache, or permission denied). Only the
  helpers are tested.
- F-03 in a real physiotherapist account. Hardening `firestore.rules` (type checks on session `create`) was
  optional in the audit and is out of this sub-task's file scope (`firestore.rules` is not in `docs/`).
  Not done.
- Service-worker update on an installed PWA after the cache bump.

### Significant decisions
- No new architectural decision. The fixes restore the behaviour that D-047.4, D-059 and D-060.3 already
  describe. One documented side effect: after an early End, the decision made when the full set is closed
  is stored with the session and sets the next session's starting level. This is the same as quitting on
  the rest screen today. No DECISIONS.md entry was added (`docs/*.md` is outside this sub-task's scope).

### Deviations from the plan / unresolved issues
- New file `docs/js/session.js`. The handoff allowed extracting a small pure helper; it is listed in
  `sw.js`. **`docs/README.md` (out of scope for INT-001W) is now out of date:** line 29 says "63 בדיקות",
  which should become 75, and the file tree (around line 128) should gain
  `session.js ← סגירת סט, סיום מוקדם, ספירת מנוחה, שמירת הסוכן`. This needs the INT-001 developer or the Orchestrator.
- Small addition beyond the literal findings: `beginSession` now resets `state.setStats = null`, so a
  full or partial set left over from an earlier session cannot be counted in a new session's End dialog.
  This was needed because `savedSetCount` now reads `setStats` during calibration.
- Not changed, reported: `makeAgent` still falls back to the prior when a stored agent exists but has the
  wrong shape (for example an older model), and that agent is then overwritten. I read this as a
  migration path, not as the S-01 read failure. It needs a decision if it should be kept.
- Not changed, reported: `export.js` `sessionsCsv` assumes `setResults` is an array (`(s.setResults || []).forEach`).
  A malformed stored document breaks the export with a TypeError. It is a robustness issue, not an
  injection issue, and is outside the triaged scope.
- AUD-001 S-02 and S-03 were not touched (triaged as known issues).

### Reviewer prompt
```
Task ID: INT-001W (web sub-task of INT-001)
Cycle: 1
What changed: fixes for AUD-001 F-01 (End right after a set's last repetition lost the session),
  F-02 (the rest timer started a set while the page was hidden, causing a phantom miss), F-03 (stored XSS
  in the physiotherapist's progress and decisions views), S-01 (a failed agent read let the prior
  overwrite the personal Q-table; confirmed) and S-04 (CSV formula injection). The pure logic moved to
  the new docs/js/session.js. The SW cache was bumped to smartphysio-app-v3.
Files to inspect: docs/js/session.js (new), docs/js/main.js (prepareLearner, beginSession, pauseSession,
  btn-end-confirm, endSet, showRest, finishSession), docs/js/progress.js, docs/js/decisions.js,
  docs/js/export.js, docs/sw.js, docs/tests/logic.test.mjs (12 new tests at the end).
Acceptance criteria to verify:
  1. Re-run the AUD-001 reproductions: F-01 (quit after a full, unclosed set) must not throw, must save the set
     and must record PATIENT_QUIT only if sets remain. F-03 (`evil` session) must give false for both views.
  2. closeSet must be behaviour-identical to the old endSet body (same result fields, same learner/decide calls).
  3. The rest countdown cannot reach 0 while document.hidden is true.
  4. agentToSave returns null after a failed read. A new patient (loadAgent → null) still gets an agent saved.
  5. CSV: text starting with = + - @ \t \r gets a leading '; numeric cells (including negatives) are unchanged.
  6. Every APP_FILES entry is served with HTTP 200; the cache version was bumped.
Risky areas / edge cases:
  - endSessionEarly at set 5 (must be SESSION_COMPLETED, no quit), and at set 1 with a full first set (was
    previously discarded by btn-end-confirm).
  - After an early End with a full set, the decision made when that set closed is stored, and ses.difficulty
    moves to decision.next (same as quitting on the rest screen). Check that this matches D-047.4.
  - progress.js output for valid data must be unchanged (number formatting, "First session X°" / "+N°").
  - decisions.js: sessionRows now returns hits/reps/quality as finite numbers or null.
  - main.js cannot be imported in node: review its wiring by reading it (node --check passes).
How to run tests:
  node docs/tests/logic.test.mjs          (expect 75 passed)
  .venv/Scripts/python.exe -m pytest -q tests/test_web_model_export.py   (expect 3 passed)
  .venv/Scripts/python.exe -m http.server <port> --bind 127.0.0.1 --directory docs, curl every APP_FILES
  entry, then stop the server by its PID.
Earlier findings addressed (if cycle > 1): n/a
```
