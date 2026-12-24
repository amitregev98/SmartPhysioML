# CODE_MAP: איפה כל דבר

מפת הקוד: עץ קבצים, כרטיס לכל מודול (קבצים, קלט, עיבוד, פלט, קשרים, בדיקות, מגבלות), מפת בדיקות ומגבלות ידועות.
**למה** נבחרה מימוש מסוים ומהן החלופות: `DESIGN_DECISIONS.md`. הנוסחאות: `ALGORITHM_GUIDE.md`. התמונה הכללית: `SYSTEM_OVERVIEW.md`. מעקב צעד אחר צעד של סשן אחד: `CODE_WALKTHROUGH.md`.

> כל המודולים כאן `[מימוש]`. ערכי קושי, פרמטרי מטופל, משקלי reward וספי הכלל הם `[SIM]` (לא קליניים). (עודכן ב-EDU-002) הצעות D-020..D-044 הן Proposed (לא אושרו). רק D-016..D-019 אושרו, והן עוסקות בתשתית הפיתוח.
> המערכת היא אב-טיפוס מחקרי, לא מכשיר רפואי.

## תוכן עניינים
1. עץ קבצים
2. כרטיסי מודולים
3. מפת בדיקות
4. מגבלות ידועות

## 1. עץ קבצים

(עודכן ב-EDU-002) נוספו `reward/`, `training/`, `rl/q_learning.py`, `rl/dyna_q.py` וקבצי הניסוי.

