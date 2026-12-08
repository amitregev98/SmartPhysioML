# DATA_FLOW: איך הנתונים זורמים

מסמך זה מראה איך מצב הופך להגדרות תרגיל, איך פעולה משנה מצב, ואיך מטופל מדומה מייצר תצפית.
הוא כולל שתי דוגמאות מספריות אמיתיות (מעבר ומטופל). הרקע: `SYSTEM_OVERVIEW.md`. הנוסחאות: `ALGORITHM_GUIDE.md`. הקבצים: `CODE_MAP.md`. מסלול הקוד צעד אחר צעד: `CODE_WALKTHROUGH.md`.
(עודכן ב-EDU-002) נוסף §8 עם שבע דיאגרמות DF-1 עד DF-7 (ארכיטקטורה ממומשת ומתוכננת, סשן אימון מלא, עדכון Q-Learning, Dyna-Q, שער הבטיחות והתגמול), ו-D4 עודכן כך שהסוכן הוא סוכן אמיתי.

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד). D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed. כל מספר בדוגמאות הוא `[SIM]`: ערך לסימולציה בלבד, **לא ערך קליני**. הפלטים נכונים לגרסת הקוד הזו ול-seed הזה בלבד (הורצו מחדש ב-EDU-002 ונמצאו זהים). `[מימוש]` = קיים בקוד; `[עתידי]` = לא קיים; `[PROP]` = הצעה הנדסית שלא אושרה.

## תוכן עניינים
1. מצב Model A והגדרות פיזיות
2. D3: מצבים ופעולות
3. D4: זרימת צעד מעבר
4. D5: זרימת נתוני הסימולטור
5. דוגמה מספרית: מעבר
6. דוגמה מספרית: מטופל מדומה
7. Terminal מול truncated
8. שבע דיאגרמות DF (חדש ב-EDU-002)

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
(עודכן ב-EDU-002) הסוכן הוא כעת סוכן אמיתי (`QLearningAgent` או `DynaQAgent`), שמופעל על ידי `backend/training/runner.py::run_episode`. הוא בוחר בתוך מסכה ולומד בסוף כל צעד. הסדר המלא ב-DF-3.

```mermaid
sequenceDiagram
    participant Agent as הסוכן (QLearningAgent)
    participant Gate as SafetyGate.review
    participant Core as apply_action
    participant Patient as SyntheticPatient
    participant Ep as make_transition

    Note over Agent,Patient: סט t הסתיים, המצב s ידוע
    Agent->>Gate: פעולה מוצעת a (בתוך המסכה, בהינתן s)
    Gate-->>Agent: SafetyDecision (executed_action, overridden, reasons)
    Gate->>Core: executed_action
    Core-->>Patient: s' = f(s, executed_action) דרך settings_for
    Patient->>Patient: perform_set(settings של s')
    Patient-->>Ep: SetObservation (האם נטש) וסימון safety_stop
    Ep-->>Agent: TransitionResult (outcome, reason, next_state)
    Note over Ep: עדיפות: safety stop, אחר כך patient quit, אחר כך session completed, אחרת continue
    Note over Agent: אחרי התגמול: learn(s, a_executed, r, s', mask', terminal, truncated)
```

נקודות חשובות:
- פעולה **לא חוקית** (מחוץ לטווח הרמות) לא מוחלפת ב-KEEP: `SafetyGate.review` ו-`apply_action` זורקים `InvalidActionError` (D-025/D-031).
- פעולה חוקית אך לא מותרת מוחלפת ב-`FALLBACK_ACTION = KEEP`, ושתי הפעולות נשמרות ב-`SafetyDecision`.
- `make_transition` מקבל `next_set_number` בין 2 ל-N. אם הסט הבא הוא האחרון והמטופל לא נטש: `SESSION_COMPLETED`.
- (עודכן ב-EDU-002) ב-`run_episode` יש סוכן אמיתי (`[מימוש]`, `[PROP]`, D-035 ו-D-036 Proposed). ההדגמה `experiments/demo_simulation.py` ובדיקות השער עדיין מזינות פעולות ידנית. הסוכן לומד מהפעולה **המבוצעת** (D-037, Proposed), ושאלה Q-6 פתוחה.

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

