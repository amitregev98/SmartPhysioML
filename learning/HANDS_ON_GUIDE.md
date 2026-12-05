# HANDS_ON_GUIDE: תרגילים מעשיים

מטרת המסמך: להבין את המערכת דרך שינוי פרמטר אחד בכל פעם והסתכלות על התוצאה. כל תרגיל רץ בפחות משנייה על מחשב הפיתוח, ואף תרגיל לא דורש לערוך קוד תחת `backend/`.

> **סימונים.** `[מימוש]` = קיים בקוד. `[SIM]` = ערך לסימולציה בלבד, **לא ערך קליני**. `[REQ]` = ערך מהאפיון. `[PROP]` = הצעה הנדסית שלא אושרה. החלטות D-020..D-044 הן **Proposed** (לא אושרו), ורק D-016..D-019 אושרו (תשתית פיתוח בלבד).
> המערכת היא אב-טיפוס מחקרי. היא אינה מכשיר רפואי ואסור להשתמש בה להחלטות קליניות. כל המספרים כאן הם סינתטיים.
> המקרא המלא נמצא ב-[START_HERE](START_HERE.md). מצב הפרויקט כרגע: [CURRENT_STATE](CURRENT_STATE.md).

## תוכן עניינים
1. איך עובדים
2. תרגילים 1-12
3. טבלת כיסוי הנושאים
4. בדיקה סופית

## 1. איך עובדים

כל הפקודות הן ב-PowerShell, משורש המאגר, עם ה-venv הקיים (לא ליצור venv חדש).

- **פקודות CLI** (תרגילים 2, 3, 8, 10, 11, 12) רצות כמו שהן ואינן כותבות קבצים (חוץ מתרגיל 12).
- **סקריפטים קצרים (snippets)** נשמרים בתיקייה `results/hands_on/`. התיקייה מתעלמת מ-git (`results/*` ב-`.gitignore`; בדיקה: `git check-ignore -v results/hands_on/x.py`), לכן אי אפשר לכלול בטעות קובץ תרגיל ב-commit. יצירה:

```powershell
New-Item -ItemType Directory -Force results/hands_on
```

- הרצת סקריפט: `$env:PYTHONPATH="."; .venv\Scripts\python.exe results/hands_on/<שם>.py`. המשתנה `PYTHONPATH` נחוץ כדי ש-`import backend` יעבוד מתוך תיקיית משנה.
- **כלל ברזל:** לא עורכים `backend/**` בשביל תרגיל. אין דגלי CLI ל-alpha, gamma, epsilon ומשקלי reward (החלטה: RD-1), ולכן התרגילים 4-7 הם סקריפטים שבונים את ההגדרות מהבנאים הציבוריים.
- **מה אפשר לצפות:** כל פלט מצוין עם seed ועם "נכון לגרסת הקוד הזו". מספרים מדויקים תלויים ב-seed ובגרסה. מה שחשוב הוא **הכיוון** (המשפט האיכותי תחת "איך לפרש"), והוא נכון גם ל-seed אחר. פלט של ריצה אחת הוא הדגמה, לא ניסוי (ראה `EXPERIMENTS_GUIDE.md`).
- **ביטול:** פקודות CLI אינן משאירות מצב. סקריפט מבטלים בהסרת הקובץ `results/hands_on/<שם>.py`.

## 2. תרגילים

### תרגיל 1: רמות קושי

**קובץ לפתוח:** `backend/core/difficulty.py`, הפונקציה `simulation_example_config` ו-`experiments/demo_simulation.py`.

**מה לבדוק:** `backend/core/difficulty.py::DifficultyConfig` (שלוש סדרות ערכים פיזיים עולות ממש) ו-`backend/rl/spaces.py::StateSpace` (מספר המצבים). כמה מצבים יש, וכמה פעולות חוקיות יש בכל מצב.

**פרמטר לשינוי:** `target_angles_deg` `[SIM]`: מ-5 רמות (30, 60, 90, 120, 150) ל-4 רמות (30, 60, 90, 120). הערכים הפיזיים `[SIM]`, לא ערכים קליניים.

**פקודה:** שמרו כ-`results/hands_on/ex01_levels.py` והריצו אותו.

```python
# snippet
from collections import Counter

from backend.core.difficulty import DifficultyConfig, simulation_example_config
from backend.core.transitions import valid_actions
from backend.rl.spaces import StateSpace

standard = simulation_example_config()
four_angles = DifficultyConfig(
    target_angles_deg=(30, 60, 90, 120),
    target_zone_tolerances_deg=(5, 10, 15),
    repetition_counts=(3, 5, 7, 10),
)
for name, config in (("standard", standard), ("four_angles", four_angles)):
    space = StateSpace(config)
    counts = Counter(len(valid_actions(state, config)) for state in space)
    print(name, "level_counts =", config.level_counts, "states =", space.size, "valid-action histogram =", sorted(counts.items()))
```

