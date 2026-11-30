"""Phase 2 - strong (Amdahl) vs weak (Gustafson) scaling, two-stage pipeline."""
import math, multiprocessing as mp, statistics, time
from harness import emit_verify_tag
from labio import *

N_STRONG = 1_200_000 if not QUICK else 60_000
N0 = 200_000 if not QUICK else 10_000


def stage_a(n):
    acc = 0.0
    for i in range(int(0.05 * n)):                    # strictly serial: 10 sin/sqrt ops per element
        x = i * 1e-3
        for _ in range(5):
            x = math.sqrt(abs(math.sin(x)) + 1.0)
            acc += x
    return acc


def stage_b(rng):
    lo, hi = rng
    acc = 0.0
    for i in range(lo, hi):                           # 30 FMA/trig operations per element, no shared writes
        x = i * 1e-6
        for _ in range(10):
            x = x * 1.0000001 + 0.5
            acc += math.sin(x) * math.cos(x)
    return acc


def trial(pool, p, n):
    t0 = time.perf_counter()
    stage_a(n)
    ta = time.perf_counter() - t0
    bounds = [n * i // p for i in range(p + 1)]
    pool.map(stage_b, [(bounds[i], bounds[i + 1]) for i in range(p)])
    return (time.perf_counter() - t0) * 1000, ta * 1000


def sweep(n_of_p, plist):
    out = {}
    for p in plist:
        with mp.Pool(processes=p) as pool:            # persistent pool created OUTSIDE the timed region
            n = n_of_p(p)
            trial(pool, p, n)                          # warm-up
            res = [trial(pool, p, n) for _ in range(RUNS)]
        out[p] = (statistics.median(r[0] for r in res), statistics.median(r[1] for r in res))
    return out


if __name__ == "__main__":
    start_log("phase2")
    hw = hardware(); pphys, plog = hw["p_phys"], hw["p_log"]
    plist = list(range(1, plog + 1))
    print(f"P_phys={pphys} P_log={plog} | strong N={N_STRONG:,} | weak N0={N0:,}")
    strong = sweep(lambda p: N_STRONG, plist)
    t1 = strong[1][0]
    print("\nStrong scaling (Amdahl)")
    print(f"{'p':>3} {'T ms':>10} {'S':>7} {'E':>7}")
    srows = []
    for p in plist:
        sp = t1 / strong[p][0]
        srows.append({"p": p, "T": strong[p][0], "S": sp, "E": sp / p})
        print(f"{p:>3} {strong[p][0]:>10.1f} {sp:>7.2f} {sp / p:>7.2f}")
    s = strong[1][1] / t1
    s_inf = 1 / s
    s_th = 1 / (s + (1 - s) / plog)
    s_obs = srows[-1]["S"]
    print(f"Serial fraction s = T_StageA(1)/T1 = {s:.4f} | Amdahl S_inf = {s_inf:.1f} | "
          f"theoretical S(P_log={plog}) = {s_th:.2f} | observed = {s_obs:.2f}")
    weak = sweep(lambda p: p * N0, plist)
    tw1 = weak[1][0]
    print("\nWeak scaling (Gustafson)")
    print(f"{'p':>3} {'T ms':>10} {'E_weak':>8} {'S_Gust':>8}")
    wrows = []
    for p in plist:
        alpha = weak[p][1] / weak[p][0]
        sg = p - alpha * (p - 1)
        wrows.append({"p": p, "T": weak[p][0], "E": tw1 / weak[p][0], "S": sg, "alpha": alpha})
        print(f"{p:>3} {weak[p][0]:>10.1f} {tw1 / weak[p][0]:>8.2f} {sg:>8.2f}")
    # marginal-speedup inflection around P_phys -> P_phys+1
    S = {r["p"]: r["S"] for r in srows}
    infl = None
    if plog > pphys:
        before = (S[pphys] - S[1]) / (pphys - 1) if pphys > 1 else S[pphys]
        after = (S[plog] - S[pphys]) / (plog - pphys)
        infl = {"avg_gain_per_core_up_to_phys": before, "avg_gain_per_extra_thread": after,
                "drop_pct": (1 - after / before) * 100}
        print(f"\nMarginal speedup per added worker: <= P_phys: {before:.3f} | > P_phys: {after:.3f} "
              f"-> drop of {infl['drop_pct']:.1f} %")
    else:
        print("\nP_log == P_phys: no SMT; check the P-core -> E-core boundary in the table above.")
    tag = emit_verify_tag("PHASE2", STUDENT_ID, s_obs, wrows[-1]["S"])
    print("\n" + tag)
    save("phase2", {"strong": srows, "weak": wrows, "s": s, "s_inf": s_inf, "s_theory": s_th,
                    "s_obs": s_obs, "inflection": infl, "tag": tag})
