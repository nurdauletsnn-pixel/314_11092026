"""Experiment B - the inter-process Queue choke-point (every item crosses an IPC boundary)."""
import time
from multiprocessing import Process, Queue
from labutil import *


def queue_worker(out_queue, items_per_worker):
    for i in range(items_per_worker):
        out_queue.put(i % 7)               # pathological: every iteration crosses an IPC boundary


def run_queue_benchmark(p, total_items=400_000):
    q = Queue()
    items_per_worker = total_items // p
    workers = [Process(target=queue_worker, args=(q, items_per_worker)) for _ in range(p)]
    t0 = time.perf_counter()
    for w in workers:
        w.start()
    collected = 0
    while collected < total_items:         # master consumes everything from the shared channel
        _ = q.get()
        collected += 1
    for w in workers:
        w.join()
    t1 = time.perf_counter()
    return t1 - t0


if __name__ == "__main__":
    start_log("exp_b")
    total = 400_000 if not QUICK else 40_000
    cores = [1, 2, 4, 8]
    runtimes = {p: run_queue_benchmark(p, total) for p in cores}
    t1 = runtimes[1]
    print("\n--- Queue Contention Karp-Flatt Analysis ---")
    for p in [2, 4, 8]:
        tp = runtimes[p]
        sp = t1 / tp
        e = ((p * tp / t1) - 1.0) / (p - 1.0)
        print(f"P={p:2d} | Time={tp:6.3f}s | Speedup={sp:5.2f}x | Karp-Flatt e={e:6.3f}")
    print(f"T1={runtimes[1]:.3f}s T4={runtimes[4]:.3f}s T8={runtimes[8]:.3f}s | "
          f"runtime rises monotonically with P: {runtimes[1] < runtimes[2] < runtimes[4] < runtimes[8]}")
    res = report(runtimes, "B queue")
    save("exp_b", res)