## 8. שבע דיאגרמות DF `[מימוש]` ו-`[עתידי]`

חדש ב-EDU-002. שבע הדיאגרמות מראות את המערכת כפי שהיא ממומשת היום ואת מה שמתוכנן. **מה שמסומן `future` (קווים מקווקווים) לא קיים בקוד.** הדיאגרמות לא עברו רינדור (אין mermaid-cli, ראה `tests/test_learning_docs.py`): הן נבדקו מבנית בלבד, ומומלץ לפתוח כל אחת בתצוגה מקדימה (VS Code או GitHub) פעם אחת. מסלול הקוד המפורט: `CODE_WALKTHROUGH.md`.

### DF-1: הארכיטקטורה הממומשת היום

כל חץ הוא ייבוא אמיתי בקוד, בכיוון מי שמייבא אל מי שמיובא (נבדק מול ייבואי `backend/` ומול `FORBIDDEN_IMPORTS` ב-`tests/test_package_boundaries.py`).

```mermaid
flowchart TB
    exp["experiments: CLI, ניתוח, SVG"]
    training["training: run_episode, run_training, evaluate_policy, RuleBasedPolicy"]
    rl["rl: StateSpace, QLearningAgent, DynaQAgent, make_transition"]
    safety["safety: SafetyGate, LevelRangeConstraint"]
    simulation["simulation: SyntheticPatient, profiles"]
    reward["reward: reward_for_step, RewardConfig"]
    core["core: DifficultyConfig, Action, apply_action"]

    exp -->|"imports"| training
    training -->|"imports"| rl
    training -->|"imports"| safety
    training -->|"imports"| simulation
    training -->|"imports"| reward
    training -->|"imports"| core
    rl -->|"imports"| core
    safety -->|"imports"| core
    simulation -->|"imports"| core
```

`backend.core` ו-`backend.reward` לא מייבאות דבר מחבילות backend אחרות. `backend.rl`, `backend.safety` ו-`backend.simulation` מייבאות רק את `backend.core`. רק `backend.training` מכירה את כולן, ושום חבילה ב-`backend` לא מייבאת את `backend.training` או את `experiments`. שכבת `experiments` מייבאת גם ישירות מ-`core`, `rl`, `safety`, `simulation` ו-`reward` (לא מצוייר, כדי לא להעמיס). אין בקוד MediaPipe, API, מסד נתונים או frontend `[עתידי]`. ראה `CODE_WALKTHROUGH.md`, השלבים 1 עד 14.

### DF-2: הארכיטקטורה המתוכננת המלאה

DF-1 ועוד מה שעדיין לא קיים. קווים מקווקווים ותיבות `future` = **לא ממומש**, `[עתידי]`. הצורה של כל רכיב עתידי היא הצעה בלבד: אף אחד מהם לא אושר.

```mermaid
flowchart TB
    camera["מצלמה"]:::future
    mediapipe["MediaPipe Pose"]:::future
    motion["ניתוח תנועה ומתאם גאומטריה (D-033, Proposed)"]:::future
    api["API"]:::future
    db["מסד נתונים"]:::future
    frontend["frontend (השותף לפרויקט)"]:::future
    modelb["Model B: מצב עם פרוקסי עייפות (D-008, Proposed)"]:::future
    exp["experiments"]
    training["training"]
    rl["rl"]
    safety["safety"]
    simulation["simulation"]
    reward["reward"]
    core["core"]

    camera -.->|"וידאו"| mediapipe
    mediapipe -.->|"נקודות מפרק"| motion
    motion -.->|"שדות תצפית"| training
    frontend -.->|"בקשות"| api
    api -.-> db
    api -.-> training
    modelb -.->|"מצב מורחב"| rl
    exp --> training
    training --> rl
    training --> safety
    training --> simulation
    training --> reward
    training --> core
    rl --> core
    safety --> core
    simulation --> core

    classDef future stroke-dasharray: 5 5
```

מקרא: קו מלא ותיבה רגילה = ממומש (`[מימוש]`). קו מקווקו ותיבה `future` = מתוכנן ולא קיים (`[עתידי]`). הסימולטור הוא היום מקור התצפיות היחיד: מצלמה עתידית תחליף אותו במקור שמייצר את אותם שדות תצפית (`SessionPatient`, `CODE_WALKTHROUGH.md` שלב 7). חבילת API עתידית תלויה ב-`core` ו-`rl`, ולא להפך (CLAUDE.md §4). כל הצורות העתידיות ממתינות להחלטה ואישור.

