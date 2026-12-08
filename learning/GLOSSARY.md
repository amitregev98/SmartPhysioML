# GLOSSARY: מילון מונחים

מונחים באנגלית, הסבר בעברית, ואיפה הם מופיעים. `[עתידי]` = לא ממומש עדיין (נשאר רק למה שבאמת לא קיים: Model B, מצלמה, MediaPipe, API, מסד נתונים, frontend). כל ערך מספרי הוא `[SIM]` ולא קליני. אב-טיפוס מחקרי, לא מכשיר רפואי.
(עודכן ב-EDU-002) Q-table, Q-Learning, Dyna-Q, planning, epsilon-greedy ו-reward **ממומשים** (`[מימוש]`, בסטטוס `[PROP]`: D-034..D-039 הם Proposed, לא אושרו). מקרא מלא: [START_HERE](START_HERE.md).
פירוט: `ALGORITHM_GUIDE.md` (מתמטיקה), `CODE_MAP.md` (קבצים), `DESIGN_DECISIONS.md` (נימוקים), `EXPERIMENTS_GUIDE.md` (ניסויים).

## תוכן עניינים
1. מודל ולמידה
2. מבנה המערכת
3. סימולטור
4. בטיחות
5. תהליך ותקפות
6. למידה ואימון (חדש ב-EDU-002)
7. ניסויים (חדש ב-EDU-002)

## 1. מודל ולמידה

| מונח | הסבר | איפה |
|------|------|------|
| MDP | תהליך החלטה מרקובי: מצבים, פעולות, מעברים, reward | `ALGORITHM_GUIDE.md` §1 |
| State | מצב. ב-Model A: שלוש רמות קושי `(a, z, r)` | `core/difficulty.py` |
| Action | אחת משבע פעולות קושי | `core/actions.py` |
| Transition | מעבר `s' = f(s, a)`. הדטרמיניסטי ב-`core`; התוצאה אצל המטופל סטוכסטית | `core/transitions.py` |
| Markov property | העתיד תלוי רק במצב הנוכחי. ב-Model A מתקיים רק בקירוב | `ALGORITHM_GUIDE.md` §1 |
| Model A | מצב: זווית, גודל אזור, חזרות | D-007 Preliminary |
| Model B | Model A ועוד proxy עייפות/ביצועים. `[עתידי]`, ממתין לאישור (D-008 Proposed) | `docs/MDP_DESIGN.md` |
| Episode | פרק: סשן אחד (רצף סטים) | `rl/episode.py` |
| Terminal | פרק שנגמר ואין bootstrap מ-`next_state` (סיום סשן, נטישה) | `DATA_FLOW.md` §7 |
| Truncated | פרק שנגמר אך ערך `next_state` בעל משמעות (עצירת בטיחות): כן עושים bootstrap. (עודכן ב-EDU-002) ממומש ב-`td_target` | `DATA_FLOW.md` §7 |
| Truncation לעומת terminal | terminal נותן `y = r`; truncated נותן `y = r + gamma * max Q(s', .)`. ההבדל הוא דגל אחד (Q-16 פתוח) | `rl/q_learning.py` `td_target` |
| Bootstrap | שימוש בהערכת Q של המצב הבא בעדכון | `ALGORITHM_GUIDE.md` §7.6 |
| Q-table | טבלת ערכי פעולה בגודל (60, 7). `[מימוש]` (עודכן ב-EDU-002) | `ALGORITHM_GUIDE.md` §7.5 |
| Q-Learning | עדכון Q לפי EQ1, `[מימוש]` `[PROP]` (D-035) | `ALGORITHM_GUIDE.md` §7.6 |
| Dyna-Q | Q-Learning ועוד מודל נלמד ועדכוני תכנון. `[מימוש]` `[PROP]` (D-039) | `ALGORITHM_GUIDE.md` §7.9 |
| Planning step | עדכון Q מדומה ממודל שנלמד. `[מימוש]` (עודכן ב-EDU-002) | `rl/dyna_q.py` `plan` |
| epsilon-greedy | פעולה אקראית בהסתברות epsilon, אחרת הטובה ביותר. `[מימוש]` (עודכן ב-EDU-002) | `ALGORITHM_GUIDE.md` §7.8 |
| Reward | פונקציית תגמול ניסיונית, `[SIM]` בלבד. (עודכן ב-EDU-002) ממומשת (D-034 Proposed), אך משקלים ובחירת המרכיבים פתוחים (A-6) | `reward/set_reward.py` |
| alpha, gamma | קצב למידה והנחה (0.1 ו-0.9 לפי האפיון, מקור alpha לא ידוע) | A-7 |
| Tabular RL | RL עם טבלה, למרחב קטן ורב-פירוש | `DEFENSE_QUESTIONS.md` 5, 24 |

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
| Geometry adapter | מתאם גיאומטריה **עתידי** (כיוון שעון, רדיוס, MediaPipe) מחוץ למנוע ה-RL (D-033 Proposed) | `docs/EXERCISE_GEOMETRY.md` |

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
| SimulationNumericalError | שגיאה על ערך לא סופי או גולש בסימולטור (עודכן ב-EDU-002) | `simulation/patient.py` |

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

