# ALGORITHM_GUIDE: המתמטיקה

המסמך מסביר את המתמטיקה שבקוד: אינדקס, חוקיות פעולות, שער הבטיחות, סימולטור, תגמול, Q-Learning ו-Dyna-Q. (עודכן ב-EDU-002: Q-Learning, Dyna-Q ותגמול ממומשים, והסעיף החדש §7 מפרט אותם.)
דוגמאות מספריות: `DATA_FLOW.md` §5-6 ו-`CODE_WALKTHROUGH.md`. הנימוקים: `DESIGN_DECISIONS.md`. הקבצים: `CODE_MAP.md`.

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד). D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed. כל פרמטר של הסימולטור והתגמול הוא `[SIM]`: הנחה הנדסית, לא מודל קליני ולא ערך קליני. `[מימוש]` = קיים בקוד; `[עתידי]` = לא קיים; `[PROP]` = הצעה הנדסית שלא אושרה; `[REQ]` = ערך מהמפרט.

## תוכן עניינים
1. MDP: תזכורת
2. אינדקס המצב
3. פעולות חוקיות ושער הבטיחות
4. נוסחאות הסימולטור
5. אינטואיציה ל-Q-Learning ול-Dyna-Q
6. שחזוריות
7. שנים-עשר נושאי האלגוריתם: נוסחאות, קוד ודוגמאות (חדש ב-EDU-002)

**מפת נושאים:** כל נושא מקבל נוסחה, הפניה `<path>::<symbol>` ודוגמה שאפשר לעקוב אחריה ביד.

| # | נושא | איפה |
|---|------|------|
| 1 | מרחב המצבים ומרחב הפעולות | §7.1 |
| 2 | אינדקס המצב | §7.2 (ופירוט ב-§2) |
| 3 | סמנטיקת המעבר | §7.3 |
| 4 | חישוב התגמול | §7.4 |
| 5 | מבנה טבלת Q | §7.5 |
| 6 | עדכון בלמן (Bellman) | §7.6 |
| 7 | שגיאת הפרש-זמן (TD error) | §7.7 |
| 8 | חקירה epsilon-greedy | §7.8 |
| 9 | המודל הפנימי של Dyna-Q | §7.9 |
| 10 | עדכונים אמיתיים מול מדומים | §7.10 |
| 11 | התנהגות במצב terminal | §7.11 |
| 12 | מגבלות הנחת Markov | §7.12 (ו-§1) |

## 1. MDP: תזכורת

- **S**: מצבי Model A: `(a, z, r)` רמות זווית, אזור וחזרות. עם הגדרת ה-`[SIM]`: 60 מצבים. `[מימוש]`
- **A**: 7 פעולות: KEEP, ועליה/ירידה של ממד אחד ברמה אחת. `[מימוש]`
- **f**: `s' = f(s, a)` דטרמיניסטי (`apply_action`). `[מימוש]`
- **תוצאת המטופל**: תצפיות ונטישה, סטוכסטיות, בסימולטור (גרעין התוצאה). `[מימוש]`
- **R (reward)**: (עודכן ב-EDU-002) קיימת פונקציית תגמול **ניסיונית**, `backend/reward/set_reward.py` (D-034, Proposed), `[מימוש]` `[PROP]` `[SIM]`. המפרט (EQ9) נותן רכיבים וכללי סימן בלבד, ללא הגדרות ומשקלים, ולכן ההגדרות והמשקלות הן הצעה ולא אושרו (A-6). הפירוט ב-§7.4.

**האם התהליך Markov?** רק בקירוב. המצב של Model A כולל את רמות הקושי בלבד. הוא לא רואה עייפות, קיבולת היום (שמשתנה בין סשנים), והיסטוריית הסט הקודם.
לכן ביצועי הסט הבא תלויים גם במשתנים חבויים: Model A חלקית נצפה ולא סטציונרי (`docs/MDP_DESIGN.md` §7; Spec §4.8 II).
Model B (מצב + proxy עייפות/ביצועים) נועד לתקן זאת: **`[עתידי]`, D-008 Proposed, ממתין לאישור אקדמי**, והמדד עצמו לא נבחר (A-3).
(עודכן ב-EDU-002) במצב אין גם אינדקס סט, ולכן אותו `(s, a)` יכול להיות CONTINUE בסט מוקדם ו-terminal בסט האחרון. ראה §7.11 ו-§7.12.

