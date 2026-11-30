"""Experiment B - the contention traffic jam: every increment under one shared lock."""
import time
from multiprocessing import Process, Value, Lock
from labutil import *


def contended_worker(shared_counter, lock, iterations):
    for _ in range(iterations):
        with lock:                                  # heavy lock contention & cache-line bouncing
            shared_counter.value += 1


def run_contended(p, total_increments=2_000_000):
    increments_per_worker = total_increments // p
    counter = Value('i', 0)
    lock = Lock()
    procs = [Process(target=contended_worker, args=(counter, lock, increments_per_worker)) for _ in range(p)]
    t0 = time.perf_counter()
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join()
    t1 = time.perf_counter()
    assert counter.value == total_increments
    return t1 - t0


if __name__ == "__main__":
    start_log("exp_b")
    total = 2_000_000 if not QUICK else 200_000
    cores = [1, 2, 4]
    runtimes = {p: run_contended(p, total) for p in cores}
    res = report(runtimes, "B contention")
    t1 = runtimes[1]
    print(f"Negative speedup check: T4 ({runtimes[4]:.3f}s) > T1 ({t1:.3f}s)? {runtimes[4] > t1}")
    save("exp_b", res)
