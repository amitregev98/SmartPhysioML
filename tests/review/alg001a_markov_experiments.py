"""Reviewer tool (ALG-001A): independent Markov-property experiments on the simulator.

Not a pytest module (no `test_` prefix). Read-only: it writes nothing. Usage, from the root:

    .venv/Scripts/python.exe -I tests/review/alg001a_markov_experiments.py [--quick]

Every number printed comes from the simulator with the seeds written in this file
(numpy SeedSequence entropy lists such as [1, profile_index]). SIMULATION-ONLY: nothing here
is a clinical value or a clinical claim.

Category of the "next outcome" of a decision: the Model B performance level of the set that
follows the decision (LOW / MEDIUM / HIGH), or QUIT if the patient stopped in that set.
TV = total-variation distance between two empirical categorical distributions; "perm p" is a
permutation-test p-value of that TV under H0 "same distribution".
"""

import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.difficulty import DifficultyState, simulation_example_config  # noqa: E402
from backend.core.performance import performance_level, simulation_example_performance_config  # noqa: E402
from backend.core.transitions import apply_action, valid_actions  # noqa: E402
from backend.reward import RewardOutcome, reward_for_step  # noqa: E402
from backend.rl.spaces import StateSpace  # noqa: E402
from backend.simulation.patient import SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, get_profile  # noqa: E402
import scripts.pretrain_web_agent as pre  # noqa: E402

CFG = simulation_example_config()
PERF = simulation_example_performance_config()
REWARD = pre.reward_config()  # the app's "spec" reward (D-050)
N_SETS = 5
INIT = DifficultyState(2, 1, 1)
SPACE = StateSpace(CFG)
CATS = ("LOW", "MEDIUM", "HIGH", "QUIT")
QUICK = "--quick" in sys.argv
SCALE = 0.2 if QUICK else 1.0


def cat_of(obs) -> int:
    """Next-outcome category: performance level of the set, or 3 = the patient quit in it."""
    if obs.early_termination:
        return 3
    return performance_level(obs.target_accuracy, PERF).value


def dist(codes: np.ndarray) -> np.ndarray:
    return np.bincount(codes, minlength=4) / max(len(codes), 1)


def tv(a: np.ndarray, b: np.ndarray) -> float:
    return 0.5 * float(np.abs(dist(a) - dist(b)).sum())


def perm_p(a: np.ndarray, b: np.ndarray, rng: np.random.Generator, n: int = 300) -> float:
    """Permutation p-value of TV(a, b) under H0: same distribution."""
    observed = tv(a, b)
    pooled = np.concatenate([a, b]).copy()
    hits = 0
    for _ in range(n):
        rng.shuffle(pooled)
        if tv(pooled[: len(a)], pooled[len(a):]) >= observed - 1e-12:
            hits += 1
    return (hits + 1) / (n + 1)


def fmt(d: np.ndarray) -> str:
    return "[" + ", ".join(f"{x:.3f}" for x in d) + "]"


def outcome_of(obs, next_set: int) -> RewardOutcome:
    if obs.early_termination:
        return RewardOutcome.PATIENT_QUIT
    return RewardOutcome.SESSION_COMPLETED if next_set == N_SETS else RewardOutcome.CONTINUE


# E0: per profile, the difficulty with the most mixed set-1 outcome (pilot, seed [100, profile]).
def pilot_difficulty(profile_name: str, sessions: int = 300) -> DifficultyState:
    rng = np.random.default_rng([100, PROFILE_NAMES.index(profile_name)])
    best, best_h = INIT, -1.0
    for d in SPACE:
        codes = []
        for _ in range(sessions):
            patient = SyntheticPatient(get_profile(profile_name), rng)
            patient.start_session()
            codes.append(cat_of(patient.perform_set(CFG.settings_for(d)).observation))
        p = dist(np.array(codes))
        h = -float(sum(x * np.log(x) for x in p if x > 0))
        if h > best_h:
            best, best_h = d, h
    return best


