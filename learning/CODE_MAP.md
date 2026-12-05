# CODE_MAP: איפה כל דבר

מפת הקוד: עץ קבצים, כרטיס לכל מודול (קבצים, קלט, עיבוד, פלט, קשרים, בדיקות, מגבלות), מפת בדיקות ומגבלות ידועות.
**למה** נבחרה מימוש מסוים ומהן החלופות: `DESIGN_DECISIONS.md`. הנוסחאות: `ALGORITHM_GUIDE.md`. התמונה הכללית: `SYSTEM_OVERVIEW.md`.

> כל המודולים כאן `[מימוש]`. ערכי קושי ופרמטרי מטופל הם `[SIM]` (לא קליניים). הצעות D-020..D-032 הן Proposed.

## תוכן עניינים
1. עץ קבצים
2. כרטיסי מודולים
3. מפת בדיקות
4. מגבלות ידועות

## 1. עץ קבצים

```text
backend/
  core/                      תלות: אין (דומיין בלבד)
    difficulty.py            Dimension, DifficultyState, ExerciseSettings, DifficultyConfig, simulation_example_config
    actions.py               Action (7 פעולות), action_effect, difficulty_direction, ensure_action
    transitions.py           is_valid_action, valid_actions, apply_action, InvalidActionError
  rl/                        תלות: core
    spaces.py                StateSpace, action_index, action_at, NUMBER_OF_ACTIONS
    episode.py               StepOutcome, TerminationReason, TransitionResult, make_transition
  safety/                    תלות: core
    constraints.py           SafetyContext, SafetyConstraint (Protocol), LevelRangeConstraint
    gate.py                  SafetyGate, SafetyDecision, FALLBACK_ACTION, SafetyConfigurationError
  simulation/                תלות: core (+ numpy)
    profiles.py              PatientProfile, get_profile, all_profiles, PROFILE_NAMES
    patient.py               SyntheticPatient, SetObservation, LatentSnapshot, SetResult
experiments/
  demo_simulation.py         הדגמה ב-CLI, סעיפים [1]..[7]
tests/                       ראה §3
  review/                    בדיקות עצמאיות של ה-Reviewer
learning/                    חומר הלימוד הזה
docs/                        MDP_DESIGN, RESEARCH_NOTES, DECISIONS, ROADMAP, ADVISOR_QUESTIONS
```

## 2. כרטיסי מודולים

### 2.1 `core/difficulty.py`
| שורה | תוכן |
|------|------|
| קבצים ומחלקות | `Dimension`, `DifficultyState` (frozen, מסודר), `ExerciseSettings`, `DifficultyConfig`, `simulation_example_config()`, `HARDER_DIRECTION` |
| קלט | שלוש רמות שלמות; ב-config: שלוש סדרות עולות ממש של ערכים פיזיים |
| עיבוד | ולידציה (סוגים, חיוביות, סדר עולה), `validate_state`, `settings_for(state)` ממיר רמות לערכים פיזיים |
| פלט | `ExerciseSettings(target_angle_deg, target_zone_tolerance_deg, required_repetitions)` |
| קשרים | מיובא על ידי כל שאר החבילות; הוא עצמו לא מייבא כלום מהפרויקט |
| בדיקות | `tests/test_difficulty.py` |
| מגבלות | המשמעות של "זווית יעד" לא הוגדרה (Q-11); הערכים `[SIM]`; מונוטוניות הקושי דורשת אישור קליני |

### 2.2 `core/actions.py`
| שורה | תוכן |
|------|------|
| קבצים | `Action` (Enum רגיל, ערכים 0..6), `action_effect(action)` -> (ממד, ±1) או None, `difficulty_direction(action)` -> +1/-1/0, `ensure_action` |
| קלט | חבר של `Action` (כל דבר אחר: `TypeError`) |
| עיבוד | טבלה קבועה פעולה -> (ממד, שינוי רמה); כיוון קושי = שינוי רמה × `HARDER_DIRECTION` |
| פלט | השפעת הפעולה וכיוון הקושי |
| קשרים | `transitions`, `spaces`, `constraints`, `gate`, `episode` |
| בדיקות | `tests/test_actions.py` |
| מגבלות | מלכודת השמות D-024 (`INCREASE_ZONE` = קל יותר) |

### 2.3 `core/transitions.py`
| שורה | תוכן |
|------|------|
| קבצים | `is_valid_action`, `valid_actions`, `apply_action`, `InvalidActionError` |
| קלט | `DifficultyState`, `Action`, `DifficultyConfig` |
| עיבוד | חוקי אם כל רמה נשארת ב-0..n-1; KEEP תמיד חוקי; `apply_action` מחשב `f(s, a)` |
| פלט | המצב הבא, או `InvalidActionError` (לא KEEP שקט, D-025) |
| קשרים | `episode`, `gate`, `constraints` |
| בדיקות | `tests/test_transitions.py` |
| מגבלות | רק החלק הדטרמיניסטי. התוצאה אצל המטופל נמצאת ב-`simulation` |