אפשר גם לראות את התצורה הסטנדרטית בהדגמה: `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026` (סעיפים [1] ו-[2]).

**התנהגות צפויה:** (נכון לגרסת הקוד הזו; אין כאן אקראיות)

```text
standard level_counts = (5, 3, 4) states = 60 valid-action histogram = [(4, 8), (5, 24), (6, 22), (7, 6)]
four_angles level_counts = (4, 3, 4) states = 48 valid-action histogram = [(4, 8), (5, 20), (6, 16), (7, 4)]
```

**איך לפרש:** המצבים הם מכפלה של מספר הרמות (5x3x4 = 60, 4x3x4 = 48), ולכן כל רמה נוספת בממד אחד מגדילה את טבלת Q פי המספר הזה. בשני המקרים יש 8 מצבי פינה עם 4 פעולות חוקיות בלבד. המצבים עם 7 פעולות חוקיות הם אלו שבפנים בכל שלושת הממדים (3x1x2 = 6 במצב הסטנדרטי, 2x1x2 = 4 עם 4 זוויות). הפעולות החוקיות מחושבות מהרמות בלבד, בלי קשר לערכים הפיזיים.

**איך לבטל:** מחיקת `results/hands_on/ex01_levels.py`. שום קובץ בפרויקט לא השתנה.

### תרגיל 2: פרופילי מטופל

**קובץ לפתוח:** `backend/simulation/profiles.py` (הפונקציה `get_profile` והטבלה של ששת הפרופילים).

**מה לבדוק:** `backend/simulation/profiles.py::PatientProfile`. פרופיל `limited` מול `intermediate` באותו סוכן ואותו seed. הפרופילים הם ערכי `[SIM]`, לא מודלים של מטופלים אמיתיים.

**פרמטר לשינוי:** `--profile limited` מול `--profile intermediate`.

**פקודה:**

```powershell
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile limited --episodes 100 --seed 2026
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 100 --seed 2026
```

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו; עמודות `completed`, `patient_quits`, `first_set_quits`)

```text
limited       1-50    completed 13  patient_quits 29  first_set_quits 8
limited       51-100  completed 19  patient_quits 28  first_set_quits 3
intermediate  1-50    completed 50  patient_quits 0   first_set_quits 0
intermediate  51-100  completed 50  patient_quits 0   first_set_quits 0
```

**איך לפרש:** אצל `limited` הקיבולת החבויה נמוכה מהדרישה, ולכן הרבה סשנים נגמרים בנטישה (הסוכן לא רואה את הקיבולת, רק את התוצאה). אצל `intermediate` אין נטישות באף סשן. זו הסיבה שפרופילים שונים דורשים בדיקה נפרדת. הפרופיל הוא קלט לסימולטור, לא משהו שהסוכן יודע עליו. תוצאה של ריצה אחת אינה השוואה סטטיסטית.

**איך לבטל:** אין מצב לבטל. הפקודות רק מדפיסות.

### תרגיל 3: Seeds

**קובץ לפתוח:** `backend/training/runner.py`, הפונקציה `make_streams`.

**מה לבדוק:** `backend/training/runner.py::make_streams` יוצרת שלושה מחוללי מספרים אקראיים עצמאיים מ-seed אחד: `patient` (הסימולטור), `exploration` (בחירת פעולה של הסוכן) ו-`planning` (תכנון של Dyna-Q). לכן אותו seed נותן אותה ריצה בדיוק.

**פרמטר לשינוי:** `--seed`: 2026 פעמיים, ואז 7.

**פקודה:**

```powershell
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile limited --episodes 100 --seed 2026 > a.txt
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile limited --episodes 100 --seed 2026 > b.txt
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile limited --episodes 100 --seed 7 > c.txt
fc.exe a.txt b.txt
fc.exe a.txt c.txt
Remove-Item a.txt, b.txt, c.txt
```

