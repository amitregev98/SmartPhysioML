# SYSTEM_OVERVIEW: התמונה הגדולה

מסמך זה הוא נקודת הכניסה לחומר הלימוד וההגנה. הוא עונה על שאלה אחת: **מה הבעיה, מה כבר נבנה, ומה עדיין לא**.
פירוט קוד: `CODE_MAP.md`. מעקב צעד אחר צעד: `CODE_WALKTHROUGH.md`. זרימת נתונים: `DATA_FLOW.md`. נימוקי תכנון: `DESIGN_DECISIONS.md`. מתמטיקה: `ALGORITHM_GUIDE.md`.
תרגילים: `HANDS_ON_GUIDE.md`. ניסוי: `EXPERIMENTS_GUIDE.md`. שאלות הגנה: `DEFENSE_QUESTIONS.md`. מונחים: `GLOSSARY.md`.
נקודת כניסה ומקרא מרוכז: [START_HERE](START_HERE.md). מצב נוכחי: [CURRENT_STATE](CURRENT_STATE.md).

> **סימונים בכל התיקייה.** `[מימוש]` = קיים בקוד ונבדק. `[עתידי]` = לא קיים עדיין. `[SIM]` = ערך לסימולציה בלבד, **לא ערך קליני**. `[PROP]` = הצעה הנדסית שלא אושרה.
> (עודכן ב-EDU-002) הצעות D-020..D-044 הן **Proposed** (לא אושרו). רק D-016..D-019 אושרו, והן עוסקות בתשתית הפיתוח בלבד. D-001..D-015 הן Preliminary או Proposed.
> המערכת היא אב-טיפוס מחקרי. היא אינה מכשיר רפואי ואסור להשתמש בה להחלטות קליניות.

## תוכן עניינים
1. הבעיה
2. מה בנוי ומה עתידי
3. כל מודול: הבעיה שהוא פותר ולמה הוא נחוץ
4. דיאגרמה D1: ארכיטקטורה מתוכננת
5. דיאגרמה D2: ארכיטקטורה ממומשת
6. פקודות

## 1. הבעיה

תרגיל השעון (Clock Exercise) הוא תרגיל שיקום כתף. מצלמה עם MediaPipe Pose מנטרת את התנועה.
קושי קבוע אינו מתאים לכל מטופל: קל מדי לא מאתגר, קשה מדי גורם לעייפות או לנטישה.
לכן המערכת אמורה **להתאים את רמת הקושי** בסוף כל סט לפי הביצועים (החלטה ראשונית, D-006 Preliminary; הדרישה המדויקת עמומה, שאלה A-1).

הגישה לפי האפיון (Spec §4.4, §4.5): מודל **MDP** שבו המצב הוא רמות הקושי, והפעולות משנות ממד קושי אחד ברמה אחת (או שומרות).
האלגוריתם הלומד: **Q-Learning ו-Dyna-Q** טבלאיים. לפי האפיון (§4.10) האלגוריתם מפותח ומוערך קודם על **מטופלים מדומים**, לפני קלט מצלמה אמיתי.
(עודכן ב-EDU-002) שני האלגוריתמים כבר ממומשים ורצים מול מטופל מדומה, עם reward ניסיוני ושער בטיחות עצמאי. מה שעדיין לא קיים: מצלמה, MediaPipe, API, מסד נתונים, Frontend ו-Model B.
מפת הדרכים המלאה: `docs/ROADMAP.md`. פירוט המודל: `docs/MDP_DESIGN.md`.

הזרימה בקצרה, מסשן אחד: המטופל המדומה מבצע סט, התצפית (דיוק, איכות, זמן, השלמה) הופכת ל-reward, הסוכן מעדכן טבלת Q ומציע שינוי קושי, שער הבטיחות מאשר או מחליף ב-KEEP, ולסט הבא נקבעות הגדרות הקושי החדשות. כל הערכים בדרך הם `[SIM]`.

## 2. מה בנוי ומה עתידי

(עודכן ב-EDU-002) הטבלה עודכנה: כל רכיבי אבן הדרך השנייה מסומנים כמומשו, ובצד כל אחד מהם הסטטוס של ההחלטה שלו.

