# START_HERE: נקודת הכניסה לחומרי הלימוד

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** כל ערך מספרי בקוד, בניסויים ובחומרי הלימוד הוא הנחת סימולציה (`[SIM]`) ולא ערך קליני. רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד). D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed (הצעות הנדסיות שלא אושרו).

## 1. מה זה הפרויקט, בשלוש שורות

מצלמה עם MediaPipe Pose אמורה לעקוב אחרי תרגיל השעון (Clock Exercise) לשיקום הכתף, ומנגנון אדפטיבי על בסיס MDP ו-Dyna-Q אמור להתאים את הקושי לביצועי המטופל.
**מה קיים היום:** backend ב-Python שמממש את מרחב המצבים והפעולות, שער בטיחות עצמאי, מטופל מדומה, reward ניסיונית, סוכני Q-Learning ו-Dyna-Q, runner ואימון, וניסוי השוואה אחד על מטופלים מדומים.
**מה לא קיים:** מצלמה, MediaPipe, API, מסד נתונים, frontend ו-Model B. אין שום טענה קלינית.

## 2. מקרא הסימונים (המקור היחיד; קבצים אחרים מפנים לכאן)

| סימון | משמעות |
|-------|--------|
| `[מימוש]` | קיים בקוד ונבדק |
| `[עתידי]` | לא קיים בקוד |
| `[SIM]` | ערך לסימולציה בלבד: הנחה הנדסית, לא מודל קליני ולא ערך קליני |
| `[PROP]` | הצעה הנדסית שלא אושרה (החלטה בסטטוס Proposed) |
| `[REQ]` | דרישה או ערך מהאפיון (`references/project_specification.docx`) |
| `[EVID, interpreted]` | פרשנות שלנו למקור קיים (למשל Tsiakas 2015), לא ציטוט |
| `(נגזר)` | מספר שחושב בתוך המסמך ממספרים מצוטטים |
| `(עודכן ב-EDU-002)` | משפט מיושן שתוקן ב-EDU-002 |
| `<path>::<symbol>` | הפניה לקוד, למשל `backend/rl/q_learning.py::QLearningAgent.update` |
| `# source:` | קטע קוד שהועתק מהקוד הנוכחי ונבדק בבדיקה אוטומטית |

**סטטוסי החלטות** (`docs/DECISIONS.md`): **Approved** (אושרה: רק D-016..D-019), **Preliminary** (ראשונית, עבודה לפי הבריף: D-001..D-015 בחלקן), **Proposed** (הצעה שממתינה לאישור: D-020..D-044 וגם D-008), **Rejected**. כל מה שאינו Approved ניתן להחלפה ואין להציג אותו כמוחלט.

## 3. סדרי קריאה

**(א) 30 דקות לפני פגישה:** START_HERE, אחר כך [SYSTEM_OVERVIEW](SYSTEM_OVERVIEW.md), [CURRENT_STATE](CURRENT_STATE.md), [DEFENSE_QUESTIONS](DEFENSE_QUESTIONS.md).

**(ב) שעתיים להבנת הקוד:** [CODE_WALKTHROUGH](CODE_WALKTHROUGH.md), [ALGORITHM_GUIDE](ALGORITHM_GUIDE.md), [DATA_FLOW](DATA_FLOW.md), [HANDS_ON_GUIDE](HANDS_ON_GUIDE.md).

**(ג) לפני הגנה:** [DESIGN_DECISIONS](DESIGN_DECISIONS.md), [EXPERIMENTS_GUIDE](EXPERIMENTS_GUIDE.md), [DEFENSE_QUESTIONS](DEFENSE_QUESTIONS.md), [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md).

## 4. כל הקבצים ב-`learning/` ומתי לקרוא אותם

