"""ALG-003E reviewer: is the advanced ceiling below 0.9 for EVERY guarded policy? (exploratory, [SIM])

Approximate long-run model: the state is (difficulty, last level); after the action the next set's level is
drawn from the exact set-1 band map of the profile at the new difficulty (results/alg003e/root_causes/
e4_band_map.csv). Fatigue carry-over, set-index effects, course restarts and the non-decision 5th set are
ignored. Guards D-048/D-055 are applied. The long-run ratio appropriate/needed is maximised by bisection
on lambda over relative value iteration of the average of (appropriate - lambda * needed). Run:
  .venv/Scripts/python.exe -I tests/review/alg003e_metric_ceiling.py results/alg003e/root_causes advanced
"""

from __future__ import annotations

import csv
import sys

import numpy as np

# Action effects: (dimension index, level change, difficulty direction). Zone: a higher level is easier.
ACTIONS = [(None, 0, 0), (0, +1, +1), (0, -1, -1), (1, +1, -1), (1, -1, +1), (2, +1, +1), (2, -1, -1)]
SIZES = (5, 3, 4)


def load_band(folder: str, profile: str) -> dict[tuple[int, ...], np.ndarray]:
    """Set-1 [LOW, MEDIUM, HIGH] probabilities per difficulty (the quit mass is folded into LOW)."""
    out = {}
    with open(folder + "/e4_band_map.csv", encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            if r["profile"] == profile:
                d = tuple(int(x) for x in r["difficulty"].split())
                p = np.array([float(r["set1_p_low"]) + float(r["set1_p_quit"]), float(r["set1_p_medium"]), float(r["set1_p_high"])])
                out[d] = p / p.sum()
    return out


def build(band: dict[tuple[int, ...], np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
    """All permitted (state, action) pairs: owner state, appropriate and needed indicators, next-state rows."""
    states = [(d, lv) for d in sorted(band) for lv in range(3)]
    index = {s: i for i, s in enumerate(states)}
    owner, app, need, rows = [], [], [], []
    for i, (d, lv) in enumerate(states):
        for dim, change, direction in ACTIONS:
            nd = list(d)
            if dim is not None:
                nd[dim] += change
                if not 0 <= nd[dim] < SIZES[dim]:
                    continue
            if (lv == 0 and direction > 0) or (lv == 2 and direction < 0):  # D-048, D-055
                continue
            nxt = np.zeros(len(states))
            for lv2 in range(3):
                nxt[index[(tuple(nd), lv2)]] = band[tuple(nd)][lv2]
            owner.append(i)
            need.append(1.0 if lv in (0, 2) else 0.0)
            app.append(1.0 if (lv == 0 and direction < 0) or (lv == 2 and direction > 0) else 0.0)
            rows.append(nxt)
    return np.array(owner), np.array(app), np.array(need), np.array(rows), len(states)


def gain(owner: np.ndarray, app: np.ndarray, need: np.ndarray, p: np.ndarray, n: int, lam: float) -> float:
    """Optimal long-run average of (appropriate - lam * needed), relative value iteration (aperiodic)."""
    starts = np.flatnonzero(np.r_[True, owner[1:] != owner[:-1]])
    h = np.zeros(n)
    g = 0.0
    for _ in range(20000):
        best = np.maximum.reduceat(app - lam * need + p @ h, starts)
        new = 0.5 * h + 0.5 * best
        diff = new - h
        g = float(diff.max() + diff.min())  # 2 x the midpoint of the span (undo the 0.5 damping)
        h = new - new[0]
        if diff.max() - diff.min() < 1e-11:
            break
    return g


def main(folder: str, profile: str) -> None:
    """Print the approximate maximal long-run appropriate share over guarded policies."""
    owner, app, need, p, n = build(load_band(folder, profile))
    lo, hi = 0.0, 1.0
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if gain(owner, app, need, p, n, mid) > 0:
            lo = mid
        else:
            hi = mid
    print(f"{profile}: approximate maximal long-run appropriate share over guarded policies = {0.5 * (lo + hi):.3f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
