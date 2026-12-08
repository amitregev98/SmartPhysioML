# CODE_WALKTHROUGH: מסלול הקוד, 14 שלבים

> **אב-טיפוס מחקרי, לא מכשיר רפואי, לא לשימוש בהחלטות קליניות.** רק D-016..D-019 בסטטוס Approved (תשתית פיתוח בלבד). D-001..D-015 הם Preliminary או Proposed, ו-D-020..D-044 הם Proposed. כל מספר במסמך הזה הוא `[SIM]` (הנחת סימולציה, לא ערך קליני). `[מימוש]` = קיים בקוד; `[עתידי]` = לא קיים; `[PROP]` = הצעה הנדסית שלא אושרה. המקרא המלא ב-[START_HERE](START_HERE.md).

המסמך מלווה **סשן אימון אחד** מההתחלה ועד הסוף, צעד אחר צעד, ומראה באיזה קובץ, מחלקה ופונקציה כל דבר קורה, אילו נתונים עוברים בין המודולים, ומה הפלט האמיתי.
הוא נועד לכך שתוכל להסביר את זרימת הקוד **בלי לזכור שורות**: מספיק לזכור את 14 השלבים ואת ההפרדה בין החבילות.

הקוד נכון לגרסה הנוכחית של המאגר. אם משנים שם של פונקציה או שורה מצוטטת, הבדיקות `tests/test_learning_docs.py` ו-`tests/test_learning_examples.py` נכשלות עד שמעדכנים את המסמך (זו כוונה: CLAUDE.md §7).

## איך לקרוא את המסמך

- `<path>::<Symbol>` הוא נתיב יחסי לשורש הפרויקט ושם של מחלקה, פונקציה או קבוע בקובץ. אפשר לפתוח את הקובץ ולחפש את השם.
- בלוק עם השורה הראשונה `# source: ...` הוא **העתק מילולי** של שורות מהקוד (שורות שנחתכו מסומנות ב-`...`).
- `קלט:` ו-`פלט:` הם ערכים אמיתיים שחושבו עם הקוד. תלויי seed מסומנים, ונכונים לגרסת הקוד הזו בלבד.
- הדוגמאות המספריות משתמשות באותה הגדרה `[SIM]`: `simulation_example_config()` (5 רמות זווית, 3 רמות אזור, 4 רמות חזרות) ובפרופיל `intermediate`.

## התמונה הכללית

עמוד השדרה של המסלול הוא `backend/training/runner.py::run_episode`: סשן אחד של N סטים (בניסויים `[SIM]`: N = 5).
בהערכה של מדיניות קפואה אותה לולאה מופיעה ב-`backend/training/evaluation.py::run_policy_episode`, בלי למידה.
הסוכן עצמו (`QLearningAgent`, `DynaQAgent`) לא מכיר מטופלים, שער בטיחות או מצלמה: הוא מקבל רק מספרים שלמים, מספר ממשי אחד ומערכי בוליאניים.
החבילה `backend/training` היא המקום היחיד שמחבר את כל החבילות (D-036, Proposed).

```mermaid
sequenceDiagram
    participant Run as run_episode
    participant Cfg as DifficultyConfig
    participant Mask as selection_mask
    participant Ag as QLearningAgent
    participant Gate as SafetyGate
    participant Core as apply_action
    participant Pat as SyntheticPatient
    participant Ep as make_transition
    participant Rew as reward_for_step
    Note over Run,Cfg: שלבים 1-2: הגדרות ומצב התחלתי
    Run->>Pat: start_session ואז perform_set של סט 1 (שלב 7)
    loop לכל החלטה t = 1..N-1
        Run->>Mask: שלב 3: מסכת פעולות מותרות
        Run->>Ag: שלב 4: select_action(state_index, mask)
        Run->>Gate: שלב 5: review(state, proposed, context)
        Gate-->>Run: SafetyDecision
        Run->>Core: שלב 6: s' = f(s, executed)
        Run->>Pat: שלב 7: perform_set(settings של s')
        Pat-->>Run: שלב 8: SetResult (מקור התצפית)
        Run->>Ep: שלב 6: outcome, terminal, truncated
        Run->>Rew: שלב 9: reward
        Run->>Ag: שלבים 10-12: learn(s, a, r, s', mask')
        Note over Run,Ag: שלב 13: state = next_state והחלטה הבאה
    end
    Note over Run,Ag: שלב 14: סיום, decay_epsilon, EpisodeLog
```

הדיאגרמה לא עברה רינדור (ראה את ההערה ב-`tests/test_learning_docs.py`): היא נבדקה מבנית בלבד. מומלץ לפתוח אותה פעם אחת בתצוגה מקדימה.
דיאגרמות נוספות: `DATA_FLOW.md` §8 (DF-1 עד DF-7). נוסחאות: `ALGORITHM_GUIDE.md`.

## שלב 1: יצירת הגדרת קושי

**קבצים:** `backend/core/difficulty.py::simulation_example_config`, `backend/core/difficulty.py::DifficultyConfig`, `backend/core/difficulty.py::DifficultyConfig.level_counts`, `backend/core/difficulty.py::DifficultyConfig.settings_for`, ובצד האימון `backend/training/runner.py::TrainingConfig`.

