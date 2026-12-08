# דוח אבן דרך 2: Reinforcement Learning, יומן הנדסי וחומרי לימוד

> **אב-טיפוס מחקרי, לא מכשיר רפואי.** כל התוצאות כאן **סינתטיות** (מטופלים מדומים) ואינן קליניות. כל ערך מספרי בקוד ובתיעוד הוא `[SIM]` אלא אם נכתב אחרת. ההחלטות D-020..D-044 הן Proposed; רק D-016..D-019 (תשתית פיתוח) הן Approved.

נכתב על ידי ה-Orchestrator ב-2026-12-05, בסוף אבן הדרך. **שום דבר מאבן דרך 2 לא נכנס ל-commit ולא נדחף.** הסטטוס הסמכותי: [`workflow/STATUS.md`](../workflow/STATUS.md). מצב מפורט לחידוש עבודה: [CURRENT_STATE](CURRENT_STATE.md).

## 1. משימות: מה הושלם ומה לא

| משימה | נושא | Verdict של ה-reviewer | מחזורים |
|-------|------|------------------------|---------|
| שלב 1 | בדיקת אבן דרך 1 ו-checkpoint commit `0c7b9c8` (69 קבצים, באישור הבעלים) | בדיקה של ה-Orchestrator | - |
| DEV-004B | סקירת הגיאומטריה של Clock Exercise (`docs/EXERCISE_GEOMETRY.md`) | APPROVED | 1 |
| DEV-005 | reward ניסיונית (`backend/reward/`) + תיקון overflow בסימולטור | APPROVED | 1 |
| DEV-006 | Q-Learning טבלאי (`backend/rl/q_learning.py`) + runner + CLI | APPROVED | 1 |
| DEV-007 | Dyna-Q (`backend/rl/dyna_q.py`) | CHANGES_REQUIRED, אחר כך APPROVED | 2 |
| DEV-008 | ניסוי pre-registered והערכה (`backend/training/evaluation.py`, `experiments/run_experiments.py`) | APPROVED (מחזור 2 תיקן ניסוח בלבד) | 2 |
| EDU-002 | הרחבת חומרי הלימוד בעברית (7 קבצים הורחבו, 4 חדשים) | APPROVED | 1 |
| DOC-001 | `learning/DEVELOPMENT_JOURNAL.md` ו-`learning/CURRENT_STATE.md` | APPROVED | 1 |

**לא הושלם / לא התחיל (במכוון, מחוץ לתחום):** frontend, MediaPipe וניתוח תנועה, API, אימות משתמשים, מסד נתונים, Model B, כלל עצירת בטיחות (Q-16). אף משימה לא נחסמה.

## 2. מודולים שמומשו בפועל

| קובץ | מה יש בו |
|------|----------|
| `backend/reward/set_reward.py` | `reward_for_step`, `RewardConfig`, `RewardBreakdown`, `RewardOutcome`; רכיבים accuracy, quality, time, completion, בונוס סיום סשן, קנס פרישה, ו-challenge shaping אופציונלי |
| `backend/rl/spaces.py` | `action_mask`: מסכה בוליאנית של פעולות מותרות |
| `backend/rl/q_learning.py` | `QLearningAgent`, `QLearningConfig`, `EpsilonSchedule`: Q-table בגודל 60x7, epsilon-greedy עם מסכה, עדכון TD על הפעולה **שבוצעה** |
| `backend/rl/dyna_q.py` | `DynaQAgent`, `DynaQConfig`, `ModelKind`: מודל של מעברים שנצפו ו-n צעדי planning על זרם אקראי נפרד |
| `backend/training/runner.py` | `run_training`, `make_streams`: הלולאה סוכן, שער בטיחות, מטופל מדומה, reward |
| `backend/training/evaluation.py`, `backend/training/baselines.py` | הערכה קפואה (greedy בלבד, בלי למידה), מדיניות קבועות ו-`RuleBasedPolicy` |
| `backend/simulation/patient.py`, `backend/simulation/profiles.py` | `SimulationNumericalError` (שמירה נומרית), `profile_at_session` |
| `experiments/train_agent.py`, `experiments/reward_curves.py`, `experiments/run_experiments.py`, `experiments/analysis.py`, `experiments/svg_plot.py` | CLI לאימון, עקומות reward, הניסוי המלא, ניתוח bootstrap, גרפים ב-SVG בספרייה הסטנדרטית בלבד |