### DF-3: סשן סימולציה מלא

`run_training` מריץ סשנים, ו-`run_episode` מריץ סשן אחד: סט 1 בלי החלטה, ואז לכל t = 1..N-1 החלטה אחת ועדכון. `[מימוש]`, `[PROP]` D-036, D-037 (Proposed).

```mermaid
sequenceDiagram
    participant RT as run_training
    participant RE as run_episode
    participant SM as selection_mask
    participant AG as agent
    participant GT as SafetyGate
    participant AA as apply_action
    participant PT as SyntheticPatient
    participant MT as make_transition
    participant RW as reward_for_step

    RT->>RE: episode e
    RE->>PT: start_session
    RE->>PT: perform_set (סט 1, בלי החלטה)
    PT-->>RE: SetResult (נקרא רק observation)
    loop t = 1..N-1
        RE->>SM: מסכה למצב s
        SM-->>RE: mask
        RE->>AG: select_action(state_index, mask)
        AG-->>RE: הצעה a_p
        RE->>GT: review(s, a_p, context)
        GT-->>RE: SafetyDecision (executed)
        RE->>AA: s' = f(s, executed)
        AA-->>RE: next_state
        RE->>PT: perform_set (settings של s')
        PT-->>RE: observation
        RE->>MT: make_transition
        MT-->>RE: TransitionResult
        RE->>RW: reward_for_step(observation, outcome, config)
        RW-->>RE: total
        RE->>AG: learn(s, a_x, r, s', mask', terminal, truncated)
        Note over RE,AG: אם ends_episode אז break, אחרת state = next_state
    end
    RE->>AG: decay_epsilon (אחרי סשן מוצלח)
    RE-->>RT: EpisodeLog
```

הסוכן לא מקבל מטופל, שער או תצפית: רק מספרים שלמים, תגמול ומסכות. אין כאן MediaPipe, וה-API וה-frontend `[עתידי]`. השלבים בפירוט: `CODE_WALKTHROUGH.md` שלבים 3 עד 14.

### DF-4: זרימת עדכון Q-Learning

`QLearningAgent.learn` קוראת ל-`update`, ש-`td_target` מזינה. `[מימוש]`, `[PROP]` D-035 (Proposed), `[SIM]`.

```mermaid
flowchart TB
    IN["קלט: s, a_x, r, s', next_mask, terminal, truncated"]
    CHK{"terminal ?"}
    T["y = r"]
    NM{"next_mask קיים ?"}
    ERR["ValueError: next_mask חובה כשאין terminal"]
    MX["V = max Q(s', a') על הפעולות במסכה"]
    Y["y = r + gamma * V (גם ב-truncated)"]
    UPD["update: delta = y - Q(s,a), ואז Q(s,a) += alpha * delta"]
    CNT["learn: update_counts[s,a] += 1 ו-real_steps += 1"]

    IN --> CHK
    CHK -->|"כן"| T
    CHK -->|"לא"| NM
    NM -->|"לא"| ERR
    NM -->|"כן"| MX
    MX --> Y
    T --> UPD
    Y --> UPD
    UPD --> CNT
```

התכנון של Dyna-Q (DF-5) קורא ל-`update` ישירות, ולכן **לא** מגדיל את המונים של `learn`. מספרים לדוגמה: `ALGORITHM_GUIDE.md` §7.6, ו-`CODE_WALKTHROUGH.md` שלב 10.

### DF-5: Dyna-Q, עדכון ישיר ותכנון

`DynaQAgent.learn` דורס את `learn` של Q-Learning. `[מימוש]`, `[PROP]` D-039 (Proposed), מספר צעדי התכנון n הוא ערך ניסיוני.

