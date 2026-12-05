# CURRENT_STATE: המצב הנוכחי של הפרויקט

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** כל ערך מספרי הוא `[SIM]`. רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד); D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed. מקרא: [START_HERE](START_HERE.md).

**נכון ל-2026-12-05**, בסוף הקריאה האחרונה של EDU-002 ו-DOC-001 (המצב נלקח מ-`git status --porcelain`, `git branch --show-current` ו-`git log --oneline -n 10` באותו רגע, אחרי שהסוויטה המלאה עברה: 1751 בדיקות). עודכן ברענון הסגירה אחרי אישור EDU-002 ו-DOC-001.
**הסטטוס הסמכותי של המשימות הוא [`workflow/STATUS.md`](../workflow/STATUS.md).** אם הוא סותר קובץ זה, הוא קובע. היסטוריה מלאה: [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md).

## 1. ארכיטקטורה נוכחית

חבילות Python תחת `backend/`, בכיוון תלות אחד: `core` (טיפוסים והגדרות) בבסיס; `rl` (מרחב המצבים, Q-Learning, Dyna-Q), `safety` (שער בטיחות עצמאי), `simulation` (מטופל מדומה) ו-`reward` (reward ניסיונית) תלויות ב-`core` ככל שהן צריכות; `training` (runner, הערכה קפואה, בסיסי השוואה) היא החבילה היחידה שמחברת את כולן ואף חבילה אינה מייבאת אותה. `experiments/` (CLI, ניתוח, SVG) תלוי ב-`backend` ולא להפך. `backend.rl` לא מייבא `safety`, `training`, מצלמה, API או מסד נתונים; הכללים נאכפים ב-`tests/test_package_boundaries.py`.
**שער הבטיחות עצמאי מהסוכן ויש לו מילה אחרונה** על כל פעולה מוצעת. קושי משתנה בסוף כל סט (הצעה Preliminary, A-1), ממד אחד ברמה אחת בכל פעולה או KEEP.
`[עתידי]`: מצלמה, MediaPipe, ניתוח תנועה, API, מסד נתונים, frontend ו-Model B. אין שום חיבור לקלט אמיתי.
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
| הערכה, בסיסי השוואה, ניסוי | `backend/training/evaluation.py`, `baselines.py`, `experiments/run_experiments.py`, `analysis.py`, `svg_plot.py`, `docs/EXPERIMENTS.md` | DEV-008 | `[PROP]`, `[SIM]` | `tests/test_evaluation_protocol.py` (16), `test_rule_baseline.py` (11), `test_experiment_analysis.py` (20), `test_run_experiments.py` (20), `test_svg_plot.py` (8) |
| בדיקת הגבולות | `tests/test_package_boundaries.py` | DEV-001 והלאה | `[מימוש]` | (9) |
| מחקר ותיעוד גיאומטריה | `docs/RESEARCH_NOTES.md`, `docs/MDP_DESIGN.md`, `docs/EXERCISE_GEOMETRY.md` | RES-002, DEV-004B | תיעוד | ללא קוד |
| חומרי לימוד ויומן | `learning/` (15 קבצים, כולל `MILESTONE_2_REPORT.md` של ה-Orchestrator), `tests/test_learning_docs.py` (35), `tests/test_learning_examples.py` (15) | EDU-001, EDU-002, DOC-001 | תיעוד | EDU-002 ו-DOC-001 **APPROVED** (מחזור 1); בדיקות ה-reviewer: `tests/review/test_edu002_doc001_independent.py` |

סך הבדיקות בסוויטה המלאה בזמן הכתיבה: **1751 עוברות** (כולל בדיקות ה-reviewer), אזהרות הן שגיאות (`.venv\Scripts\python.exe -m pytest -q`). זהו המקום היחיד בקבצי `learning/` שבו המספר הזה צריך להיות עדכני; בקבצים האחרים הוא מצוין "בזמן הכתיבה".

## 3. אישורים ממתינים

כל מה שברשימה הוא הצעה הנדסית. **אף אחד מהם לא אושר** ואין להציגו כאושר.