# E1: KEEP at a fixed difficulty d; one row per decision t = 1..4.
def run_keep(profile_name: str, d: DifficultyState, sessions: int, seed: int):
    rng = np.random.default_rng([seed, PROFILE_NAMES.index(profile_name)])
    settings = CFG.settings_for(d)
    rows = []  # (t, p_t, p_prev, cat_next, reward, capacity C_n, fatigue at the start of the next set)
    first_quit = 0
    for _ in range(sessions):
        patient = SyntheticPatient(get_profile(profile_name), rng)
        patient.start_session()
        first = patient.perform_set(settings)
        if first.observation.early_termination:
            first_quit += 1
            continue
        p_prev, p_t = -1, performance_level(first.observation.target_accuracy, PERF).value
        for t in range(1, N_SETS):
            played = patient.perform_set(settings)
            obs = played.observation
            c = cat_of(obs)
            r = reward_for_step(obs, outcome_of(obs, t + 1), REWARD, difficulty_changed=False).total
            rows.append((t, p_t, p_prev, c, r, played.latent.session_capacity_deg, played.latent.fatigue_start))
            if c == 3:
                break
            p_prev, p_t = p_t, c
    return np.array(rows, dtype=float), first_quit


def analyse_keep(profile_name: str, d: DifficultyState, sessions: int, seed: int, rng_perm) -> None:
    arr, first_quit = run_keep(profile_name, d, sessions, seed)
    t, p, pp, c, r, cap, fat = (arr[:, i] for i in range(7))
    c = c.astype(int)
    print(f"\n== E1 KEEP  profile={profile_name}  d={d.as_tuple()}  sessions={sessions}"
          f"  seed=[{seed},{PROFILE_NAMES.index(profile_name)}]  set-1 quits={first_quit}  decision rows={len(arr)}")
    print("  Model A view, P(next category | d, KEEP, t), categories", CATS)
    for tt in range(1, N_SETS):
        m = t == tt
        print(f"    t={tt}: n={m.sum():6d}  dist={fmt(dist(c[m]))}  mean r={r[m].mean():+.3f} (sd {r[m].std():.3f})"
              f"  mean fatigue at start of set t+1={fat[m].mean():.3f}")
    a, b = c[t == 1], c[t == 4]
    print(f"    TV(t=1 vs t=4) = {tv(a, b):.3f}  perm p = {perm_p(a, b, rng_perm):.4f}")
    a, b = c[t == 1], c[t == 3]
    print(f"    TV(t=1 vs t=3) = {tv(a, b):.3f}  perm p = {perm_p(a, b, rng_perm):.4f}")
    print("  Model B view, P(next category | d, p_t, KEEP) split by hidden history")
    for level in (0, 1, 2):
        base = p == level
        g1, g3 = c[base & (t == 1)], c[base & (t == 3)]
        if len(g1) >= 50 and len(g3) >= 50:
            print(f"    p_t={CATS[level]:6s} set index: t=1 n={len(g1)} {fmt(dist(g1))} | t=3 n={len(g3)} {fmt(dist(g3))}"
                  f"  TV={tv(g1, g3):.3f} perm p={perm_p(g1, g3, rng_perm):.4f}")
        sel = base & (t >= 2)
        hi, lo = c[sel & (pp == 2)], c[sel & (pp != 2) & (pp >= 0)]
        if len(hi) >= 50 and len(lo) >= 50:
            print(f"    p_t={CATS[level]:6s} previous level: p_prev=HIGH n={len(hi)} {fmt(dist(hi))} | p_prev!=HIGH n={len(lo)} {fmt(dist(lo))}"
                  f"  TV={tv(hi, lo):.3f} perm p={perm_p(hi, lo, rng_perm):.4f}")
        sel = base & (t == 1)
        if sel.sum() >= 100:
            med = np.median(cap[sel])
            lo_c, hi_c = c[sel & (cap < med)], c[sel & (cap >= med)]
            print(f"    p_t={CATS[level]:6s} hidden C_n (t=1, median {med:.1f}): low n={len(lo_c)} {fmt(dist(lo_c))} | high n={len(hi_c)} {fmt(dist(hi_c))}"
                  f"  TV={tv(lo_c, hi_c):.3f} perm p={perm_p(lo_c, hi_c, rng_perm):.4f}")
    for level in (1, 2):
        base = (p == level) & (c != 3)
        r3, r4 = r[base & (t == 3)], r[base & (t == 4)]
        if len(r3) >= 50 and len(r4) >= 50:
            print(f"    reward | p_t={CATS[level]}, next set completed: t=3 mean {r3.mean():+.3f} (n={len(r3)}),"
                  f" t=4 mean {r4.mean():+.3f} (n={len(r4)})  difference {r4.mean() - r3.mean():+.3f}"
                  f" (bonus b = {REWARD.session_completion_bonus})")