`DifficultyConfig` ממפה **רמה** (מספר שלם) לערך פיזי בכל אחד משלושה ממדים. רמה לא נושאת ערך פיזי בעצמה, ולכן אפשר להחליף ערכים בלי לגעת בלוגיקה.

```python
# source: backend/core/difficulty.py
return DifficultyConfig(
    target_angles_deg=(30, 60, 90, 120, 150),
    target_zone_tolerances_deg=(5, 10, 15),
    repetition_counts=(3, 5, 7, 10),
)
```

הערכים הם דוגמה `[SIM]` (D-027, Proposed), לא ערכים קליניים. `TrainingConfig` אורזת אותה יחד עם הגדרת התגמול, מצב ההתחלה, מספר הסטים N ומספר הסשנים.

**קלט:** `simulation_example_config()`.
**פלט:** `level_counts == (5, 3, 4)`, כלומר 5·3·4 = **60 מצבים** ו-7 פעולות. `settings_for(DifficultyState(2, 1, 1))` נותן `ExerciseSettings(target_angle_deg=90.0, target_zone_tolerance_deg=10.0, required_repetitions=5)`.

**מאיפה מגיע / לאן הולך:** ההגדרה נוצרת פעם אחת ונכנסת ל-`TrainingConfig.difficulty`. מכאן היא עוברת ל-`StateSpace` (שלב 2), לבדיקת חוקיות הפעולות (שלב 3) ולהמרת מצב להגדרות פיזיות שהמטופל המדומה מקבל (שלב 7).

**סטטוס:** `[מימוש]`, `[SIM]`, D-027 ו-D-036 (Proposed).

## שלב 2: יצירת מצב

**קבצים:** `backend/core/difficulty.py::DifficultyState`, `backend/rl/spaces.py::StateSpace`, `backend/rl/spaces.py::StateSpace.index_of`, `backend/rl/spaces.py::StateSpace.state_at`, ו-`experiments/train_agent.py::INITIAL_LEVELS` (מצב ההתחלה של כל סשן).

מצב של Model A הוא שלוש רמות: `(target_angle_level, target_zone_level, repetitions_level)`. כדי שאפשר יהיה לשמור אותו בטבלת Q הוא מומר למספר שלם (row-major: זווית הכי איטית, חזרות הכי מהירה):

```python
# source: backend/rl/spaces.py
return (state.target_angle_level * n_zone + state.target_zone_level) * n_reps + (
    state.repetitions_level
)
```

**קלט:** `DifficultyState(2, 1, 1)` (זה גם מצב ההתחלה `INITIAL_LEVELS = (2, 1, 1)`, `[SIM]`).
**פלט:** `(2,1,1)` -> 29, ובדוגמאות נוספות `(3,1,1)` -> 41, `(2,2,1)` -> 33, `(4,2,3)` -> 59. הפעולה ההפוכה: `state_at(29)` מחזירה `DifficultyState(2, 1, 1)`.

**מאיפה מגיע / לאן הולך:** המצב `DifficultyState` מגיע מ-`TrainingConfig.initial_state` (בסשן הראשון) או מ-`next_state` של הצעד הקודם. האינדקס (29) הוא מה שהסוכן רואה: הוא עובר ל-`select_action` (שלב 4) ול-`learn` (שלב 10). המצב כאובייקט נשאר ב-runner בשביל השער והמעבר.

**סטטוס:** `[מימוש]`, `[SIM]`, D-028 (Proposed, חלוקת תפקידים בין `backend.core` ל-`backend.rl`). נוסחה מלאה: `ALGORITHM_GUIDE.md` §2.

## שלב 3: חישוב הפעולות החוקיות

**קבצים:** `backend/core/transitions.py::is_valid_action`, `backend/core/transitions.py::valid_actions`, `backend/safety/gate.py::SafetyGate.permitted_actions`, `backend/training/runner.py::selection_mask`, `backend/rl/spaces.py::action_mask`, `backend/training/runner.py::MaskMode`.

פעולה חוקית אם אף רמה לא יוצאת מהטווח `0..n-1` (KEEP תמיד חוקית):

```python
# source: backend/core/transitions.py
dimension, level_change = effect
new_level = state.level(dimension) + level_change
return 0 <= new_level <= config.level_count(dimension) - 1
```

אחר כך ה-runner בוחר **איזו קבוצה** מהווה את מסכת הבחירה (המסכה שהסוכן בוחר ועושה bootstrap מעליה):

```python
# source: backend/training/runner.py
if mode is MaskMode.PERMITTED:
    actions = gate.permitted_actions(state, context)
elif mode is MaskMode.VALID:
    actions = valid_actions(state, difficulty)
```

ברירת המחדל `MaskMode.PERMITTED`: הפעולות שהשער מתיר. `MaskMode.VALID` (ניסיוני, שאלה Q-6): כל הפעולות החוקיות, והשער עשוי לעקוף הצעה.

