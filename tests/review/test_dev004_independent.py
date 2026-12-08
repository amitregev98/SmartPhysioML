"""DEV-004 independent review tests (Reviewer, Cycle 1). SIMULATION-ONLY.

The oracle below re-implements PLAN.md section 4.3 directly from the plan text (not
from patient.py). It draws its random numbers one by one, in the documented order:
one normal per session start; per repetition one uniform then three normals, all
before the quit check. It is compared field by field with `SyntheticPatient`.
"""

import ast
import io
import itertools
import math
import random
import tokenize
from dataclasses import dataclass, fields, replace
from pathlib import Path

import numpy as np
import pytest

from backend.core.difficulty import ExerciseSettings, simulation_example_config
from backend.simulation.patient import SetObservation, SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, get_profile

SIMULATION_DIR = Path(__file__).resolve().parents[2] / "backend" / "simulation"
CONFIG = simulation_example_config()
ALL_SETTINGS = [
    ExerciseSettings(a, t, r)
    for a, t, r in itertools.product(
        CONFIG.target_angles_deg, CONFIG.target_zone_tolerances_deg, CONFIG.repetition_counts
    )
]


# ------------------------------------------------------------------ independent oracle


@dataclass
class OracleRep:
    """Per-repetition values of the oracle (used for the P-3 prefix check)."""

    error: float
    hit: bool
    quality: float
    seconds: float
    strain: float
    fatigue_after: float


class OraclePatient:
    """Plan section 4.3, written from the plan formulas."""

    def __init__(self, pr: PatientProfile, rng: np.random.Generator) -> None:
        self.pr, self.rng = pr, rng
        self.n_started, self.active, self.C, self.F, self.j = 0, False, 0.0, 0.0, 0

    def start_session(self) -> None:
        delta = self.rng.standard_normal()
        n = self.n_started
        self.C = (self.pr.reach_capacity_deg + self.pr.improvement_per_session_deg * n) * math.exp(
            self.pr.session_variability_sd * delta
        )
        self.F, self.j, self.n_started, self.active = 0.0, 0, n + 1, True

    def perform_set(self, s: ExerciseSettings) -> tuple[dict, list[OracleRep]]:
        assert self.active
        pr = self.pr
        theta, tau, R = s.target_angle_deg, s.target_zone_tolerance_deg, s.required_repetitions
        self.j += 1
        if self.j > 1:
            self.F = (1 - pr.recovery_between_sets) * self.F
        f_start = self.F
        reps: list[OracleRep] = []
        for _ in range(R):
            u = self.rng.random()
            z_e = self.rng.standard_normal()
            z_q = self.rng.standard_normal()
            z_t = self.rng.standard_normal()
            F = self.F
            A = self.C * (1 - pr.reach_loss_at_full_fatigue * F)
            d = theta / A
            strain = max(0.0, d - 1) + F
            p = min(1.0, pr.quit_rate * max(0.0, strain - pr.quit_strain_tolerance))
            if u < p:
                break
            e = min(theta, A) + pr.precision_sd_deg * (1 + pr.noise_increase_at_full_fatigue * F) * z_e
            err = abs(e - theta)
            q = min(1.0, max(0.0, math.exp(-strain) + pr.quality_noise_sd * z_q))
            t = pr.seconds_per_rep * max(1.0, d) * (1 + F) * math.exp(pr.time_noise_sd * z_t)
            self.F = min(1.0, F + pr.fatigue_per_rep * d)
            reps.append(OracleRep(err, err <= tau, q, t, strain, self.F))
        m = len(reps)
        out = dict(
            required_repetitions=R,
            completed_repetitions=m,
            completed=m == R,
            early_termination=m < R,
            target_accuracy=sum(r.hit for r in reps) / m if m else None,
            mean_target_error_deg=sum(r.error for r in reps) / m if m else None,
            movement_quality=sum(r.quality for r in reps) / m if m else None,
            completion_time_s=sum(r.seconds for r in reps),
            session_index=self.n_started - 1,
            set_index=self.j,
            session_capacity_deg=self.C,
            fatigue_start=f_start,
            fatigue_end=self.F,
        )
        if m < R:
            self.active = False
        return out, reps


