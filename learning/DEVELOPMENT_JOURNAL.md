# יומן פיתוח (Development Journal)

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד). D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed. כל מספר בקוד, בניסויים וביומן הזה הוא `[SIM]` (הנחת סימולציה, לא ערך קליני). `[מימוש]` = קיים בקוד; `[עתידי]` = לא קיים; `[PROP]` = הצעה הנדסית שלא אושרה.

נכון ל-2026-12-06, בסוף קריאת התיעוד (D2) של משימת התחזוקה QA-001, ש-reviewer אישר אותה (APPROVED, Cycle 1) והיא ממתינה להחלטת הבעלים על commit. הרשומות של DEV-001 עד DOC-001 נכתבו ב-2026-12-05, כשעבודת אבן דרך 2 עדיין לא הייתה ב-commit; מאז היא נכנסה ל-commit 672be78 (ציר הזמן בסעיף 2 נשאר כפי שנכתב, ושם 672be78 עדיין חסר). הסטטוס הסמכותי ב-`workflow/STATUS.md`.

היומן הוא **שחזור** של ההיסטוריה ההנדסית מתוך הקבצים שבמאגר ומתוך Git. הוא אינו changelog: בכל משימה הוא מסביר מה הייתה הבעיה, איך תוכן הפתרון, למה, ומה נשאר פתוח. המצב הנוכחי (איפה עצרנו, מה הצעד הבא) נמצא ב-[CURRENT_STATE](CURRENT_STATE.md). המקרא הכללי של הסימונים ב-[START_HERE](START_HERE.md). הסטטוס הסמכותי של כל משימה הוא `workflow/STATUS.md`.

## תוכן עניינים
1. מקורות וכללי יושרה
2. ציר זמן של Git
3. רשומות לפי סדר כרונולוגי: DEV-001, DEV-001B, RES-002, DEV-002, DEV-003, DEV-004, EDU-001, DEV-004B, DEV-005, DEV-006, DEV-007, DEV-008, EDU-002, DOC-001, ואחריהן משימת התחזוקה QA-001
4. אי-התאמות שנמצאו בין המקורות

## 1. מקורות וכללי יושרה