```text
backend/
  core/                      תלות: אין (דומיין בלבד)
    difficulty.py            Dimension, DifficultyState, ExerciseSettings, DifficultyConfig, simulation_example_config
    actions.py               Action (7 פעולות), action_effect, difficulty_direction, ensure_action
    transitions.py           is_valid_action, valid_actions, apply_action, InvalidActionError
  rl/                        תלות: core (אסור לו לייבא safety, simulation, reward, training)
    spaces.py                StateSpace, action_index, action_at, action_mask, NUMBER_OF_ACTIONS
    episode.py               StepOutcome, TerminationReason, TransitionResult, make_transition
    q_learning.py            EpsilonSchedule, QLearningConfig, spec_example_config, QLearningAgent
    dyna_q.py                ModelKind, DynaQConfig, ModelOutcome, DynaQAgent
  safety/                    תלות: core
    constraints.py           SafetyContext, SafetyConstraint (Protocol), LevelRangeConstraint
    gate.py                  SafetyGate, SafetyDecision, FALLBACK_ACTION, SafetyConfigurationError
  simulation/                תלות: core (+ numpy)
    profiles.py              PatientProfile, get_profile, all_profiles, profile_at_session, PROFILE_NAMES
    patient.py               SyntheticPatient, SetObservation, LatentSnapshot, SetResult, SimulationNumericalError
  reward/                    תלות: אין (לא מייבא דבר מ-backend)
    set_reward.py            RewardConfig, RewardBreakdown, RewardOutcome, reward_for_step, simulation_example_reward_config
  training/                  תלות: core, rl, safety, simulation, reward (החבילה היחידה שמכירה את כולן)
    runner.py                TrainingConfig, MaskMode, make_streams, run_episode, run_training, StepRecord, EpisodeLog, TrainingLog
    evaluation.py            EvaluationPolicy, FixedPolicy, GreedyAgentPolicy, run_policy_episode, evaluate_policy, seed_sequence
    baselines.py             RuleConfig, RuleBasedPolicy, simulation_example_rule_config
experiments/
  demo_simulation.py         הדגמה ב-CLI, סעיפים [1]..[7]
  reward_curves.py           אבחון reward: עקומות ודוגמאות מחושבות (אופציונלי: SVG)
  train_agent.py             אימון סוכן מול מטופל מדומה (CLI)
  run_experiments.py         הניסוי המלא (CLI) + analysis.py (סטטיסטיקה) + svg_plot.py (גרפים)
  console.py                 (INT-001) use_utf8_output: stdout/stderr ב-UTF-8 לכל כלי ה-CLI
tests/                       ראה §3
  review/                    בדיקות עצמאיות של ה-Reviewer
learning/                    חומר הלימוד הזה
docs/                        MDP_DESIGN, RESEARCH_NOTES, DECISIONS, ROADMAP, EXPERIMENTS, EXERCISE_GEOMETRY, ADVISOR_QUESTIONS
results/                     פלטי ניסוי ותרגילים (מתעלם מ-git)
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
(עודכן ב-EDU-002) הכרטיס עודכן: טבלת Q וסוכן קיימים עכשיו (§2.11), ו-`action_mask` נוספה.

| שורה | תוכן |
|------|------|
| קבצים | `StateSpace` (`size`, `shape`, `index_of`, `state_at`, איטרציה), `action_index`, `action_at`, `action_mask`, `NUMBER_OF_ACTIONS` |
| קלט | `DifficultyConfig` (בבנייה), מצב או אינדקס; `action_mask` מקבל אוסף פעולות |
| עיבוד | אינדקס row-major: `(a·n_zone + z)·n_reps + r`. `action_mask` ממירה פעולות למערך של 7 ערכים בוליאניים |
| פלט | אינדקס שלם למצב (שורת טבלת Q) ולפעולה (עמודה), ההפכי, ומסכה בוליאנית |
| קשרים | `QLearningAgent` משתמש בטבלה בגודל `StateSpace.size` x 7; `training/runner.py` בונה מסכות עם `action_mask` |
| בדיקות | `tests/test_spaces.py` |
| מגבלות | אין |

### 2.5 `rl/episode.py`
| שורה | תוכן |
|------|------|
| קבצים | `StepOutcome`, `TerminationReason`, `TransitionResult` (`is_terminal`, `is_truncated`, `ends_episode`), `make_transition` |
| קלט | מצב, פעולה שבוצעה, config, `next_set_number`, `sets_per_session`, שני דגלי bool (`patient_stopped_early`, `safety_stop`) |
| עיבוד | מחשב `next_state` ומסווג לפי עדיפות: safety stop, patient quit, session completed, continue |
| פלט | `TransitionResult` |
| קשרים | משתמש ב-`core`; לא מכיר את הסימולטור (הדגלים מועברים מבחוץ). (עודכן ב-EDU-002) הרנר מזין אותו בדגלים ומתרגם את התוצאה ל-`RewardOutcome` |
| בדיקות | `tests/test_episode.py` |
| מגבלות | הסמנטיקה (terminal/truncated) היא הצעה, Q-16. (עודכן ב-EDU-002) ה-reward מחושב ב-`reward/`, לא כאן |

### 2.6 `safety/constraints.py` ו-`safety/gate.py`
| שורה | תוכן |
|------|------|
| קבצים | `SafetyContext(completed_sets)`, `SafetyConstraint` (Protocol: `name`, `permitted_actions`), `LevelRangeConstraint`, `SafetyGate` (`permitted_actions`, `review`), `SafetyDecision`, `FALLBACK_ACTION`, `SafetyConfigurationError` |
| קלט | מצב, הצעת הפעולה, `SafetyContext` |
| עיבוד | המותר = (פעולות חוקיות) ∩ (המותר של כל אילוץ). הצעה חוקית אך אסורה מוחלפת ב-KEEP |
| פלט | `SafetyDecision(proposed_action, executed_action, overridden, reasons)` |
| קשרים | תלוי רק ב-`core`. לא מכיר את הסוכן. הרנר שואל אותו על הפעולות המותרות ועל כל הצעה |
| בדיקות | `tests/test_safety.py` |
| מגבלות | `[SIM]` בלבד; אין קלט כאב/עייפות (דורש אישור קליני); אי אפשר לאלץ הקלה או לעצור סשן (Q-7); אילוץ חייב לאפשר KEEP |

### 2.7 `simulation/profiles.py`
| שורה | תוכן |
|------|------|
| קבצים | `PatientProfile` (13 פרמטרים חבויים), `get_profile(name)`, `all_profiles()`, `profile_at_session(profile, session_index)`, `PROFILE_NAMES` |
| קלט | שם פרופיל. שמות: `limited`, `intermediate`, `advanced`, `fatigue_sensitive`, `gradually_improving`, `variable` |
| עיבוד | ולידציה של טווחים; הפרופילים נגזרים מטבלת ברירות מחדל משותפת. (עודכן ב-EDU-002) `profile_at_session` מחזיר את הפרופיל כפי שיהיה בסשן n (רלוונטי רק ל-`gradually_improving`) |
| פלט | `PatientProfile` (frozen) |
| קשרים | מיובא על ידי `patient.py`, ההדגמה, `train_agent` ו-`run_experiments` |
| בדיקות | `tests/test_patient_profiles.py` |
| מגבלות | **כל הערכים `[SIM]`**; השמות נשמעים קליניים אך הם לא מודלים של מטופלים. השיפור של `gradually_improving` לינארי וחסר גבול |

### 2.8 `simulation/patient.py`
| שורה | תוכן |
|------|------|
| קבצים | `SyntheticPatient` (`start_session`, `perform_set`), `SetObservation`, `LatentSnapshot`, `SetResult`, `SimulationNumericalError` |
| קלט | `PatientProfile`, `np.random.Generator`, `ExerciseSettings` (ערכים פיזיים, לא רמות ולא פעולות) |
| עיבוד | קיבולת מול דרישה, עייפות, רעש, בדיקת נטישה, בסדר הגרלות קבוע (`ALGORITHM_GUIDE.md` §4). (עודכן ב-EDU-002) תוצאה לא סופית (למשל overflow בפרמטרים קיצוניים) זורקת `SimulationNumericalError` |
| פלט | `SetResult`: הגדרות + `SetObservation` (נצפה) + `LatentSnapshot` (חבוי) |
| קשרים | תלוי רק ב-`core` ו-NumPy. אסור לו לייבא `rl`/`safety`/`reward`/`training` |
| בדיקות | `tests/test_simulated_patient.py`, `tests/test_simulator_numerics.py`, `tests/review/test_dev004_independent.py` |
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
| מגבלות | אין סוכן ואין reward; תצורות קבועות בלבד (ההדגמה הזו נשארה כזו; הסוכן ב-`train_agent`, §2.16) |

### 2.10 `reward/set_reward.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| קבצים | `backend/reward/set_reward.py`: `RewardConfig`, `TimeScoreConfig`, `ChallengeShapingConfig`, `RewardBreakdown`, `RewardOutcome`, `InvalidObservationError`, `reward_for_step`, `time_score`, `challenge_score`, `simulation_example_reward_config`, `simulation_example_challenge_config` |
| קלט | תצפית על סט (7 שדות נצפים: חזרות נדרשות ובוצעו, השלמה, נטישה, דיוק, איכות, זמן), `RewardOutcome`, `RewardConfig` |
| עיבוד | סכום משוקלל (דיוק, איכות תנועה, ציון זמן, השלמה) + בונוס סיום סשן − קנס נטישה. ולידציה קפדנית: ערך לא חוקי נכשל בקול ואינו נחתך. נתון חסר מקבל 0. איבר ה-challenge כבוי כברירת מחדל |
| פלט | `RewardBreakdown` עם כל המרכיבים והסכום `total` |
| קשרים | לא מייבא מ-`backend`; ה-runner והמבדק קוראים לו. הוא קורא תצפית דרך טיפוס מבני ואינו מכיר את `SetResult` |
| בדיקות | `tests/test_reward.py`, `tests/test_reward_curves.py`, `tests/review/test_dev005_independent.py` |
| מגבלות | D-034 (Proposed). כל המשקלים והספים `[SIM]`; הגדרת ה-reward שאלה פתוחה (A-6). ה-reward נוטה לקל (easy-bias, `docs/RESEARCH_NOTES.md` §8.4). ספי הזמן על סולם הסימולטור (מעגליות). קלט `int` ענק נכשל ב-`OverflowError` ולא ב-`InvalidObservationError` (ראה §4) |