## 2. אינדקס המצב

עם ספירת רמות `(n_a, n_z, n_r)`:

```text
index(a, z, r) = (a * n_z + z) * n_r + r
r = i mod n_r
z = (i div n_r) mod n_z
a = i div (n_z * n_r)
|S| = n_a * n_z * n_r
```

הסדר הוא row-major: זווית הכי איטית, חזרות הכי מהירה. הוא זהה לסדר לקסיקוגרפי על `(a, z, r)`.
עם `(5, 3, 4)`: |S| = 60. דוגמה: `(2,1,1)` -> (2·3+1)·4+1 = 29, והפוך 29 mod 4 = 1, (29 div 4) mod 3 = 1, 29 div 12 = 2. ראה `DATA_FLOW.md` §5.
עמודת הפעולה: `action_index(a) = a.value` (0..6). (עודכן ב-EDU-002) טבלת Q ממומשת בצורה (60, 7): ראה §7.5.

## 3. פעולות חוקיות ושער הבטיחות

**חוקיות**: פעולה על ממד d עם שינוי δ ∈ {+1, -1} חוקית אם `0 <= level_d + δ <= n_d - 1`. KEEP תמיד חוקי.
מספר הפעולות החוקיות: 1 (KEEP) + מספר הממדים-והכיוונים שנשארים בטווח. בפינה `(0,0,0)` יש 4, בפנים 7 (ההדגמה: 7 ב-6 מצבים, 6 ב-22, 5 ב-24, 4 ב-8).

**השער כחיתוך קבוצות:**

```text
permitted(s, ctx) = valid_actions(s)  ∩  permitted_1(s, ctx)  ∩  ...  ∩  permitted_k(s, ctx)
```

כל `permitted_i` מכיל KEEP (נבדק, אחרת `SafetyConfigurationError`), לכן החיתוך לעולם לא ריק.
`review(s, a, ctx)`: אם a לא חוקית, שגיאה. אם a ∈ כל אילוץ, מבצעים a. אחרת מבצעים KEEP ורושמים את שמות האילוצים שדחו.

**כלל המרחק ב-`LevelRangeConstraint`** (`[SIM]`): לטווח `[low, high]` לממד, `distance(level) = max(low − level, 0, level − high)`.
פעולה מותרת אם `distance_after == 0` (הרמה החדשה בתוך הטווח) **או** `distance_after < distance_before` (מתקרבת לטווח).
- בתוך הטווח (`distance_before = 0`): מותר רק להישאר בתוכו. יציאה (`distance_after > 0`) נחסמת.
- מחוץ לטווח: מותר רק לפעולה שמקרבת או מחזירה, כך שהמטופל יכול לחזור.

## 4. נוסחאות הסימולטור

סימון: θ = זווית יעד, τ = סבילות אזור, R = חזרות נדרשות, n = אינדקס סשן (מ-0), j = אינדקס סט, k = חזרה.
פרמטרים (`profiles.py`): A0 `reach_capacity_deg`, σ `precision_sd_deg`, φ `fatigue_per_rep`, ρ `recovery_between_sets`, κ `reach_loss_at_full_fatigue`, ν `noise_increase_at_full_fatigue`, g `improvement_per_session_deg`, σ_day `session_variability_sd`, T0 `seconds_per_rep`, σ_T `time_noise_sd`, σ_q `quality_noise_sd`, s* `quit_strain_tolerance`, λ `quit_rate`.

**תחילת סשן** (`start_session`):

```text
delta_n ~ N(0, 1)
C_n = (A0 + g·n) · exp(sigma_day · delta_n)          קיבולת הסשן (> 0)
F = 0                                                   עייפות
```

**בין סטים** (מסט 2): `F <- (1 − ρ) · F`.

**לכל חזרה k** (אחרי ההגרלות u, z_e, z_q, z_t):