# E2: uniform random policy over valid actions, all six profiles (as mixed in pre-training).
def run_random(sessions_per_profile: int, seed: int) -> np.ndarray:
    rows = []  # (profile, t, d_idx, p_t, p_prev, a, cat_next)
    for pi, name in enumerate(PROFILE_NAMES):
        rng = np.random.default_rng([seed, pi])
        for _ in range(sessions_per_profile):
            patient = SyntheticPatient(get_profile(name), rng)
            patient.start_session()
            d = INIT
            first = patient.perform_set(CFG.settings_for(d))
            if first.observation.early_termination:
                continue
            p_prev, p_t = -1, performance_level(first.observation.target_accuracy, PERF).value
            for t in range(1, N_SETS):
                acts = valid_actions(d, CFG)
                a = acts[int(rng.integers(len(acts)))]
                d2 = apply_action(d, a, CFG)
                obs = patient.perform_set(CFG.settings_for(d2)).observation
                c = cat_of(obs)
                rows.append((pi, t, SPACE.index_of(d), p_t, p_prev, a.value, c))
                if c == 3:
                    break
                d, p_prev, p_t = d2, p_t, c
    return np.array(rows, dtype=int)


def summarise(label: str, tvs: list, nulls: list, ps: list) -> None:
    if not tvs:
        print(f"  {label}: no key with enough samples")
        return
    tvs_a, nulls_a = np.array(tvs), np.array(nulls)
    sig = sum(p < 0.01 for p in ps)
    print(f"  {label}: keys={len(tvs)}  TV median={np.median(tvs_a):.3f} p90={np.quantile(tvs_a, 0.9):.3f} max={tvs_a.max():.3f}"
          f" | null random-split TV median={np.median(nulls_a):.3f} max={nulls_a.max():.3f}"
          f" | keys with perm p<0.01: {sig}/{len(tvs)}")


def _split_stats(groups, c, rng_perm, null_rng, out, name, min_n):
    g1, g2 = groups
    if len(g1) >= min_n and len(g2) >= min_n:
        tvs, nulls, ps = out.setdefault(name, ([], [], []))
        tvs.append(tv(c[g1], c[g2]))
        ps.append(perm_p(c[g1], c[g2], rng_perm, n=200))
        both = np.concatenate([g1, g2]).copy()
        null_rng.shuffle(both)
        nulls.append(tv(c[both[: len(g1)]], c[both[len(g1):]]))


def analyse_random(sessions_per_profile: int, seed: int, rng_perm, min_n: int = 100) -> None:
    arr = run_random(sessions_per_profile, seed)
    print(f"\n== E2 random valid-action policy, 6 profiles x {sessions_per_profile} sessions, seed=[{seed}, profile]  rows={len(arr)}")
    prof, t, d, p, pp, a, c = (arr[:, i] for i in range(7))
    keys: dict = {}
    for i, k in enumerate(zip(d, p, a)):
        keys.setdefault(k, []).append(i)
    names = ("set index t<=2 vs t>=3", "previous level HIGH vs not (t>=2)",
             "profile limited vs advanced", "profile intermediate vs fatigue_sensitive")
    out: dict = {}
    null_rng = np.random.default_rng(999)
    for idx in keys.values():
        idx = np.array(idx)
        ti, ppi, pri = t[idx], pp[idx], prof[idx]
        splits = (
            (idx[ti <= 2], idx[ti >= 3]),
            (idx[(ti >= 2) & (ppi == 2)], idx[(ti >= 2) & (ppi != 2) & (ppi >= 0)]),
            (idx[pri == 0], idx[pri == 2]),
            (idx[pri == 1], idx[pri == 3]),
        )
        for name, groups in zip(names, splits):
            _split_stats(groups, c, rng_perm, null_rng, out, name, min_n)
    print(f"  distinct Model B keys (d, p, a) visited: {len(keys)}; a key needs >= {min_n} samples in both groups")
    for name in names:
        summarise("Model B key (d,p,a), " + name, *out.get(name, ([], [], [])))
    keys_a: dict = {}
    for i, k in enumerate(zip(d, a)):
        keys_a.setdefault(k, []).append(i)
    out_a: dict = {}
    for idx in keys_a.values():
        idx = np.array(idx)
        _split_stats((idx[p[idx] == 2], idx[p[idx] != 2]), c, rng_perm, null_rng, out_a, "A", min_n)
    summarise("Model A key (d, a), last level HIGH vs not", *out_a.get("A", ([], [], [])))
    visited = set(zip(d.tolist(), p.tolist()))
    print(f"  Model B decision states visited (d, p): {len(visited)} of 180;  difficulties visited: {len(set(d.tolist()))} of 60")


