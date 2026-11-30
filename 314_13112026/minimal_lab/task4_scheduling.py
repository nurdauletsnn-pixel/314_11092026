"""Phase 4 - skewed workload: block static vs cyclic static vs shared-memory dynamic chunk queue."""
import math, multiprocessing as mp, time
from labio import *
from harness import emit_verify_tag

N = 8000 if not QUICK else 800
DIV = 40


def work(i):
    acc = 0.0
    for k in range(1 + int((i / DIV) ** 2)):          # K(i) = 1 + floor((i/40)^2) heavy iterations
        acc += math.sqrt(abs(math.sin(k) * math.cos(k)) + 1.0)
    return acc


def worker(mode, t, p, chunk, counter, tw):
    t0 = time.perf_counter()
    if mode == "block":
        for i in range(t * N // p, (t + 1) * N // p):
            work(i)
    elif mode == "cyclic":
        for i in range(t, N, p):
            work(i)
    else:
        while True:
            with counter.get_lock():
                s = counter.value; counter.value += chunk
            if s >= N:
                break
            for i in range(s, min(s + chunk, N)):
                work(i)
    tw[t] = (time.perf_counter() - t0) * 1000


def run(mode, p, chunk=1):
    counter = mp.Value("i", 0); tw = mp.Array("d", p)
    ps = [mp.Process(target=worker, args=(mode, t, p, chunk, counter, tw)) for t in range(p)]
    t0 = time.perf_counter()
    for x in ps: x.start()
    for x in ps: x.join()
    wall = (time.perf_counter() - t0) * 1000
    ts = list(tw)
    return wall, max(ts) / (sum(ts) / p)


if __name__ == "__main__":
    start_log("phase4")
    hw = hardware(); p = hw["p_phys"]
    print(f"N={N} items, K(i) = 1 + floor((i/{DIV})^2), p = P_phys = {p}")
    print(f"{'strategy':<22}{'T_wall ms':>11}{'lambda':>9}")
    rows = {}
    for name, mode, c in (("1 block static", "block", 1), ("2 cyclic static", "cyclic", 1)):
        w, lam = run(mode, p, c); rows[name] = (w, lam); print(f"{name:<22}{w:>11.1f}{lam:>9.3f}")
    dyn = {}
    for c in (1, 8, 64, 512):
        w, lam = run("dynamic", p, c); dyn[c] = (w, lam)
        print(f"{'3 dynamic C=' + str(c):<22}{w:>11.1f}{lam:>9.3f}")
    cstar = min(dyn, key=lambda c: dyn[c][0])
    print(f"Optimal chunk C* = {cstar} (lowest wall time)")
    tag = emit_verify_tag("PHASE4", STUDENT_ID, rows["1 block static"][0], dyn[cstar][0])
    print("\n" + tag)
    save("phase4", {"rows": rows, "dyn": {str(k): v for k, v in dyn.items()}, "cstar": cstar, "tag": tag, "n": N, "p": p})
