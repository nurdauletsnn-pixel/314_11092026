"""Practice Task 2 - PRNG state bottleneck: shared locked PRNG vs independent per-thread PRNG."""
import random, threading, time, math
import numpy as np
from numba import njit
from labcommon import *

TOTAL = 40_000_000 if not QUICK else 1_000_000
SHARED_SAMPLES = 1_000_000 if not QUICK else 200_000     # pure-Python locked version is measured on a subset
THREADS = 4


@njit(nogil=True)
def mc_independent(seed, n):
    np.random.seed(seed)                                   # private generator state per thread
    c = 0
    for _ in range(n):
        x = np.random.random(); y = np.random.random()
        if x * x + y * y <= 1.0:
            c += 1
    return c


def run_independent():
    per = TOTAL // THREADS
    res = [0] * THREADS
    def w(i):
        res[i] = mc_independent(STUDENT_ID * 10 + i, per)       # Seed = (ID * 10) + thread_index
    ths = [threading.Thread(target=w, args=(i,)) for i in range(THREADS)]
    t0 = time.perf_counter()
    for t in ths: t.start()
    for t in ths: t.join()
    el = (time.perf_counter() - t0) * 1000
    return 4.0 * sum(res) / (per * THREADS), el


def run_shared():
    rng = random.Random(STUDENT_ID); lock = threading.Lock()
    per = SHARED_SAMPLES // THREADS
    res = [0] * THREADS
    def w(i):
        c = 0
        for _ in range(per):
            with lock:                                      # every draw serialised on ONE generator
                x = rng.random(); y = rng.random()
            if x * x + y * y <= 1.0:
                c += 1
        res[i] = c
    ths = [threading.Thread(target=w, args=(i,)) for i in range(THREADS)]
    t0 = time.perf_counter()
    for t in ths: t.start()
    for t in ths: t.join()
    el = (time.perf_counter() - t0) * 1000
    return 4.0 * sum(res) / (per * THREADS), el


def main():
    start_log(__file__, "task2")
    banner("TASK 2: Pseudo-Random Generator State Bottleneck")
    mc_independent(1, 10)
    pi_s, t_s = run_shared()
    t_s_full = t_s * TOTAL / SHARED_SAMPLES
    pi_i, t_i = run_independent()
    print(f"Target: {TOTAL:,} sample points, {THREADS} threads")
    print(f"Shared PRNG (mutex) : pi = {pi_s:.6f} | |error| = {abs(pi_s - math.pi):.2e} | "
          f"{t_s:.1f} ms measured on {SHARED_SAMPLES:,} samples -> {t_s_full:.0f} ms extrapolated to {TOTAL:,}")
    print(f"Independent PRNGs   : pi = {pi_i:.6f} | |error| = {abs(pi_i - math.pi):.2e} | {t_i:.1f} ms on {TOTAL:,} samples")
    print(f"Speedup from eliminating generator locking: {t_s_full / t_i:.1f}x "
          "(shared version is extrapolated from the measured sub-run; it is pure Python + mutex)")


if __name__ == "__main__":
    main()
