# דוח בוקר: אבן דרך "Research and Simulation Foundation"

נכתב על ידי ה-Orchestrator ‏(main session) · 2026-12-04 · **שום דבר לא נדחף ל-GitHub; עבודת אבן הדרך לא נכנסה ל-commit.**

> אב-טיפוס מחקרי, לא מכשיר רפואי. כל ערך מספרי בקוד ובמסמכים הוא **[SIM] — לסימולציה בלבד**, לא מאושר קלינית.

---

## 1. תקציר במשפט אחד
המודל המתמטי של Model A מומש (מצבים, פעולות, מעברים ושכבת בטיחות נפרדת), נבנה סימולטור מטופלים סינתטי עם הדגמת CLI, כל המסמכים נבדקו מול המקורות, ונכתבו חומרי לימוד בעברית. **855 בדיקות עוברות.** כל המשימות קיבלו APPROVED מה-reviewer.

## 2. סטטוס משימות

| משימה | תוצאה | Review | מחזורי תיקון |
|-------|-------|--------|---------------|
| Git integration | הושלם | בדיקות ידניות של ה-Orchestrator | — |
| RES-002 מחקר ותיקוף MDP | DONE | APPROVED (Opus) | 0 |
| DEV-002 State & Action Space | DONE | APPROVED (Sonnet) | 0 |
| DEV-003 Transition model + safety | DONE | APPROVED (Sonnet) | 0 |
| DEV-004 סימולטור + demo | DONE | APPROVED (Opus) | 0 |
| EDU-001 חומרי לימוד | DONE | APPROVED (Sonnet, מחזור 2) | 1 (תיקוני ניסוח בשאלות ההגנה) |

אין משימות חסומות. אין משימות חלקיות.

**הפעלת סוכנים בפועל:**
- `planner`: 3 קריאות (Opus ל-RES-002 ול-DEV-002/003/004; Sonnet ל-EDU-001).
- `developer`: 5 קריאות (Sonnet).
- `reviewer`: 6 קריאות (Opus ל-RES-002 ול-DEV-004; Sonnet לשאר).

## 3. Git — מצב וענפים

```
* 7af6788 (HEAD -> backend-development)   Add project infrastructure and multi-agent development workflow
* d4fa6ea (origin/main, origin/backend-development) Add files via upload
* 7f29d76 / d5881b3 / 92d7a80               היסטוריה רשמית קיימת (לא שונתה)
* 6d2587b (master, backup/infrastructure-checkpoint)  נקודת שחזור מקורית (root commit)
```

- **הזהות ב-Git לא שונתה.** שלושת הנתיבים האישיים (`C:\Users\...`) בדוחות הסוכנים הוחלפו ב-`<project root>` לפני ה-commit.
- **ה-commit:** 39 קבצים. לא נכללו `.venv/` ‏(סביבה וירטואלית), מסמכי `references/`, `references/extracted/`, סודות או נתונים פרטיים.
- **הענף `backend-development`** נוצר מ-`origin/backend-development`. התשתית שולבה בו ב-cherry-pick.
  - קונפליקט אחד (`README.md`, add/add) נפתר כך: הכותרת והתיאור הרשמיים של SmartPhysioML נשמרו למעלה, והתיעוד הטכני נוסף מתחתיהם.
  - 3 המסמכים הרשמיים (`FINAL PROJECT.docx`, המצגת, הראיון) זהים ל-remote ולא שונו.
- **`main` לא נגע.** לא בוצע push. לא בוצע force, reset או clean.
- **עבודת אבן הדרך אינה ב-commit.** הקבצים החדשים והשינויים ב-working tree של `backend-development` ממתינים לבדיקה שלך.

## 4. מה נכתב בפועל (קוד)

| חבילה | קבצים | מה עושה |
|-------|-------|---------|
| `backend.core` | `difficulty.py`, `actions.py`, `transitions.py` | מצב קושי immutable, קונפיגורציה, 7 פעולות, מעברים דטרמיניסטיים ופעולות חוקיות |
| `backend.rl` | `spaces.py`, `episode.py` | אינדוקס יציב של מצבים (Q-table עתידי), סמנטיקת episode ‏(terminal/truncated) |
| `backend.safety` (חדש) | `constraints.py`, `gate.py` | שכבת בטיחות עצמאית ל-SIM; תמיד מאפשרת KEEP ויש לה את המילה האחרונה |
| `backend.simulation` | `profiles.py`, `patient.py` | מטופל סינתטי: 6 פרופילים, יכולת לטנטית מול דרישה, עייפות |
| `experiments` | `demo_simulation.py` | הדגמת CLI עם 7 סעיפים |

בסך הכול כ-1,480 שורות קוד, מוכוונות קריאות לסטודנט. **לא מומשו** (מחוץ לתחום): reward, Q-Learning, Dyna-Q, MediaPipe, API, DB.

