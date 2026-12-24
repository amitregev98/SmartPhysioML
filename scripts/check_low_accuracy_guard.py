"""Seed check for the low-accuracy guard (D-048). SIMULATION-ONLY.

For several training seeds, trains Model B Dyna-Q with and without the guard and evaluates
on new simulated patients:
  guard-trained   trained and evaluated with the guard
  run-time guard  trained without the guard, evaluated with it (what the web app does)
  no guard        trained and evaluated without the guard
Prints completion rate and the set at which unfinished sessions ended (sets 1..5).
Run: python scripts/check_low_accuracy_guard.py   (about 5 minutes)
"""

import argparse
from collections.abc import Sequence
import importlib.util
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.core.performance import simulation_example_performance_config  # noqa: E402
from backend.simulation.patient import SyntheticPatient  # noqa: E402
from backend.simulation.profiles import get_profile  # noqa: E402
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
from experiments.console import use_utf8_output  # noqa: E402

SEEDS = (2026, 11, 12)  # 2026 = the web app's prior; 11 and 12 fixed before the check
PROFILES = ("limited", "fatigue_sensitive", "gradually_improving")
SESSIONS = 300


def _load_pretrain():
    spec = importlib.util.spec_from_file_location("pretrain_web_agent", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _evaluate(pw, agent, guard: bool) -> dict[str, tuple[float, list[int]]]:
    config = pw.training_config()
    gate = pw.make_gate(config.difficulty, guard)
    performance = simulation_example_performance_config()
    out = {}
    for profile_index, profile in enumerate(pw.PROFILE_NAMES):
        if profile not in PROFILES:
            continue
        completed, ended_at = 0, []
        for k in range(SESSIONS):
            patient = SyntheticPatient(get_profile(profile), np.random.default_rng([pw.EVALUATION_SEED, profile_index, k]))
            log, _ = run_episode_model_b(agent, patient, gate, config, performance, k, learn=False)
            done = pw._completed(log)
            completed += done
            if not done:
                ended_at.append(1 if log.first_set_quit else len(log.steps) + 1)
        out[profile] = (round(completed / SESSIONS, 2), np.bincount(ended_at, minlength=6)[1:].tolist())
    return out


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Command-line options (none besides `--help`, which exits without running anything; B-05)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Run the seed check and print the table."""
    use_utf8_output()
    parse_args(argv)
    pw = _load_pretrain()
    for seed in SEEDS:
        pw.SEED = seed
        guarded, _ = pw.pretrain("B", guard=True)
        plain, _ = pw.pretrain("B", guard=False)
        print(f"seed {seed}")
        print("  guard-trained :", _evaluate(pw, guarded, True))
        print("  run-time guard:", _evaluate(pw, plain, True))
        print("  no guard      :", _evaluate(pw, plain, False), flush=True)


if __name__ == "__main__":
    main()
