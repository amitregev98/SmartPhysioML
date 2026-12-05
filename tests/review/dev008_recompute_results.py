"""Reviewer tool (DEV-008): independently recompute summary.csv / hypotheses.csv from eval_runs.csv.

Not a pytest module (no `test_` prefix). Usage:

    .venv/Scripts/python.exe -I tests/review/dev008_recompute_results.py results/dev008 [master_seed]

Everything is derived from the documented schema (docs/EXPERIMENTS.md section 3 and 7) and
PLAN.md sections 4.6 and 4.8, NOT from experiments/analysis.py. SYNTHETIC, non-clinical.
"""

import csv
import math
import sys
from collections import Counter, defaultdict

import numpy as np

METHODS = [
    "fixed_start", "fixed_easiest", "fixed_hardest", "rule_based", "q_learning",
    "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100", "dyna_q_all_n100",
]  # fmt: skip
PROFILES = ["limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"]
REWARDS = ["default", "challenge"]
LEARNERS = ["q_learning", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100"]
EASIER_HARDER = {"negative": "easier", "positive": "harder", "inconclusive": "inconclusive"}


def metric_list(header: list[str]) -> list[str]:
    """Summary metrics: run metrics (completion_rate..disc_return_challenge_mean without modal_final_state) + extras."""
    first, last = header.index("completion_rate"), header.index("disc_return_challenge_mean")
    names = [c for c in header[first : last + 1] if c != "modal_final_state"]
    return names + [
        "auc_disc_return", "stability_policy_change", "episodes_to_level", "level_censored",
        "real_steps", "real_sets_played", "planning_updates", "pairs_updated", "final_epsilon",
    ]  # fmt: skip


def boot(values, key, master, resamples):
    v = np.array([x for x in values if x is not None], dtype=float)
    if len(v) == 0:
        return (math.nan, math.nan)
    if len(v) == 1:
        return (float(v[0]), float(v[0]))
    rng = np.random.default_rng(np.random.SeedSequence(master, spawn_key=(3, *key)))
    idx = rng.integers(0, len(v), size=(resamples, len(v)))
    low, high = np.quantile(v[idx].mean(axis=1), [0.025, 0.975])
    return float(low), float(high)


def verdict(low, high):
    if low > 0:
        return "positive"
    if high < 0:
        return "negative"
    return "inconclusive"


def majority(cells, fav, unf):
    good, bad = sum(c == fav for c in cells), sum(c == unf for c in cells)
    need = len(cells) // 2 + 1
    if good >= need and bad == 0:
        return "fav"
    if bad >= need and good == 0:
        return "unf"
    return "inc"


def read_rows(path: str) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main(root: str, master: int = 2026) -> int:
    rows = read_rows(f"{root}/eval_runs.csv")
    header = list(rows[0].keys())
    metrics = metric_list(header)
    import json

    with open(f"{root}/config.json", encoding="utf-8") as handle:
        resamples = json.load(handle)["bootstrap_resamples"]
    profiles = [p for p in PROFILES if any(r["profile"] == p for r in rows)]

    def val(r, m):
        return None if r[m] == "" else float(r[m])

    runs = defaultdict(list)
    for r in rows:
        runs[(r["method"], r["profile"], r["reward_condition"])].append(r)
    for k in runs:
        runs[k].sort(key=lambda r: int(r["replicate"]))

    summary = read_rows(f"{root}/summary.csv")
    bad = 0
    for s in summary:
        m, p, w, met = s["method"], s["profile"], s["reward_condition"], s["metric"]
        vals = [val(r, met) for r in runs[(m, p, w)]]
        d = [x for x in vals if x is not None]
        low, high = boot(vals, (METHODS.index(m), 0, PROFILES.index(p), REWARDS.index(w), metrics.index(met)), master, resamples)
        ok = int(s["n"]) == len(d)
        if d:
            ok &= math.isclose(float(s["mean"]), float(np.mean(d)), rel_tol=1e-12, abs_tol=1e-12)
            ok &= math.isclose(float(s["ci_low"]), low, rel_tol=1e-12, abs_tol=1e-12)
            ok &= math.isclose(float(s["ci_high"]), high, rel_tol=1e-12, abs_tol=1e-12)
            if len(d) >= 2:
                ok &= math.isclose(float(s["std"]), float(np.std(d, ddof=1)), rel_tol=1e-9, abs_tol=1e-12)
        bad += not ok
    print(f"summary.csv: {len(summary)} rows recomputed, {bad} mismatches")

    hyp = {(h["hypothesis"], h["reward_condition"], h["profile"], h["method"], h["comparator"], h["metric"]): h
           for h in read_rows(f"{root}/hypotheses.csv")}  # fmt: skip
    seen = 0
    bad = 0

    def paired(m, c, p, wa, wb, widx, met):
        a = [val(r, met) for r in runs[(m, p, wa)]]
        b = [val(r, met) for r in runs[(c, p, wb)]]
        diffs = [x - y for x, y in zip(a, b) if x is not None and y is not None]
        low, high = boot(diffs, (METHODS.index(m), METHODS.index(c) + 1, PROFILES.index(p), widx, metrics.index(met)), master, resamples)
        return len(diffs), (float(np.mean(diffs)) if diffs else math.nan), low, high

    def check(key, stats, expected):
        nonlocal seen, bad
        seen += 1
        h = hyp[key]
        n, mean, low, high = stats
        ok = int(h["n"]) == n and h["verdict"] == expected
        if not math.isnan(mean):
            ok &= math.isclose(float(h["mean_diff"]), mean, abs_tol=1e-12)
            ok &= math.isclose(float(h["ci_low"]), low, abs_tol=1e-12) and math.isclose(float(h["ci_high"]), high, abs_tol=1e-12)
        if not ok:
            bad += 1
            print("MISMATCH", key, dict(h), stats, expected)

    overall = {}
    for wi, w in enumerate(REWARDS):
        for m in ("dyna_q_n5", "dyna_q_n20", "dyna_q_n100"):
            cells = []
            for p in profiles:
                st = paired(m, "q_learning", p, w, w, wi, "auc_disc_return")
                cells.append(verdict(st[2], st[3]))
                check(("H1", w, p, m, "q_learning", "auc_disc_return"), st, cells[-1])
            word = {"fav": "supported", "unf": "contradicted", "inc": "inconclusive"}[majority(cells, "positive", "negative")]
            check(("H1", w, "OVERALL", m, "q_learning", "auc_disc_return"), (len(cells), math.nan, 0, 0), word)
            overall[("H1", w, m)] = (word, Counter(cells))
    for m in LEARNERS:
        cells = []
        for p in profiles:
            st = paired(m, "fixed_start", p, "default", "default", 0, "mean_difficulty_index")
            cells.append(EASIER_HARDER[verdict(st[2], st[3])])
            check(("H2", "default", p, m, "fixed_start", "mean_difficulty_index"), st, cells[-1])
            st = paired(m, m, p, "challenge", "default", 1, "mean_difficulty_index")
            check(("H2b", "challenge-default", p, m, m, "mean_difficulty_index"), st, EASIER_HARDER[verdict(st[2], st[3])])
        word = {"fav": "supported", "unf": "contradicted", "inc": "inconclusive"}[majority(cells, "easier", "harder")]
        check(("H2", "default", "OVERALL", m, "fixed_start", "mean_difficulty_index"), (len(cells), math.nan, 0, 0), word)
        overall[("H2", m)] = (word, Counter(cells))
    combined = "completion_rate+mean_difficulty_index"
    for hy, comp in (("H3", "rule_based"), ("H3-fixed", "fixed_start")):
        for wi, w in enumerate(REWARDS):
            for m in LEARNERS:
                cells = []
                for p in profiles:
                    c = paired(m, comp, p, w, w, wi, "completion_rate")
                    d = paired(m, comp, p, w, w, wi, "mean_difficulty_index")
                    vc, vd = verdict(c[2], c[3]), verdict(d[2], d[3])
                    check((hy, w, p, m, comp, "completion_rate"), c, vc)
                    check((hy, w, p, m, comp, "mean_difficulty_index"), d, vd)
                    better, worse = "positive" in (vc, vd), "negative" in (vc, vd)
                    cell = "trade-off" if better and worse else "better" if better else "worse" if worse else "inconclusive"
                    check((hy, w, p, m, comp, combined), (min(c[0], d[0]), math.nan, 0, 0), cell)
                    cells.append(cell)
                word = {"fav": "RL_better", "unf": "RL_worse", "inc": "mixed_or_inconclusive"}[majority(cells, "better", "worse")]
                check((hy, w, "OVERALL", m, comp, combined), (len(cells), math.nan, 0, 0), word)
                overall[(hy, w, m)] = (word, Counter(cells))
    print(f"hypotheses.csv: {seen} of {len(hyp)} rows recomputed, {bad} mismatches")
    for key, (word, counts) in overall.items():
        print(" ", key, word, dict(counts))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2026))