| רכיב | סטטוס | הערה |
|------|-------|------|
| `backend/core` (סוגי קושי, פעולות, מעברים דטרמיניסטיים) | `[מימוש]` | D-028, D-029 (Proposed) |
| `backend/rl/spaces.py`, `backend/rl/episode.py` (אינדקסים, מסכות, סיווג צעד) | `[מימוש]` | `action_mask` נוסף לצורך הסוכן |
| `backend/safety` (שער בטיחות + אילוץ דוגמה) | `[מימוש]` | `[SIM]` בלבד, D-026/D-031 (Proposed) |
| `backend/simulation` (מטופל סינתטי, שישה פרופילים) | `[מימוש]` | `[SIM]`, D-032 (Proposed). `SimulationNumericalError` ו-`profile_at_session` נוספו בהמשך |
| `backend/reward` (reward ניסיוני) | `[מימוש]` `[PROP]` | D-034 (Proposed). כל המשקלים והספים `[SIM]`; הגדרת ה-reward עדיין שאלה פתוחה (A-6) |
| `backend/rl/q_learning.py` (טבלת Q, Q-Learning, epsilon-greedy) | `[מימוש]` `[PROP]` | D-035, D-037, D-038 (Proposed). alpha ו-gamma הם `[REQ]` מהאפיון |
| `backend/rl/dyna_q.py` (Dyna-Q, מודל פנימי, תכנון) | `[מימוש]` `[PROP]` | D-039 (Proposed). מספר צעדי התכנון ניסיוני |
| `backend/training` (runner, הערכה קפואה, כלל בסיס) | `[מימוש]` `[PROP]` | D-036, D-040..D-043 (Proposed) |
| `experiments/` (`demo_simulation`, `reward_curves`, `train_agent`, `run_experiments` + `analysis`, `svg_plot`) | `[מימוש]` | הדגמות וניסוי סינתטי, D-044 (Proposed) |
| `tests/test_learning_docs.py`, `tests/test_learning_examples.py` | `[מימוש]` | בדיקות מכניות של חומר הלימוד (הנתיבים, הסמלים והדוגמאות) |
| Model B (מצב + proxy עייפות) | `[עתידי]` | D-008 Proposed, ממתין לאישור אקדמי |
| כלל עצירת בטיחות, אינדקס סט במצב | `[עתידי]` | שאלות פתוחות Q-16 ו-A-1; קיים רק hook לבדיקות |
| MediaPipe / ניתוח תנועה | `[עתידי]` | D-033: ייצוג הגיאומטריה נשאר מחוץ למנוע ה-RL |
| API, מסד נתונים, Frontend | `[עתידי]` | ה-Frontend מפותח בנפרד על ידי השותף לפרויקט |

מה **לא** קיים, בכנות: הנתונים הם סינתטיים בלבד. אין נתוני מטופלים. ערכי הקושי, הפרופילים, ה-reward והספים הם הנחות הנדסיות `[SIM]` שדורשות בדיקה של איש מקצוע, והתוצאות אינן מראות תועלת שיקומית (`EXPERIMENTS_GUIDE.md`).

## 3. כל מודול: הבעיה ולמה הוא נחוץ

- **`core`**: אפיון המצב מגדיר "רמות", אבל הקוד צריך גם ערכים פיזיים וחוקי מעבר. `core` מחזיק את סוגי הקושי, שבע הפעולות והמעבר הדטרמיניסטי `s' = f(s, a)`.
  הוא נחוץ כדי שהסימולטור והשער לא יצטרכו לייבא קוד RL (D-028).