```mermaid
flowchart TB
    L["learn(s, a, r, s', mask', terminal, truncated)"]
    D["1. עדכון ישיר: QLearningAgent.learn"]
    M{"2. עדכון המודל לפי model_kind"}
    LAST["LAST_OBSERVATION: model[s,a] = [outcome]"]
    ALL["ALL_OUTCOMES: model[s,a].append(outcome)"]
    P["3. plan(n): n פעמים"]
    S["pair = observed_pairs[planning_rng.integers(...)]"]
    PP["plan_pair: שולף outcome, ב-ALL_OUTCOMES עם הגרלה נוספת"]
    U["update: אותו עדכון TD, planning_updates += 1"]

    L --> D --> M
    M -->|"LAST"| LAST
    M -->|"ALL"| ALL
    LAST --> P
    ALL --> P
    P --> S --> PP --> U
    U -->|"חזרה עד n פעמים"| S
```

התכנון דוגם רק זוגות שנצפו, ולכן ערך שלא נצפה נשאר Q0. עם n = 0 לא מתבצע תכנון והסוכן שווה ל-`QLearningAgent`. המחולל של התכנון נפרד ממחולל החקירה. `CODE_WALKTHROUGH.md` שלבים 11 ו-12, ו-`ALGORITHM_GUIDE.md` §7.9 ו-§7.10.

### DF-6: זרימת עקיפת בטיחות

השער בלתי תלוי בסוכן והמילה האחרונה שלו. `[מימוש]`, `[SIM]` (האילוץ לדוגמה אינו גבול קליני), D-025, D-031, D-037 (Proposed).

```mermaid
flowchart TB
    P["הצעה a_p מהסוכן"]
    V{"is_valid_action ?"}
    ERR["InvalidActionError: באג בסוכן, לא מוחלף ב-KEEP"]
    C{"a_p בקבוצה המותרת של כל אילוץ ?"}
    EX["executed = a_p"]
    FB["executed = KEEP (FALLBACK_ACTION), reasons = שמות האילוצים שדחו"]
    NS["s' = f(s, executed)"]
    LR["הסוכן לומד מ-executed (D-037, Proposed), a_p נרשמת בלבד"]

    P --> V
    V -->|"לא"| ERR
    V -->|"כן"| C
    C -->|"כן"| EX
    C -->|"לא"| FB
    EX --> NS
    FB --> NS
    NS --> LR
```

עם `MaskMode.PERMITTED` (ברירת המחדל) הסוכן בוחר רק בתוך הקבוצה המותרת, ולכן העקיפות הן 0. עם `MaskMode.VALID` הסוכן עשוי להציע פעולה לא מותרת והשער יחליף אותה ב-KEEP (שאלה Q-6, פתוחה). `CODE_WALKTHROUGH.md` שלבים 3 ו-5.

### DF-7: זרימת חישוב התגמול

`reward_for_step` קוראת שבעה שדות נצפים ולעולם לא מצב חבוי. `[מימוש]`, `[PROP]` D-034 (Proposed), כל המשקלות והספים `[SIM]`.

```mermaid
flowchart TB
    OBS["observation: שבעה שדות נצפים"]
    VAL{"ולידציה: טיפוסים, טווחים, עקביות עם outcome"}
    ERR["InvalidObservationError או TypeError"]
    SC["ציונים s_acc, s_q, s_time, s_comp, חסר = 0 ונרשם ב-missing"]
    W["הכפלה במשקלות w_a, w_q, w_t, w_c"]
    OUTC{"outcome"}
    BON["SESSION_COMPLETED: מוסיפים בונוס b"]
    PEN["PATIENT_QUIT: מחסירים קנס P"]
    NONE["CONTINUE או SAFETY_STOP: בלי בונוס ובלי קנס"]
    CH["challenge: כבוי כברירת מחדל"]
    SUM["total = fsum(...) ואז RewardBreakdown"]

    OBS --> VAL
    VAL -->|"לא תקין"| ERR
    VAL -->|"תקין"| SC
    SC --> W
    W --> OUTC
    OUTC --> BON
    OUTC --> PEN
    OUTC --> NONE
    BON --> CH
    PEN --> CH
    NONE --> CH
    CH --> SUM
```

נתון חסר נותן 0 ולא נחתך, ונתון פגום מעלה שגיאה כדי לא לשחית את הלמידה בשקט. התגמול לא מתיר ולא אוסר פעולה: לשער הבטיחות המילה האחרונה. מספרים לדוגמה: `ALGORITHM_GUIDE.md` §7.4 ו-`CODE_WALKTHROUGH.md` שלב 9.
