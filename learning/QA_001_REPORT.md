# דוח QA-001: בדיקת טיפוסים סטטית, תיקוני באגים ו-QA

> **אב-טיפוס מחקרי, לא מכשיר רפואי.** QA-001 היא משימת תחזוקה: היא לא שינתה אף נוסחה, אף אלגוריתם ואף תוצאה ניסויית. כל התוצאות בפרויקט נשארות **סינתטיות** ולא קליניות.

נכתב על ידי ה-Orchestrator ב-2026-12-06, בסוף המשימה. **שום דבר לא נכנס ל-commit ולא נדחף.** רשומות המשימה: [TASK](../workflow/tasks/QA-001/TASK.md), [PLAN](../workflow/tasks/QA-001/PLAN.md), [IMPLEMENTATION](../workflow/tasks/QA-001/IMPLEMENTATION.md), [REVIEW](../workflow/tasks/QA-001/REVIEW.md). מצב לחידוש עבודה: [CURRENT_STATE](CURRENT_STATE.md).

## 1. מה נבדק ובאיזה כלי

- **Pylance** (הרחבת VS Code `ms-python.vscode-pylance-2026.4.1`, מצב basic, workspace) הציג 104 שגיאות ב-21 קבצים. ה-Orchestrator קרא אותן דרך ממשק ה-diagnostics של VS Code.
- **Pyright CLI 1.1.414** הותקן באישור הבעלים ל-`.venv` בלבד, ככלי פיתוח. הוא **לא** נוסף ל-`requirements.txt`.
  - קובץ ההגדרות `pyrightconfig.json` חדש, במצב `basic`. הוא כולל את `backend`, `experiments`, `tests`, `scripts` ו-`.claude/hooks`, ומחריג רק cache, `.venv`, `results` ו-`references`.
  - הפקודה: `.venv\Scripts\python.exe -m pyright`. `pyright.exe` חסום במחשב הזה על ידי Windows Application Control, ולא נעשה ניסיון לעקוף את המדיניות.
- **Pyright מול Pylance:** בנקודת הבסיס שתי הרשימות זהות (אותו קובץ, אותה שורה ואותו כלל בכל 104 השגיאות). Pyright בודק גם את `.claude/hooks/enforce_file_ownership.py`, ומצא בו 0 שגיאות.
  - ההודעה על `sys.stderr.reconfigure` שהבעלים ראה בעבר **לא שוחזרה** במצב basic.
  - **לא נטען ש-Pylance עצמו אומת בסוף המשימה.** האימות הסופי נעשה ב-Pyright CLI.

## 2. מספרים: לפני ואחרי

| מדד | לפני | אחרי |
|-----|------|------|
| שגיאות Pyright (basic, אותו config) | 104 ב-21 קבצים | **0** (0 warnings, 71 קבצים) |
| בדיקות pytest | 1751 עברו ב-672be78 | **1760 עברו**, 0 נכשלו: 1751 + 3 בדיקות רגרסיה (T-1..T-3) + 6 בדיקות מסמכים קיימות שרצות אוטומטית גם על הקובץ החדש הזה |
| suppressions חדשים | - | 2 צרים ומנומקים (S-1, S-2), שניהם בבדיקות שליליות |
| `# type: ignore` שהוסרו | - | 9 (מיותרים אחרי תיקון שורש הבעיה) |
| שינוי בפלטי הניסויים | - | אין: מתוך 29 קבצים, 28 זהים byte-by-byte. הקובץ היחיד ששונה הוא `quick/timing.csv` (זמני ריצה), והוא מוחרג מראש |

## 3. סיווג לפי שורש הבעיה

104 השגיאות נובעות מ-20 שורשים (G1..G17 עם תת-קבוצות). רוב השגיאות הן כמה הכרזות לא מדויקות, לא 104 פגמים נפרדים. הפירוט המלא נמצא ב-PLAN, סעיף 4.1.

| סיווג (סעיף 6 בבריף) | קבוצות | מספר שגיאות |
|----------------------|--------|-------------|
| באג אמיתי בזמן ריצה | G8 | 1 |
| type annotation חסר או שגוי | G2, G3, G6, G9, G15a, G17 (חלקי) | 15 |
| חסר narrowing | G1, G4, G5, G11a/b/c, G14a, G17 (חלקי) | 27 |
| ממשק או protocol שגוי | G7, G15b | 3 |
| test double או fixture עם טיפוסים שגויים | G10, G13a, G14b, G15c, G16 | 45 |
| קלט לא תקין במכוון בבדיקה שלילית | G14c | 1 |
| מגבלה של הכלי (stub לא מדויק) | G12, G13b | 12 |

הקבוצה הגדולה ביותר היא G13a (32 שגיאות). ה-test double `Obs` ב-`tests/review/test_dev005_independent.py` הוגדר עם `object` בכל השדות, ולכן לא תאם את ה-protocol `ObservedSetPerformance`.