### 2.11 `rl/q_learning.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| קבצים | `backend/rl/q_learning.py`: `EpsilonSchedule`, `QLearningConfig`, `spec_example_config`, `QLearningAgent` (`select_action`, `greedy_action`, `greedy_policy`, `td_target`, `update`, `learn`, `decay_epsilon`, `q_table`, `update_counts`, `epsilon`) |
| קלט | `n_states`, `n_actions`, `QLearningConfig`, `np.random.Generator`; בכל צעד: אינדקס מצב, אינדקס פעולה, reward, אינדקס מצב הבא, מסכה בוליאנית, דגלי `terminal`/`truncated` |
| עיבוד | `Q <- Q + alpha * (y - Q)`; `y = r` בצעד terminal, אחרת `r + gamma * max` על הפעולות המותרות במצב הבא. בחירת epsilon-greedy בסדר הגרלות קבוע, שוברי שוויון אקראיים |
| פלט | הפעולה הנבחרת (אינדקס), הטעות TD (`update` מחזירה `y - Q`), טבלת Q (60x7 בהגדרה הסטנדרטית) |
| קשרים | מייבא רק את ספריית התקן ו-NumPy (נבדק). ה-runner מחבר אותו לשאר. `DynaQAgent` יורש ממנו |
| בדיקות | `tests/test_q_learning.py`, `tests/review/test_dev006_independent.py`, ודוגמאות מחושבות ב-`tests/test_learning_examples.py` |
| מגבלות | D-035, D-037, D-038 (Proposed). alpha=0.1 ו-gamma=0.9 הם `[REQ]` מהאפיון, epsilon `[EVID, interpreted]` מ-Tsiakas 2015 (קריאה כפלית; הקריאה החיסורית היא החלופה). הלמידה מהפעולה שבוצעה ולא מהמוצעת (Q-6 פתוחה) |

### 2.12 `rl/dyna_q.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| קבצים | `backend/rl/dyna_q.py`: `ModelKind` (`LAST_OBSERVATION`, `ALL_OUTCOMES`), `DynaQConfig` (`planning_steps`, `model_kind`), `ModelOutcome`, `DynaQAgent` (`learn`, `plan`, `plan_pair`, `observed_pairs`, `model_outcomes`) |
| קלט | כמו `QLearningAgent` + `DynaQConfig` + מחולל תכנון נפרד (`planning_rng`) |
| עיבוד | אחרי כל צעד אמיתי: עדכון ישיר (יורש `update`), שמירה במודל, ואז n עדכוני תכנון על זוגות שנצפו בפועל (דגימה אחידה). עם n = 0 זהה ל-Q-Learning |
| פלט | אותם מוצרים כמו Q-Learning + המונים `real_steps` ו-`planning_updates` (תמיד `planning_updates = n * real_steps`) |
| קשרים | יורש מ-`QLearningAgent` ומחליף רק את `learn`. לא מייבא את הרנר, השער או הסימולטור |
| בדיקות | `tests/test_dyna_q.py`, `tests/review/test_dev007_independent.py` |
| מגבלות | D-039 (Proposed). מספר צעדי התכנון ניסיוני; המודל חסר אופק, ולכן ערכי Q מתנפחים (נקודת שבת בערך 39 מול בערך 13.3 אמיתי, `docs/RESEARCH_NOTES.md` §10.3) ואינם ברי-השוואה לערכי Q של Q-Learning. מודל `ALL_OUTCOMES` הוא הרחבה סטנדרטית ללא מקור ב-`references/` |

### 2.13 `training/runner.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| קבצים | `backend/training/runner.py`: `TrainingConfig`, `MaskMode`, `EpsilonDecayTrigger`, `TrainingStreams`, `make_streams`, `selection_mask`, `mask_table`, `run_episode`, `run_training`, `StepRecord`, `EpisodeLog`, `TrainingLog` |
| קלט | סוכן (`LearningAgent`), מטופל (`SessionPatient`), `SafetyGate`, `TrainingConfig` (קושי, reward, מצב התחלה, N, מספר episodes, מצב מסכה) |
| עיבוד | סשן אחד = N סטים: מסכה, בחירת פעולה, ביקורת השער, מעבר, סט המטופל, reward, `learn`. `make_streams` מייצרת שלושה מחוללים עצמאיים (מטופל, חקירה, תכנון) מ-seed אחד |
| פלט | `TrainingLog` (episodes, מונים, `override_count`, `safety_stop_count`); הסוכן רואה רק מספרים, מסכות ודגלים |
| קשרים | החבילה היחידה שמכירה את `core`, `rl`, `safety`, `reward` ו-`simulation` (D-036). אף חבילה אחרת לא מייבאת אותה |
| בדיקות | `tests/test_training_runner.py`, `tests/review/test_dev006_independent.py` |
| מגבלות | D-036, D-037 (Proposed). `MaskMode.VALID` ניסיוני. אין כלל עצירת בטיחות (קיים רק הוק `safety_stop_rule` לבדיקות). אין אינדקס סט במצב. נטישה בסט הראשון היא episode בלי צעד ובלי למידה |

### 2.14 `training/evaluation.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| קבצים | `backend/training/evaluation.py`: `EvaluationPolicy` (Protocol), `FixedPolicy`, `GreedyAgentPolicy`, `run_policy_episode`, `evaluate_policy`, `seed_sequence`, `training_seed`, `session_generator`, `greedy_path` |
| קלט | מדיניות, פרופיל, `SafetyGate`, הגדרות הניסוי, seed ראשי ומפתחות |
| עיבוד | סשנים עם מדיניות **קפואה** על מטופלים חדשים (לכל סשן מטופל ומחולל משלו): בלי `learn`, בלי `select_action`, בלי `decay_epsilon`, בלי `plan`. סכמת seeds אחת (משפחות 0..3) |
| פלט | יומני סשן שמהם מחושבים מדדי הניסוי |
| קשרים | משתמש ב-`core`, `rl`, `safety`, `reward`, `simulation`. `experiments/run_experiments.py` קורא לו |
| בדיקות | `tests/test_evaluation_protocol.py`, `tests/review/test_dev008_independent.py` |
| מגבלות | D-040 (Proposed). ההזדווגות בין שיטות מדויקת לסט הראשון בלבד (DEV-004 R-2). הפונקציה `greedy_path` כאן מחזירה מצבים, ובכלי `experiments/train_agent.py` יש פונקציה באותו שם שמחזירה רשימת שלשות (אל תבלבלו ביניהן) |

