"""Tests of the experiment driver in quick mode (DEV-008, AC-7, AC-8, AC-11, AC-13, AC-14, AC-15).

One module-scoped quick run is reused by the schema, sanity and content tests; a second run checks
determinism; a single-profile run checks that a profile's rows do not depend on the other profiles.
No test writes to `results/`.
"""

import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from backend.simulation.profiles import PROFILE_NAMES
from experiments.analysis import (
    CHECKPOINT_COLUMNS,
    EVAL_RUNS_COLUMNS,
    HYPOTHESES_COLUMNS,
    SUMMARY_COLUMNS,
    SUMMARY_METRICS,
    SYNTHETIC_LABEL,
    TIMING_COLUMNS,
    TRAINING_BLOCK_COLUMNS,
)
from experiments.run_experiments import (
    _as_float,
    _as_int,
    caveats,
    ExperimentConfig,
    default_preset,
    main,
    methods_of,
    quick_preset,
    replicate_values,
    run_experiment,
)

QUICK = quick_preset()
N_METHODS = 9  # the quick/default run without the ALL_OUTCOMES model
N_LEARNERS = 5
FILES = ("eval_runs.csv", "checkpoints.csv", "training_blocks.csv", "summary.csv", "hypotheses.csv",
         "summary.md", "config.json", "README.txt", "timing.csv")  # fmt: skip


@pytest.fixture(scope="module")
def quick_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("quick_a")
    run_experiment(QUICK, out)
    return out