## 4. באג אמיתי אחד ותיקונים של טיפוסים בלבד

**הבאג (G8, חומרה נמוכה):** הקובץ `scripts/extract_docx_text.py` קרא ל-`__doc__.splitlines()`. כשמריצים Python עם `-OO`, ה-docstrings נמחקים, `__doc__` הוא `None`, והסקריפט קורס ב-`AttributeError`. הפקודה המתועדת לא משתמשת ב-`-OO`, ולכן הבאג היה רדום.
- התיקון: `summary = __doc__.splitlines()[0] if __doc__ else None`.
- בדיקת הרגרסיה T-1 ב-`tests/test_qa001_regressions.py` **נכשלה** על עותק של `672be78` ועוברת אחרי התיקון.

**לא נמצא באג באף אלגוריתם מוגן:** Model A, reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds, evaluation ו-statistics.

**שינויים בהתנהגות במסלולים שלא אמורים לקרות:** בשלושה מקומות נוספה בדיקת `None` שזורקת `TypeError`. זה אותו סוג חריגה שהקוד היה זורק קודם, כשהיה נכשל על `None`.
- הבדיקות: `MethodSpec` חסר `planning_steps` ב-`build_agent`, `policy_change` שהוא `None`, ו-`target_accuracy`/`movement_quality` חסרים ב-`session_metrics`.
- `None` **לא** מסונן בשקט.
- T-2 ו-T-3 מקבעות את ההתנהגות הזו, ועוברות גם לפני התיקון וגם אחריו.

**דוגמאות לפני ואחרי:**

```python
# G15a, backend/training/runner.py: לפני
observation: object
# אחרי: שורה אחת מתקנת 4 שגיאות בבדיקות ומייתרת 8 הערות "# type: ignore" (3 ב-runner.py ו-5 ב-analysis.py)
observation: ObservedSetPerformance
```

```python
# G3, experiments/demo_simulation.py: לפני. dict(...) מוסק כ-dict[str, int], ו-False הופך int
dict(next_set_number=2, patient_stopped_early=False, safety_stop=False)
# אחרי: TypedDict עם dict literal. הערכים זהים
{"next_set_number": 2, "patient_stopped_early": False, "safety_stop": False}
```

```python
# G10, tests/review/test_dev003_independent.py: test double שמחזיר ערכים שגויים בכוונה,
# כדי לבדוק ש-safety gate נכשל בצורה סגורה (fail closed). הטיפוס תוקן, וה-suppression היחיד
# נמצא בשורת ה-return המכוונת (S-1), עם נימוק מעליו.
return self._result  # pyright: ignore[reportReturnType]
```

**חריגות מוצדקות (2 בסך הכול):**
- **S-1:** `_Fixed.permitted_actions` ב-`test_dev003_independent.py`. הפרת protocol מכוונת, כדי לבדוק fail-closed.
- **S-2:** הלולאה השלילית של `profile_at_session` ב-`test_dev008_independent.py`. מעבירה `True` ו-`1.0` בכוונה, ומצפה ל-`TypeError` או `ValueError`.

לא נוספו `Any`, `cast`, directive ברמת קובץ או `# type: ignore` חדש.

**סטיות מהתוכנית שה-Orchestrator אישר (אין שינוי התנהגות):**
- **D-3:** `operator.gt` לא פתר את השגיאה עם ה-typeshed הנוכחי. במקומו `_as_tuple` הפך ל-generic, וההשוואה `later > earlier` וסדר החריגות נשארו זהים.
- **G12:** ב-stubs של numpy 2.4.6, `np.random.get_state(legacy=True)` מוגדר כ-`dict | tuple`. לכן נוסף `assert isinstance(state, tuple)`. בזמן ריצה `legacy=True` הוא ברירת המחדל.
- **knock-on של D-4:** 6 שגיאות חדשות ב-`tests/review/test_edu002_doc001_independent.py` תוקנו ב-narrowing.

## 5. קבצים שהשתנו

- **קוד ייצור:**
  - `backend/core/difficulty.py`, `backend/training/runner.py`, `backend/training/evaluation.py`.
  - `experiments/analysis.py`, `demo_simulation.py`, `run_experiments.py`, `svg_plot.py`, `train_agent.py`.
  - `scripts/extract_docx_text.py`.
