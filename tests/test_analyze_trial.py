"""Tests for scripts/analyze_trial.py (spec 4.9 metrics I–III from the app's CSV exports)."""

import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("analyze_trial", ROOT / "scripts" / "analyze_trial.py")
assert _spec is not None and _spec.loader is not None
analyze = importlib.util.module_from_spec(_spec)
sys.modules["analyze_trial"] = analyze  # dataclasses need the module registered
_spec.loader.exec_module(analyze)

ACCURACY = (
    "﻿participant,time,arm,lighting,position,app_angle_deg,goniometer_deg,error_deg,frames,detection_rate,mean_ms\r\n"
    "P1,t,right,Normal,90°,92,90,2,80,1,30\r\n"
    "P1,t,right,Normal,120°,114,120,-6,80,0.95,32\r\n"
    "P1,t,right,Dim,90°,95,90,5,80,0.7,35\r\n"
    "P2,t,left,Normal,60°,61,60,1,80,0.98,28\r\n"
)
SESSIONS = (
    "﻿participant,session_date,arm,session_completed,set,target_angle_deg,tolerance_deg,repetitions,hits,hit_rate,"
    "avg_reach_s,max_angle_deg,movement_quality,decision,decision_reason,rule_no_harder,rule_no_easier,explored,"
    "session_frames,session_detection_rate,session_mean_ms,session_p95_ms\r\n"
    "P1,d1,right,yes,1,90,10,5,5,1,2,95,0.9,KEEP,x,no,no,no,900,0.97,40,60\r\n"
    "P1,d1,right,yes,2,90,10,5,5,1,2,95,0.9,KEEP,x,no,no,no,900,0.97,40,60\r\n"
    "P2,d2,left,yes,1,90,10,5,4,0.8,2,90,,KEEP,x,no,no,no,800,0.99,50,70\r\n"
)


@pytest.fixture()
def files(tmp_path: Path) -> tuple[Path, Path]:
    accuracy, sessions = tmp_path / "accuracy.csv", tmp_path / "sessions.csv"
    accuracy.write_text(ACCURACY, encoding="utf-8")
    sessions.write_text(SESSIONS, encoding="utf-8")
    return accuracy, sessions


def test_angle_accuracy_is_the_mean_absolute_error(files: tuple[Path, Path]) -> None:
    metric = analyze.angle_accuracy(analyze._read([files[0]]))
    assert metric.value == pytest.approx((2 + 6 + 5 + 1) / 4)
    assert metric.passed is True


def test_detection_counts_participant_lighting_scenarios(files: tuple[Path, Path]) -> None:
    metric = analyze.detection(analyze._read([files[0]]))
    # P1/Normal mean 0.975 tracked, P1/Dim 0.7 not tracked, P2/Normal 0.98 tracked → 2 of 3
    assert metric.value == pytest.approx(2 / 3, abs=1e-3)
    assert metric.passed is False
    assert "P1/Dim" in metric.detail


def test_response_time_counts_each_session_once(files: tuple[Path, Path]) -> None:
    metric = analyze.response_time(analyze._read([files[0]]), analyze._read([files[1]]))
    assert metric.value == pytest.approx(round((40 + 50 + 30 + 32 + 35 + 28) / 6, 1))
    assert metric.passed is True
    assert "70 ms" in metric.detail


def test_empty_inputs_report_no_data() -> None:
    assert analyze.angle_accuracy([]).passed is None
    assert analyze.detection([]).passed is None
    assert analyze.response_time([], []).passed is None


def test_command_line_prints_a_table(files: tuple[Path, Path], capsys: pytest.CaptureFixture[str]) -> None:
    text = analyze.main(["--accuracy", str(files[0]), "--sessions", str(files[1])])
    assert text.count("\n") == 4 and "II angle accuracy" in text
    assert "II angle accuracy" in capsys.readouterr().out
