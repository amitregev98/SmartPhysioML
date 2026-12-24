"""ALG-003E (PLAN §10): profile audit and the kernel reward helpers of experiments/profile_audit.py. SIMULATION-ONLY."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.performance import PerformanceLevel, simulation_example_performance_config
from backend.reward import RewardOutcome, reward_for_step
from backend.reward.set_reward import challenge_score
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from experiments import profile_audit as pa
from experiments import root_causes as rc
from experiments.mdp_validation import exact_set_outcome, poisson_binomial_pmf, repetition_terms, session_outcomes_over_capacity

CONFIG = simulation_example_config()
PERF = simulation_example_performance_config()


def test_parameter_rows_are_generated_from_get_profile() -> None:
    rows = pa.parameter_rows()
    assert len(rows) == 13
    patient_lines = pa.PATIENT_FILE.read_text(encoding="utf-8").splitlines()
    for row, spec in zip(rows, pa.PARAMETERS):
        for name in PROFILE_NAMES:
            assert row[name] == getattr(get_profile(name), spec.field)
        line = int(str(row["role_file_line"]).rsplit(":", 1)[1])
        assert spec.snippet in patient_lines[line - 1]
        assert set(str(row["justification_tags"]).split("+")) <= set(pa.SOURCES)
        assert row["evidence"] == pa.ASSUMPTION
    fields = {spec.field for spec in pa.PARAMETERS}
    assert fields == {f for f in get_profile("advanced").__dataclass_fields__ if f != "name"}
    identical = {row["field"] for row in rows if row["identical_in_all_profiles"]}
    assert identical == {"noise_increase_at_full_fatigue", "quit_rate"}


@pytest.mark.parametrize("name", ["limited", "variable"])
def test_difficulty_map_matches_the_mdp_validation_kernel(name: str) -> None:
    profile = get_profile(name)
    for state in (DifficultyState(0, 2, 0), DifficultyState(2, 1, 1), DifficultyState(4, 0, 3)):
        got = pa.difficulty_map(profile, state, nodes=12)["categories"]
        expected = session_outcomes_over_capacity(profile, [CONFIG.settings_for(state)] * 5, PERF, nodes=12)
        assert np.allclose(got, expected, atol=1e-12)
        reached = got[got.sum(axis=1) > 0]
        assert np.allclose(reached.sum(axis=1), 1.0, atol=1e-12)


@pytest.mark.parametrize(("mu", "sigma"), [(0.9, 0.05), (0.98, 0.1), (0.3, 0.2), (1.2, 0.3)])
def test_expected_clipped_normal_matches_monte_carlo(mu: float, sigma: float) -> None:
    z = np.random.default_rng(1).standard_normal(200_000)
    values = np.clip(mu + sigma * z, 0.0, 1.0)
    se = values.std(ddof=1) / math.sqrt(len(values))
    assert abs(pa.expected_clipped_normal(mu, sigma) - values.mean()) <= 4 * se + 1e-12
    assert pa.expected_clipped_normal(mu, 0.0) == min(1.0, max(0.0, mu))


def test_exact_challenge_term_and_monte_carlo_agree() -> None:
    profile = get_profile("advanced")
    reward = rc.pretrain_module().reward_config()
    settings = CONFIG.settings_for(DifficultyState(2, 0, 1))
    exact = pa.exact_completed_terms(profile, 160.0, 0.1, settings, reward.challenge)
    pmf = poisson_binomial_pmf(exact_set_outcome(profile, 160.0, 0.1, settings, PERF).terms.hit_probabilities)
    r = settings.required_repetitions
    assert exact["challenge_completed"] == pytest.approx(exact["p_complete"] * math.fsum(pmf[k] * challenge_score(k / r, reward.challenge) for k in range(r + 1)), abs=1e-15)
    draws = pa.mc_draws(np.random.default_rng(2), 50_000)
    out = pa.simulate_next_set(profile, np.array([160.0]), np.array([0.1]), settings, draws)
    terms = pa.reward_terms(out, r, False, False, reward)
    completed = (out["performed"] == r)[0]
    for key, name in (("challenge_completed", "challenge"), ("quality_completed", "quality")):
        values = terms[name][0] * completed
        assert abs(values.mean() - exact[key]) <= 4 * values.std(ddof=1) / math.sqrt(values.size) + 1e-12


@pytest.mark.parametrize(("name", "state", "seed"), [("limited", (4, 0, 3), 3), ("advanced", (2, 1, 1), 4), ("fatigue_sensitive", (3, 0, 3), 5), ("variable", (1, 2, 2), 6)])
def test_vectorised_set_and_reward_equal_the_real_simulator(name: str, state: tuple[int, int, int], seed: int) -> None:
    """Same random numbers, same draw order: the vectorised replay equals SyntheticPatient and reward_for_step exactly."""
    profile = get_profile(name)
    settings = CONFIG.settings_for(DifficultyState(*state))
    reward = rc.pretrain_module().reward_config()
    for k in range(20):
        patient = SyntheticPatient(profile, np.random.default_rng([seed, k]))
        mirror = np.random.default_rng([seed, k])
        delta = mirror.standard_normal()
        capacity = profile.reach_capacity_deg * math.exp(profile.session_variability_sd * delta)
        draws = {key: np.zeros((1, 10)) for key in ("u", "z_error", "z_quality", "z_time")}
        for rep in range(settings.required_repetitions):
            draws["u"][0, rep] = mirror.random()
            draws["z_error"][0, rep], draws["z_quality"][0, rep], draws["z_time"][0, rep] = mirror.standard_normal(3)
        patient.start_session()
        obs = patient.perform_set(settings).observation
        out = pa.simulate_next_set(profile, np.array([capacity]), np.array([0.0]), settings, draws)
        m = obs.completed_repetitions
        assert out["performed"][0, 0] == m
        if m:
            assert obs.target_accuracy is not None and obs.movement_quality is not None
            assert out["hits"][0, 0] == pytest.approx(obs.target_accuracy * m, abs=1e-9)
            assert out["quality"][0, 0] == pytest.approx(obs.movement_quality * m, abs=1e-9)
        assert out["seconds"][0, 0] == pytest.approx(obs.completion_time_s, rel=1e-12, abs=1e-12)
        for last, changed in ((False, True), (True, False)):
            if obs.completed:
                outcome = RewardOutcome.SESSION_COMPLETED if last else RewardOutcome.CONTINUE
            else:
                outcome = RewardOutcome.PATIENT_QUIT
            expected = reward_for_step(obs, outcome, reward, difficulty_changed=changed).total
            got = pa.reward_terms(out, settings.required_repetitions, last, changed, reward)["total"][0, 0]
            assert got == pytest.approx(expected, abs=1e-9)


def test_expected_step_reward_agrees_with_the_real_simulator() -> None:
    space = rc.ModelBStateSpace(CONFIG)
    state_index = space.index_of(DifficultyState(2, 1, 1), PerformanceLevel.HIGH)
    reward = rc.pretrain_module().reward_config()
    kernel = pa.expected_step_rewards(get_profile("advanced"), DifficultyState(2, 1, 1), PerformanceLevel.HIGH, 2, [Action.KEEP, Action.DECREASE_ZONE],
                                      {"r": reward}, rng=np.random.default_rng(7), draws=3000, nodes=20)
    for action in (Action.KEEP, Action.DECREASE_ZONE):
        cell = kernel.cells[("r", action.name)]
        sim = rc.crosscheck_cell("advanced", state_index, 2, action, accepted=1500, seed=11)
        assert abs(sim["mean"] - cell["total"]) <= 4 * math.sqrt(sim["se"] ** 2 + cell["se"] ** 2)
    assert kernel.cells[("r", "KEEP")]["gain"] == 0.0


@pytest.mark.parametrize("name", ["advanced", "intermediate"])
def test_angle_invariance_when_capacity_does_not_bind(name: str) -> None:
    profile = replace(get_profile(name), fatigue_per_rep=0.0)  # the same F sequence at both angles
    low = repetition_terms(profile, profile.reach_capacity_deg, 0.2, CONFIG.settings_for(DifficultyState(1, 1, 1)))
    high = repetition_terms(profile, profile.reach_capacity_deg, 0.2, CONFIG.settings_for(DifficultyState(2, 1, 1)))
    assert low.hit_probabilities == pytest.approx(high.hit_probabilities, abs=1e-15)


def test_claim_checks_return_a_verdict_for_every_claim(tmp_path: Path) -> None:
    result = pa.run(tmp_path, quick=True)
    ids = [c.claim_id for c in result.claims]
    assert ids == ["PA-2", "C-lim-1", "C-lim-2", "C-int", "C-adv-1", "C-adv-2", "C-fs-1", "C-fs-2", "C-gi-1", "C-gi-2", "C-gi-3",
                   "C-var-1", "C-var-2", "PA-4", "PA-5"]
    assert set(rc.CLAIM_RULES) == set(ids)
    for claim in result.claims:
        assert claim.verdict in {"behaves as named", "does not behave as named", "descriptive", "holds", "fails"}
    for name in ("profile_parameters.csv", "profile_maps.csv", "claims.csv", "claims.json", "band_map_set1.svg", "timing.csv"):
        assert (tmp_path / name).is_file()


def test_help_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exit_info:
        pa.parse_args(["--help"])
    assert exit_info.value.code == 0
    assert list(tmp_path.iterdir()) == []
