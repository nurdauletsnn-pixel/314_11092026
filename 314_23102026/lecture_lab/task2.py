"""Lecture Task 2 - Multi-core scaling vs Amdahl's law (P = 0.95)."""
import time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from labcommon import *

N = 20_000_000 if not QUICK else 2_000_000


def chunk_sum(a, lo, hi):
    return float(a[lo:hi].sum())          # NumPy releases the GIL -> true parallelism


def parallel_sum(a, workers):
    bounds = np.linspace(0, a.size, workers + 1, dtype=np.int64)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(chunk_sum, a, int(bounds[i]), int(bounds[i + 1])) for i in range(workers)]
        return sum(f.result() for f in futs)


def best_time(fn, reps=5):
    best = 1e9
    for _ in range(reps):
        t0 = time.perf_counter(); fn(); best = min(best, time.perf_counter() - t0)
    return best * 1000.0


def main():
    start_log(__file__, "task2")
    banner("TASK 2: Multi-Core Scaling vs. Amdahl's Law (P = 0.95)")
    a = np.random.default_rng(STUDENT_ID).random(N)
    ref = float(a.sum())
    mc = logical_cores()
    workers = sorted({1, 2, 4, mc, mc * 2})
    print(f"Array: {N:,} float64 | max_cores = {mc}")
    print(f"{'Cores':>6} | {'Wall Time (ms)':>15} | {'Speedup':>8} | {'Amdahl Upper Bound':>19}")
    print("-" * 58)
    t1 = None
    for p in workers:
        t = best_time(lambda: parallel_sum(a, p))
        assert abs(parallel_sum(a, p) - ref) < 1e-6 * N
        t1 = t if t1 is None else t1
        print(f"{p:>6} | {t:>15.3f} | {t1 / t:>7.2f}x | {amdahl(p):>18.2f}x")
    print("(Speedup S(p) = T(1)/T(p); Amdahl bound = 1/((1-P)+P/p), P=0.95)")


if __name__ == "__main__":
    main()