**החלטות ב-`docs/DECISIONS.md`:**
- D-001..D-015: Preliminary או Proposed (מקור: ה-brief של DEV-001 ומימוש DEV-001; D-008 הוא Proposed).
- D-020..D-044: Proposed. לפי משימה: D-020..D-027 (RES-002), D-028..D-031 (DEV-002, DEV-003), D-032 (DEV-004), D-033 (DEV-004B), D-034 (DEV-005), D-035..D-038 (DEV-006), D-039 (DEV-007), D-040..D-044 (DEV-008).
- אושרו (תשתית בלבד): D-016..D-019.

**שאלות פתוחות ליועץ האקדמי** (`docs/ADVISOR_QUESTIONS.md`, לפי מזהה): A-1, A-2, A-3, A-4, A-5, A-6, A-7, A-8, A-9, A-10, A-11, A-12, A-13.
**שאלות פתוחות לפיזיותרפיסט/ית** (אותו קובץ): P-1 עד P-16.
**שאלות עיצוב פתוחות** (`docs/MDP_DESIGN.md`): Q-6 (לימוד מפעולה מוצעת או מבוצעת) ו-Q-16 (עצירת בטיחות כ-truncated); שאר ה-Q-n מפורטות שם.
עד שיתקבלו תשובות, כל ערך קליני הוא `TBD, requires validation` וכל ערך סימולציה נשאר `[SIM]`.

**החלטות של הבעלים (לא של סוכן):**
1. האם לבצע commit של עבודת אבן דרך 2 (סעיף 6), ובאיזו הודעה. לא נדחף כלום.
2. מה לעשות עם `.codex/` ו-`AGENTS.md` (סעיף 6).
3. מעבר ידני על דיאגרמות Mermaid בתצוגה מקדימה (הן נבדקו מבנית בלבד ולא רונדרו).

## 4. מגבלות ידועות

- **תוצאות הניסוי סינתטיות ולא קליניות.** H1 לא נתמכת באופן יציב, H2 נתמכת רק לוריאנטים עם תכנון ומבולבלת, H3 מעורבת, ל-reward הרגיל יש easy-bias, וערכי Q אינם ברי-השוואה בין שיטות. פירוט: `docs/EXPERIMENTS.md` §9-§10, והסבר ב-[EXPERIMENTS_GUIDE](EXPERIMENTS_GUIDE.md).
- סימולטור: קיבולת סקלרית, שיפור אקסוגני, בלי כאב ותנועות מפצות (`docs/RESEARCH_NOTES.md` §6.5). reward: §8.5. Q-Learning: §9.5. Dyna-Q: §10.5.
- Model A אינו מרקובי לגמרי: אין אינדקס סט, ולכן סיום הסשן אינו מרקובי, ומדיניות חמדנית היא open-loop בתוך סשן.
- אין כלל עצירת בטיחות בפועל (Q-16), ו-`MaskMode.VALID` לא נחקר כניסוי (Q-6).
- ממצאים פתוחים שאינם חוסמים (DEV-004 R-2, R-4; DEV-005 R-1, R-2) מפורטים ב-[CODE_MAP](CODE_MAP.md) §4.
- דיאגרמות Mermaid לא רונדרו. קטעי HANDS_ON הורצו דרך stdin ולא כקבצים שמורים.
- `learning/MORNING_REPORT.md` מכסה את אבן הדרך הראשונה בלבד (בבעלות ה-Orchestrator).

## 5. ענף ונקודת שמירה אחרונה

- ענף נוכחי: `backend-development`.
- נקודת השמירה האחרונה: `0c7b9c8` (אבן דרך 1: RES-002, DEV-002, DEV-003, DEV-004, EDU-001; 69 קבצים).
- `backend-development` נמצא **2 commits לפני** `origin/backend-development`: `7af6788` ו-`0c7b9c8` **לא נדחפו**. `origin` הוא 2 commits מאחור. `main` לא נגע.
- `master` ו-`backup/infrastructure-checkpoint` מצביעים על `6d2587b` (נקודת שחזור של התשתית).

