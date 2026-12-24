"""Compute the specification's success metrics I–III from the trial's exported CSV files.

Spec 4.9 / 4.10 (stage 1, five healthy participants). Inputs are the files the web app exports:
  * accuracy-test captures  (Settings → Accuracy test → Export CSV): app angle vs goniometer
  * session data            (Progress → Export my data, or the physiotherapist's patient screen)

Metrics (thresholds from the spec; the operational definitions marked "interpretation" need the
advisor's approval):
  I   Detection: a scenario is one participant under one lighting condition. It counts as tracked
      when its mean detection rate is at least DETECTION_RATE_FOR_TRACKED (interpretation).
      Target: at least 80 % of scenarios tracked.
  II  Angle accuracy: mean absolute error between the app's angle and the goniometer. Target < 10°.
  III Response time: mean processing time per frame (the app's proxy for movement-to-feedback,
      see docs/js/metrics.js). Target < 100 ms.

Run:  python scripts/analyze_trial.py --accuracy accuracy.csv [more.csv ...] --sessions sessions.csv [...]
Uses only the standard library.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
import io
from pathlib import Path
import statistics
import sys

DETECTION_TARGET = 0.80  # spec 4.9 (I): share of scenarios
DETECTION_RATE_FOR_TRACKED = 0.90  # interpretation: a scenario is "tracked" at >= 90 % of frames
ANGLE_ERROR_TARGET_DEG = 10.0  # spec 4.9 (II)
RESPONSE_TIME_TARGET_MS = 100.0  # spec 4.9 (III)


def _read(paths: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in paths:
        with path.open(newline="", encoding="utf-8-sig") as handle:  # utf-8-sig: the app writes a BOM
            rows.extend(csv.DictReader(handle))
    return rows


def _number(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    return float(value)


@dataclass(frozen=True)
class Metric:
    name: str
    value: float | None
    target: str
    passed: bool | None
    detail: str


def angle_accuracy(captures: list[dict[str, str]]) -> Metric:
    """Metric II: mean absolute error, with the error per position in the detail."""
    errors = [
        (row["position"], abs(app - gonio))
        for row in captures
        if (app := _number(row.get("app_angle_deg"))) is not None and (gonio := _number(row.get("goniometer_deg"))) is not None
    ]
    if not errors:
        return Metric("II angle accuracy", None, f"< {ANGLE_ERROR_TARGET_DEG:g}°", None, "no captures")
    mae = statistics.fmean(e for _, e in errors)
    by_position: dict[str, list[float]] = defaultdict(list)
    for position, error in errors:
        by_position[position].append(error)
    detail = ", ".join(f"{p}: {statistics.fmean(v):.1f}° (n={len(v)})" for p, v in sorted(by_position.items()))
    return Metric("II angle accuracy", round(mae, 2), f"< {ANGLE_ERROR_TARGET_DEG:g}°", mae < ANGLE_ERROR_TARGET_DEG,
                  f"{len(errors)} captures, max {max(e for _, e in errors):.1f}°; by position: {detail}")


def detection(captures: list[dict[str, str]]) -> Metric:
    """Metric I: share of (participant, lighting) scenarios whose mean detection rate is high enough."""
    rates: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in captures:
        rate = _number(row.get("detection_rate"))
        if rate is not None:
            rates[(row["participant"], row["lighting"])].append(rate)
    if not rates:
        return Metric("I detection", None, f">= {DETECTION_TARGET:.0%} of scenarios", None, "no captures")
    tracked = {key: statistics.fmean(v) >= DETECTION_RATE_FOR_TRACKED for key, v in rates.items()}
    share = sum(tracked.values()) / len(tracked)
    failed = [f"{p}/{light}" for (p, light), ok in sorted(tracked.items()) if not ok]
    return Metric("I detection", round(share, 3), f">= {DETECTION_TARGET:.0%} of scenarios", share >= DETECTION_TARGET,
                  f"{len(tracked)} scenarios (participant × lighting), tracked = mean detection >= "
                  f"{DETECTION_RATE_FOR_TRACKED:.0%}; not tracked: {', '.join(failed) or 'none'}")


def response_time(captures: list[dict[str, str]], sessions: list[dict[str, str]]) -> Metric:
    """Metric III: mean processing time per frame over sessions (one value per session) and captures."""
    per_session = {
        (row["participant"], row["session_date"]): value
        for row in sessions
        if (value := _number(row.get("session_mean_ms"))) is not None
    }
    capture_times = [v for row in captures if (v := _number(row.get("mean_ms"))) is not None]
    values = list(per_session.values()) + capture_times
    if not values:
        return Metric("III response time", None, f"< {RESPONSE_TIME_TARGET_MS:g} ms", None, "no data")
    p95 = [v for row in sessions if (v := _number(row.get("session_p95_ms"))) is not None]
    mean = statistics.fmean(values)
    return Metric("III response time", round(mean, 1), f"< {RESPONSE_TIME_TARGET_MS:g} ms", mean < RESPONSE_TIME_TARGET_MS,
                  f"{len(per_session)} sessions and {len(capture_times)} captures; worst session p95 "
                  f"{max(p95):.0f} ms" if p95 else f"{len(per_session)} sessions and {len(capture_times)} captures")


def report(metrics: list[Metric]) -> str:
    lines = ["| Metric | Result | Target | Met | Detail |", "|---|---|---|---|---|"]
    for m in metrics:
        met = "–" if m.passed is None else ("yes" if m.passed else "no")
        value = "–" if m.value is None else (f"{m.value:.0%}" if m.name.startswith("I ") else f"{m.value:g}")
        lines.append(f"| {m.name} | {value} | {m.target} | {met} | {m.detail} |")
    return "\n".join(lines)


def _utf8_stdout() -> None:
    """Make stdout UTF-8, so the help text and the report (→, –, °, ×) never fail or turn into
    '?' when stdout is a pipe or a file with a legacy code page (Windows; INT-001, AUD-002 B-06).
    stderr too, for argparse errors (INT-001 review R-4). A copy of `experiments.console.use_utf8_output`:
    this script imports nothing from the repository."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper) and stream.encoding.lower().replace("-", "") != "utf8":
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> str:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--accuracy", nargs="*", type=Path, default=[], help="accuracy-test CSV files")
    parser.add_argument("--sessions", nargs="*", type=Path, default=[], help="session CSV files")
    args = parser.parse_args(argv)
    captures, sessions = _read(args.accuracy), _read(args.sessions)
    text = report([detection(captures), angle_accuracy(captures), response_time(captures, sessions)])
    print(text)
    return text


if __name__ == "__main__":
    main()