**התנהגות צפויה:** (נכון לגרסת הקוד הזו) `fc.exe a.txt b.txt` מדפיס `FC: no differences encountered`. `fc.exe a.txt c.txt` מדפיס בלוקים של הבדלים שמתחילים ב-`***** a.txt` (ב-Windows PowerShell 5 ההפניה `>` כותבת UTF-16, ולכן השורות עצמן עלולות להיראות מנוקדות; מה שחשוב הוא ההודעה על חוסר הבדלים). עם seed 7, בשני הבלוקים: `completed 22 / patient_quits 25 / first_set_quits 3` ואז `14 / 30 / 6`, צעדי למידה `real steps = 238` (ב-seed 2026: 249), והנתיב החמדני מתחיל ב-`DECREASE_ANGLE` (ב-seed 2026 הוא מתחיל ב-`DECREASE_REPS`).

**איך לפרש:** seed קבוע = שחזוריות מלאה, וזה מה שמאפשר לאמת תוצאה ולבדוק אותה. seed אחר = מטופל אחר ואקראיות אחרת, ולכן מספרים שונים. לכן תוצאה אמיתית דורשת הרבה replicates (ראה `EXPERIMENTS_GUIDE.md`) ולא ריצה אחת.

**איך לבטל:** `Remove-Item a.txt, b.txt, c.txt` (הפקודה האחרונה למעלה כבר עושה זאת).

### תרגיל 4: משקלי reward

**קובץ לפתוח:** `backend/reward/set_reward.py`, הפונקציות `simulation_example_reward_config` ו-`reward_for_step`.

**מה לבדוק:** `backend/reward/set_reward.py::RewardConfig` (משקלים `[SIM]`: accuracy, movement quality, time, completion, בונוס סיום סשן ו-`quit_penalty`). אותה תצפית, משקלים שונים.

**פרמטר לשינוי:** `time_weight` (1.0 ל-0.0 ול-3.0) ו-`quit_penalty` (5.0 ל-0.0) `[SIM]`. אין דגל CLI, לכן משתמשים ב-`dataclasses.replace` (RD-1).

**פקודה:** שמרו כ-`results/hands_on/ex04_reward.py` והריצו.

```python
# snippet
import dataclasses

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import RewardOutcome, reward_for_step, simulation_example_reward_config
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetObservation, SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training import TrainingConfig, make_streams, run_training

base = simulation_example_reward_config()
variants = {
    "default": base,
    "time_weight=0": dataclasses.replace(base, time_weight=0.0),
    "time_weight=3": dataclasses.replace(base, time_weight=3.0),
    "quit_penalty=0": dataclasses.replace(base, quit_penalty=0.0),
}
continuing = SetObservation(5, 5, True, False, 0.8, 2.0, 0.7, 25.0)
quitting = SetObservation(5, 2, False, True, 0.5, 3.0, 0.6, 14.0)
for name, config in variants.items():
    cont = reward_for_step(continuing, RewardOutcome.CONTINUE, config).total
    quit_ = reward_for_step(quitting, RewardOutcome.PATIENT_QUIT, config).total
    print(f"{name:15s} CONTINUE = {cont:.4f}   PATIENT_QUIT = {quit_:.4f}")

difficulty = simulation_example_config()
for name in ("default", "quit_penalty=0"):
    streams = make_streams(2026)
    config = TrainingConfig(difficulty, variants[name], DifficultyState(2, 1, 1), 5, 100)
    agent = QLearningAgent(60, 7, spec_example_config(), streams.exploration)
    patient = SyntheticPatient(get_profile("limited"), streams.patient)
    log = run_training(agent, patient, SafetyGate(difficulty), config)
    mean_reward = sum(e.total_reward for e in log.episodes) / len(log.episodes)
    print(f"{name:15s} limited, 100 episodes: mean reward per episode = {mean_reward:.3f}   Q min = {agent.q_table.min():.3f}")
```

אפשר גם לראות את הוספת ה-challenge ב-CLI: `.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --reward challenge --profile limited --episodes 100 --seed 2026` (ההדפסה כוללת `reward: challenge [SIM]` ואזהרה שהרצועה היא יעד קושי שלא אושר).

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו)

```text
default         CONTINUE = 3.3750   PATIENT_QUIT = -2.8750
time_weight=0   CONTINUE = 2.5000   PATIENT_QUIT = -3.5000
time_weight=3   CONTINUE = 5.1250   PATIENT_QUIT = -1.6250
quit_penalty=0  CONTINUE = 3.3750   PATIENT_QUIT = 2.1250
default         limited, 100 episodes: mean reward per episode = 3.312   Q min = -1.073
quit_penalty=0  limited, 100 episodes: mean reward per episode = 7.064   Q min = 0.000
```

`3.3750` ו-`-2.8750` הם הערכים של דוגמאות E1 ו-E3 ב-`ALGORITHM_GUIDE.md`.