**קלט:** `(2,1,1)` ו-`(4,2,3)` עם השער ללא אילוצים (רק גבולות הרמות).
**פלט:** ב-`(2,1,1)` כל **7** הפעולות חוקיות. ב-`(4,2,3)` (המצב האחרון, אינדקס 59) רק **4**: KEEP, DECREASE_ANGLE, DECREASE_ZONE, DECREASE_REPS. מסכה בוליאנית באורך 7 (לפי סדר `Action`):

```text
(4,2,3): [True, False, True, False, True, False, True]
```

עם השער לדוגמה `[SIM]` `LevelRangeConstraint((0,1,0), (3,2,2))` המסכה ב-`(3,1,1)` היא `[True, False, True, True, False, True, True]`: חמש פעולות, כי INCREASE_ANGLE (רמה 4 > 3) ו-DECREASE_ZONE (רמה 0 < 1) יוצאות מהטווח.

**מאיפה מגיע / לאן הולך:** `state` ו-`SafetyContext(completed_sets=t)` מגיעים מלולאת `run_episode`. המסכה עוברת ל-`select_action` (שלב 4), וגם נוצרת מסכה נפרדת למצב הבא כדי להעביר אותה ל-`learn` (שלב 10).

**סטטוס:** `[מימוש]`, `[SIM]`, D-025, D-026, D-031 ו-D-037 (Proposed).

## שלב 4: בחירת פעולה

**קבצים:** `backend/rl/q_learning.py::QLearningAgent.select_action`, `backend/rl/q_learning.py::QLearningAgent.greedy_action`, `backend/rl/spaces.py::action_at`, `backend/rl/q_learning.py::EpsilonSchedule`.

epsilon-greedy עם **סדר הגרלות קבוע** (כדי ש-Dyna-Q ובדיקות יוכלו לשחזר אותו): קודם תמיד מוגרל `u`; אם `u < epsilon` הבחירה אחידה בין הפעולות המותרות; אחרת הפעולה עם ערך Q מרבי, ובשוויון בחירה אקראית בין המקסימיזרים.

```python
# source: backend/rl/q_learning.py
u = self._rng.random()  # always drawn, even when epsilon is 0 or 1
if u < self.epsilon:
    allowed = np.flatnonzero(mask)
    return int(allowed[self._rng.integers(len(allowed))])
```

**קלט:** סוכן חדש (`spec_example_config()`: alpha 0.1, gamma 0.9, epsilon 0.9, Q0 = 0), מחולל `np.random.default_rng(1)`, מצב 29, מסכה שכולה True: `select_action(29, mask)`.
**פלט:** `5` (`INCREASE_REPS`) בגרסת הקוד הזו ובסדר ההגרלות הזה. הטבלה ריקה (כולה 0), ולכן כל פעולה היא מקסימום, וגם ענף ה-exploit היה בוחר אקראית בין השבע (tie-break). `greedy_action` (לדיווח ולהערכה) לא מגריל כלל, ובשוויון מחזיר את האינדקס הנמוך ביותר: בשורה שכולה שווה זה KEEP.

**מאיפה מגיע / לאן הולך:** המסכה מהשלב הקודם נכנסת, ו-`action_at` ממיר את האינדקס שחוזר ל-`Action`. זו **הצעה** (proposed): היא עוברת עכשיו לשער הבטיחות, שיש לו את המילה האחרונה.

**סטטוס:** `[מימוש]`, `[PROP]` D-035 ו-D-038 (Proposed), ערכי ההיפר-פרמטרים הם `[REQ]` או `[PROP]` ניסיוניים ולא אושרו כאופטימליים.

## שלב 5: בדיקת אילוצי בטיחות

**קבצים:** `backend/safety/gate.py::SafetyGate.review`, `backend/safety/gate.py::SafetyDecision`, `backend/safety/gate.py::FALLBACK_ACTION`, `backend/safety/constraints.py::LevelRangeConstraint`, `backend/safety/constraints.py::SafetyContext`.

השער בלתי תלוי בסוכן. הצעה **לא חוקית** מעלה `InvalidActionError` (באג בסוכן, לא מוחלפת בשקט ב-KEEP). הצעה חוקית שאילוץ כלשהו לא מתיר מוחלפת ב-KEEP, ושמות האילוצים שדחו נרשמים:

```python
# source: backend/safety/gate.py
if not rejecting:
    return SafetyDecision(proposed_action, proposed_action, False, ())
return SafetyDecision(proposed_action, FALLBACK_ACTION, True, rejecting)
```

**קלט:** שער עם `LevelRangeConstraint((0,1,0), (3,2,2))`, מצב `(3,1,1)`, הצעה `INCREASE_ANGLE`, `SafetyContext(completed_sets=1)`.
**פלט:** `SafetyDecision(proposed_action=INCREASE_ANGLE, executed_action=KEEP, overridden=True, reasons=("level_range",))`. במצב `(2,1,1)` אותה הצעה מבוצעת כפי שהיא (`overridden=False`).

