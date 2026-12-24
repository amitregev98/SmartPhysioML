# AUD-001: Review (audit of the web app and its Python contract)

Author: Reviewer

## Cycle 1: 2026-12-20

### Scope reviewed
- `main` at `0f1b6f4`, read-only. Working tree: only the Orchestrator's restored workflow records
  (`workflow/STATUS.md`, `workflow/TASKS.md` modified; `.codex/`, `AGENTS.md`, `workflow/tasks/*` untracked).
  No app or backend file is modified.
- Web app: `docs/index.html`, every file in `docs/js/` (main, learner, rl, adapt, reward, difficulty,
  exercise, positioning, quality, metrics, progress, decisions, export, demo, data, pose, voice, settle,
  wakelock, geometry, draw, firebase-config, model/model_a.js, model/dyna_q_prior.json), `docs/sw.js`,
  `docs/manifest.json`, `firestore.rules`, `docs/tests/logic.test.mjs`, `docs/README.md`.
- Python contract: `scripts/export_web_model.py`, `scripts/pretrain_web_agent.py`,
  `scripts/evaluate_web_agent.py` (header), `backend/training/model_b_runner.py`,
  `backend/safety/constraints.py`, `backend/core/performance.py`, `backend/rl/model_b.py`,
  `tests/test_web_model_export.py`; decisions D-046..D-061 in `docs/DECISIONS.md`.
- No tests were written (as instructed); no file other than this report was written.

### Commands run (actual results)
1. `node docs/tests/logic.test.mjs` (node v24.16.0): `All 63 tests passed`.
2. Export contract, regenerated in memory (the script has no output-path option, so nothing was written):
   `.venv/Scripts/python.exe -I -c "... m.render(m.build_model()) == open('docs/js/model/model_a.js').read() ..."`
   - byte comparison with `newline=''`: `model_a.js identical: False`, `golden identical: False`;
   - cause: the working copy has CRLF line endings (`core.autocrlf=true`; `file` reports
     "with CRLF line terminators"); compared with universal newlines: `model_a.js identical ignoring CRLF: True`,
     golden compared as parsed JSON: `golden json equal: True` (no key differs). So the committed files
     match what the backend generates today. Not a bug (checkout line-ending conversion only).
3. `.venv/Scripts/python.exe -m pytest -q tests/test_web_model_export.py`: `3 passed`.
4. Prior consistency (`dyna_q_prior.json` vs script constants and `model_a.js`): `stateModel B, nStates 180,
   nActions 7`, thresholds 0.6/0.9, `planningSteps 100`, `reward spec`, `initialLevels [2,1,1]`,
   `setsPerSession 5`, ensemble seeds `(2026, 11, 12, 13, 14)`, 180 rows x 7, all finite. Consistent.
   The prior itself was not regenerated (5 x 30,000 sessions; out of proportion for an audit).
5. Static server: `.venv/Scripts/python.exe -m http.server 8765 --bind 127.0.0.1 --directory docs` (PID 1932),
   `curl` of `/`, `index.html`, `manifest.json`, `css/style.css`, `img/logo.png`, both icons, `sw.js`, all 22
   `js/*.js`, `js/model/model_a.js`, `js/model/dyna_q_prior.json`: every one `200` with the right content
   type. Server stopped with `kill 1932`; a follow-up `curl` returned `000` (no listener).
6. Element IDs: every `$("id")` used in `docs/js/*.js` exists in `index.html`; all 12 `screen-*` sections
   exist; `sw-right/left(-sub)` exist. No missing ID.
7. Reproductions (node, inline `--input-type=module -e`, importing the real modules): see F-01..F-03.
8. Full suite `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`:
   ```
   FAILED tests/review/test_edu002_doc001_independent.py::test_no_git_author_names_or_emails_in_public_files
   FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
   2 failed, 2201 passed in 55.30s
   ```
   The first failure is the known baseline failure (INT-001/TASK.md). The second is caused by the
   untracked workflow records the Orchestrator restored (`workflow/tasks/AUD-001/`, `AUD-002/`, `DEV-010/`..)
   not being listed in `learning/CURRENT_STATE.md`; it is a workspace-state failure, not a web-app bug.
   Both are for INT-001 to handle.