לא נוספה אף תלות חדשה (`requirements.txt` ו-`pyproject.toml` לא השתנו).

## 3. ארכיטקטורה וזרימת נתונים

`backend.core` בבסיס; `rl`, `safety`, `simulation` ו-`reward` תלויות בו; `training` היא החבילה היחידה שמחברת את כולן; `experiments` תלוי ב-`backend` ולא להפך. `backend.rl` לא מייבא בטיחות, סימולציה או אימון. הכללים נאכפים ב-`tests/test_package_boundaries.py`.

זרימה של סט אחד (פירוט מלא ב-[CODE_WALKTHROUGH](CODE_WALKTHROUGH.md) ודיאגרמות ב-[DATA_FLOW](DATA_FLOW.md)):
1. הסוכן מציע פעולה מתוך המסכה של שער הבטיחות (epsilon-greedy).
2. שער הבטיחות מאשר או דורס אותה (המילה האחרונה שלו); הפעולה **המבוצעת** היא זו שנלמדת.
3. המעבר הדטרמיניסטי מחשב את רמות הקושי החדשות.
4. המטופל המדומה מבצע את הסט ומחזיר `SetObservation` (בלי משתנים חבויים).
5. ה-reward מחושב מהתצפית בלבד; הסוכן מעדכן את ה-Q-table; ב-Dyna-Q גם המודל מתעדכן ו-n צעדי planning רצים.
6. הפרק ממשיך, מסתיים בהשלמת סשן, או נעצר בפרישה (terminal) או בעצירת בטיחות (truncated).

## 4. החלטות והנחות מתמטיות (כולן Proposed)

- **מצב (Model A):** זווית x גודל אזור x חזרות = 5x3x4 = 60 מצבים; 7 פעולות (שינוי ממד אחד ברמה אחת, או KEEP). אינדקס: `(a*n_z + z)*n_r + r`.
- **עדכון:** `Q <- Q + alpha*(y - Q)` כאשר `y = r` במצב terminal, אחרת `y = r + gamma*max Q(s', a')` על הפעולות המותרות בלבד. truncated ממשיך לעשות bootstrap.
- **חקירה:** `epsilon_k = max(epsilon_min, epsilon_0 * d^k)`.
- **Dyna-Q:** מודל LAST_OBSERVATION כברירת מחדל; planning משתמש באותה פונקציית עדכון, רק על זוגות שנצפו. n=0 זהה ביט-לביט ל-Q-Learning (נבדק).
- **reward:** סכום משוקלל של רכיבים ב-[0,1], בונוס סיום 1 וקנס פרישה 5. כל המשקלות `[SIM]` (D-034, Proposed).
- **אקראיות:** `SeedSequence.spawn(3)`: זרם למטופל, זרם לחקירה, זרם ל-planning, ולכן ההשוואות מותאמות.
- רמות Q של Dyna-Q (בערך 39) אינן ברות השוואה ל-Q-Learning: הן נקודת שבת של המודל (אין אינדקס סט ב-Model A). משווים רק בהערכה בסביבה האמיתית.

## 5. תוצאות הניסוי (DEV-008, סינתטי)

6 פרופילים x 10 חזרות x 300 פרקים, seed 2026, ריצה אחת (כ-4.2 דקות). השערות נקבעו מראש ב-`workflow/tasks/DEV-008/PLAN.md` ולא שונו. ה-reviewer חישב מחדש באופן עצמאי את כל רווחי הסמך וה-verdicts, בלי אף אי-התאמה. פירוט: `docs/EXPERIMENTS.md`, והסבר: [EXPERIMENTS_GUIDE](EXPERIMENTS_GUIDE.md).

| שיטה (ממוצע על כל הפרופילים, reward רגיל) | השלמה | פרישה | מדד קושי D | return מהוון |
|------|------|------|------|------|
| fixed_easiest | 1.000 | 0.000 | 0.000 | 14.206 |
| fixed_start | 0.781 | 0.219 | 0.444 | 10.862 |
| rule_based | 0.795 | 0.204 | 0.432 | 10.033 |
| q_learning | 0.885 | 0.115 | 0.426 | 12.389 |
| dyna_q_n100 | 0.937 | 0.063 | 0.343 | 12.876 |