| סימן | נוסחה | משמעות |
|------|--------|---------|
| A_k | `C_n · (1 − κ·F)` | קיבולת אפקטיבית (> 0 כי κ < 1) |
| d_k | `θ / A_k` | דרישה יחסית. מעל 1 = מעבר ליכולת |
| s_k | `max(0, d_k − 1) + F` | מאמץ (strain) |
| p_k | `min(1, λ · max(0, s_k − s*))` | הסתברות נטישה לפני החזרה |
| (נטישה) | אם `u < p_k`: הסט נגמר, החזרה לא מבוצעת | הסשן נגמר |
| aim | `min(θ, A_k)` | מכוון ליעד או עד גבול היכולת |
| e_k | `aim + σ·(1 + ν·F)·z_e` | הזווית שהושגה |
| err_k | `abs(e_k − θ)` | שגיאה |
| hit_k | `err_k <= τ` | פגיעה באזור (τ משפיע **רק** כאן) |
| q_k | `clip(exp(−s_k) + σ_q·z_q, 0, 1)` | פרוקסי איכות תנועה (מודד שליטה תחת עומס strain, לא מאמץ שהושקע) |
| t_k | `T0 · max(1, d_k) · (1 + F) · exp(σ_T·z_t)` | זמן החזרה |
| F | `min(1, F + φ·d_k)` | העייפות גדלה עם הדרישה |

**תצפית הסט** (עם m חזרות שבוצעו): `completed ⇔ m == R`; דיוק = hits/m; שגיאה ממוצעת = Σerr/m; איכות = Σq/m; זמן = Σt. אם m = 0 הדיוק, השגיאה והאיכות הם `None`.

**סדר הגרלות** (קבוע): `start_session`: `rng.standard_normal()` אחת. כל חזרה: `rng.random()` (u) ואז `rng.standard_normal(3)` (z_e, z_q, z_t). כל ארבעתן נשלפות **לפני** בדיקת הנטישה, גם אם המטופל נוטש.
**Common random numbers:** שני מטופלים עם אותו seed רואים אותם מספרים אקראיים, כך שהשוואות (למשל τ גדול יותר) מבודדות את ההשפעה. התכונות P-1..P-4 נבדקות. **מגבלה (DEV-004 R-2):** הזיווג מדויק לסט הראשון, ואחרי נטישה או R שונה הזרם מתיישר אחרת.

## 5. אינטואיציה ל-Q-Learning ול-Dyna-Q `[מימוש]`

(עודכן ב-EDU-002: בגרסה הקודמת הסעיף הזה הוגדר "עתידי" ולא ממומש. כעת הוא ממומש, `[PROP]`, ו-`[SIM]` בלבד.) הסעיף נותן אינטואיציה, והנוסחאות והקוד ב-§7. הערכים מהאפיון (Spec §3.3, §4.5, EQ1, EQ15, EQ17) והם הדרישה, לא ראיה אקדמית. מקור alpha = 0.1 אינו ידוע (A-7).

- **טבלת Q:** מטריצה (60, 7). `Q[s, a]` = הערכת התועלת העתידית של פעולה a במצב s. הקוד: `backend/rl/q_learning.py::QLearningAgent`.
- **עדכון (EQ1):**

```text
Q(s,a) <- Q(s,a) + alpha · [ r + gamma · max_a' Q(s',a') − Q(s,a) ]
```

  עם alpha = 0.1, gamma = 0.9 (לפי האפיון). ב-`s'` נבדקות רק פעולות מותרות (המסכה). בצעד terminal לא עושים bootstrap (האיבר `gamma·max` מאופס). בצעד truncated כן.
- **epsilon-greedy:** בהסתברות epsilon פעולה אקראית (חקירה), אחרת הטובה ביותר. (עודכן ב-EDU-002) לוח הזמנים ממומש: epsilon מתחיל ב-0.9 ויורד בגורם 0.9999 אחרי כל סשן מוצלח, `[PROP]` (§7.8).
- **Dyna-Q:** אחרי כל אינטראקציה אמיתית שומרים מודל `M(s,a) <- (r, s')` ומבצעים n עדכוני תכנון על זוגות שבוקרו (באפיון n = 100, מופיע רק באיור 4, ונשמר כערך ניסיוני).
  היתרון: מטופל אמיתי נותן מעט דגימות לסשן. הסיכון: מודל "תוצאה אחרונה" דטרמיניסטי עלול להטעות כשתוצאות המטופל סטוכסטיות. ב-Model A המעבר בקושי דטרמיניסטי, ולכן התוכן השימושי של המודל הוא בעיקר ה-reward והסיום (`docs/MDP_DESIGN.md` §13, ניתוח).