## 6. למידה ואימון

| מונח | הסבר | איפה |
|------|------|------|
| Reward breakdown | פירוק ה-reward של סט לרכיבים (accuracy, quality, time, completion, בונוס, קנס, איבר אתגר) וסכום `fsum` | `reward/set_reward.py` `RewardBreakdown` |
| Quit penalty | קנס על נטישה; עצירת בטיחות לא נושאת קנס. `[SIM]` | `reward/set_reward.py` |
| Challenge term | איבר "אתגר אופטימלי" ניסיוני, **כבוי כברירת מחדל**; רצועת הדיוק שלו לא אושרה (A-13) | `reward/set_reward.py` |
| TD target (y) | יעד העדכון: `r` ב-terminal, אחרת `r + gamma * max Q(s', .)` על המסכה | `rl/q_learning.py` `td_target` |
| TD error (delta) | `y − Q(s, a)`: כמה הערך הנוכחי שגוי. `update` מחזיר אותו | `ALGORITHM_GUIDE.md` §7.7 |
| Bellman update | `Q ← Q + alpha * delta` | `ALGORITHM_GUIDE.md` §7.6 |
| Epsilon schedule | `epsilon_k = max(eps_min, eps0 * d^k)` כש-k הוא מספר ההפחתות. `[SIM]`, D-038 | `rl/q_learning.py` `EpsilonSchedule` |
| Tie-break | בחירה אקראית בין פעולות עם אותו ערך מקסימלי (לא האינדקס הנמוך) | `rl/q_learning.py` `select_action` |
| Q0 | ערך התחלתי של טבלת Q (0). אות הפעולות שלא נבחרו נשאר Q0 | `QLearningConfig` |
| update_counts | כמה פעמים עודכן כל זוג `(s, a)` | `QLearningAgent.update_counts` |
| Action mask | וקטור בוליאני של 7 ערכים: אילו פעולות מותרות בבחירה וב-max | `rl/spaces.py` `action_mask` |
| MaskMode | `PERMITTED` (מה שהשער מתיר, ברירת מחדל) או `VALID` (ניסיוני) | `training/runner.py` |
| Executed vs proposed action | הסוכן מציע, השער מבצע. הלמידה על **המבוצעת** (D-037, Q-6 פתוח) | `training/runner.py` `StepRecord` |
| Phantom value | ערך Q של פעולה שהשער מחליף ב-KEEP: אף פעם לא מתעדכן ונשאר Q0 | D-037 |
| Dyna-Q model | זיכרון של תוצאות שנצפו לכל `(s, a)`: reward, מצב הבא, מסכה, terminal, truncated | `rl/dyna_q.py` `ModelOutcome` |
| ModelKind | `LAST_OBSERVATION` (בסיס, כמו Tsiakas) או `ALL_OUTCOMES` | `rl/dyna_q.py` |
| Direct update | העדכון מהצעד האמיתי, לפני התכנון | `rl/dyna_q.py` `learn` |
| real_steps, planning_updates | מונים נפרדים; `planning_updates = n * real_steps` | `QLearningAgent.real_steps` |
| Training runner | הלולאה שמחברת תצורה, שער, מעבר, מטופל, reward וסוכן | `training/runner.py` `run_episode` |
| Streams | שלושה זרמי אקראיות: מטופל, חקר, תכנון (`SeedSequence.spawn(3)`) | `training/runner.py` `make_streams` |
| First-set quit | נטישה בסט הראשון: אין צעד ואין למידה | `CODE_WALKTHROUGH.md` שלב 14 |
| Greedy policy | בחירת ה-argmax על המסכה, בלי חקר | `QLearningAgent.greedy_action` |
| Open-loop | מדיניות שלא מגיבה לתצפית בתוך סשן (ב-Model A אין אינדקס סט) | `ALGORITHM_GUIDE.md` §7.12 |