def read(directory: Path, name: str) -> list[dict[str, str]]:
    with (directory / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def header(directory: Path, name: str) -> tuple[str, ...]:
    with (directory / name).open(encoding="utf-8", newline="") as handle:
        return tuple(next(csv.reader(handle)))


# ----- presets and pre-registration integrity (AC-15) ----------------------------------------------


def test_default_preset_is_the_pre_registered_grid() -> None:
    d = default_preset()
    assert d.profiles == PROFILE_NAMES and len(d.profiles) == 6
    assert (d.replicates, d.episodes, d.checkpoint_interval, d.checkpoint_sessions, d.final_sessions,
            d.bootstrap_resamples, d.master_seed) == (10, 300, 25, 20, 100, 2000, 2026)  # fmt: skip
    assert not d.include_all_model and d.safety == "none" and d.svg
    q = quick_preset()
    assert (q.profiles, q.replicates, q.episodes, q.checkpoint_interval, q.checkpoint_sessions, q.final_sessions,
            q.bootstrap_resamples) == (("intermediate", "limited"), 2, 20, 10, 3, 5, 200)  # fmt: skip


def test_experiment_config_validation() -> None:
    base = quick_preset()
    for bad in (dict(profiles=("nobody",)), dict(profiles=()), dict(replicates=0), dict(episodes=25),
                dict(safety="strict"), dict(checkpoint_interval=True)):  # fmt: skip
        with pytest.raises(ValueError):
            ExperimentConfig(**{**base.__dict__, **bad})
    assert base.checkpoints == (0, 10, 20)
    assert default_preset().checkpoints[:3] == (0, 25, 50) and default_preset().checkpoints[-1] == 300


def test_methods_and_the_opt_in_all_outcomes_model() -> None:
    assert [m.name for m in methods_of(QUICK)] == [
        "fixed_start", "fixed_easiest", "fixed_hardest", "rule_based", "q_learning",
        "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100",
    ]  # fmt: skip
    wider = ExperimentConfig(**{**QUICK.__dict__, "include_all_model": True})
    assert methods_of(wider)[-1].name == "dyna_q_all_n100" and len(methods_of(wider)) == 10


# ----- outputs and schema (AC-11) -----------------------------------------------------------------


def test_every_file_is_written(quick_dir: Path) -> None:
    for name in FILES:
        assert (quick_dir / name).is_file(), name
    assert len(list((quick_dir / "svg").glob("*.svg"))) == 2 * 2 * 2 + 8  # 2 profiles x 2 rewards x 2 kinds + 8 bars


def test_csv_headers_equal_the_documented_column_constants(quick_dir: Path) -> None:
    expected = {
        "eval_runs.csv": EVAL_RUNS_COLUMNS, "checkpoints.csv": CHECKPOINT_COLUMNS,
        "training_blocks.csv": TRAINING_BLOCK_COLUMNS, "summary.csv": SUMMARY_COLUMNS,
        "hypotheses.csv": HYPOTHESES_COLUMNS, "timing.csv": TIMING_COLUMNS,
    }  # fmt: skip
    for name, columns in expected.items():
        assert header(quick_dir, name) == columns, name
        assert columns[0] == "label"


def test_every_row_is_labelled_synthetic_and_files_use_unix_newlines(quick_dir: Path) -> None:
    for name in ("eval_runs.csv", "checkpoints.csv", "training_blocks.csv", "summary.csv", "hypotheses.csv", "timing.csv"):
        rows = read(quick_dir, name)
        assert rows and all(row["label"] == SYNTHETIC_LABEL for row in rows), name
        assert b"\r" not in (quick_dir / name).read_bytes()


def test_row_counts(quick_dir: Path) -> None:
    runs = N_METHODS * 2 * 2 * QUICK.replicates
    assert len(read(quick_dir, "eval_runs.csv")) == runs
    curves = N_LEARNERS + 2  # learners plus fixed_start and rule_based
    assert len(read(quick_dir, "checkpoints.csv")) == curves * 2 * 2 * QUICK.replicates * len(QUICK.checkpoints)
    assert len(read(quick_dir, "training_blocks.csv")) == N_LEARNERS * 2 * 2 * QUICK.replicates * (QUICK.episodes // QUICK.checkpoint_interval)
    assert len(read(quick_dir, "summary.csv")) == N_METHODS * 2 * 2 * len(SUMMARY_METRICS)
    assert len(read(quick_dir, "timing.csv")) == (N_LEARNERS * 2 + 4) * 2 * QUICK.replicates + 1  # + the TOTAL row
    assert read(quick_dir, "timing.csv")[-1]["method"] == "TOTAL"


def test_rows_are_sorted_by_method_profile_reward_replicate(quick_dir: Path) -> None:
    rows = read(quick_dir, "eval_runs.csv")
    methods = [m.name for m in methods_of(QUICK)]
    keys = [(methods.index(r["method"]), QUICK.profiles.index(r["profile"]), ("default", "challenge").index(r["reward_condition"]),
             int(r["replicate"])) for r in rows]  # fmt: skip
    assert keys == sorted(keys)


def test_values_are_in_range(quick_dir: Path) -> None:
    for row in read(quick_dir, "eval_runs.csv"):
        for name in ("completion_rate", "quit_rate", "first_set_quit_rate", "accuracy", "quality", "rep_completion",
                     "mean_difficulty_index", "final_difficulty_index_mean"):  # fmt: skip
            if row[name] != "":
                assert 0.0 <= float(row[name]) <= 1.0, (name, row)
        assert float(row["completion_rate"]) + float(row["quit_rate"]) == pytest.approx(1.0)
    for row in read(quick_dir, "summary.csv"):
        if row["ci_low"] != "":
            assert float(row["ci_low"]) <= float(row["ci_high"])
            assert int(row["n"]) >= 1
        else:
            assert row["ci_high"] == ""


def test_summary_md_has_banner_caveats_tables_and_passing_sanity_checks(quick_dir: Path) -> None:
    text = (quick_dir / "summary.md").read_text(encoding="utf-8")
    assert "SYNTHETIC" in text and "High reward is not evidence of rehabilitation benefit" in text
    replicates = QUICK.replicates
    assert len(caveats(replicates)) == 9
    for number, caveat in enumerate(caveats(replicates), start=1):
        assert f"{number}. {caveat}" in text
    assert f"9. {replicates} replicates;" in text
    for heading in ("## Reward condition: default", "## Reward condition: challenge", "## Hypothesis verdicts", "## Sanity checks"):
        assert heading in text
    assert "PASS" in text and "FAIL" not in text
    assert "H1 sample efficiency" in text and "H3 RL versus rule_based" in text


def test_last_caveat_uses_the_actual_replicate_count() -> None:
    assert caveats(10)[8].startswith("10 replicates;")
    assert caveats(2)[8].startswith("2 replicates;")
    assert caveats(2)[:8] == caveats(10)[:8]


def test_config_json_records_every_parameter(quick_dir: Path) -> None:
    config = json.loads((quick_dir / "config.json").read_text(encoding="utf-8"))
    for key in ("preset", "master_seed", "profiles", "replicates", "training_episodes", "checkpoint_interval",
                "checkpoint_sessions", "final_sessions", "bootstrap_resamples", "safety", "agent", "rule_baseline",
                "methods", "key_scheme", "sets_per_session", "initial_levels", "caveats", "include_all_model"):  # fmt: skip
        assert key in config, key
    assert config["rule_baseline"]["accuracy_up"] == 0.9 and config["rule_baseline"]["accuracy_down"] == 0.6
    assert config["master_seed"] == 2026 and len(config["methods"]) == N_METHODS
    assert (quick_dir / "README.txt").read_text(encoding="utf-8").startswith(SYNTHETIC_LABEL)


def test_every_svg_parses_and_carries_the_synthetic_note(quick_dir: Path) -> None:
    for path in sorted((quick_dir / "svg").glob("*.svg")):
        root = ET.parse(path).getroot()
        assert root.tag == "{http://www.w3.org/2000/svg}svg", path.name
        assert "not clinical" in "".join(root.itertext()), path.name


# ----- sanity invariants read back from the CSV files (AC-7, AC-8, I-6, I-7) --------------------------


def by_key(rows: list[dict[str, str]], *names: str) -> dict[tuple[str, ...], dict[str, str]]:
    return {tuple(row[n] for n in names): row for row in rows}


def test_dyna_q_with_zero_planning_equals_q_learning_in_every_file(quick_dir: Path) -> None:
    identity = {"method", "method_kind", "planning_steps", "model_kind"}
    for name, keys in (("eval_runs.csv", ("profile", "reward_condition", "replicate")),
                       ("checkpoints.csv", ("profile", "reward_condition", "replicate", "checkpoint_episode")),
                       ("training_blocks.csv", ("profile", "reward_condition", "replicate", "block"))):  # fmt: skip
        rows = read(quick_dir, name)
        q = by_key([r for r in rows if r["method"] == "q_learning"], *keys)
        n0 = by_key([r for r in rows if r["method"] == "dyna_q_n0"], *keys)
        assert q.keys() == n0.keys() and q
        for key in q:
            assert {k: v for k, v in q[key].items() if k not in identity} == {k: v for k, v in n0[key].items() if k not in identity}


def test_untrained_checkpoint_equals_fixed_start(quick_dir: Path) -> None:
    rows = [r for r in read(quick_dir, "checkpoints.csv") if r["checkpoint_episode"] == "0"]
    start = by_key([r for r in rows if r["method"] == "fixed_start"], "profile", "reward_condition", "replicate")
    learners = [r for r in rows if r["method"] in ("q_learning", "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100")]
    assert len(learners) == N_LEARNERS * 2 * 2 * QUICK.replicates
    for row in learners:
        reference = start[(row["profile"], row["reward_condition"], row["replicate"])]
        for name in ("completion_rate", "quit_rate", "accuracy", "quality", "mean_difficulty_index",
                     "return_default_mean", "return_challenge_mean", "disc_return_default_mean",
                     "disc_return_challenge_mean"):  # fmt: skip
            assert row[name] == reference[name], (row["method"], name)
        assert row["greedy_path"] == ">".join(["2.1.1"] * 5)  # the untrained greedy path stays at the start


def test_counters_overrides_and_first_set_quit_pairing(quick_dir: Path) -> None:
    runs = read(quick_dir, "eval_runs.csv")
    assert all(int(r["overrides_total"]) == 0 for r in runs)
    assert all(int(r["overrides"]) == 0 for r in read(quick_dir, "training_blocks.csv"))
    blocks = read(quick_dir, "training_blocks.csv")
    for row in runs:
        if row["method_kind"] != "rl":
            assert row["real_steps"] == "" and row["greedy_path"] == ""
            continue
        key = (row["method"], row["profile"], row["reward_condition"], row["replicate"])
        block_steps = sum(int(b["real_steps"]) for b in blocks if (b["method"], b["profile"], b["reward_condition"], b["replicate"]) == key)
        assert int(row["real_steps"]) == block_steps
        assert int(row["real_sets_played"]) >= int(row["real_steps"])
        if row["method"].startswith("dyna_q"):
            assert int(row["planning_updates"]) == int(row["planning_steps"]) * int(row["real_steps"])
        else:
            assert row["planning_updates"] == "0"
        assert float(row["final_epsilon"]) > 0.8  # epsilon barely decays in a short run
    start = by_key([r for r in runs if r["method"] == "fixed_start"], "profile", "reward_condition", "replicate")
    for row in runs:
        if row["method"] in ("rule_based", "q_learning", "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100"):
            assert row["first_set_quit_rate"] == start[(row["profile"], row["reward_condition"], row["replicate"])]["first_set_quit_rate"]
    for row in (r for r in runs if r["method"] == "fixed_start" and r["mean_difficulty_index"] != ""):
        assert float(row["mean_difficulty_index"]) == pytest.approx(4 / 9)


def test_baselines_are_identical_under_both_reward_conditions(quick_dir: Path) -> None:
    runs = read(quick_dir, "eval_runs.csv")
    for method in ("fixed_start", "fixed_easiest", "fixed_hardest", "rule_based"):
        default = by_key([r for r in runs if r["method"] == method and r["reward_condition"] == "default"], "profile", "replicate")
        challenge = by_key([r for r in runs if r["method"] == method and r["reward_condition"] == "challenge"], "profile", "replicate")
        for key, row in default.items():
            other = challenge[key]
            for name in row:
                if name not in ("reward_condition", "auc_disc_return"):
                    assert row[name] == other[name], (method, name)


# ----- determinism and subsets (AC-13, AC-14) -----------------------------------------------------------


def test_two_quick_runs_are_byte_identical_except_timing(quick_dir: Path, tmp_path: Path) -> None:
    second = tmp_path / "second"
    assert main(["--quick", "--out-dir", str(second)]) == 0  # also covers the CLI exit code (AC-14)
    first_files = sorted(p.relative_to(quick_dir) for p in quick_dir.rglob("*") if p.is_file())
    second_files = sorted(p.relative_to(second) for p in second.rglob("*") if p.is_file())
    assert first_files == second_files
    for relative in first_files:
        if relative.name == "timing.csv":
            continue
        assert (quick_dir / relative).read_bytes() == (second / relative).read_bytes(), str(relative)


def test_a_profile_gives_the_same_rows_alone_or_together(quick_dir: Path, tmp_path: Path) -> None:
    alone = tmp_path / "alone"
    assert main(["--quick", "--profiles", "limited", "--out-dir", str(alone), "--no-svg"]) == 0
    assert not (alone / "svg").exists()
    for name in ("eval_runs.csv", "checkpoints.csv", "training_blocks.csv", "summary.csv"):
        together = [r for r in read(quick_dir, name) if r["profile"] == "limited"]
        assert together == read(alone, name), name


def test_cli_rejects_unknown_profiles(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["--quick", "--profiles", "nobody", "--out-dir", str(tmp_path / "x")])


# ----- typed accessors of the result-row cells (QA-002) ------------------------------------------


@pytest.mark.parametrize("cell", [3, 2.5, True, False, np.int64(4), np.float64(0.25), np.float32(1.5), np.bool_(True)])
def test_row_cell_accessors_equal_int_and_float_for_numeric_cells(cell: float | np.number | np.bool_) -> None:
    assert _as_float(cell) == float(cell)
    assert _as_int(cell) == int(cell)
    assert type(_as_float(cell)) is float and type(_as_int(cell)) is int


@pytest.mark.parametrize("cell", [None, "7", "1.5", (1, 2), [1], {"a": 1}, object()])
def test_row_cell_accessors_reject_non_numeric_cells(cell: object) -> None:
    with pytest.raises(TypeError):
        _as_float(cell)
    with pytest.raises(TypeError):
        _as_int(cell)


def test_replicate_values_keeps_numbers_converts_bool_and_rejects_other_cells() -> None:
    metric = SUMMARY_METRICS[0]
    base: dict[str, object] = {"method": "m", "profile": "p", "reward_condition": "r"}
    rows = [{**base, metric: 0.5}, {**base, metric: 2}, {**base, metric: True}, {**base, metric: None}]
    values = replicate_values(rows)[("m", "p", "r", metric)]
    assert values == [0.5, 2, 1.0, None]
    assert type(values[2]) is float
    with pytest.raises(TypeError):
        replicate_values([{**base, metric: "0.5"}])