- **בדיקות של ה-developer:** `tests/test_evaluation_protocol.py`, `test_learning_docs.py`, `test_learning_examples.py`, `test_package_boundaries.py`, `test_reward.py`, `test_rule_baseline.py`, `test_simulated_patient.py`, `test_training_runner.py`. קובץ חדש: `tests/test_qa001_regressions.py`.
- **בדיקות של ה-reviewer:** `tests/review/test_dev003_independent.py`, `test_dev004_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py`, `test_edu002_doc001_independent.py`.
- **הגדרות ותיעוד:** `pyrightconfig.json` (חדש), `workflow/STATUS.md`, `workflow/TASKS.md`, `workflow/tasks/QA-001/`, הקובץ הזה, `learning/DEVELOPMENT_JOURNAL.md` (רשומת QA-001), `learning/CURRENT_STATE.md`, `learning/START_HERE.md`, `docs/DECISIONS.md` (D-045).

## 6. אימות

- **בדיקות:** 1760 עברו ו-0 נכשלו (ה-developer, קריאה D2). הבדיקה שתלויה במצב ה-working tree, ומחייבת ש-CURRENT_STATE יזכיר כל קובץ שהשתנה, עוברת עכשיו. ההרצה הסופית של ה-Orchestrator, אחרי כל התיקונים: `1760 passed`, 0 נכשלו, 0 דולגו. Pyright הסופי: 0 errors, 0 warnings.
- **compileall:** exit 0 (ה-developer, קריאה D1).
- **שקילות ניסויים:**
  - הפקודות: `demo_simulation`, `reward_curves`, `train_agent` עם q-learning ועם dyna-q (n=20, intermediate, 300 פרקים), ו-`run_experiments --quick`. כולן עם seed 2026.
  - התוצאה: 29 קבצים בשתי ההרצות, ו-28 מהם עם SHA-256 זהה לבסיס. הקובץ היחיד ששונה הוא `quick/timing.csv` (זמני ריצה), שמוחרג מראש. ה-developer וה-reviewer הבלתי תלוי מדדו כל אחד בנפרד.
- **שלמות הבדיקות:** אף בדיקה לא נמחקה, לא דולגה ולא הוחלשה, ואף ערך צפוי לא שונה. ה-reviewer הבלתי תלוי וידא זאת מול רשימת ה-test ids של 672be78: 1751 לפני, 1760 אחרי, ואף id לא חסר או שונה שמו.
- **זרם ה-RNG:** ב-`test_dev005_independent.py` הגרסה הישנה והחדשה של `random_config`/`random_valid` נתנו תוצאות זהות ב-200 seeds × 25 הגרלות.

## 7. הערות `# type: ignore` קיימות (מגבלה ידועה)

Pyright מתייחס ל-`# type: ignore[...]` כהתעלמות מכל השורה. הרצת audit עם `enableTypeIgnoreComments: false`, על עותק scratch, מצאה **117 diagnostics מוסתרים**, ב-89 שורות שונות, מאחורי 108 שורות עם הערות `# type: ignore`.
- **26 בקוד ייצור:**
  - 10 הם ערכים לא מאומתים שנבדקים בזמן ריצה לפני השימוש (`backend/rl/episode.py`, `backend/rl/q_learning.py`, `backend/training/baselines.py`).
  - 16 הם שורות תוצאה מסוג `dict[str, object]` ב-`experiments/run_experiments.py`.
- **91 בבדיקות:** בעיקר קלט לא תקין בכוונה בבדיקות שליליות.
- לא נמצא בהם באג. לפי החלטה D-1 הם **לא** תוקנו במשימה הזו, ומומלץ לפתוח להם משימת המשך.

## 8. פרטיות (סעיף 10)

לא הודפס אף ערך רגיש.
- **ה-tree ב-`672be78`** (166 קבצים): אין private keys, tokens, סיסמאות או השמות של סודות. כל ההתאמות למילות מפתח הן טקסט מדיניות או כללי `.gitignore`, ולכן לא מזיקות.
- **ההיסטוריה** (כל 8 ה-commits, השורות שנוספו): התאמות לתבנית e-mail הן false positives בלבד (decorators של pytest ודוגמה ב-`example.org`).
- **`references/`:** רק `references/.gitkeep` נכנס אי פעם ל-git.
- **הקבצים שסומנו לבדיקה** (`learning/MORNING_REPORT.md`, `workflow/tasks/DOC-001/IMPLEMENTATION.md`, `workflow/tasks/EDU-002/PLAN.md`): אין התאמות.
- **לתשומת לב הבעלים:**
  - בקבצי Office שהועלו (`FINAL PROJECT.docx` ו-`final project presentaion.pptx`) השדות creator ו-lastModifiedBy במאפייני המסמך מלאים. הערך לא מודפס כאן. אם רוצים להסיר אותו, אין צורך לשכתב היסטוריה; זו החלטה שלך.
  - שם ו-e-mail של מחבר ה-commits גלויים במטא-דאטה של commits שנדחפו. זו עובדה, לא דליפה.
- לא נמצא credential אמיתי. לא שוכתבה היסטוריה.

## 9. Mermaid (סעיף 11)