- **שער הבטיחות** מופעל על הפעולה המוצעת. (עודכן ב-EDU-002) הסוכן לומד מהפעולה **המבוצעת** (D-037, Proposed). האם ללמוד מההצעה במקום זה נשאר פתוח כ-Q-6.

## 6. שחזוריות

כל אקראיות עוברת דרך `np.random.Generator` מפורש ו-seed. בהדגמה: `np.random.default_rng([seed, section])`, כך שכל סעיף הוא זרם עצמאי. אותו seed פעמיים נותן תוצאות זהות, seed אחר לא (סעיף [7] מדפיס `yes` / `no`).
תוצאה מספרית תלויה בגרסת הקוד ובסדר ההגרלות: שינוי בסדר ישנה את כל המספרים.
(עודכן ב-EDU-002) באימון `backend/training/runner.py::make_streams` יוצר שלושה זרמים עצמאיים מ-seed אחד: מטופל, חקירה של הסוכן ותכנון של Dyna-Q (D-038, Proposed). בהערכה כל סשן מקבל מחולל משלו שמפתחו (seed ראשי, משפחה, פרופיל, replicate, סשן): `backend/training/evaluation.py::session_generator`.

## 7. שנים-עשר נושאי האלגוריתם: נוסחאות, קוד ודוגמאות

חדש ב-EDU-002. כל הדוגמאות כאן נבדקות אוטומטית מול הקוד האמיתי ב-`tests/test_learning_examples.py`. הערכים `[SIM]` (תגמול, זמן, פרופיל) אינם קליניים, ו-alpha, gamma ו-epsilon הם `[REQ]` או `[PROP]` ולא אושרו כאופטימליים.

### 7.1 נושא 1: מרחב המצבים ומרחב הפעולות

Model A: מצב הוא שלוש רמות, ופעולה משנה ממד אחד ברמה אחת או שומרת. `backend/rl/spaces.py::StateSpace` מונה את המצבים, ו-`backend/core/actions.py::Action` מגדיר את הפעולות.

```text
|S| = n_a · n_z · n_r = 5 · 3 · 4 = 60          [SIM]
|A| = 7:  KEEP=0, INCREASE_ANGLE=1, DECREASE_ANGLE=2,
          INCREASE_ZONE=3, DECREASE_ZONE=4, INCREASE_REPS=5, DECREASE_REPS=6
```

```python
# source: backend/rl/spaces.py
NUMBER_OF_ACTIONS: int = len(Action)
```

מלכודת שמות (D-024, Proposed): `INCREASE_ZONE` מגדיל את האזור ולכן הופך את התרגיל לקל יותר. מספר הפעולות החוקיות משתנה לפי המצב: 7 בפנים, 4 בפינה (§3).

### 7.2 נושא 2: אינדקס המצב

המצב `(a, z, r)` הופך למספר שלם כדי לשמש כשורה בטבלת Q: `backend/rl/spaces.py::StateSpace.index_of` והפעולה ההפוכה `backend/rl/spaces.py::StateSpace.state_at`. הנוסחה והפירוט ב-§2.

```text
index(a, z, r) = (a * n_z + z) * n_r + r
```

דוגמה (`[SIM]`, עם `(5, 3, 4)`):

- `(2,1,1)` -> 29, כי (2·3 + 1)·4 + 1 = 29.
- `(3,1,1)` -> 41, כי (3·3 + 1)·4 + 1 = 41.
- `(2,2,1)` -> 33, כי (2·3 + 2)·4 + 1 = 33.
- `(4,2,3)` -> 59, המצב האחרון: (4·3 + 2)·4 + 3 = 59.
- `state_at(29)` מחזיר `DifficultyState(2, 1, 1)`: r = 29 mod 4 = 1, z = (29 div 4) mod 3 = 1, a = 29 div 12 = 2.

### 7.3 נושא 3: סמנטיקת המעבר

המעבר מפוצל לשני חלקים (D-022, Proposed): **דטרמיניסטי** לקושי, **סטוכסטי** לתוצאת המטופל. `backend/core/transitions.py::apply_action` מחשב את הקושי הבא, והסימולטור `backend/simulation/patient.py::SyntheticPatient.perform_set` מייצר את התצפית.

```text
s'  = f(s, a_executed)                    דטרמיניסטי
obs ~ Patient(settings_for(s'), latent)   סטוכסטי (סימולטור)
```

```python
# source: backend/core/transitions.py
if not is_valid_action(state, action, config):
    raise InvalidActionError(state, action)
```