## 7. ניסויים

| מונח | הסבר | איפה |
|------|------|------|
| Pre-registration | ההשערות, כללי ההכרעה והספים נכתבו לפני ההרצה ולא שונו אחריה | `docs/EXPERIMENTS.md` §6 |
| Frozen evaluation | הערכה של מדיניות חמדנית בלי `learn`, `select_action`, `decay` ו-`plan`, על מטופלים חדשים | `training/evaluation.py` `evaluate_policy` |
| Replicate | אימון בלתי תלוי אחד; יחידת הניתוח. הניסוי: 10 | `docs/EXPERIMENTS.md` §3 |
| Bootstrap CI | רווח סמך 95% בשיטת percentile על דגימות חוזרות של ה-replicates (2000) | `experiments/analysis.py` `bootstrap_ci` |
| Paired verdict | `positive` אם כל הרווח מעל 0, `negative` אם מתחת, אחרת `inconclusive` | `experiments/analysis.py` `paired_verdict` |
| H1, H2, H2b, H3 | יעילות דגימה; סחף לקל; השפעת איבר האתגר; RL מול הכלל | `EXPERIMENTS_GUIDE.md` §1 |
| Difficulty index D | אינדקס קושי תיאורי `[PROP]` ב-[0, 1], משקלים שווים. מצב התחלה = 4/9 | `experiments/analysis.py` `difficulty_index` |
| Easy-bias | ה-reward הרגיל נותן את הערך הגבוה ביותר להגדרות הקלות ביותר | `docs/RESEARCH_NOTES.md` §8.4 |
| Discounted return | `sum gamma^(t-1) r_t`, gamma = 0.9. משני, תלוי ב-reward | `docs/EXPERIMENTS.md` §5 |
| AUC | ממוצע עקומת נקודות הביקורת (25..300 episodes), נקודה 0 לא נכללת | `docs/EXPERIMENTS.md` §5 |
| Baseline | `fixed_start`, `fixed_easiest`, `fixed_hardest` ו-`rule_based` להשוואה | `training/baselines.py` |
| Seed key scheme | `SeedSequence(master, spawn_key=(family, ...))`; משפחות 0 עד 3 | `training/evaluation.py` `seed_sequence` |
| Fixed point | ערך שבו העדכון לא משתנה; ב-Dyna-Q בלי אופק בערך `r_bar / (1 − gamma)`, כ-39 מול כ-13.3 אמיתי | `docs/RESEARCH_NOTES.md` §10.3 |
| Confound | משתנה מבלבל: הסחף לקל ב-H2 מופיע דווקא בוריאנטים עם תכנון | `docs/EXPERIMENTS.md` §9.6 |
| Modal-path share | שיעור ה-replicates עם אותו נתיב חמדני סופי: מדד לשחזור המדיניות | `docs/EXPERIMENTS.md` §8.3 |
| Sanity check | בדיקת שפיות (למשל `dyna_q_n0` זהה ל-Q-Learning), לא השערה | `docs/EXPERIMENTS.md` §8.1 |