אין renderer מותקן (`mmdc` לא קיים), ולפי הבריף לא הותקן אחד. **שום תרשים לא רונדר.** `tests/test_learning_docs.py` בודק את המבנה בלבד, ורק ב-18 מתוך 24 התרשימים: אלה שבקבצי `learning/`, חוץ מ-`MORNING_REPORT.md`. הוא לא בודק את 5 התרשימים ב-`docs/EXERCISE_GEOMETRY.md` ואת התרשים ב-`learning/MORNING_REPORT.md`.

24 תרשימים צריכים בדיקה ידנית בתצוגה מקדימה:
- `docs/EXERCISE_GEOMETRY.md` (5)
- `learning/CODE_WALKTHROUGH.md` (1)
- `learning/DATA_FLOW.md` (10)
- `learning/DEVELOPMENT_JOURNAL.md` (5 לפני QA-001)
- `learning/MORNING_REPORT.md` (1)
- `learning/SYSTEM_OVERVIEW.md` (2)

## 10. Verdict של ה-reviewer

**APPROVED** (Cycle 1, קריאת אימות R2 שנפרדת מהקריאה שערכה את הבדיקות). כל AC-1..AC-16 מתקיימים.
- **ראיות שה-reviewer מדד בעצמו:**
  - השוואת AST כשה-annotations מוסרים: ההבדלים היחידים הם אלה שבתוכנית ובסטיות שאושרו.
  - mutants M1..M5: כולם נתפסו.
  - זרם ה-RNG זהה ב-3000 זוגות.
  - 18 קלטים שבנה בעצמו ל-`difficulty.py`: אותן חריגות ואותן הודעות.
  - T-1 נכשל על 672be78, ו-T-2 ו-T-3 עוברים בשני העצים.
  - פלטי הניסויים זהים, פרט ל-`timing.csv`.
- **ממצאים:** 6 ממצאים בדרגה Low, כולם בניסוח של מסמכים (R-1..R-6): מספר שורות ה-ignore, מספר ה-ignores שהתייתרו, ניסוח שקילות הניסויים, כיסוי ה-Mermaid, שדה lastModifiedBy וניסוח על `.codex/`. כולם תוקנו: R-1..R-4 בקבצי ה-developer (קריאה D3), ו-R-1..R-6 בקבצי ה-Orchestrator. אחרי התיקון רצו מחדש בדיקות המסמכים והחבילה המלאה. התיקונים הם ניסוח בלבד, ולכן לא נפתח מחזור אימות נוסף.
- **הערה:** הכותרת `QA-001` ביומן לא מתאימה ל-regex של מזהי הרשומות בבדיקות היומן, ולכן אף בדיקה לא מאמתת את הרשומה. ה-reviewer קבע שזה מקובל. משימת המשך אופציונלית: להרחיב את ה-regex.

## 11. מגבלות, הצעד הבא ומצב git

- **מגבלות:**
  - 117 diagnostics מוסתרים (סעיף 7).
  - Pylance עצמו לא נבדק מחדש בסוף המשימה.
  - ההודעה על ה-hook לא שוחזרה.
  - Mermaid לא רונדר.
- **הצעד הבא:** אישור הבעלים ל-commit. אופציונלית: משימת המשך להמרת הערות `# type: ignore`.
- **מצב git:** branch `backend-development`, HEAD `672be78`, אין commit ואין push. `.codex/` ו-`AGENTS.md` לא נגעו בהם ונשארו untracked. הפלט המדויק של `git status --porcelain` בסיום:

```text
 M backend/core/difficulty.py
 M backend/training/evaluation.py
 M backend/training/runner.py
 M docs/DECISIONS.md
 M experiments/analysis.py
 M experiments/demo_simulation.py
 M experiments/run_experiments.py
 M experiments/svg_plot.py
 M experiments/train_agent.py
 M learning/CURRENT_STATE.md
 M learning/DEVELOPMENT_JOURNAL.md
 M learning/START_HERE.md
 M scripts/extract_docx_text.py
 M tests/review/test_dev003_independent.py
 M tests/review/test_dev004_independent.py
 M tests/review/test_dev005_independent.py
 M tests/review/test_dev007_independent.py
 M tests/review/test_dev008_independent.py
 M tests/review/test_edu002_doc001_independent.py
 M tests/test_evaluation_protocol.py
 M tests/test_learning_docs.py
 M tests/test_learning_examples.py
 M tests/test_package_boundaries.py
 M tests/test_reward.py
 M tests/test_rule_baseline.py
 M tests/test_simulated_patient.py
 M tests/test_training_runner.py
 M workflow/STATUS.md
 M workflow/TASKS.md
?? .codex/
?? AGENTS.md
?? learning/QA_001_REPORT.md
?? pyrightconfig.json
?? tests/test_qa001_regressions.py
?? workflow/tasks/QA-001/
```