- **`rl` (spaces, episode)**: טבלת Q דורשת אינדקס שלם למצב ולפעולה, והלמידה דורשת לדעת מתי פרק נגמר ואם מותר לבצע bootstrap. כאן מוגדרים האינדקסים, המסכות (`action_mask`) וסיווג הצעד.
- **`rl` (q_learning, dyna_q)** (עודכן ב-EDU-002): `backend/rl/q_learning.py::QLearningAgent` מחזיק את טבלת Q ומבצע `Q <- Q + alpha * (y - Q)`. הוא רואה רק מספרים שלמים, מספר ממשי ומסכות בוליאניות, ולא יודע מהו מטופל או שער בטיחות. `backend/rl/dyna_q.py::DynaQAgent` יורש ממנו ומוסיף מודל פנימי ועדכוני תכנון. עם אפס צעדי תכנון הוא זהה ל-Q-Learning.
- **`safety`**: האפיון אינו כולל שכבת בטיחות. בלי שכבה עצמאית, סוכן לומד עלול להציע פעולה לא בטוחה. השער בודק כל הצעה ויש לו מילה אחרונה (D-010 Preliminary).
- **`simulation`**: אי אפשר ללמוד על מטופלים אמיתיים בלי נתונים. מטופל סינתטי מייצר ביצועים מקיבולת חבויה מול דרישה פיזית, כך שאפשר לפתח ולבדוק את האלגוריתם. חשוב: הוא נבנה כך שההערכה לא תהיה מעגלית (ראה `DESIGN_DECISIONS.md` §D-032), ולכן אסור לו לייבא את ה-reward או את הסוכן.
- **`reward`** (עודכן ב-EDU-002): הסוכן לומד מ-reward סקלרי, והאפיון (EQ9) מגדיר רק את המרכיבים. `backend/reward/set_reward.py::reward_for_step` מחשב סכום משוקלל של דיוק, איכות תנועה, זמן והשלמה, בונוס לסיום סשן וקנס על נטישה. החבילה לא מייבא דבר מ-`backend`: היא קוראת תצפית דרך טיפוס מבני, ולכן אינה מכירה את הסימולטור. כל המשקלים הם `[SIM]`.
- **`training`** (עודכן ב-EDU-002): מישהו צריך לחבר הכל. `backend/training/runner.py::run_episode` מריץ סשן: מסכה, בחירת פעולה, שער, מעבר, סט של המטופל, reward ולמידה. זו החבילה היחידה שמכירה את כל החבילות האחרות (D-036), ואף חבילה לא מייבאת אותה. `backend/training/evaluation.py` מריץ מדיניות **קפואה** על מטופלים חדשים, ו-`backend/training/baselines.py` מכיל כלל פשוט להשוואה.
- **`experiments`**: צריך דרך לראות שהחלקים עובדים יחד. `demo_simulation` מדפיס את כל מרכיבי הבסיס בלי למידה. `reward_curves` מציג את ה-reward לאורך תרחישים. `train_agent` מאמן סוכן מול מטופל מדומה ומדפיס את התוצאות. `run_experiments` מריץ את הניסוי המלא (ראה `EXPERIMENTS_GUIDE.md`), עם `analysis` (סטטיסטיקה) ו-`svg_plot` (גרפים בספריית התקן).
- **בדיקות** (`tests/`): מגינות על הארכיטקטורה (גבולות חבילות) ועל התנהגות כל מודול. ראה `CODE_MAP.md` §3.

## 4. דיאגרמה D1: ארכיטקטורה מתוכננת

(עודכן ב-EDU-002) הסוכן, ה-reward ושכבת האימון כבר קיימים ולכן מצוירים כקווים מלאים. קווים מקווקווים הם רכיבים עתידיים (מצלמה, MediaPipe, ניתוח תנועה, API, מסד נתונים, Frontend ו-Model B).

```mermaid
flowchart LR
    CAM["מצלמה"]:::future
    MP["MediaPipe Pose"]:::future
    MA["ניתוח תנועה"]:::future
    PM["מדדי ביצוע<br/>(SetObservation)"]
    RW["פונקציית reward<br/>(backend.reward)"]
    RL["סוכן RL<br/>Q-Learning / Dyna-Q"]
    SG["שער בטיחות<br/>SafetyGate"]
    DC["הגדרת קושי<br/>DifficultyConfig"]
    API["API"]:::future
    DB["מסד נתונים"]:::future
    FE["Frontend"]:::future
    SIM["מטופל מדומה<br/>SyntheticPatient"]
    MB["Model B<br/>(מצב + proxy עייפות)"]:::future

    CAM -.-> MP -.-> MA -.-> PM
    SIM --> PM
    PM --> RW
    RW -->|"תגמול r"| RL
    RL -->|"פעולה מוצעת"| SG
    SG -->|"פעולה מבוצעת"| DC
    DC -->|"ExerciseSettings"| SIM
    MB -.-> RL
    DC -.-> API
    API -.-> FE
    API -.-> DB

    classDef future stroke-dasharray: 5 5,stroke:#888,fill:#f6f6f6
```