**פעולה מוצעת מול מבוצעת:** הסוכן מציע `a_p`, השער מחזיר `a_x`, והמעבר משתמש ב-`a_x`. כשהשער עוקף, `a_x = KEEP` ו-`s' = s`.
דוגמה: `(2,1,1)` עם `INCREASE_ZONE` נותן `(2,2,1)` (אזור 10° -> 15°, התרגיל קל יותר), ו-`INCREASE_ANGLE` נותן `(3,1,1)`. פעולה לא חוקית (למשל `INCREASE_ANGLE` ב-`(4,2,3)`) מעלה `InvalidActionError` ואינה הופכת ל-KEEP (D-025).

### 7.4 נושא 4: חישוב התגמול

הפונקציה `backend/reward/set_reward.py::reward_for_step` מחשבת תגמול סקלרי מהתצפית של הסט שהתקבל (EQ9). `[PROP]` D-034 (Proposed), וכל המשקלות והספים `[SIM]` ולא אושרו (A-6).

```text
s_acc  = A  (0 אם חסר)           s_q = Q  (0 אם חסר)
s_time = 0 אם m = 0, אחרת עם tau = T / m:
         1 אם tau <= 4;  0 אם tau >= 12;  (12 - tau) / (12 - 4) בין לבין     [SIM]
s_comp = m / R
total  = fsum(w_a·s_acc, w_q·s_q, w_t·s_time, w_c·s_comp,
              b אם SESSION_COMPLETED, challenge, -P אם PATIENT_QUIT)
```

```python
# source: backend/reward/set_reward.py
total = math.fsum(
    (accuracy_reward, quality_reward, time_reward, completion_reward, bonus, challenge, -penalty)
)
```

עם `simulation_example_reward_config()`: כל המשקלות 1.0, בונוס 1.0, קנס פרישה P = 5.0, והמונח challenge כבוי.

**דוגמה E1** (5 מתוך 5 חזרות, דיוק 0.8, איכות 0.7, 25 שניות): זמן לחזרה 25 / 5 = 5 שניות, לכן s_time = (12 − 5) / 8 = 0.875, וסך הכל 0.8 + 0.7 + 0.875 + 1.0 = **3.375**. אותה תצפית כשהסשן מושלם (SESSION_COMPLETED): **4.375** (בונוס 1).
**דוגמה E3** (נטישה אחרי 2 חזרות מתוך 5, דיוק 0.5, איכות 0.6, 14 שניות, PATIENT_QUIT): זמן לחזרה 7, s_time = 0.625, s_comp = 0.4, וסך הכל 0.5 + 0.6 + 0.625 + 0.4 − 5 = **-2.875**. אותה תצפית כ-SAFETY_STOP היא 2.125, כי עצירת בטיחות אינה נושאת קנס (הסוכן לא בחר בה).
**הסט האמיתי של `DATA_FLOW.md` §6** (דיוק 0.8, איכות 0.9436487367458664, 16.46 שניות לחמש חזרות): 3.29 שניות לחזרה, s_time = 1, וסך הכל 0.8 + 0.9436487367458664 + 1 + 1 = `3.7436487367458664` (בקירוב 3.7436).

חשוב: התגמול קורא רק שבעה שדות נצפים, ולעולם לא מצב חבוי של הסימולטור. בסימולציה התגמול הגבוה ביותר מופיע בהגדרה הקלה ביותר (easy-bias, `docs/RESEARCH_NOTES.md` §8.4), ולכן תגמול גבוה אינו הוכחה לתועלת.

### 7.5 נושא 5: מבנה טבלת Q

הטבלה היא מערך NumPy בצורה `(n_states, n_actions)` = (60, 7), מאותחל ל-Q0 (ברירת מחדל 0). לצידה `update_counts` ו-`decay_count`. הקוד: `backend/rl/q_learning.py::QLearningAgent` ובתוכו `backend/rl/q_learning.py::QLearningAgent.q_table` (העתק, שינוי בו לא משנה את הסוכן).

```text
Q ∈ R^(60 x 7),   Q[s, a] = Q0  לכל הזוגות בהתחלה
```

```python
# source: backend/rl/q_learning.py
self._q = np.full((n_states, n_actions), config.initial_q, dtype=np.float64)
self._update_counts = np.zeros((n_states, n_actions), dtype=np.int64)
```

