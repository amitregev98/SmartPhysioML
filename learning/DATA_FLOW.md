# DATA_FLOW: איך הנתונים זורמים

מסמך זה מראה איך מצב הופך להגדרות תרגיל, איך פעולה משנה מצב, ואיך מטופל מדומה מייצר תצפית.
הוא כולל שתי דוגמאות מספריות אמיתיות (מעבר ומטופל). הרקע: `SYSTEM_OVERVIEW.md`. הנוסחאות: `ALGORITHM_GUIDE.md`. הקבצים: `CODE_MAP.md`.

> כל מספר בדוגמאות הוא `[SIM]`: ערך לסימולציה בלבד, **לא ערך קליני**. הפלטים נכונים לגרסת הקוד הזו ול-seed הזה בלבד.

## תוכן עניינים
1. מצב Model A והגדרות פיזיות
2. D3: מצבים ופעולות
3. D4: זרימת צעד מעבר
4. D5: זרימת נתוני הסימולטור
5. דוגמה מספרית: מעבר
6. דוגמה מספרית: מטופל מדומה
7. Terminal מול truncated

## 1. מצב Model A והגדרות פיזיות `[מימוש]`

מצב = שלוש **רמות** (מספרים שלמים): `(target_angle_level, target_zone_level, repetitions_level)`, הסוג `DifficultyState`.
רמה לא נושאת ערך פיזי. הערך הפיזי נמצא רק ב-`DifficultyConfig`, שממיר מצב ל-`ExerciseSettings` (זווית ביעד, סבילות אזור, מספר חזרות) דרך `settings_for(state)`.
כך אפשר להחליף ערכים (למשל לערכים קליניים בעתיד) בלי לגעת בלוגיקה.
ההגדרה לדוגמה `simulation_example_config()` היא `[SIM]`: זוויות (30, 60, 90, 120, 150), סבילויות (5, 10, 15), חזרות (3, 5, 7, 10).
ספירת רמות (5, 3, 4), לכן 5·3·4 = **60 מצבים** ו-**7 פעולות**.

## 2. דיאגרמה D3: מצבים ופעולות

המעבר דטרמיניסטי: `s' = f(s, a)` (D-022, Proposed). כל פעולה משנה ממד אחד ברמה אחת, או שומרת.
**מלכודת שמות (D-024, Proposed):** שם הפעולה מתייחס לכמות הפיזית, לא לקושי. `INCREASE_ZONE` מגדיל את האזור ולכן הופך את התרגיל **לקל** יותר.

```mermaid
flowchart LR
    S["s = (2,1,1)<br/>אינדקס 29<br/>90° / 10° / 5 חזרות"]
    A1["(3,1,1)<br/>אינדקס 41<br/>120° / 10° / 5"]
    A2["(1,1,1)<br/>DECREASE_ANGLE"]
    Z1["(2,2,1)<br/>אינדקס 33<br/>90° / 15° / 5"]
    Z2["(2,0,1)<br/>DECREASE_ZONE"]
    R1["(2,1,2)<br/>INCREASE_REPS"]
    R2["(2,1,0)<br/>DECREASE_REPS"]

    S -->|"INCREASE_ANGLE: קשה יותר (+1)"| A1
    S -->|"DECREASE_ANGLE: קל יותר (-1)"| A2
    S -->|"INCREASE_ZONE: קל יותר (-1) !"| Z1
    S -->|"DECREASE_ZONE: קשה יותר (+1)"| Z2
    S -->|"INCREASE_REPS: קשה יותר (+1)"| R1
    S -->|"DECREASE_REPS: קל יותר (-1)"| R2
    S -->|"KEEP: אותו מצב (0)"| S
```

כיוון הקושי לכל ממד (`HARDER_DIRECTION`, `difficulty_direction`):

| ממד | רמה גבוהה יותר | כיוון |
|-----|-----------------|-------|
| זווית יעד | קשה יותר | +1 |
| גודל אזור (סבילות) | **קל יותר** | -1 |
| חזרות | קשה יותר | +1 |

המונוטוניות הזו דורשת אישור קליני (Spec §4.4.4).