**איך לפרש:** משקל גדול לזמן מעלה גם את הצעד שבו המטופל נוטש (`-1.6250`), כי רכיב הזמן חיובי. עם `quit_penalty=0` נטישה נותנת reward **חיובי** (`2.1250`): הסוכן לא היה מבחין בין נטישה להמשך. זו הסיבה שהקנס חייב לעלות על סכום המשקלים (בברירת המחדל 5.0 מול 4.0). שימו לב: ממוצעי reward של שתי הגדרות reward שונות **אינם ברי-השוואה** (הסולם שונה). וגם reward גבוה אינו הוכחה ליתרון שיקומי (ראה `EXPERIMENTS_GUIDE.md`).

**איך לבטל:** מחיקת `results/hands_on/ex04_reward.py`.

### תרגיל 5: קצב למידה alpha

**קובץ לפתוח:** `backend/rl/q_learning.py`, המחלקה `QLearningConfig` והמתודה `QLearningAgent.update`.

**מה לבדוק:** `backend/rl/q_learning.py::QLearningConfig.learning_rate`. הנוסחה `Q <- Q + alpha * (y - Q)`. alpha הוא `[REQ]` 0.1 בהגדרת האפיון, והתרגיל מראה מה קורה בערכים אחרים.

**פרמטר לשינוי:** `learning_rate` ל-0.1 (ברירת מחדל), 0.5, 1.0 ו-0.01 `[REQ]` לברירת המחדל, יתר הערכים לניסוי בלבד.

**פקודה:** שמרו כ-`results/hands_on/ex05_alpha.py` והריצו.

```python
# snippet
import numpy as np

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import simulation_example_reward_config
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training import TrainingConfig, make_streams, run_training

ALL_TRUE = np.ones(7, dtype=bool)
epsilon = EpsilonSchedule(0.9, 0.9999, 0.0)

print("first update of W-4 (reward 3.375, Q0 = 0):")
for alpha in (0.1, 0.5, 1.0):
    agent = QLearningAgent(60, 7, QLearningConfig(alpha, 0.9, epsilon), np.random.default_rng(1))
    agent.learn(29, 1, 3.375, 41, ALL_TRUE, terminal=False, truncated=False)
    print(f"  alpha = {alpha}: Q[29, 1] = {agent.q_table[29, 1]}")

difficulty = simulation_example_config()
print("training, limited, seed 2026, 100 episodes:")
for alpha in (0.01, 0.1, 0.5, 1.0):
    streams = make_streams(2026)
    config = TrainingConfig(difficulty, simulation_example_reward_config(), DifficultyState(2, 1, 1), 5, 100)
    agent = QLearningAgent(60, 7, QLearningConfig(alpha, 0.9, epsilon), streams.exploration)
    patient = SyntheticPatient(get_profile("limited"), streams.patient)
    run_training(agent, patient, SafetyGate(difficulty), config)
    updated = agent.q_table[agent.update_counts > 0]
    print(f"  alpha = {alpha:<4}: updated entries min = {updated.min():7.3f}  max = {updated.max():7.3f}  mean = {updated.mean():6.3f}")
```

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו)

```text
first update of W-4 (reward 3.375, Q0 = 0):
  alpha = 0.1: Q[29, 1] = 0.3375
  alpha = 0.5: Q[29, 1] = 1.6875
  alpha = 1.0: Q[29, 1] = 3.375
training, limited, seed 2026, 100 episodes:
  alpha = 0.01: updated entries min =  -0.230  max =   0.486  mean =  0.049
  alpha = 0.1 : updated entries min =  -1.073  max =   3.267  mean =  0.466
  alpha = 0.5 : updated entries min =  -2.500  max =  11.411  mean =  2.372
  alpha = 1.0 : updated entries min =  -5.000  max =  22.866  mean =  5.516
```

**איך לפרש:** בעדכון הראשון מ-Q = 0, הערך החדש הוא alpha כפול הטעות: 0.1 כפול 3.375 הוא `0.3375` (ה-W-4 של `ALGORITHM_GUIDE.md`), 0.5 כפול 3.375 הוא `1.6875`, ו-alpha = 1 מחליף את הערך כולו. alpha קטן = למידה איטית ויציבה, alpha גדול = קפיצות גדולות וערכים שמושפעים מכל צעד אקראי (טווח הערכים גדל). ההגדרה alpha = 0.1 היא `[REQ]`, אבל זה לא אומר שהיא אופטימלית למערכת הזו.

**איך לבטל:** מחיקת `results/hands_on/ex05_alpha.py`.

### תרגיל 6: מקדם היוון gamma