כל פעולה ב-`select_action` ו-`td_target` עובדת על **מסכה** בוליאנית באורך 7: True = הפעולה מותרת. הסוכן לא יודע מה הפעולות אומרות, והמסכה נבנית ב-`backend/training/runner.py::selection_mask`. ערך שלא עודכן נשאר בדיוק Q0.

### 7.6 נושא 6: עדכון בלמן (Bellman)

העדכון מזיז את `Q(s,a)` לעבר מטרה `y`. המטרה היא תגמול מיידי ועוד ערך מהוון של המצב הבא, כשהמקסימום נלקח **רק על פעולות מותרות** במצב הבא. הקוד: `backend/rl/q_learning.py::QLearningAgent.td_target` ו-`backend/rl/q_learning.py::QLearningAgent.update`.

```text
y = r                                           terminal
y = r + gamma · max_{a' ∈ M(s')} Q(s', a')      continue או truncated
Q(s,a) <- Q(s,a) + alpha · (y − Q(s,a))
```

```python
# source: backend/rl/q_learning.py
delta = target - old_value  # TD error: delta = y - Q(s, a)
new_value = old_value + self._config.learning_rate * (target - old_value)
```

**דוגמה** (alpha = 0.1 `[REQ]`, gamma = 0.9 `[REQ]`, טבלה מאופסת, מסכות מלאות):

1. `learn(29, 1, 3.375, 41, mask, terminal=False, truncated=False)`: max על שורה 41 הוא 0, y = 3.375, `Q[29,1]` = 0 + 0.1·(3.375 − 0) = **0.3375**.
2. `learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)`: צעד סוף, y = 4.375, `Q[41,2]` = **0.4375**.
3. שוב הצעד הראשון: max על שורה 41 הוא כעת 0.4375, y = 3.375 + 0.9·0.4375 = 3.76875, `Q[29,1]` = 0.3375 + 0.1·(3.76875 − 0.3375) = **0.680625**.
4. ניגוד: אילו הקריאה השלישית הייתה terminal, y = 3.375 ו-`Q[29,1]` = 0.3375 + 0.1·(3.375 − 0.3375) = **0.64125**.

### 7.7 נושא 7: שגיאת הפרש-זמן (TD error)

`delta = y − Q(s,a)` היא הפער בין המטרה לערך הנוכחי. `update` מחזירה אותה (ו-`learn` מתעלמת ממנה). היא מראה כמה "הופתענו": delta גדולה = ערך הנוכחי רחוק מהמטרה, delta שואפת ל-0 = הערך התכנס. הקוד: `backend/rl/q_learning.py::QLearningAgent.update`.

```text
delta = y − Q_old(s,a)           Q_new = Q_old + alpha · delta
```

באותה דוגמה (§7.6): שלושת העדכונים מחזירים delta = 3.375, 4.375 ו-3.43125 (נגזר: 3.76875 − 0.3375). הערך החדש הוא תמיד alpha כפול delta מעל הישן: 0.1·3.43125 = 0.343125, ו-0.3375 + 0.343125 = 0.680625.
alpha שולט בגודל הצעד: עם alpha = 1 הערך קופץ ישר למטרה, ועם alpha קטן הוא מחליק ממוצע של דגימות רועשות.

### 7.8 נושא 8: חקירה epsilon-greedy

בהסתברות epsilon הסוכן חוקר (אחיד בין הפעולות המותרות), אחרת מנצל (ערך Q מרבי). הקוד: `backend/rl/q_learning.py::QLearningAgent.select_action`, הלוח `backend/rl/q_learning.py::EpsilonSchedule.value` ובדיקת ההחלטה הדטרמיניסטית `backend/rl/q_learning.py::QLearningAgent.greedy_action`.

```text
epsilon_k = max(eps_min, eps0 · d^k)        k = מספר הירידות עד כה
```

```python
# source: backend/rl/q_learning.py
row = self._q[state]
best_value = row[mask].max()
best = np.flatnonzero(mask & (row == best_value))
if len(best) == 1:
    return int(best[0])
return int(best[self._rng.integers(len(best))])
```

