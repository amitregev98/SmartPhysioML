"""Multi-seed evaluation of the web app's agent (spec section 4.10, stage 2). SIMULATION-ONLY.

For each training seed, pre-trains Model B Dyna-Q (as `pretrain_web_agent.py` does) and the
Model A Dyna-Q, then evaluates frozen greedy policies on new simulated patients:

  dyna_q_model_b_ensemble  the web app's agent (D-056): the mean Q-table of the seeds' Model B agents,
                   with the run-time guards (D-048, D-055) and the progression rule (D-099); one table
  dyna_q_model_b   a single-seed Model B agent with the same rules (shows the seed variance)
  dyna_q_model_a   Model A Dyna-Q (same training settings)
  rule_baseline    the rule-based baseline (D-041)
  fixed_start      no adaptation

Patients do courses of sessions: each session starts at the level the previous one ended at, as in
the app (D-051); 300 sessions per profile = 15 new patients x 20 sessions.

Metrics per profile, as mean and min..max over seeds:
  completion       share of sessions completed
  difficulty       mean difficulty index D of the played sets (0 easiest, 1 hardest)
  appropriate      spec success metric IV, interpreted here (the spec gives no operational definition):
                   among decisions where a change was needed (last set's accuracy < 0.6 → easier
                   needed; >= 0.9 → harder needed), the share executed in the needed direction
  wrong_direction  among the same decisions, the share executed in the opposite direction
The thresholds 0.6 / 0.9 are the [SIM] performance thresholds of D-047, not clinical values.

Also writes learning curves (completion during training, Model B) for the convergence question.

Run:  python scripts/evaluate_web_agent.py        (about 5 minutes on 2 cores)
Out:  results/web_agent_evaluation/{summary.json, summary.md, *.svg}   (results/ is git-ignored)
"""

import argparse
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import statistics
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.core.actions import difficulty_direction  # noqa: E402
from backend.core.performance import simulation_example_performance_config  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.spaces import StateSpace  # noqa: E402
from backend.core.difficulty import ExerciseSettings  # noqa: E402
from backend.simulation.patient import SetResult, SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, get_profile  # noqa: E402
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from backend.training.evaluation import FixedPolicy, GreedyAgentPolicy, run_policy_episode  # noqa: E402
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
from experiments.analysis import difficulty_index  # noqa: E402
from experiments.console import use_utf8_output  # noqa: E402
from experiments.svg_plot import BarGroup, Series, bar_chart, line_chart, write_svg  # noqa: E402

SEEDS = (2026, 11, 12, 13, 14)  # the ensemble seeds of the web app's prior (D-053)
EVALUATION_SESSIONS = 300  # per profile, policy and seed
NEEDS_EASIER_BELOW = simulation_example_performance_config().medium_from  # 0.6 [SIM]
NEEDS_HARDER_FROM = simulation_example_performance_config().high_from  # 0.9 [SIM]
CURVE_WINDOW = 600  # training sessions per point of the learning curve (100 per profile)
POLICIES = ("dyna_q_model_b_ensemble", "dyna_q_model_b", "dyna_q_model_a", "rule_baseline", "fixed_start")
METRICS = ("completion", "difficulty", "appropriate", "wrong_direction")
OUTPUT = ROOT / "results" / "web_agent_evaluation"