- **H1 (Dyna-Q יעיל יותר בדגימות): לא יציב.** רק n=100 עם ה-reward הרגיל נתמך (4 מ-6 פרופילים, אף אחד לא שלילי); n=5 ו-n=20 לא חד-משמעיים ואף שליליים ב-`limited`. עם challenge reward הכל לא חד-משמעי.
- **H2 (סחיפה לקל):** נתמכת ל-n=20 ול-n=100 בלבד, ולכן ייתכן שהיא תוצר של ה-planning ולא רק של ה-reward.
- **H3 (RL מול חוק קבוע): מעורבת** בכל 8 התנאים. RL משלים יותר סשנים כשיש פרישות, אבל החוק דוחף לקושי גבוה יותר.
- **easy-bias:** `fixed_easiest` מקבל את ה-return הגבוה ביותר בממוצע על הפרופילים, מעל כל לומד. ה-reward הנוכחי מתגמל קלות; זו מגבלה של ה-reward, ולא כוונן כדי להסתיר אותה.

## 6. השוואה בין Q-Learning ל-Dyna-Q

- Dyna-Q עם 100 צעדי planning: השלמה גבוהה יותר (0.937 מול 0.885) ופחות פרישות, אבל **בקושי נמוך יותר** (D 0.343 מול 0.426). חלק מהשיפור הוא הליכה לקל.
- הרווח היחיד שאינו תלוי ב-reward: בפרופיל `fatigue_sensitive` ההשלמה עלתה מ-0.40 ל-0.79 עם n=100.
- planning הופך את המדיניות לפחות יציבה בין חזרות: שיעור החזרות עם אותו מסלול חמדני הוא 0.1-0.3 ל-n=20 ול-n=100, מול 0.6-1.0 ל-Q-Learning.
- Q-Learning נשאר במצב ההתחלה ב-9-10 מ-10 חזרות ב-5 מ-6 פרופילים: 300 פרקים זה מעט למידה.
- **מסקנה זהירה:** אין כאן ראיה ש-Dyna-Q עדיף באופן כללי; יש ראיה שהוא לומד מהר יותר את מה שה-reward הנוכחי מתגמל.

## 7. בדיקות ו-verdicts

- הסוויטה המלאה: **1751 עוברות, 0 נכשלות** בהרצה הסופית של ה-Orchestrator (2026-12-05), אזהרות נחשבות שגיאות. בתחילת אבן הדרך: 855.
- בדיקות עצמאיות של ה-reviewer ב-`tests/review/` לכל משימה, כולל חישוב מחדש של כל תוצאות הניסוי.
- `tests/test_learning_docs.py` בודק את חומרי הלימוד: מבנה Mermaid, קישורים, נתיבים, שמות פונקציות, קטעי קוד מול המקור, פרטיות וסטטוס החלטות. `tests/test_learning_examples.py` מחשב מחדש את הדוגמאות המספריות בעזרת הקוד האמיתי.
- **דיאגרמות Mermaid לא רונדרו** (אין renderer מותקן ולא הותקן אחד). הן נבדקו מבנית בלבד; יש לפתוח אותן בתצוגה מקדימה של VS Code או GitHub.

## 8. שאלות פתוחות

- **גיאומטריה (DEV-004B):** Q-17..Q-21 ב-`docs/MDP_DESIGN.md` (מסגרת הייחוס של השעון, מרכז השעון, אזור כשטח או כסבולת זוויתית, מתי חזרה הושלמה, הגדרת זווית הכתף). A-10..A-12 ו-P-10..P-15 ב-`docs/ADVISOR_QUESTIONS.md`. Model A נשאר בסיס ניסיוני; B ו-C לא מומשו.
- **אקדמיות:** A-1..A-13 ב-`docs/ADVISOR_QUESTIONS.md`. למשל: A-1 (צעד ההחלטה: סט, ניסיון או סשן), A-3 (מגבלת מרקוב של Model A מול Model B), A-5 (שכבת בטיחות עצמאית, פעולה מוצעת או מבוצעת, עצירת בטיחות), A-6 (משקלות ונרמול של EQ9), A-7 (מקור alpha = 0.1 ולוח ה-epsilon), A-13 (הגדרת "קל מדי"). בנוסף Q-6 ו-Q-16 ב-`docs/MDP_DESIGN.md`.
- **קליניות:** P-1..P-16. כל ספי הסימולציה, טווח ה-challenge וספי החוק (0.9 ו-0.6) אינם קליניים וממתינים לאימות.
- **החלטות של הבעלים:** commit של אבן דרך 2; מה לעשות עם `.codex/` ו-`AGENTS.md` (נוצרו מחוץ ל-workflow, לא נכללו ולא נבדקו); מעבר על הדיאגרמות.