פלט `git log --oneline -n 10` (hash ונושא בלבד):
```text
0c7b9c8 Add research review, Model A, transitions, safety layer, simulator and learning docs
7af6788 Add project infrastructure and multi-agent development workflow
d4fa6ea Add files via upload
7f29d76 Add files via upload
d5881b3 Add files via upload
92d7a80 Initial commit
```
(יש רק 6 commits בהיסטוריה של הענף.)

## 6. שינויים שלא נכנסו ל-commit

**עבודת אבן דרך 2 אינה ב-commit וממתינה לאישור הבעלים.** נלקח מ-`git status --porcelain` בזמן הכתיבה בסוף ענף הסגירה (כולל קבצי REVIEW של כל המשימות, `learning/MILESTONE_2_REPORT.md` והבדיקה החדשה של ה-reviewer).

| קבוצה | קבצים (`M` = שונה, `??` = חדש ולא במעקב) | משמעות |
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

- **אבן דרך 2 הושלמה וכל משימותיה DONE/APPROVED.** משימה אחרונה: **DEV-008** (APPROVED במחזור 2); אחריה EDU-002 ו-DOC-001 (שתיהן APPROVED במחזור 1, עם ממצאים קלים שטופלו ברענון הסגירה), ודוח אבן הדרך [MILESTONE_2_REPORT](MILESTONE_2_REPORT.md) של ה-Orchestrator. הסוויטה המלאה עוברת (1751).
- **ממתין ל:** (1) סקירה והחלטת commit של הבעלים, (2) החלטה על `.codex/` ו-`AGENTS.md`, (3) מעבר ידני על דיאגרמות Mermaid בתצוגה מקדימה.
- מה **לא** התחיל: DEV-009 (ניתוח תנועה), כל מימוש של מצלמה, API או frontend, Model B, כלל עצירת בטיחות. אין שום משימה פתוחה אחרת.

## 8. המשימה הבאה המומלצת

1. **הצעד הבא המומלץ: סקירה ואישור של הבעלים** של עבודת אבן דרך 2, ואם מאושרת, החלטה על commit. לא מבצעים commit או push בלי אישור מפורש.
2. אחר כך, **רק באישור**, תשובות ליועץ ולפיזיותרפיסט/ית (A-1, A-3, A-5, A-6, Q-6, Q-16 הן ההשפעות הגדולות ביותר על הקוד) וההמשך שמתואר ב-[MILESTONE_2_REPORT](MILESTONE_2_REPORT.md) §13 (כולל הצעת DEV-009, ניתוח תנועה, Proposed ב-`docs/ROADMAP.md`).
**שום דבר מזה לא מתחיל אוטומטית.** אין להציע אבן דרך חדשה לפני החלטת הבעלים.

## 9. איך לחדש עבודה

1. לקרוא את [`workflow/STATUS.md`](../workflow/STATUS.md) ואחריו את [`workflow/TASKS.md`](../workflow/TASKS.md): מי המשימה הפעילה ומה סטטוסה.
2. לקרוא את הקבצים של המשימה הפעילה בסדר TASK, PLAN, IMPLEMENTATION, REVIEW (`workflow/tasks/<ID>/`), ולהשוות עם `git status` ו-`git diff` (נוהל מלא ב-`workflow/WORKFLOW.md` §7).
3. להריץ `.venv\Scripts\python.exe -m pytest -q` ולוודא שהמספר תואם לסעיף 2 (אם לא, לבדוק מה השתנה). לא ליצור venv חדש.
4. לקרוא [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md) להבנת ההיסטוריה ו-[START_HERE](START_HERE.md) למקרא וסדרי קריאה.
5. לא להתחיל משימה חדשה, לא לשנות סטטוס של החלטה ב-`docs/DECISIONS.md` ולא לבצע commit או push בלי אישור הבעלים.
6. אם מסמך כאן סותר את `workflow/STATUS.md` או את Git, הם קובעים, ויש לעדכן את הקובץ הזה בסוף כל משימה (`CLAUDE.md` §7).