**רשת 60 המצבים:** האינדקס הוא row-major: זווית הכי איטית, חזרות הכי מהירה (ראה `ALGORITHM_GUIDE.md` §2).
בקצוות לא כל הפעולות חוקיות: ההדגמה מדפיסה שיש 6 מצבים עם 7 פעולות חוקיות, 22 עם 6, 24 עם 5 ו-8 עם 4 (פינות).

## 3. דיאגרמה D4: זרימת צעד מעבר

סדר הזמנים לפי `backend/rl/episode.py` (הצעה, D-030 Proposed): סט 1 משוחק בקושי ההתחלתי **בלי החלטה**.
בסוף סט t (t = 1..N-1) הסוכן מציע פעולה. אחרי סט N אין החלטה.

```mermaid
sequenceDiagram
    participant Agent as סוכן עתידי
    participant Gate as SafetyGate.review
    participant Core as apply_action
    participant Patient as SyntheticPatient
    participant Ep as make_transition

    Note over Agent,Patient: סט t הסתיים, המצב s ידוע
    Agent->>Gate: פעולה מוצעת a (בהינתן s)
    Gate-->>Agent: SafetyDecision (executed_action, overridden, reasons)
    Gate->>Core: executed_action
    Core-->>Patient: s' = f(s, executed_action) דרך settings_for
    Patient->>Patient: perform_set(settings של s')
    Patient-->>Ep: SetObservation (האם נטש) וסימון safety_stop
    Ep-->>Agent: TransitionResult (outcome, reason, next_state)
    Note over Ep: עדיפות: safety stop, אחר כך patient quit, אחר כך session completed, אחרת continue
```

נקודות חשובות:
- פעולה **לא חוקית** (מחוץ לטווח הרמות) לא מוחלפת ב-KEEP: `SafetyGate.review` ו-`apply_action` זורקים `InvalidActionError` (D-025/D-031).
- פעולה חוקית אך לא מותרת מוחלפת ב-`FALLBACK_ACTION = KEEP`, ושתי הפעולות נשמרות ב-`SafetyDecision`.
- `make_transition` מקבל `next_set_number` בין 2 ל-N. אם הסט הבא הוא האחרון והמטופל לא נטש: `SESSION_COMPLETED`.
- בשלב הזה אין סוכן: ההדגמה והבדיקות מזינות פעולות ידנית.

## 4. דיאגרמה D5: זרימת נתוני הסימולטור

```mermaid
flowchart TB
    P["PatientProfile<br/>פרמטרים חבויים [SIM]"]
    G["np.random.Generator<br/>(seed)"]
    SS["start_session<br/>מגריל delta_n ומחשב C_n, F=0"]
    PS["perform_set(ExerciseSettings)"]
    subgraph REP["לכל חזרה k"]
        direction TB
        D["הגרלות בסדר קבוע: u, z_e, z_q, z_t"]
        ST["A_k, d_k, strain s_k"]
        Q{"u < p_k ?"}
        OUT["נטישה: הסט נגמר, הסשן נגמר"]
        M["aim, reached e_k, err_k, hit_k<br/>q_k, t_k, עדכון עייפות F"]
        D --> ST --> Q
        Q -->|"כן"| OUT
        Q -->|"לא"| M
    end
    OBS["SetObservation<br/>נצפה, חלק מהמידע שמצלמה יכלה לראות"]
    LAT["LatentSnapshot<br/>חבוי, לא ב-Model A"]

    P --> SS
    G --> SS
    SS --> PS
    G --> D
    PS --> REP
    M --> OBS
    OUT --> OBS
    M --> LAT
    OUT --> LAT
```

ההפרדה בין `SetObservation` (נצפה) ל-`LatentSnapshot` (חבוי, כולל עייפות וקיבולת) היא מכוונת: Model A לא רואה עייפות (ראה `DESIGN_DECISIONS.md`).

## 5. דוגמה מספרית: מעבר `[מימוש]`

הגדרה `[SIM]`: `simulation_example_config()`, |S| = 60, |A| = 7. הכל מאומת מול הקוד (פלט ההדגמה, סעיפים [2] ו-[3], ובדיקה נפרדת).