הערה: כרגע `SIM` מזין את מדדי הביצוע במקום המצלמה. הסוכן, ה-reward והשער ממומשים, וכולם ב-`[SIM]` בלבד. לחיבור הסימולטור, הסוכן והשער בקוד אחראי `training` (ראה D2).

## 5. דיאגרמה D2: ארכיטקטורה ממומשת

החצים מראים תלות מותרת ("A -> B" = A מייבא את B). האכיפה נעשית סטטית ב-`tests/test_package_boundaries.py` (קריאת `ast`, בלי להריץ קוד) ובחוק `CLAUDE.md` §4.
(עודכן ב-EDU-002) נוספו `reward` ו-`training`, וכן הקשתות שנאסרו עבורם. `reward` לא מייבא כלום מ-`backend`, ולכן אין לו חץ יוצא.

```mermaid
flowchart TB
    core["backend.core<br/>אין תלות בחבילות אחרות"]
    rl["backend.rl"]
    safety["backend.safety"]
    sim["backend.simulation"]
    reward["backend.reward<br/>אין תלות ב-backend"]
    training["backend.training<br/>החבילה היחידה שמכירה את כולן"]
    exp["experiments"]

    rl --> core
    safety --> core
    sim --> core
    training --> core
    training --> rl
    training --> safety
    training --> sim
    training --> reward
    exp --> training
    exp --> core
    exp --> rl
    exp --> safety
    exp --> sim
    exp --> reward

    sim -.->|"אסור לייבא"| rl
    sim -.->|"אסור לייבא"| safety
    sim -.->|"אסור לייבא"| reward
    safety -.->|"אסור לייבא"| rl
    rl -.->|"אסור לייבא"| training

    linkStyle 14,15,16,17,18 stroke:#c00,stroke-dasharray: 4 4
```

חצים אדומים מקווקווים = ייבוא **אסור** (נבדק בבדיקה). חצים רגילים = תלות מותרת. חבילת `experiments` אינה מוגבלת בבדיקה, והיא מייבאת את כל מה שהיא צריכה.

כללים שנבדקים (מתוך `FORBIDDEN_IMPORTS`; עודכן ב-EDU-002):
- `core` אסור לו לייבא `rl`, `simulation`, `safety`, `reward`, `training`, וגם mediapipe/cv2/fastapi/starlette/sqlalchemy/sqlite3.
- `rl` אסור לו לייבא `simulation`, `reward`, `safety`, `training` ואת ספריות ה-CV/web/DB (המסכות מגיעות מבחוץ).
- `safety` אסור לו לייבא `rl`, `simulation`, `reward` ו-`training` (השער עצמאי מהסוכן).
- `reward` אסור לו לייבא `rl`, `simulation`, `safety` ו-`training`.
- `simulation` אסור לו לייבא `rl`, `safety`, `reward` ו-`training` (מניעת מעגליות).
- `training` מותר לו לייבא כל חבילה, אך לא ספריות CV/web/DB.
- בנוסף, `backend/rl/q_learning.py` מייבא רק את ספריית התקן ו-NumPy (בדיקה נפרדת).

## 6. פקודות

כל הפקודות מהשורש של המאגר, עם ה-venv הקיים (לא ליצור venv חדש).

| מטרה | פקודה |
|------|-------|
| הדגמת סימולציה (seed 2026) | `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026` |
| אימון קצר של סוכן (עודכן ב-EDU-002) | `.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile limited --episodes 100 --seed 2026` |
| עקומות reward (עודכן ב-EDU-002) | `.venv\Scripts\python.exe -m experiments.reward_curves --seed 2026` |
| ניסוי מהיר (עודכן ב-EDU-002) | `.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir results/quick` |
| כל הבדיקות | `.venv\Scripts\python.exe -m pytest` |
| קובץ בדיקות אחד | `.venv\Scripts\python.exe -m pytest tests/test_transitions.py` |
| מצב שקט | `.venv\Scripts\python.exe -m pytest -q` |

אזהרות נחשבות לשגיאות (`pyproject.toml`). (עודכן ב-EDU-002) בזמן הכתיבה (2026-12-05): 1722 בדיקות עוברות; המספר העדכני נמצא רק ב-[CURRENT_STATE](CURRENT_STATE.md). הניסוי המלא (`run_experiments --seed 2026 --out-dir results/dev008`) נמשך בערך 253 שניות ולכן אינו חלק מהפקודות המהירות.