### 2.4 `rl/spaces.py`
| שורה | תוכן |
|------|------|
| קבצים | `StateSpace` (`size`, `shape`, `index_of`, `state_at`, איטרציה), `action_index`, `action_at`, `NUMBER_OF_ACTIONS` |
| קלט | `DifficultyConfig` (בבנייה), מצב או אינדקס |
| עיבוד | אינדקס row-major: `(a·n_zone + z)·n_reps + r` |
| פלט | אינדקס שלם למצב (שורת טבלת Q) ולפעולה (עמודה), ההפכי |
| קשרים | יאוכלס על ידי טבלת Q בעתיד; כרגע רק ההדגמה והבדיקות |
| בדיקות | `tests/test_spaces.py` |
| מגבלות | אין טבלת Q ואין אלגוריתם `[עתידי]` |

### 2.5 `rl/episode.py`
| שורה | תוכן |
|------|------|
| קבצים | `StepOutcome`, `TerminationReason`, `TransitionResult` (`is_terminal`, `is_truncated`, `ends_episode`), `make_transition` |
| קלט | מצב, פעולה שבוצעה, config, `next_set_number`, `sets_per_session`, שני דגלי bool (`patient_stopped_early`, `safety_stop`) |
| עיבוד | מחשב `next_state` ומסווג לפי עדיפות: safety stop, patient quit, session completed, continue |
| פלט | `TransitionResult` |
| קשרים | משתמש ב-`core`; לא מכיר את הסימולטור (הדגלים מועברים מבחוץ) |
| בדיקות | `tests/test_episode.py` |
| מגבלות | הסמנטיקה (terminal/truncated) היא הצעה, Q-16; אין עדיין reward |

### 2.6 `safety/constraints.py` ו-`safety/gate.py`
| שורה | תוכן |
|------|------|
| קבצים | `SafetyContext(completed_sets)`, `SafetyConstraint` (Protocol: `name`, `permitted_actions`), `LevelRangeConstraint`, `SafetyGate` (`permitted_actions`, `review`), `SafetyDecision`, `FALLBACK_ACTION`, `SafetyConfigurationError` |
| קלט | מצב, הצעת הפעולה, `SafetyContext` |
| עיבוד | המותר = (פעולות חוקיות) ∩ (המותר של כל אילוץ). הצעה חוקית אך אסורה מוחלפת ב-KEEP |
| פלט | `SafetyDecision(proposed_action, executed_action, overridden, reasons)` |
| קשרים | תלוי רק ב-`core`. לא מכיר את הסוכן |
| בדיקות | `tests/test_safety.py` |
| מגבלות | `[SIM]` בלבד; אין קלט כאב/עייפות (דורש אישור קליני); אי אפשר לאלץ הקלה או לעצור סשן (Q-7); אילוץ חייב לאפשר KEEP |

### 2.7 `simulation/profiles.py`
| שורה | תוכן |
|------|------|
| קבצים | `PatientProfile` (13 פרמטרים חבויים), `get_profile(name)`, `all_profiles()`, `PROFILE_NAMES` |
| קלט | שם פרופיל. שמות: `limited`, `intermediate`, `advanced`, `fatigue_sensitive`, `gradually_improving`, `variable` |
| עיבוד | ולידציה של טווחים; הפרופילים נגזרים מטבלת ברירות מחדל משותפת |
| פלט | `PatientProfile` (frozen) |
| קשרים | מיובא על ידי `patient.py` וההדגמה |
| בדיקות | `tests/test_patient_profiles.py` |
| מגבלות | **כל הערכים `[SIM]`**; השמות נשמעים קליניים אך הם לא מודלים של מטופלים |

### 2.8 `simulation/patient.py`
| שורה | תוכן |
|------|------|
| קבצים | `SyntheticPatient` (`start_session`, `perform_set`), `SetObservation`, `LatentSnapshot`, `SetResult` |
| קלט | `PatientProfile`, `np.random.Generator`, `ExerciseSettings` (ערכים פיזיים, לא רמות ולא פעולות) |
| עיבוד | קיבולת מול דרישה, עייפות, רעש, בדיקת נטישה, בסדר הגרלות קבוע (`ALGORITHM_GUIDE.md` §4) |
| פלט | `SetResult`: הגדרות + `SetObservation` (נצפה) + `LatentSnapshot` (חבוי) |
| קשרים | תלוי רק ב-`core` ו-NumPy. אסור לו לייבא `rl`/`safety` |
| בדיקות | `tests/test_simulated_patient.py`, `tests/review/test_dev004_independent.py` |
| מגבלות | ראה §4 |