**מצב התחלתי** `s = (2,1,1)`:
- אינדקס = (2·3 + 1)·4 + 1 = **29** (`StateSpace.index_of`). הפוך: r = 29 mod 4 = 1; z = (29 div 4) mod 3 = 7 mod 3 = 1; a = 29 div 12 = 2.
- הגדרות פיזיות: **90°**, סבילות **10°**, **5** חזרות.
- פעולות חוקיות: **כל 7** (כל הרמות פנימיות: a=2 ב-0..4, z=1 ב-0..2, r=1 ב-0..3).

**`INCREASE_ANGLE`**: `(2,1,1)` -> `(3,1,1)`. אינדקס (3·3 + 1)·4 + 1 = **41**. הגדרות: 120° / 10° / 5. `difficulty_direction` = +1 (קשה יותר).

**`INCREASE_ZONE`** (ניגוד): `(2,1,1)` -> `(2,2,1)`. אינדקס (2·3 + 2)·4 + 1 = **33**. הגדרות: 90° / 15° / 5. `difficulty_direction` = -1 (קל יותר). זו מלכודת השמות.

**פעולה לא חוקית בקצה:** `(4,2,3)` הוא המצב האחרון, אינדקס (4·3 + 2)·4 + 3 = **59**.
`INCREASE_ANGLE` ייתן רמה 5 > 4, לכן `is_valid_action` מחזיר False ו-`apply_action` זורק `InvalidActionError` (לא KEEP).
הפעולות החוקיות שם: KEEP, DECREASE_ANGLE, DECREASE_ZONE, DECREASE_REPS.

**עקיפת בטיחות** `[SIM]`: `LevelRangeConstraint(lowest=(0,1,0), highest=(3,2,2))` (שם `"level_range"`), הקשר `SafetyContext(completed_sets=1)`, הצעה `INCREASE_ANGLE`:

| מצב | ההצעה חוקית? | בטווח אחרי הפעולה? | תוצאת השער |
|-----|--------------|--------------------|-------------|
| `(3,1,1)` (אינדקס 41) | כן (4 <= 4) | לא: רמת זווית 4 > 3, מרחק 1 > 0 | `executed_action=KEEP`, `overridden=True`, `reasons=("level_range",)` |
| `(2,1,1)` | כן | כן: רמת זווית 3 בטווח | מבוצעת `INCREASE_ANGLE` ללא שינוי |

כלל המרחק לטווח מוסבר ב-`ALGORITHM_GUIDE.md` §3. פלט ההדגמה תואם: `(3, 1, 1) proposed INCREASE_ANGLE -> executed KEEP (overridden: level_range)`.

## 6. דוגמה מספרית: מטופל מדומה `[מימוש]`

**קלט** `[SIM]`: פרופיל `intermediate` (A0=110, sigma=5, phi=0.02, rho=0.5, kappa=0.2, nu=1, g=0, sigma_day=0.03, T0=3, sigma_T=0.1, sigma_q=0.05, s*=0.5, lam=0.2).
מצב `(2,1,1)` -> θ=90, τ=10, R=5. מחולל: `np.random.default_rng([2026, 5])` (כמו סעיף [5] בהדגמה).

**איך להריץ**: `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026` (סעיף [5]), או קטע קצר מהשורש:

```python
import numpy as np
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile

config = simulation_example_config()
patient = SyntheticPatient(get_profile("intermediate"), np.random.default_rng([2026, 5]))
patient.start_session()
result = patient.perform_set(config.settings_for(DifficultyState(2, 1, 1)))
print(result.latent)
print(result.observation)
```

להרצה (PowerShell, מהשורש): `$env:PYTHONPATH="."` ואז `.venv\Scripts\python.exe script.py`. (ב-Bash: `PYTHONPATH=. .venv/Scripts/python.exe script.py`.)

**פלט אמיתי** (הורץ בפועל):

