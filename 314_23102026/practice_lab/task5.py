"""Practice Task 5 - Thread oversubscription threshold (10,000 CPU-bound hashing tasks)."""
import hashlib, time
from concurrent.futures import ThreadPoolExecutor
from labcommon import *

TASKS = 10_000 if not QUICK else 1_000
# hashlib only releases the GIL for inputs > 2047 bytes, so each task hashes a 4 KB block 100x
# (same total bytes as 1 KB x 500 would suggest ~, but the threads can really run in parallel).
PAYLOAD = (b"CSS314-" + str(STUDENT_ID).encode()) * 400
PAYLOAD = PAYLOAD[:4096]
ROUNDS = 100 if not QUICK else 20


def task(_):
    h = hashlib.sha256
    d = PAYLOAD
    for _ in range(ROUNDS):
        d = h(d).digest() + PAYLOAD[32:]
    return d[0]


def run(pool_size):
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=pool_size) as ex:
        list(ex.map(task, range(TASKS)))
    return (time.perf_counter() - t0) * 1000


def main():
    start_log(__file__, "task5")
    banner("TASK 5: Thread Oversubscription Threshold")
    c = logical_cores()
    sizes = [1, max(1, c // 2), c, c * 2, c * 4, c * 16, 256]
    seen, uniq = set(), []
    for s in sizes:
        if s not in seen:
            seen.add(s); uniq.append(s)
    print(f"{TASKS:,} tasks, each = {ROUNDS} x SHA-256 over a 4 KB block | cores = {c}")
    print(f"{'Pool Size':>10} | {'Execution Time (ms)':>20} | {'Speedup vs 1 thread':>20} | Status")
    times, base, best_t, worsen_at = [], None, None, None
    for s in uniq:
        t = min(run(s) for _ in range(2))
        base = base or t
        status = "OK"
        if best_t is not None and s > c and t > best_t * 1.05 and worsen_at is None:
            worsen_at = s; status = "<-- WORSENING (context-switch overhead)"
        best_t = t if best_t is None else min(best_t, t)
        print(f"{s:>10} | {t:>20.1f} | {base / t:>19.2f}x | {status}")
    if worsen_at:
        print(f"\nExecution time starts worsening at pool size = {worsen_at} (beyond the useful parallelism of {c} cores).")
    else:
        print("\nNo clear degradation observed in the tested pool sizes (time stayed within 5% of the best).")


if __name__ == "__main__":
    main()