**סדר הגרלות קבוע:** תמיד `u = rng.random()`. אם `u < epsilon` ההגרלה הבאה אחידה. אחרת בחירת הממקסם, וקורית הגרלה נוספת **רק** בשוויון. בשוויון (למשל טבלה ריקה) הבחירה אקראית כדי שלא תהיה הטיה לאינדקס 0. `greedy_action` לא מגריל כלל ובשוויון מחזיר את האינדקס הנמוך.
**דוגמה:** `EpsilonSchedule(0.9, 0.9999, 0.0)` נותן epsilon 0.9 בהתחלה, ו-0.9·0.9999^300 = `0.8733996700058261` אחרי 300 ירידות (נגזר, מחושב בקוד). הערכים 0.9 ו-0.9999 הם קריאה מפרשת של Tsiakas 2015 (`spec_example_config`), ניסיוניים. הירידה מתבצעת רק אחרי סשן שהושלם בהצלחה (`EpsilonDecayTrigger.SUCCESSFUL_EPISODE`, ברירת המחדל).

### 7.9 נושא 9: המודל הפנימי של Dyna-Q

אחרי כל צעד אמיתי `DynaQAgent` שומר מה נצפה אחרי הזוג `(s,a)`, כדי שאפשר יהיה "לשחזר" את הצעד בתכנון. הקוד: `backend/rl/dyna_q.py::ModelOutcome`, `backend/rl/dyna_q.py::ModelKind` ו-`backend/rl/dyna_q.py::DynaQAgent.model_outcomes`.

```text
Model(s, a) <- (r, s', mask(s'), terminal, truncated)
```

```python
# source: backend/rl/dyna_q.py
reward: float
next_state: int
next_mask: np.ndarray | None  # read-only copy of the mask of s'; None iff terminal
terminal: bool
truncated: bool
```

- `LAST_OBSERVATION` (בסיס): נשמרת התוצאה האחרונה בלבד, כמו "סביבה דטרמיניסטית" ב-Tsiakas. ההטיה: תגמול רועש או דגל terminal אחרון מחליפים את כל ההיסטוריה.
- `ALL_OUTCOMES` (אפשרות): נשמרות כל התוצאות והתכנון בוחר אחת בהסתברות שווה, כלומר ההתפלגות האמפירית (אין לכך מקור ב-`references/`, הרחבה סטנדרטית, `[PROP]`).

תכנון דוגם **אחיד בין זוגות שנצפו**, ולכן לעולם לא נוגע בערך שלא נצפה. אם n = 0, ללא תכנון, הסוכן שווה ל-`QLearningAgent`: `DynaQConfig(planning_steps=0)` נותן אותה טבלה ואותן הגרלות (נבדק).

### 7.10 נושא 10: עדכונים אמיתיים מול מדומים

עדכון **אמיתי** מגיע מאינטראקציה עם המטופל (`learn`, מוסיף ל-`real_steps`). עדכון **מדומה** (תכנון) מגיע מהמודל (`plan`, מוסיף ל-`planning_updates`). שניהם משתמשים באותה פונקציה `update` ובאותם כללי TD. הקוד: `backend/rl/dyna_q.py::DynaQAgent.plan`, `backend/rl/dyna_q.py::DynaQAgent.plan_pair`.

```text
planning_updates = n · real_steps          (n צעדי תכנון לכל צעד אמיתי)
Q − y  <-  (1 − alpha)^k · (Q − y)         k עדכונים על יעד קבוע y
```

```python
# source: backend/rl/dyna_q.py
self._planning_updates += 1
return delta
```

**דוגמה** (n = 1, `LAST_OBSERVATION`, סוכן חדש): `learn(29, 1, 3.375, 41, mask, terminal=False, truncated=False)`. העדכון הישיר נותן 0.3375. הזוג היחיד שנצפה הוא `(29, 1)`, ולכן התכנון מעדכן אותו שוב על היעד 3.375 (שורה 41 עדיין 0): `Q[29,1]` = 0.3375 + 0.1·(3.375 − 0.3375) = **0.64125** = (1 − 0.9²)·3.375. המונים: `planning_updates == 1` ו-`real_steps == 1`.
**מה המשמעות:** עדכון אחד אמיתי הפך לשניים על אותו יעד, והערך קרוב יותר לדגימה האחרונה. עם k עדכונים הפער ליעד קטן ב-(1 − alpha)^k: לפי `docs/RESEARCH_NOTES.md` §10.3, עם alpha = 0.1 ו-n = 100 וזוג יחיד זה 0.9^100 = 2.66e-5, כלומר Q שווה ליעד של הדגימה האחרונה והממוצע על דגימות רועשות אובד (שונות גבוהה יותר).
**ערכי Q לא ניתנים להשוואה:** באותו סעיף של RESEARCH_NOTES (§10.3, הרצה אחת, seed 2026, n = 100) ערכי Q של מצב ההתחלה ב-Dyna-Q היו 36.8 עד 39.2 לעומת 6.4 עד 18.6 ב-Q-Learning, והתשואה המהוונת האמיתית של סשן כ-13.3 בשתיהן. הנקודה הקבועה של מודל ללא אופק היא r̄ / (1 − gamma) = 3.90 / 0.1 = בערך 39.0. זו תצפית תיאורית ולא הערכה: משווים מדיניות לפי הערכה בסביבה האמיתית, לא לפי ערכי Q.

