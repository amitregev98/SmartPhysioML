# CURRENT_STATE: המצב הנוכחי של הפרויקט

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** כל ערך מספרי הוא `[SIM]`. רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד); D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed. מקרא: [START_HERE](START_HERE.md).

**עדכון merge של PR #10 (2026-12-24, בענף האימות האלגוריתמי, merge פתוח בלי commit):** בוצע `git merge origin/main --no-commit --no-ff`, וחמשת הקונפליקטים נפתרו ידנית: `difficulty.py` (נשמרו `difficulty_index` ו-`repetition_target_angles`), `model_b_runner.py` (התיעוד אוחד, וגם תיקוני ALG-001 וגם `progression` נשמרו), `DECISIONS.md`, `WEB_AGENT_EVALUATION.md` (תוויות version 1 / version 2) ו-`main.js` (imports של `session.js` לצד `hourForAngle` ו-`repetitionAngles`).
- ההחלטות של PR #10, D-062 (mixed targets) ו-D-063 (progression rule), מוספרו מחדש ל-**D-098** ול-**D-099**, כי ה-IDs האלה כבר תפוסים בענף הזה. כל 34 ההפניות ש-PR #10 הוסיף עודכנו.
- קבצים חדשים או ששונו ב-merge: `progression.py` (ב-`backend/rl/`), `test_mixed_targets.py`, `test_progression.py`, `demo.js`, `difficulty.js`, `exercise.js`, `model_a.js`, `model_a_golden.json`, ו-`dyna_q_prior.json` החדש של PR #10. ה-prior **לא** נוצר מחדש.
- תיקוני אינטגרציה: שני `# type: ignore` בבדיקות של PR #10 הוחלפו (type hints, ו-pyright ignore מתויג). ב-digest של הסימולטור (DEV-005) מוסר מה-repr רק השדה החדש `repetition_angles_deg=None`, והמספרים זהים. נוסף `progressionMinHighStreak` לבדיקת העקביות Python/JS. ה-SHA המוצמד של ה-prior עודכן ל-prior של PR #10.
- החלטת הבעלים (D-100): Phases 1-3 נשמרים כמחקר היסטורי של version 1 ולא מורצים מחדש. `version1.py` (ב-`experiments/`) מקבע את הניסויים לפרוטוקול version 1: רק `MIXED_TARGETS` ו-`PROGRESSION` מכובים. הם קוראים את `v1_dyna_q_prior.json`, עותק זהה של ה-prior מ-commit `0f1b6f4`, בתיקייה `historical` (ב-`experiments/`). תשע הבדיקות עוברות שוב עם ה-assertions המקוריים. `test_version1_pin.py` בודק את הקיבוע ואת עובדות version 2. האפליקציה, Dyna-Q, ה-reward, הפרופילים וה-prior הפרוס לא שונו.

**עדכון ALG-003 Cycle 2 (2026-12-24, סוף Cycle 2 של ה-developer):** הסקירה של Cycle 1 החזירה CHANGES_REQUIRED, ו-Cycle 2 ממתין לסקירה. מה תוקן:
- R-1: תוויות ה-`overall` בכללי ההכרעה, עם בדיקת רגרסיה.
- נוספה פקודת `--reanalyse`, שבונה מחדש את הפלטים מ-`raw.pkl` בלי אימון. בניתוח מחדש אף הכרעה לא השתנתה, ו-H0 עדיין נדחה דרך (c).
- R-2: טבלת התקציב מסמנת תיקו נומרי, ובשורות ההסתגלות מספר הלא-מסתגלים.
- R-3: אין יותר אזהרת empty slice.
- R-4..R-6 ו-R-8: תיקוני ניסוח בטיוטת Part 3. ב-`learner.js` שונתה הערה בלבד.
- R-7 (זמן הריצה) הוא waiver של ה-Orchestrator.

בדיקות ה-reviewer: `test_alg003_independent.py` ו-`alg003_js_review.mjs` (ב-`tests/review/`).

**עדכון ALG-003 (2026-12-24, סוף Cycle 1 של ה-developer):** המשימה ALG-003 (אימות אלגוריתמי, שלב 3: Dyna-Q, שמירה ובידוד) ממתינה לסקירה.
- **מה נוסף:**
  - שני מודולים ב-`experiments/`: `dyna_validation.py` (ניסוי אופציונלי E1-E8 שנרשם מראש) ו-`empirical_dyna.py` (מודל אמפירי, ניסיוני בלבד, D-083).
  - ארבעה קבצי בדיקות: `tests/test_dyna_q_validation.py` (13), `tests/test_empirical_dyna.py` (10), `tests/test_dyna_validation_experiment.py` (14), `tests/test_alg003_web.py` (2).
  - בדיקות node ב-`docs/tests/`: `persistence.test.mjs` (14), `dyna_validation.test.mjs` (7), `py3_model_import.mjs`, ובתיקייה `fakes/` זיוף של Firebase בזיכרון (D-085).
  - הפלטים נמצאים ב-`results/alg003/`, מחוץ ל-git.
- **שינוי בקוד האפליקציה:** תיקון C-9 ב-`docs/js/learner.js` (`storedAgentProblem`). סוכן שמור שהיה מפיל את הסשן נדחה: הסשן רץ עם כלל הבסיס והמסמך לא נדרס (D-087, Proposed). גרסת המטמון ב-`docs/sw.js` עלתה ל-v4. מלבד זה לא שונו backend, prior, golden או ברירות מחדל.
- **תוצאות `[SIM]`:**
  - המימוש של Dyna-Q נכון לפי כל הבדיקות (C-1..C-16).
  - H1 נתמכה: התכנון עוזר ב-MDP דטרמיניסטי.
  - H2 נתמכה: מודל התצפית האחרונה פוגע ב-MDP סטוכסטי.
  - H3, H4, H5 ו-H7 לא הוכרעו. H6 ו-H8 אוששו.
  - באפליקציה (E4), Q-Learning טוב יותר או שווה לכל n בשני המדדים הראשיים.
  - **H0 ("n = 100 מוצדק") נדחה** לפי הכלל שנרשם מראש (D-086). n = 100 באפליקציה לא שונה.
  - בכל הריצות עם מגנים נמדדו 0 הפרות בטיחות.
- **החלטות:** D-082..D-087 בסטטוס Proposed, והערה על D-080 (הסטטוס לא השתנה).
- **הערות:**
  - זמן ההרצה היה 42.3 דקות, מעל עצירת החובה של 35 דקות. המחשב נכנס ל-Modern Standby ורץ על סוללה. התוצאות דטרמיניסטיות.
  - ההרצה הראשונה קרסה ב-E5 ותוקנה (המסכה נוספה למפתח של המודל האמפירי).
  - הוסרו הערות `type: ignore` משש הקבצים של ALG-003, ותוקנה שגיאת pyright ב-`dyna_validation.py`. ב-pyright אין שגיאות בקבצים האלה.
  - הסוויטה המלאה לא הורצה, לפי הוראת ה-Orchestrator.
- **הדוח וטיוטת Part 3:** `workflow/tasks/ALG-003/IMPLEMENTATION.md`.

**עדכון ALG-003E (2026-12-23, סוף Cycle 1 של ה-developer):** המשימה ALG-003E (שורשי הבעיה בתוצאות ההערכה של סוכן ה-Web, וביקורת פרופילי הסימולטור) ממתינה לסקירה.
- **מה נוסף:** שני ניסויים אופציונליים, `root_causes.py` ו-`profile_audit.py` (ב-`experiments/`). שני קבצי בדיקות, `test_alg003e_root_causes.py` ו-`test_alg003e_profile_audit.py`. שני מסמכים, `docs/EVALUATION_ROOT_CAUSES.md` ו-`docs/PROFILE_AUDIT.md`. הפלטים נמצאים ב-`results/alg003e/`, מחוץ ל-git.
- **תוצאות `[SIM]`:**
  - E0 עבר: המספרים שפורסמו וה-prior משוחזרים מהקוד.
  - ה-86% של הכלל הם זהות: הציון שווה ל-1 פחות חלק ההחלטות שאין בהן פעולה בכיוון הנדרש.
  - ה-0% wrong של כל מדיניות עם מגנים הוא מבני, ולא נלמד.
  - ה-1% של advanced נובע מכמה גורמים: תגמול בלי רווח לזווית, aliasing עם פרופילים אחרים, המגן D-055 וממוצע ה-ensemble. החסם של M5 נשאר מתחת ל-0.9 בכל מסלול advanced, אבל רק עבור חמש המדיניויות שנבדקו. תקרה קרובה ל-0.9 אינה נשללת (קירוב של ה-reviewer: כ-0.904). הערך הקובע בסימולטור הוא σ = 3.
  - כל 78 ערכי הפרופילים הם "assumption, no source".