| סוג עובדה | מקור | הערה |
|-----------|------|------|
| היקף משימה, תאריך יצירה | `workflow/tasks/DEV-002/TASK.md` (וכן הלאה לכל משימה) | נכתב על ידי ה-Orchestrator |
| תכנון, חלופות, נוסחאות | PLAN.md של המשימה | נכתב על ידי ה-planner |
| קבצים שהשתנו, ספירת בדיקות | IMPLEMENTATION.md | נכתב על ידי ה-developer |
| ממצאים (R-n) ופסק דין | REVIEW.md | נכתב על ידי ה-reviewer |
| נימוק להחלטה | `docs/DECISIONS.md` (D-xxx) | סטטוס ההחלטה נקבע שם |
| commits | `git log`, `git show --stat` (בלי שם מחבר ובלי כתובת דוא"ל) | "תאריך commit" הוא תאריך ה-commit, לא תאריך העבודה |

כללים:
- כל נימוק וכל חלופה מצוטטים ממקור (D-xxx, סעיף ב-PLAN, ממצא R-n). מה שלא תועד מסומן **לא ידוע (unknown)**. לא הומצאו תאריכים, סיבות, ממצאי review או commits.
- "תאריך" ביומן הוא תאריך שכתוב בקובץ המצוטט או תאריך commit (מסומן). בשום מקור אין שעה למשימות, ולכן סדר הרשומות באותו יום נגזר מסדר אבן הדרך (D-021, `workflow/TASKS.md`) ולא משעון.
- מספרים מועתקים מהמסמכים המצוטטים. קטע קוד המסומן `# source:` הועתק מהקוד הנוכחי. מספר שחושב כאן מסומן `(נגזר)`.
- הפרטיות: אין שמות אישיים, כתובות דוא"ל, נתיבים מוחלטים או נתוני מטופלים. מדברים על "היועץ האקדמי", "הפיזיותרפיסט/ית" ו"השותף לפרויקט".

## 2. ציר זמן של Git

הנתונים מ-`git log --all --format="%h %ad %d %s" --date=short` ומ-`git show --stat` (נבדקו ב-2026-12-05).

| hash | תאריך commit | ענפים (בעת הכתיבה) | נושא | מה הוא מכיל (לפי `git show --stat`) |
|------|--------------|--------------------|------|---------------------------------------|
| `92d7a80` | 2026-04-13 | (היסטוריה רשמית, ב-origin/main) | Initial commit | README.md בן 2 שורות |
| `d5881b3` | 2026-08-23 | (כנ"ל) | Add files via upload | קובץ docx אחד (שם עברי) |
| `7f29d76` | 2026-08-23 | (כנ"ל) | Add files via upload | FINAL PROJECT.docx |
| `d4fa6ea` | 2026-11-21 | origin/main, origin/backend-development | Add files via upload | מצגת pptx |
| `6d2587b` | 2026-12-04 | `master`, `backup/infrastructure-checkpoint` | Add project infrastructure and multi-agent development workflow | 39 קבצים: DEV-001 (שלד, הגדרות, docs, בדיקת smoke) ו-DEV-001B (סוכנים, hook, workflow). root commit בלי הורה |
| `7af6788` | 2026-12-04 | (בהיסטוריית `backend-development`) | אותו נושא | אותם 39 קבצים, cherry-pick מעל `d4fa6ea`; ההבדל היחיד הוא README.md (קונפליקט add/add) |
| `0c7b9c8` | 2026-12-05 | `backend-development` (HEAD) | Add research review, Model A, transitions, safety layer, simulator and learning docs | 69 קבצים: RES-002, DEV-002, DEV-003, DEV-004, EDU-001 |
| (אין) | (אין) | working tree של `backend-development` | **לא נכלל ב-commit** | אבן דרך 2: DEV-004B עד DEV-008 וגם EDU-002 ו-DOC-001 |

הערות מ-`git branch -vv` ו-`git status -sb`: `backend-development` נמצא 2 commits לפני `origin/backend-development` (`7af6788` ו-`0c7b9c8` לא נדחפו). `main` לא נגע. `master` ו-`backup/infrastructure-checkpoint` מצביעים על `6d2587b` ואין להם מקבילה מרוחקת. מקור נוסף לאותה היסטוריה: `learning/MORNING_REPORT.md` סעיף 3 (דוח אבן הדרך הראשונה; הוא אינו מכסה את אבן הדרך השנייה).

```mermaid
flowchart LR
    c1["92d7a80: Initial commit, 2026-04-13"] --> c2["d5881b3: upload, 2026-08-23"]
    c2 --> c3["7f29d76: upload, 2026-08-23"]
    c3 --> c4["d4fa6ea: upload, 2026-11-21 (origin/main)"]
    c4 --> c6["7af6788: infrastructure, cherry-pick, 2026-12-04"]
    c6 --> c7["0c7b9c8: milestone 1, 2026-12-05 (HEAD)"]
    c7 -.-> wt["milestone 2: not committed (working tree)"]
    c5["6d2587b: infrastructure root commit, 2026-12-04 (master, backup)"]
    classDef future stroke-dasharray: 5 5
    class wt future
```
מקרא: קו מקווקו = עבודה שעדיין לא ב-commit. `6d2587b` הוא commit שורש נפרד (נקודת שחזור) ואינו הורה של `7af6788`.

---

## DEV-001: תשתית הפרויקט (Project infrastructure)

| שדה | ערך |
|-----|-----|
| תאריכים | תאריך העבודה: **לא ידוע (unknown)**. תאריך commit של התוצר: 2026-12-04 (`6d2587b`) |
| verdict ו-review | אין. למשימה לא היו PLAN או review (היא קדמה לתהליך ה-workflow, `workflow/TASKS.md`) |
| commit | `6d2587b`, `7af6788` (יחד עם DEV-001B; אי אפשר להפריד ביניהן לפי Git) |
| החלטות | D-001..D-012 (Preliminary, מקור: "DEV-001 brief", ו-D-008 Proposed); D-013..D-015 (Proposed, מקור: "DEV-001 implementation") |
| בדיקות אחרי המשימה | 8 (בדיקת smoke; מקור: ספירת הבסיס ב-`workflow/tasks/DEV-001B/IMPLEMENTATION.md`) |
| קבצים | אין תיקיית משימה. הראיות: `docs/DECISIONS.md`, `docs/ROADMAP.md`, `README.md`, `pyproject.toml`, `requirements.txt`, `tests/test_smoke.py`, `git show --stat 6d2587b` |

### 1. מה היה קיים לפני
במאגר היו רק ה-commits הרשמיים: README קצר ושלושה קבצים בינאריים (שני מסמכי docx ומצגת pptx; ראו הציר). לא היה קוד, סביבת בדיקות או מסמכי תכנון.

### 2. הבעיה שנפתרה
צריך היה שלד Python הניתן לשחזור, כללי ארכיטקטורה ומקום למסמכי תכנון, לפני שמתחילים לכתוב אלגוריתם. נוסח ה-brief המקורי **אינו במאגר (unknown)**; ההחלטות D-001..D-012 מצטטות אותו רק כמקור.

### 3. איך תוכנן הפתרון
שלד שלוש חבילות (`backend/core`, `backend/rl`, `backend/simulation`), `pyproject.toml` עם בדיקות שמתייחסות לאזהרות כשגיאות, `requirements.txt` עם גרסאות מדויקות, `.gitignore` שמוציא `references/` ו-`results/`, מסמכי `docs/` ובדיקת smoke אחת. הסיבות לתכנון עצמו: ראו נקודה 5.

### 4. קבצים ורכיבים שנוצרו או שונו
לפי `git show --stat 6d2587b`: `backend/__init__.py`, `backend/core/__init__.py`, `backend/rl/__init__.py`, `backend/simulation/__init__.py`, `pyproject.toml`, `requirements.txt`, `.gitignore`, `scripts/extract_docx_text.py`, `tests/test_smoke.py`, `docs/DECISIONS.md`, `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`, `docs/ROADMAP.md`, `README.md`, `CLAUDE.md`. אותו commit מכיל גם את קבצי DEV-001B (סוכנים, hook, workflow), ולכן `CLAUDE.md` (155 שורות) כולל כבר את סעיף 10. מי כתב כל קובץ: **לא ידוע (unknown)**.

```python
# source: pyproject.toml
[tool.pytest.ini_options]
testpaths = ["tests"]
xfail_strict = true
filterwarnings = ["error"]
```
כל אזהרה היא כשל (D-015). קטע TOML זה מוצג בבלוק python לפי מוסכמת היומן.

### 5. למה נבחר המימוש
D-013: גרסאות מדויקות ב-`requirements.txt` כדי שהתוצאות האקדמיות יהיו ניתנות לשחזור. D-014: מסמכי הייחוס, תוצאות והקלטות מוחרגים מ-Git (נתוני מטופלים, ואולי אי אפשר לפרסם את המסמכים). D-015: אזהרות NumPy עלולות להסתיר בעיות נומריות. הנימוק ל-D-001..D-012 מעבר ל-"DEV-001 brief": **לא ידוע (unknown)**.

### 6. חלופות שנשקלו
D-013: טווחי גרסאות בלבד (נדחה, כי ההתקנה לא הייתה ניתנת לשחזור). D-014: חריג מפורש ל-`*.npy` או `*.pkl` אם יידרש fixture קטן (trade-off מתועד). חלופות ל-D-001..D-012 ול-D-015: **לא ידוע (unknown)**.

### 7. החיבור לקוד הקיים
זו המשימה הראשונה, ולכן אין קוד קודם. החבילות שנוצרו הן הבסיס של כל מה שבא אחריה, והכלל D-005 (`backend.rl` בלי MediaPipe, FastAPI או מסדי נתונים) נאכף מאז בבדיקת smoke ובהמשך ב-`tests/test_package_boundaries.py` (DEV-002).

### 8. זרימת הנתונים
לא רלוונטי (תשתית: אין לוגיקה בזמן ריצה). הקשר היחיד הוא מבנה ה-imports בין החבילות, ראו סעיף 4 ב-`CLAUDE.md`.

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m pytest`. את הטקסט של מסמך הדרישות מחלצים בעזרת `scripts/extract_docx_text.py` (הפקודה המדויקת ב-`CLAUDE.md` סעיף 2).

### 10. איך נבדק
`tests/test_smoke.py`: גרסת Python 3.11, זמינות NumPy, ייבוא כל חבילה עם docstring, קיום `__version__` ובדיקה ש-`backend.rl` לא טוען ספריות CV, web או מסד נתונים. הספירה "8 passed" היא נקודת הבסיס שמצוטטת ב-DEV-001B. לא היה review בלתי תלוי למשימה זו.

### 11. מגבלות שנותרו
D-015 מציין שהמגן בודק רק בזמן ייבוא החבילה (DEV-002 הוסיפה בדיקת גבולות סטטית). החלטות D-001..D-012 נשארו Preliminary. לא היה PLAN או review, ולכן אין ממצאים לצטט.

### 12. היכן נעצר הפיתוח
README באותה תקופה אומר "Infrastructure only". הצעד הבא בפועל היה תשתית הסוכנים (DEV-001B).

### 13. במה תלויה המשימה הבאה
DEV-001B נשענת על `pyproject.toml`, על ה-venv ועל מבנה התיקיות (`tests/review/`, `workflow/`) שנוספו באותו commit.

---

## DEV-001B: תשתית פיתוח מרובת סוכנים (Multi-agent development infrastructure)

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-04; מחזור 1 ו-2 של IMPLEMENTATION ו-REVIEW: 2026-12-04 |
| verdict ו-review | מחזור 1: CHANGES_REQUIRED; מחזור 2: APPROVED (2 מחזורי review) |
| commit | `6d2587b`, `7af6788` |
| החלטות | D-016..D-019 (Approved על ידי הבעלים ב-2026-12-04, לתשתית הפיתוח בלבד) |
| בדיקות אחרי המשימה | 441 passed (REVIEW מחזור 2); מפתח: 297 (IMPLEMENTATION מחזור 1) |
| קבצים | [TASK](../workflow/tasks/DEV-001B/TASK.md) · [PLAN](../workflow/tasks/DEV-001B/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-001B/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-001B/REVIEW.md) |

### 1. מה היה קיים לפני
שלד DEV-001, `CLAUDE.md` וחבילות ריקות. לא היו סוכנים, כללי בעלות על קבצים, תבניות או תהליך review.

### 2. הבעיה שנפתרה
ה-brief ביקש workflow חוזר לכל הפרויקט (planner, developer, reviewer) עם בעלות מפורשת על קבצים. הוראות בטקסט בלבד אינן ניתנות לאכיפה (D-017, הקשר). לכן נדרש מנגנון טכני.

### 3. איך תוכנן הפתרון
ה-Orchestrator מימש ישירות את הסוכנים, ה-hook, קבצי workflow והתבניות (הסוכנים לא יכולים לבנות את עצמם: "Bootstrap note" ב-TASK). אחר כך שלושת הסוכנים אימתו את התשתית על משימה קטנה: ה-planner כתב תוכנית אימות, ה-developer כתב את `tests/test_workflow_infrastructure.py`, וה-reviewer בדק הכול. כל סוכן ניסה בכוונה כתיבה אחת מחוץ לבעלותו כדי להוכיח שה-hook חוסם.

```mermaid
flowchart LR
    plan["planner: PLAN.md"] --> gate{"approval gate (human)"}
    gate --> dev["developer: code, tests, IMPLEMENTATION.md"]
    dev --> rev["reviewer: REVIEW.md"]
    rev -->|"CHANGES_REQUIRED, up to 3 cycles"| dev
    rev -->|"APPROVED"| done["Orchestrator: STATUS.md"]
```
מקרא: זהו מחזור העבודה כפי שמתואר ב-`workflow/WORKFLOW.md` ו-`CLAUDE.md` סעיף 10.

### 4. קבצים ורכיבים שנוצרו או שונו
`.claude/agents/{planner,developer,reviewer}.md`, `.claude/hooks/enforce_file_ownership.py`, `workflow/STATUS.md`, `workflow/TASKS.md`, `workflow/WORKFLOW.md`, תבניות PLAN, IMPLEMENTATION, REVIEW ו-TASK בתיקיית `workflow/templates/PLAN.md` ודומיהן, `tests/review/__init__.py`, `tests/test_workflow_infrastructure.py` (289 מקרי בדיקה אחרי parametrisation), שלושה קבצי בדיקה של ה-reviewer ב-`tests/review/`, עדכון `CLAUDE.md` ומסמכי `docs/`. מי יצר מה: חלק ה-Orchestrator (סוכנים, hook, workflow) וחלק ה-developer (קובץ הבדיקות) מתועדים ב-TASK וב-IMPLEMENTATION.

```python
# source: .claude/hooks/enforce_file_ownership.py
def main(argv: list[str]) -> int:
    """Entry point. Fails closed: any unexpected exception yields exit 2 (DR-1)."""
    try:
        return _run(argv)
    except Exception as exc:  # e.g. RecursionError on deeply nested JSON
        ...
        return 2
```
ה-hook חוסם (exit 2) כל קלט שאינו ניתן לפרשנות. חלק מהתיקון הזה הוסיף ה-Orchestrator אחרי ממצא R-1 במחזור 1.

### 5. למה נבחר המימוש
D-017: לכל סוכן רשימת כלים מותרים ו-hook מסוג PreToolUse שרץ לפני כל Write, Edit או NotebookEdit. D-018: ל-planner אין shell, כדי שלא יוכל לעקוף את ה-hook. D-019: בדיקות ה-reviewer נמצאות ב-`tests/review/` ורצות עם הסוויטה הרגילה. DR-1: ה-hook נכשל סגור (fail closed), החלטת הבעלים בשער A (TASK, Approvals log).

### 6. חלופות שנשקלו
D-017: worktrees נפרדים לכל סוכן (כבד יותר ומסבך את ה-review של עץ עבודה אחד) והוראות בלבד (לא ניתנות לאכיפה). D-018: ללא חלופה מתועדת מעבר לשימוש ב-shell. הנימוק לחלופות נוספות ב-PLAN (549 שורות): **לא נקרא במלואו ליומן; לא ידוע (unknown)** מעבר למצוטט.

### 7. החיבור לקוד הקיים
`pyproject.toml` מטפל באזהרות כשגיאות ו-`tests/` נאסף כולו, כולל `tests/review/` (בדיקות DR-4 מוודאות שאף הגדרה לא מחריגה אותה). `scripts/extract_docx_text.py` של DEV-001 נבדק כאן בעזרת docx סינתטי.

### 8. זרימת הנתונים
כל קריאת Write של סוכן נשלחת כ-JSON ל-hook (stdin), ה-hook מחשב נתיב יחסי לשורש הפרויקט, משווה לתבניות הבעלות של התפקיד, ומחזיר exit 0 (מותר) או 2 (חסום, עם הסבר ב-stderr).

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m pytest tests/test_workflow_infrastructure.py`. ניסיון חסימה אמיתי מתועד ב-IMPLEMENTATION (סעיף Enforcement probe): כתיבה של developer ל-`tests/review/` נחסמה.

### 10. איך נבדק
קבוצות A עד J ב-PLAN: הגדרות סוכנים, ה-hook (מטריצה של 47 נתיבים כפול 3 תפקידים), traversal, נתיבים עבריים, כשל סגור, בעלות זרה, תבניות ו-`extract_docx_text`. ה-reviewer הוסיף בדיקות עצמאיות, ובמחזור 1 מצא שה-hook נכשל פתוח (fail open) על JSON מקונן עמוק (R-1, חמור, פסק דין CHANGES_REQUIRED). אחרי התיקון של ה-Orchestrator: 441 בדיקות עוברות וה-verdict במחזור 2 APPROVED.

### 11. מגבלות שנותרו
ממצאים פתוחים ללא פעולה: R-2 (נתיב `\\?\` נחסם עם הודעה לא מדויקת), R-3 (זרם נתונים חלופי NTFS על התיקייה `tests/review`), R-5 (ניסוח docstring). מגבלות מתועדות ב-D-017: אם ה-hook לא יכול לעלות כלל (למשל `.venv` חסר) הכתיבה מותרת; Bash יכול לכתוב קבצים; הסשן הראשי (Orchestrator) אינו מוגבל.

### 12. היכן נעצר הפיתוח
D-016..D-019 אושרו על ידי הבעלים אחרי ה-verdict. התשתית נכנסה ל-commit `6d2587b` ואז ל-`7af6788`.

### 13. במה תלויה המשימה הבאה
כל המשימות הבאות רצות במחזור plan, gate, implement, review, וכותבות רק בקבצים שבבעלותן.

---

## RES-002: סקירת מסמכי הייחוס ותיקוף עיצוב ה-MDP

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-04; מחזור 1: 2026-12-04 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | `0c7b9c8` |
| החלטות | D-020..D-027 (כולן Proposed) |
| בדיקות אחרי המשימה | 441 passed (משימת תיעוד; אין שינוי בקוד) |
| קבצים | [TASK](../workflow/tasks/RES-002/TASK.md) · [PLAN](../workflow/tasks/RES-002/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/RES-002/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/RES-002/REVIEW.md) |

### 1. מה היה קיים לפני
`docs/MDP_DESIGN.md` ראשוני עם באנר ו-`docs/RESEARCH_NOTES.md` קצר (58 שורות; `git show --stat 6d2587b`). מסמכי הייחוס עצמם נמצאים מחוץ ל-Git.

### 2. הבעיה שנפתרה
לפני כתיבת קוד RL צריך להפריד בין דרישות המקור, עדויות אקדמיות מאומתות, הצעות הנדסיות, הנחות סימולציה והחלטות שדורשות אישור אקדמי או קליני (TASK). בלי הפרדה כזאת קל להציג הנחה כדרישה.

### 3. איך תוכנן הפתרון
PLAN §4: חמישה שלבים. שכתוב MDP_DESIGN בארבע-עשרה פרקים עם מקרא תוויות; RESEARCH_NOTES עם ממצאים F-1..F-15, הנחות עבודה והגבלות; שורות החלטה D-020..D-027; ROADMAP עם סדר אבן הדרך; ורשימת שאלות ליועץ ולפיזיותרפיסט. התוויות המוגדרות ב-`docs/MDP_DESIGN.md`: `[REQ]` (דרישה מקורית), `[EVID]` (עדות אקדמית מאומתת, עם סעיף ועמוד), `[PROP]`, `[SIM]`, `[APPROVAL]`.

### 4. קבצים ורכיבים שנוצרו או שונו
`docs/MDP_DESIGN.md` (נכתב מחדש; 274 שורות לפי IMPLEMENTATION), `docs/RESEARCH_NOTES.md`, `docs/DECISIONS.md` (D-020..D-027 והערות טקסט בלבד ל-D-006 ו-D-008), `docs/ROADMAP.md`, `docs/ADVISOR_QUESTIONS.md` (חדש; שאלות A-1..A-9 ו-P-1..P-9). קוד ובדיקות לא שונו. קטע קוד: לא רלוונטי (משימת תיעוד).

### 5. למה נבחר המימוש
D-022: הפרדה בין מעבר קושי דטרמיניסטי לבין תוצאת מטופל סטוכסטית, כי כך המעבר ניתן לבדיקה והאקראיות נמצאת היכן שהיא שייכת. D-023: episode הוא session, ו-safety stop נפרד מ-patient quit כדי שה-Quit Penalty לא יעניש עצירת בטיחות. D-025: פעולה מחוץ לגבולות נדחית במפורש ולא הופכת ל-KEEP, כי זה היה משחית את אות הלמידה. D-027: ערכי הקושי של ה-brief משמשים לסימולציה בלבד ומסומנים `[SIM]`.

### 6. חלופות שנשקלו
D-022: גרעין סטוכסטי יחיד על הקושי (נדחה לעת עתה, כי הוא היה מסתיר שהביצועים נכנסים רק דרך התגמול). D-024: מתן שמות לפעולות לפי קושי (HARDER, EASIER) מסתיר את הגודל הפיזיקלי. D-020: להשאיר את הקובץ הישן כייחוס (אין השפעה על אבן הדרך). חלופות ל-D-026: **לא ידוע (unknown)**.

### 7. החיבור לקוד הקיים
אין קוד חדש. המסמכים מגדירים את החוזה שאליו DEV-002 עד DEV-004 התיישרו (אינדוקס מצבים, פעולות, מעברים, episode) ואת רשימת השאלות הפתוחות Q-1..Q-15.

### 8. זרימת הנתונים
לא רלוונטי (משימת תיעוד).

### 9. איך להריץ ולהתנסות
לא רלוונטי (תיעוד). אפשר לקרוא את `docs/MDP_DESIGN.md` §0 (מקרא) ואת `docs/ADVISOR_QUESTIONS.md`.

### 10. איך נבדק
ה-reviewer השווה את ציטוטי Tsiakas למסמך ה-PDF (כולל סעיף ועמוד), 25 ציטוטים מהמפרט, 9 הפניות לשורות הריאיון ו-5 אפיוני NotebookLM, וכולם נמצאו נכונים (REVIEW, סעיף Verdict). ה-developer לא הצליח לפתוח את ה-PDF בעצמו ודיווח על כך כסטייה (IMPLEMENTATION). `git diff docs/DECISIONS.md` לא הראה שורות שהוסרו.

### 11. מגבלות שנותרו
ממצאים פתוחים, לא חוסמים: R-1 (טענת הדטרמיניזם ב-§6 תלויה בלמידה מהפעולה שבוצעה, Q-6), R-2 (האם safety stop הוא terminal או truncation; נסגר בהמשך ב-D-030, עדיין פתוח כ-Q-16), R-3 (חסרים מספרי עמוד בשלוש שורות). נוסף: `references/extracted/tsiakas_2015.txt` אינו כולל איורים, טבלאות ונוסחאות מוצגות.

### 12. היכן נעצר הפיתוח
כל שאלות היועץ והפיזיותרפיסט נשארו פתוחות. אין ערך קליני, והתוויות מבדילות בין עובדה להצעה.

### 13. במה תלויה המשימה הבאה
DEV-002 מממשת את Model A כפי שהוגדר כאן (D-024, D-025, D-027).

---

## DEV-002: מרחב המצבים והפעולות (Model A)

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-04; מחזור 1: 2026-12-04 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | `0c7b9c8` |
| החלטות | D-028 (Proposed) |
| בדיקות אחרי המשימה | 615 (developer, יחד עם DEV-003); 656 (reviewer, לשתי המשימות) |
| קבצים | [TASK](../workflow/tasks/DEV-002/TASK.md) · [PLAN](../workflow/tasks/DEV-002/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-002/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-002/REVIEW.md) |

### 1. מה היה קיים לפני
חבילות ריקות עם docstring בלבד ומסמך העיצוב של RES-002. אין טיפוסי מצב, פעולה או קונפיגורציית קושי.

### 2. הבעיה שנפתרה
ל-Q-table צריך מרחב מצבים סופי עם אינדקס יציב ומרחב פעולות מוגדר. המצב ב-Model A הוא שלוש רמות קושי: זווית יעד, גודל אזור יעד וחזרות.

### 3. איך תוכנן הפתרון
`DifficultyState` (שלוש רמות שלמות, immutable), `DifficultyConfig` (ערכים פיזיקליים לכל רמה), `Action` (7 פעולות עם KEEP יחיד) ו-`StateSpace` שמתרגם מצב לאינדקס שורה-ראשית: `(a * n_zone + z) * n_reps + r`. הערכים של ה-SIM היו 5, 3, 4 רמות, כלומר 60 מצבים ו-7 פעולות (D-027).

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/core/difficulty.py`, `backend/core/actions.py`, `backend/rl/spaces.py`, בדיקות `tests/test_difficulty.py`, `tests/test_actions.py`, `tests/test_spaces.py` ו-`tests/test_package_boundaries.py`, וכן הערות ב-`docs/MDP_DESIGN.md` והחלטה D-028.

```python
# source: backend/rl/spaces.py
def index_of(self, state: DifficultyState) -> int:
    self._config.validate_state(state)
    _, n_zone, n_reps = self.shape
    return (state.target_angle_level * n_zone + state.target_zone_level) * n_reps + (
        state.repetitions_level
    )
```
דוגמה מספרית: המצב `(2, 1, 1)` מקבל אינדקס `(2*3+1)*4+1 = 29` (גזור; ה-reviewer חישב ידנית אותה נוסחה גם עבור `(4, 2, 3) = 59`, REVIEW). זה המצב ההתחלתי שבו משתמשים ההדגמות הבאות.

### 5. למה נבחר המימוש
D-028: טיפוסי הקושי והפעולות ב-`backend.core` ורק האינדוקס המספרי ב-`backend.rl`, כדי שהסימולטור ושכבת הבטיחות לא יצטרכו לייבא קוד RL (D-010, D-026). `Action` הוא Enum רגיל ולא int, כדי ש-`Action.KEEP` לא יוכל להתבלבל עם אינדקס (בדיקה של ה-reviewer).

### 6. חלופות שנשקלו
D-028: הכול ב-`backend.rl` (נדחה: שכבת הבטיחות והסימולטור היו מייבאים קוד RL). חלופות לצורת הנוסחה: **לא ידוע (unknown)** (PLAN §4.4 מגדיר אותה בלי חלופות מתועדות ביומן).

### 7. החיבור לקוד הקיים
בונה על D-024 ו-D-027 של RES-002. DEV-003 ממשיכה על אותם טיפוסים ואף הרחיבה באותה קריאה את טבלת `FORBIDDEN_IMPORTS` בשורת `safety`.

### 8. זרימת הנתונים
`DifficultyState` (רמות) ל-`DifficultyConfig.settings_for` (ערכים פיזיקליים: זווית, סובלנות, חזרות) ול-`StateSpace.index_of` (מספר שלם לשורה ב-Q-table). הפעולה כמספר מתקבלת מ-`action_index`.

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m pytest -q tests/test_difficulty.py tests/test_actions.py tests/test_spaces.py` (98 עוברות לפי IMPLEMENTATION). ההדגמה `experiments/demo_simulation.py` (DEV-004) מציגה את המצבים.

### 10. איך נבדק
בדיקות developer לשינויי רמות, לתקינות קונפיגורציה ולהתאמה בין אינדקס למצב; בדיקת גבולות AST. ה-reviewer הוסיף בדיקות bijection על 12 צורות אקראיות עם seed, ומצא שהכול עובר (REVIEW).

### 11. מגבלות שנותרו
R-1 (שורת `core` בבדיקת הגבולות לא אסרה ספריות CV, web או מסד נתונים; **נפתר** ב-DEV-004), R-2 (`_is_plain_int` משוכפל, לא חוסם). הערכים של ה-SIM אינם מזוהים עם שעות שעון או זוויות אנטומיות (Q-11).

### 12. היכן נעצר הפיתוח
Model A קיים כטיפוסים ואינדקסים. אין עדיין מעברים, שכבת בטיחות או סימולטור.

### 13. במה תלויה המשימה הבאה
DEV-003 דורשת `DifficultyState`, `Action` ו-`DifficultyConfig` כדי להגדיר פעולות חוקיות ומעברים.

---

## DEV-003: מודל מעברים (transition model) ושכבת בטיחות

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-04; מחזור 1: 2026-12-04 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | `0c7b9c8` |
| החלטות | D-029, D-030, D-031 (כולן Proposed) |
| בדיקות אחרי המשימה | 615 (developer); 656 (reviewer, לשתי המשימות) |
| קבצים | [TASK](../workflow/tasks/DEV-003/TASK.md) · [PLAN](../workflow/tasks/DEV-003/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-003/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-003/REVIEW.md) |

### 1. מה היה קיים לפני
טיפוסי Model A ואינדוקס (DEV-002). לא הייתה הגדרה של פעולה חוקית, של מעבר או של מה קורה כשסט נגמר.

### 2. הבעיה שנפתרה
שלוש בעיות: (א) מה מצב הקושי הבא לאחר פעולה; (ב) מי מחליט שפעולה אסורה, ובאופן בלתי תלוי בסוכן; (ג) מה מסיים episode ואיך זה נראה לאלגוריתם (terminal מול truncated).

### 3. איך תוכנן הפתרון
פונקציות טהורות ב-`backend/core/transitions.py` (`valid_actions`, `apply_action`); `make_transition` ב-`backend/rl/episode.py` עם סדר קדימות: safety stop, ואחריו patient quit, ואחריו session completed, ואחריו continue; חבילה חדשה `backend/safety` עם `SafetyGate` וממשק אילוצים. הצעה פוגענית (מחוץ לגבולות) מעלה שגיאה; הצעה חוקית אך אסורה מוחלפת ב-KEEP.

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/core/transitions.py`, `backend/rl/episode.py`, `backend/safety/__init__.py`, `backend/safety/constraints.py`, `backend/safety/gate.py`, `tests/test_transitions.py`, `tests/test_episode.py`, `tests/test_safety.py`, שורת `safety` ב-`tests/test_package_boundaries.py`, שורה ב-`tests/test_smoke.py`, והחלטות D-029..D-031 ב-`docs/DECISIONS.md`.

```python
# source: backend/safety/gate.py
ensure_action(proposed_action)
if not is_valid_action(state, proposed_action, self._config):
    raise InvalidActionError(state, proposed_action)
...
if not rejecting:
    return SafetyDecision(proposed_action, proposed_action, False, ())
return SafetyDecision(proposed_action, FALLBACK_ACTION, True, rejecting)
```
דוגמה מספרית (הדגמת `experiments/demo_simulation.py`, ב-IMPLEMENTATION של DEV-004): בקונפיגורציית [SIM] עם `LevelRangeConstraint` בין `(0,1,0)` ל-`(3,2,2)`, במצב `(3,1,1)` ההצעה `INCREASE_ANGLE` הוחלפה ב-`KEEP` עם הסיבה `level_range`. ספירה (REVIEW): סך הפעולות החוקיות הוא 326 (60 מצבים) עם 4 פעולות בפינה ו-7 בפנים (גזור בידי ה-reviewer: 60 + 96 + 80 + 90).

### 5. למה נבחר המימוש
D-029: לוגיקת המעברים ב-`backend.core` ושכבת הבטיחות בחבילה נפרדת התלויה רק ב-core (CLAUDE.md §4). D-030: safety stop הוא truncation (מותר bootstrapping) ו-patient quit הוא terminal; safety stop גובר, כי עצירה שנכפתה מבחוץ אינה חלק מדינמיקת המטופל, ו-terminal בלי קנס היה נראה כדרך מילוט. D-031: ההצעות הפגומות הן באג של הסוכן (שגיאה), וכל אילוץ חייב לאפשר KEEP כדי שהקבוצה המותרת לא תהיה ריקה.

### 6. חלופות שנשקלו
D-030: להתייחס ל-safety stop כ-terminal (הוא יכול להסתיר שהקושי היה גבוה מדי; Q-16 ו-A-5 נשארו פתוחים לשאלה). D-031: אין חלופה מתועדת מעבר לכך שאילוץ שגוי נכשל סגור. הכרח אילוצים קליניים (כפיית ירידה בכאב): נדחה, דורש אישור קליני (D-031, Consequence).

### 7. החיבור לקוד הקיים
משתמש ב-`Action` וב-`DifficultyConfig` (DEV-002). `backend.safety` מייבא רק `backend.core`; מאוחר יותר הרצף gate, transition, reward נבנה על ממשקים אלה (DEV-006).

### 8. זרימת הנתונים
מצב ופעולה מוצעת ל-`SafetyGate.review` (בדיקת חוקיות, ואחריה אילוצים) ל-`SafetyDecision(proposed, executed, overridden, reasons)`. הפעולה שבוצעה נכנסת ל-`apply_action` ומחזירה מצב קושי חדש. `make_transition` מחבר אותה לתוצאת הסט ולתוצאת ה-episode.

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m pytest -q tests/test_transitions.py tests/test_episode.py tests/test_safety.py` (71 עוברות לפי IMPLEMENTATION). `experiments/demo_simulation.py` מציג דוגמאות מעבר ו-override (סעיף [3]).

### 10. איך נבדק
בדיקות מאפיינים על כל המצבים והפעולות, סכום 326, תקינות הגבולות והכשל הסגור. ה-reviewer הוסיף השוואה ממצה מול מודל ייחוס בן חמש צורות, הליכה אקראית של 3000 צעדים דרך השער ושבע וריאציות של אילוצים פגומים, וכולן עברו (REVIEW).

### 11. מגבלות שנותרו
R-1 (שורת `core` חסרה; נפתר ב-DEV-004), R-2 (טווח האילוץ נבדק רק בעת שאילתה), R-3 (`SafetyContext.completed_sets` עדיין לא בשימוש, ממשק בלבד). Q-16 / A-5 פתוחות. `LevelRangeConstraint` הוא דוגמת SIM בלבד.

### 12. היכן נעצר הפיתוח
השער, ההסדרים של סיום episode והמעברים קיימים. אין סימולטור, תגמול או סוכן.

### 13. במה תלויה המשימה הבאה
DEV-004 נשענת על `ExerciseSettings`, על המעברים ועל סמנטיקת ה-episode כדי להפיק observations, והדגמת ה-CLI שלה משתמשת ב-`SafetyGate`.

---

## DEV-004: סימולטור מטופל סינתטי והדגמת CLI

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-04; מחזור 1: 2026-12-04 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | `0c7b9c8` |
| החלטות | D-032 (Proposed) |
| בדיקות אחרי המשימה | 815 (developer); 855 (reviewer) |
| קבצים | [TASK](../workflow/tasks/DEV-004/TASK.md) · [PLAN](../workflow/tasks/DEV-004/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-004/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-004/REVIEW.md) |

### 1. מה היה קיים לפני
מצבים, פעולות, מעברים ושכבת בטיחות. לא הייתה דרך לייצר ביצועי מטופל, ולכן אי אפשר היה לבדוק שום אלגוריתם.

### 2. הבעיה שנפתרה
CLAUDE.md §3 דורש לפתח מול מטופלים מדומים לפני מצלמה. הסימולטור חייב להיות בלתי תלוי בתגמול ובסוכן, כדי למנוע הערכה מעגלית (circular validation): אסור להגדיר ביצועים כך שמדיניות מסוימת תנצח.

### 3. איך תוכנן הפתרון
מודל של יכולת מול דרישה: יכולת הגעה סמויה `C_n`, עייפות `F`, רעש; הדרישה היא הזווית שהוצבה. לכל חזרה נבחר אם המטופל מפסיק, איזו זווית הושגה, איכות ומשך. ה-observation (`SetObservation`) מופרד מהמצב הסמוי (`LatentSnapshot`), ושיפור בין sessions הוא אקסוגני. סדר הגרלות קבוע (common random numbers). שישה פרופילים: limited, intermediate, advanced, fatigue_sensitive, gradually_improving, variable.

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/simulation/profiles.py`, `backend/simulation/patient.py`, `experiments/demo_simulation.py`, `tests/test_simulated_patient.py`, `tests/test_patient_profiles.py`, `tests/test_demo_simulation.py`, חיזוק `tests/test_package_boundaries.py`, וסעיף 6 ב-`docs/RESEARCH_NOTES.md` עם D-032.

```python
# source: backend/simulation/patient.py
# A_k = C_n * (1 - kappa * F): effective capacity (> 0 because kappa < 1)
capacity = self._capacity * (1.0 - p.reach_loss_at_full_fatigue * fatigue)
# d_k = theta / A_k: relative demand (> 1 means beyond capacity)
demand = theta / capacity
# s_k = max(0, d_k - 1) + F: strain
strain = max(0.0, demand - 1.0) + fatigue
...
if u < quit_probability:
    break  # the patient stops; this repetition is not performed
```
דוגמה מספרית (`[SIM]`, ההרצה של `experiments/demo_simulation.py` עם seed 2026, סעיף [5] כפי שמופיע ב-IMPLEMENTATION): המטופל `intermediate` במצב `(2,1,1)` (90 מעלות, סובלנות 10, 5 חזרות), סט 1: 5/5 חזרות, דיוק 0.80, איכות 0.94, זמן 16.46 שניות, עייפות 0.000 עד 0.083 (סמוי).

### 5. למה נבחר המימוש
D-032: ביצועים נגזרים מיכולת מול דרישה פיזית (`ExerciseSettings`, לא רמות או פעולות), כך שאין קידוד של "קושי אופטימלי". המצב הסמוי נפרד מהתצפית, וסדר ההגרלות הקבוע מאפשר השוואת מספרים אקראיים משותפים (CRN) באופן מדויק.

### 6. חלופות שנשקלו
D-032: מטופל אדפטיבי שמגיב להיסטוריית הקושי (נדחה לשלב מאוחר, PLAN §9 של DEV-004; סיכון גבוה יותר למעגליות) ודגימת תצפיות ישירות מ"שיעור הצלחה לכל רמה" (נדחה: מקודד קושי אופטימלי).

### 7. החיבור לקוד הקיים
מקבל `ExerciseSettings` מ-`DifficultyConfig.settings_for` (DEV-002), ובדיקות הגבולות אוסרות עליו לייבא `backend.rl`, `backend.safety` או `backend.reward`. הבדיקה "אין מילים כמו reward, agent או q_table בקוד" מגינה על אי-המעגליות.

### 8. זרימת הנתונים
פרופיל וסדר גרלות (`numpy.random.Generator` מפורש) ל-`start_session` (יכולת היום `C_n`) ול-`perform_set` שמחזירה `SetResult(settings, observation, latent)`. רק `observation` יוצא לצרכן (תגמול ובהמשך הסוכן).

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m experiments.demo_simulation --seed 2026`. אותה פקודה פעמיים מדפיסה פלט זהה (נבדק בעזרת diff ב-IMPLEMENTATION וב-REVIEW).

### 10. איך נבדק
בדיקות developer: חישוב ידני של הנוסחאות, סדר ההגרלות, אינווריאנטות על 6 פרופילים כפול 60 הגדרות כפול 3 seeds, וטענות CRN. ה-reviewer כתב 40 בדיקות עצמאיות (oracle משלו לנוסחאות), כולל חיפוש דוגמה נגדית על פרופילים אקראיים תקינים, ואימת ש-run1 של ההדגמה תואם את הבלוק ב-IMPLEMENTATION.

### 11. מגבלות שנותרו
R-1 (ערכי פרופיל קיצוניים אך תקינים גורמים ל-overflow; טופל ב-DEV-005), R-2 (CRN מדויק רק לסט הראשון; מופיע שוב ב-DEV-008), R-3 (ניסוח D-032, תוקן ב-EDU-001), R-4 (הפרופיל `gradually_improving` אינו "limited ועוד שיפור"), R-5 (בדיקת P-3 חלקית). כל ערכי הפרופילים הם `[SIM]` ואינם קליניים.

### 12. היכן נעצר הפיתוח
סימולטור והדגמה קיימים. אין תגמול, סוכן או מדידות ביצוע אמיתיות.

### 13. במה תלויה המשימה הבאה
EDU-001 מתעדת את הכול בעברית; DEV-005 צורכת את שבעת שדות ה-`SetObservation` ומוסיפה guard נומרי.

---

## EDU-001: חומרי לימוד והכנה להגנה (בעברית)

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-04; מחזורים 1 ו-2: 2026-12-04 |
| verdict ו-review | APPROVED במחזור 2 (שני מחזורי review; מחזור 1 גם הוא APPROVED עם תיקונים אופציונליים) |
| commit | `0c7b9c8` |
| החלטות | אין חדשות (תיאור ההחלטות הקיימות). תיקון ניסוח ב-D-032 (Proposed) |
| בדיקות אחרי המשימה | 855 passed (אין שינוי בקוד) |
| קבצים | [TASK](../workflow/tasks/EDU-001/TASK.md) · [PLAN](../workflow/tasks/EDU-001/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/EDU-001/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/EDU-001/REVIEW.md) |

### 1. מה היה קיים לפני
קוד של Model A, מעברים, שכבת בטיחות וסימולטור, ומסמכי `docs/` באנגלית. לא היה חומר שמסביר לבעלים את המערכת בעברית.

### 2. הבעיה שנפתרה
הבעלים צריך להסביר את המימוש, הארכיטקטורה וההחלטות בהגנה על הפרויקט (CLAUDE.md §7), גם על חלקים שנכתבו על ידי סוכנים.

### 3. איך תוכנן הפתרון
שבעה קבצי הסבר: SYSTEM_OVERVIEW, DATA_FLOW, CODE_MAP, DESIGN_DECISIONS, ALGORITHM_GUIDE, DEFENSE_QUESTIONS ו-GLOSSARY. חמש דיאגרמות Mermaid (D1 עד D5), דוגמת מעבר ודוגמת סימולטור שהופקו מהקוד האמיתי, ושאלות הגנה עם תשובות קצרות.

### 4. קבצים ורכיבים שנוצרו או שונו
`learning/SYSTEM_OVERVIEW.md` (133 שורות), `learning/DATA_FLOW.md` (218), `learning/CODE_MAP.md` (169), `learning/DESIGN_DECISIONS.md` (108), `learning/ALGORITHM_GUIDE.md` (120), `learning/DEFENSE_QUESTIONS.md` (91 לפי IMPLEMENTATION), `learning/GLOSSARY.md` (92), ותיקון ניסוח אחד ב-D-032. אין שינוי ב-`backend/` או ב-`tests/`. קטע קוד: לא רלוונטי (משימת תיעוד).

### 5. למה נבחר המימוש
ההכרעה על שבעה קבצים ועל מבנה שאלות ההגנה נובעת מ-TASK וה-PLAN של EDU-001 ([PLAN](../workflow/tasks/EDU-001/PLAN.md), 116 שורות); נימוק מעבר לכך: **לא ידוע (unknown)**. כל מספר בדוגמאות הועתק מהרצת הקוד האמיתי (IMPLEMENTATION).

### 6. חלופות שנשקלו
חלופות מתועדות: **לא ידוע (unknown)**. דבר אחד תועד: דיאגרמה D2 מציירת רק את כללי ה-imports שנאכפים ב-`FORBIDDEN_IMPORTS`, ולכן לא צויר חץ בין `rl` ל-`safety` (IMPLEMENTATION, סטיות).

### 7. החיבור לקוד הקיים
המסמכים מצביעים על מודולים ממשיים (`backend/core/difficulty.py` ועוד) ועל סעיפי `docs/`. `learning/MORNING_REPORT.md` נכתב בנפרד על ידי ה-Orchestrator ואינו חלק ממשימה זו.

### 8. זרימת הנתונים
DATA_FLOW §5 עוקב אחרי מעבר אחד: המצב `(2,1,1)` (אינדקס 29, 90 מעלות, 10, 5) הופך ל-`(3,1,1)` (אינדקס 41, 120 מעלות) אחרי `INCREASE_ANGLE`, וזה גם המקרה שהשער מחליף ב-KEEP בקונפיגורציית SIM. §6 עוקב אחרי set אחד של הסימולטור.

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m experiments.demo_simulation --seed 2026` (הפקודה המצוטטת ב-IMPLEMENTATION). קריאת הקבצים מומלצת לפי סדר: SYSTEM_OVERVIEW ואז DATA_FLOW.

### 10. איך נבדק
ה-reviewer הריץ מחדש את הדוגמאות ב-scratch script (מחוץ למאגר) וקיבל התאמה מלאה; 855 בדיקות עוברות. Mermaid לא רונדר על ידי אף אחד (ממצא R-5, מידע בלבד); הבדיקה היא מבנית בלבד.

### 11. מגבלות שנותרו
R-1 עד R-3 תוקנו במחזור 2: ניסוח שאלה 12 (שכבת הבטיחות אינה תלויה ב-`rl`, אך `rl` יכול עקרונית לקרוא לה), הגדרת הקידומות Q-n, A-n, P-n, ויישור מספור השאלות 1 עד 22. R-4 (כפילות קצרה של הגבלת CRN) ו-R-5 (רינדור Mermaid) נשארו פתוחים כמידע.

### 12. היכן נעצר הפיתוח
שבעת הקבצים ב-`learning/` תואמים את המצב עד DEV-004, עם תוויות `[מימוש]`, `[עתידי]` ו-`[SIM]`. הם לא מכסים את אבן הדרך השנייה (לכך נועדה EDU-002).

### 13. במה תלויה המשימה הבאה
EDU-002 מרחיבה את אותם שבעה קבצים (ולא מחליפה אותם) ומוסיפה קבצים חדשים.

---

## DEV-004B: סקירת הגאומטריה של Clock Exercise

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; מחזור 1: 2026-12-05 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | לא נכלל ב-commit |
| החלטות | D-033 (Proposed) |
| בדיקות אחרי המשימה | 855 (developer; אין שינוי בקוד); 1053 (reviewer, כולל בדיקות DEV-005) |
| קבצים | [TASK](../workflow/tasks/DEV-004B/TASK.md) · [PLAN](../workflow/tasks/DEV-004B/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-004B/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-004B/REVIEW.md) |

### 1. מה היה קיים לפני
Model A עם "זווית יעד" כמרחב רמות מופשט (30 עד 150 מעלות) וסובלנות זוויתית. המפרט אומר שכל מיקום שעון "מתאים לזווית כתף שונה" אך לא מגדיר מיפוי.

### 2. הבעיה שנפתרה
מאחורי המשפט במפרט מסתתרות שבע כמויות שונות (D-033, הקשר; `docs/EXERCISE_GEOMETRY.md` §2): בלי הבחנה ביניהן אפשר להטמיע בקוד פרשנות בלי להרגיש. נדרשה סקירה לפני שמחברים תגמול וסוכן.

### 3. איך תוכנן הפתרון
מסמך גאומטריה עם ארבע ייצוגים (A, B, C, D) ולכל אחד דיאגרמה וטבלת השלכות: גדלי מצבים ופעולות, מעבר, סימולטור, תגמול, MediaPipe וממשק. המלצה: Model A נשאר בסיס ניסויי. ה-Interpretation D1 מוגדר כפרשנות ולא כמיפוי.

### 4. קבצים ורכיבים שנוצרו או שונו
`docs/EXERCISE_GEOMETRY.md` (חדש), `docs/MDP_DESIGN.md` (מצביע ושאלות Q-17..Q-21), `docs/ADVISOR_QUESTIONS.md` (A-10..A-12, P-10..P-15), `docs/RESEARCH_NOTES.md` (F-16..F-19), `docs/DECISIONS.md` (D-033), `docs/ROADMAP.md`. קוד ובדיקות לא שונו. קטע קוד: לא רלוונטי (משימת תיעוד).

### 5. למה נבחר המימוש
D-033: הגאומטריה נשארת מחוץ למנוע ה-RL. הסוכן רואה רק אינדקס מצב, פעולות מותרות, תגמול סקלרי ודגלי terminal ו-truncated; כיוון, רדיוס ונרמול MediaPipe שייכים לאדפטר עתידי שתלוי ב-`backend.core` ולא להפך.

### 6. חלופות שנשקלו
D-033: ייצוג B (כיוון ורדיוס מפורשים: 180 מצבים, 9 פעולות, 1620 ערכים בטבלה, דורש סימולטור דו-ממדי); ייצוג C (כיוון כהקשר ורדיוס כקושי); מרחב N-ממדי כללי (מוקדם מדי).

### 7. החיבור לקוד הקיים
בדיקה שהקוד הנוכחי תואם (EXERCISE_GEOMETRY §7): `backend.rl` לא מכיל גאומטריה, אך מצומד מבנית לשלוש הממדים של Model A. אם ייצוג B יאומץ ישתנו `core.difficulty`, `core.actions`, `core.transitions`, `rl.spaces`, `safety.constraints` והסימולטור.

### 8. זרימת הנתונים
לא רלוונטי (משימת תיעוד). ממשק התכנון: מצלמה, אדפטר גאומטריה, הגדרות תרגיל, אינדקס מצב ל-RL (EXERCISE_GEOMETRY §7, עתידי).

### 9. איך להריץ ולהתנסות
לא רלוונטי (תיעוד). החישובים נבדקו ב-session חד-פעמי (למשל `r_z = 2 sin(tau/2)` נותן 0.0872, 0.1743, 0.2611 עבור 5, 10, 15 מעלות; IMPLEMENTATION).

### 10. איך נבדק
ה-reviewer שחזר את כל החישוב ב-session חד-פעמי ובדק את קריאת איור 1 ושורות הריאיון; 1053 בדיקות עוברות (כולל DEV-005, ללא שינוי קוד במשימה זו). Mermaid לא רונדר.

### 11. מגבלות שנותרו
R-1 (תווית אחת בדיאגרמה B מציינת 7 פעולות לעומת 9 בטבלה; **תוקן** ב-DEV-006), R-2 (טענת "מאמץ ולא טווח תנועה" הייתה פרשנות; **תוקנה**, P-13), R-3 ו-R-4 (הערות). Q-17..Q-21, A-10..A-12 ו-P-10..P-15 נשארו פתוחות.

### 12. היכן נעצר הפיתוח
אין מיפוי מאושר בין שעון, זווית וקושי. כל ההמלצות הן הצעות (Proposed) וממתינות ליועץ ולפיזיותרפיסט/ית.

### 13. במה תלויה המשימה הבאה
DEV-005 משתמשת בהחלטה ש-RL רואה רק תצפיות בלי יחידות כדי להגדיר תגמול שאינו תלוי בגאומטריה.

---

## DEV-005: פונקציית תגמול ניסויית ו-guard נומרי בסימולטור

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; מחזור 1: 2026-12-05 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | לא נכלל ב-commit |
| החלטות | D-034 (Proposed) |
| בדיקות אחרי המשימה | 1012 (developer); 1053 (reviewer) |
| קבצים | [TASK](../workflow/tasks/DEV-005/TASK.md) · [PLAN](../workflow/tasks/DEV-005/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-005/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-005/REVIEW.md) |

### 1. מה היה קיים לפני
סימולטור שמפיק `SetObservation`, אך אין פונקציית תגמול. המפרט (EQ9) מונה רכיבי תגמול (דיוק, איכות, זמן, השלמה, קנס פרישה) בלי הגדרות, משקלות או סקאלות (Q-4).

### 2. הבעיה שנפתרה
צריך אות למידה סקלרי מתוך התצפית. בנוסף, ממצא R-1 של DEV-004 הראה שערכי פרופיל קיצוניים אך תקינים שוברים את הסימולטור נומרית.

### 3. איך תוכנן הפתרון
חבילה חדשה `backend/reward/` שאינה מייבאת דבר מ-`backend`; `reward_for_step(observation, outcome, config)` קורא שבעה שדות נצפים בלבד. חמש תוצאות: CONTINUE, SESSION_COMPLETED, PATIENT_QUIT, SAFETY_STOP. קנס פרישה רק על patient quit, בונוס רק על session מושלם, נתון חסר מקבל 0 ומדווח, ונתון פגום מעלה שגיאה ואינו נחתך. מונח "אתגר אופטימלי" קיים אך כבוי כברירת מחדל. ב-`patient.py` נוספו בדיקות סופיות בלבד.

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/reward/__init__.py`, `backend/reward/set_reward.py`, `experiments/reward_curves.py`, שינוי guard ב-`backend/simulation/patient.py`, `tests/test_reward.py` (140 בדיקות), `tests/test_simulator_numerics.py`, `tests/test_reward_curves.py`, הוספת שורות ל-`tests/test_package_boundaries.py`, וסעיפים ב-`docs/`.

```python
# source: backend/reward/set_reward.py
total = math.fsum(
    (accuracy_reward, quality_reward, time_reward, completion_reward, bonus, challenge, -penalty)
)
```
דוגמה מספרית (`[SIM]`, דוגמה E1 ב-IMPLEMENTATION ו-`docs/RESEARCH_NOTES.md` §8): דיוק 0.8, איכות 0.7, ציון זמן 0.875, השלמה 1.0, ללא בונוס, אתגר או קנס נותנים סה"כ 3.375; בסיום session מוצלח 4.375; פרישה של המטופל עם דיוק 0.5 (דוגמה E3) נותנת -2.875 (קנס 5).

### 5. למה נבחר המימוש
D-034: חבילה נפרדת כדי ש-`backend.rl` לא יכיל סמנטיקת מדדים (מפרט איור 2: חישוב התגמול שייך למודול הערכת הביצועים). נתונים פגומים מעלים שגיאה, כי תגמול מחושב מנתון פגום היה משחית את ה-Q-table בשקט. ה-guard הנומרי רק קורא ערכים, ולכן התוצאות לפרופילים רגילים זהות בית-לבית (SHA-256 מוצמד לפני ואחרי).

### 6. חלופות שנשקלו
D-034 (נדחו): מודול תגמול בתוך `backend.rl`; חיתוך במקום שגיאה; מילוי ניטרלי לנתון חסר (היה מתגמל חוסר פעולה); הסטה קבועה לכל צעד (פרישה תהיה בריחה מקנס); הכפלה בציון האתגר (סט מדויק יקבל כמעט 0); חיתוך בתוך הסימולטור; וולידציה מחמירה יותר בפרופילים.

### 7. החיבור לקוד הקיים
צורכת את שבעת שדות `SetObservation` (DEV-004) ומשתמשת ב-enum תוצאות משלה שנבדק מול `TerminationReason` של DEV-003. ה-guard מוסיף `SimulationNumericalError` ל-`backend/simulation/patient.py`.

### 8. זרימת הנתונים
תצפית ותוצאת episode ל-`reward_for_step`, שמפעילה ולידציה, מחשבת רכיבים בעזרת `fsum` ומחזירה `RewardBreakdown` (כולל שדות חסרים). הסכום הוא התגמול הסקלרי שהסוכן יראה.

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -W error -m experiments.reward_curves --seed 2026 --svg-dir results/reward_curves`. הפלט כולל את E1 עד E8 וטבלת דיאגנוסטיקה לפי פרופיל.

### 10. איך נבדק
בדיקות developer כוללות את E1..E8 עד 1e-12, 2000 תצפיות אקראיות עם `fsum` מדויק ותנאי קיצון. ה-reviewer בנה oracle משלו (41 בדיקות), הוכיח שהסימולטור עם guard זהה לסימולטור לפני guard, ושהתגמול קורא רק שבעה שדות.

### 11. מגבלות שנותרו
ממצא מכריע (דווח, לא כוונן): בסימולטור, תגמול ברירת המחדל הגבוה ביותר הוא בהגדרה הקלה ביותר בכל ששת הפרופילים (RESEARCH_NOTES §8.4). ממצאים: R-1 (שלם גדול מדי מעלה `OverflowError` ולא את השגיאה המתועדת; **תוקן** ב-DEV-006), R-2 (פרופיל עם יכולת זעירה מעלה כעת שגיאה; **תועד**), R-3 (הערה על הסטת "easy-bias" בתוך הרעש). "קל מדי נותן r קרוב ל-0" לא מומש, דורש ייחוס מאושר (A-13, P-16).

### 12. היכן נעצר הפיתוח
קיימת פונקציית תגמול `[SIM]` בלבד, והיא נבדקת רק על תצפיות סינתטיות. אין למידה.

### 13. במה תלויה המשימה הבאה
DEV-006 צורכת את `RewardBreakdown.total` ואת מיפוי תוצאות ה-episode לתוצאות תגמול, ומטפלת בממצאי R-1 של DEV-005.

---

## DEV-006: Q-Learning טבלאי ו-runner

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; מחזור 1: 2026-12-05 |
| verdict ו-review | APPROVED, מחזור 1 (מחזור אחד) |
| commit | לא נכלל ב-commit |
| החלטות | D-035, D-036, D-037, D-038 (כולן Proposed) |
| בדיקות אחרי המשימה | 1225 (developer); 1265 (reviewer) |
| קבצים | [TASK](../workflow/tasks/DEV-006/TASK.md) · [PLAN](../workflow/tasks/DEV-006/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-006/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-006/REVIEW.md) |

### 1. מה היה קיים לפני
מצבים ופעולות, שער בטיחות, סימולטור ותגמול. אף חלק לא חיבר ביניהם, ולא היה סוכן.

### 2. הבעיה שנפתרה
צריך Q-Learning טבלאי "מהיסוד" (CLAUDE.md §3) עם מסכות פעולות חוקיות, טיפול נכון ב-terminal וב-truncation והפרדה בין הפעולה שהוצעה לזו שבוצעה, וגם מנגנון שמחבר את כל החלקים ל-episode.

### 3. איך תוכנן הפתרון
`backend/rl/q_learning.py`: `QLearningAgent` על אינדקסים שלמים ומסכות בוליאניות, עם `td_target` ו-`update` (עדכון TD לערך יחיד). `backend/training/runner.py`: `run_episode` ו-`run_training` שבונים את המסכות, שולחים את ההצעה דרך השער, מפעילים את הסימולטור והתגמול ומעבירים לסוכן רק מספרים. CLI ב-`experiments/train_agent.py`.

```mermaid
flowchart LR
    state["state index and mask"] --> sel["agent.select_action"]
    sel --> gate["SafetyGate.review"]
    gate --> trans["apply_action: next difficulty"]
    trans --> pat["patient.perform_set"]
    pat --> rew["reward_for_step"]
    rew --> learn["agent.learn: TD update"]
    learn --> state
```
מקרא: חלק מהצעדים ב-`run_episode` רצים בכל החלטה; המסכה הבאה נבנית בהחלטה הבאה (D-037).

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/rl/q_learning.py`, `backend/training/__init__.py`, `backend/training/runner.py`, `experiments/train_agent.py`, `action_mask` ב-`backend/rl/spaces.py`, תיקון ב-`backend/reward/set_reward.py` (R-1 של DEV-005), `tests/test_q_learning.py` (47), `tests/test_training_runner.py` (98), `tests/test_train_agent_demo.py` (17), ו-D-035..D-038.

```python
# source: backend/rl/q_learning.py
old_value = float(self._q[state, action])
delta = target - old_value  # TD error: delta = y - Q(s, a)
# Q(s, a) <- Q(s, a) + alpha * (y - Q(s, a))
new_value = old_value + self._config.learning_rate * (target - old_value)
```
דוגמאות מספריות (`[SIM]`, IMPLEMENTATION): בדוגמת היד H1 מטרה y = 2.0 ו-alpha = 0.1 נותנים Q(0,1) = 0.2. בעקבות ה-runner: תגמולים 3.375 ואחריו 4.375, עם Q של 0.3375 ואז 0.4375 (זוג שונה). בהמשך הרצף על אותו זוג (נגזר): y = 3.375 + 0.9 * 0.4375 = 3.76875, ולכן Q = 0.3375 + 0.1 * (3.76875 - 0.3375) = 0.680625.

### 5. למה נבחר המימוש
D-035: הסוכן עובד על אינדקסים ומסכות בלבד ואינו קורא לשער בעצמו, כדי שלא יוכל לעקוף את המילה האחרונה של שכבת הבטיחות. D-036: ה-runner בחבילה נפרדת, כי רק היא יכולה לייבא את core, rl, safety, reward ו-simulation. D-037: העדכון על הפעולה שבוצעה עם התגמול של הסט שנוצר ממנה, ו-truncation עם bootstrapping. D-038: סדר הגרלות קבוע, שבירת שוויון אקראית, וזרמי אקראיות נפרדים (מטופל, חקר, תכנון) מ-`SeedSequence(seed).spawn(3)`.

### 6. חלופות שנשקלו
D-035: סוכן שקורא לשער, וספריית RL כללית. D-036: לולאה בתוך `experiments/` או בתוך `backend.rl`. D-037: למידה מהפעולה המוצעת (נותן קרדיט על פעולה שלא בוצעה), bootstrapping על פעולות חוקיות (ערכי "פנטום"), ו-truncation כ-terminal (בריחה מתגמול שלילי). D-038: בחירת האינדקס הנמוך ביותר בשוויון (מוטה ל-KEEP) וזרם אקראי יחיד משותף.

### 7. החיבור לקוד הקיים
מחבר את `StateSpace`, `SafetyGate`, `SyntheticPatient` ו-`reward_for_step` (DEV-002 עד DEV-005) דרך ממשקים בלבד. לוח הזמנים של epsilon מבוסס על קריאה של Tsiakas (`0.9`, דעיכה `0.9999` לכל session מוצלח; `[EVID]` בפרשנות, D-038).

### 8. זרימת הנתונים
ראו הדיאגרמה: מצב ומסכה לבחירת פעולה, שער, מעבר, סט של מטופל, תגמול, עדכון TD, והמצב הבא. הסוכן מקבל מספרים שלמים, מספר ממשי, דגלים בוליאניים ומסכות, ולא אובייקטי מטופל.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026` (הפלט ב-IMPLEMENTATION, זהה בשתי הרצות).

### 10. איך נבדק
דוגמת יד על טבלה בת 3 מצבים (H1 עד H7, כולל ניגודים: ללא מסכה, עם bootstrapping ובלי), עקבות runner מדויקות, חסמי Q על 6 פרופילים כפול 2 תגמולים, קביעות דטרמיניזם וחוזה ל-DEV-007. ה-reviewer הוסיף בדיקות עצמאיות (40) וקבע שאין חסמים או חריגות היקף.

### 11. מגבלות שנותרו
R-1 (שורת הקונפיגורציה ב-CLI אמרה "safety-permitted mask" גם עם `--mask valid`; **תוקן** ב-DEV-007), R-2 (אין הסבר להטיית מספר הביקורים: Q0 = 0 ותגמולים חיוביים מעדיפים את הזוגות הכי מעודכנים; **נוסף** ב-DEV-007), R-3 (מונה `real_steps` מצטבר; **תוקן** ב-DEV-007). Q-6 ו-Q-16 נשארו פתוחות.

### 12. היכן נעצר הפיתוח
סוכן Q-Learning ו-runner עובדים בסימולציה בלבד, והוצגה הרצה אחת של 300 episodes כהדגמה ולא כהערכה.

### 13. במה תלויה המשימה הבאה
DEV-007 יורשת מ-`QLearningAgent`: `learn` קורא ל-`update` שאינו סופר דבר, והשדות `_q` ו-`_rng` הם תכונות פשוטות.

---

## DEV-007: Dyna-Q

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; מחזורים 1 ו-2: 2026-12-05 |
| verdict ו-review | מחזור 1: CHANGES_REQUIRED (R-4 חמור, תיעודי); מחזור 2: APPROVED (2 מחזורי review) |
| commit | לא נכלל ב-commit |
| החלטות | D-039 (Proposed) |
| בדיקות אחרי המשימה | 1345 (developer, מחזור 1); 1430 passed (מחזור 2, developer ו-reviewer) |
| קבצים | [TASK](../workflow/tasks/DEV-007/TASK.md) · [PLAN](../workflow/tasks/DEV-007/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-007/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-007/REVIEW.md) |

### 1. מה היה קיים לפני
`QLearningAgent` עם `update` טהור ו-`learn` שסופר, וכן ה-runner.

### 2. הבעיה שנפתרה
המפרט (סעיפים 3.3, 4.5 ו-FR6) דורש תכנון (planning) על ניסיון קודם. צריך מודל פנימי, צעדי תכנון ניתנים להגדרה (100 הוא ערך ניסויי), דגימה ניתנת לשחזור והתנהגות מוגדרת לזוגות שלא נצפו.

### 3. איך תוכנן הפתרון
`DynaQAgent(QLearningAgent)` דורס רק את `learn`: (1) עדכון ישיר, (2) עדכון המודל (תגמול, מצב הבא, עותק של המסכה, terminal, truncated), (3) `plan(n)` שדוגם זוגות שנצפו באופן אחיד מזרם התכנון. מודל בסיס: תצפית אחרונה (Tsiakas, איור 2); אפשרות: כל התוצאות. עם n = 0 ההתנהגות זהה ל-Q-Learning.

```mermaid
flowchart LR
    real["real step (s, a, r, s')"] --> direct["direct TD update"]
    direct --> model["store in model"]
    model --> plan["plan: n simulated updates"]
    plan --> q["Q-table"]
```
מקרא: כל השלבים רצים בתוך קריאה אחת ל-`learn`; צעדי התכנון משתמשים באותו `update` של Q-Learning.

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/rl/dyna_q.py`, `experiments/train_agent.py` (`--agent dyna-q`, `--planning-steps`, `--model`), תיקון מוני `real_steps` ב-`backend/training/runner.py`, `tests/test_dyna_q.py` (80 בדיקות), עדכון `tests/test_package_boundaries.py`, וסעיף 10 ב-`docs/RESEARCH_NOTES.md` עם D-039.

```python
# source: backend/rl/dyna_q.py
# 1. Direct RL. Validates every argument first, so a bad call changes nothing below.
super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)
...
# 3. Planning: n extra updates from the model.
self.plan(self._dyna.planning_steps)
```
דוגמאות מספריות (`[SIM]`, IMPLEMENTATION ו-`docs/RESEARCH_NOTES.md` §10.3): בדוגמה D1 הערך Q(0,1) עם n = 0 הוא 0.2, עם n = 1 הוא 0.38, ועם n = 2 הוא 0.542. בהרצה אחת (seed 2026, intermediate, n = 100) ערכי השורה של מצב ההתחלה ב-Dyna-Q הגיעו ל-36.8 עד 39.2, בקירוב לערך הקבוע של המודל `r_bar / (1 - gamma) = 3.90 / 0.1`, בעוד התשואה המהוונת האמיתית של session היא כ-13.3.

### 5. למה נבחר המימוש
D-039: מחלקה יורשת הדורסת רק `learn`, כי אחרת היה צורך לשכפל את ממשק הסוכן ל-runner. מודל "תצפית אחרונה" כבסיס, כי כך מתואר במקור (Tsiakas) ובמודל A המעבר דטרמיניסטי, ולכן השגיאה במודל היא בתגמול ובדגל ה-terminal. דגימה אחידה של זוגות שנצפו, כמו במקור.

### 6. חלופות שנשקלו
D-039: הרכבה (composition) במקום ירושה; דגימת מצב ואז פעולה כמו בספר של Sutton ו-Barto (ניסוח Tsiakas מבוסס זוגות; ההבדל מתועד); Dyna-Q+ ו-prioritized sweeping (מחוץ להיקף). מודל "כל התוצאות" הוא הרחבה סטנדרטית ללא מקור ב-`references/` (D-039).

### 7. החיבור לקוד הקיים
מוסיף `"dyna-q"` לרישום `AGENT_BUILDERS` שנוצר ב-DEV-006, ומשתמש באותם מסכות, זרם תכנון נפרד (`SeedSequence.spawn`, D-038) וה-runner. תיקן גם את ממצאי R-1 עד R-3 של DEV-006.

### 8. זרימת הנתונים
ראו הדיאגרמה. הנתונים בין הסוכן למודל הם צעד אמיתי אחד ו-n צעדים מדומים; המונים `real_steps` ו-`planning_updates` נספרים בנפרד, ו-`planning_updates` שווה בדיוק `n * real_steps`.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 100 --model last --profile intermediate --episodes 300 --seed 2026`. עם `--planning-steps 0` הפלט זהה ל-Q-Learning (שלוש שורות שונות בלבד, IMPLEMENTATION).

### 10. איך נבדק
דוגמאות יד D1 עד D3, שקילות n = 0 ברמת הסוכן וה-runner (Q זהה בית-לבית), דטרמיניזם, וזרם תכנון נפרד. ה-reviewer מדד בעצמו וגילה שההסבר ל-"ערכי 39" בתיעוד שגוי: לא `(1 - alpha)^k`, אלא ערך קבוע של מודל בלי אינדקס set, שבו ה-max נשרשר דרך תוצאות CONTINUE (REVIEW R-4). הסיבה נמצאה בתיעוד בלבד; הקוד היה נכון. מחזור 2 תיקן את הטקסט ואימת.

### 11. מגבלות שנותרו
בסימולציה Dyna-Q אינו בהכרח טוב מ-Q-Learning (D-039). ערכי Q של Dyna-Q ו-Q-Learning אינם ברי-השוואה כאומדן ערך של session אמיתי; משווים מדיניות בסביבה אמיתית (הערה ל-DEV-008). R-5 עד R-7 (תווית "spec setting", אופציות בלי השפעה ב-Q-Learning, שורות ROADMAP) נסגרו במחזור 2.

### 12. היכן נעצר הפיתוח
קיימים שני סוכנים (Q-Learning ו-Dyna-Q) ומריץ הדגמה; אין עדיין השוואה שיטתית.

### 13. במה תלויה המשימה הבאה
DEV-008 משווה ביניהם בהערכה על סביבה אמיתית, ולא לפי ערכי Q.

---

## DEV-008: ניסויים והערכה

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; מחזורים 1 ו-2: 2026-12-05 |
| verdict ו-review | מחזור 1: APPROVED; מחזור 2: APPROVED (תיקוני ניסוח בלבד); 2 מחזורי review |
| commit | לא נכלל ב-commit |
| החלטות | D-040, D-041, D-042, D-043, D-044 (כולן Proposed) |
| בדיקות אחרי המשימה | 1543 (developer, מחזור 1); 1569 (reviewer, מחזור 1); 1570 passed (מחזור 2) |
| קבצים | [TASK](../workflow/tasks/DEV-008/TASK.md) · [PLAN](../workflow/tasks/DEV-008/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DEV-008/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/DEV-008/REVIEW.md) |

### 1. מה היה קיים לפני
סוכני Q-Learning ו-Dyna-Q ו-runner, תגמול וסימולטור, אך רק הדגמות בודדות; אין בסיסי השוואה, אין הערכה בלי למידה, ואין סטטיסטיקה.

### 2. הבעיה שנפתרה
יש להשוות קושי קבוע, כלל פשוט, Q-Learning ו-Dyna-Q (כולל 0 ו-100 צעדי תכנון) על 6 פרופילים ועל מספר seeds. במהלך האימון epsilon קרוב ל-0.9 והתנהגות כמעט אקראית, ולכן תגמול האימון אומר מעט על המדיניות. בנוסף, זוגיות מדויקת בין מטופלים קיימת רק בסט הראשון (R-2 של DEV-004).

### 3. איך תוכנן הפתרון
תכנון מקדים (pre-registration): ההשערות H1 עד H3, כללי ההכרעה, הרשת והספים נקבעו ב-PLAN לפני הרצה. אחרי כל מקטע אימון המדיניות החמדנית (greedy) מוקפאת ומשוחקת על מטופלים חדשים עם מפתח אקראיות לפי `(family, profile, replicate, session)`. מדדים עיקריים אינם תלויים בתגמול (השלמה, דיוק, איכות, מדד קושי D); יחידת הניתוח היא ה-replicate, עם רווחי סמך bootstrap. ההרצה המלאה נעשתה פעם אחת.

```mermaid
flowchart LR
    train["train chunk (learn)"] --> freeze["freeze greedy policy"]
    freeze --> evalrun["evaluate on fresh patients (keyed seeds)"]
    evalrun --> metrics["metrics and bootstrap CIs"]
    metrics --> verdict["hypothesis verdicts (pre-registered rules)"]
    evalrun -->|"next chunk"| train
```
מקרא: ההערכה אינה משנה את הסוכן או את זרמי האקראיות של האימון (נבדק).

### 4. קבצים ורכיבים שנוצרו או שונו
`backend/training/evaluation.py`, `backend/training/baselines.py`, `profile_at_session` ב-`backend/simulation/profiles.py` (בלבד), `experiments/analysis.py`, `experiments/svg_plot.py`, `experiments/run_experiments.py`, חמישה קבצי בדיקה חדשים, שתי בדיקות גבולות, `docs/EXPERIMENTS.md`, סעיף 11 ב-`docs/RESEARCH_NOTES.md`, ו-D-040..D-044.

```python
# source: backend/training/evaluation.py
def seed_sequence(master_seed: int, family: int, *keys: int) -> np.random.SeedSequence:
    """`SeedSequence(master_seed, spawn_key=(family, *keys))`: the one key scheme of DEV-008."""
    return np.random.SeedSequence(master_seed, spawn_key=(family, *keys))
```
דוגמאות מספריות (`[SIM]`, `docs/EXPERIMENTS.md` §8 ו-IMPLEMENTATION): ההרצה המלאה (seed 2026) נמשכה 252.9 שניות, 660,826 צעדים אמיתיים ו-16,528,585 עדכוני תכנון ב-600 ריצות אימון. התשואה המהוונת המצטברת של `fixed_easiest` היא 14.206 (תגמול ברירת מחדל), הגבוהה ביותר מכל השיטות, כך שתגמול גבוה אינו הוכחה לתועלת. פסקי הדין (`docs/EXPERIMENTS.md` §8): H1 נתמכת רק ל-`dyna_q_n100` תחת תגמול ברירת המחדל; H2 נתמכת עבור `dyna_q_n20` ו-`dyna_q_n100`; H3 מעורבת או לא חד-משמעית בכל 8 התאים.

### 5. למה נבחר המימוש
D-040: הקפאת מדיניות והערכה על מטופלים חדשים במקום להעריך על מטופל האימון (שמשנה את זרם האימון). D-042: מדדים שאינם תלויים בתגמול כעיקריים, ו-replicate כיחידת ניתוח. D-044: שער עם גבולות רמה בלבד, כי טווח ה-SIM הוא טווח הדגמה שרירותי שהיה מסתיר את הסחף שבו עוסקת H2.

### 6. חלופות שנשקלו
D-040: הערכה על מטופל האימון, מטופל בנצ'מרק קבוע ב-n = 0 וגנרטור לכל סט. D-041: כלל על השלמה (תמיד 1 בהחלטה). D-042: שיפוט H3 לפי דיוק ואיכות (נופלים מכנית עם הקושי) ותיקוני השוואות מרובות. D-043: ניתוח בתוך `backend`, ספריית שרטוט. D-044: שער הטווח כתנאי מתועד מראש (נשאר כאופציה `--safety level-range`).

### 7. החיבור לקוד הקיים
`run_policy_episode` משכפל את לולאת `run_episode` ללא למידה (בדיקת שקילות שדה-שדה), `GreedyAgentPolicy` קורא רק `greedy_action`, ו-`profile_at_session` נבנה על נוסחת היכולת של DEV-004. אין שינוי בחבילה `backend.rl`, ב-`backend/training/runner.py`, בתגמול ובשכבת הבטיחות.

### 8. זרימת הנתונים
אימון בקבוצות, הקפאה, הערכה (שקילות: אימון עם נקודות ביקורת שווה לאימון בקריאה אחת, I-3), טבלאות CSV (`eval_runs`, `checkpoints`, `summary`, `hypotheses`) ו-SVG, ואחר כך פסקי דין. פלט בתיקייה `results/dev008/` (מחוץ ל-Git).

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m experiments.run_experiments --quick --out-dir results/dev008_quick` (כ-1.3 שניות). ההרצה המלאה: `... -m experiments.run_experiments --seed 2026 --out-dir results/dev008` (כ-4 דקות).

### 10. איך נבדק
113 בדיקות חדשות (28, 25, 26, 13, 19 ועוד 2 בבדיקת הגבולות). ה-reviewer בנה שחזור עצמאי של כל שורות `summary.csv` ו-`hypotheses.csv` (0 אי-התאמות, 3888 ו-398 שורות), הריץ oracle לשחקן אחד ובדק את שלמות ההשערות המוקדמות. ממצאים R-1 ו-R-2 היו ניסוח בלבד ותוקנו במחזור 2.

### 11. מגבלות שנותרו
כוח סטטיסטי מוגבל: 10 replicates, בלי תיקון להשוואות מרובות. מדיניות שנלמדה עם תכנון פחות ניתנת לשחזור בין replicates. אין שום שיטה טובה או גרועה יותר מהכלל הפשוט. כל ההנחות `[SIM]`, ו"תגמול גבוה אינו הוכחה לשיקום" (EXPERIMENTS §10). D-040..D-044 נשארו Proposed.

### 12. היכן נעצר הפיתוח
ניסוי אחד מתועד עם דוח כנה של תוצאות שליליות ולא חד-משמעיות. לא כוונן דבר אחרי ההרצה, ו-DEV-008 היא המשימה האחרונה של אבן דרך 2 שבה נכתב קוד.

### 13. במה תלויה המשימה הבאה
EDU-002 ו-DOC-001 מסתמכות על `docs/EXPERIMENTS.md` ועל מבנה הקוד הסופי כדי להסביר ולתעד. הצעד הבא בקו הפיתוח (למשל DEV-009, ניתוח תנועה) דורש אישור ואינו מתחיל אוטומטית.

---

## EDU-002: הרחבת חומרי הלימוד בעברית

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; מימוש בשלוש קריאות (2, 3a, 3b) באותו יום, 2026-12-05 (`IMPLEMENTATION.md`) |
| verdict ו-review | **APPROVED במחזור 1** (`workflow/tasks/EDU-002/REVIEW.md`): כל 17 הקריטריונים עברו, אין ממצא חוסם. ממצאים קלים: R-1 (Q23 הכליל את ירידת ה-AUC אצל `limited`; תוקן ברענון הסגירה), R-2 (חמש בדיקות נוספו דרך Bash, חריגת תהליך שתועדה, בלי פגם בתוכן), R-3 (בדיקת `# source:` חלשה, ללא פעולה), R-4 נפתר, R-5 (Mermaid לא רונדר, פעולת בעלים). הסטטוס הסמכותי: `workflow/STATUS.md` |
| commit | לא נכלל ב-commit |
| החלטות | אין חדשות (המוסכמות RD-1..RD-4 נקבעו על ידי ה-Orchestrator בשער A, לא ב-`docs/DECISIONS.md`) |
| בדיקות אחרי המשימה | 1722 passed (הריצה האחרונה של קריאה 3b; לפני המשימה 1570, אחרי קריאה 2: 1687, אחרי קריאה 3a: 1705) |
| קבצים | [TASK](../workflow/tasks/EDU-002/TASK.md) · [PLAN](../workflow/tasks/EDU-002/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/EDU-002/IMPLEMENTATION.md) |

### 1. מה היה קיים לפני
שבעה מסמכי לימוד בעברית מ-EDU-001 שתיארו את אבן הדרך הראשונה (core, spaces, episode, safety, simulator, demo). אף בדיקה לא נגעה ב-`learning/`. אחרי DEV-005 עד DEV-008 חלק מהם אמרו בטעות ש-Q-Learning, Dyna-Q ו-reward אינם ממומשים (PLAN §3.1, §3.2).

### 2. הבעיה שנפתרה
הבעלים צריך להסביר בהגנה את הקוד של אבן דרך 2 (reward, שני הסוכנים, ה-runner, הניסוי) בלי לשנן שורות. המסמכים הישנים היו מיושנים, ולא היה שום מנגנון שמזהה שמסמך חדל להתאים לקוד.

### 3. איך תוכנן הפתרון
PLAN: מוסכמות משותפות (תוויות סטטוס `[מימוש]` `[עתידי]` `[SIM]` `[PROP]`, הפניות `<path>::<symbol>`, קטעי קוד `# source:` שמועתקים מהקוד, פרטיות, סגנון Mermaid), שתי בדיקות חדשות שקושרות מסמך לקוד, ארבעה קבצים חדשים והרחבה של שבעת הקיימים. כל מסמך אומר מה ממומש, מה Proposed ומה פתוח. העבודה פוצלה לקריאות מפתח (PLAN §4.5): קריאה 2 (בדיקות, CODE_WALKTHROUGH, ALGORITHM_GUIDE, DATA_FLOW), 3a (HANDS_ON_GUIDE, EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP) ו-3b (DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE).

### 4. קבצים ורכיבים שנוצרו או שונו
חדשים: `learning/START_HERE.md`, `learning/CODE_WALKTHROUGH.md`, `learning/HANDS_ON_GUIDE.md`, `learning/EXPERIMENTS_GUIDE.md`, `tests/test_learning_docs.py`, `tests/test_learning_examples.py`. הורחבו ותוקנו: `learning/SYSTEM_OVERVIEW.md`, `DATA_FLOW.md`, `CODE_MAP.md`, `DESIGN_DECISIONS.md` (D-033..D-044), `ALGORITHM_GUIDE.md`, `DEFENSE_QUESTIONS.md` (36 שאלות), `GLOSSARY.md`. כותרות `##` מקוריות נשמרו (שינוי שם אחד מתועד ב-`IMPLEMENTATION.md`). אין שינוי ב-`backend/`.

### 5. למה נבחר המימוש
הבדיקות נכנסו לסוויטה הרגילה (RD-2, PLAN §6) כדי שסטייה בין מסמך לקוד תיכשל מיד, וזה האכיפה המעשית של `CLAUDE.md` §7. מוסכמת `<path>::<symbol>` (RD-3) מאפשרת בדיקה מכנית בלי תלות חדשה. תרגילי HANDS_ON בנויים כסקריפטים בתיקייה מתעלמת-git `results/hands_on/` (RD-1), כי ל-alpha, gamma, epsilon ומשקלי reward אין דגל בשורת הפקודה. מקור: PLAN §4.1, §6.

### 6. חלופות שנשקלו
PLAN §6: (RD-1) הוספת דגלי CLI ל-`experiments/train_agent.py` (שינוי קוד מחוץ להיקף, נדחה); (RD-2) סקריפט ב-`scripts/` שרץ ידנית; (RD-4) התקנת mermaid-cli לרינדור (תלות חדשה ורשת), ולכן נבחרה בדיקה מבנית בלבד.

### 7. החיבור לקוד הקיים
`tests/test_learning_docs.py` מייבא את `FORBIDDEN_IMPORTS` מ-`tests/test_package_boundaries.py` ומשווה אותו לקשתות שמצוירות ב-DATA_FLOW (DF-1) ולייבואים האמיתיים. `tests/test_learning_examples.py` מחשב את דוגמאות W-1..W-12 עם הקוד האמיתי (`StateSpace`, `reward_for_step`, `QLearningAgent`, `DynaQAgent`, `SafetyGate`) ומוודא שהקבוע המצוטט מופיע במסמך.

### 8. זרימת הנתונים
הקוד הוא המקור. המסמכים מצטטים ממנו קטעים ומספרים, ושתי הבדיקות קוראות את `learning/*.md` ומאמתות מול `backend/**` (דרך `ast`), מול `docs/EXPERIMENTS.md` (כל מספר עם 3 ספרות עשרוניות ב-EXPERIMENTS_GUIDE) ומול הקבצים בדיסק (קישורים ונתיבים). אין כתיבה חזרה לקוד.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m pytest tests/test_learning_docs.py tests/test_learning_examples.py`. לקריאה: [START_HERE](START_HERE.md). לתרגול: [HANDS_ON_GUIDE](HANDS_ON_GUIDE.md).

### 10. איך נבדק
בדיקות מכניות (Mermaid מבני עם 14 דוגמאות שליליות, קישורים, נתיבים, סמלים, קטעי source, פרטיות, כלל "לא מאושר", מבנה כל קובץ) ודוגמאות מחושבות. כל הפקודות של HANDS_ON הורצו, עם קוד יציאה וזמן ב-`IMPLEMENTATION.md`. הסוויטה המלאה: 1722 עברו, אזהרות כשגיאות. review עדיין לא בוצע בזמן הכתיבה.

### 11. מגבלות שנותרו
דיאגרמות Mermaid **לא רונדרו**: הבדיקה מבנית בלבד, וצריך מעבר ידני של הבעלים בתצוגה מקדימה. קטעי HANDS_ON הורצו דרך stdin ולא כקבצים (הרשאות הכתיבה של הסוכן). EXPERIMENTS_GUIDE קצר מיעד האורך. המסמכים קשורים לקוד בכוונה, ולכן refactor ישבור בדיקות עד לעדכון המסמכים. המשימה לא פותרת שאלות קליניות או אקדמיות פתוחות.

### 12. היכן נעצר הפיתוח
כל קבצי הלימוד נכתבו, EDU-002 אושרה (APPROVED, מחזור 1) ורענון הסגירה הוחל (Q23, קישור ב-START_HERE, CURRENT_STATE). הסוויטה המלאה עוברת (1751). דוח אבן הדרך של ה-Orchestrator: `learning/MILESTONE_2_REPORT.md`. הסטטוס הסמכותי ב-`workflow/STATUS.md`.

### 13. במה תלויה המשימה הבאה
באישור הבעלים ל-commit של אבן דרך 2 (פסק ה-review ודוח אבן הדרך כבר קיימים). לא מתחילים אבן דרך חדשה אוטומטית.

---

## DOC-001: יומן פיתוח ומצב נוכחי

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; קריאה 1 (היומן) וקריאה 3 (חלק ב) באותו יום, 2026-12-05 (`IMPLEMENTATION.md`) |
| verdict ו-review | **APPROVED במחזור 1** (`workflow/tasks/DOC-001/REVIEW.md`): כל 14 הקריטריונים עברו, אין ממצא חוסם. ממצאים: R-1 (חריגת תהליך, הוספת בדיקות דרך Bash, בלי פגם בתוכן), R-2 (בדיקת התאריכים חלשה), R-3 (CURRENT_STATE יתיישן אחרי סגירת המשימות; רוענן ברענון הסגירה), R-4 (RD-4 משמעות כפולה), R-5 (Mermaid לא רונדר). הסטטוס הסמכותי: `workflow/STATUS.md` |
| commit | לא נכלל ב-commit |
| החלטות | אין חדשות (RD-4..RD-7 נקבעו על ידי ה-Orchestrator ומתועדים ב-TASK) |
| בדיקות אחרי המשימה | 1722 passed (הריצה האחרונה של קריאה 3; בקריאה 1: 1570) |
| קבצים | [TASK](../workflow/tasks/DOC-001/TASK.md) · [PLAN](../workflow/tasks/DOC-001/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/DOC-001/IMPLEMENTATION.md) |

### 1. מה היה קיים לפני
ההיסטוריה ההנדסית פוזרה על 44 קבצי משימה, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `learning/MORNING_REPORT.md` (אבן דרך 1 בלבד), `workflow/STATUS.md` ו-Git. מקורות אחדים סתרו זה את זה (עמודת הסטטוס ב-`docs/ROADMAP.md`, "Current status" ב-`README.md`). `CLAUDE.md` §7 כבר כלל את כללי היומן ו-CURRENT_STATE (נוסף על ידי ה-Orchestrator, DOC-001 PLAN R-6).

### 2. הבעיה שנפתרה
סשן חדש, או הבעלים אחרי הפסקה, צריך להבין איך הפרויקט הגיע למצבו ולהמשיך רק מקבצים, בלי זיכרון שיחה. נדרש שחזור כנה (לא changelog) ומסמך מצב נוכחי, בלי להמציא תאריכים, נימוקים או commits.

### 3. איך תוכנן הפתרון
PLAN: יומן עם תבנית קבועה של 13 סעיפים לכל משימה, ציר זמן של Git שנבדק מול `git log`, ורשומות לפי סדר כרונולוגי. כלל יושרה: כל נימוק וחלופה מצוטטים ממקור או מסומנים **לא ידוע (unknown)**; Git גובר על רשומות סותרות. `CURRENT_STATE.md` עם תשעה סעיפים קבועים (PLAN §4.2). שלוש קריאות: 1 (12 רשומות ואי-התאמות), 2-3 משולבות בקריאות של EDU-002, ובקריאה 3 נכתבו שתי הרשומות האחרונות, תיקוני הסטטוס העובדתיים ו-CURRENT_STATE אחרון, אחרי שהסוויטה עוברת.

### 4. קבצים ורכיבים שנוצרו או שונו
`learning/DEVELOPMENT_JOURNAL.md` (14 רשומות), `learning/CURRENT_STATE.md`, ותיקוני סטטוס עובדתיים בלבד (RD-4 אפשרות a) ב-`README.md` ("Current status" ורשימת המבנה) וב-`docs/ROADMAP.md` (עמודת הסטטוס). בדיקות המבנה של היומן ו-CURRENT_STATE נמצאות ב-`tests/test_learning_docs.py`. אין שינוי ב-`CLAUDE.md`, בקבצי הסטטוס של ה-workflow וב-`learning/MORNING_REPORT.md`.

### 5. למה נבחר המימוש
RD-6: ציר זמן של Git ושדה commit בכל רשומה, ולא רשומות נפרדות ל-commits של נקודות שמירה (PLAN §6). RD-5: CURRENT_STATE והרשומות האחרונות נכתבים לפני פסק ה-review, ולכן הם אומרים "ממתין ל-review בזמן הכתיבה" ומפנים ל-`workflow/STATUS.md` כסמכותי. RD-4 (a): תיקון עובדתי של שורות סטטוס מיושנות בקבצים בבעלות המפתח, כי השארתן הייתה סותרת את CURRENT_STATE.

### 6. חלופות שנשקלו
PLAN §6: RD-4 (b) רק תיעוד אי-ההתאמה בלי תיקון; RD-5 (b) קריאה נוספת אחרי הפסק כדי שהקובץ יהיה סופי; RD-6 (b) רשומות נפרדות בנות 13 שאלות ל-commits של נקודות שמירה.

### 7. החיבור לקוד הקיים
היומן מקשר לתיקיות המשימה (`workflow/tasks/<ID>/`) ול-`docs/DECISIONS.md`, ומצטט קטעי קוד מ-`backend/**` שנבדקים על ידי אותן בדיקות של EDU-002. [START_HERE](START_HERE.md) מקשר ל-CURRENT_STATE ולהיומן, וההיפך.

### 8. זרימת הנתונים
מקורות (TASK, PLAN, IMPLEMENTATION, REVIEW, DECISIONS, `git log`, `git status`) נקראים בקריאה בלבד, והתוצר הוא שני קבצי Markdown. CURRENT_STATE נכתב אחרון ומבוסס על הפלט של `git status --porcelain`, `git branch --show-current` ו-`git log --oneline` באותו רגע.

### 9. איך להריץ ולהתנסות
לקרוא: [CURRENT_STATE](CURRENT_STATE.md) ואחריו היומן. לבדוק: `.venv\Scripts\python.exe -m pytest tests/test_learning_docs.py` (בדיקות `test_journal_*` ו-`test_current_state_*`). להשוות את סעיף 6 של CURRENT_STATE עם `git status --porcelain`.

### 10. איך נבדק
בדיקות: 14 הרשומות בסדר, 13 הסעיפים בכל רשומה, hashes ידועים בלבד (שבעה commits), לכל תאריך מקור, תשעת סעיפי CURRENT_STATE, קישורים, נתיבים, פרטיות וכלל "לא מאושר". ידנית: ציר הזמן מול `git log --all`. review עדיין לא בוצע בזמן הכתיבה.

### 11. מגבלות שנותרו
CURRENT_STATE מתיישן ברגע שהמצב משתנה (שינוי ב-working tree או פסק review); `workflow/STATUS.md` נשאר הסמכותי. סדר הרשומות באותו יום נגזר מ-`workflow/TASKS.md` ו-D-021 ולא משעון, כי אין שעות במקורות. נימוקים שלא תועדו מסומנים "לא ידוע (unknown)". `learning/MORNING_REPORT.md` עדיין מכסה אבן דרך 1 בלבד (בבעלות ה-Orchestrator).

### 12. היכן נעצר הפיתוח
היומן המלא, CURRENT_STATE ותיקוני הסטטוס נכתבו; DOC-001 אושרה (APPROVED, מחזור 1) ו-CURRENT_STATE רוענן ברענון הסגירה. אבן דרך 2 הושלמה; דוח ה-Orchestrator: `learning/MILESTONE_2_REPORT.md`. נשאר: סקירת הבעלים והחלטת commit.

### 13. במה תלויה המשימה הבאה
באישור הבעלים ל-commit של אבן דרך 2 (פסק ה-review כבר קיים). אחרי commit יש לעדכן את סעיפים 5 ו-6 של CURRENT_STATE. לא מתחילים משימה חדשה אוטומטית.

---

## QA-001: בדיקת טיפוסים סטטית (static type checking), תיקוני באגים ו-QA

משימת תחזוקה (לא אבן דרך), ולכן היא מופיעה כאן אחרי DOC-001 ומחוץ לסדר 14 הרשומות של אבן דרך 2. היא לא שינתה אף נוסחה, אלגוריתם או תוצאה ניסויית; כל התוצאות נשארות סינתטיות (`[SIM]`).

| שדה | ערך |
|-----|-----|
| תאריכים | TASK נוצר 2026-12-05; קריאת ה-developer הראשונה (D1) וקריאת ה-reviewer לתחזוקת בדיקות (R1) ב-2026-12-06; קריאת התיעוד (D2) ב-2026-12-06 (`workflow/tasks/QA-001/TASK.md`, טבלת הסטטוס) |
| verdict ו-review | **QA-001 reviewer verdict APPROVED (Cycle 1), ממתין להחלטת הבעלים על commit; שום דבר לא נכנס ל-commit.** R1 הסתיימה: אפס שגיאות בבדיקות של ה-reviewer. הסטטוס הסמכותי: `workflow/STATUS.md` |
| commit | לא נכלל ב-commit; HEAD הוא 672be78 (אבן דרך 2), ולא נדחף כלום |
| החלטות | D-045 ב-`docs/DECISIONS.md`: הכלי (pyright) אושר על ידי הבעלים כלי פיתוח בלבד; בחירות הטיפוסים הן Preliminary (שער ה-Orchestrator, סקירת הבעלים ממתינה) |
| בדיקות אחרי המשימה | 1760 עברו, 0 נכשלו (1751 מ-672be78 + 3 בדיקות רגרסיה של QA-001 + 6 בדיקות לכל קובץ שנוצרו עבור קובץ הלימוד החדש QA_001_REPORT.md) |
| קבצים | [TASK](../workflow/tasks/QA-001/TASK.md) · [PLAN](../workflow/tasks/QA-001/PLAN.md) · [IMPLEMENTATION](../workflow/tasks/QA-001/IMPLEMENTATION.md) · [REVIEW](../workflow/tasks/QA-001/REVIEW.md) · [דוח QA_001_REPORT](QA_001_REPORT.md) |

### 1. מה היה קיים לפני
סוויטת בדיקות מלאה שעברה (1751 בדיקות ב-672be78, אזהרות כשגיאות), אבל חלון הבעיות של Pylance (מצב basic, בעורך VS Code) הציג **104 שגיאות ב-21 קבצים**. לא היה כלי בשורת פקודה שמריץ את אותה בדיקה, ולא היה קובץ הגדרות לבדיקת טיפוסים.

### 2. הבעיה שנפתרה
**בדיקת טיפוסים סטטית (static type checking)** היא ניתוח של הקוד בלי להריץ אותו: הכלי קורא את ה-type annotations, מסיק טיפוסים לכל ביטוי, ומדווח כשערך מטיפוס אחד משמש במקום שמצפה לטיפוס אחר (למשל `None` במקום `float`). בפייתון ה-annotations **אינם נאכפים בזמן ריצה**: הקוד רץ גם כשהם שגויים.
**למה 1751 בדיקות עברו בזמן ש-Pylance הציג שגיאות?** בדיקה מריצה רק את המסלולים שהיא מפעילה, עם ערכים אמיתיים (מספר ולא `None`), ולכן שגיאה שמופיעה רק בהכרזה לא מדויקת לא נחשפת. הכלי הסטטי מנתח **את כל המסלולים** לפי הטיפוסים המוצהרים, גם מסלולים שאף בדיקה לא מגיעה אליהם. שתי הגישות משלימות זו את זו, ואף אחת לא מחליפה את השנייה.

### 3. איך תוכנן הפתרון
PLAN: להתקין כלי שורת פקודה שמשחזר את Pylance, ללמוד את 104 השגיאות, ולסווג אותן לפי **שורש הבעיה** ולא לפי שורה (הן נובעות מ-20 שורשים, קבוצות G1..G17). כללים: בלי להחליש את הבדיקה (לא `Any`, לא `cast`, לא directive ברמת קובץ, לא החרגת קבצים), בלי למחוק או להחליש בדיקות, ובלי שינוי התנהגות. התחלקות עבודה לפי בעלות: ה-developer תיקן קוד ייצור ובדיקות שלו (D1), ה-reviewer תיקן את `tests/review/` (R1, כי הוא הבעלים שלהן), וה-developer סגר את התיעוד (D2).
**הסיווג של 104 השגיאות (סעיף 6 בבריף):**

| סיווג | מספר שגיאות |
|-------|-------------|
| באג אמיתי בזמן ריצה (G8) | 1 |
| type annotation חסר או שגוי | 15 |
| חסר narrowing | 27 |
| ממשק או protocol שגוי | 3 |
| test double או fixture עם טיפוסים שגויים | 45 |
| קלט לא תקין במכוון בבדיקה שלילית (G14c) | 1 |
| מגבלה של הכלי או stub לא מדויק (G12, G13b) | 12 |
| **סך הכול** | **104** (נגזר) |

### 4. קבצים ורכיבים שנוצרו או שונו
- **חדש:** `pyrightconfig.json` (מצב basic; כולל `backend`, `experiments`, `tests`, `scripts` ו-`.claude/hooks`), `tests/test_qa001_regressions.py` (3 בדיקות), [דוח QA_001_REPORT](QA_001_REPORT.md) של ה-Orchestrator.
- **קוד ייצור:** `backend/core/difficulty.py`, `backend/training/runner.py`, `backend/training/evaluation.py`, `experiments/analysis.py`, `experiments/demo_simulation.py`, `experiments/run_experiments.py`, `experiments/svg_plot.py`, `experiments/train_agent.py`, `scripts/extract_docx_text.py`.
- **בדיקות של ה-developer:** `tests/test_evaluation_protocol.py`, `test_learning_docs.py`, `test_learning_examples.py`, `test_package_boundaries.py`, `test_reward.py`, `test_rule_baseline.py`, `test_simulated_patient.py`, `test_training_runner.py`.
- **בדיקות של ה-reviewer:** `tests/review/test_dev003_independent.py`, `test_dev004_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py`, `test_edu002_doc001_independent.py`.
- **תיעוד:** `docs/DECISIONS.md` (D-045), הרשומה הזאת, CURRENT_STATE, START_HERE.

### 5. למה נבחר המימוש
- **תיקון שורש משותף במקום תיקון שורה-שורה.** דוגמה (G15a, `backend/training/runner.py`): שדה שהוצהר `observation: object` שונה ל-`observation: ObservedSetPerformance`. שורה אחת תיקנה 4 שגיאות בבדיקות והפכה 8 הערות `# type: ignore` למיותרות (3 ב-`runner.py`, 5 ב-`analysis.py`; בסך הכול הוסרו 9 הערות, יחד עם אחת ב-`test_evaluation_protocol.py`):
```python
# לפני
observation: object
# אחרי
observation: ObservedSetPerformance
```
- **הכרזה מדויקת במקום suppression.** דוגמה (G3, `experiments/demo_simulation.py`): הקריאה `dict(next_set_number=2, patient_stopped_early=False, ...)` הוסקה כ-`dict[str, int]` (ו-`False` הופך `int`), ולכן הוחלפה ב-`TypedDict` עם dict literal. הערכים זהים.
- **narrowing מפורש.** כשערך יכול להיות `None` לפי הטיפוס, נוספה בדיקה שזורקת `TypeError` (אותו סוג חריגה שהקוד זרק קודם, כשנכשל על `None`) ולא סינון שקט: בשלושה מסלולים שלא אמורים לקרות (D-2 בתוכנית). `assert isinstance(...)` או `assert ... is not None` שימשו במקומות שבהם הערך מובטח בבדיקה עצמה.
- **suppression צר רק לקלט לא תקין במכוון (2 בסך הכול).** דוגמה (G10, `tests/review/test_dev003_independent.py`): test double שמחזיר בכוונה ערכים שגויים כדי לבדוק ש-safety gate נכשל בצורה סגורה (fail closed). הטיפוס תוקן וה-suppression היחיד נמצא בשורת ה-`return` המכוונת, עם נימוק מעליה (S-1):
```python
return self._result  # pyright: ignore[reportReturnType]
```
  ה-suppression השני (S-2) הוא בלולאה השלילית של `profile_at_session` ב-`tests/review/test_dev008_independent.py`, שמעבירה `True` ו-`1.0` בכוונה ומצפה ל-`TypeError` או `ValueError`.
- **תיקונים לפי סוג:** annotation שגוי תוקן בהכרזה; narrowing חסר נוסף כ-check מפורש; protocol שגוי תוקן בממשק (`SessionPatient` ב-`backend/training/evaluation.py`); test double שגוי תוקן בהגדרה שלו; מגבלת כלי (stub של numpy: `np.random.get_state(legacy=True)` מוגדר כ-`dict | tuple`) טופלה ב-`assert isinstance(state, tuple)`, ובזמן ריצה `legacy=True` הוא ברירת המחדל.
- **באג אמיתי אחד (G8, חומרה נמוכה):** `scripts/extract_docx_text.py` קרא ל-`__doc__.splitlines()`. תחת `python -OO` ה-docstrings נמחקים, `__doc__` הוא `None` והסקריפט קורס ב-`AttributeError`. הפקודה המתועדת לא משתמשת ב-`-OO`, ולכן הבאג היה רדום. התיקון: `summary = __doc__.splitlines()[0] if __doc__ else None`. בדיקת הרגרסיה T-1 **נכשלה** על ייצוא של 672be78 ועוברת עכשיו. T-2 ו-T-3 מקבעות את התנהגות ה-`TypeError` ועוברות גם לפני התיקון וגם אחריו.
- **לא נמצא באג באף אלגוריתם מוגן:** Model A, reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds, evaluation ו-statistics.

### 6. חלופות שנשקלו
PLAN §10 (D-1..D-5, מספור מקומי של התוכנית, לא מזהי החלטות): (D-1) להמיר גם את ההערות `# type: ignore` הקיימות, או להשאיר ולבצע audit בלבד, ונבחר audit. (D-3) `operator.gt` להשוואת tuple: **לא עבד** עם ה-typeshed הנוכחי, ולכן `_as_tuple` הפך generic (`Iterable[_T] -> tuple[_T, ...]`) וההשוואה `later > earlier` וסדר החריגות נשארו זהים. (D-4) `list[ParameterSet]` לעזרי parametrize, כולל 6 שגיאות נגזרות ב-`tests/review/test_edu002_doc001_independent.py` שתוקנו ב-narrowing. נדחו: `Any`, `cast`, אי-הכללת קבצים ומצב strict (מסתירים או מנפחים אבחנות), והוספת pyright ל-`requirements.txt` (זו לא תלות של המוצר).

### 7. החיבור לקוד הקיים
התיקונים הם בהכרזות ובבדיקות בלבד; אף פונקציה לא שינתה חתימה בזמן ריצה, ו-`backend.rl` לא נגע. כללי החבילות (`tests/test_package_boundaries.py`) ובדיקות התיעוד (`tests/test_learning_docs.py`) ממשיכים לעבור. הכלי הוא תוספת לתהליך האימות לצד pytest: pytest בודק התנהגות, pyright בודק עקביות טיפוסים.

### 8. זרימת הנתונים
אין שינוי בזרימת נתונים בקוד. בתהליך האימות: מקור הקוד ו-`pyrightconfig.json` נכנסים ל-pyright, ויוצא דוח אבחנות (קובץ, שורה, כלל). שקילות ההרצה הוכחה כך: ניסויים (`demo_simulation`, `reward_curves`, `train_agent` עם q-learning ועם dyna-q, ו-`run_experiments --quick`, כולם עם seed 2026) הניבו 29 קבצים בשתי ההרצות; 28 זהים ב-SHA-256; הקובץ היחיד השונה הוא `quick/timing.csv` (זמני ריצה, wall-clock), שהוחרג בכוונה.

### 9. איך להריץ ולהתנסות
מתיקיית הפרויקט (PowerShell):
```powershell
.venv\Scripts\python.exe -m pyright
.venv\Scripts\python.exe -m pytest -q
```
צורת ה-module (`-m pyright`) נדרשת כי `pyright.exe` חסום במחשב הזה על ידי Windows Application Control, ולא נעשה ניסיון לעקוף את המדיניות. הכלי הוא **כלי פיתוח בלבד**: הוא הותקן ל-`.venv` באישור הבעלים, אינו ב-`requirements.txt` ואינו נחוץ להרצת המוצר. תוצאה צפויה: `0 errors, 0 warnings` על 71 קבצים. להתנסות: להוסיף בקובץ בדיקה הכרזה שגויה (למשל `x: int = None`) ולהריץ שוב.

### 10. איך נבדק
- **pyright:** 104 שגיאות לפני, **0 שגיאות ו-0 warnings, 71 קבצים** אחרי (ה-Orchestrator הריץ מחדש). בנקודת הבסיס הרשימות של Pyright ושל Pylance זהות. Pyright בודק גם את `.claude/hooks/enforce_file_ownership.py` ומצא 0 שגיאות.
- **pytest:** 1760 עברו (1751 + T-1..T-3 + 6 בדיקות מפורמטרות של `tests/test_learning_docs.py` על הקובץ החדש QA_001_REPORT.md), 0 נכשלו; `compileall` הסתיים ב-exit 0.
- **שלמות הבדיקות:** 9 הערות `# type: ignore` מיותרות הוסרו, נוספו 2 suppressions צרים, ואף בדיקה לא נמחקה, לא דולגה ולא הוחלשה. בקבצי `test_dev005_independent.py` הגרסה הישנה והחדשה של `random_config`/`random_valid` נתנו תוצאות זהות ב-200 seeds × 25 הגרלות (זרם ה-RNG לא השתנה).

### 11. מגבלות שנותרו
- **audit של הערות `# type: ignore` קיימות:** Pyright מתייחס להערה כזו כהתעלמות מכל השורה. הרצה עם `enableTypeIgnoreComments: false` על עותק scratch חשפה **117 אבחנות ב-89 שורות שונות, מאחורי 108 שורות `# type: ignore`**: 26 בקוד ייצור (10 ערכים לא מאומתים שנבדקים בזמן ריצה, ב-`backend/rl/episode.py`, `backend/rl/q_learning.py` ו-`backend/training/baselines.py`; 16 שורות תוצאה מסוג `dict[str, object]` ב-`experiments/run_experiments.py`) ו-91 בבדיקות (בעיקר קלט לא תקין בכוונה). לא נמצא בהן באג, והן לא תוקנו (D-1).
- **ההודעה על `sys.stderr.reconfigure`** ב-hook שהבעלים ראה בעבר **לא שוחזרה** במצב basic, וה-hook לא שונה.
- **Pylance עצמו לא נבדק מחדש בסוף המשימה**; האימות הסופי הוא ב-Pyright CLI. הרשימות היו זהות בבסיס, אבל אין לכך הוכחה אחרי התיקונים.
- **Mermaid לא רונדר:** אין renderer (`mmdc` לא מותקן). 24 בלוקים, אף אחד לא רונדר; 18 מהם (אלה שבקבצי `learning/` שנאספים ב-`tests/test_learning_docs.py`) נבדקים מבנית, ו-5 הבלוקים ב-`docs/EXERCISE_GEOMETRY.md` ובלוק אחד ב-`learning/MORNING_REPORT.md` אינם מכוסים בבדיקה זו. כולם ממתינים לבדיקה ידנית בתצוגה מקדימה (רשימה ב-"Orchestrator checks" ב-[TASK](../workflow/tasks/QA-001/TASK.md)). רשומה זו לא הוסיפה תרשים.
- בדיקות ה-reviewer הבלתי תלויות (R2) והאימות הסופי של התיעוד טרם הושלמו בזמן הכתיבה.

### 12. היכן נעצר הפיתוח
D1, R1 ו-D2 הושלמו: הקוד והבדיקות מתוקנים, 0 שגיאות בכלי, והתיעוד (הרשומה הזאת, CURRENT_STATE, START_HERE, D-045) נכתב. המשימה בבדיקה, ושום דבר לא נכנס ל-commit או נדחף.

### 13. במה תלויה המשימה הבאה
באישור הבעלים לסקירה ול-commit של עבודת QA-001 (ושל אבן דרך 2 אם טרם הוחלט, ראו CURRENT_STATE). אופציונלית, ורק באישור: משימת המשך להמרת ההערות `# type: ignore` הקיימות להכרזות מדויקות. לא מתחילים משימה חדשה אוטומטית.

---

## QA-002: הערות `# type: ignore` היסטוריות (historical type suppressions)

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/QA-002/TASK.md), [PLAN](../workflow/tasks/QA-002/PLAN.md), [IMPLEMENTATION](../workflow/tasks/QA-002/IMPLEMENTATION.md), [REVIEW](../workflow/tasks/QA-002/REVIEW.md), [המלאי המלא](../docs/QA_002_SUPPRESSION_INVENTORY.md) |
| החלטה | D-062 ב-`docs/DECISIONS.md` (נקראה D-046 לפני INT-001), סטטוס **Preliminary** |
| תאריכים | קריאת D1 ב-2026-12-07 (לפי IMPLEMENTATION); תאריכי R1 ו-D2 לא נרשמו בקבצי המשימה (לא ידוע) |
| verdict | טרם ניתן: R2 (אימות עצמאי) טרם רץ בזמן הכתיבה (מאוחר יותר: R2 APPROVED, ראו REVIEW) |

### מה היה לפני
QA-001 הביאה את Pyright ל-0 שגיאות, אבל השאירה 108 הערות `# type: ignore[...]`. Pyright מתייחס לכל הערה כזו כהתעלמות מכל השורה (הקוד בסוגריים הוא מ-mypy ואינו משמעותי לו), ולכן כל שגיאה עתידית בשורות האלה הייתה נעלמת בשקט.

### הבעיה
ה-audit הראה ש-108 ההערות הסתירו 117 אבחנות (diagnostics) על 89 שורות, ו-19 הערות לא הסתירו כלום. נדרש לסווג כל אבחנה ולהחליט: לתקן בטיפוסים, או להשאיר הערה צרה ומנומקת.

### העיצוב
- **ייצור (26 אבחנות, אפס הערות בסוף):** `TypeGuard[int]` ב-`_is_plain_int` (`q_learning.py`), פונקציית עזר `_require_int` ב-`episode.py` (אותה הודעת `TypeError`, אותו סדר בדיקות), בדיקת `None` ב-`baselines.py` (נתיב שלא ניתן להגיע אליו), ופונקציות `_as_int` / `_as_float` ב-`run_experiments.py` כי תאי השורות הם `dict[str, object]`. אין `Any` ואין `cast`.
- **בדיקות:** 16 אבחנות תוקנו בטיפוסים (assert צר, חתימה מפורשת לתוצאות דמה (test double), פרמטר מוער). 75 אבחנות הן מכוונות (קלט לא תקין בתוך `pytest.raises`, שינוי של dataclass קפוא, הפרת פרוטוקול מכוונת) והמשפט נשאר בדיוק כמו שהיה, עם הערה בצורה `# pyright: ignore[<rule>]  # <tag>: <reason>`. התגיות: `invalid-input`, `test-double`, `numpy-stub`, `analyzer-limit`.
- **מבחן מדיניות:** `tests/test_type_suppression_policy.py` קורא רק הערות (באמצעות `tokenize`, כך שמחרוזות לא נתפסות) ודוחה `type: ignore`, כל התעלמות של Pyright בקוד ייצור, התעלמות בלי רשימת כללים או בלי תגית ונימוק, והנחיית Pyright ברמת קובץ.

### קבצים ולמה
`backend/rl/q_learning.py`, `backend/rl/episode.py`, `backend/training/baselines.py`, `experiments/run_experiments.py` (טיפוסים בלבד); 18 קבצי בדיקות של ה-developer; 6 קבצי בדיקות של ה-reviewer (R1: המרת הערות בלבד); `docs/QA_002_SUPPRESSION_INVENTORY.md` (117 שורות, מלאי מלא); `docs/DECISIONS.md` (D-062).

### חלופות שנדחו
להשאיר הערות כלליות (מסתירות באגים עתידיים); `Any` או `cast` (מסתירים את הטיפוס); TypedDict או dataclass לשורות הניסוי (משנה את חוזה כתיבת ה-CSV); הנחיה `# pyright: basic` ברמת קובץ (מסתירה שגיאות אמיתיות); שמירת סקריפט ה-audit ב-repo (נדחה לשלב 10).

### זרימת נתונים והרצה
אין שינוי בזרימת הנתונים: אותם נוסחאות, seeds ותוצאות. פלטי הניסויים הושוו לבסיס (SHA-256 אחרי נרמול סוף שורה ושורות זמן ריצה) ללא הבדל. בדיקה: `.venv\Scripts\python.exe -m pyright` (0 שגיאות), `.venv\Scripts\python.exe -m pytest tests/test_type_suppression_policy.py`.

### בדיקות
מבחן המדיניות מוסיף 14 בדיקות (בדיקת העץ כולו, מקרה חיובי, 12 מקרים שליליים); בדיקות ה-`run_experiments` קיבלו 3 בדיקות לפונקציות העזר ב-D1. ה-audit בלי הערות (strip-all) מציג בדיוק 77 אבחנות על 64 שורות, כולן ב-`tests/`, וה-audit למציאת הערות מיותרות מציג 0.

### מגבלות
חלק מהנתיבים בלתי נגישים היום וזורקים עכשיו `TypeError` (D-062, Preliminary, ממתין לסקירת הבעלים). הניסוי המלא בגודל ברירת המחדל לא הורץ מחדש. המבחן בודק את צורת ההערות, לא שהאבחנה עדיין קיימת; לכך משמש ה-audit.

### היכן נעצרנו ומה הבא
D1, R1 ו-D2 הושלמו; נותרו R2 (אימות עצמאי) וסגירת ה-Orchestrator. המשימה הבאה (DEV-009 ואילך) לא התחילה כחלק מ-QA-002.

---

## RES-003: מחקר על פונקציית התגמול (reward function research)

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/RES-003/TASK.md), [PLAN](../workflow/tasks/RES-003/PLAN.md), [IMPLEMENTATION](../workflow/tasks/RES-003/IMPLEMENTATION.md), [REVIEW](../workflow/tasks/RES-003/REVIEW.md), [המסמך](../docs/REWARD_RESEARCH.md) |
| החלטה | D-063 ב-`docs/DECISIONS.md` (נקראה D-047 לפני INT-001), סטטוס **Proposed** |
| תאריכים | 2026-12-06 עד 2026-12-07 (לפי רשומות המשימה; שעות לא ידועות) |
| verdict | APPROVED (ראו REVIEW) |

### 1. מה היה קיים לפני
תגמול ניסיוני (DEV-005, `backend/reward/set_reward.py`): סכום של accuracy, movement quality, time ו-completion, בונוס לסיום session וקנס על quit. מדידה קודמת (RESEARCH_NOTES §8.4, EXPERIMENTS §8.2) הראתה שהתגמול מעדיף את הרמה הקלה ביותר.

### 2. הבעיה שנפתרה
להסביר מתמטית למה התגמול מעדיף קושי נמוך, ולהציע חלופות ניסיוניות (לא default) ל-DEV-009.

### 3. איך תוכנן הפתרון
משימת מחקר ותיעוד בלבד. המסמך `docs/REWARD_RESEARCH.md` נכתב סעיף אחר סעיף. כל טענה מתויגת: [LIT] (רק האפיון ו-Tsiakas 2015), [SIM] (תוצאת סימולטור), [HYP] (השערה), [CLIN] (שאלה קלינית פתוחה).

### 4. קבצים ורכיבים שנוצרו או שונו
`docs/REWARD_RESEARCH.md` (חדש), `experiments/reward_term_analysis.py` (חדש, פלט ל-stdout בלבד), `tests/test_reward_term_analysis.py` (חדש, 10 בדיקות), `workflow/tasks/RES-003/IMPLEMENTATION.md`. קוד ה-backend לא שונה.

### 5. למה נבחר המימוש
הסקריפט הקיים `reward_curves` בודק רק 3 תאים. הסקריפט החדש בודק את כל 60 התאים של Model A, ומחשב לכל רכיב בתגמול את Spearman מול מדד הקושי D, את הבחירה החמדנית (one-step) של C1 ואת טבלת break-even של הסתברות quit.

### 6. חלופות שנשקלו
לשנות את התגמול ה-default (לא מורשה); להוסיף היסטוריה ל-state (60 x K מצבים, שינוי ארכיטקטורה, D-033); תגמול נלמד (נדחה לעתיד).

### 7. החיבור לקוד הקיים
הסקריפט משתמש רק ב-API ציבורי: `reward_for_step`, `SyntheticPatient`, `difficulty_index` (D-042). המועמדים C1-C4 צריכים מה-runner את s, הפעולה שבוצעה, s' והתצפית הקודמת (`runner.py:294-320`).

### 8. זרימת הנתונים
מצב קושי -> `settings_for` -> סט ראשון בסימולטור -> תצפית -> `reward_for_step` -> ממוצע לכל רכיב בכל תא -> טבלאות.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m experiments.reward_term_analysis --seed 2026 --samples 200`

### 10. איך נבדק
`tests/test_reward_term_analysis.py`: דטרמיניזם, אין כתיבת קבצים, Spearman ידוע, נוסחה סגורה ל-discounted value, ו-kappa = 0 משחזר את ה-default. pyright: 0 שגיאות.

### 11. מגבלות שנותרו
רק סטים ראשונים (ללא עייפות); הממצאים תלויים בסימולטור (מעגליות: המונוטוניות בנויה בתוכו); אין בסימולטור קשר בין קושי לשיפור עתידי; כל הערכים [SIM], TBD - requires validation.

### 12. היכן נעצר הפיתוח
המסמך הושלם ואושר (APPROVED); D-063 נרשם כ-Proposed וממתין לאישור הבעלים.

### 13. במה תלויה המשימה הבאה
DEV-009 מממש את C1-C4 כאסטרטגיות ניסיוניות. HD-3 ו-HD-4 (theta_A, משקלי D, תגמול מודע-קושי) הן שאלות לבעלים ולפיזיותרפיסטית.

## INT-001: שחזור העבודה המקומית של אבן דרך 3 אל main ותיקוני ה-audit

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/INT-001/TASK.md), [PLAN](../workflow/tasks/INT-001/PLAN.md), [IMPLEMENTATION](../workflow/tasks/INT-001/IMPLEMENTATION.md), [AUD-002 REVIEW](../workflow/tasks/AUD-002/REVIEW.md) |
| החלטות | D-062 (לשעבר D-046, Preliminary), D-063 (לשעבר D-047, Proposed), D-064 (DEV-009, Proposed); הערות תיקון ל-D-048, D-050, D-055 בלי שינוי סטטוס |
| תאריכים | 2026-12-20 (לפי TASK.md של INT-001) |
| verdict | ממתין לסקירה (Cycle 1) |

### 1. מה היה קיים לפני
ה-PR של השותף מוזג ל-main עם אפליקציית ה-Web ב-`docs/` ועם תוספות backend: Model B (`backend/rl/model_b.py`, `backend/training/model_b_runner.py`), אפשרויות ה-reward של D-050 ומגני הדיוק D-048/D-055. העבודה המקומית של אבן דרך 3 (QA-002, RES-003 והקוד של DEV-009) לא נדחפה מעולם, ונשמרה רק בענף גיבוי וב-stash. בנוסף, מספרי ההחלטות המקומיים D-046..D-048 התנגשו במספרים של main.

### 2. הבעיה שנפתרה
(א) להחזיר את העבודה המקומית לעץ העבודה בלי לדרוס אף שינוי של main. (ב) לתת מספרים חדשים להחלטות המקומיות. (ג) לתקן את ממצאי AUD-002 שנבחרו לתיקון: ה-runner של Model A וההערכה הקפואה לא גבו את ה-change cost (B-01) ולא העבירו את הדיוק לשער הבטיחות, כך שמגנים D-048/D-055 היו "שקטים" שם (B-02); תיעוד מיושן (B-03); OverflowError במקום ValueError (B-04); סקריפטים שמריצים את כל העבודה גם על `--help` ודורסים קבצים ב-`docs/` (B-05); קריסת קידוד ב-Windows (B-06).

### 3. איך תוכנן הפתרון
שחזור קובץ-קובץ לפי טבלת השחזור של PLAN.md: קבצים ש-main לא שינה שוחזרו ביט-לביט מ-Git (בקריאה בלבד: `git show`, ואימות hash). שני קבצים ששונו בשני הצדדים מוזגו ידנית: `backend/rl/q_learning.py` (ה-TypeGuard המקומי + `load_q_table` של main) ו-`docs/DECISIONS.md` (רק תוספות). אחר כך מספור מחדש, התאמות תאימות, ותיקוני B-01..B-06 עם בדיקות רגרסיה.

### 4. קבצים ורכיבים שנוצרו או שונו
קוד: `backend/reward/strategies.py`, `backend/training/reward_dispatch.py`, `backend/training/runner.py`, `backend/training/evaluation.py`, `backend/training/model_b_runner.py`, `backend/safety/constraints.py`, `backend/reward/set_reward.py`, `backend/rl/q_learning.py` וחמישה סקריפטים ב-`scripts/` + `scripts/analyze_trial.py`. בדיקות חדשות: `tests/test_reward_strategies.py`, `tests/test_reward_dispatch.py`, `tests/test_difficulty_index.py`, `tests/test_int001_compat.py`, `tests/test_int001_fixes.py`. תיעוד: `docs/DECISIONS.md`, `docs/MDP_DESIGN.md`, `docs/WEB_AGENT_EVALUATION.md`, `docs/QA_002_SUPPRESSION_INVENTORY.md`, `docs/README.md`. הרשימה המלאה: IMPLEMENTATION.md.

### 5. למה נבחר המימוש
שחזור ביט-לביט מבטיח שאין שינוי "בשקט" בקבצים המשוחזרים, ו-`git diff` מראה רק את עריכות INT-001. ב-B-01 ו-B-02 התיקון הוא אותו ביטוי שה-runner של Model B כבר השתמש בו (`difficulty_changed = executed is not KEEP`, והדיוק של הסט האחרון ב-`SafetyContext`), כך ששני ה-runners מתנהגים אותו דבר. עם ההגדרות הרגילות (change cost 0, שער בלי מגני דיוק) התוצאות זהות ביט-לביט, וזה נבדק בהשוואת פלטים.

### 6. חלופות שנשקלו
להשאיר את Model A בלי change cost ולתעד את חוסר העקביות (נדחה: זה פגם מול ההגדרה של D-050). לחשב מחדש את תוצאות Model A המוקלטות (נדחה כרגע: החלטת Orchestrator, רק הערה במסמך). להחליש את מבחן מדיניות ההתעלמויות כדי לקבל את הערות `type: ignore` של main (נדחה: הקוד קיבל טיפוסים במקום).

### 7. החיבור לקוד הקיים
`reward_dispatch.step_reward` מקבל עכשיו `difficulty_changed` ומעביר אותו גם לאסטרטגיות דרך `RewardContext`. האסטרטגיות כוללות רכיב שמיני, `change_cost`. ה-runner של Model B דוחה `TrainingConfig` עם אסטרטגיה. `difficulty_index` עבר ל-`backend/core/difficulty.py` ו-`experiments/analysis.py` מייצא את אותו אובייקט.

### 8. זרימת הנתונים
סט t משוחק → הדיוק שלו נכנס ל-`SafetyContext(completed_sets=t, last_target_accuracy=...)` → השער מסנן פעולות → הפעולה המבוצעת יוצרת את s' → סט t+1 משוחק → ה-reward מחושב מהתצפית שלו, עם `difficulty_changed` של הפעולה המבוצעת → הסוכן לומד מהפעולה המבוצעת (D-037).

### 9. איך להריץ ולהתנסות
`python -m experiments.train_agent --episodes 20 --reward-strategy difficulty_weighted`; `python scripts/export_web_model.py --check` (לא כותב כלום, מחזיר 1 אם קובץ שנוצר אינו מעודכן); `python scripts/pretrain_web_agent.py --help` (מדפיס עזרה בלבד).

### 10. איך נבדק
חבילת הבדיקות המלאה, `node docs/tests/logic.test.mjs`, Pyright (18 → 10 שגיאות, כולן ב-`scripts/`), חבילת pytest המלאה (2357 עברו ב-Cycle 1, 2412 ב-Cycle 2), והשוואה ביט-לביט של פלטי ברירת המחדל (demo, reward_curves, train_agent, run_experiments --quick) מול main לפני השינוי: זהים פרט לשורות זמן ונתיב. בדיקות רגרסיה לכל אחד מ-B-01..B-06, כולל בקרה שלילית שמראה שבלי המגן הפעולה אכן נעשית קשה יותר.

### 11. מגבלות שנותרו
מספרי Model A ב-`docs/WEB_AGENT_EVALUATION.md` וב-`docs/js/model/dyna_q_prior.json` הופקו בלי change cost (מסומן במסמך). DEV-009 עדיין IN PROGRESS: חלק מקריטריוני הקבלה שלו פתוחים. כל המקדמים [SIM], TBD - requires validation.

### 12. היכן נעצר הפיתוח
Cycle 1 של INT-001 הסתיים אצל ה-developer, וה-reviewer החזיר CHANGES_REQUIRED. Cycle 2 (באותו יום, 2026-12-20) תיקן את הממצאים:
- **R-3:** שני מספרי החלטה ישנים ב-CURRENT_STATE.
- **R-4:** `--help` של `evaluate_web_agent.py` קרס עם UnicodeEncodeError כשה-stdout הוא pipe בקידוד ישן של Windows. כל כלי ה-CLI ב-`scripts/` וב-`experiments/` עוברים עכשיו ל-UTF-8 לפני כל פלט, דרך `experiments/console.py`; שני סקריפטים שלא מייבאים מהמאגר קיבלו עותק קטן של אותה פונקציה.
- **R-5:** החישוב מחדש של התגמול ב-`experiments/analysis.py` מעביר עכשיו `difficulty_changed`, כמו ה-runner. פלטי ברירת המחדל לא השתנו.
- **R-2 של INT-001W:** `docs/js/export.js` לא נופל על סשן שמור שה-`setResults` שלו אינו מערך.
- **R-3 של INT-001W:** הערה ב-DECISIONS על End מוקדם אחרי סט מלא.

AMIT.md נכתב על ידי ה-Orchestrator.

### 13. במה תלויה המשימה הבאה
סקירת INT-001, אחר כך השלמת DEV-009 (מחזור סקירה מלא), ואז DEV-010..DEV-014 עם המספרים השמורים D-065..D-067.

## ALG-001: אימות אלגוריתמי, שלב 1 — אימות ה-MDP

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/ALG-001/TASK.md), [PLAN](../workflow/tasks/ALG-001/PLAN.md), [IMPLEMENTATION](../workflow/tasks/ALG-001/IMPLEMENTATION.md), [ALG-001A REVIEW](../workflow/tasks/ALG-001A/REVIEW.md) |
| החלטות | D-068..D-075 (כולן Proposed; D-075 ב-Cycle 2); הערת טקסט על D-047 סעיף 2 (F-24) בלי שינוי סטטוס |
| תאריכים | 2026-12-20 (לפי TASK.md של ALG-001; ריצת הניסוי של Cycle 2 לפי `timing.csv`: 21:14-21:33) |
| verdict | Cycle 1: CHANGES_REQUIRED (REVIEW.md); Cycle 2 ממתין לסקירה |

### 1. מה היה קיים לפני
שני מודלים של MDP: Model A (מצב = רמת קושי בלבד, 60 מצבים) ו-Model B (רמת קושי + רמת ביצוע p של הסט האחרון, 180 מצבים), Q-Learning ו-Dyna-Q, שער בטיחות עם מגני דיוק (D-048, D-055), וסימולטור מטופלים. ה-MDP תואר ב-`docs/MDP_DESIGN.md`, אבל אף בדיקה לא הוכיחה מתמטית שהוא עקבי, ולא נמדד עד כמה הוא Markov.

### 2. הבעיה שנפתרה
הבעלים ביקש לשחזר את ה-MDP המלא (S, A, P, R, γ, התפלגות התחלתית, מצבים סופיים, בטיחות), לבדוק את תכונת Markov, לאמת את מודל המעברים, לכתוב בדיקות מתמטיות ומודלי ייחוס עם פתרון ידוע, לתקן באגים שאושרו ולתעד מגבלות. השאלות: האם הניסוח מתאים, איזה מידע חסר, האם הסוכן יכול ללמוד מדיניות טובה מהמצבים האלה, ואילו מגבלות נשארות.

### 3. איך תוכנן הפתרון
קודם נבנה kernel מדויק של הסימולטור: לכל חזרה הסתברות פרישה q_k והסתברות פגיעה h_k, עייפות דטרמיניסטית בהינתן השלמה, ומספר הפגיעות מתפלג Poisson-binomial. בעזרתו מחשבים בדיוק (בלי דגימה) את ההתפלגות של תוצאת הסט. כל הספים בבדיקות נגזרו מה-kernel המדויק ולא מהרצה. אחר כך: בדיקות דטרמיניסטיות למרחב המצבים והפעולות, בדיקות סטטיסטיות עם seed קבוע (4 סיגמה ו-chi-square), בדיקות aliasing, וארבעה MDP ייחוס (R1-R4) שנפתרים ב-value iteration ומשווים אליהם את הסוכן.

### 4. קבצים ורכיבים שנוצרו או שונו
חדש: `experiments/mdp_validation.py` (CLI אופציונלי), ושבעה קבצי בדיקות: `tests/test_mdp_model_a.py`, `tests/test_mdp_model_b.py`, `tests/test_mdp_reference_kernel.py`, `tests/test_mdp_markov_property.py`, `tests/test_mdp_episode_semantics.py`, `tests/test_reference_mdp_learning.py`, `tests/test_mdp_python_js_consistency.py`. שונה: `backend/training/model_b_runner.py` (בדיקת קלט D-071 ו-docstrings), docstrings בלבד ב-`backend/training/evaluation.py`, `backend/core/difficulty.py`, `backend/rl/episode.py`, הערה בלבד ב-`docs/js/reward.js`, `docs/MDP_DESIGN.md`, `docs/DECISIONS.md`, ו-`tests/test_cli_console_encoding.py`.

### 5. למה נבחר המימוש
kernel מדויק נותן הוכחה ולא הערכה: אם שתי התפלגויות שונות בחישוב מדויק, אין צורך בסבלנות סטטיסטית. בדיקות מול הסימולטור האמיתי מוודאות שה-kernel עצמו נכון. מודלי ייחוס עם פתרון ידוע מבדילים בין "הקוד שגוי" לבין "הבעיה קשה": אם הסוכן מוצא את האופטימום ב-MDP אמיתי, אז חריגה בבעיה שלנו נובעת מהמודל ולא מהמימוש.

### 6. חלופות שנשקלו
רק סימולציית Monte Carlo (נדחה: ספים שנקבעים מהרצה שבירים). הוספת אינדקס הסט למצב כבר עכשיו (נדחה: שינוי של ה-MDP של הייצור דורש אישור אקדמי; נרשם כהצעה ב-D-070, והניסוי E-2 לא הורץ לפי D-069). תיקון F-9 (גבול הקורס באימון המוקדם) כבר עכשיו (נדחה: דורש יצירה מחדש של ה-prior, D-073).

### 7. החיבור לקוד הקיים
הבדיקות קוראות לקוד הקיים בלי לשנות אותו: `SyntheticPatient`, ה-runners של Model A ו-Model B, `QLearningAgent`, `DynaQAgent` ושער הבטיחות. הבדיקה של F-9 מריצה את `scripts/pretrain_web_agent.py` בתצורה מוקטנת (monkeypatch). השוואת Python ו-JS קוראת את `docs/js/model/model_a.js` לקריאה בלבד.

### 8. זרימת הנתונים
פרופיל מטופל + רמת קושי → ה-kernel המדויק מחשב את ההתפלגות של [QUIT, LOW, MEDIUM, HIGH] לסט הבא → משווים לדגימות של `SyntheticPatient` → משווים התפלגויות של אותו (d, a) בהקשרים שונים (סט 2 מול סט 5, היסטוריה קלה מול קשה, מפגש 0 מול 19) → מרחק total variation שונה מאפס פירושו שהמצב אינו Markov.

### 9. איך להריץ ולהתנסות
`.venv/Scripts/python.exe -m experiments.mdp_validation --seed 2026 --sessions 4000 --bootstrap 1000` (כותב `results/alg001/mdp_validation.json` ומדפיס דוח, כ-6 שניות). הבדיקות: `.venv/Scripts/python.exe -m pytest tests/test_mdp_model_a.py tests/test_reference_mdp_learning.py`.

### 10. איך נבדק
102 בדיקות חדשות עברו ב-11.6 שניות. בדיקת רגרסיה ל-F-6 נכשלת על הקוד הישן (נבדק ב-mutation). פלטי ברירת המחדל הושוו ביט-לביט לפני השינוי ואחריו (כולל digest של Model B), ו-`scripts/export_web_model.py --check` מדווח שהקבצים מעודכנים. תוצאות החבילה המלאה, node ו-pyright נמצאות ב-IMPLEMENTATION.md.

### 11. מגבלות שנותרו
הבעיה אינה MDP אמיתי: אינדקס הסט, העייפות בתוך המפגש, היכולת היומית, סוג המטופל וגבול המפגש (D-052) מוסתרים, ולכן זהו קירוב של POMDP שתלוי בזמן ואינו סטציונרי (D-068). כאב אינו ממודל. F-9 נדחה. כל המספרים הם [SIM] על הסימולטור, לא נתוני מטופלים.

### 12. היכן נעצר הפיתוח
Cycle 1 של ALG-001 הסתיים אצל ה-developer, וה-reviewer החזיר CHANGES_REQUIRED (ניסוח וחוזק ראיות בלבד).

**Cycle 2 (2026-12-20/21) כלל שני חלקים:**
- **(א) תיקוני הסקירה R-1..R-6:**
  - בדיקת R3 הטאוטולוגית הוחלפה בבדיקה שיכולה להיכשל: שני סוכנים לומדים מאותם episodes;
  - נוספה בדיקת Q0 אופטימי, שמחייבת max ממוסך;
  - דייקנו מה בדיוק כל מספר TV מודד;
  - הוסרו מילות אישור מ-D-071 ו-D-072;
  - הטענה על fixed point נוסחה בזהירות.
- **(ב) ניסוי רשום-מראש של ייצוגי מצב:** `experiments/state_representation.py` ו-`tests/test_state_representation.py`, החלטה D-075 (Proposed).
  - **שבעה arms:**
    - B0 (Model B), המצב הנוכחי;
    - Bt, עם אינדקס הסט;
    - BF, עם מדד עייפות מזמן החזרה;
    - BH, עם רמת הביצוע הקודמת;
    - BO, עם סוג המטופל: אורקל, לא ניתן לפריסה, גבול עליון בלבד;
    - שני כללי גבול מפגש.
  - **שער השקילות:** לפני ההרצה וידאנו ביט-לביט שה-runner המראה זהה ל-runner של Model B ולאימון המוקדם.
  - **תקציב:** כלל התקציב נתן 26,400 מפגשי אימון ל-arm.
  - **היקף:** 5 replicates.
  - **זמן:** 1136.5 שניות, 56.5 שניות מעבר למגבלת 18 הדקות.

**תוצאות:**
- אינדקס הסט, מדד העייפות וההיסטוריה לא שיפרו את המדד הראשי שנרשם מראש (HR-1..HR-3 inconclusive).
- האורקל שיפר השלמה וזמן בטווח האתגר (HR-4 supported).
- מפגש מושלם כ-terminal גרוע מ-D-052 (HR-6 trade-off).
- B0-true לא נבדל מ-D-052.

### 13. במה תלויה המשימה הבאה
סקירת Cycle 2 של ALG-001; אחר כך שלב 2 (ALG-002, Q-Learning) רק אחרי הסקירה הסופית, לפי סדר השלבים ב-TASK.md.

**נספח להגנה: מפרט ה-MDP ופסק הדין על Markov (המפרט המלא ב-IMPLEMENTATION.md, חלק I).**

- **המצב:** ב-Model A רמת הקושי (זווית, אזור מטרה, חזרות). ב-Model B גם רמת הביצוע של הסט האחרון: LOW מתחת ל-0.6, MEDIUM עד 0.9, HIGH מעל (ספי [SIM]).
- **הפעולות:** 7 פעולות: KEEP, או שינוי של מימד אחד ברמה אחת. שער הבטיחות מוחק פעולות אסורות ותמיד משאיר KEEP.
- **המעבר:** רמת הקושי הבאה נקבעת באופן דטרמיניסטי מהפעולה. ב-Model B רמת הביצוע הבאה אקראית ותלויה במשתנים מוסתרים (עייפות, יכולת יומית, מספר הסט, סוג המטופל).
- **התגמול:** מחושב מהסט שאחרי הפעולה: דיוק או "אתגר אופטימלי", איכות, זמן, השלמה, בונוס סיום, עונש פרישה ועלות שינוי.
- **הניסוי של Cycle 2 בקצרה:** "חסר מידע לתכונת Markov" אינו אומר "המידע יעזור לסוכן הטבלאי". הוספנו אינדקס סט, מדד עייפות והיסטוריה. אף אחד מהם לא שיפר את המדד הראשי, והטבלאות הגדולות לא הספיקו להתייצב ב-26,400 מפגשים. רק ידיעת סוג המטופל עזרה, וזה אורקל שאין למערכת אמיתית: הוא מודד רק כמה המידע הזה שווה. כל התוצאות [SIM] על הסימולטור, תיאוריות בלבד, ולא מאמצים שום ייצוג (DR-8).
- **פסק הדין:** החלק של רמת הקושי הוא Markov. כמודל של המטופל, אף אחד משני המודלים אינו Markov: אותו מצב ואותה פעולה נותנים התפלגות אחרת בסט 2 ובסט 5 (מרחק 0.614 בחישוב מדויק). לכן הניסוח הוא קירוב של POMDP. ב-MDP ייחוס שבו הנחות האלגוריתם מתקיימות, הסוכן מוצא את האופטימום; כשיש aliasing בזמן (R3), מדיניות שתלויה רק במצב יכולה להיות פחות טובה מהאופטימום.

## ALG-002: אימות אלגוריתמי, שלב 2 — נכונות ותקפות של Q-Learning

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/ALG-002/TASK.md), [PLAN](../workflow/tasks/ALG-002/PLAN.md), [IMPLEMENTATION](../workflow/tasks/ALG-002/IMPLEMENTATION.md), הסבר בעברית: [Q_LEARNING_VALIDATION](Q_LEARNING_VALIDATION.md) |
| החלטות | D-077..D-081 (כולן Proposed) |
| תאריכים | 2026-12-21 (ריצות הניסויים לפי `timing.csv` ולוגים תחת `results/alg002/`) |
| verdict | Cycle 1 ממתין לסקירה |

### 1. מה היה קיים לפני
סוכן Q-Learning טבלאי (`backend/rl/q_learning.py`) ופורט JS שלו (`docs/js/rl.js`), בדיקות יד H1-H7, ו-MDP ייחוס R1-R4 משלב 1 (`tests/test_reference_mdp_learning.py`). לא הייתה השוואה לאורקל עצמאי, לא היו סביבות ייחוס עם כללי קבלה רשומים מראש, ולא נמדד אם Q-Learning טהור לומד מדיניות שימושית בסימולטור.

### 2. הבעיה שנפתרה
לענות על ארבע שאלות: האם הסוכן לומד נכון, האם עדכוני Bellman נכונים, האם הוא מוצא את המדיניות האופטימלית הידועה, והאם ההיפר-פרמטרים מוצדקים; ובנוסף, האם Q-Learning טהור שימושי בסימולטור לפי מדדים שאינם התגמול שלו, ולסווג את R-12 (ה-prior לא עולה מעל 90°).

### 3. איך תוכנן הפתרון
בדיקות מהירות (חישובי יד, אורקל עצמאי, סטטיסטיקה של ε ושוויונות, שמירה וטעינה, שחזוריות, יציבות נומרית), ושני ניסויים אופציונליים רשומים מראש: סביבות ייחוס E1-E3 עם Q\* מ-value iteration, ומדידת שימושיות על הסימולטור עם baselines, CI ב-bootstrap וכללי הכרעה שנקבעו לפני הריצה.

### 4. קבצים ורכיבים שנוצרו או שונו
חדשים: `experiments/q_learning_validation.py`, `experiments/q_learning_usefulness.py`, ששת קבצי `tests/test_alg002_*.py`, `tests/js/alg002_rl_checks.mjs`, `learning/Q_LEARNING_VALIDATION.md`. עודכנו: `docs/DECISIONS.md` (D-077..D-081), `docs/MDP_DESIGN.md` (§13), `docs/RESEARCH_NOTES.md` (§12), `learning/CODE_MAP.md`, `tests/test_learning_docs.py` (סדר היומן), היומן ו-`learning/CURRENT_STATE.md`. קוד ה-backend לא שונה.

### 5. למה נבחר המימוש
אורקל שלא משתף קוד עם הסוכן מפריד בין טעות במימוש לבין דינמיקת למידה. סביבות עם Q\* ידוע הן הדרך היחידה לבדוק "מוצא את האופטימום". הרישום מראש (D-077) מונע כוונון בדיעבד.

### 6. חלופות שנשקלו
להשוות רק לערכי יד (לא תופס טעויות בסדרות ארוכות); לבדוק התכנסות על הסימולטור עצמו (אין שם Q\* כי הוא POMDP); לשנות את α או את ε בעקבות הסריקה (נאסר: הסריקה תיאורית בלבד).

### 7. החיבור לקוד הקיים
הניסויים משתמשים ב-`QLearningAgent`, ב-runners של Model A ו-Model B ובהגדרות של `scripts/pretrain_web_agent.py` (נטען עם importlib, לקריאה בלבד). ה-prior נקרא לקריאה בלבד.

### 8. זרימת הנתונים
`config.json` נכתב לפני האימון → אימון (Q-Learning טהור, planning 0) → snapshots בתקציבים → הערכה קפואה על מטופלים חדשים עם ובלי מגנים → מונים לכל פרופיל → מדדים, CI והכרעות → `results/alg002/...`.

### 9. איך להריץ ולהתנסות
`python -m experiments.q_learning_validation --seed 2026`; `python -m experiments.q_learning_usefulness curve`, ואחריו `r12` ו-`sweep`. לבדיקה מהירה: `--quick`.

### 10. איך נבדק
ששת קבצי `tests/test_alg002_*.py` (51 פונקציות בדיקה); הבדיקות של ה-JS מדולגות אם אין node. כל חמשת כללי הקבלה RA-1..RA-5 עברו; SC-1..SC-3 עברו. התוצאות המלאות ב-IMPLEMENTATION.md.

### 11. מגבלות שנותרו
α קבוע ו-ε שאינו GLIE (מגבלות מודל, לא באגים); 5 seeds (בסריקה 3) נותנים CI גסים; אין טענת התכנסות תיאורטית לסימולטור; Q-Learning טהור בשער עם המגנים לא הראה שימושיות לפי הכלל הרשום ("not shown"); C-8, C-10, C-11 מתועדים כהצעות (D-080, D-081). חריגה מהתקציב: ניסוי ה-reference נמשך 16 849.5 שניות (כ-4.7 שעות) במקום 4.1 דקות לפי ה-pilot. ארבע ריצות נתקעו, כנראה בגלל השהיה של המחשב (הסקה, לא הוכחה). כלל ה-reduction פועל רק לפני ההרצה, ולכן לא יכול היה לזהות את זה. התוצאות דטרמיניסטיות ולא הושפעו.

### 12. היכן נעצר הפיתוח
Cycle 1 של ה-developer הושלם; ממתין לסקירה. ה-Orchestrator מעביר את טיוטת Part 2 ל-`ALGORITHM_AUDIT.md`.

### 13. במה תלויה המשימה הבאה
סקירת ALG-002; אחר כך ALG-003 (Dyna-Q) ו-ALG-003E (שורש הבעיה של R-12 וההערכה של ה-prior). R-12 סווג כשאלה של התגמול (שלב 4) לפי הכלל הרשום מראש, אבל על סמך ראיות חלשות: 3 מסלולים, תגמול שנראה אדיש לזווית מעל 90°, וקירוב שבודק רק KEEP. לא הוכח ש-Q-Learning לא משחק תפקיד (תיקון R-4, Cycle 2).

## ALG-003E: שורשי הבעיה בתוצאות ההערכה וביקורת פרופילי הסימולטור

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/ALG-003E/TASK.md), [PLAN](../workflow/tasks/ALG-003E/PLAN.md), [IMPLEMENTATION](../workflow/tasks/ALG-003E/IMPLEMENTATION.md), `docs/EVALUATION_ROOT_CAUSES.md`, `docs/PROFILE_AUDIT.md` |
| החלטות | D-090..D-092 (כולן Proposed) |
| תאריכים | 2026-12-22 עד 2026-12-23 (ההרצה הראשית לפי `timing.csv` ו-`preregistration.json`) |
| verdict | Cycle 1 ממתין לסקירה |

### 1. מה היה קיים לפני
`docs/WEB_AGENT_EVALUATION.md` דיווח על כ-68% "appropriate" ל-prior של Dyna-Q, כ-1% ל-advanced, השלמה של כ-100% ו-86% לכלל (rule). לא היה הסבר מוכח לאף אחד מהמספרים, ולא היה תיעוד שמסביר מאיפה הגיעו ערכי ששת הפרופילים.

### 2. הבעיה שנפתרה
לפרק כל מספר לסיבות: ייצוג המצב, עדכוני Q-Learning, התכנון של Dyna-Q, ה-reward, הנחות הסימולטור, המגנים, הגדרת המדד, ממוצע ה-ensemble, ואימון מול ריצה. בנוסף לבדוק אם כל פרופיל מתנהג כפי שהוא נקרא.

### 3. איך תוכנן הפתרון
שער שחזור (E0) לפני כל תוצאה אחרת. אחריו ניסויים E1-E8 עם השערות, seeds וכלל עצירה שנרשמו מראש. בניסויים יש הוכחות מתמטיות (M1-M5), kernel מדויק לתגמול לצעד אחד, מטופלים counterfactual (לא פרופילים אמיתיים), אימון משוחזר עם שקילות ביט-לביט, וציטוט של ALG-001 ושל ALG-002 בלי להריץ אותם מחדש.

### 4. קבצים ורכיבים שנוצרו או שונו
חדשים: `experiments/root_causes.py`, `experiments/profile_audit.py`, `tests/test_alg003e_root_causes.py`, `tests/test_alg003e_profile_audit.py`, `docs/EVALUATION_ROOT_CAUSES.md`, `docs/PROFILE_AUDIT.md`. עודכנו: `tests/test_cli_console_encoding.py` (שני ה-CLI), `docs/WEB_AGENT_EVALUATION.md` (סעיף בסוף), `docs/RESEARCH_NOTES.md` (שורת הפניה), `docs/DECISIONS.md`, `learning/CODE_MAP.md`, היומן ו-`learning/CURRENT_STATE.md`. קוד ה-backend, ה-JS וה-prior לא שונו.

### 5. למה נבחר המימוש
שער השחזור מוכיח שהמספרים שפורסמו וה-prior נובעים מהקוד, ורק אז אפשר לייחס הבדלים לסיבות. שקילות ביט-לביט של לולאת האימון מבטיחה שכל זרוע אימון שונה מהמקור רק בגורם שנבדק. הוכחות עדיפות על מדידה כשהתוצאה היא זהות (למשל שהכלל מגיע לתקרה שלו).

### 6. חלופות שנשקלו
לשנות את `scripts/evaluate_web_agent.py` (נדחה: זה היה משנה מספרים שפורסמו). להריץ מחדש את ייצוגי המצב של ALG-001 (נדחה: כפילות). להגדיר ספים חדשים למדד (S4; לא הורץ, כי הערכים צריכים לבוא מאדם, DR-3).

### 7. החיבור לקוד הקיים
הסקריפטים `pretrain_web_agent.py` ו-`evaluate_web_agent.py` נטענים עם importlib לקריאה בלבד. ה-kernel של `experiments/mdp_validation.py` משמש לחישובים המדויקים. ה-runners של `backend/training` משמשים כפי שהם. ה-prior נקרא לקריאה בלבד, וה-SHA-256 שלו נרשם לפני ההרצה ואחריה.

### 8. זרימת הנתונים
`preregistration.json` → pilot → כלל עצירה → E1 (מדיניות קבועה) ו-E0a → אימון E5 ו-E0b → E2/E4/E6 → E3 → ניתוח → `summary.csv`, `differences.csv`, `hypotheses.csv`, `attribution.csv`, `e0.json`, `timing.csv`, הכול ב-`results/alg003e/`.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m experiments.root_causes` (כ-30 דקות חישוב), `.venv\Scripts\python.exe -m experiments.profile_audit` (כ-2 דקות). לבדיקה מהירה: `--quick --out-dir <תיקייה>`.

### 10. איך נבדק
29 פונקציות בדיקה בשני קבצים. הן בודקות שקילות של המדד מול `_evaluate`, שקילות ביט-לביט של האימון, M1, M2, M3 ו-M5, וריאנטי הרגישות, ה-kernel מול הסימולטור האמיתי, הטבלה מול `get_profile`, וריצת `--quick` דטרמיניסטית. E0 עבר: 84 מתוך 84 תאים תואמים לשתי ספרות, ו-max |ΔQ| = 4.996e-7.

### 11. מגבלות שנותרו
כלל העצירה הפעיל את ארבעת הצמצומים: G-train רץ עם 3 seeds, E6 עם ensemble אחד, HB-1 משווה 30,000 מול 15,000, ו-E4 רץ בהחלפות בודדות. זמן הקיר היה 75,735 שניות כי המחשב הושהה כ-20.5 שעות. ה-watchdog סימן שתי ריצות, אבל התוצאות דטרמיניסטיות ולא הושפעו. הבדיקות החדשות לוקחות כ-50 שניות, יותר מהיעד של כ-30. HR-b, HS-2 ו-HG-1 נכשלו כפי שנרשמו מראש. עריכה אחת של `root_causes.py` בוצעה דרך Bash, בניגוד לכלל, והיא דווחה.

### 12. היכן נעצר הפיתוח
Cycle 1 של ה-developer הושלם וממתין לסקירה. טיוטת Part 3 של `ALGORITHM_AUDIT.md` נמצאת ב-IMPLEMENTATION.md, וה-Orchestrator מעביר אותה. הסוויטה המלאה לא הורצה, לפי הוראת ה-Orchestrator.

### 13. במה תלויה המשימה הבאה
סקירת ALG-003E. השאלה איך להגדיר את מדד IV הולכת ליועץ (DR-1). ממצאי הפרופילים הם קלט לשלב 5 (DR-5). ה-reward הוא שלב 4. אף ממצא לא משנה ברירת מחדל.

## ALG-003: אימות אלגוריתמי, שלב 3 — Dyna-Q, שמירה ובידוד

| שדה | ערך |
|-----|-----|
| קישורים | [TASK](../workflow/tasks/ALG-003/TASK.md), [PLAN](../workflow/tasks/ALG-003/PLAN.md), [IMPLEMENTATION](../workflow/tasks/ALG-003/IMPLEMENTATION.md) (כולל טיוטת Part 3 של ALGORITHM_AUDIT) |
| החלטות | D-082..D-087 והערה על D-080 (כולן Proposed) |
| תאריכים | 2026-12-23 (pilot והרצה 1, שקרסה) ו-2026-12-24 (הרצה 2, לפי `config.json` ב-`results/alg003/`) |
| verdict | Cycle 1 ממתין לסקירה |

### 1. מה היה קיים לפני
סוכן Dyna-Q בפייתון (`backend/rl/dyna_q.py`) ופורט JS שלו (`docs/js/rl.js`) שרץ באפליקציה עם n = 100 ומודל LAST_OBSERVATION. ה-prior נשמר בלי מודל. Part 1 של ALGORITHM_AUDIT זיהה את R-6 (התכנון דורס את ה-prior) ואת F-8 (אימון בלי מגנים מול ריצה עם מגנים). Part 2 (ALG-002) אימת את Q-Learning. לא נבדק אם התכנון באמת עוזר, איזה n עדיף, ומה קורה כשסוכן שמור ב-Firebase פגום.

### 2. הבעיה שנפתרה
לענות על חמש השאלות של שלב 3: האם המימוש של Dyna-Q נכון; האם התכנון משפר את הלמידה; איזה תקציב תכנון עדיף בכל מצב; האם ההטיה של המודל פוגעת במדיניות; והאם Dyna-Q עדיף על Q-Learning בהשוואה הוגנת. בנוסף, לבדוק שמירה וטעינה ובידוד בין מטופלים ובין ידיים, בלי Firebase אמיתי.

### 3. איך תוכנן הפתרון
שלושה חלקים. (1) בדיקות של 16 מועמדים לפגם (C-1..C-16), כל אחד עם בדיקה שמכריעה אותו. למשל הזהות (1−α)^(1+K), כש-K נשלף מחדש מאותו מחולל אקראי. (2) בדיקות שמירה P-1..P-13 על זיוף של Firebase בזיכרון, ובדיקות PY-1..PY-3 בפייתון. (3) ניסוי שנרשם מראש: E1 (MDP ייחוס עם Q\* ידוע), E2 (אימון מוקדם על ששת הפרופילים), E3 (מטופל שמשתנה), E4 (למידה אונליין מה-prior, כמו באפליקציה), E5 (תצפית חריגה אחת), E6 (שגיאת המודל מול ה-kernel המדויק), E7 (בטיחות) ו-E8 (עלות). התקציבים הם n ∈ {0, 1, 5, 10, 20, 50, 100}, ונבדק גם מודל אמפירי (התפלגות ספירות) כחלופה ניסיונית בלבד.

### 4. קבצים ורכיבים שנוצרו או שונו
חדשים: `experiments/empirical_dyna.py`, `experiments/dyna_validation.py`, ארבעה קבצי בדיקה בפייתון (`tests/test_dyna_q_validation.py`, `tests/test_empirical_dyna.py`, `tests/test_dyna_validation_experiment.py`, `tests/test_alg003_web.py`), ובדיקות node ב-`docs/tests/` (`persistence.test.mjs`, `dyna_validation.test.mjs`, `py3_model_import.mjs`, והתיקייה `fakes/`). עודכנו: `docs/js/learner.js` (תיקון C-9), `docs/sw.js` (גרסת המטמון v4), `docs/DECISIONS.md`, `docs/RESEARCH_NOTES.md` (§10.6), `docs/WEB_AGENT_EVALUATION.md`, `tests/test_cli_console_encoding.py`, `tests/test_learning_docs.py` (סדר היומן), `learning/CODE_MAP.md`, היומן ו-`learning/CURRENT_STATE.md`. קוד ה-backend, ה-prior וקובצי ה-golden לא שונו.

### 5. למה נבחר המימוש
זהות מדויקת עם K שנשלף מחדש מוכיחה את כלל העדכון בלי סטטיסטיקה. השוואה ביט-לביט של n = 0 מול Q-Learning מוכיחה שהתכנון הוא ההבדל היחיד. זיוף של Firebase עם resolver שנכשל בסגירה מריץ את `data.js` האמיתי, ומבטיח שאין גישה לרשת. הרישום מראש (D-082) מונע בחירה בדיעבד של n או של מדד.

### 6. חלופות שנשקלו
Firebase Emulator (לא זמין במחשב, ולכן זיוף בזיכרון; D-085). שינוי של `scripts/evaluate_web_agent.py` (נדחה: היה משנה מספרים שפורסמו). תיקון של כל קלט מוזר בסוכן שמור (נדחה: DR-3 מתיר לתקן רק את C-9 ואת C-12; אורך Q שגוי רק מתועד). שינוי של n באפליקציה בעקבות התוצאות (אסור במשימה הזו; D-086).

### 7. החיבור לקוד הקיים
הניסוי משתמש ב-`DynaQAgent` וב-`QLearningAgent` כפי שהם, ובעזרים של `experiments/q_learning_usefulness.py` ושל `experiments/mdp_validation.py`. ה-prior נקרא לקריאה בלבד. בדיקות ה-JS מייבאות את המודולים האמיתיים של `docs/js` (`rl.js`, `learner.js`, `data.js`, `session.js`) ומחקות את `main.js` שורה בשורה, ובדיקת mirror מוודאת שהשורות האלה עדיין קיימות.

### 8. זרימת הנתונים
pilot → `pilot.json` → כלל הצמצום → `config.json` (נכתב לפני האימון) → E1..E6 בשני תהליכים → `raw.pkl` → ניתוח (bootstrap, השוואות מזווגות, `overall_verdict`, Spearman) → `e1.csv`..`e6.csv`, `best_budget.csv`, `hypotheses.json`, `summary.md` וגרפי SVG, הכול ב-`results/alg003/`.

### 9. איך להריץ ולהתנסות
`.venv\Scripts\python.exe -m experiments.dyna_validation --pilot --seed 2026 --out-dir results/alg003`, ואחריו אותה פקודה בלי `--pilot` (כ-35 עד 45 דקות). לבדיקה מהירה: `--smoke --out-dir <תיקייה>`. בדיקות ה-JS: `node docs/tests/persistence.test.mjs` ו-`node docs/tests/dyna_validation.test.mjs`.

### 10. איך נבדק
36 פונקציות בדיקה בארבעה קבצי פייתון, 14 בדיקות שמירה ו-7 בדיקות Dyna-Q ב-node. P-8 נכשלה על הקוד הישן ועוברת אחרי התיקון. התוצאות: H1 ו-H2 נתמכו; H3, H4, H5 ו-H7 לא הוכרעו; H6 ו-H8 אוששו; **H0 ("n = 100 מוצדק") נדחה** לפי הכלל שנרשם מראש. באפליקציה (E4) Q-Learning טוב יותר או שווה לכל n בשני המדדים הראשיים. בכל הריצות עם מגנים נמדדו 0 הפרות בטיחות.

### 11. מגבלות שנותרו
כל הערכים הם `[SIM]`. E2 הוא אימון מקוצר (עד 10,000 צעדים). ב-E1 יש 5 seeds אחרי צמצום. זמן ההרצה היה 42.3 דקות, מעל עצירת החובה של 35 דקות, כי המחשב נכנס ל-Modern Standby ורץ על סוללה. ההרצה הראשונה קרסה ב-E5, כי במודל האמפירי אותה תוצאה הופיעה עם שתי מסכות (F-8). המסכה נוספה למפתח, וההרצה חזרה מההתחלה. בטבלת התקציב הטוב ביותר יש שתי שורות מטעות (N-2), והן מתוקנות בקריאה בדוח. פעמיים נעשה שימוש ב-`sed -i` על קבצי פרויקט, בניגוד לכלל, וזה דווח.

### 12. היכן נעצר הפיתוח
Cycle 1 של ה-developer הושלם, והסקירה החזירה CHANGES_REQUIRED. ב-Cycle 2 תוקנו הדברים הבאים: כללי ההכרעה השוו את תוצאת `overall_verdict` לתוויות שגויות (R-1), כך שענפים של H0, H3 ו-H4 לא יכלו להתקיים; נוספה בדיקת רגרסיה; נוספה פקודת `--reanalyse` שבונה מחדש את כל הפלטים מ-`raw.pkl` בלי אימון; טבלת התקציב מסמנת עכשיו תיקו נומרי ומספר הלא-מסתגלים (R-2); והוסרה אזהרת ה-empty slice (R-3). בניתוח מחדש של אותם נתונים אף הכרעה לא השתנתה, ו-H0 עדיין נדחה דרך (c). הטיוטה של Part 3 נמצאת ב-IMPLEMENTATION.md (Cycle 1, עם התיקונים של Cycle 2), וה-Orchestrator מעביר אותה ל-ALGORITHM_AUDIT.md.

### 13. במה תלויה המשימה הבאה
סקירת ALG-003. ההחלטה אם לשנות את n, את סוג המודל או את ה-prior היא החלטה נפרדת של הבעלים (D-084, D-086), ועדיף לקבל אותה אחרי שלב 4 (reward) ושלב 5 (סימולטור). C-10 (אורך Q שגוי) ו-C-12 (uid בזמן השמירה) ממתינים להחלטה.

---

## 4. אי-התאמות שנמצאו בין המקורות

המקורות לא תמיד מסכימים. הרשימה הבאה מדווחת על אי-ההתאמות ואינה בוחרת בשקט צד. כלל הכרעה: Git גובר על הרשומות.

| # | אי-התאמה | מקורות | טיפול |
|---|----------|--------|-------|
| 1 | עמודת הסטטוס ב-`docs/ROADMAP.md` מיושנת: RES-002 "In progress", DEV-002 עד DEV-004 "awaiting review", EDU-001 "Not started", DEV-007 "in review", DEV-008 "awaiting review", כשכולם DONE | `docs/ROADMAP.md` מול `workflow/TASKS.md` ו-`workflow/STATUS.md` | תוקן בקריאה 3 של DOC-001 (RD-4, אפשרות a: תיקון עובדתי של עמודת הסטטוס בלבד) |
| 2 | `README.md` "Current status" אמר "Infrastructure only" ורשימת המבנה לא כללה `safety/`, `reward/`, `training/` | `README.md` מול קוד נוכחי | תוקן בקריאה 3 של DOC-001: הסטטוס עודכן ונוספו `safety/`, `reward/`, `training/` ו-`learning/` לרשימת המבנה |
| 3 | `workflow/TASKS.md` תיעד את DEV-001B כ"DONE (not committed)" בעוד Git מראה שהיא ב-`6d2587b` וב-`7af6788` | `git log --all`, `git show --stat` | תוקן על ידי ה-Orchestrator (RD-7); `workflow/TASKS.md` אומר כעת "committed: 6d2587b, cherry-picked as 7af6788" |
| 4 | הכותרת של `workflow/tasks/DEV-008/TASK.md` אמרה `Status: IMPLEMENTING` בעוד `workflow/STATUS.md` אומר DONE | שני הקבצים | תוקן על ידי ה-Orchestrator (RD-7); הכותרת היא כעת DONE |
| 5 | `learning/MORNING_REPORT.md` מתאר רק את אבן הדרך הראשונה; הוא בבעלות ה-Orchestrator | הקובץ מול מצב אבן דרך 2 | לא נערך (אין בעלות); היומן הזה משלים את אבן הדרך השנייה |
| 6 | `.codex/` ו-`AGENTS.md` אינם במעקב ואינם חלק מהתהליך (נוצרו מחוץ ל-workflow) | `workflow/STATUS.md`, `git status` | החלטת הבעלים: נשארים לא במעקב עד החלטה |
| 7 | `6d2587b` ו-`7af6788` נושאים אותו נושא ואותם 39 קבצים; ההבדל היחיד הוא README.md (כותרת רשמית שנשמרה מעל התיעוד הטכני אחרי קונפליקט add/add) | `git diff --stat 6d2587b 7af6788` (ללא pptx ו-docx), MORNING_REPORT §3 | מתועד בציר הזמן; אין צורך בפעולה |

הערה: המקורות לא מראים שעות, ולכן סדר רשומות באותו יום (למשל RES-002 עד EDU-001 ב-2026-12-04) נשען על `workflow/TASKS.md` ו-D-021 ולא על שעון.
