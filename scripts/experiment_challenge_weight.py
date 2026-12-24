"""Experiment (D-054): does a larger optimal-challenge weight make the converged web agent personalise?

D-053 found that with the "spec" reward (challenge weight 1) training to convergence (60,000
sessions) makes every agent keep all patients at one easy level. This trains Model B agents with
challenge weight 3, for 30,000 and 60,000 sessions, and evaluates them like
`scripts/evaluate_web_agent.py` (courses, run-time guard) on fresh patients (evaluation seed 2027).
Settings were fixed before the run. SIMULATION-ONLY, not clinical.

Run: python scripts/experiment_challenge_weight.py   (about 10 minutes on 2 cores)
"""

import argparse
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.console import use_utf8_output  # noqa: E402

CHALLENGE_WEIGHT = 3.0
SEEDS = (2026, 11, 12)
SESSIONS = (5000, 10000)  # per profile: 30,000 and 60,000 sessions in total
EVALUATION_SEED = 2027
OUTPUT = ROOT / "results" / "challenge_weight_experiment.json"


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(job: tuple[int, int]) -> dict[str, object]:
    seed, sessions = job
    ev = _load("evaluate_web_agent", "scripts/evaluate_web_agent.py")
    pw = ev._pretrain_module()
    pw.SEED, pw.SESSIONS_PER_PROFILE, pw.CHALLENGE_WEIGHT, pw.EVALUATION_SEED = seed, sessions, CHALLENGE_WEIGHT, EVALUATION_SEED
    agent, _ = pw.pretrain("B", guard=False)
    # _evaluate builds its configs from the pretrain module it loads itself, so patch that one too
    original = ev._pretrain_module
    ev._pretrain_module = lambda: pw
    try:
        results = ev._evaluate(pw, "dyna_q_model_b", agent, {})
    finally:
        ev._pretrain_module = original
    overall = {m: statistics.fmean(v[m] for v in results.values() if v[m] is not None) for m in ev.METRICS}
    return {"seed": seed, "sessions": 6 * sessions, "overall": overall, "profiles": results}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Command-line options (none besides `--help`, which exits without running anything; B-05)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Run the experiment and write `results/challenge_weight_experiment.json`."""
    use_utf8_output()
    parse_args(argv)
    jobs = [(seed, sessions) for sessions in SESSIONS for seed in SEEDS]
    with ProcessPoolExecutor(max_workers=2) as pool:
        runs = list(pool.map(_run, jobs))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps({"challengeWeight": CHALLENGE_WEIGHT, "runs": runs}, indent=1) + "\n", encoding="utf-8")
    for run in runs:
        o = run["overall"]
        d = {p: round(v["difficulty"], 2) for p, v in run["profiles"].items()}
        print(f"seed {run['seed']:>4} {run['sessions']:>6} sessions | completion {o['completion']:.2f} "
              f"appropriate {o['appropriate']:.2f} wrong {o['wrong_direction']:.2f} | D {d}", flush=True)


if __name__ == "__main__":
    main()
