"""Lecture Task 5 - Overhead crossover point: y = a*x + b, serial vs multi-threaded."""
import time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from labcommon import *

SIZES = [100, 1_000, 10_000, 100_000, 1_000_000, 10_000_000]
A, B = 2.5, 1.0


def serial(x, y):
    np.multiply(x, A, out=y); y += B


def par(x, y, pool, p):
    n = x.size
    bounds = [n * i // p for i in range(p + 1)]
    def work(i):
        lo, hi = bounds[i], bounds[i + 1]
        np.multiply(x[lo:hi], A, out=y[lo:hi]); y[lo:hi] += B
    list(pool.map(work, range(p)))


def best(fn, reps):
    b = 1e9
    for _ in range(reps):
        t0 = time.perf_counter(); fn(); b = min(b, time.perf_counter() - t0)
    return b * 1000


def main():
    start_log(__file__, "task5")
    banner("TASK 5: The Overhead Crossover Point")
    p = logical_cores()
    print(f"Threads for parallel version: {p}")
    print(f"{'N':>12} | {'Serial (ms)':>12} | {'Parallel (ms)':>14} | Faster")
    prev_slower = None; crossover = None
    with ThreadPoolExecutor(max_workers=p) as pool:
        for n in SIZES:
            x = np.random.default_rng(STUDENT_ID).random(n); y = np.empty_like(x)
            reps = 200 if n <= 10_000 else 30 if n <= 1_000_000 else 8
            ts = best(lambda: serial(x, y), reps)
            tp = best(lambda: par(x, y, pool, p), reps)
            faster = "parallel" if tp < ts else "serial"
            print(f"{n:>12,} | {ts:>12.4f} | {tp:>14.4f} | {faster}")
            if tp >= ts:
                prev_slower = n
            elif crossover is None and prev_slower is not None:
                crossover = (prev_slower, n)
    if crossover:
        print(f"\nCrossover: multi-threading shifts from SLOWER to FASTER between N = {crossover[0]:,} and N = {crossover[1]:,}")
    elif prev_slower is None:
        print("\nParallel was faster for every tested N.")
    else:
        print("\nParallel never beat serial in the tested range.")


if __name__ == "__main__":
    main()
