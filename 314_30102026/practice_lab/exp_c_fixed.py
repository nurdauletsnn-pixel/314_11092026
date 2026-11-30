"""Experiment C - the privatization fix: private accumulators, ONE reduction at the end."""
import time
from multiprocessing import Pool
from labutil import *


def private_worker(iterations):
    local_sum = 0                                   # thread-local accumulation, zero shared state
    for _ in range(iterations):
        local_sum += 1
    return local_sum


def run_privatized(p, total_increments=20_000_000):
    increments_per_worker = total_increments // p
    tasks = [increments_per_worker] * p
    t0 = time.perf_counter()
    with Pool(processes=p) as pool:
        results = pool.map(private_worker, tasks)
    total = sum(results)                            # synchronize exactly ONCE at the end
    t1 = time.perf_counter()
    assert total == total_increments
    return t1 - t0


if __name__ == "__main__":
    start_log("exp_c")
    total = 20_000_000 if not QUICK else 2_000_000
    runtimes = {p: run_privatized(p, total) for p in (1, 2, 4)}
    res = report(runtimes, "C privatized")
    print(f"E4 = {res['E']['4']:.1f}% (instructor check: > 70% -> {'OK' if res['E']['4'] > 70 else 'low on this CPU'}); "
          f"T4 < T1: {runtimes[4] < runtimes[1]}")
    save("exp_c", res)
