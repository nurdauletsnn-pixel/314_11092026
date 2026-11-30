"""Experiment A - The stubborn serial tail (0.40 s sequential pause -> flat Karp-Flatt)."""
import time, math
from multiprocessing import Pool
from labutil import *


def heavy_math(n):
    return sum(math.sin(i) * math.cos(i) for i in range(1, n))


def run_experiment(workers, total_chunks=16, chunk_size=2_000_000):
    t0 = time.perf_counter()
    time.sleep(0.40)                                # intentional sequential bottleneck (~12% serial fraction)
    with Pool(processes=workers) as pool:
        pool.map(heavy_math, [chunk_size] * total_chunks)
    return time.perf_counter() - t0


if __name__ == "__main__":
    start_log("exp_a")
    print(f"Execution Cores: {os.cpu_count()} | CPU: {cpu_model()}")
    cs = 2_000_000 if not QUICK else 200_000
    runtimes = {p: run_experiment(p, 16, cs) for p in (1, 2, 4)}
    res = report(runtimes, "A serial tail")
    r = res["e"]["4"] / res["e"]["2"]
    print(f"e(4)/e(2) = {r:.2f}  (instructor check: within [0.80, 1.25] -> {'OK' if 0.8 <= r <= 1.25 else 'outside'})")
    save("exp_a", res)