### 7.11 נושא 11: התנהגות במצב terminal

צעד **terminal** מסיים את הסשן בגלל הדינמיקה (סשן שהושלם או נטישת מטופל), ולכן אין ערך עתידי: `y = r`, ואין מסכה (`None`). צעד **truncated** מסיים בגלל כלל חיצוני (עצירת בטיחות), והמצב הבא עדיין בעל ערך, ולכן מבצעים bootstrap. הקוד: `backend/rl/episode.py::TransitionResult.is_terminal`, `backend/rl/episode.py::TransitionResult.is_truncated`, `backend/rl/q_learning.py::QLearningAgent.td_target`.

```text
terminal:   y = r                       truncated:  y = r + gamma · max Q(s', .)
```

```python
# source: backend/rl/episode.py
return self.outcome is StepOutcome.SESSION_COMPLETED or (
    self.termination_reason is TerminationReason.PATIENT_QUIT
)
```

**דוגמה** (ממשיכה את §7.6): אותו צעד `(29, 1, 3.375, 41)` נותן `Q[29,1]` = 0.680625 כשהוא CONTINUE (y = 3.76875), ו-**0.64125** כשהוא terminal (y = 3.375). ההבדל הוא האיבר gamma·max.
**terminal שאינו Markov:** באותו `(s, a)` הצעד הוא CONTINUE בהחלטה מוקדמת ו-SESSION_COMPLETED (עם בונוס) בהחלטה האחרונה, והמצב לא מכיל אינדקס סט. מודל Dyna-Q "תוצאה אחרונה" מנגן מחדש את זו שהגיעה אחרונה (`docs/RESEARCH_NOTES.md` §10.4). זה `[PROP]` ופתוח (Q-16 לגבי truncated, ותיקון דורש אישור).

### 7.12 נושא 12: מגבלות הנחת Markov

Q-Learning מניח ש-`P(s', r | s, a)` תלוי רק במצב ובפעולה. כאן ההנחה מתקיימת רק בקירוב:

```text
P(obs_{t+1} | s_t, a_t)   ≠   P(obs_{t+1} | s_t, a_t, F_t, C_n, t)
F_t = עייפות (חבויה),  C_n = קיבולת הסשן (חבויה, משתנה בין סשנים),  t = אינדקס הסט (לא במצב)
```

- **משתנים חבויים:** עייפות וקיבולת (`backend/simulation/patient.py::LatentSnapshot`) משפיעות על התצפית ולא במצב. Model B (מצב עם פרוקסי עייפות) נועד לתקן זאת, `[עתידי]`, D-008 Proposed וממתין לאישור אקדמי.
- **אין אינדקס סט:** אותו `(s, a)` הוא CONTINUE או terminal לפי המיקום בסשן (§7.11).
- **מדיניות open-loop בתוך סשן:** המדיניות החמדנית תלויה רק במצב, ולכן היא מחזירה אותה סדרת קושי בכל סשן שלא נקטע בנטישה (`backend/training/evaluation.py::greedy_path`). היא לא מגיבה לביצועים בפועל של הסט.
- **מטופל לא סטציונרי:** בפרופילים עם g > 0 (למשל `gradually_improving`) המטופל משתפר בין סשנים, וגם הקיבולת היומית משתנה, ולכן התפלגות התוצאה משתנה לאורך האימון.

התוצאה: תוצאות הסימולציה מתארות התנהגות של האלגוריתם מול מטופל מדומה, ולא תועלת קלינית.