def assert_matches(result: SetResult, expected: dict) -> None:
    actual = {f.name: getattr(result.observation, f.name) for f in fields(result.observation)}
    actual.update({f.name: getattr(result.latent, f.name) for f in fields(result.latent)})
    assert actual.keys() == expected.keys()
    for key, value in expected.items():
        if value is None or isinstance(value, (bool, int)) and not isinstance(value, float):
            assert actual[key] == value, key
        else:
            assert actual[key] == pytest.approx(value, rel=1e-12, abs=1e-12), key


def play_both(pr: PatientProfile, seed: int, schedule: list[ExerciseSettings], sets: int):
    """Play the same schedule on the real patient and the oracle; return both generators."""
    rng_real, rng_oracle = np.random.default_rng(seed), np.random.default_rng(seed)
    real, oracle = SyntheticPatient(pr, rng_real), OraclePatient(pr, rng_oracle)
    stats = {"zero_rep_quits": 0, "mid_set_quits": 0, "sets": 0}
    for settings in schedule:
        real.start_session()
        oracle.start_session()
        for _ in range(sets):
            if not oracle.active:
                assert not real.session_active
                break
            expected, _ = oracle.perform_set(settings)
            assert_matches(real.perform_set(settings), expected)
            stats["sets"] += 1
            m = expected["completed_repetitions"]
            stats["zero_rep_quits"] += m == 0
            stats["mid_set_quits"] += 0 < m < expected["required_repetitions"]
    return rng_real, rng_oracle, stats


@pytest.mark.parametrize("name", PROFILE_NAMES)
def test_ac1_oracle_matches_every_field_over_sessions_and_sets(name: str) -> None:
    """Every setting as one session of up to 3 sets, several seeds; generator stays aligned."""
    totals = {"zero_rep_quits": 0, "mid_set_quits": 0, "sets": 0}
    for seed in (0, 1, 2026):
        rng_real, rng_oracle, stats = play_both(get_profile(name), seed, ALL_SETTINGS, 3)
        assert rng_real.random() == rng_oracle.random()  # same number of draws consumed
        for k in totals:
            totals[k] += stats[k]
    assert totals["sets"] > 300


def test_ac1_oracle_covers_quits_on_first_and_later_repetitions() -> None:
    """Make sure the comparison really exercised both quit paths (draws consumed on quit)."""
    pr = replace(get_profile("limited"), quit_rate=0.6)
    totals = {"zero_rep_quits": 0, "mid_set_quits": 0}
    for seed in range(5):
        rng_real, rng_oracle, stats = play_both(pr, seed, ALL_SETTINGS, 3)
        assert rng_real.random() == rng_oracle.random()
        totals["zero_rep_quits"] += stats["zero_rep_quits"]
        totals["mid_set_quits"] += stats["mid_set_quits"]
    assert totals["zero_rep_quits"] > 0 and totals["mid_set_quits"] > 0


def test_ac1_quit_on_first_repetition_consumes_exactly_four_draws() -> None:
    pr = replace(get_profile("intermediate"), quit_rate=1e6, quit_strain_tolerance=0.0)
    rng = np.random.default_rng(4)
    patient = SyntheticPatient(pr, rng)
    patient.start_session()
    result = patient.perform_set(ExerciseSettings(150, 5, 10))
    assert result.observation.completed_repetitions == 0
    assert result.observation.completion_time_s == 0.0
    ref = np.random.default_rng(4)
    ref.standard_normal()
    ref.random()
    ref.standard_normal(3)
    assert rng.random() == ref.random()


# ------------------------------------------------------------------ adversarial edge cases


def test_fatigue_saturates_at_one_and_capacity_stays_positive() -> None:
    """phi huge and kappa close to 1: F clips at exactly 1, A_k > 0, invariants hold."""
    pr = replace(get_profile("intermediate"), fatigue_per_rep=50.0, reach_loss_at_full_fatigue=0.999, quit_rate=0.0)
    for seed in range(10):
        rng_real, rng_oracle, _ = play_both(pr, seed, [ExerciseSettings(150, 5, 10)], 3)
        patient = SyntheticPatient(pr, np.random.default_rng(seed))
        patient.start_session()
        r = patient.perform_set(ExerciseSettings(150, 5, 10))
        assert r.latent.fatigue_end == 1.0
        assert r.observation.completed and math.isfinite(r.observation.completion_time_s)
        quality = r.observation.movement_quality
        assert quality is not None and 0.0 <= quality <= 1.0