# E3: non-stationarity across sessions (gradually_improving; limited and variable as controls).
def analyse_sessions(patients: int, seed: int, rng_perm, courses: int = 20) -> None:
    print(f"\n== E3 across sessions: {patients} patients x {courses} sessions per profile, KEEP at d={INIT.as_tuple()},"
          f" category of set 1, seed=[{seed}, profile]")
    for name in ("gradually_improving", "limited", "variable"):
        rng = np.random.default_rng([seed, PROFILE_NAMES.index(name)])
        by_session: list = [[] for _ in range(courses)]
        for _ in range(patients):
            patient = SyntheticPatient(get_profile(name), rng)
            for n in range(courses):
                patient.start_session()
                by_session[n].append(cat_of(patient.perform_set(CFG.settings_for(INIT)).observation))
        s0, sl = np.array(by_session[0]), np.array(by_session[-1])
        print(f"  {name:20s} session 0 {fmt(dist(s0))}  session {courses - 1} {fmt(dist(sl))}"
              f"  TV={tv(s0, sl):.3f} perm p={perm_p(s0, sl, rng_perm):.4f}")


# E4: D-052 bootstrap state (d, p_N) versus the real next decision state (d, p_1 of the next session).
def analyse_d052(patients: int, seed: int, rng_perm) -> None:
    print(f"\n== E4 D-052 aliasing: KEEP at d={INIT.as_tuple()}, {patients} patients per profile, 2 sessions each, seed=[{seed}, profile]")
    for pi, name in enumerate(PROFILE_NAMES):
        rng = np.random.default_rng([seed, pi])
        last, nxt = [], []
        for _ in range(patients):
            patient = SyntheticPatient(get_profile(name), rng)
            patient.start_session()
            codes = []
            for _set in range(N_SETS):
                codes.append(cat_of(patient.perform_set(CFG.settings_for(INIT)).observation))
                if codes[-1] == 3:
                    break
            if len(codes) < N_SETS or codes[-1] == 3:
                continue  # D-052 only applies to completed sessions
            patient.start_session()
            last.append(codes[-1])
            nxt.append(cat_of(patient.perform_set(CFG.settings_for(INIT)).observation))
        a, b = np.array(last), np.array(nxt)
        print(f"  {name:20s} n={len(a)}  p_N (bootstrap) {fmt(dist(a))}  next session set 1 {fmt(dist(b))}"
              f"  TV={tv(a, b):.3f} perm p={perm_p(a, b, rng_perm):.4f}  same level={float((a == b).mean()):.3f}")


def main() -> None:
    start = time.time()
    rng_perm = np.random.default_rng(4242)
    print(f"QUICK={QUICK}  reward={pre.REWARD}  N_SETS={N_SETS}  INIT={INIT.as_tuple()}  permutation seed 4242")
    sessions = int(20000 * SCALE)
    for name in ("intermediate", "fatigue_sensitive", "variable", "limited"):
        analyse_keep(name, INIT, sessions, 1, rng_perm)
        d = pilot_difficulty(name)
        if d != INIT:
            analyse_keep(name, d, sessions, 2, rng_perm)
    analyse_random(int(6000 * SCALE), 3, rng_perm)
    analyse_sessions(int(2000 * SCALE), 4, rng_perm)
    analyse_d052(int(5000 * SCALE), 5, rng_perm)
    print(f"\nelapsed {time.time() - start:.1f} s")


if __name__ == "__main__":
    main()
