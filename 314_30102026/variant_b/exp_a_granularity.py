"""Experiment A - the granularity trap: chunksize=1 (micro-tasks) vs chunksize=10,000 (coarse)."""
import time
from multiprocessing import Pool
from labutil import *


def collatz_steps(n):
    steps = 0
    while n > 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        steps += 1
    return steps


def run_granularity(workers, total_items=1_000_000, chunk_size=1):
    numbers = range(1, total_items + 1)
    t0 = time.perf_counter()
    with Pool(processes=workers) as pool:
        # chunk_size=1 creates one IPC task envelope per number (micro-tasks)
        results = pool.map(collatz_steps, numbers, chunksize=chunk_size)
    return time.perf_counter() - t0, sum(results)


if __name__ == "__main__":
    start_log("exp_a")
    items = 1_000_000 if not QUICK else 50_000
    out = {}
    checks = set()
    for label, cs in (("k=1 (fine)", 1), ("k=10000 (coarse)", 10_000 if not QUICK else 1_000)):
        rt = {}
        for p in (1, 2, 4, 8):
            t, s = run_granularity(p, items, cs)
            rt[p] = t; checks.add(s)
        out[label] = report(rt, f"A {label}")
        print(f"   S8 = {out[label]['S']['8']:.2f}x\n")
    assert len(checks) == 1, "results differ between configurations!"
    fine, coarse = out["k=1 (fine)"], out["k=10000 (coarse)"]
    print(f"Dispatch starvation proof: T8(k=1) = {fine['T']['8']:.2f}s vs T8(coarse) = {coarse['T']['8']:.2f}s "
          f"({fine['T']['8'] / coarse['T']['8']:.1f}x slower with micro-tasks)")
    save("exp_a", {"fine": fine, "coarse": coarse})