**קבצים ששונו:** `docs/{MDP_DESIGN,RESEARCH_NOTES,DECISIONS,ROADMAP}.md`, `README.md`, `tests/test_smoke.py`, `backend/*/__init__.py`.

**קבצים חדשים:**
- `docs/ADVISOR_QUESTIONS.md`
- 10 קבצי בדיקה ב-`tests/`
- 3 קבצי בדיקה עצמאיים ב-`tests/review/`
- `learning/*.md`
- `workflow/tasks/{RES-002,DEV-002,DEV-003,DEV-004,EDU-001}/`

**שינוי תשתית מינימלי:** ה-developer קיבל בעלות על `learning/**` (חוץ מהדוח הזה). השינוי עודכן ב-hook, ב-`CLAUDE.md`, ב-`WORKFLOW.md` וב-`developer.md`. נוסף גם כלל: לעדכן את חומרי הלימוד אחרי כל אבן דרך.

## 5. ארכיטקטורה וזרימת נתונים (בקצרה)

```mermaid
flowchart LR
    CFG["DifficultyConfig [SIM]"] --> ST["DifficultyState (levels)"]
    ST --> GATE["SafetyGate (backend.safety)"]
    ACT["Action (proposed)"] --> GATE
    GATE -->|"executed action"| TR["apply_action (backend.core)"]
    TR --> ST2["next DifficultyState"]
    ST --> SET["ExerciseSettings (deg / deg / reps)"]
    SET --> PAT["SyntheticPatient (backend.simulation)"]
    PAT --> OBS["SetObservation + LatentSnapshot"]
    OBS --> EP["make_transition (backend.rl.episode)"]
    TR --> EP
```

הקושי משתנה באופן **דטרמיניסטי**. האקראיות נמצאת רק בתגובת המטופל ובשאלה אם הסשן מסתיים. הסימולטור לא מכיר את ה-RL, את ה-reward או את ה-safety, וזה נאכף בבדיקות AST. הפירוט המלא ב-`DATA_FLOW.md` וב-`SYSTEM_OVERVIEW.md`.

## 6. מסקנות המחקר (RES-002)
- **Model A תואם את המפרט במדויק** (EQ8). בקונפיגורציית SIM יש ‎|S| = 60‎ ו-‎|A| = 7‎.
- **שתי גרסאות המפרט** (`references/project_specification.docx` ו-`FINAL PROJECT.docx`) **ללא הבדל מהותי.** כל 17 המשוואות זהות.
- **‏`T = P(s'|s,a)` במפרט מערבב שני דברים:** המעבר בקושי דטרמיניסטי, והאקראיות היא רק בתוצאת המטופל ובסיום. ההפרדה הוצעה כ-D-022 ‏(Proposed).
- **Model A לא Markov באופן מלא:** עייפות, כאב וחזרות שבוצעו לא נמצאים ב-state. זו מגבלה מתועדת. Model B נשאר הצעה.
- **צעד ההחלטה לא מוגדר במפרט.** הנחת העבודה: אחרי כל set ‏[SIM].
- **שכבת בטיחות נפרדת לא קיימת במפרט.** מקורה ב-CLAUDE.md וב-D-010, ולכן זו שאלה ליועצת.
- **Tsiakas 2015 נבדק מול ה-PDF:** ‏γ=0.9, ‏ε=0.9 עם דעיכה, ו-Dyna-Q עם user models. ‏**α=0.1 לא נמצא ב-Tsiakas.**
- **אימות ציטוטים:** Tsiakas 24/24, מפרט 25/25, ראיון 9/9. אין מקורות מומצאים.
- **לא נסקרו:** המצגת (`.pptx`), ועבודות שמצוטטות במפרט אך אינן בתיקייה.

## 7. הנחות סימולציה (כולן [SIM], לא קליניות)
- זוויות 30/60/90/120/150°, סבולות 5/10/15°, חזרות 3/5/7/10. הזווית **אינה** שעה בשעון ואינה זווית אנטומית.
- **מודל המטופל:** יכולת לטנטית ‎C‎ מול דרישה ‎d = θ/A‎.
  - העייפות ‎F‎ מעלה את ה-strain, מורידה את הדיוק ואת האיכות, ומגדילה את הזמן.
  - הסתברות לפרישה כש-strain עובר סף.
  - השיפור לאורך סשנים לא תלוי בקושי שנבחר.
- **הימנעות מאימות מעגלי:** הביצועים נגזרים רק מיכולת מול דרישה. אין בסימולטור reward, policy או "קושי אופטימלי". ה-reviewer בדק ולא מצא מעגליות.
- **6 פרופילים:** limited, intermediate, advanced, fatigue_sensitive, gradually_improving, variable. הערכים נבחרו רק כדי לכסות את טווח הקושי.

## 8. שאלות פתוחות (מלא ב-`docs/ADVISOR_QUESTIONS.md`)