| קובץ | מתי לקרוא |
|------|-----------|
| [START_HERE](START_HERE.md) | עכשיו: מקרא וסדרי קריאה |
| [SYSTEM_OVERVIEW](SYSTEM_OVERVIEW.md) | תמונה כללית: מה קיים, איך החבילות מחוברות, איך מריצים |
| [CURRENT_STATE](CURRENT_STATE.md) | כשחוזרים לעבודה: ענף, שינויים שלא נכנסו ל-commit, איפה נעצרנו, מה הצעד הבא |
| [CODE_WALKTHROUGH](CODE_WALKTHROUGH.md) | כדי לעקוב אחרי סשן אימון אחד בקוד, 14 שלבים |
| [ALGORITHM_GUIDE](ALGORITHM_GUIDE.md) | כשצריך את הנוסחאות ואת הדוגמאות שמחשבים ביד |
| [DATA_FLOW](DATA_FLOW.md) | כשצריך לראות איך נתונים עוברים בין המודולים (דיאגרמות DF-1..DF-7) |
| [CODE_MAP](CODE_MAP.md) | כשמחפשים קובץ, מחלקה או בדיקה |
| [HANDS_ON_GUIDE](HANDS_ON_GUIDE.md) | כדי להריץ ולשנות פרמטרים בעצמכם, 12 תרגילים |
| [EXPERIMENTS_GUIDE](EXPERIMENTS_GUIDE.md) | כדי לקרוא את תוצאות הניסוי ולדעת מה אסור להסיק מהן |
| [Q_LEARNING_VALIDATION](Q_LEARNING_VALIDATION.md) | אימות Q-Learning בשלב 2 (ALG-002): מה נבדק, מה יצא ולמה אין טענת התכנסות לסימולטור |
| [DESIGN_DECISIONS](DESIGN_DECISIONS.md) | כשנשאלים "למה ככה" ומה החלופות (D-022..D-044) |
| [DEFENSE_QUESTIONS](DEFENSE_QUESTIONS.md) | להכנה לשאלות הגנה, 36 שאלות עם תשובות |
| [GLOSSARY](GLOSSARY.md) | כשמונח לא ברור |
| [DEVELOPMENT_JOURNAL](DEVELOPMENT_JOURNAL.md) | כדי להבין איך הפרויקט התפתח ולמה, משימה אחרי משימה |
| [דוח אבן דרך 2](MILESTONE_2_REPORT.md) | סיכום אבן הדרך השנייה (נכתב על ידי ה-Orchestrator): מה נבנה, תוצאות, מה פתוח והצעד הבא |
| [דוח QA-001](QA_001_REPORT.md) | משימת התחזוקה של בדיקת הטיפוסים הסטטית (pyright): מה נמצא, הסיווג, מה תוקן, ואיך חוזרים על הבדיקה (נכתב על ידי ה-Orchestrator) |
| [MORNING_REPORT](MORNING_REPORT.md) | דוח אבן הדרך הראשונה בלבד (נכתב על ידי ה-Orchestrator, אינו מכסה את אבן הדרך השנייה) |

## 5. שלוש פקודות ראשונות

מריצים מתיקיית הפרויקט עם הסביבה הקיימת (PowerShell). הפקודות הורצו ב-EDU-002 ופלטן מצוטט ב-[HANDS_ON_GUIDE](HANDS_ON_GUIDE.md).

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile limited --episodes 100 --seed 2026
```

1. `pytest`: כל הבדיקות עוברות (אזהרות נחשבות לשגיאות). המספר העדכני נמצא ב-[CURRENT_STATE](CURRENT_STATE.md). בדיקת טיפוסים סטטית (כלי פיתוח בלבד, QA-001): `.venv\Scripts\python.exe -m pyright`, תוצאה צפויה 0 שגיאות.
2. `demo_simulation`: מציג את מרחב המצבים, שער הבטיחות והמטופל המדומה (בלי סוכן לומד).
3. `train_agent`: אימון קצר של Q-Learning מול מטופל מדומה, עם פלט שמסכם בלוקים של episodes. זו הדגמה, לא הערכה.

## 6. איפה המצב הנוכחי

- [CURRENT_STATE](CURRENT_STATE.md): ענף, commit אחרון, מה לא נכנס ל-commit, נקודת העצירה והצעד המומלץ הבא.
- [`workflow/STATUS.md`](../workflow/STATUS.md): **הסטטוס הסמכותי** של המשימות. אם הוא סותר קובץ כאן, הוא קובע.
- [`workflow/TASKS.md`](../workflow/TASKS.md): רשימת המשימות.

## 7. מגבלות שכדאי לזכור תמיד

- כל התוצאות סינתטיות. **reward גבוה אינו הוכחה ליתרון שיקומי**, וה-reward הרגיל נוטה להגדרות קלות (easy-bias).
- דיאגרמות Mermaid בקבצים אלה נבדקות מבנית בלבד ולא רונדרו. מומלץ לפתוח כל אחת פעם אחת בתצוגה מקדימה.
- שאלות פתוחות ליועץ ולפיזיותרפיסט מפורטות ב-`docs/ADVISOR_QUESTIONS.md` ומסוכמות ב-[CURRENT_STATE](CURRENT_STATE.md).