### 2.15 `training/baselines.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| קבצים | `backend/training/baselines.py`: `RuleConfig`, `RuleBasedPolicy`, `simulation_example_rule_config` |
| קלט | תצפית על הסט האחרון (דיוק A) ומסכת הפעולות |
| עיבוד | A >= 0.9: ניסיון להקשות בסדר קבוע. A < 0.6: ניסיון להקל. אחרת KEEP. "ניסיון" = הפעולה הראשונה בסדר שהמסכה מתירה, אחרת KEEP. דטרמיניסטי, בלי זיכרון ובלי אקראיות |
| פלט | הפעולה המוצעת (עוברת דרך השער כמו כל הצעה) |
| קשרים | מיישם את `EvaluationPolicy`; משמש רק בניסוי |
| בדיקות | `tests/test_rule_baseline.py` |
| מגבלות | D-041 (Proposed). הספים `[SIM]` ומשתמשים באותה רצועה של איבר ה-challenge, ולכן הכלל שואף לאותה רצועת דיוק. אינם יעד קליני ולא אושרו |

### 2.16 `experiments/train_agent.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| דגלים | `--agent` (`q-learning` / `dyna-q`), `--planning-steps`, `--model` (`last` / `all`), `--profile`, `--episodes`, `--seed`, `--sets-per-session`, `--reward` (`default` / `challenge`), `--mask` (`permitted` / `valid`), `--safety` (`none` / `level-range`) |
| עיבוד | בונה סוכן, מטופל, שער ו-reward; קורא ל-`run_training`; מדפיס הגדרות (עם תווית ראיה לכל ערך), התקדמות בבלוקים, מונים, סיכום טבלת Q, מדיניות חמדנית וה-caveats |
| פלט | טקסט ל-stdout בלבד; לא כותב לדיסק |
| קשרים | מייבא את כל החבילות. מצב ההתחלה `INITIAL_LEVELS = (2, 1, 1)` `[SIM]` |
| בדיקות | `tests/test_train_agent_demo.py` |
| מגבלות | **אין דגל ל-alpha, gamma, epsilon או משקלי reward** (RD-1): בתרגילי `HANDS_ON_GUIDE.md` משנים אותם בסקריפטים. הדגמה של לולאת האימון, לא הערכה: seed אחד ומטופל אחד |

### 2.17 `experiments/reward_curves.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| דגלים | `--seed` (ברירת מחדל 2026), `--svg-dir` (אופציונלי) |
| עיבוד | אבחון תיאורי של ה-reward: הגדרות, עקומות מרכיב אחד בכל פעם, סיום סשן, דוגמאות מחושבות ואבחון מול הסימולטור |
| פלט | טקסט ל-stdout; עם `--svg-dir` נכתבים גם גרפי SVG. בלי הדגל לא נכתב דבר לדיסק |
| קשרים | משתמש ב-`reward` ובסימולטור |
| בדיקות | `tests/test_reward_curves.py` |
| מגבלות | תיאורי בלבד; משקלים וספים `[SIM]` |

### 2.18 `experiments/run_experiments.py`, `analysis.py`, `svg_plot.py` (חדש ב-EDU-002)
| שורה | תוכן |
|------|------|
| דגלים | `--quick`, `--seed`, `--out-dir`, `--profiles`, `--include-all-model`, `--safety`, `--no-svg` |
| עיבוד | `run_experiments.py`: מריץ את כל השיטות על כל הפרופילים (אימון, נקודות ביקורת, הערכה קפואה) וכותב CSV, `summary.md`, `config.json` וגרפים. `analysis.py`: מדדים (`difficulty_index`), bootstrap, פסקי השערות. `svg_plot.py`: גרפי SVG בספריית התקן בלבד |
| פלט | קבצים תחת `--out-dir` (ברירת מחדל `results/dev008`, מתעלם מ-git). `timing.csv` הוא הקובץ היחיד שאינו דטרמיניסטי |
| קשרים | מייבא את `backend/training` ואת שאר החבילות; בלי תלות חדשה |
| בדיקות | `tests/test_run_experiments.py`, `tests/test_experiment_analysis.py`, `tests/test_svg_plot.py`, `tests/review/test_dev008_independent.py` |
| מגבלות | D-040..D-044 (Proposed). כל התוצאות סינתטיות. ראה `EXPERIMENTS_GUIDE.md` |

### 2.19 `experiments/mdp_validation.py` (חדש ב-ALG-001)
| שורה | תוכן |
|------|------|
| דגלים | `--seed` (ברירת מחדל 2026), `--sessions` (4000), `--bootstrap` (1000), `--out-dir` (ברירת מחדל `results/alg001`) |
| עיבוד | kernel מדויק של תוצאת סט בסימולטור (פרישה, פגיעות Poisson-binomial, עייפות), quadrature על השונות היומית, kernel אמפירי של Model B, מדידות Markov (היסטוריה, בתוך MEDIUM, זמן מול עייפות, הבדלים בין פרופילים), ניתוח קריאה-בלבד של ה-prior, ו-R4 תיאורי |
| פלט | `mdp_validation.json` תחת `--out-dir` ודוח ל-stdout. אופציונלי: שום ריצת ברירת מחדל לא קוראת לו |
| קשרים | מייבא את `backend/simulation`, `backend/training`, `backend/rl`, `backend/safety`, `backend/reward`; numpy וספריית התקן בלבד |
| בדיקות | `tests/test_mdp_reference_kernel.py`, `tests/test_mdp_markov_property.py`, `tests/test_mdp_model_b.py` ועוד (ראו מפת הבדיקות) |
| מגבלות | כל המספרים `[SIM]` ותיאוריים; D-068..D-074 (Proposed) |

