"""Experiment C - remediation via local batch buffering (flush pre-aggregated chunks only)."""
import time
from multiprocessing import Process, Queue
from labutil import *


def buffered_worker(out_queue, items_per_worker, batch_size=10_000):
    buffer = []
    for i in range(items_per_worker):
        buffer.append(i % 7)
        if len(buffer) >= batch_size:
            out_queue.put(sum(buffer))     # flush a pre-aggregated chunk once every 10,000 items
            buffer.clear()
    if buffer:
        out_queue.put(sum(buffer))
    out_queue.put(None)                    # sentinel end-of-work token


def run_buffered(p, total_items=10_000_000):
    q = Queue()
    items_per_worker = total_items // p
    workers = [Process(target=buffered_worker, args=(q, items_per_worker)) for _ in range(p)]
    t0 = time.perf_counter()
    for w in workers:
        w.start()
    total_sum, active = 0, p
    while active > 0:
        val = q.get()
        if val is None:
            active -= 1
        else:
            total_sum += val
    for w in workers:
        w.join()
    return time.perf_counter() - t0, total_sum


if __name__ == "__main__":
    start_log("exp_c")
    total = 10_000_000 if not QUICK else 1_000_000
    rt, sums = {}, {}
    for p in (1, 2, 4, 8):
        rt[p], sums[p] = run_buffered(p, total)
    res = report(rt, "C buffered")
    print(f"S8 = {res['S']['8']:.2f}x (target > 5.0) | e(8) = {res['e']['8']:.3f} (target <= 0.05)")
    print(f"Volume {total:,} items (25x the {400_000:,} of Exp B); reduction sums per P: {sums}")
    save("exp_c", res)