- **החלטות:** D-090..D-092 בסטטוס Proposed.
- **הערות:**
  - כלל העצירה הפעיל את ארבעת הצמצומים.
  - זמן הקיר היה 75,735 שניות, כי המחשב הושהה; התוצאות לא הושפעו.
  - הסוויטה המלאה לא הורצה, לפי הוראת ה-Orchestrator.
  - pyright: 11 שגיאות. 10 הן הידועות, ואחת ב-`dyna_validation.py` של ALG-003.
  - `test_type_suppression_policy.py` נכשל בגלל הערות `type: ignore` בקבצי ALG-003.
- **הדוח וטיוטת Part 3:** `workflow/tasks/ALG-003E/IMPLEMENTATION.md`.

**עדכון ALG-002 (2026-12-22, סוף Cycle 1 של ה-developer):** המשימה הפעילה היא **ALG-002** (אימות אלגוריתמי, שלב 2: נכונות ותקפות של Q-Learning), והיא ממתינה לסקירה.
- **מה נוסף:** שני ניסויים רשומים מראש ואופציונליים, `experiments/q_learning_validation.py` ו-`experiments/q_learning_usefulness.py`; שש בדיקות `tests/test_alg002_*.py`; עוזר node בשם `tests/js/alg002_rl_checks.mjs`; והסבר בעברית ב-[Q_LEARNING_VALIDATION](Q_LEARNING_VALIDATION.md). הפלטים נמצאים ב-`results/alg002/`, מחוץ ל-git.
- **תוצאות (מותאם ל-ALG-002 Cycle 2, §2.3 ב-IMPLEMENTATION שלה):** RA-1..RA-5 עברו. פסק הדין הראשי שנרשם מראש הוא **"not shown"** (QL-B עם המגנים). הזרועות בלי המגנים הן משניות ותיאוריות בלבד, ואינן פסק דין. R-12 סווג כ-(i), כלומר בעיית reward (שלב 4), עם הסייג: "weak evidence (3 courses); R-12 needs no Q-Learning defect to be explained; a Q-Learning part is not excluded". הסריקה לא סתרה את ברירת המחדל.
- **חריגה מהתקציב:** ניסוי ה-reference נמשך 16 849.5 שניות, כנראה בגלל השהיה של המחשב.
- **מה לא שונה:** לא שונה שום קובץ ב-backend, ב-JS, ב-prior או בברירות המחדל.
- **החלטות:** D-077..D-081 בסטטוס Proposed.
- **הדוח וטיוטת Part 2:** `workflow/tasks/ALG-002/IMPLEMENTATION.md`.

**עדכון ALG-001 Cycle 2 (סוף Cycle 2 של ה-developer):** תוקנו ממצאי הסקירה R-1..R-6. נוסף הניסוי הרשום-מראש `experiments/state_representation.py` (D-075, Proposed) עם `tests/test_state_representation.py`. ההרצה המלאה היא מ-2026-12-20, והפלטים ב-`results/alg001/state_representation/`, מחוץ ל-git. התוצאות: אינדקס הסט, מדד העייפות וההיסטוריה לא שיפרו את המדד הראשי. האורקל (סוג המטופל, לא ניתן לפריסה) שיפר. מפגש מושלם כ-terminal גרוע מ-D-052. הדוח נמצא ב-`workflow/tasks/ALG-001/IMPLEMENTATION.md`, Cycle 2. לא שונה שום קובץ backend ב-Cycle 2.

**עדכון ALG-001 (2026-12-20, סוף Cycle 1 של ה-developer):** המשימה הפעילה היא **ALG-001** (אימות אלגוריתמי, שלב 1: אימות ה-MDP), והיא ממתינה לסקירה. נוספו `experiments/mdp_validation.py` ושבעה קבצי בדיקות מתמטיות. F-6 תוקן (D-071), ו-F-9 נדחה (D-073). ההחלטות D-068..D-074 נרשמו כ-Proposed. הדוח והמפרט המלא של ה-MDP: `workflow/tasks/ALG-001/IMPLEMENTATION.md`. את `ALGORITHM_AUDIT.md` בשורש כותב ה-Orchestrator. ה-MDP של הייצור לא שונה.