### 2.20 `experiments/state_representation.py` (חדש ב-ALG-001 Cycle 2)
| שורה | תוכן |
|------|------|
| דגלים | `--quick` (הרצה זעירה לבדיקות), `--out-dir` (ברירת מחדל `results/alg001/state_representation`), `--budget` (דריסה לאבחון בלבד) |
| עיבוד | ניסוי רשום-מראש: שבעה arms (B0, Bt, BF, BH, BO אורקל שאינו ניתן לפריסה, B0-term, B0-true). כיול נקודות החיתוך של מדד העייפות, pilot של זמן וכלל תקציב, כתיבת `config.json` לפני האימון, אימון Dyna-Q לכל arm ו-replicate, הערכה קפואה בלי מגנים ועם מגנים, CI ב-bootstrap והכרעות HR-1..HR-7 |
| פלט | `config.json`, `runs.csv`, `summary.csv`, `differences.csv`, `hypotheses.csv`, `learning_curves.csv`, `timing.csv`, `calibration.csv`, `raw/`, גרפי SVG, `summary.md` |
| קשרים | runner מראה של `backend/training/model_b_runner.py`; לא משנה את ה-backend |
| בדיקות | `tests/test_state_representation.py` |
| מגבלות | `[SIM]` ותיאורי בלבד; D-075 (Proposed); אימוץ ייצוג מצב הוא החלטה אקדמית (DR-8) |

### 2.21 `experiments/q_learning_validation.py` (חדש ב-ALG-002)
| שורה | תוכן |
|------|------|
| דגלים | `--seed` (2026), `--out-dir` (ברירת מחדל `results/alg002/reference`), `--workers` (2), `--quick`, `--no-svg`, `--prereg-only` (כותב רק את `config.json` עם Q*, הפערים ו-B), `--pilot` |
| עיבוד | שלוש סביבות ייחוס סינתטיות עם Q* ידוע (E1 דטרמיניסטית, E2 סטוכסטית, E3 סטוכסטית עם פער גדול), value iteration, אורקל עצמאי `oracle_update`, 220 ריצות של `QLearningAgent` (תנאי התנהגות × Q0, 10 seeds, 100 000 עדכונים), כללי קבלה RA-1..RA-5 |
| פלט | `config.json`, `curves.csv`, `final.csv`, `acceptance.csv`, `summary.md`, `timing.csv`, גרפי SVG |
| קשרים | מייבא רק את `backend/rl/q_learning.py` (הסוכן הנבדק) ואת `experiments/svg_plot.py`; האורקל וה-value iteration לא מייבאים את `backend.rl` |
| בדיקות | `tests/test_alg002_reference_experiment.py`, `tests/test_alg002_bellman_oracle.py` |
| מגבלות | הסביבות אינן מודל של מטופלים; D-077, D-079 (Proposed) |

### 2.22 `experiments/q_learning_usefulness.py` (חדש ב-ALG-002)
| שורה | תוכן |
|------|------|
| דגלים | פקודה `curve` / `r12` / `sweep` / `pilot`; `--seed`, `--out-dir`, `--curve-dir` (ל-`r12`), `--workers`, `--quick`, `--no-svg` |
| עיבוד | Q-Learning טהור (בלי planning) מאומן כמו `pretrain` של `scripts/pretrain_web_agent.py`, הערכה קפואה בתקציבים 0..30000 עם ובלי מגנים, baselines (fixed_start, rule, random), מדדים בלתי תלויים בתשואת הסוכן, U1..U5, E-U0, אבחון R-12 (E-R12a..d) וסריקת היפר-פרמטרים |
| פלט | `results/alg002/usefulness/` (`cells.csv`, `summary.csv`, `learner_state.csv`, `results.json`, `qtables.json`, SVG), `results/alg002/r12/`, `results/alg002/sweep/` |
| קשרים | טוען את `scripts/pretrain_web_agent.py` עם importlib לקריאת הגדרות בלבד; קורא את ה-prior לקריאה בלבד |
| בדיקות | `tests/test_alg002_usefulness_experiment.py` |
| מגבלות | `[SIM]`; 5 seeds ו-CI גסים; D-077, D-078 (Proposed) |

### 2.23 `experiments/root_causes.py` (חדש ב-ALG-003E)
| שורה | תוכן |
|------|------|
| דגלים | `--out-dir` (ברירת מחדל `results/alg003e/root_causes`), `--quick`, `--workers` (2) |
| עיבוד | שער שחזור E0 (ה-prior המחויב, הכלל ו-fixed מול הטבלה שפורסמה; ממוצע טבלאות ה-seeds המקוריים מול ה-prior), פירוק המדד E1 והוכחות M1..M5, מגנים בהערכה E2, ניתוח ה-reward E3 (kernel מדויק), מטופלים counterfactual (שאינם פרופילים של הסימולטור) E4, אימון משוחזר E5 (B0, G-train, Q0, checkpoints), ensemble E6, אימון מול ריצה E7, ציטוט ALG-001 Cycle 2 ב-E8; רישום מראש, pilot, כלל עצירה ו-watchdog |
| פלט | `preregistration.json`, `summary.csv`, `differences.csv`, `hypotheses.csv`, `attribution.csv`, `runs.csv`, `timing.csv`, `e0.json`, קבצי `e1_*`..`e8_*`, SVG |
| קשרים | טוען את `scripts/pretrain_web_agent.py` ו-`scripts/evaluate_web_agent.py` עם importlib; קורא את ה-prior לקריאה בלבד; משתמש ב-`experiments/mdp_validation.py` וב-`experiments/profile_audit.py` |
| בדיקות | `tests/test_alg003e_root_causes.py` |
| מגבלות | `[SIM]`; המדד המקורי ראשון, S1..S3 עמודות SENSITIVITY בלבד; D-090, D-091 (Proposed) |

### 2.24 `experiments/profile_audit.py` (חדש ב-ALG-003E)
| שורה | תוכן |
|------|------|
| דגלים | `--out-dir` (ברירת מחדל `results/alg003e/profiles`), `--quick` |
| עיבוד | טבלת 13 פרמטרים × 6 פרופילים מתוך `get_profile` עם שורת התפקיד ב-`patient.py`, מפות מדויקות לכל 60 רמות הקושי, 15 בדיקות טענה (kernel מדויק ו-Monte Carlo עם seed), וגם תוחלת ה-reward לצעד אחד ששימשה ב-E3 |
| פלט | `profile_parameters.csv`, `profile_maps.csv`, `claims.csv`, `claims.json`, `band_map_set1.svg`, `timing.csv` |
| קשרים | ה-kernel של `experiments/mdp_validation.py`; `backend.simulation`, `backend.reward` לקריאה בלבד |
| בדיקות | `tests/test_alg003e_profile_audit.py` |
| מגבלות | שום ערך פרופיל לא שונה; D-092 (Proposed); תיעוד: `docs/PROFILE_AUDIT.md` |