**מאיפה מגיע / לאן הולך:** ההצעה מגיעה מהסוכן (שלב 4). הפעולה **המבוצעת** (`executed_action`) עוברת לחישוב המעבר (שלב 6), ושתי הפעולות והסיבות נרשמות ב-`StepRecord` (רק לרישום). הסוכן לומד מהפעולה המבוצעת (D-037), ושאלה Q-6 (לימוד מההצעה או מהמבוצעת) נשארת **פתוחה**.

**סטטוס:** `[מימוש]`, `[SIM]` (הטווח הוא דוגמה, לא גבול קליני), D-026, D-031 ו-D-037 (Proposed).

## שלב 6: יישום מעבר

**קבצים:** `backend/core/transitions.py::apply_action`, `backend/rl/episode.py::make_transition`, `backend/rl/episode.py::TransitionResult`, `backend/rl/episode.py::StepOutcome`, `backend/rl/episode.py::TerminationReason`.

המעבר של קושי דטרמיניסטי: `s' = f(s, a_executed)`. אחר כך `make_transition` מסווג את הצעד לפי עדיפות: עצירת בטיחות, אחר כך נטישת מטופל, אחר כך סשן שהושלם, אחרת המשך:

```python
# source: backend/rl/episode.py
if safety_stop:
    outcome, reason = StepOutcome.EARLY_TERMINATION, TerminationReason.SAFETY_STOP
elif patient_stopped_early:
    outcome, reason = StepOutcome.EARLY_TERMINATION, TerminationReason.PATIENT_QUIT
elif next_set_number == sets_per_session:
    outcome = StepOutcome.SESSION_COMPLETED
else:
    outcome = StepOutcome.CONTINUE
```

**קלט:** `(2,1,1)` ו-`INCREASE_ANGLE` (ואחר כך `INCREASE_ZONE` לניגוד).
**פלט:** `(3,1,1)` (אינדקס 41, הגדרות 120° / 10° / 5), כי `apply_action` מעלה את רמת הזווית ב-1. `INCREASE_ZONE` נותן `(2,2,1)` (אינדקס 33): האזור גדל, ולכן התרגיל **קל** יותר (מלכודת שמות, D-024). על `(4,2,3)` ו-`INCREASE_ANGLE`: `InvalidActionError: action INCREASE_ANGLE is invalid in state (4, 2, 3): level out of bounds`.

**מאיפה מגיע / לאן הולך:** `next_state` נכנס לשלב 7 (הגדרות הסט הבא) ול-`StepRecord`. `TransitionResult` מחזיר `is_terminal`, `is_truncated` ו-`ends_episode`, והם נקראים בשלבים 10 ו-14. שים לב: `make_transition` נקרא **אחרי** שהמטופל שיחק את הסט (שלב 7), כי הוא צריך לדעת אם המטופל נטש.

**סטטוס:** `[מימוש]`, D-022, D-025 ו-D-030 (Proposed).

## שלב 7: הרצת סט של מטופל מדומה

**קבצים:** `backend/simulation/patient.py::SyntheticPatient`, `backend/simulation/patient.py::SyntheticPatient.start_session`, `backend/simulation/patient.py::SyntheticPatient.perform_set`, `backend/simulation/profiles.py::get_profile`.

ה-runner ממיר את `next_state` להגדרות פיזיות ונותן למטופל לשחק:

```python
# source: backend/training/runner.py
played = patient.perform_set(config.difficulty.settings_for(next_state))
observation = played.observation
```

בפנים הסימולטור מחשב לכל חזרה קיבולת אפקטיבית, דרישה יחסית, strain, סיכוי נטישה, זווית שהושגה, איכות וזמן (נוסחאות: `ALGORITHM_GUIDE.md` §4).

**קלט:** (`[SIM]`) פרופיל `intermediate`, מחולל `np.random.default_rng([2026, 5])`, `start_session()`, ואז `perform_set` על `(2,1,1)` (90°, סבילות 10°, 5 חזרות).
**פלט:** (מתוך `DATA_FLOW.md` §6, נכון ל-seed הזה ולגרסת הקוד הזו)

```text
SetObservation(required_repetitions=5, completed_repetitions=5, completed=True, early_termination=False, target_accuracy=0.8, mean_target_error_deg=4.194191678047844, movement_quality=0.9436487367458664, completion_time_s=16.46266181061393)
```

**מאיפה מגיע / לאן הולך:** ההגדרות הפיזיות מגיעות משלב 1 דרך `settings_for`. התוצאה (`SetResult`) חוזרת ל-runner, שלוקח ממנה רק את `.observation` (שלב 8). הסט הראשון של כל סשן משוחק לפני כל החלטה, ב-`INITIAL_LEVELS`.

**סטטוס:** `[מימוש]`, `[SIM]`, D-032 (Proposed). הסימולטור הוא הנחה הנדסית ולא מודל קליני.

## שלב 8: יצירת תצפיות ביצועים

**קבצים:** `backend/simulation/patient.py::SetObservation`, `backend/simulation/patient.py::LatentSnapshot`, `backend/simulation/patient.py::SetResult`.