## 9. מגבלות ידועות

- הסימולטור פשוט: קיבולת סקלרית, שיפור אקסוגני, בלי כאב ובלי תנועות מפצות. הפרופיל `gradually_improving` גדל בלי גבול בסשנים מאוחרים.
- Model A אינו מרקובי לגמרי (אין אינדקס סט), ולכן רמות Q של Dyna-Q מנופחות והמדיניות החמדנית היא open-loop בתוך סשן.
- 10 חזרות בלבד, bootstrap percentile, ובלי תיקון להשוואות מרובות.
- ה-reward הנוכחי מתגמל קלות (easy-bias).
- תהליך: בקריאה 3b ה-developer הוסיף בדיקות דרך פקודת shell במקום כלי העריכה (בתוך הבעלות שלו, אבל בניגוד להוראות). הקובץ נבדק: תקין, וה-reviewer אישר את התוכן.

## 10. מצב Git

- ענף: `backend-development`. ה-commit האחרון: `0c7b9c8` (אבן דרך 1). `7af6788` ו-`0c7b9c8` **לא נדחפו**. `main` לא נגע.
- `master` ו-`backup/infrastructure-checkpoint`: `6d2587b`.
- כל עבודת אבן דרך 2 (קוד, בדיקות, docs, learning, רשומות workflow) לא ב-commit וממתינה לאישור. הרשימה המלאה: [CURRENT_STATE](CURRENT_STATE.md) סעיף 6.
- `results/` לא במעקב (git-ignored); תוצאות הניסוי המלא ב-`results/dev008/`.

## 11. פקודות להרצה (מתיקיית הפרויקט, PowerShell)

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026
.venv\Scripts\python.exe -m experiments.reward_curves --seed 2026
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026
.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 20 --profile intermediate --episodes 300 --seed 2026
.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir results/quick
.venv\Scripts\python.exe -m experiments.run_experiments
```

הפקודה האחרונה היא הניסוי המלא (כ-4-5 דקות) וכותבת ל-`results/dev008/`.

## 12. סדר קריאה מומלץ

1. [START_HERE](START_HERE.md): מקרא ומסלולי קריאה.
2. [CURRENT_STATE](CURRENT_STATE.md): איפה הפרויקט עומד.
3. [SYSTEM_OVERVIEW](SYSTEM_OVERVIEW.md), ואחריו [DATA_FLOW](DATA_FLOW.md).
4. [CODE_WALKTHROUGH](CODE_WALKTHROUGH.md): 14 הצעדים בקוד האמיתי.
5. [ALGORITHM_GUIDE](ALGORITHM_GUIDE.md): המתמטיקה עם דוגמאות.
6. [HANDS_ON_GUIDE](HANDS_ON_GUIDE.md): תרגילים להרצה בעצמך.
7. [EXPERIMENTS_GUIDE](EXPERIMENTS_GUIDE.md), ואז [DEFENSE_QUESTIONS](DEFENSE_QUESTIONS.md).
8. [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md), [DESIGN_DECISIONS](DESIGN_DECISIONS.md), [CODE_MAP](CODE_MAP.md) ו-[GLOSSARY](GLOSSARY.md) לפי הצורך.

## 13. אבן הדרך הבאה (הצעה בלבד, לא מתחילה אוטומטית)

1. **קודם:** סקירה של הבעלים והחלטה על commit של אבן דרך 2.
2. תשובות היועץ והפיזיותרפיסט/ית לשאלות עם ההשפעה הגדולה ביותר: A-1, A-3, A-5, A-6, Q-6, Q-16 ושאלות הגיאומטריה.
3. בעקבותיהן: תיקון ה-easy-bias ב-reward (למשל challenge shaping מוגדר מחדש) והרצה חוזרת של הניסוי עם pre-registration חדש.
4. אחר כך: DEV-009, ניתוח תנועה עם MediaPipe (Proposed ב-`docs/ROADMAP.md`), בממשק שנשאר נפרד מ-`backend.rl`.
