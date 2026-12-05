# GLOSSARY: מילון מונחים

מונחים באנגלית, הסבר בעברית, ואיפה הם מופיעים. `[עתידי]` = לא ממומש עדיין. כל ערך מספרי הוא `[SIM]` ולא קליני.
פירוט: `ALGORITHM_GUIDE.md` (מתמטיקה), `CODE_MAP.md` (קבצים), `DESIGN_DECISIONS.md` (נימוקים).

## תוכן עניינים
1. מודל ולמידה
2. מבנה המערכת
3. סימולטור
4. בטיחות
5. תהליך ותקפות

## 1. מודל ולמידה

| מונח | הסבר | איפה |
|------|------|------|
| MDP | תהליך החלטה מרקובי: מצבים, פעולות, מעברים, reward | `ALGORITHM_GUIDE.md` §1 |
| State | מצב. ב-Model A: שלוש רמות קושי `(a, z, r)` | `core/difficulty.py` |
| Action | אחת משבע פעולות קושי | `core/actions.py` |
| Transition | מעבר `s' = f(s, a)`. הדטרמיניסטי ב-`core`; התוצאה אצל המטופל סטוכסטית | `core/transitions.py` |
| Markov property | העתיד תלוי רק במצב הנוכחי. ב-Model A מתקיים רק בקירוב | `ALGORITHM_GUIDE.md` §1 |
| Model A | מצב: זווית, גודל אזור, חזרות | D-007 Preliminary |
| Model B | Model A ועוד proxy עייפות/ביצועים. `[עתידי]`, ממתין לאישור (D-008 Proposed) | `MDP_DESIGN.md` |
| Episode | פרק: סשן אחד (רצף סטים) | `rl/episode.py` |
| Terminal | פרק שנגמר ואין bootstrap מ-`next_state` (סיום סשן, נטישה) | `DATA_FLOW.md` §7 |
| Truncated | פרק שנגמר אך ערך `next_state` בעל משמעות (עצירת בטיחות) | `DATA_FLOW.md` §7 |
| Bootstrap | שימוש בהערכת Q של המצב הבא בעדכון | `ALGORITHM_GUIDE.md` §5 |
| Q-table | טבלת ערכי פעולה, (60, 7). `[עתידי]` | `ALGORITHM_GUIDE.md` §5 |
| Q-Learning | עדכון Q לפי EQ1 `[עתידי]` | `ALGORITHM_GUIDE.md` §5 |
| Dyna-Q | Q-Learning ועוד מודל נלמד ועדכוני תכנון `[עתידי]` | `ALGORITHM_GUIDE.md` §5 |
| Planning step | עדכון Q מדומה ממודל שנלמד `[עתידי]` | שם |
| epsilon-greedy | פעולה אקראית בהסתברות epsilon, אחרת הטובה ביותר `[עתידי]` | שם |
| Reward | פונקציית תגמול. **לא הוגדרה** `[עתידי]` | A-6 |
| alpha, gamma | קצב למידה והנחה (0.1 ו-0.9 לפי האפיון, מקור alpha לא ידוע) | A-7 |
| Tabular RL | RL עם טבלה, למרחב קטן ורב-פירוש | `DEFENSE_QUESTIONS.md` 5 |

## 2. מבנה המערכת

| מונח | הסבר | איפה |
|------|------|------|
| DifficultyState | שלוש רמות שלמות, frozen | `core/difficulty.py` |
| ExerciseSettings | ערכים פיזיים: זווית, סבילות, חזרות | `core/difficulty.py` |
| DifficultyConfig | ממפה רמה לערך פיזי | `core/difficulty.py` |
| StateSpace | כל המצבים עם אינדקס יציב | `rl/spaces.py` |
| Row-major index | `(a·n_z + z)·n_r + r` | `ALGORITHM_GUIDE.md` §2 |
| Valid actions | פעולות שלא יוצאות מטווח הרמות | `core/transitions.py` |
| InvalidActionError | שגיאה על פעולה מחוץ לטווח (לא KEEP שקט) | D-025 |
| Naming hazard | `INCREASE_ZONE` = קל יותר | D-024 |
| Target zone / tolerance | סבילות הזווית סביב היעד (גדולה = קל) | `ExerciseSettings` |
| Target angle | זווית יעד **מופשטת**: לא שעת שעון ולא זווית אנטומית (Q-11) | Q-11 |
| Package boundary | כללי ייבוא בין חבילות | `tests/test_package_boundaries.py` |