תוצאת סט מורכבת משלושה חלקים. **ההפרדה מכוונת:** רק `observation` הוא מה שמצלמה יכלה לראות. `latent` (עייפות וקיבולת) קיים לצורכי ניתוח והסוכן לא מקבל אותו.

```python
# source: backend/simulation/patient.py
settings: ExerciseSettings
observation: SetObservation
latent: LatentSnapshot
```

**קלט:** הסט משלב 7.
**פלט:** שבעת השדות שהתגמול קורא: `required_repetitions=5`, `completed_repetitions=5`, `completed=True`, `early_termination=False`, `target_accuracy=0.8`, `movement_quality=0.9436487367458664`, `completion_time_s=16.46266181061393` (בנוסף `mean_target_error_deg=4.194191678047844`, שהתגמול לא קורא). `LatentSnapshot` של אותו סט: `session_capacity_deg=108.62345285171932`, `fatigue_end=0.08341163201085883`, ו-runner לא נוגע בו.

**מאיפה מגיע / לאן הולך:** `observation` נשמר ב-`StepRecord.observation` לניתוח עתידי, נכנס ל-`make_transition` (השדה `early_termination` הופך ל-`patient_stopped_early`, שלב 6) ול-`reward_for_step` (שלב 9). בעתיד מצלמה תייצר שדות מאותו סוג `[עתידי]`; בקוד הנוכחי אין MediaPipe.

**סטטוס:** `[מימוש]`, `[SIM]`, D-032 (Proposed).

## שלב 9: חישוב רכיבי התגמול

**קבצים:** `backend/training/runner.py::reward_outcome_of`, `backend/reward/set_reward.py::reward_for_step`, `backend/reward/set_reward.py::RewardBreakdown`, `backend/reward/set_reward.py::time_score`, `backend/reward/set_reward.py::simulation_example_reward_config`.

קודם ה-runner ממפה את תוצאת הצעד (`StepOutcome`, `TerminationReason`) ל-`RewardOutcome`. אחר כך `reward_for_step` מחשבת ארבעה ציונים בין 0 ל-1 (דיוק, איכות, זמן, השלמה), מכפילה במשקלות, ומוסיפה בונוס או קנס לפי התוצאה:

```python
# source: backend/reward/set_reward.py
seconds_per_rep = seconds / done if done > 0 else 0.0
time_part = time_score(seconds_per_rep, config.time_score) if done > 0 else 0.0
completion_score = done / required  # s_comp = m / R
```

ציון הזמן ליניארי בין 4 ל-12 שניות לחזרה (`[SIM]`). מונח "אתגר אופטימלי" (challenge) **כבוי** כברירת מחדל. נתון חסר נותן 0, נתון פגום מעלה `InvalidObservationError`.

**קלט:** (דוגמה E1 מ-`docs/RESEARCH_NOTES.md` §8) 5 מתוך 5 חזרות, דיוק 0.8, איכות 0.7, זמן כולל 25 שניות, תוצאה CONTINUE.
**פלט:** זמן לחזרה 5 שניות, ולכן ציון זמן (12 − 5) / (12 − 4) = 0.875, וסך הכל 0.8 + 0.7 + 0.875 + 1.0 = **3.375**. אותה תצפית בסיום סשן מוצלח (SESSION_COMPLETED) נותנת **4.375** (בונוס 1). דוגמה E3: נטישה אחרי 2 חזרות מתוך 5, דיוק 0.5, איכות 0.6, 14 שניות: 0.5 + 0.6 + 0.625 + 0.4 − 5 = **-2.875**.

**על הסט האמיתי משלב 7:** 16.46 שניות לחמש חזרות הן 3.29 שניות לחזרה, מתחת ל-4, לכן ציון הזמן 1.0 וסך הכל 0.8 + 0.9436487367458664 + 1.0 + 1.0 = `3.7436487367458664`.

**מאיפה מגיע / לאן הולך:** `observation` מגיע משלב 8, `outcome` משלב 6. ה-runner לוקח רק `.total` (`reward = reward_for_step(...).total`) ומעביר אותו ל-`learn`. שאר הרכיבים נשארים ב-`RewardBreakdown` לדיווח. הקוד מסמן את התגמול במפורש כניסיוני: מדד קליני לא הוגדר (A-6).

**סטטוס:** `[מימוש]`, `[PROP]` D-034 (Proposed), `[SIM]`: כל המשקלות והספים.

## שלב 10: עדכון טבלת Q

**קבצים:** `backend/rl/q_learning.py::QLearningAgent.learn`, `backend/rl/q_learning.py::QLearningAgent.update`, `backend/rl/q_learning.py::QLearningAgent.td_target`.

`learn` מבצעת עדכון TD אחד ורושמת מונים. מטרת ה-TD היא `y = r` בצעד terminal, ואחרת `y = r + gamma * max` על הפעולות המותרות **במצב הבא** (גם בצעד truncated):

```python
# source: backend/rl/q_learning.py
if terminal:
    return reward  # y = r: nothing follows a terminal step
...
next_value = float(self._q[next_state][next_mask].max())
return reward + self._config.discount * next_value
```