def _pretrain_module():
    spec = importlib.util.spec_from_file_location("pretrain_web_agent", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RecordingPatient:
    """Wraps a patient and records the target accuracy of every set of the current session."""

    def __init__(self, patient: SyntheticPatient) -> None:
        self._patient = patient
        self.accuracies: list[float | None] = []

    def start_session(self) -> None:
        self.accuracies = []
        self._patient.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self._patient.perform_set(settings)
        self.accuracies.append(result.observation.target_accuracy)
        return result


def _evaluate(pw, name: str, agent_b, policies: dict) -> dict[str, dict[str, float | None]]:
    """Evaluate one policy on every profile (courses of sessions, D-051)."""
    config = pw.training_config()
    plain_gate = pw.make_gate(config.difficulty, guard=False)
    guarded_gate = pw.make_gate(config.difficulty, guard=True)
    performance = simulation_example_performance_config()
    space_a = StateSpace(config.difficulty)
    per_profile = {}
    for profile_index, profile in enumerate(PROFILE_NAMES):
        completed, difficulties = 0, []
        needed = appropriate = wrong = 0
        sessions = [(j, k) for j in range(EVALUATION_SESSIONS // pw.COURSE_SESSIONS) for k in range(pw.COURSE_SESSIONS)]
        patient, state = None, config.initial_state
        for j, k in sessions:  # one course of COURSE_SESSIONS sessions per new patient (D-051)
            if k == 0:
                rng = np.random.default_rng([pw.EVALUATION_SEED, profile_index, j])
                patient = RecordingPatient(SyntheticPatient(get_profile(profile), rng))
                state = config.initial_state
            if patient is None:  # unreachable: every course starts with k == 0
                raise RuntimeError("a course must start with session 0")
            session = replace(config, initial_state=state)
            if name.startswith("dyna_q_model_b"):
                log, _ = run_episode_model_b(
                    agent_b, patient, guarded_gate, session, performance, k, learn=False, progression=pw.PROGRESSION
                )
            else:
                log = run_policy_episode(policies[name], patient, plain_gate, session, k, space=space_a)
            state = pw.final_state(log, state)
            completed += pw._completed(log)
            difficulties += [difficulty_index(step.next_state, config.difficulty) for step in log.steps]
            for step in log.steps:
                accuracy = patient.accuracies[step.decision - 1]  # set t, before decision t
                direction = difficulty_direction(step.executed_action)
                if accuracy is None or accuracy < NEEDS_EASIER_BELOW:
                    needed += 1
                    appropriate += direction < 0
                    wrong += direction > 0
                elif accuracy >= NEEDS_HARDER_FROM:
                    needed += 1
                    appropriate += direction > 0
                    wrong += direction < 0
        per_profile[profile] = {
            "completion": completed / EVALUATION_SESSIONS,
            "difficulty": statistics.fmean(difficulties) if difficulties else None,
            "appropriate": appropriate / needed if needed else None,
            "wrong_direction": wrong / needed if needed else None,
        }
    return per_profile


def _evaluate_seed(seed: int) -> dict[str, object]:
    """Train both agents with this seed and evaluate the single-seed policies. Runs in a worker process."""
    pw = _pretrain_module()
    pw.SEED = seed
    history: list[int] = []
    agent_b, _ = pw.pretrain("B", guard=False, history=history)
    agent_a, _ = pw.pretrain("A", guard=False)  # as recorded: Model A trained without the guards (INT-001, B-02)
    space_a = StateSpace(pw.training_config().difficulty)
    policies = {
        "dyna_q_model_a": GreedyAgentPolicy(agent_a, space_a),
        "rule_baseline": RuleBasedPolicy(simulation_example_rule_config()),
        "fixed_start": FixedPolicy(),
    }
    results = {name: _evaluate(pw, name, agent_b, policies) for name in POLICIES if name != "dyna_q_model_b_ensemble"}
    curve = [
        statistics.fmean(history[i : i + CURVE_WINDOW]) for i in range(0, len(history) - CURVE_WINDOW + 1, CURVE_WINDOW)
    ]
    return {"seed": seed, "results": results, "curve": curve, "q_b": agent_b.q_table}


def _evaluate_ensemble(runs: list[dict]) -> dict[str, dict[str, float | None]]:
    """The web app's prior (D-053): the mean Q-table of the seeds' Model B agents."""
    pw = _pretrain_module()
    agent = pw.DynaQAgent(
        ModelBStateSpace(pw.training_config().difficulty).size, pw.NUMBER_OF_ACTIONS, pw.spec_example_config(),
        pw.DynaQConfig(planning_steps=0), np.random.default_rng(0), np.random.default_rng(1),
    )
    agent.load_q_table(np.mean([run["q_b"] for run in runs], axis=0))
    return _evaluate(pw, "dyna_q_model_b_ensemble", agent, {})


def _summary(runs: list[dict]) -> dict[str, dict[str, dict[str, dict[str, float]]]]:
    """Mean, min and max over seeds for every policy, profile and metric (plus an 'all' profile)."""
    out: dict = {}
    for policy in POLICIES:
        out[policy] = {}
        for profile in (*PROFILE_NAMES, "all"):
            out[policy][profile] = {}
            for metric in METRICS:
                if profile == "all":
                    values = [
                        statistics.fmean(v for p in PROFILE_NAMES if (v := run["results"][policy][p][metric]) is not None)
                        for run in runs
                    ]
                else:
                    values = [v for run in runs if (v := run["results"][policy][profile][metric]) is not None]
                out[policy][profile][metric] = (
                    {"mean": round(statistics.fmean(values), 3), "min": round(min(values), 3), "max": round(max(values), 3)}
                    if values
                    else None
                )
    return out


def _cell(stat: dict | None) -> str:
    if stat is None:
        return "–"
    return f"{stat['mean']:.2f} ({stat['min']:.2f}–{stat['max']:.2f})"


def _markdown(summary: dict) -> str:
    lines = [
        "# Web agent evaluation (SIMULATION ONLY, not clinical)",
        "",
        f"Seeds {', '.join(map(str, SEEDS))}; {EVALUATION_SESSIONS} new simulated patients per profile, policy and seed.",
        "Cells: mean over seeds (min–max). Generated by `scripts/evaluate_web_agent.py`.",
        "",
    ]
    titles = {
        "completion": "Completion rate",
        "difficulty": "Mean difficulty index D (0 easiest, 1 hardest)",
        "appropriate": "Appropriate adjustment when a change was needed (spec metric IV, interpreted)",
        "wrong_direction": "Adjustment in the wrong direction when a change was needed",
    }
    for metric in METRICS:
        lines += [f"## {titles[metric]}", "", "| Profile | " + " | ".join(POLICIES) + " |", "|---" * (len(POLICIES) + 1) + "|"]
        for profile in (*PROFILE_NAMES, "all"):
            lines.append(f"| {profile} | " + " | ".join(_cell(summary[p][profile][metric]) for p in POLICIES) + " |")
        lines.append("")
    return "\n".join(lines)


def _charts(summary: dict, runs: list[dict]) -> None:
    labels = {"dyna_q_model_b_ensemble": "Dyna-Q B ensemble (app)", "dyna_q_model_b": "Dyna-Q B single seed", "dyna_q_model_a": "Dyna-Q A", "rule_baseline": "Rule", "fixed_start": "Fixed"}
    for metric, title, y_label in (
        ("completion", "Sessions completed", "completion rate"),
        ("difficulty", "Mean difficulty played", "difficulty index D"),
        ("appropriate", "Appropriate adjustment when a change was needed", "share of decisions"),
    ):
        groups = [
            BarGroup(
                labels[policy],
                [s["mean"] if (s := summary[policy][p][metric]) else None for p in PROFILE_NAMES],
                [(s["min"], s["max"]) if (s := summary[policy][p][metric]) else None for p in PROFILE_NAMES],
            )
            for policy in POLICIES
        ]
        write_svg(OUTPUT / f"{metric}.svg", bar_chart(f"{title} (mean, min-max over {len(SEEDS)} seeds)", y_label, list(PROFILE_NAMES), groups))
    curves = [run["curve"] for run in runs]
    xs = [(i + 1) * CURVE_WINDOW for i in range(min(map(len, curves)))]
    mean = [statistics.fmean(c[i] for c in curves) for i in range(len(xs))]
    band = [(x, min(c[i] for c in curves), max(c[i] for c in curves)) for i, x in enumerate(xs)]
    write_svg(
        OUTPUT / "learning_curve.svg",
        line_chart(
            f"Model B Dyna-Q: completion during training ({len(SEEDS)} seeds, all profiles)",
            "training sessions",
            f"completion rate (window {CURVE_WINDOW})",
            [Series("mean over seeds", list(zip(xs, mean)), band)],
        ),
    )


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Command-line options (none besides `--help`, which exits without running anything; B-05)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Train, evaluate and write the summary under `results/web_agent_evaluation/`."""
    use_utf8_output()  # the help text contains '→' (INT-001 review R-4)
    parse_args(argv)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        runs = sorted(pool.map(_evaluate_seed, SEEDS), key=lambda run: SEEDS.index(run["seed"]))
    ensemble = _evaluate_ensemble(runs)
    for run in runs:
        run["results"]["dyna_q_model_b_ensemble"] = ensemble  # one table: the same value for every seed
        del run["q_b"]
    summary = _summary(runs)
    (OUTPUT / "summary.json").write_text(
        json.dumps({"seeds": SEEDS, "summary": summary, "runs": runs}, indent=1) + "\n", encoding="utf-8"
    )
    (OUTPUT / "summary.md").write_text(_markdown(summary) + "\n", encoding="utf-8")
    _charts(summary, runs)
    print(_markdown(summary))


if __name__ == "__main__":
    main()
