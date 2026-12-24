"""ALG-003E reviewer: independent recomputation from the raw CSVs in results/alg003e/root_causes/.

Run: .venv/Scripts/python.exe -I tests/review/alg003e_recompute.py results/alg003e/root_causes
Read-only. Uses only csv and numpy, not the Developer's experiment module. [SIM] numbers only.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict

import numpy as np

PROFILES = ["limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"]
KEYS = ("needed", "appropriate", "wrong", "infeasible", "completed", "sessions", "steps",
        "accuracy_none", "keep_needed", "needed_harder", "guard_changed", "decisions")


def _int(row: dict[str, str], key: str) -> int:
    value = row.get(key, "")
    return int(float(value)) if value not in ("", None) else 0


def load_runs(folder: str) -> list[dict[str, str]]:
    """Read runs.csv."""
    with open(folder + "/runs.csv", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def aggregate(rows: list[dict[str, str]]) -> dict[str, dict[str, float]]:
    """Sum the per-course counts by profile."""
    acc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in rows:
        for key in KEYS:
            acc[row["profile"]][key] += _int(row, key)
        acc[row["profile"]]["dsum"] += float(row["difficulty_sum"])
    return acc


def macro(acc: dict[str, dict[str, float]], num: str, den: str) -> float:
    """Unweighted mean over the six profiles of the per-profile ratio (the original 'all' row)."""
    return float(np.mean([acc[p][num] / acc[p][den] for p in PROFILES]))


def ratio(acc: dict[str, dict[str, float]], profile: str, num: str, den: str) -> float:
    """One profile's ratio of sums."""
    return acc[profile][num] / acc[profile][den]