ואז העדכון עצמו:

```python
# source: backend/rl/q_learning.py
delta = target - old_value  # TD error: delta = y - Q(s, a)
new_value = old_value + self._config.learning_rate * (target - old_value)
```

**קלט:** טבלה (60, 7) מאופסת, alpha = 0.1, gamma = 0.9. הצעד `(29, INCREASE_ANGLE)` עם תגמול 3.375 והמצב הבא 41:
**פלט:** שלוש קריאות ברצף.
1. `learn(29, 1, 3.375, 41, mask, terminal=False, truncated=False)`: y = 3.375 + 0.9·0 = 3.375, והעדכון נותן `Q[29,1]` = 0.1·3.375 = **0.3375**.
2. `learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)`: צעד סוף, y = 4.375, `Q[41,2]` = **0.4375** (ה-mask הוא `None`, כי אין החלטה הבאה).
3. שוב הצעד הראשון: y = 3.375 + 0.9·0.4375 = 3.76875, והעדכון נותן `Q[29,1]` = 0.3375 + 0.1·(3.76875 − 0.3375) = **0.680625**.

ניגוד: אילו הקריאה השלישית הייתה terminal, y = 3.375 והתוצאה **0.64125**. ההבדל הוא בדיוק האיבר `gamma * max`.

**מאיפה מגיע / לאן הולך:** `learn` מקבל מה-runner את `state_index`, `action_index(executed)`, התגמול משלב 9, `next_index`, מסכת המצב הבא (`None` בצעד terminal) והדגלים מ-`TransitionResult`. הטבלה היא המקום היחיד שנשמרת בו הלמידה, והיא נקראת בשלב 4 ובהערכה (`greedy_action`).

**סטטוס:** `[מימוש]`, `[PROP]` D-035 ו-D-037 (Proposed). alpha = 0.1 ו-gamma = 0.9 הם `[REQ]` מהמפרט, ומקור alpha אינו ידוע (A-7).

## שלב 11: עדכון מודל Dyna-Q

**קבצים:** `backend/rl/dyna_q.py::DynaQAgent.learn`, `backend/rl/dyna_q.py::ModelOutcome`, `backend/rl/dyna_q.py::DynaQAgent.observed_pairs`, `backend/rl/dyna_q.py::ModelKind`, `backend/rl/dyna_q.py::DynaQConfig`.

`DynaQAgent` יורש מ-`QLearningAgent` ודורס רק את `learn`: (1) עדכון ישיר (השלב הקודם), (2) עדכון המודל, (3) תכנון. המודל זוכר מה נצפה אחרי כל זוג `(s, a)` אמיתי:

```python
# source: backend/rl/dyna_q.py
outcome = ModelOutcome(float(reward), next_state, stored_mask, terminal, truncated)
pair = (state, action)
if pair not in self._model:
    self._observed_pairs.append(pair)
    self._model[pair] = [outcome]
elif self._dyna.model_kind is ModelKind.LAST_OBSERVATION:
    self._model[pair] = [outcome]  # overwrite: only the latest outcome is remembered
```

ב-`ModelKind.LAST_OBSERVATION` (בסיס) נשמר רק הצעד האחרון לכל זוג. ב-`ModelKind.ALL_OUTCOMES` (אפשרות) נשמרים כולם, והתכנון בוחר אחד באקראי.

**קלט:** סוכן Dyna-Q חדש עם `DynaQConfig(planning_steps=1)`, הקריאה `learn(29, 1, 3.375, 41, mask, terminal=False, truncated=False)`.
**פלט:** `observed_pairs == ((29, 1),)`, ו-`model_outcomes(29, 1)` מחזיר תוצאה אחת: תגמול 3.375, מצב הבא 41. מסכת המצב הבא נשמרת כהעתק קפוא (read-only), כי ה-runner עלול להשתמש שוב במערך שלו.

**מאיפה מגיע / לאן הולך:** הקלט זהה לקלט של `QLearningAgent.learn` (ה-runner לא יודע איזה סוכן מולו: `LearningAgent` הוא Protocol). הזוגות שנצפו הם האוכלוסייה שממנה שלב 12 דוגם. זוג שלא נצפה לעולם לא מתעדכן, ושורה שלא עודכנה נשארת בדיוק Q0.

**סטטוס:** `[מימוש]`, `[PROP]` D-039 (Proposed), מספר צעדי התכנון הוא ערך ניסיוני.

## שלב 12: ביצוע צעדי תכנון

**קבצים:** `backend/rl/dyna_q.py::DynaQAgent.plan`, `backend/rl/dyna_q.py::DynaQAgent.plan_pair`, `backend/training/runner.py::make_streams`, `backend/training/runner.py::TrainingStreams`.

התכנון חוזר n פעמים: דוגם זוג שנצפה (אחיד), שולף את התוצאה השמורה ומריץ **את אותו** `update` של Q-Learning:

```python
# source: backend/rl/dyna_q.py
for _ in range(steps):
    index = int(self._planning_rng.integers(len(self._observed_pairs)))
    state, action = self._observed_pairs[index]
    self.plan_pair(state, action)
```