### 2.25 `experiments/empirical_dyna.py` ו-`experiments/dyna_validation.py` (חדש ב-ALG-003)
| שורה | תוכן |
|------|------|
| דגלים | `dyna_validation`: `--pilot` (E0, כותב `pilot.json`), ריצה מלאה (דורשת `pilot.json`, מפעילה את כלל הצמצום), `--smoke`, `--seed`, `--out-dir` (ברירת מחדל `results/alg003`), `--workers` (עד 2), `--no-svg` |
| עיבוד | `EmpiricalDynaQAgent`: Dyna-Q עם מודל אמפירי (ספירות לכל תוצאה, הגרלה לפי N/N(s,a)), ניסיוני בלבד (D-083). `dyna_validation`: E1 סביבות ייחוס (ENV-D/S/C), E2 למידה בסימולטור, E3 מטופל משתנה, E4 למידה מקוונת מה-prior, E5 תאומים עם תצפית חריגה, E6 שגיאת המודל מול ה-kernel המדויק, E7 בטיחות, E8 עלות; השערות H0..H8 |
| פלט | `config.json` (לפני האימון), `pilot.json`, `dyna_validation.json`, `e1..e6.csv`, `best_budget.csv`, `hypotheses.json`, `summary.md`, SVG |
| קשרים | `backend.rl.dyna_q`, `backend.rl.q_learning`, runner של Model B, עזרי ההערכה של `experiments/q_learning_usefulness.py`, ה-kernel של `experiments/mdp_validation.py`; ה-prior לקריאה בלבד. שום דבר ב-`backend/` לא מייבא אותם |
| בדיקות | `tests/test_empirical_dyna.py`, `tests/test_dyna_validation_experiment.py`, `tests/test_dyna_q_validation.py`, `tests/test_alg003_web.py` (node: `docs/tests/dyna_validation.test.mjs`, `docs/tests/persistence.test.mjs` עם fake של Firebase תחת `docs/tests/fakes/`) |
| מגבלות | `[SIM]`; תקציבי E2 נמוכים בהרבה מאימון ה-prior; ה-fake לא בודק את ה-SDK ואת `firestore.rules` (אין Emulator); D-082..D-087 (Proposed) |

## 3. מפת בדיקות