**ליועצת האקדמית:**
- **צעד ההחלטה:** set, ניסיון או סשן?
- **Model A מול Model B:** האם לקבל את מגבלת ה-Markov?
- **שכבת הבטיחות:** האם שכבה עצמאית מקובלת? האם עצירת בטיחות היא terminal או truncated?
- **מקור α=0.1.**
- **איזה קובץ מפרט מחייב?**

**לפיזיותרפיסטית:**
- **מה הזווית מייצגת:** מישור תנועה, והאם זווית גדולה יותר תמיד קשה יותר?
- **טווחים ומספר רמות** סבירים.
- **קושי התחלתי** למטופל חדש.
- **שימוש בדירוג כאב 0–10.**
- **האם עייפות צריכה להוריד קושי?** בראיון נאמר שעבודה בעייפות היא המקום שבו משתפרים.

**החלטות שממתינות לך** (אף אחת לא אושרה על ידי):
- כל ההחלטות החדשות D-020 עד D-032 הן Proposed.
- **DR-1 של RES-002:** איזה קובץ מפרט מחייב.

## 9. תוצאות בדיקות

| נקודה | תוצאה |
|-------|-------|
| אחרי שילוב Git | 441 passed |
| אחרי DEV-002/003 + review | 656 passed |
| אחרי DEV-004 + review | 855 passed |
| **סופי (Orchestrator)** | **855 passed in 14.95s, ה-demo זהה בשתי הרצות** |

ה-demo דטרמיניסטי: שתי הרצות עם `--seed 2026` מפיקות פלט זהה בייט-לבייט.

**ממצאים שנשארו פתוחים** (מינוריים, מתועדים):
- **סימולטור:** overflow בערכי פרמטרים קיצוניים.
- **סימולטור:** אותם מספרים אקראיים מזווגים רק ב-set הראשון (חשוב לניסויים עתידיים).
- **DEV-002/003:** בדיקת ה-AST לא רואה `importlib`.
- **hook:** הודעה לא מדויקת לנתיבי `\\?\` (התנהגות החסימה תקינה).

## 10. פקודות

```powershell
# הדגמה (מתיקיית הפרויקט)
.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026
# כל הבדיקות
.venv\Scripts\python.exe -m pytest
# רק בדיקות הסימולטור
.venv\Scripts\python.exe -m pytest tests/test_simulated_patient.py tests/test_patient_profiles.py
```

## 11. סיור קצר בסימולטור (עם מספרים אמיתיים, seed 2026)
1. **קלט:** פרופיל `intermediate`, מצב `(2,1,1)`. זה אומר 90° / סבולת 10° / 5 חזרות.
2. **פתיחת סשן:** נדגם מספר נורמלי אחד. היכולת לסשן יוצאת ‎C ≈ 108.62°‎, והעייפות מתחילה ב-0.
3. **בכל חזרה:** דרישה ‎d = 90/A < 1‎. אין strain, אין פרישה. נדגמים רעש זווית, איכות וזמן, והעייפות עולה.
4. **פלט ה-set:** ‏5/5 חזרות, דיוק 0.8, שגיאה ממוצעת ‎≈4.19°‎, איכות 0.94, זמן 16.46 שניות. עייפות 0.000 בהתחלה ו-0.083 בסוף (העייפות ב-`LatentSnapshot` בלבד).
5. **sets 2–3:** העייפות מתאוששת חלקית בין sets ומצטברת.

הפירוט המלא, נוסחה אחר נוסחה, ב-`DATA_FLOW.md` §6 וב-`ALGORITHM_GUIDE.md`.

## 12. סדר קריאה מומלץ
1. הדוח הזה
2. `SYSTEM_OVERVIEW.md`
3. `DATA_FLOW.md` (כולל הדוגמה המספרית)
4. `CODE_MAP.md`
5. `ALGORITHM_GUIDE.md`
6. `DESIGN_DECISIONS.md`
7. `DEFENSE_QUESTIONS.md`
8. `GLOSSARY.md` (לפי הצורך)
9. `docs/ADVISOR_QUESTIONS.md`, לפני הפגישה עם היועצת

מומלץ לפתוח את הקבצים ב-Markdown preview כדי לראות את דיאגרמות ה-Mermaid. הן נבדקו תחבירית, אבל אף אחת לא רונדרה.

## 13. אבן הדרך הבאה המומלצת
1. **קודם כול, בדיקה שלך:** לעבור על ה-diff ב-`backend-development`, ואז לאשר (או לא) commit לעבודת אבן הדרך.
2. **פגישה עם היועצת והפיזיותרפיסטית** על שאלות A-1 עד A-5 ו-P-1 עד P-7.
3. **רק אחרי זה, DEV-005 Reward function** לפי EQ9, עם הגדרה מאושרת. אחריו DEV-006 Q-Learning ו-DEV-007 Dyna-Q.

לא התחלתי אף אחת מהמשימות האלה.