התכנון משתמש במחולל **נפרד**. `make_streams` יוצר שלושה זרמים עצמאיים מ-seed אחד, כך שהוספת הגרלת תכנון לא משנה את מספרי המטופל:

```python
# source: backend/training/runner.py
patient_seed, exploration_seed, planning_seed = np.random.SeedSequence(seed).spawn(3)
```

**קלט:** אותו סוכן משלב 11 (`planning_steps=1`), אחרי הצעד הראשון בלבד.
**פלט:** העדכון הישיר נותן 0.3375. הזוג היחיד שנצפה הוא `(29, 1)`, ולכן התכנון מעדכן אותו שוב באותו יעד 3.375 (`max Q[41, .]` עדיין 0): `Q[29,1]` = 0.3375 + 0.1·(3.375 − 0.3375) = **0.64125** = (1 − 0.9²)·3.375. המונים: `planning_updates == 1` ו-`real_steps == 1`. עדכון אחד אמיתי הפך כאן לשניים: זו ההשפעה של תכנון על יעד קבוע, ולכן Q-values של Dyna-Q ושל Q-Learning אינם ניתנים להשוואה ישירה (`ALGORITHM_GUIDE.md`, נושא 10).

עם `DynaQConfig(planning_steps=0)` לא מתבצע תכנון, והסוכן זהה ל-`QLearningAgent` (אותה טבלה, אותן הגרלות).

**מאיפה מגיע / לאן הולך:** המודל משלב 11 מזין את התכנון. התוצאה היא ערכי Q מעודכנים שישפיעו על ההחלטה הבאה (שלב 13). המונים `real_steps` ו-`planning_updates` נאספים ל-`TrainingLog` (שלב 14).

**סטטוס:** `[מימוש]`, `[PROP]` D-038 ו-D-039 (Proposed).

## שלב 13: בחירת הפעולה הבאה

**קבצים:** `backend/training/runner.py::run_episode`, `backend/training/evaluation.py::GreedyAgentPolicy.propose`, `backend/training/evaluation.py::run_policy_episode`.

אחרי הלמידה הלולאה ממשיכה: אם הצעד לא סיים את הסשן, `state = next_state`, ובאיטרציה הבאה נבנה `SafetyContext(completed_sets=t)` חדש, מסכה חדשה ו-`select_action` חדש:

```python
# source: backend/training/runner.py
if transition.ends_episode:
    break
state = next_state
```

בהערכה של מדיניות קפואה אין `select_action` ואין `learn`. המדיניות מציעה לפי הטבלה בלבד:

```python
# source: backend/training/evaluation.py
return action_at(self._agent.greedy_action(self._space.index_of(state), mask))
```

**קלט:** סשן אימון אחד, seed 2026, פרופיל `intermediate`, N = 5, שער ללא אילוצים (אפסילון 0.9 והטבלה עדיין ריקה, ולכן ההצעות כמעט אקראיות). הרצה אמיתית של `run_training` (נכון לגרסת הקוד הזו):

| t | מצב (אינדקס) | הצעה ומבוצעת | מצב הבא (אינדקס) | תוצאה | תגמול |
|---|--------------|---------------|-------------------|--------|--------|
| 1 | (2,1,1) (29) | DECREASE_ZONE | (2,0,1) (25) | CONTINUE | 3.4860 |
| 2 | (2,0,1) (25) | KEEP | (2,0,1) (25) | CONTINUE | 3.9391 |
| 3 | (2,0,1) (25) | KEEP | (2,0,1) (25) | CONTINUE | 3.1059 |
| 4 | (2,0,1) (25) | KEEP | (2,0,1) (25) | SESSION_COMPLETED | 4.8617 |

**פלט:** ארבע החלטות לסשן של חמישה סטים (החלטה לפני כל סט מ-2 עד 5). הסשן הראשון הסתיים ב-SESSION_COMPLETED וסך התגמול **15.3926**.

**מאיפה מגיע / לאן הולך:** `next_state` מהשלב הקודם הופך ל-`state`. ב-`run_policy_episode` אותה לולאה מופיעה בלי למידה ו-`StepRecord.epsilon` הוא 0.0. כל מספר בטבלה הוא `[SIM]` ותלוי ב-seed.

**סטטוס:** `[מימוש]`, `[PROP]` D-036 ו-D-040 (Proposed).

## שלב 14: סיום או הפסקת הסשן

**קבצים:** `backend/training/runner.py::run_episode`, `backend/training/runner.py::EpisodeLog`, `backend/training/runner.py::TrainingLog`, `backend/training/runner.py::run_training`, `backend/training/runner.py::EpsilonDecayTrigger`.

הסשן נגמר ב-`break` של `transition.ends_episode` (נטישה, עצירת בטיחות או הסט האחרון), או אחרי N-1 החלטות. אז מתקדם לוח הזמנים של epsilon (בברירת המחדל רק אחרי סשן שהושלם בהצלחה) ומוחזר `EpisodeLog`:

```python
# source: backend/training/runner.py
last_outcome = steps[-1].reward_outcome
if config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE or (
    last_outcome is RewardOutcome.SESSION_COMPLETED
):
    agent.decay_epsilon()
return EpisodeLog(episode=episode, first_set_quit=False, steps=tuple(steps))
```

אם המטופל נטש כבר בסט 1, אין החלטה, אין צעד ואין למידה: `EpisodeLog(first_set_quit=True, steps=())`. `run_training` מריץ את כל הסשנים עם **אותו** אובייקט מטופל (הוא משתפר בין סשנים) ומחזיר `TrainingLog` עם הפרשי המונים של הריצה.

**קלט:** שלושה סשנים של הריצה משלב 13 (`TrainingConfig(..., sets_per_session=5, episodes=3)`).
**פלט:** `real_steps == 12`, `planning_updates == 0`, `override_count == 0`. כל שלושת הסשנים הסתיימו ב-SESSION_COMPLETED, ולכן `decay_count == 3` ו-epsilon ירד מ-0.9 ל-0.8997300269991.

טבלת התוצאות האפשריות של צעד (מ-`DATA_FLOW.md` §7):

| outcome | reason | terminal | truncated | bootstrap |
|---------|--------|----------|-----------|-----------|
| CONTINUE | אין | לא | לא | כן |
| SESSION_COMPLETED | אין | כן | לא | לא |
| EARLY_TERMINATION | PATIENT_QUIT | כן | לא | לא |
| EARLY_TERMINATION | SAFETY_STOP | לא | כן | כן |

**מאיפה מגיע / לאן הולך:** `TrainingLog` ו-`EpisodeLog` עוברים לשכבת הניסויים (`experiments/train_agent.py`, `experiments/run_experiments.py`) שמדפיסה אותם ומחשבת מדדים. החבילות `backend` אינן מייבאות את `experiments`. הנטישה והעצירה נבדלות: נטישה היא terminal (דינמיקת המטופל), עצירת בטיחות היא truncated (כלל חיצוני), ושאלה Q-16 פתוחה.

**סטטוס:** `[מימוש]`, `[PROP]` D-030, D-036 ו-D-038 (Proposed).

## מה לא קורה בקוד

כדי שלא תגיד בהגנה משהו שאינו נכון, הנה מה שהקוד **לא** עושה:

- **אין מצלמה ואין MediaPipe.** התצפיות מגיעות מסימולטור. חיבור עתידי `[עתידי]` יחליף את `SessionPatient` במקור שמייצר אותם שדות תצפית.
- **אין Model B** (מצב עם פרוקסי עייפות), D-008 Proposed וממתין לאישור אקדמי. מצב הוא רק שלוש רמות.
- **אין כלל עצירת בטיחות.** `safety_stop_rule` ב-`run_episode` הוא וו לבדיקות ולסימולציה של נתיב ה-truncation בלבד. ברירת המחדל `None` לא עוצרת לעולם, ואין כלל מאושר.
- **אין אינדקס סט במצב.** המצב אינו כולל את מספר הסט, ולכן אותו `(s, a)` יכול להיות CONTINUE בהחלטה מוקדמת ו-terminal בהחלטה האחרונה: התהליך אינו Markov במלואו (`ALGORITHM_GUIDE.md`, נושא 11).
- **העדכון משתמש בפעולה המבוצעת**, לא בפעולה שהוצעה (D-037). האם לעדכן מההצעה היא שאלה Q-6, והיא פתוחה.
- **אין API, מסד נתונים או frontend**: `[עתידי]`.
- **התגמול אינו מדד קליני.** כל המשקלות והספים `[SIM]`, וגם התוצאות שנמדדות בסימולציה אינן ראיה לתועלת קלינית.

**שתי פונקציות בשם `greedy_path`:** `experiments/train_agent.py::greedy_path` מחזירה רשימה של tuple (למדפיס של ה-CLI), ו-`backend/training/evaluation.py::greedy_path` מחזירה tuple של מצבים (`DifficultyState`) לניתוח. אל תבלבל ביניהן.

## מפת סיכום: שלב, חבילה, סוג הנתון שעובר

| שלב | חבילה | מה עובר הלאה |
|-----|-------|---------------|
| 1 | `backend.core` | `DifficultyConfig` |
| 2 | `backend.core`, `backend.rl` | `DifficultyState` ומספר שלם (אינדקס) |
| 3 | `backend.core`, `backend.safety`, `backend.training` | מסכה בוליאנית |
| 4 | `backend.rl` | אינדקס פעולה (הצעה) |
| 5 | `backend.safety` | `SafetyDecision` (הפעולה המבוצעת) |
| 6 | `backend.core`, `backend.rl` | `DifficultyState` הבא ו-`TransitionResult` |
| 7-8 | `backend.simulation` | `SetResult` ובתוכו `SetObservation` |
| 9 | `backend.reward`, `backend.training` | מספר ממשי אחד (התגמול) |
| 10-12 | `backend.rl` | טבלת Q מעודכנת, מונים |
| 13-14 | `backend.training` | `StepRecord`, `EpisodeLog`, `TrainingLog` |