**קובץ לפתוח:** `backend/rl/q_learning.py`, המתודה `QLearningAgent.td_target`.

**מה לבדוק:** `backend/rl/q_learning.py::QLearningConfig.discount`. gamma קובע כמה הערך של המצב הבא נכנס ליעד: `y = r + gamma * max Q(s')`. gamma = 0.9 הוא `[REQ]`.

**פרמטר לשינוי:** `discount` ל-0.0, 0.9 ו-1.0.

**פקודה:** שמרו כ-`results/hands_on/ex06_gamma.py` והריצו.

```python
# snippet
import numpy as np

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import simulation_example_reward_config
from backend.rl.q_learning import QLearningAgent, QLearningConfig, spec_example_config
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training import TrainingConfig, make_streams, run_training

ALL_TRUE = np.ones(7, dtype=bool)
epsilon = spec_example_config().epsilon

print("W-4 sequence (a) then (b) then (c) with different gamma:")
for gamma in (0.0, 0.9, 1.0):
    agent = QLearningAgent(60, 7, QLearningConfig(0.1, gamma, epsilon), np.random.default_rng(1))
    agent.learn(29, 1, 3.375, 41, ALL_TRUE, terminal=False, truncated=False)
    agent.learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)
    agent.learn(29, 1, 3.375, 41, ALL_TRUE, terminal=False, truncated=False)
    print(f"  gamma = {gamma}: Q[29, 1] after the third update = {agent.q_table[29, 1]}")

difficulty = simulation_example_config()
print("training, limited, seed 2026, 100 episodes:")
for gamma in (0.0, 0.9):
    streams = make_streams(2026)
    config = TrainingConfig(difficulty, simulation_example_reward_config(), DifficultyState(2, 1, 1), 5, 100)
    agent = QLearningAgent(60, 7, QLearningConfig(0.1, gamma, epsilon), streams.exploration)
    patient = SyntheticPatient(get_profile("limited"), streams.patient)
    run_training(agent, patient, SafetyGate(difficulty), config)
    updated = agent.q_table[agent.update_counts > 0]
    print(f"  gamma = {gamma}: updated entries min = {updated.min():.3f}  max = {updated.max():.3f}  mean = {updated.mean():.3f}")
```

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו)

```text
W-4 sequence (a) then (b) then (c) with different gamma:
  gamma = 0.0: Q[29, 1] after the third update = 0.6412500000000001
  gamma = 0.9: Q[29, 1] after the third update = 0.680625
  gamma = 1.0: Q[29, 1] after the third update = 0.685
training, limited, seed 2026, 100 episodes:
  gamma = 0.0: updated entries min = -1.553  max = 2.379  mean = 0.346
  gamma = 0.9: updated entries min = -1.073  max = 3.267  mean = 0.466
```

**איך לפרש:** `0.680625` הוא ערך W-4(c) מ-`ALGORITHM_GUIDE.md`. עם gamma = 0 המטרה היא רק ה-reward המיידי (`0.64125`, כמו המקרה ה"טרמינלי" W-4(d), עד רעש נקודה צפה של 1e-16). עם gamma גדול יותר ערך מצב עתידי טוב מעלה את הערך של הפעולה שהובילה אליו. בטבלה האמיתית הטווח גדל עם gamma כי reward חיובי נצבר לאורך הסשן. הסשן קצר (N = 5 `[SIM]`), ולכן gamma קובע פחות מאשר בבעיה ארוכה.

**איך לבטל:** מחיקת `results/hands_on/ex06_gamma.py`.

### תרגיל 7: חקירה epsilon

**קובץ לפתוח:** `backend/rl/q_learning.py`, המחלקה `EpsilonSchedule` והמתודה `QLearningAgent.select_action`.

**מה לבדוק:** `backend/rl/q_learning.py::EpsilonSchedule` (`initial`, `decay_factor`, `minimum`). בהסתברות epsilon הסוכן בוחר פעולה אקראית מבין המותרות, אחרת החמדנית. ברירת המחדל `[EVID, interpreted from Tsiakas 2015]`: 0.9 עם מקדם 0.9999 לכל סשן מוצלח.

**פרמטר לשינוי:** `EpsilonSchedule(initial, 0.9999, 0.0)` עם `initial` 0.1 מול 0.9.

**פקודה:** שמרו כ-`results/hands_on/ex07_epsilon.py` והריצו.