def main(folder: str) -> None:
    """Print the recomputed quantities."""
    rows = load_runs(folder)
    print("accuracy_none total over all runs:", sum(_int(r, "accuracy_none") for r in rows))
    e1 = [r for r in rows if r["experiment"] == "E1"]
    for pol in sorted({r["policy"] for r in e1}):
        sel = [r for r in e1 if r["policy"] == pol]
        a = aggregate(sel)
        a77 = aggregate([r for r in sel if r["eval_seed"] == "77"])
        print(f"{pol}: all app 5 seeds {macro(a, 'appropriate', 'needed'):.4f}, seed77 {macro(a77, 'appropriate', 'needed'):.4f}; "
              f"adv {ratio(a, 'advanced', 'appropriate', 'needed'):.4f}, adv77 {ratio(a77, 'advanced', 'appropriate', 'needed'):.4f}; "
              f"wrong {macro(a, 'wrong', 'needed'):.4f}; completion {macro(a, 'completed', 'sessions'):.4f}; D {macro(a, 'dsum', 'steps'):.4f}; "
              f"adv infeasible {ratio(a, 'advanced', 'infeasible', 'needed'):.4f}")
        print("   seed77 per profile:", [round(ratio(a77, p, "appropriate", "needed"), 3) for p in PROFILES])
        print("   S1 all:", round(float(np.mean([a[p]["appropriate"] / (a[p]["needed"] - a[p]["infeasible"]) for p in PROFILES])), 4))
        if pol.startswith("rule"):
            bad = [r for r in sel if _int(r, "appropriate") != _int(r, "needed") - _int(r, "infeasible") or _int(r, "wrong")]
            print(f"   M1 violations per course: {len(bad)} of {len(sel)}")
        print("   wrong total:", sum(_int(r, "wrong") for r in sel))

    for pol in ("prior_gate_d048", "prior_gate_d055"):
        a = aggregate([r for r in rows if r["experiment"] == "E2" and r["policy"] == pol])
        print(f"{pol}: adv guard_changed/decisions {ratio(a, 'advanced', 'guard_changed', 'decisions'):.4f}; "
              f"all app {macro(a, 'appropriate', 'needed'):.4f}; adv app {ratio(a, 'advanced', 'appropriate', 'needed'):.4f}; "
              f"wrong {macro(a, 'wrong', 'needed'):.4f}")
    a = aggregate([r for r in e1 if r["policy"] == "prior_guarded"])
    print(f"prior_guarded adv: guard_changed/decisions {ratio(a, 'advanced', 'guard_changed', 'decisions'):.4f}; needed "
          f"{a['advanced']['needed']:.0f}; harder share {ratio(a, 'advanced', 'needed_harder', 'needed'):.4f}; "
          f"keep share {ratio(a, 'advanced', 'keep_needed', 'needed'):.4f}")

    for pol in sorted({r["policy"] for r in rows if r["experiment"] == "E4"}):
        sel = [r for r in rows if r["policy"] == pol]
        n = sum(_int(r, "needed") for r in sel)
        print(f"E4 {pol}: adv app {sum(_int(r, 'appropriate') for r in sel) / n:.4f}, infeasible "
              f"{sum(_int(r, 'infeasible') for r in sel) / n:.4f}, profiles {sorted({r['profile'] for r in sel})}, "
              f"seeds {sorted({r['eval_seed'] for r in sel})}")

    e5 = [r for r in rows if r["experiment"] == "E5"]
    print("E5 (arm, checkpoint, gate):", sorted({(r["policy"], r["checkpoint"], r["eval_gate"]) for r in e5}))
    per_seed: dict[tuple[str, str, str], dict[str, tuple[float, float, float]]] = {}
    for key in sorted({(r["policy"], r["checkpoint"], r["eval_gate"]) for r in e5}):
        out = {}
        for seed in sorted({r["train_seed"] for r in e5}):
            sel = [r for r in e5 if (r["policy"], r["checkpoint"], r["eval_gate"]) == key and r["train_seed"] == seed]
            if sel:
                a = aggregate(sel)
                out[seed] = (macro(a, "appropriate", "needed"), ratio(a, "advanced", "appropriate", "needed"), macro(a, "completed", "sessions"))
        per_seed[key] = out
        print(" ", key, {k: tuple(round(x, 4) for x in v) for k, v in out.items()},
              f"mean all {np.mean([v[0] for v in out.values()]):.4f} adv {np.mean([v[1] for v in out.values()]):.4f}")
    gt = [r for r in e5 if r["policy"] == "G-train"]
    cols = [c for c in rows[0] if c not in ("eval_gate", "label", "overridden", "guard_changed")]
    by: dict[tuple[str, ...], dict[str, tuple[str, ...]]] = defaultdict(dict)
    for r in gt:
        by[(r["train_seed"], r["checkpoint"], r["profile"], r["course"])][r["eval_gate"]] = tuple(r[c] for c in cols)
    print("G-train course rows differing between evaluation gates:", sum(1 for v in by.values() if len(set(v.values())) > 1), "of", len(by))
    print("G-train guard_changed total:", {g: sum(_int(r, "guard_changed") for r in gt if r["eval_gate"] == g) for g in sorted({r["eval_gate"] for r in gt})})

    e6 = [r for r in rows if r["experiment"] == "E6"]
    for key in sorted({(r["policy"], r["eval_gate"]) for r in e6}):
        a = aggregate([r for r in e6 if (r["policy"], r["eval_gate"]) == key])
        print(f"E6 {key}: all {macro(a, 'appropriate', 'needed'):.4f}, adv {ratio(a, 'advanced', 'appropriate', 'needed'):.4f}, "
              f"adv D {a['advanced']['dsum'] / a['advanced']['steps']:.4f}")

    with open(folder + "/e1_m5_courses.csv", encoding="utf-8") as handle:
        m5 = list(csv.DictReader(handle))
    bad = 0
    best: dict[str, float] = defaultdict(float)
    for r in m5:
        n, rs, e, h, ae = (int(r[k]) for k in ("needed", "room_start", "easier_moves", "harder_moves", "appropriate_easier"))
        bound = min(1.0, (rs + e + ae) / n) if n else 1.0  # the CSV caps the bound at 1 and rounds to 6 decimals
        bad += int(h > rs + e) + int(float(r["observed_appropriate"]) > bound + 1e-6) + int(abs(bound - float(r["M5_bound"])) > 1e-5)
        if r["profile"] == "advanced":
            best[r["policy"]] = max(best[r["policy"]], bound)
    print(f"M5 rows {len(m5)}, violations {bad}, advanced max bound {dict(best)}")


if __name__ == "__main__":
    main(sys.argv[1])