### Confirmed findings
| ID | Severity | Location | Evidence | Reproduction | Proposed fix |
|----|----------|----------|----------|--------------|--------------|
| F-01 | major | `docs/js/main.js:748-756` (called from `main.js:384-388`, also `main.js:741` path is safe); throw raised at `docs/js/reward.js:477` via `docs/js/learner.js:119` | `finishSession({quit:true})` treats any set that has not run `endSet` as a partial set. After the last repetition of a set, `onRep` has made `done === target` but `endSet` waits for the arm to be lowered (`readyForNext`, `main.js:607-608`). If the patient taps End -> "End session" (or the camera/visibility pause is confirmed) in that window, `observationOf(..., quit:true)` gives `earlyTermination = quit && done < required = false`, and `rewardForStep(..., PATIENT_QUIT)` throws "PATIENT_QUIT needs earlyTermination". The throw happens before the `try` at `main.js:788`, after `stopAll()`: the async handler rejects unhandled, nothing is saved (session, level, agent), and the summary is never shown (camera screen stays with the camera stopped). `resumeFromPause` already handles this case (`main.js:404`), `finishSession` does not. | `node --input-type=module -e` from `docs/js`: `makeAgent(null, prior)`, `new SessionLearner(agent, INITIAL_STATE, 5)`, `afterSet(observationOf({done:5,hits:4,...}))` -> decision `DECREASE_REPS`, next reps 3; then `s.quit(observationOf({difficulty: next, done:3, hits:3, totalTimeMs:12000, quality:0.9, quit:true}))` -> `THROWS: PATIENT_QUIT needs earlyTermination`. | In `finishSession` (or in the `btn-end-confirm` handler), when `partial && partial.done >= partial.target`, close that set first exactly as `endSet` does (push the result and call `learner.afterSet`, which learns the pending step with CONTINUE / SESSION_COMPLETED), and only then record the quit (with a 0-repetition observation of the next difficulty) if sets remain; if it was set 5, finish normally. Also wrap `learner.quit` in `try/catch` so a learning error can never prevent saving the session. Regression test in `docs/tests/logic.test.mjs` (pure part) for "quit with a full but un-ended set". |
| F-02 | major | `docs/js/main.js:716`, `733-738` (rest timer) with `main.js:377-381` (pause only in camera modes) | D-060.3 says no misses are counted while the patient is away. If the page is hidden during the 30 s rest (mode `rest`, not in `CAMERA_MODES`, so no pause), the rest `setInterval` still fires and `resumeAfterRest` -> `startSet(performance.now())` starts the next set while hidden. `requestAnimationFrame` does not run in a hidden document, so no frame is processed; when the patient returns, the first visible frame has `now - targetShownAt >= timeoutMs` (8 s) and the repetition is recorded as a miss before the patient could act. The miss lowers the set's accuracy and feeds the agent's state/reward. | `node` from `docs/js`: `ex = new ClockExercise("right", {pickHour: () => 3}); ex.start(1000); ex.update({x:0,y:100}, 10, {x:0,y:0}, 100, 21000)` -> `{ hit: false, hour: 3, requiredAngle: 90, timeToReachMs: null, maxElevation: 10 }` (miss on the first frame after a 20 s absence). Hidden-document behaviour (rAF paused, timers throttled but running) is standard browser behaviour; not run on a phone. | Either pause the rest timer while `document.hidden` (stop the interval on hide, resume on show), or let the `visibilitychange` handler also cover mode `rest`, or in `startSet`/the first frame of a set restart the target (`ex.start(now)`) when the set was started while hidden. Expected: returning from another app never yields a miss that the patient could not attempt. |
| F-03 | major (security / privacy) | `docs/js/progress.js:71-76, 86-87, 93` and `docs/js/decisions.js:214`, rendered for the physiotherapist at `docs/js/main.js:1037-1038`; `firestore.rules:221` (session `create` has no field validation) | `renderProgressInto` interpolates saved session fields (`maxAngle`, `level`, `sets`, `durationSec`, `successRate`) into `innerHTML` without escaping, and `decisionsHtml` interpolates `hits` / `reps` unescaped (D-059 states "saved text is escaped"; only `reason`/labels are). A patient controls their own session documents (`allow create: if isMe(uid)`, any content), and anyone with a physiotherapist's shared code can connect to her. A session with `maxAngle = "<img src=x onerror=...>"` therefore runs script in the physiotherapist's app when she opens that patient, with her Firebase session (read access to all her patients' profiles and sessions). Stored XSS against the clinician role. | `node` from `docs/js`: a session `{maxAngle: evil, level: evil, sets: evil, setResults:[{hits: evil, reps:5, difficulty:{}}], ...}` with `evil = "<img src=x onerror=alert(document.domain)>"`: `renderProgressInto(el, [s])` -> `progress view contains raw tag: true count 6`; `decisionsHtml([s])` -> `decisions view contains raw tag: true`. | Escape every interpolated stored value in `progress.js` and `decisions.js` (reuse the `esc` helper, or coerce numeric fields with `Number(...)` and render non-finite as "–"). Optionally harden `firestore.rules` session `create` with type checks (`maxAngle is number`, `level is int`, etc.). Regression test in `logic.test.mjs`: malicious numeric fields are not rendered as markup in either view. |

### Suspected (not proven; need a device, Firebase or a decision)
- S-01 (potentially major): `docs/js/main.js:314-316` with `main.js:790-791`. If `data.loadAgent` throws
  (offline and the agent document is not in the local cache, e.g. memory-cache fallback in private mode,
  or a transient network/permission error), the session silently starts from the prior and, at the end,
  `saveAgent` overwrites the patient's personal Q-table with "prior + one session". "No agent yet"
  (`null`) and "agent could not be read" (throw) are handled the same way. Not reproduced (needs
  Firestore). Suggested fix: on a load failure, keep learning in memory but do not save the agent
  (or save under a different key), and log it.
- S-02: `docs/js/main.js:331-335`. If the OS ends the camera track while the app is on the rest screen
  (mode `rest`), `pauseSession` is not called; the next set then runs on a stopped stream. Whether the
  video keeps a frozen frame (and misses accumulate) depends on the browser. Not reproduced.
- S-03: `docs/js/main.js:186-205` with `data.js:59-77`. If `createUserWithEmailAndPassword` succeeds but
  the profile `setDoc` fails, the user is signed in without a profile; `onAuth` then shows Sign-up, which
  fails with "email-already-in-use". Recovery requires logging out manually. Needs a Firestore failure to
  reproduce.
- S-04 (minor): CSV export (`docs/js/export.js:233-237`) quotes but does not neutralise cells starting
  with `=`, `+`, `-`, `@` (participant name, decision reason). Spreadsheet formula injection is possible
  if a patient name starts with `=`. Low impact (export is opened by the owner/examiner).

### Not bugs (intended per DECISIONS.md or verified correct)
- JS state/action/reward encodings vs Python: action indices, `difficultyDirection` (INCREASE_ZONE =
  easier, D-024), Model B index `index_A*3+p`, performance levels (None -> LOW), `permittedMask` vs
  `SafetyGate` with D-048 (`< 0.6` blocks harder) and D-055 (`>= 0.9` blocks easier), the "spec" reward
  (D-050) and the Dyna-Q update all match; the golden file (480 guard cases, reward, Model B, Dyna-Q
  trace) is current and the JS tests replay it.
- `learner.js` learns from the executed action and bootstraps the last step of a completed session as
  truncated (D-052), quitting is terminal: same as `run_episode_model_b` (`model_b_runner.py:100-117`).
- The rule fallback (`adapt.js`) has only the level-range gate, as D-046.4 states; by construction it
  proposes harder only at accuracy >= 0.9 and easier only below 0.6, so it cannot violate D-048/D-055.
- The app's time term T (time-to-reach of hits + 8 s per miss) differs from the simulator's
  `seconds_per_rep`; documented in D-047.4 (sim-to-real gap), not a contract bug.
- Prior trained without guards, guards enforced at run time (D-048.3, D-055); online epsilon 0.05 (D-047.4).
- Quitting on the rest screen gives a PATIENT_QUIT with a 0-repetition observation (D-047.4).
- Service worker: `APP_FILES` lists every file in `docs/` that the app loads; `sw.js` itself is excluded on
  purpose; network-first means a stale `APP_CACHE` name does not serve old code while online. Google Fonts
  are not cached (text falls back to a system font offline); cosmetic.
- Firestore rules vs writes: profile create/update (role unchanged), dotted `difficulty.<side>` update,
  session create, `agents/{left|right}` write, `codes` get/create, physiotherapist list query
  (`where therapistId == uid`) and reads of patients' sessions are all permitted as the app needs.
  A patient can set `therapistId` without a code; this only shares the patient's own data (design).
- `model_a.js` / golden show as different only through CRLF conversion in the working copy.
- Measurements in `localStorage` stay on the device until exported (D-061).

### Untestable here
- Camera/MediaPipe behaviour, GPU->CPU fallback, offline loading of the MediaPipe WASM loader through the
  service worker (depends on the request mode the library uses), Wake Lock, speech on iOS/Android.
- Live Firestore: rules deployment state, offline persistence, the S-01 and S-03 paths.
- Regenerating `dyna_q_prior.json` (long ensemble training); only its consistency was checked.

### Findings
| ID | Severity (blocker / major / minor) | Location | Description | Status (open / resolved) |
|----|------------------------------------|----------|-------------|--------------------------|
| F-01 | major | `docs/js/main.js:748-756` | Ending a session while a full set is not yet closed throws in `learner.quit`; session, level and agent are not saved; summary never shown | open |
| F-02 | major | `docs/js/main.js:716,733-738,377-381` | Rest timer starts the next set while the page is hidden; first frame on return is a miss | open |
| F-03 | major | `docs/js/progress.js:71-93`, `docs/js/decisions.js:214`, `firestore.rules:221` | Stored XSS from patient-controlled session fields in the physiotherapist's patient screen | open |

### Verdict
`CHANGES_REQUIRED`

### Correction instructions for the Developer (if CHANGES_REQUIRED)
1. F-01: in `docs/js/main.js` `finishSession` (or the `btn-end-confirm` handler), close a set whose
   `done >= target` but which has not run `endSet` as a completed set (same bookkeeping as `endSet`,
   including `learner.afterSet`), then apply the quit to the next set only if sets remain; guard
   `learner.quit` with `try/catch` so saving always runs. Expected: ending right after the last
   repetition of any set saves the session and shows the summary; no rejection in the console.
   Add a regression test of the pure logic in `docs/tests/logic.test.mjs`.
2. F-02: in `docs/js/main.js`, do not start a set while `document.hidden` (pause the rest countdown on
   hide and resume on show, or treat mode `rest` like a camera mode in the visibility handler), or restart
   the target when the first frame of a set arrives after the page was hidden. Expected: no miss is ever
   counted for time the page was hidden (D-060.3).
3. F-03: escape (or coerce to finite numbers) every stored session field interpolated into HTML in
   `docs/js/progress.js` and `docs/js/decisions.js`; optionally add type checks to the session `create`
   rule in `firestore.rules`. Expected: the reproduction above yields `false` for both views. Add a
   regression test in `docs/tests/logic.test.mjs`. Do not change the visual design.