def test_no_quit_when_quit_rate_is_zero_even_at_the_hardest_setting() -> None:
    pr = replace(get_profile("limited"), quit_rate=0.0)
    for seed in range(30):
        patient = SyntheticPatient(pr, np.random.default_rng(seed))
        patient.start_session()
        assert patient.perform_set(ExerciseSettings(150, 5, 10)).observation.completed


@pytest.mark.parametrize("name", PROFILE_NAMES)
def test_p4_premise_strain_stays_below_tolerance_at_the_easy_setting(name: str) -> None:
    """P-4 is only a guarantee if s_k <= s_star; check the premise with the oracle."""
    pr = get_profile(name)
    for seed in range(50):
        oracle = OraclePatient(pr, np.random.default_rng(seed))
        oracle.start_session()
        _, reps = oracle.perform_set(ExerciseSettings(30, 15, 3))
        assert len(reps) == 3
        assert all(r.strain <= pr.quit_strain_tolerance for r in reps)


# ------------------------------------------------------------------ CRN properties on random valid profiles


def random_profiles(count: int, seed: int) -> list[PatientProfile]:
    """Valid but unusual profiles, to look for counterexamples beyond the six SIM ones."""
    g = np.random.default_rng(seed)
    out = []
    for i in range(count):
        out.append(
            PatientProfile(
                name=f"random{i}",
                reach_capacity_deg=float(g.uniform(20, 200)),
                precision_sd_deg=float(g.uniform(0.5, 20)),
                fatigue_per_rep=float(g.uniform(0, 0.5)),
                recovery_between_sets=float(g.uniform(0, 1)),
                reach_loss_at_full_fatigue=float(g.uniform(0, 0.99)),
                noise_increase_at_full_fatigue=float(g.uniform(0, 3)),
                improvement_per_session_deg=float(g.uniform(0, 10)),
                session_variability_sd=float(g.uniform(0, 0.5)),
                seconds_per_rep=float(g.uniform(0.5, 10)),
                time_noise_sd=float(g.uniform(0, 0.5)),
                quality_noise_sd=float(g.uniform(0, 0.3)),
                quit_strain_tolerance=float(g.uniform(0, 1)),
                quit_rate=float(g.uniform(0, 2)),
            )
        )
    return out


def first(pr: PatientProfile, seed: int, s: ExerciseSettings) -> SetResult:
    patient = SyntheticPatient(pr, np.random.default_rng(seed))
    patient.start_session()
    return patient.perform_set(s)


@pytest.mark.parametrize("pr", random_profiles(12, 404), ids=lambda p: p.name)
def test_crn_p1_p2_p3_hold_for_random_valid_profiles(pr: PatientProfile) -> None:
    for seed in range(8):
        # P-1: tolerance changes only target_accuracy, monotonically.
        for angle, reps in itertools.product((30, 90, 150), (3, 10)):
            narrow, wide = first(pr, seed, ExerciseSettings(angle, 5, reps)), first(pr, seed, ExerciseSettings(angle, 15, reps))
            assert narrow.latent == wide.latent
            assert replace(narrow.observation, target_accuracy=None) == replace(wide.observation, target_accuracy=None)
            narrow_acc = narrow.observation.target_accuracy
            wide_acc = wide.observation.target_accuracy
            if narrow_acc is not None:
                assert wide_acc is not None and wide_acc >= narrow_acc
        # P-2: larger angle never completes more; fatigue_end no smaller when both complete.
        for low, high in itertools.combinations(CONFIG.target_angles_deg, 2):
            a, b = first(pr, seed, ExerciseSettings(low, 10, 10)), first(pr, seed, ExerciseSettings(high, 10, 10))
            assert b.observation.completed_repetitions <= a.observation.completed_repetitions
            if a.observation.completed and b.observation.completed:
                assert b.latent.fatigue_end >= a.latent.fatigue_end
        # P-3: more repetitions: time and fatigue no smaller.
        for fewer, more in itertools.combinations(CONFIG.repetition_counts, 2):
            a, b = first(pr, seed, ExerciseSettings(90, 10, fewer)), first(pr, seed, ExerciseSettings(90, 10, more))
            assert b.observation.completion_time_s >= a.observation.completion_time_s
            assert b.latent.fatigue_end >= a.latent.fatigue_end