```python
# snippet
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import simulation_example_reward_config
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training import TrainingConfig, make_streams, run_training

difficulty = simulation_example_config()
for initial in (0.1, 0.9):
    streams = make_streams(2026)
    config = TrainingConfig(difficulty, simulation_example_reward_config(), DifficultyState(2, 1, 1), 5, 100)
    agent = QLearningAgent(60, 7, QLearningConfig(0.1, 0.9, EpsilonSchedule(initial, 0.9999, 0.0)), streams.exploration)
    patient = SyntheticPatient(get_profile("limited"), streams.patient)
    log = run_training(agent, patient, SafetyGate(difficulty), config)
    visited = int((agent.update_counts > 0).sum())
    mean_reward = sum(e.total_reward for e in log.episodes) / len(log.episodes)
    print(f"eps0 = {initial}: final epsilon = {agent.epsilon:.4f}  pairs updated = {visited} of {agent.q_table.size}  mean reward per episode = {mean_reward:.3f}  real steps = {log.real_steps}")
```

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו)

```text
eps0 = 0.1: final epsilon = 0.0991  pairs updated = 31 of 420  mean reward per episode = 11.718  real steps = 360
eps0 = 0.9: final epsilon = 0.8971  pairs updated = 68 of 420  mean reward per episode = 3.312  real steps = 249
```

**איך לפרש:** עם epsilon קטן הסוכן מנצל מה שכבר למד ובודק מעט: רק 31 זוגות (מצב, פעולה) עודכנו מתוך 420, אבל ההתנהגות **בזמן האימון** טובה יותר (פחות נטישות: 360 צעדי למידה מול 249). עם epsilon גבוה הוא חוקר הרבה (68 זוגות), אך ההתנהגות בזמן האימון אקראית ויש יותר נטישות. ההתנהגות בזמן האימון אינה איכות המדיניות החמדנית שנלמדה. ב-`docs/EXPERIMENTS.md` §3 נבדקת המדיניות החמדנית **הקפואה** על מטופלים חדשים. הריצה כאן אחת בלבד.

**איך לבטל:** מחיקת `results/hands_on/ex07_epsilon.py`.

### תרגיל 8: צעדי תכנון של Dyna-Q

**קובץ לפתוח:** `backend/rl/dyna_q.py`, המתודות `DynaQAgent.learn`, `DynaQAgent.plan` ו-`DynaQAgent.plan_pair`.

**מה לבדוק:** `backend/rl/dyna_q.py::DynaQConfig.planning_steps`. אחרי כל צעד אמיתי, הסוכן מבצע n עדכוני תכנון מהמודל הפנימי. מספר העדכונים נספר: `planning_updates = n * real_steps`. עם n = 0 זה בדיוק Q-Learning.

**פרמטר לשינוי:** `--planning-steps` ל-0, 5 ו-100 (ברירת המחדל של ה-CLI היא 100, `[EXPERIMENTAL]`, ההגדרה מ-Fig. 4 באפיון, לא אופטימום).

**פקודה:**

```powershell
foreach ($n in 0, 5, 100) {
  .venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps $n --profile limited --episodes 100 --seed 2026
}
```

**התנהגות צפויה:** (seed 2026, `limited`, 100 episodes, נכון לגרסת הקוד הזו; שורות Counters ו-Q-table summary)

```text
n = 0    real steps = 249   planning updates = 0       updated entries: min = -1.073   max =  3.267
n = 5    real steps = 268   planning updates = 1340    updated entries: min = -3.641   max = 10.595
n = 100  real steps = 260   planning updates = 26000   updated entries: min = -5.000   max = 38.326
```

עוד: הפלט של `--agent q-learning` ושל `--agent dyna-q --planning-steps 0` זהה חוץ משורה אחת (`model size: 68 observed (state, action) pairs`), כלומר n = 0 הוא Q-Learning.

**איך לפרש:** `1340 = 5 * 268` ו-`26000 = 100 * 260`: כל צעד אמיתי מייצר בדיוק n עדכונים מדומים. התכנון **מנפח** את ערכי Q (עד 38.326 לעומת 3.267): המודל מחזיק תצפית אחת אחרונה לכל זוג ואין בו אופק, ולכן החזרה על אותו יעד מתכנסת לנקודת שבת של בערך 39 (`r̄/(1-gamma)`, נגזר; `docs/RESEARCH_NOTES.md` §10.3), לעומת בערך 13.3 בסשן אמיתי. לכן אסור להשוות ערכי Q בין שיטות. מספר הצעדים האמיתיים שונה בין הריצות כי הסוכנים בוחרים אחרת והמטופל מגיב אחרת. ב-`docs/EXPERIMENTS.md` §9 התכנון תומך חלקית ב-H1 ולא בעקביות; זו לא הוכחה שתכנון עדיף.