הפקודה: `.venv\Scripts\python.exe -m pytest`. המספר בטבלה הוא מספר פונקציות `test_`; פרמטריזציה מגדילה את סך הבדיקות (1722 בזמן הכתיבה, 2026-12-05; המספר העדכני נמצא רק ב-[CURRENT_STATE](CURRENT_STATE.md), ומספרי הקבצים בטבלה נבדקים בבדיקה אוטומטית). (עודכן ב-EDU-002) הטבלה כוללת את כל הקבצים של אבן הדרך השנייה.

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
| `tests/test_simulator_numerics.py` (7) | `simulation.patient` | תוצאות פרופילים רגילים זהות, ו-`SimulationNumericalError` ברעש או שיפור ענקיים |
| `tests/test_reward.py` (46) | `reward` | רכיבי ה-reward, ולידציה, נתונים חסרים, איבר ה-challenge, סימני תוצאה |
| `tests/test_reward_curves.py` (6) | `experiments.reward_curves` | כל הסעיפים מודפסים, דוגמאות E1..E8, שחזוריות, אין כתיבה לדיסק בלי `--svg-dir`, SVG תקין |
| `tests/test_q_learning.py` (28) | `rl.q_learning` | עדכון TD, terminal מול truncated, מסכות, סדר הגרלות, לוח epsilon, ולידציה |
| `tests/test_dyna_q.py` (27) | `rl.dyna_q` | מודל פנימי, תכנון, `n = 0` שווה ל-Q-Learning, מוני צעדים, זרמי הגרלה נפרדים |
| `tests/test_training_runner.py` (30) | `training.runner` | סשן מלא, מסכות, override, נטישה בסט הראשון, שחזוריות, זרמי הגרלה |
| `tests/test_evaluation_protocol.py` (16) | `training.evaluation` | הערכה קפואה לא משנה את הסוכן, סכמת seeds, אימון בחלקים שווה לריצה אחת |
| `tests/test_rule_baseline.py` (11) | `training.baselines` | ספים, סדרי פעולות, התחשבות במסכה |
| `tests/test_experiment_analysis.py` (21) | `experiments.analysis` | `difficulty_index`, bootstrap, פסקי השערות, CSV |
| `tests/test_run_experiments.py` (23) | `experiments.run_experiments` | ריצה מהירה, קבצי פלט, דטרמיניזם, בדיקות שפיות, caveats |
| `tests/test_svg_plot.py` (8) | `experiments.svg_plot` | גרפי SVG תקינים |
| `tests/test_train_agent_demo.py` (13) | `experiments.train_agent` | הדגלים, הדפסות, שחזוריות |
| `tests/test_demo_simulation.py` (4) | `experiments.demo_simulation` | ההדגמה רצה ושחזורית |
| `tests/test_package_boundaries.py` (9) | כל החבילות | ייבוא אסור (ניתוח `ast`), כולל `reward` ו-`training`, ו-`q_learning` שמייבא רק ספריית תקן ו-NumPy |
| `tests/test_smoke.py` (5) | `backend` | גרסת Python, NumPy, ייבוא, `rl` בלי ספריות אסורות |
| `tests/test_learning_docs.py` (35) | `learning/` | בדיקות מכניות של חומר הלימוד: Mermaid (מבני בלבד, בלי רינדור) ובקרות שליליות, קישורים, נתיבים, הפניות סמלים דרך `ast`, קטעי source מצוטטים, פרטיות, מבנה הקבצים, מספרים ב-EXPERIMENTS_GUIDE, תרגילי HANDS_ON_GUIDE, שאלות הגנה, START_HERE, CURRENT_STATE, ושהמספרים בטבלה הזו תואמים לספירת פונקציות `test_` בפועל |
| `tests/test_learning_examples.py` (15) | `learning/` | דוגמאות מחושבות עם הקוד האמיתי (W-1..W-12) והעובדה שהקבוע מופיע במסמך |
| `tests/test_workflow_infrastructure.py` (55) | תשתית הפיתוח | הוק בעלות קבצים, הגדרות סוכנים (לא קשור ל-MDP) |
| `tests/test_reward_strategies.py` (15) | `reward.strategies` | (INT-001) אסטרטגיות C1-C4: פירוק מדויק לרכיבים כולל `change_cost`, זהות kappa = 0, חסם overflow, רישום וולידציה |
| `tests/test_reward_dispatch.py` (12) | `training.reward_dispatch` | (INT-001) מסלול ברירת המחדל, העברת `difficulty_changed`, ריצה מלאה עם kappa = 0, שמירת ה-discount, דגלי CLI |
| `tests/test_difficulty_index.py` (3) | `core.difficulty` | (INT-001) `difficulty_index` ב-core, אותו אובייקט ב-`experiments.analysis`, ערכים בכל 60 המצבים |
| `tests/test_int001_compat.py` (8) | `training.model_b_runner`, `rl.q_learning` | (INT-001) Model B דוחה אסטרטגיות, סוכן חמדן מוקלד, מיזוג `q_learning.py`, ייבוא בתהליך נקי |
| `tests/test_int001_fixes.py` (17) | runners, `safety`, `scripts/` | (INT-001) תיקוני AUD-002: change cost ב-Model A, מגני דיוק בכל ה-runners, ValueError במקום OverflowError, `--help` בלי תופעות לוואי, UTF-8 |
| `tests/test_cli_console_encoding.py` (7) | `experiments.console`, כל `scripts/` וכל CLI של `experiments/` | (INT-001 Cycle 2) `--help` בתהליך נפרד עם cp1252 מסתיים ב-0 ולא כותב קבצים; ה-helper עצמו |
| `tests/test_mdp_model_a.py` (8) | `core`, `rl.spaces`, `safety` | (ALG-001) 326 זוגות חוקיים, פינות ופנים, bijection של האינדקס, BFS (מרחק L1, 4 מצבים שאינם ישיגים במפגש אחד), דוגמאות, aliasing של המסכה עם מגנים ב-Model A (F-5) |
| `tests/test_mdp_model_b.py` (10) | `rl.model_b`, `core.performance`, `training.model_b_runner` | (ALG-001) 180 מצבים ו-978 זוגות, תמיכת המעברים, המסכה פונקציה של (d, p) עם בקרה שלילית, גבולות רציונליים מדויקים, טבלת גרעיניות (F-13), רגרסיה ל-F-6 (D-071) |
| `tests/test_mdp_reference_kernel.py` (9) | `simulation.patient`, `experiments/mdp_validation.py` | (ALG-001) נרמול ה-kernel המדויק, התאמה לסימולטור (4 סיגמה ו-chi-square, seeds 101-106), quadrature |
| `tests/test_mdp_markov_property.py` (6) | runners, הסימולטור | (ALG-001) הוכחות מדויקות שאינן Markov: אינדקס הסט, היסטוריה, אי-סטציונריות, גבול D-052; דיוק אף פעם לא None בהחלטה |
| `tests/test_mdp_episode_semantics.py` (11) | `rl.episode`, runners, `rl.dyna_q`, `scripts/pretrain_web_agent.py` | (ALG-001) כל שורות טבלת terminal/truncated, פרישה בסט הראשון, N = 2, F-9, F-10 |
| `tests/test_reference_mdp_learning.py` (14) | `rl.q_learning`, `rl.dyna_q`, runners | (ALG-001) MDP ייחוס R1-R4 שנפתרים ב-value iteration: הסוכן מוצא את Q* ואת pi*, aliasing בזמן (R3, ב-Cycle 2 גם השוואה על אותם episodes), ו-Q0 אופטימי שמחייב max ממוסך (R-5) |
| `tests/test_state_representation.py` (20) | `experiments/state_representation.py`, `training.model_b_runner` | (ALG-001 Cycle 2) שער השקילות מול ה-runner של Model B ומול האימון המוקדם (ביט-לביט), מקודדי המצב, מדד העייפות, גבול TRUE_NEXT, המדדים, כלל התקציב, והרצת `--quick` |
| `tests/test_mdp_python_js_consistency.py` (5) | `docs/js/model/model_a.js` (קריאה בלבד), `docs/js/reward.js` | (ALG-001) שוויון ספים (D-072), קבועי ה-prior, ה-fsum של JS מול `math.fsum` (F-11) |
| `tests/test_alg002_bellman_oracle.py` (16) | `rl.q_learning`, `experiments/q_learning_validation.py` | (ALG-002) חישובי יד HC-1..HC-6, השוואה ביט-לביט מול אורקל עצמאי, terminal/truncated/continue, מסכות, מרווח אינווריאנטי ו-overflow |
| `tests/test_alg002_exploration_ties.py` (7) | `rl.q_learning`, `training.model_b_runner` | (ALG-002) תדירויות ε-greedy (5σ ו-χ²), ערכי לוח הזמנים של ε, טריגרים של דעיכה ב-Model B, שבירת שוויון, מצב 27 של ה-prior |
| `tests/test_alg002_persistence_resets.py` (8) | `rl.q_learning`, `scripts/pretrain_web_agent.py` (מודול פרטי) | (ALG-002) שמירה וטעינה, C-8, שחזוריות, אין איפוס בין חצאי אימון, מוני האימון המוקדם ו-C-11 |
| `tests/test_alg002_js_q_learning.py` (5) | `docs/js/rl.js`, `docs/js/learner.js` דרך `tests/js/alg002_rl_checks.mjs` | (ALG-002) JS מול האורקל ביט-לביט, מסכות, סטטיסטיקת ε ושוויון, מצב 27, שמירה (C-9, C-10); מדולג בלי node |
| `tests/test_alg002_reference_experiment.py` (8) | `experiments/q_learning_validation.py` | (ALG-002) E1 מול ערכי יד, כלל הרישום של E3, האורקל, מצב `--quick` שחזורי ובלתי תלוי במספר ה-workers |
| `tests/test_alg002_usefulness_experiment.py` (7) | `experiments/q_learning_usefulness.py` | (ALG-002) דגלי tie/untrained, הגדרת מדד IV הקיימת, זהות הפרוטוקול, SC-1, מצב `--quick` של curve, r12 ו-sweep |
| `tests/test_alg003e_root_causes.py` (20) | `experiments/root_causes.py` | (ALG-003E) גבולות הסיווג, פינות מתוך `valid_actions`, שקילות המדד מול `evaluate_web_agent._evaluate`, M1/M2/M3/M5, וריאנטי הרגישות, שקילות ביט-לביט של לולאת האימון, ה-prior לקריאה בלבד, ריצת `--quick` דטרמיניסטית |
| `tests/test_dyna_q_validation.py` (13) | `rl.dyna_q`, `training.model_b_runner`, ה-prior | (ALG-003) זהות (1−α)^(1+K) ונוסחת הבינום, מסכות בתכנון, אחידות ההגרלה, n=0 שווה ל-Q-Learning ברמת ה-runner, terminal/truncated, זרמי הגרלה, ה-prior בלי מודל, זוגות שלא נצפו, pickle/deepcopy |
| `tests/test_empirical_dyna.py` (10) | `experiments/empirical_dyna.py` | (ALG-003) ספירות, χ² של ההגרלה, זהות ביט-לביט ל-ALL_OUTCOMES, מסכות ו-flags, שום ייבוא מ-backend |
| `tests/test_dyna_validation_experiment.py` (14) | `experiments/dyna_validation.py` | (ALG-003) עותקי R1/R2, יעד E6 מדויק מול סימולציה ונוסחת 1−Σp², מונה הבטיחות, כלל הצמצום, דטרמיניזם, ריצת `--smoke`; Cycle 2: כללי ההכרעה קוראים את תוויות `overall_verdict` (R-1), `--reanalyse` מ-`raw.pkl`, ממוצע בלי אזהרת empty slice |
| `tests/test_alg003_web.py` (2) | `docs/js/rl.js`, `learner.js`, `session.js`, `data.js` | (ALG-003) עוטף את בדיקות ה-node (P-1..P-13 עם fake של Firebase) ו-PY-3; מדולג בלי node |
| `tests/test_alg003e_profile_audit.py` (9) | `experiments/profile_audit.py` | (ALG-003E) הטבלה מתוך `get_profile`, ה-kernel, נורמל חתוך מול MC, איבר ה-challenge, סט וקטורי זהה לסימולטור האמיתי, אינווריאנטיות לזווית, בדיקות הטענות |
| `tests/review/test_dev00{2,3,4,5,6,7,8}_independent.py` | core / safety / simulation / reward / q_learning / dyna_q / ניסוי | בדיקות עצמאיות של ה-Reviewer, נשארות כהגנה מפני רגרסיה (D-019 Approved) |