```text
LatentSnapshot(session_index=0, set_index=1, session_capacity_deg=108.62345285171932, fatigue_start=0.0, fatigue_end=0.08341163201085883)
SetObservation(required_repetitions=5, completed_repetitions=5, completed=True, early_termination=False, target_accuracy=0.8, mean_target_error_deg=4.194191678047844, movement_quality=0.9436487367458664, completion_time_s=16.46266181061393)
```

ההדגמה מדפיסה את אותו סט, מעוגל: `1  5/5  0.80  0.94  16.46  False  0.000 -> 0.083`. שלושת הסטים בהדגמה: `5/5, 0.80, 0.94, 16.46`; `5/5, 0.80, 0.93, 15.59`; `5/5, 1.00, 0.93, 17.19`. עייפות: `0.000->0.083`, `0.042->0.126`, `0.063->0.147` (הערך 0.042 הוא חצי מ-0.083, בגלל `rho=0.5`).

**מעקב סימבולי של סט 1 ליד המספרים האמיתיים** (נוסחאות מלאות: `ALGORITHM_GUIDE.md` §4):

| גודל | נוסחה | ערך |
|------|--------|------|
| קיבולת הסשן | C_0 = 110·exp(0.03·delta_0) | **108.62** (הערך המודפס; delta_0 ≈ -0.42, נגזר ולא מודפס) |
| עייפות לפני חזרה 1 | F = 0 | 0 |
| קיבולת אפקטיבית | A = C_0·(1 − κF) = C_0 | 108.62 |
| דרישה יחסית | d = θ / A = 90 / 108.62 | ≈ 0.83 (< 1, אין דרישה מעבר ליכולת) |
| מאמץ (strain) | s = max(0, d−1) + F | 0 |
| הסתברות נטישה | p = min(1, 0.2·max(0, s − 0.5)) | 0, אין נטישה |
| כוונה | aim = min(θ, A) | 90 |
| זווית שהושגה | e = aim + σ(1+νF)·z_e | 90 + 5·z_e (הרעש מייצר את הסטייה) |
| פגיעה באזור | hit ⇔ \|e − θ\| ≤ τ | \|z_e\|·5 ≤ 10 בקירוב, בחזרה 1 |
| איכות | q = clip(exp(−s) + σ_q·z_q, 0, 1) | ≈ exp(0)=1 עם רעש 0.05 |
| זמן חזרה | t = T0·max(1,d)·(1+F)·exp(σ_T·z_t) | ≈ 3 שניות כפול רעש |
| עייפות אחרי | F ← min(1, F + φ·d) | עולה ב-≈ 0.02·0.83 לחזרה |

**תוצאה:** 5 מתוך 5 חזרות. דיוק 0.8 (4 פגיעות מ-5), שגיאה ממוצעת 4.19°, איכות 0.944, זמן כולל 16.46 שניות, עייפות 0 -> 0.0834.
קיבולת ה-8 סשנים מודפסת בהדגמה: `gradually_improving 66.8 73.1 83.5 ...` ו-`variable 86.8 96.8 136.3 ...`.

> **אזהרה:** המספרים נכונים ל-seed 2026, לקטע המדויק הזה ולגרסת הקוד הזו. seed אחר או שינוי בסדר ההגרלות ייתנו מספרים אחרים.
> הפרופיל והערכים הם `[SIM]` ולא נתוני מטופל אמיתי.

## 7. Terminal מול truncated `[מימוש]` (הצעה Proposed, שאלה Q-16)

| outcome | reason | terminal | truncated |
|---------|--------|----------|-----------|
| CONTINUE | אין | לא | לא |
| SESSION_COMPLETED | אין | כן | לא |
| EARLY_TERMINATION | PATIENT_QUIT | כן | לא |
| EARLY_TERMINATION | SAFETY_STOP | לא | כן |

**Terminal** = אל תעשה bootstrap מ-`next_state`. **Truncated** = הפרק נגמר אך ערך `next_state` עדיין בעל משמעות, כי העצירה נכפתה על ידי השכבה העצמאית ולא על ידי דינמיקת המטופל שהסוכן לומד.
נימוק ודילמה: `DESIGN_DECISIONS.md` §D-030. זו הצעה פתוחה ליועץ (שאלה A-5).