**איך לבטל:** אין מצב לבטל.

### תרגיל 9: פעולות חוקיות

**קובץ לפתוח:** `backend/core/transitions.py`, הפונקציות `valid_actions` ו-`apply_action`.

**מה לבדוק:** `backend/core/transitions.py::valid_actions` ו-`backend/core/transitions.py::InvalidActionError`. פעולה חוקית אם כל הרמות נשארות בטווח. פעולה לא חוקית נדחית בשגיאה, לא הופכת בשקט ל-KEEP.

**פרמטר לשינוי:** מצב ההתחלה: פינה `(0, 0, 0)` מול פינה `(4, 2, 3)`, ופעולה לא חוקית.

**פקודה:** שמרו כ-`results/hands_on/ex09_valid.py` והריצו.

```python
# snippet
from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action, valid_actions

config = simulation_example_config()
for state in (DifficultyState(0, 0, 0), DifficultyState(4, 2, 3)):
    names = [action.name for action in valid_actions(state, config)]
    print(state.as_tuple(), len(names), "valid:", ", ".join(names))
try:
    apply_action(DifficultyState(4, 2, 3), Action.INCREASE_ANGLE, config)
except InvalidActionError as error:
    print("InvalidActionError:", error)
```

**התנהגות צפויה:** (אין אקראיות; נכון לגרסת הקוד הזו)

```text
(0, 0, 0) 4 valid: KEEP, INCREASE_ANGLE, INCREASE_ZONE, INCREASE_REPS
(4, 2, 3) 4 valid: KEEP, DECREASE_ANGLE, DECREASE_ZONE, DECREASE_REPS
InvalidActionError: action INCREASE_ANGLE is invalid in state (4, 2, 3): level out of bounds
```

**איך לפרש:** בפינה הראשונה אי אפשר לרדת בשום ממד, ובשנייה אי אפשר לעלות בשום ממד (שימו לב: `INCREASE_ZONE` מקל, D-024: אזור גדול יותר הוא תרגיל קל יותר, ולכן ב-`(4, 2, 3)` ה-zone כבר במקסימום ורק `DECREASE_ZONE` אפשרית). KEEP חוקית תמיד. הסוכן עצמו לא מקבל פעולה לא חוקית: מסכת הפעולות (`backend/rl/spaces.py::action_mask`) מסננת אותה לפני הבחירה, והשגיאה היא רשת ביטחון.

**איך לבטל:** מחיקת `results/hands_on/ex09_valid.py`.

### תרגיל 10: אילוצי בטיחות ומסכה

**קובץ לפתוח:** `backend/safety/gate.py` (`SafetyGate.review`) ו-`backend/safety/constraints.py` (`LevelRangeConstraint`).

**מה לבדוק:** `backend/training/runner.py::MaskMode`. במצב `permitted` הסוכן רואה רק פעולות שהשער מתיר, ולכן לעולם אינו נעצר על ידי השער. במצב `valid` הוא רואה את כל הפעולות החוקיות, וכשהוא מציע פעולה אסורה, השער מחליף אותה ב-KEEP (override). אילוץ הטווח הוא `[SIM]`, דוגמה בלבד: `(0,1,0)` עד `(3,2,2)`.

**פרמטר לשינוי:** `--mask permitted` מול `--mask valid`, עם `--safety level-range`.

**פקודה:**

```powershell
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --safety level-range --mask permitted --profile limited --episodes 100 --seed 2026
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --safety level-range --mask valid --profile limited --episodes 100 --seed 2026
```

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו; עמודת `overrides` ושורת Counters)

```text
mask permitted   overrides per block: 0, 0     overrides by the safety gate = 0
mask valid       overrides per block: 21, 23   overrides by the safety gate = 44
```

**איך לפרש:** במצב `permitted` אין overrides כי הסוכן לא מציע פעולה אסורה. במצב `valid` יש 44, והשער תמיד גובר על הסוכן. נשארת שאלה פתוחה (Q-6): הסוכן לומד מהפעולה **שבוצעה** (KEEP), לא מזו שהציע. לכן הוא לא מקבל משוב על כך שההצעה נחסמה, וכך הערך של הפעולה שהציע לא נפגע. ההחלטה (D-037) היא Proposed. בדיקת הבטיחות עצמאית מהלמידה (CLAUDE.md §3): אי אפשר לשנות אותה מצד הסוכן.

**איך לבטל:** אין מצב לבטל.

### תרגיל 11 (אופציונלי): סוג המודל של Dyna-Q

**קובץ לפתוח:** `backend/rl/dyna_q.py`, המחלקה `ModelKind`.