סגנון: בדיקות של **תכונות** (פעולות חוקיות, צורה, בטיחות לא מופרת) עם seed קבוע, ולא ערכים שבירים. אזהרות הן שגיאות. הבדיקות של `learning/` הן חריגה מכוונת: הן קושרות את המסמכים לקוד, ולכן שינוי שם של סמל מתועד או של שורה מצוטטת יכשיל אותן עד שהמסמך יתעדכן (CLAUDE.md §7).

## 4. מגבלות ידועות (מתוך ה-Reviews)

(עודכן ב-EDU-002) נוספו ממצאים של DEV-005..DEV-008 שעדיין פתוחים, ועודכן הסטטוס של ממצאי DEV-004.

| מזהה | מגבלה | משמעות |
|------|--------|--------|
| DEV-004 R-1 | פרמטרים חוקיים אך קיצוניים גורמים ל-overflow | (עודכן ב-EDU-002) ב-DEV-005 נוסף `SimulationNumericalError`: תוצאה לא סופית נכשלת בקול ולא מחזירה מספר שגוי. אף פרופיל `[SIM]` לא קרוב לכך |
| DEV-004 R-2 | Common random numbers מזווגים רק את הסט הראשון | נטישה או R שונה מזיזים את זרם ההגרלות. השוואת רצפי קושי על אותו seed לא תזווג מטופלים נקודתית. הניסוי מצהיר על כך (`docs/EXPERIMENTS.md` §3) |
| DEV-004 R-4 | `gradually_improving` אינו "`limited` ועוד שיפור" | סבילות המאמץ שונה (s* 0.5 מול 0.3). אל תקרא את הפרופיל כך |
| DEV-005 R-1 | קלט `int` גדול מטווח ה-float (למשל `10**400`) ב-`reward_for_step` זורק `OverflowError` ולא `InvalidObservationError` | פתוח, לא חוסם: הכשל קולני, ולא יכול להיווצר reward שגוי |
| DEV-005 R-2 | קיבולת קטנה במיוחד (למשל `1e-307`) זורקת עכשיו `SimulationNumericalError` במקום להחזיר תצפית | פתוח, לא חוסם. הפרופילים הרגילים לא השתנו בבית אחד |
| DEV-006..DEV-008 | ממצאים קטנים נוספים (הדפסת הגדרות, תיעוד מונים, ניסוחי פרשנות) | לפי הסטטוס ב-Reviews נסגרו או תועדו במחזורי התיקון. הפרטים: `workflow/tasks/DEV-006/REVIEW.md` עד `workflow/tasks/DEV-008/REVIEW.md` |
| ניסוי | easy-bias של ה-reward, אי יציבות של Dyna-Q, בלבול התכנון ב-H2, H1 לא יציבה | תוצאות כנות של `docs/EXPERIMENTS.md` §9; ראה `EXPERIMENTS_GUIDE.md` |
| שאלות פתוחות | Q-6 (למידה מפעולה מוצעת מול מבוצעת), Q-16 (עצירת בטיחות כ-truncated), A-1 (החלטה בכל סט), A-3 / D-008 (Model B), A-6 (הגדרת reward ומשקלים), A-7 (מקור alpha ו-epsilon) | לא נפתרו, ואין לפתור אותן במסמכי הלימוד. כל ערך `[SIM]` דורש אישור |
| כללי | מודל קיבולת סקלרי יחיד, שיפור לינארי אקסוגני, ללא כאב ותנועות מפצות | `docs/RESEARCH_NOTES.md` §6.5 |