**עדכון INT-001 (2026-12-20, סוף Cycle 2 של ה-developer):** הענף הנוכחי הוא `main` (HEAD 0f1b6f4, אחרי מיזוג PR #9 של השותף עם אפליקציית ה-Web ב-`docs/`). **המשימה הפעילה: INT-001** (שחזור העבודה המקומית של אבן דרך 3 אל main, מספור מחדש של החלטות, ותיקוני AUD-002 B-01..B-06), ובמקביל INT-001W (תיקוני אפליקציית ה-Web לפי AUD-001). Cycle 2 של ה-developer (תיקוני הסקירה R-3, R-4, R-5 ו-R-2/R-3 של INT-001W) הסתיים וממתין לסקירה; שום דבר לא נכנס ל-commit ושום דבר לא ב-staging. פירוט: [IMPLEMENTATION של INT-001](../workflow/tasks/INT-001/IMPLEMENTATION.md). הסעיפים למטה מתחילים בעדכון INT-001; שאר הטקסט הוא ההיסטוריה של QA-001, QA-002 ו-RES-003 (EDU-002, DOC-001 ו-MILESTONE_2_REPORT של אבן דרך 2 נשמרים כרקע).

**היסטוריה: נכון ל-2026-12-06**, בסוף קריאת התיעוד (D2) של משימת התחזוקה **QA-001** (המצב נלקח מ-`git status --porcelain`, `git branch --show-current` ו-`git log --oneline` באותו רגע, אחרי שהסוויטה המלאה עברה: 1760 בדיקות). **המשימה הפעילה: QA-001, סטטוס: QA-001 reviewer verdict APPROVED (Cycle 1), ממתין להחלטת הבעלים על commit.** שום דבר לא נכנס ל-commit; HEAD הוא 672be78. הרקע (EDU-002 ו-DOC-001 אושרו במחזור 1, אבן דרך 2 הושלמה) נשמר בסעיפים למטה.
**הסטטוס הסמכותי של המשימות הוא [`workflow/STATUS.md`](../workflow/STATUS.md).** אם הוא סותר קובץ זה, הוא קובע. היסטוריה מלאה: [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md).

## 1. ארכיטקטורה נוכחית

חבילות Python תחת `backend/`, בכיוון תלות אחד: `core` (טיפוסים והגדרות) בבסיס; `rl` (מרחב המצבים, Q-Learning, Dyna-Q), `safety` (שער בטיחות עצמאי), `simulation` (מטופל מדומה) ו-`reward` (reward ניסיונית) תלויות ב-`core` ככל שהן צריכות; `training` (runner, הערכה קפואה, בסיסי השוואה) היא החבילה היחידה שמחברת את כולן ואף חבילה אינה מייבאת אותה. `experiments/` (CLI, ניתוח, SVG) תלוי ב-`backend` ולא להפך. `backend.rl` לא מייבא `safety`, `training`, מצלמה, API או מסד נתונים; הכללים נאכפים ב-`tests/test_package_boundaries.py`.
**שער הבטיחות עצמאי מהסוכן ויש לו מילה אחרונה** על כל פעולה מוצעת. קושי משתנה בסוף כל סט (הצעה Preliminary, A-1), ממד אחד ברמה אחת בכל פעולה או KEEP.
`[עתידי]` ב-backend: מצלמה, MediaPipe, ניתוח תנועה, API ומסד נתונים; אין ב-backend שום חיבור לקלט אמיתי. (עדכון INT-001: ב-main יש עכשיו אפליקציית Web נפרדת ב-`docs/` של השותף, עם מצלמה, MediaPipe, Firebase ופורט JavaScript של Model A, Model B ו-Dyna-Q; ו-Model B עם רמת ביצוע הוא `[מימוש]` ב-backend, D-047 Proposed.)
דיאגרמות: DF-1 (מה קיים) ו-DF-2 (המתוכנן) ב-[DATA_FLOW](DATA_FLOW.md), ו-D2 (כללי התלות) ב-[SYSTEM_OVERVIEW](SYSTEM_OVERVIEW.md).

## 2. רכיבים שהושלמו

כולם `[מימוש]`, ובכולם אין ערך קליני. ההחלטות שמאחוריהם: Proposed, פרט לתשתית (D-016..D-019). מספרי הבדיקות הם מספר פונקציות `test_` בקובץ (פרמטריזציה מגדילה את סך הבדיקות), נכון לכתיבה.

| רכיב | קבצים | משימה | תווית | בדיקות |
|------|-------|-------|-------|--------|
| תשתית ו-workflow | `pyproject.toml`, `.claude/`, `workflow/` | DEV-001, DEV-001B | `[מימוש]` | `tests/test_smoke.py` (5), `tests/test_workflow_infrastructure.py` (55) |
| Model A: מצב ופעולות, מעברים | `backend/core/`, `backend/rl/spaces.py`, `backend/rl/episode.py` | DEV-002, DEV-003 | `[PROP]` | `tests/test_difficulty.py` (22), `test_actions.py` (8), `test_transitions.py` (10), `test_spaces.py` (8), `test_episode.py` (7) |
| שער בטיחות | `backend/safety/` | DEV-003 | `[PROP]`, `[SIM]` | `tests/test_safety.py` (18) |
| מטופל מדומה והדגמה | `backend/simulation/`, `experiments/demo_simulation.py` | DEV-004, DEV-005 (שמירה נומרית) | `[SIM]` | `tests/test_simulated_patient.py` (19), `test_patient_profiles.py` (13), `test_simulator_numerics.py` (7), `test_demo_simulation.py` (4) |
| reward ניסיונית | `backend/reward/set_reward.py`, `experiments/reward_curves.py` | DEV-005 | `[PROP]`, `[SIM]` | `tests/test_reward.py` (46), `test_reward_curves.py` (6) |
| Q-Learning, runner, אימון | `backend/rl/q_learning.py`, `backend/training/runner.py`, `experiments/train_agent.py` | DEV-006 | `[PROP]`, `[SIM]` | `tests/test_q_learning.py` (28), `test_training_runner.py` (30), `test_train_agent_demo.py` (13) |
| Dyna-Q | `backend/rl/dyna_q.py` | DEV-007 | `[PROP]`, `[SIM]` | `tests/test_dyna_q.py` (27) |
| הערכה, בסיסי השוואה, ניסוי | `backend/training/evaluation.py`, `baselines.py`, `experiments/run_experiments.py`, `analysis.py`, `svg_plot.py`, `docs/EXPERIMENTS.md` | DEV-008 | `[PROP]`, `[SIM]` | `tests/test_evaluation_protocol.py` (16), `test_rule_baseline.py` (11), `test_experiment_analysis.py` (21), `test_run_experiments.py` (23), `test_svg_plot.py` (8) |
| בדיקת הגבולות | `tests/test_package_boundaries.py` | DEV-001 והלאה | `[מימוש]` | (9) |
| מחקר ותיעוד גיאומטריה | `docs/RESEARCH_NOTES.md`, `docs/MDP_DESIGN.md`, `docs/EXERCISE_GEOMETRY.md` | RES-002, DEV-004B | תיעוד | ללא קוד |
| חומרי לימוד ויומן | `learning/` (16 קבצים, כולל `MILESTONE_2_REPORT.md` ו-`QA_001_REPORT.md` של ה-Orchestrator), `tests/test_learning_docs.py` (35), `tests/test_learning_examples.py` (15) | EDU-001, EDU-002, DOC-001 | תיעוד | EDU-002 ו-DOC-001 **APPROVED** (מחזור 1); בדיקות ה-reviewer: `tests/review/test_edu002_doc001_independent.py` |
| בדיקת טיפוסים סטטית (כלי פיתוח) | `pyrightconfig.json`, תיקוני טיפוסים בקוד ובבדיקות (סעיף 6), `tests/test_qa001_regressions.py` (3) | QA-001 | `[מימוש]` | pyright: 104 שגיאות ב-21 קבצים לפני, **0 שגיאות ו-0 warnings על 71 קבצים** אחרי; reviewer APPROVED (Cycle 1), ממתין להחלטת commit של הבעלים; ללא commit |

סך הבדיקות בסוויטה המלאה בזמן הכתיבה: **1760 עוברות** (כולל בדיקות ה-reviewer, שלוש בדיקות הרגרסיה של QA-001 ושש בדיקות מפורמטרות על הקובץ החדש QA_001_REPORT.md; ב-672be78 היו 1751), אזהרות הן שגיאות (`.venv\Scripts\python.exe -m pytest -q`). זהו המקום היחיד בקבצי `learning/` שבו המספר הזה צריך להיות עדכני; בקבצים האחרים הוא מצוין "בזמן הכתיבה".

**כלי פיתוח חדש (QA-001):** pyright 1.1.414, מותקן ב-`.venv` באישור הבעלים, **לא** ב-`requirements.txt` (לא תלות של המוצר). הפקודה: `.venv\Scripts\python.exe -m pyright` (צורת ה-module כי `pyright.exe` חסום על ידי Windows Application Control). ההגדרות ב-`pyrightconfig.json`, מצב basic. תוצאה צפויה: 0 שגיאות. פירוט: [QA_001_REPORT](QA_001_REPORT.md) והרשומה QA-001 ב-[DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md).

## 3. אישורים ממתינים

כל מה שברשימה הוא הצעה הנדסית. **אף אחד מהם לא אושר** ואין להציגו כאושר.

**החלטות ב-`docs/DECISIONS.md`:**
- D-001..D-015: Preliminary או Proposed (מקור: ה-brief של DEV-001 ומימוש DEV-001; D-008 הוא Proposed).
- D-020..D-044: Proposed. לפי משימה: D-020..D-027 (RES-002), D-028..D-031 (DEV-002, DEV-003), D-032 (DEV-004), D-033 (DEV-004B), D-034 (DEV-005), D-035..D-038 (DEV-006), D-039 (DEV-007), D-040..D-044 (DEV-008).
- D-062 (QA-002, נקראה D-046 לפני INT-001): Preliminary. D-063 ו-D-063a..f (RES-003, נקראה D-047 לפני INT-001): **Proposed** (ממצאי מחקר התגמול וארבעת המועמדים הניסיוניים C1..C4; ה-reward הרגיל של D-034 נשאר הבסיס ללא שינוי). D-064 (DEV-009, אסטרטגיות התגמול הניסיוניות): **Proposed**, הקוד שוחזר ב-INT-001 ועדיין לא נסקר כמשימה.
- D-046..D-061 ב-main הן החלטות אפליקציית ה-Web (Model B ב-D-047, מגן הדיוק D-048, ה-reward של D-050, D-055 ועוד); הסטטוס שלהן כפי שנרשם ב-`docs/DECISIONS.md` ולא שונה. INT-001 תיקנה רק את המימוש של D-048, D-050 ו-D-055 ב-runner של Model A ובהערכה הקפואה (AUD-002 B-01, B-02). המספרים D-065..D-067 שמורים ל-DEV-010..DEV-012.
- אושרו (תשתית בלבד): D-016..D-019.
- D-045 (QA-001, בסדר גודל נפרד): התקנת הכלי pyright כלי פיתוח בלבד אושרה על ידי הבעלים; בחירות הטיפוסים (`_as_tuple` גנרי, `ParameterSet`, `TypeError` במסלולים שלא אמורים לקרות, השארת ההערות `# type: ignore` הקיימות) הן Preliminary וממתינות לסקירת הבעלים. אין בה טענה עיצובית או קלינית.

**שאלות פתוחות ליועץ האקדמי** (`docs/ADVISOR_QUESTIONS.md`, לפי מזהה): A-1, A-2, A-3, A-4, A-5, A-6, A-7, A-8, A-9, A-10, A-11, A-12, A-13.
**שאלות פתוחות לפיזיותרפיסט/ית** (אותו קובץ): P-1 עד P-16.
**שאלות עיצוב פתוחות** (`docs/MDP_DESIGN.md`): Q-6 (לימוד מפעולה מוצעת או מבוצעת) ו-Q-16 (עצירת בטיחות כ-truncated); שאר ה-Q-n מפורטות שם.
עד שיתקבלו תשובות, כל ערך קליני הוא `TBD, requires validation` וכל ערך סימולציה נשאר `[SIM]`.

**החלטות של הבעלים (לא של סוכן):**
1. האם לאשר ולבצע commit של עבודת QA-001 (סעיף 6), ובאיזו הודעה. לא מבצעים commit או push בלי אישור מפורש.
2. מה לעשות עם `.codex/` ו-`AGENTS.md` (סעיף 6).
3. מעבר ידני על דיאגרמות Mermaid בתצוגה מקדימה (24 בלוקים, אף אחד לא רונדר; 18 מהם, אלה שבקבצי `learning/` שנאספים ב-`tests/test_learning_docs.py`, נבדקו מבנית, ו-5 הבלוקים ב-`docs/EXERCISE_GEOMETRY.md` ובלוק אחד ב-`learning/MORNING_REPORT.md` אינם מכוסים בבדיקה זו; הרשימה ב-"Orchestrator checks" ב-`workflow/tasks/QA-001/TASK.md`).
4. אופציונלי: האם לפתוח משימת המשך להמרת 108 שורות `# type: ignore` קיימות (סעיף 4).

## 4. מגבלות ידועות

- **תוצאות הניסוי סינתטיות ולא קליניות.** H1 לא נתמכת באופן יציב, H2 נתמכת רק לוריאנטים עם תכנון ומבולבלת, H3 מעורבת, ל-reward הרגיל יש easy-bias, וערכי Q אינם ברי-השוואה בין שיטות. פירוט: `docs/EXPERIMENTS.md` §9-§10, והסבר ב-[EXPERIMENTS_GUIDE](EXPERIMENTS_GUIDE.md).
- סימולטור: קיבולת סקלרית, שיפור אקסוגני, בלי כאב ותנועות מפצות (`docs/RESEARCH_NOTES.md` §6.5). reward: §8.5. Q-Learning: §9.5. Dyna-Q: §10.5.
- Model A אינו מרקובי לגמרי: אין אינדקס סט, ולכן סיום הסשן אינו מרקובי, ומדיניות חמדנית היא open-loop בתוך סשן.
- אין כלל עצירת בטיחות בפועל (Q-16), ו-`MaskMode.VALID` לא נחקר כניסוי (Q-6).
- ממצאים פתוחים שאינם חוסמים (DEV-004 R-2, R-4; DEV-005 R-1, R-2) מפורטים ב-[CODE_MAP](CODE_MAP.md) §4.
- דיאגרמות Mermaid לא רונדרו. קטעי HANDS_ON הורצו דרך stdin ולא כקבצים שמורים.
- **בדיקת טיפוסים (QA-001):** ב-pyright נמצאו 117 אבחנות ב-89 שורות שונות, מוסתרות מאחורי 108 שורות `# type: ignore` קיימות (26 בקוד ייצור, 91 בבדיקות); לא נמצא בהן באג והן לא תוקנו. ההודעה על `sys.stderr.reconfigure` ב-hook לא שוחזרה (ה-hook לא שונה). Pylance עצמו לא נבדק מחדש בסוף המשימה.
- `learning/MORNING_REPORT.md` מכסה את אבן הדרך הראשונה בלבד (בבעלות ה-Orchestrator).

## 5. ענף ונקודת שמירה אחרונה

**עדכון INT-001:** הענף הנוכחי הוא `main` ב-0f1b6f4 (זהה ל-origin/main). העבודה המקומית של אבן דרך 3 נשמרה בענף `backup-before-main` (e5208ab, שההורה שלו 15925d3) וב-`stash@{0}`; הקבצים הלא-במעקב שלה ב-c1b8d20. כל אלה לא שונו (git בקריאה בלבד). ענפים נוספים: `backend-development`, `master`, `backup/infrastructure-checkpoint`. התיאור ההיסטורי למטה (672be78, `0c7b9c8`) מתאר את המצב לפני המיזוג.

- ענף נוכחי: `backend-development`.
- **HEAD הנוכחי: 672be78** ("Complete milestone 2: reward, Q-learning, Dyna-Q, experiments and learning documentation"; 91 קבצים). זו נקודת השמירה של אבן דרך 2, והיא נשארת ניתנת לשחזור. לפי `git branch -vv` (בזמן הכתיבה) `origin/backend-development` מצביע על אותו commit.
- נקודת השמירה הקודמת: `0c7b9c8` (אבן דרך 1: RES-002, DEV-002, DEV-003, DEV-004, EDU-001; 69 קבצים).
- `main` לא נגע. `master` ו-`backup/infrastructure-checkpoint` מצביעים על `6d2587b` (נקודת שחזור של התשתית).

פלט `git log --oneline` (hash ונושא בלבד; השורה הראשונה נוספה ב-QA-001 והיתר מועתקים מהגרסה הקודמת של הקובץ):
```text
672be78 Complete milestone 2: reward, Q-learning, Dyna-Q, experiments and learning documentation
0c7b9c8 Add research review, Model A, transitions, safety layer, simulator and learning docs
7af6788 Add project infrastructure and multi-agent development workflow
d4fa6ea Add files via upload
7f29d76 Add files via upload
d5881b3 Add files via upload
92d7a80 Initial commit
```
(יש 7 commits בהיסטוריה של הענף.)

## 6. שינויים שלא נכנסו ל-commit

**עדכון ALG-003 (מ-`git status --porcelain` בסוף Cycle 1 של ה-developer, 2026-12-24; שום דבר לא ב-staging). אלה התוספות מאז העדכון של ALG-003E:**

| קבוצה | קבצים | משימה |
|-------|-------|-------|
| ניסויים חדשים (`??`) | `dyna_validation.py`, `empirical_dyna.py` (ב-`experiments/`) | ALG-003 |
| בדיקות developer חדשות (`??`) | `test_dyna_q_validation.py`, `test_empirical_dyna.py`, `test_dyna_validation_experiment.py`, `test_alg003_web.py` | ALG-003 |
| בדיקות (`M`) | `test_cli_console_encoding.py` (ה-CLI החדש), `test_learning_docs.py` (רשומת יומן ALG-003) | ALG-003 |
| אפליקציית ה-Web (`M`) | `learner.js` (תיקון C-9), `sw.js` (מטמון v4) | ALG-003 (DR-3, D-087) |
| בדיקות node חדשות (`??`) | `persistence.test.mjs`, `dyna_validation.test.mjs`, `py3_model_import.mjs`, והתיקייה `docs/tests/fakes/` (`firebase-app.mjs`, `firebase-auth.mjs`, `firebase-firestore.mjs`, `register.mjs`) | ALG-003 (D-085) |
| docs (`M`) | `DECISIONS.md` (D-082..D-087 והערה על D-080), `RESEARCH_NOTES.md` (§10.6), `WEB_AGENT_EVALUATION.md` (הערה ב-Limitations) | ALG-003 |
| learning (`M`) | `CODE_MAP.md`, `DEVELOPMENT_JOURNAL.md`, `CURRENT_STATE.md` | ALG-003 |
| workflow (`??`) | `workflow/tasks/ALG-003/` (IMPLEMENTATION.md) | ALG-003 |
| בדיקות reviewer חדשות (`??`) | `test_alg003e_independent.py`, `alg003e_recompute.py`, `alg003e_metric_ceiling.py` (ב-`tests/review/`) | סקירת ALG-003E (ה-reviewer) |
| בדיקות reviewer חדשות (`??`) | `test_alg003_independent.py`, `alg003_js_review.mjs` (ב-`tests/review/`); `workflow/tasks/ALG-003/REVIEW.md` | סקירת ALG-003 Cycle 1 (ה-reviewer) |
| בדיקות reviewer חדשות (`??`) | `test_gap001_independent.py` (ב-`tests/review/`); `workflow/tasks/GAP-001/REVIEW.md` | סקירת GAP-001 Cycle 1 (ה-reviewer) |
| שורש (`??`) | `SPEC_IMPLEMENTATION_GAP.md` | ניתוח פערי מפרט של ה-Orchestrator (GAP-001); ה-developer לא ערך אותו |

**מצב GAP-001:** סקירת Cycle 1 החזירה `CHANGES_REQUIRED`; ה-Orchestrator החיל את התיקונים R-1..R-9 על `SPEC_IMPLEMENTATION_GAP.md`, וסקירה חוזרת (Cycle 2) עדיין ממתינה.

**עדכון ALG-003E (מ-`git status --porcelain --untracked-files=all` בסוף Cycle 1 של ה-developer, 2026-12-23; שום דבר לא ב-staging). אלה התוספות מאז העדכון של ALG-002:**

| קבוצה | קבצים | משימה |
|-------|-------|-------|
| ניסויים חדשים (`??`) | `root_causes.py`, `profile_audit.py` (ב-`experiments/`) | ALG-003E |
| בדיקות developer חדשות (`??`) | `test_alg003e_root_causes.py`, `test_alg003e_profile_audit.py` | ALG-003E |
| בדיקות (`M`/`??`) | `test_cli_console_encoding.py` (שני ה-CLI) | ALG-003E |
| docs (`M`/`??`) | `EVALUATION_ROOT_CAUSES.md`, `PROFILE_AUDIT.md` (חדשים); `WEB_AGENT_EVALUATION.md` (סעיף בסוף), `RESEARCH_NOTES.md` (שורת הפניה), `DECISIONS.md` (D-090..D-092) | ALG-003E |
| learning (`M`) | `CODE_MAP.md`, `DEVELOPMENT_JOURNAL.md`, `CURRENT_STATE.md` | ALG-003E |
| workflow (`??`) | `workflow/tasks/ALG-003E/` (IMPLEMENTATION.md) | ALG-003E |
| בדיקות reviewer חדשות (`??`) | `test_alg002_independent.py`, `alg002_js_oracle_check.mjs` (ב-`tests/review/`) | סקירת ALG-002 (ה-reviewer) |
| עבודה מקבילה (`M`/`??`), לא של ALG-003E | `dyna_validation.py`, `empirical_dyna.py` (ב-`experiments/`); `test_alg003_web.py`, `test_dyna_q_validation.py`, `test_dyna_validation_experiment.py`, `test_empirical_dyna.py` (ב-`tests/`); `learner.js` (ב-`docs/js/`); `dyna_validation.test.mjs`, `persistence.test.mjs`, `py3_model_import.mjs` וב-`docs/tests/fakes/` הקבצים `firebase-app.mjs`, `firebase-auth.mjs`, `firebase-firestore.mjs`, `register.mjs` | ALG-003 (developer מקביל; לא נבדק כאן) |
| **מחוץ ל-workflow** (`??`) | `.codex/agents/` עם `developer.toml`, `planner.toml`, `reviewer.toml` (חלק מ-`.codex`) | **הבעלים מחליט** |

**עדכון ALG-002 (מ-`git status --porcelain` בסוף Cycle 1 של ה-developer; שום דבר לא ב-staging). אלה התוספות של ALG-002:**

| קבוצה | קבצים | משימה |
|-------|-------|-------|
| ניסויים חדשים (`??`) | `q_learning_validation.py`, `q_learning_usefulness.py` (ב-`experiments/`) | ALG-002 |
| בדיקות developer חדשות (`??`) | `test_alg002_bellman_oracle.py`, `test_alg002_exploration_ties.py`, `test_alg002_persistence_resets.py`, `test_alg002_js_q_learning.py`, `test_alg002_reference_experiment.py`, `test_alg002_usefulness_experiment.py`; התיקייה `tests/js/` עם `alg002_rl_checks.mjs` | ALG-002 |
| בדיקות (`M`) | `test_learning_docs.py` (רשומת יומן ALG-002) | ALG-002 |
| docs (`M`) | `DECISIONS.md` (D-077..D-081, Proposed), `MDP_DESIGN.md` §13, `RESEARCH_NOTES.md` §12 | ALG-002 |
| learning (`M`/`??`) | `CODE_MAP.md`, `DEVELOPMENT_JOURNAL.md`, `START_HERE.md`, `CURRENT_STATE.md`; חדש: `Q_LEARNING_VALIDATION.md` | ALG-002 |
| workflow (`??`) | `workflow/tasks/ALG-002/` (IMPLEMENTATION.md) | ALG-002 |

**עדכון ALG-001 (מ-`git status --porcelain` בסוף Cycle 1 של ה-developer; שום דבר לא ב-staging). אלה התוספות של ALG-001 לרשימה של INT-001 שלמטה:**

| קבוצה | קבצים | משימה |
|-------|-------|-------|
| ניסוי חדש (`??`) | `mdp_validation.py` (ב-`experiments/`) | ALG-001: kernel מדויק ומדידות Markov, אופציונלי |
| בדיקות developer חדשות (`??`) | `test_mdp_model_a.py`, `test_mdp_model_b.py`, `test_mdp_reference_kernel.py`, `test_mdp_markov_property.py`, `test_mdp_episode_semantics.py`, `test_reference_mdp_learning.py`, `test_mdp_python_js_consistency.py` | ALG-001 |
| בדיקות developer (`M`/`??`) | `test_learning_docs.py` (רשומת יומן ALG-001), `test_cli_console_encoding.py` (ה-CLI החדש) | ALG-001 |
| backend (`M`) | `model_b_runner.py` (D-071 ו-docstrings), docstrings בלבד ב-`evaluation.py`, `difficulty.py`, `episode.py` | ALG-001 (F-6, F-18..F-21) |
| אפליקציית ה-Web (`M`) | `reward.js` (הערה בלבד, F-11) | ALG-001 |
| docs (`M`) | `MDP_DESIGN.md`, `DECISIONS.md` (D-068..D-074, Proposed) | ALG-001 |
| learning (`M`) | `CODE_MAP.md`, `CURRENT_STATE.md`, `DEVELOPMENT_JOURNAL.md` | ALG-001 |
| בדיקות reviewer של ALG-001A (`??`) | `alg001a_markov_experiments.py`, `alg001a_transition_checks.py`, `alg001a_session_crosscheck.mjs`, `test_alg001a_independent.py` | ALG-001A (ניתוח עצמאי, נכתב על ידי ה-reviewer) |
| workflow (`??`) | `workflow/tasks/` של `ALG-001` ו-`ALG-001A` | רשומות המשימה |
| שורש (`??`) | `ALGORITHM_AUDIT.md` | נכתב על ידי ה-Orchestrator מתוך IMPLEMENTATION.md של ALG-001 |
| Cycle 2: ניסוי חדש (`??`) | `state_representation.py` (ב-`experiments/`) | ALG-001 Cycle 2, D-075 |
| Cycle 2: בדיקות developer (`??`) | `test_state_representation.py`; עודכנו `test_reference_mdp_learning.py` (R-1, R-5) ו-`test_cli_console_encoding.py` | ALG-001 Cycle 2 |
| Cycle 2: בדיקות reviewer (`??`) | `test_alg001_independent.py`, `alg001_mutation_harness.py` (ב-`tests/review/`) | סקירת Cycle 1 של ALG-001 |
| Cycle 2: workflow (`??`) | `workflow/tasks/` של `ALG-002`, `ALG-003`, `ALG-003E`, `GAP-001` | רשומות משימות של ה-Orchestrator (שלבים הבאים וניתוח פערי מפרט) |

**עדכון INT-001 (מ-`git status --porcelain` בסוף Cycle 2 של ה-developer; שום דבר לא ב-staging):**

| קבוצה | קבצים | משימה |
|-------|-------|-------|
| קוד backend (`M`) | `difficulty.py`, `__init__.py` (reward), `set_reward.py`, `episode.py`, `q_learning.py`, `constraints.py`, `profiles.py`, `baselines.py`, `evaluation.py`, `model_b_runner.py`, `runner.py` | שחזור QA-002/DEV-009 ותיקוני B-01, B-02, B-04 (INT-001) |
| קוד backend חדש (`??`) | `strategies.py`, `reward_dispatch.py` | DEV-009 (D-064), שוחזר ב-INT-001 |
| ניסויים (`M`, `??`) | `analysis.py`, `run_experiments.py`, `train_agent.py`, `reward_term_analysis.py`, `demo_simulation.py`, `reward_curves.py`, `console.py` (חדש) | QA-002, DEV-009, RES-003; Cycle 2: קידוד UTF-8 לכל CLI (R-4), change cost בחישוב התגמול מחדש (R-5) |
| סקריפטים (`M`) | `analyze_trial.py`, `check_low_accuracy_guard.py`, `evaluate_web_agent.py`, `experiment_challenge_weight.py`, `export_web_model.py`, `pretrain_web_agent.py`, `extract_docx_text.py` | B-05 (argparse), B-06 ו-R-4 (UTF-8), B-02 (`guard=False` ל-Model A), טיפוסים |
| אפליקציית ה-Web (`M`, `??`) | `decisions.js`, `export.js`, `main.js`, `progress.js`, `session.js` (חדש), `sw.js`, `logic.test.mjs` | INT-001W (תיקוני AUD-001); ב-Cycle 2 של INT-001: `export.js` עמיד ל-`setResults` שאינו מערך (INT-001W R-2) |
| docs (`M`, `??`) | `DECISIONS.md`, `MDP_DESIGN.md`, `WEB_AGENT_EVALUATION.md`, `README.md` (של `docs/`), `QA_002_SUPPRESSION_INVENTORY.md`, `REWARD_RESEARCH.md` | D-062..D-064, B-03, הערה על מספרי Model A, הערה על End מוקדם (INT-001W R-3), ספירת 76 בדיקות node |
| learning (`M`) | `CODE_MAP.md`, `CURRENT_STATE.md`, `DEVELOPMENT_JOURNAL.md` | רשומת INT-001, מספור מחדש |
| בדיקות developer (`M`) | `test_actions.py`, `test_difficulty.py`, `test_dyna_q.py`, `test_episode.py`, `test_evaluation_protocol.py`, `test_experiment_analysis.py`, `test_learning_docs.py`, `test_low_accuracy_guard.py`, `test_model_b.py`, `test_patient_profiles.py`, `test_q_learning.py`, `test_reward.py`, `test_rule_baseline.py`, `test_run_experiments.py`, `test_safety.py`, `test_simulated_patient.py`, `test_spaces.py`, `test_spec_reward.py`, `test_svg_plot.py`, `test_train_agent_demo.py`, `test_training_runner.py`, `test_transitions.py` | שחזור QA-002, התאמות INT-001 |
| בדיקות developer חדשות (`??`) | `test_difficulty_index.py`, `test_int001_compat.py`, `test_int001_fixes.py`, `test_reward_dispatch.py`, `test_reward_strategies.py`, `test_reward_term_analysis.py`, `test_type_suppression_policy.py`, `test_cli_console_encoding.py` | INT-001, RES-003, QA-002 |
| בדיקות reviewer (`M`, `??`) | `test_dev002_independent.py`, `test_dev003_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py`, `test_edu002_doc001_independent.py`, `test_review_hook_fail_closed_cycle2.py`, `test_res003_independent.py` | שוחזרו על ידי ה-reviewer (R0) ותיקון בדיקת הפרטיות |
| בדיקות reviewer חדשות (`??`) | `test_int001_independent.py`, `test_int001w_independent.py`, `int001w_web.test.mjs` | סקירות INT-001 (R1) ו-INT-001W; הסקירה של INT-001W ב-`workflow/tasks/INT-001W/REVIEW.md` |
| workflow (`M`, `??`) | `STATUS.md`, `TASKS.md`, `workflow/tasks/` של `AUD-001`, `AUD-002`, `INT-001`, `INT-001W`, `QA-002`, `RES-003`, `DEV-009`, `DEV-010`, `DEV-011`, `DEV-012`, `DEV-013`, `DEV-014`, `EDU-003` | רשומות המשימות (Orchestrator, developer, reviewer) |
| **מחוץ ל-workflow** (`??`) | `.codex`, `AGENTS.md` | שוחזרו על ידי ה-Orchestrator; **הבעלים מחליט** |
| שורש (`??`) | AMIT.md | נוצר על ידי ה-Orchestrator ב-INT-001 (לא נערך על ידי ה-developer) |

**היסטוריה (QA-001):**

**אבן דרך 2 כבר ב-commit 672be78. מה שלא נכנס ל-commit כעת הוא עבודת QA-001 בלבד, והיא ממתינה לאישור הבעלים.** הרשימה נלקחה מ-`git status --porcelain` בסוף קריאת התיעוד (D2) (`M` = שונה, `??` = חדש ולא במעקב):

| קבוצה | קבצים | משמעות |
|-------|-------|--------|
| קוד ייצור (`M`) | `backend/core/difficulty.py`, `backend/training/evaluation.py`, `backend/training/runner.py`, `experiments/analysis.py`, `experiments/demo_simulation.py`, `experiments/run_experiments.py`, `experiments/svg_plot.py`, `experiments/train_agent.py`, `scripts/extract_docx_text.py` | תיקוני טיפוסים; באג רדום אחד ב-`extract_docx_text.py` (G8) |
| בדיקות של ה-developer (`M`) | `tests/test_evaluation_protocol.py`, `test_learning_docs.py`, `test_learning_examples.py`, `test_package_boundaries.py`, `test_reward.py`, `test_rule_baseline.py`, `test_simulated_patient.py`, `test_training_runner.py` | תיקוני טיפוסים בלבד, בלי שינוי בציפיות |
| בדיקות של ה-reviewer (`M`) | `tests/review/test_dev003_independent.py`, `test_dev004_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py`, `test_edu002_doc001_independent.py` | תחזוקת בדיקות (R1), בלי החלשה |
| בדיקות חדשות (`??`) | `tests/test_qa001_regressions.py` (3 בדיקות) | T-1 (באג G8), T-2 ו-T-3 (`TypeError`) |
| הגדרות חדשות (`??`) | `pyrightconfig.json` | הגדרות pyright, מצב basic |
| תיעוד (`M` ו-`??`) | `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md`, `learning/START_HERE.md`, `docs/DECISIONS.md` (D-045), `learning/QA_001_REPORT.md` (חדש, Orchestrator) | רשומת QA-001, מצב נוכחי, קישור, החלטה |
| סטטוס ו-workflow (`M` ו-`??`) | `workflow/STATUS.md`, `workflow/TASKS.md`, `workflow/tasks/QA-001/` (חדש) | רשומות המשימה: TASK, PLAN, IMPLEMENTATION, REVIEW |
| **מחוץ ל-workflow** (`??`) | `.codex/`, `AGENTS.md` | נשמרו כפי שהם, אינם חלק מעבודת QA-001. **הבעלים מחליט** אם להוסיף, להתעלם או למחוק |

**ההיסטוריה (לפני 672be78):** הטבלה הבאה היא הרשימה של אבן דרך 2 כפי שנכתבה לפני ה-commit. כל הפריטים בה כבר ב-commit 672be78 והיא נשמרת למעקב בלבד.

| קבוצה | קבצים (`M` = שונה, `??` = חדש ולא במעקב, במצב שלפני ה-commit) | משמעות |
|-------|--------------------------------------------|--------|
| קוד backend (`M`) | `backend/rl/__init__.py`, `backend/rl/spaces.py`, `backend/simulation/patient.py`, `backend/simulation/profiles.py` | תוספות של DEV-005..DEV-008 (`action_mask`, `SimulationNumericalError`, `profile_at_session`) |
| קוד backend חדש (`??`) | `backend/reward/`, `backend/rl/dyna_q.py`, `backend/rl/q_learning.py`, `backend/training/` | reward, שני הסוכנים, runner, הערכה |
| ניסויים חדשים (`??`) | `experiments/analysis.py`, `reward_curves.py`, `run_experiments.py`, `svg_plot.py`, `train_agent.py` | CLI וניתוח |
| בדיקות (`M`) | `tests/test_package_boundaries.py` | כללי גבולות לחבילות החדשות |
| בדיקות חדשות (`??`) | `tests/test_dyna_q.py`, `test_evaluation_protocol.py`, `test_experiment_analysis.py`, `test_learning_docs.py`, `test_learning_examples.py`, `test_q_learning.py`, `test_reward.py`, `test_reward_curves.py`, `test_rule_baseline.py`, `test_run_experiments.py`, `test_simulator_numerics.py`, `test_svg_plot.py`, `test_train_agent_demo.py`, `test_training_runner.py` | בדיקות של אבן דרך 2 |
| בדיקות reviewer חדשות (`??`) | `tests/review/test_dev005_independent.py`, `test_dev006_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py`, `test_edu002_doc001_independent.py`, `dev008_recompute_results.py` | אימות עצמאי של ה-reviewer |
| docs (`M`) | `docs/ADVISOR_QUESTIONS.md`, `DECISIONS.md`, `MDP_DESIGN.md`, `RESEARCH_NOTES.md`, `ROADMAP.md` | החלטות D-033..D-044, שאלות A-10..A-13, סעיפים 8-11, תיקוני סטטוס ב-ROADMAP |
| docs חדשים (`??`) | `docs/EXERCISE_GEOMETRY.md`, `docs/EXPERIMENTS.md` | גיאומטריה וניסוי |
| learning (`M`) | `learning/ALGORITHM_GUIDE.md`, `CODE_MAP.md`, `DATA_FLOW.md`, `DEFENSE_QUESTIONS.md`, `DESIGN_DECISIONS.md`, `GLOSSARY.md`, `SYSTEM_OVERVIEW.md` | הרחבה ותיקון (EDU-002) |
| learning חדש (`??`) | `learning/CODE_WALKTHROUGH.md`, `CURRENT_STATE.md`, `DEVELOPMENT_JOURNAL.md`, `EXPERIMENTS_GUIDE.md`, `HANDS_ON_GUIDE.md`, `MILESTONE_2_REPORT.md` (Orchestrator), `START_HERE.md` | EDU-002, DOC-001, דוח אבן דרך 2 |
| תיעוד וסטטוס (`M`) | `CLAUDE.md`, `README.md`, `workflow/STATUS.md`, `workflow/TASKS.md` | כללי יומן ו-CURRENT_STATE, סטטוס; `README.md` תוקן בעובדתיות (DOC-001) |
| workflow (`??`) | `workflow/tasks/DEV-004B/`, `DEV-005/`, `DEV-006/`, `DEV-007/`, `DEV-008/`, `DOC-001/`, `EDU-002/` | רשומות המשימות, כולל קבצי REVIEW |
| **מחוץ ל-workflow** (`??`) | `.codex/`, `AGENTS.md` | נוצרו מחוץ לתהליך (פורט של `CLAUDE.md` והסוכנים). **הבעלים מחליט** אם להוסיף, להתעלם או למחוק; הם לא נבדקו ולא חלק מהעבודה |

## 7. היכן בדיוק נעצר הפיתוח

- **ALG-003: Cycle 1 של ה-developer הושלם וממתין לסקירה.** הטיוטה של Part 3 נמצאת ב-`workflow/tasks/ALG-003/IMPLEMENTATION.md`, וה-Orchestrator מעביר אותה ל-ALGORITHM_AUDIT.md. פתוחים: C-10 (אורך Q שגוי), C-12 (ה-uid נקרא בזמן השמירה), ושתי שורות מטעות בטבלת התקציב (N-2).

- **ALG-001: Cycle 2 של ה-developer הושלם וממתין לסקירה.** תיקוני R-1..R-6. ניסוי ייצוגי המצב רץ ב-1136.5 שניות: B_max = 26,400 ו-5 replicates, וההרצה חרגה ב-56.5 שניות ממגבלת 18 הדקות. HR-1..HR-3 inconclusive, HR-4 (אורקל) supported, HR-6 trade-off. שלב 2 לא התחיל.
- **ALG-001: Cycle 1 של ה-developer הושלם וממתין לסקירה (היסטוריה; הסקירה: CHANGES_REQUIRED).** Cycle 1 כלל:
  - שחזור המפרט המלא של ה-MDP (17 סעיפים).
  - בדיקות מתמטיות: 102 מקרים ב-11.6 שניות.
  - פסק דין: קירוב של POMDP שתלוי בזמן ואינו סטציונרי (D-068, Proposed).
  - F-6 תוקן עם בדיקת רגרסיה. F-9 נדחה. F-10 ו-F-11 הם אי-התאמות תיעוד, ותוקנו.
  - פלטי ברירת המחדל זהים ביט-לביט.
  - E-2 לא הורץ (D-069). שלב 2 (ALG-002) לא התחיל.

- **INT-001: Cycle 1 נסקר (CHANGES_REQUIRED), Cycle 2 של ה-developer הושלם וממתין לסקירה.** Cycle 2 עשה את הדברים הבאים:
  - תיקן שני מספרי החלטה ישנים כאן (R-3).
  - העביר כל CLI ל-UTF-8 דרך `experiments/console.py`, כך ש-`--help` לא קורס ב-pipe עם קידוד ישן (R-4).
  - הוסיף change cost לחישוב התגמול מחדש ב-`analysis.py` (R-5).
  - תיקן ב-`export.js` סשן שמור פגום (R-2 של INT-001W).
  - הוסיף הערה ב-DECISIONS על End מוקדם (R-3 של INT-001W).

  ממצאי Cycle 1: שוחזרו QA-002 (DONE), RES-003 (APPROVED) והקוד של DEV-009 (נשאר **IN PROGRESS**: רק חלק מקריטריוני הקבלה שלו נבדקו ב-INT-001). מספור מחדש: D-046 → D-062, D-047 → D-063, D-048 של DEV-009 → D-064. תוקנו AUD-002 B-01..B-06 עם בדיקות רגרסיה. פלטי ברירת המחדל (demo, reward_curves, train_agent, run_experiments --quick) זהים ביט-לביט לפלט של main לפני השינוי (פרט לשורות זמן ונתיב). Pyright: 10 שגיאות (לפני: 18), כולן בסקריפטים (כולל `export_web_model.py`), אף אחת ב-`backend/` או ב-`tests/`. pytest: 2357 עברו בסוף Cycle 1 ו-2412 בסוף Cycle 2 (כולל בדיקות ה-reviewer החדשות); node: 76 עברו. תוצאות הסוויטה המלאה: IMPLEMENTATION.md של INT-001. AMIT.md ייכתב על ידי ה-Orchestrator.
- מה **לא** התחיל: DEV-010..DEV-014 ו-EDU-003 (מתוכננים בלבד).

**היסטוריה:**
- **אבן דרך 2 הושלמה וכל משימותיה DONE/APPROVED** (והיא ב-commit 672be78). משימות אחרונות: **DEV-008** (APPROVED במחזור 2), EDU-002 ו-DOC-001 (APPROVED במחזור 1), ודוח אבן הדרך [MILESTONE_2_REPORT](MILESTONE_2_REPORT.md) של ה-Orchestrator.
- **המשימה הפעילה: QA-001** (תחזוקה: בדיקת טיפוסים סטטית). D1 (תיקוני קוד), R1 (תחזוקת בדיקות ה-reviewer) ו-D2 (תיעוד) הושלמו; pyright מראה 0 שגיאות על 71 קבצים והסוויטה המלאה עוברת (1760). פסק דין ה-reviewer: APPROVED (Cycle 1), עם ממצאי תיעוד קלים שתוקנו. **נותר:** הסגירה על ידי ה-Orchestrator והחלטת הבעלים על commit; שום דבר לא נכנס ל-commit. הסטטוס הסמכותי ב-[`workflow/STATUS.md`](../workflow/STATUS.md).
- **אבן דרך 3 בעבודה (QA-002 בתהליך: D1, R1 ו-D2 הושלמו, ממתין ל-R2 ולסגירת ה-Orchestrator).** QA-002 מטפלת בהערות `# type: ignore` ההיסטוריות. D1 תיקנה בקוד: `q_learning.py` (`TypeGuard[int]` ב-`_is_plain_int`), `episode.py` (פונקציית עזר `_require_int`), `baselines.py` (בדיקת `None` שמעלה `TypeError`), `profiles.py` (הערה מיותרת הוסרה), `run_experiments.py` (פונקציות עזר `_as_int`, `_as_float`). בבדיקות היא המירה את ההערות ל-`# pyright: ignore[<rule>]  # <tag>: <reason>` או הסירה הערות מיותרות או הוסיפה narrowing, בקבצים: `test_actions.py`, `test_difficulty.py`, `test_dyna_q.py`, `test_episode.py`, `test_evaluation_protocol.py`, `test_experiment_analysis.py`, `test_patient_profiles.py`, `test_q_learning.py`, `test_reward.py`, `test_rule_baseline.py`, `test_run_experiments.py` (שלוש בדיקות חדשות לפונקציות העזר), `test_safety.py`, `test_simulated_patient.py`, `test_spaces.py`, `test_svg_plot.py`, `test_train_agent_demo.py`, `test_training_runner.py`, `test_transitions.py`. R1 המירה את ההערות בקבצי ה-reviewer `test_dev002_independent.py`, `test_dev003_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py` ו-`test_review_hook_fail_closed_cycle2.py` (המרה או מחיקה של הערות בלבד), וכתבה את `workflow/tasks/QA-002/REVIEW.md` (סעיף "Cycle 1 - test maintenance"). D2 הוסיפה את `docs/QA_002_SUPPRESSION_INVENTORY.md` (117 שורות), את `tests/test_type_suppression_policy.py` (מבחן מדיניות: אין `type: ignore`, התעלמות של Pyright רק בבדיקות, צרה, עם תגית ונימוק), את D-062 ב-`docs/DECISIONS.md` (נקראה D-046 לפני INT-001) ורשומה ב-`DEVELOPMENT_JOURNAL.md`. מצב סופי: 0 הערות `type: ignore`, 77 התעלמויות צרות (כולן ב-`tests/`), 0 הערות מיותרות; Pyright על הקבצים של QA-002 נקי. משימות מקבילות באותו עץ עבודה: `workflow/tasks/DEV-009/`, `DEV-010/`, `DEV-011/`, `DEV-012/`, `DEV-013/`, `DEV-014/`, `EDU-003/`, `QA-002/`, `RES-003/`, וגם `REWARD_RESEARCH.md`, `reward_term_analysis.py`, `test_reward_term_analysis.py` (RES-003) ו-`STATUS.md`, `TASKS.md` ששונו; בנוסף `test_res003_independent.py` (בדיקת ה-reviewer של RES-003, שאושרה, עם `workflow/tasks/RES-003/REVIEW.md`) ו-`workflow/tasks/DEV-009/PLAN.md` (התוכנית של DEV-009, בכתיבה). תוכן המשימות האלה אינו חלק מ-QA-002. פירוט: `workflow/tasks/QA-002/IMPLEMENTATION.md`.
- **RES-003 (מחקר על פונקציית התגמול): הושלמה, verdict APPROVED** (`workflow/tasks/RES-003/REVIEW.md`). נוצרו `docs/REWARD_RESEARCH.md` (12 סעיפים), `experiments/reward_term_analysis.py` (פלט ל-stdout בלבד) ו-`tests/test_reward_term_analysis.py` (10 בדיקות); בדיקת ה-reviewer היא `tests/review/test_res003_independent.py`. הדוח: `workflow/tasks/RES-003/IMPLEMENTATION.md`. ההחלטה D-063 (נקראה D-047 לפני INT-001) נרשמה כ-**Proposed** וממתינה לאישור הבעלים; רשומה ב-`DEVELOPMENT_JOURNAL.md`; `tests/test_learning_docs.py` הורחב כך שרשימת רשומות היומן כוללת את RES-003. קוד ה-backend לא שונה. מועמדי התגמול C1..C4 ממומשים רק ב-DEV-009 (ראו להלן, אם נרשם).
- **ממתין ל:** (1) סקירת הבעלים, (2) החלטת commit של הבעלים על QA-001, (3) החלטה על `.codex/` ו-`AGENTS.md`, (4) מעבר ידני על דיאגרמות Mermaid בתצוגה מקדימה.
- מה **לא** התחיל: DEV-009 (ניתוח תנועה), כל מימוש של מצלמה, API או frontend, Model B וכלל עצירת בטיחות (המרת ההערות `# type: ignore` בוצעה ב-QA-002). אין שום משימה פתוחה אחרת.

## 8. המשימה הבאה המומלצת

0. **עדכון ALG-003: הצעד הבא הוא סקירת ALG-003 (reviewer).** כל שינוי של n, של סוג המודל או של ה-prior הוא החלטת ברירת מחדל נפרדת של הבעלים (D-084, D-086), ועדיף לקבל אותה אחרי שלב 4 (reward) ושלב 5 (סימולטור).
0. **עדכון ALG-001: הצעד הבא הוא סקירת ALG-001 (reviewer), ואחריה `ALGORITHM_AUDIT.md` ו-AMIT.md (F-23), שניהם של ה-Orchestrator.** ALG-002 מתחיל רק אחרי הסקירה הסופית.
0. **עדכון INT-001: הצעד הבא הוא סקירת INT-001 (reviewer), סגירה על ידי ה-Orchestrator ו-AMIT.md, ואז החלטת הבעלים על commit.** אחר כך: מחזור סקירה מלא ל-DEV-009, ורק אחריו DEV-010..DEV-014. אפשרות לבעלים: להריץ מחדש את `scripts/evaluate_web_agent.py` כדי שמספרי Model A יכללו את ה-change cost.
1. (היסטוריה) **הצעד הבא המומלץ אז: סיום QA-001 וסקירה ואישור של הבעלים** של עבודת QA-001, ואם מאושרת, החלטה על commit. לא מבצעים commit או push בלי אישור מפורש. אופציונלית, רק באישור: משימת המשך להמרת ההערות `# type: ignore` הקיימות.
2. אחר כך, **רק באישור**, תשובות ליועץ ולפיזיותרפיסט/ית (A-1, A-3, A-5, A-6, Q-6, Q-16 הן ההשפעות הגדולות ביותר על הקוד) וההמשך שמתואר ב-[MILESTONE_2_REPORT](MILESTONE_2_REPORT.md) §13 (כולל הצעת DEV-009, ניתוח תנועה, Proposed ב-`docs/ROADMAP.md`).
**שום דבר מזה לא מתחיל אוטומטית.** אין להציע אבן דרך חדשה לפני החלטת הבעלים.

## 9. איך לחדש עבודה

1. לקרוא את [`workflow/STATUS.md`](../workflow/STATUS.md) ואחריו את [`workflow/TASKS.md`](../workflow/TASKS.md): מי המשימה הפעילה ומה סטטוסה.
2. לקרוא את הקבצים של המשימה הפעילה בסדר TASK, PLAN, IMPLEMENTATION, REVIEW (`workflow/tasks/<ID>/`), ולהשוות עם `git status` ו-`git diff` (נוהל מלא ב-`workflow/WORKFLOW.md` §7).
3. להריץ `.venv\Scripts\python.exe -m pytest -q` ולוודא שהמספר תואם לסעיף 2 (אם לא, לבדוק מה השתנה), ואז להריץ `.venv\Scripts\python.exe -m pyright` (כלי פיתוח בלבד; אחרי INT-001 צפויות 10 שגיאות, כולן ב-`scripts/` ולא ב-`backend/` או ב-`tests/`), ו-`node docs/tests/logic.test.mjs` (76 בדיקות). לא ליצור venv חדש.
4. לקרוא [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md) להבנת ההיסטוריה ו-[START_HERE](START_HERE.md) למקרא וסדרי קריאה.
5. לא להתחיל משימה חדשה, לא לשנות סטטוס של החלטה ב-`docs/DECISIONS.md` ולא לבצע commit או push בלי אישור הבעלים.
6. אם מסמך כאן סותר את `workflow/STATUS.md` או את Git, הם קובעים, ויש לעדכן את הקובץ הזה בסוף כל משימה (`CLAUDE.md` §7).