### 2.9 `experiments/demo_simulation.py`
| שורה | תוכן |
|------|------|
| סעיפים | [1] הגדרת קושי; [2] מצבים ופעולות חוקיות; [3] מעברים, שער, תוצאות episode; [4] פרופילים; [5] מעקב סשן; [6] תצורות קבועות × פרופילים; [7] שחזוריות |
| קלט | `--seed` (ברירת מחדל 2026), `--sets` (דגימות לתא בסעיף [6], ברירת מחדל 200) |
| עיבוד | `np.random.default_rng([seed, section])` לכל סעיף, כך שסעיפים לא משפיעים זה על זה |
| פלט | טקסט ל-stdout. לא כותב לדיסק |
| קשרים | מייבא את `core`, `rl`, `safety`, `simulation` |
| בדיקות | `tests/test_demo_simulation.py` |
| מגבלות | אין סוכן ואין reward; תצורות קבועות בלבד |

## 3. מפת בדיקות

הפקודה: `.venv\Scripts\python.exe -m pytest`. המספר בטבלה הוא מספר פונקציות `test_`; פרמטריזציה מגדילה את סך הבדיקות (855 בזמן הכתיבה).

| קובץ | מודול | מה נבדק |
|------|-------|---------|
| `tests/test_difficulty.py` (22) | `core.difficulty` | ולידציה, סדר, `settings_for`, גבולות |
| `tests/test_actions.py` (8) | `core.actions` | 7 פעולות, כיוון קושי, `ensure_action` |
| `tests/test_transitions.py` (10) | `core.transitions` | חוקיות בפינות, `InvalidActionError` (אף פעם לא KEEP שקט), נוסחת מספר הפעולות החוקיות, עלייה ואז ירידה חוזרות להתחלה |
| `tests/test_spaces.py` (8) | `rl.spaces` | אינדקס חד-חד-ערכי והפוך, סדר לקסיקוגרפי, שגיאות טווח וסוג |
| `tests/test_episode.py` (7) | `rl.episode` | טבלת terminal/truncated, עדיפות |
| `tests/test_safety.py` (18) | `safety` | חיתוך אילוצים, fallback, fail-closed, גבולות הטווח |
| `tests/test_patient_profiles.py` (13) | `simulation.profiles` | ולידציה, ששת הפרופילים |
| `tests/test_simulated_patient.py` (19) | `simulation.patient` | אינוריאנטים, חישוב ביד של סט אחד, סדר הגרלות, תכונות P-1..P-4 (CRN), עייפות והתאוששות, שיפור אקסוגני, שחזוריות |
| `tests/test_demo_simulation.py` (4) | `experiments` | ההדגמה רצה ושחזורית |
| `tests/test_package_boundaries.py` (3) | כל החבילות | ייבוא אסור (ניתוח `ast`) |
| `tests/test_smoke.py` (5) | `backend` | גרסת Python, NumPy, ייבוא, `rl` בלי ספריות אסורות |
| `tests/test_workflow_infrastructure.py` (55) | תשתית הפיתוח | הוק בעלות קבצים, הגדרות סוכנים (לא קשור ל-MDP) |
| `tests/review/test_dev00{2,3,4}_independent.py` | core / safety / simulation | בדיקות עצמאיות של ה-Reviewer, נשארות כהגנה מפני רגרסיה (D-019 Approved) |

סגנון: בדיקות של **תכונות** (פעולות חוקיות, צורה, בטיחות לא מופרת) עם seed קבוע, ולא ערכים שבירים. אזהרות הן שגיאות.

## 4. מגבלות ידועות (מתוך ה-Reviews)

| מזהה | מגבלה | משמעות |
|------|--------|--------|
| DEV-004 R-1 | פרמטרים חוקיים אך קיצוניים גורמים ל-overflow (למשל `time_noise_sd=1000` זורק `OverflowError` מ-`math.exp`) | אף פרופיל `[SIM]` לא קרוב לכך. יש לטפל לפני סריקה אקראית של פרופילים |
| DEV-004 R-2 | Common random numbers מזווגים רק את הסט הראשון | נטישה או R שונה מזיזים את זרם ההגרלות. השוואת רצפי קושי על אותו seed לא תזווג מטופלים נקודתית. הצעה: מחולל אחד לסשן |
| DEV-004 R-4 | `gradually_improving` אינו "`limited` ועוד שיפור" | סבילות המאמץ שונה (s* 0.5 מול 0.3). אל תקרא את הפרופיל כך |
| כללי | מודל קיבולת סקלרי יחיד, שיפור לינארי אקסוגני, ללא כאב ותנועות מפצות | `docs/RESEARCH_NOTES.md` §6.5 |