## 3. סימולטור

| מונח | הסבר | איפה |
|------|------|------|
| SyntheticPatient | מטופל מדומה | `simulation/patient.py` |
| PatientProfile | 13 פרמטרים חבויים | `simulation/profiles.py` |
| Capacity (C_n) | קיבולת הגעה חבויה של הסשן | `ALGORITHM_GUIDE.md` §4 |
| Demand (d_k) | דרישה יחסית: θ חלקי קיבולת אפקטיבית | שם |
| Strain (s_k) | מאמץ: חריגה מעבר ליכולת ועוד עייפות | שם |
| Fatigue (F) | עייפות חבויה ב-[0, 1] | שם |
| Latent state | מצב חבוי, לא נצפה, לא ב-Model A (`LatentSnapshot`) | `patient.py` |
| Observation | מה שמצלמה יכלה לראות (`SetObservation`) | `patient.py` |
| Exogenous improvement | שיפור שתלוי רק במספר הסשנים, לא בקושי ששוחק | D-032 |
| Common random numbers | אותו seed, אותן הגרלות: מבודד השפעה של פרמטר | `ALGORITHM_GUIDE.md` §4 |
| Seed | ערך התחלתי של מחולל אקראי (2026 בהדגמה) | `ALGORITHM_GUIDE.md` §6 |

## 4. בטיחות

| מונח | הסבר | איפה |
|------|------|------|
| Safety gate | שער שבודק כל פעולה מוצעת ויש לו מילה אחרונה | `safety/gate.py` |
| Constraint | כלל שמחזיר את קבוצת הפעולות המותרות | `safety/constraints.py` |
| SafetyContext | מידע לכללים בנקודת החלטה (`completed_sets`) | שם |
| Override | הצעה חוקית אך אסורה שהוחלפה ב-KEEP (`overridden=True`) | `DATA_FLOW.md` §5 |
| Fallback | הפעולה שמבוצעת בעקיפה: KEEP | `FALLBACK_ACTION` |
| Fail-closed | תצורה פגומה גורמת לשגיאה ולא לשתיקה | D-031 |
| SafetyConfigurationError | שגיאת אילוץ פגום או שלא מתיר KEEP | `gate.py` |

## 5. תהליך ותקפות

| מונח | הסבר | איפה |
|------|------|------|
| SIM-only | ערך לסימולציה בלבד, לא קליני | כל הקבצים |
| TBD, requires validation | ערך קליני שטרם נקבע | `CLAUDE.md` §8 |
| Circular validation | הערכה שבה הסימולטור כבר מקודד את התשובה שהסוכן אמור ללמוד | `DESIGN_DECISIONS.md` §8 |
| Sim-to-real gap | פער בין סימולציה למטופל אמיתי | Spec §4.8 II |
| Proposed / Preliminary / Approved | סטטוסים של החלטות ב-`docs/DECISIONS.md` | שם |
| Property test | בדיקת תכונה (למשל "פעולות תמיד חוקיות") ולא ערך מדויק | `CODE_MAP.md` §3 |
| Reviewer test | בדיקה עצמאית ב-`tests/review/` | D-019 Approved |
| Advisor question | שאלה פתוחה ליועץ (A-n) או לפיזיותרפיסט (P-n) | `docs/ADVISOR_QUESTIONS.md` |