@pytest.mark.parametrize("name", PROFILE_NAMES)
def test_p3_first_repetitions_are_identical_repetition_by_repetition(name: str) -> None:
    """Checked at repetition level with the oracle (the real class only exposes sums;
    the oracle is shown equal to it by the AC-1 tests)."""
    pr = get_profile(name)
    for seed, angle in itertools.product(range(10), (60, 120, 150)):
        reps_by_r = {}
        for r in CONFIG.repetition_counts:
            oracle = OraclePatient(pr, np.random.default_rng(seed))
            oracle.start_session()
            reps_by_r[r] = oracle.perform_set(ExerciseSettings(angle, 10, r))[1]
        for fewer, more in itertools.combinations(CONFIG.repetition_counts, 2):
            short, long = reps_by_r[fewer], reps_by_r[more]
            assert long[: len(short)] == short
            if len(short) < fewer:  # the short set quit: the long one quits at the same point
                assert len(long) == len(short)


# ------------------------------------------------------------------ reproducibility, isolation, circularity


def test_simulation_does_not_touch_global_random_state() -> None:
    np_state, py_state = np.random.get_state(legacy=True), random.getstate()  # legacy=True is the runtime default
    assert isinstance(np_state, tuple)  # legacy tuple form; narrows the stub's `dict | tuple`
    patient = SyntheticPatient(get_profile("variable"), np.random.default_rng(1))
    for s in ALL_SETTINGS[:10]:
        patient.start_session()
        patient.perform_set(s)
    after = np.random.get_state(legacy=True)  # legacy=True is the runtime default
    assert isinstance(after, tuple)  # legacy tuple form; narrows the stub's `dict | tuple`
    assert np_state[0] == after[0] and np.array_equal(np_state[1], after[1]) and np_state[2:] == after[2:]
    assert random.getstate() == py_state


def _imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"relative import in {path.name}"
            found.add(node.module or "")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id != "__import__", path.name
    return found


def test_simulation_imports_only_numpy_stdlib_and_backend_core() -> None:
    """Allow-list (stricter than the developer's deny-list)."""
    allowed_exact = {"math", "dataclasses", "numpy"}
    for path in sorted(SIMULATION_DIR.rglob("*.py")):
        for module in _imports(path):
            ok = module in allowed_exact or module.startswith(("backend.core.", "backend.simulation."))
            assert ok, f"{path.name} imports {module}"


def test_simulation_code_uses_no_global_numpy_random_functions() -> None:
    """Only the `np.random.Generator` type may be referenced; no np.random.<function>."""
    for path in sorted(SIMULATION_DIR.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute) \
                    and node.value.attr == "random":
                assert node.attr == "Generator", f"{path.name}: np.random.{node.attr}"


def test_circularity_words_appear_only_in_docstrings() -> None:
    """Names, comments and non-docstring strings never mention reward/policy/agent/optimal
    difficulty/success rate (tokenize-based, independent of the developer's line scan)."""
    banned = ("reward", "policy", "agent", "q_table", "optimal", "success")
    for path in sorted(SIMULATION_DIR.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        doc_starts = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                first_stmt = node.body[0]
                if isinstance(first_stmt, ast.Expr) and isinstance(first_stmt.value, ast.Constant) \
                        and isinstance(first_stmt.value.value, str):
                    doc_starts.add(first_stmt.lineno)
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.STRING and tok.start[0] in doc_starts:
                continue
            if tok.type in (tokenize.NAME, tokenize.COMMENT, tokenize.STRING):
                text = tok.string.lower()
                assert not any(w in text for w in banned), f"{path.name}:{tok.start[0]}: {tok.string}"


def test_observation_has_no_latent_quantities() -> None:
    names = {f.name for f in fields(SetObservation)}
    assert names == {
        "required_repetitions", "completed_repetitions", "completed", "early_termination",
        "target_accuracy", "mean_target_error_deg", "movement_quality", "completion_time_s",
    }


def test_demo_writes_no_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                              capsys: pytest.CaptureFixture[str]) -> None:
    from experiments.demo_simulation import main

    monkeypatch.chdir(tmp_path)
    assert main(["--seed", "2026", "--sets", "5"]) == 0
    out = capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []
    assert out.startswith("=== Adaptive Shoulder Rehabilitation: simulation foundation demo ===")
    assert "SIMULATION-ONLY" in out.splitlines()[1]