**מה לבדוק:** `backend/rl/dyna_q.py::ModelKind`. `last` שומר תצפית אחת אחרונה לכל זוג (מודל בסיס, `[PROP]`), `all` שומר את כל התוצאות שנצפו ודוגם מהן.

**פרמטר לשינוי:** `--model last` מול `--model all` (כאן עם `--planning-steps 20`).

**פקודה:**

```powershell
.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 20 --model last --profile limited --episodes 100 --seed 2026
.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 20 --model all --profile limited --episodes 100 --seed 2026
```

**התנהגות צפויה:** (seed 2026, נכון לגרסת הקוד הזו)

```text
model: last_observation   real steps = 262   planning updates = 5240   model size: 74   max = 18.365
model: all_outcomes       real steps = 275   planning updates = 5500   model size: 76   max = 18.058
```

**איך לפרש:** בשני המקרים `planning updates = 20 * real steps`. ההבדל בין הריצות קטן וקשה לייחס אותו למודל, כי הסוכנים התפצלו כבר בצעדים הראשונים (מספר צעדים אמיתיים שונה). ההשוואה האמיתית בין סוגי מודל לא נעשתה ב-`docs/EXPERIMENTS.md`: ריצת ברירת המחדל לא כוללת את `all`. אל תסיקו מסקנה מריצה אחת.

**איך לבטל:** אין מצב לבטל.

### תרגיל 12 (אופציונלי): ניסוי מיני

**קובץ לפתוח:** `experiments/run_experiments.py` ו-`docs/EXPERIMENTS.md` §2.

**מה לבדוק:** `experiments/run_experiments.py` עם `--quick`: שני פרופילים, שני replicates, 20 episodes. מראה את צינור הניסוי המלא (אימון, הקפאה, הערכה, סטטיסטיקה) בשנייה אחת.

**פרמטר לשינוי:** `--quick` (במקום הריצה המלאה, שנמשכת בערך 253 שניות לפי `docs/EXPERIMENTS.md` §2 ואינה חלק מהתרגילים).

**פקודה:**

```powershell
.venv\Scripts\python.exe -m experiments.run_experiments --quick --out-dir results/quick
```

**התנהגות צפויה:** (נכון לגרסת הקוד הזו)

```text
profile intermediate done (0.5 s)
profile limited done (0.9 s)
16 charts written
total 1.1 s
results written to results/quick in 1.1 s
```

התיקייה `results/quick` מכילה בין היתר `summary.md`, `eval_runs.csv`, `hypotheses.csv`, `config.json` ותיקיית `svg/`. לפתיחה: `summary.md` ב-VS Code (תצוגה מקדימה של Markdown), וקבצי ה-SVG בדפדפן.

**איך לפרש:** `summary.md` מתחיל בהגדרות הריצה, מציג טבלה מצטברת לכל שיטה, ומסתיים בתשעה caveats. הריצה המהירה נועדה לוודא שהצינור עובד. **המספרים שלה אינם ממצא** (שני replicates בלבד). איך לקרוא את הטבלאות ומה הן כן ולא מראות: `EXPERIMENTS_GUIDE.md`.

**איך לבטל:** `Remove-Item -Recurse results/quick` (גם `results/` מתעלם מ-git).

## 3. טבלת כיסוי הנושאים

| נושא | תרגיל |
|------|-------|
| רמות קושי | 1 |
| פרופילי מטופל | 2 |
| seeds | 3 |
| משקלי reward | 4 |
| קצב למידה alpha | 5 |
| מקדם היוון gamma | 6 |
| חקירה epsilon | 7 |
| צעדי תכנון של Dyna-Q | 8 (ו-11) |
| פעולות חוקיות ובטיחות | 9, 10 |

## 4. בדיקה סופית

אחרי כל התרגילים:

```powershell
git status --short
```

צפוי: אף קובץ חדש מהתרגילים לא מופיע (הקבצים תחת `results/` מתעלמים). אם `backend/**` מופיע כשונה, משהו נערך בטעות: `git diff backend` יראה מה, ואפשר לשחזר עם `git checkout -- <קובץ>` (רק עבור קובץ שהשתנה בטעות).

כל הערכים והפרמטרים בתרגילים הם `[SIM]` או `[REQ]` (כפי שמסומן), ואינם הגדרות קליניות. נוסחאות: `ALGORITHM_GUIDE.md`. מעקב צעד אחר צעד של הקוד: `CODE_WALKTHROUGH.md`. תוצאות הניסוי המלא: `EXPERIMENTS_GUIDE.md`.
