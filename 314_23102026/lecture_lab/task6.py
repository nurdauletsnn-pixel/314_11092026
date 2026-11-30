"""Lecture Task 6 - Synchronisation cost & data loss (race vs lock)."""
import sys, threading, time
import numpy as np
from numba import njit
from labcommon import *

THREADS = 4
INCS = 2_000_000 if not QUICK else 200_000


@njit(nogil=True)
def racy_native(dst, src, iters):
    # unsynchronised read-modify-write on ONE shared counter (dst and src alias the same array,
    # so every iteration is a real load + add + store -> genuine multi-core data race)
    for _ in range(iters):
        dst[0] = src[0] + 1


def py_nolock(c):
    for _ in range(INCS):
        c[0] += 1


def py_locked(c, lock):
    for _ in range(INCS):
        with lock:
            c[0] += 1


def run_threads(target, *args):
    ths = [threading.Thread(target=target, args=args) for _ in range(THREADS)]
    t0 = time.perf_counter()
    for t in ths: t.start()
    for t in ths: t.join()
    return (time.perf_counter() - t0) * 1000


def main():
    start_log(__file__, "task6")
    banner("TASK 6: Synchronization Cost & Data Loss")
    expected = THREADS * INCS
    buf = np.zeros(1, np.int64)
    racy_native(buf, buf, 10); buf[0] = 0                      # JIT warm-up
    t_race = run_threads(racy_native, buf, buf, INCS)
    actual = int(buf[0]); lost = expected - actual
    print("--- 4 threads, 2,000,000 increments each, NO synchronization (native nogil code) ---")
    print(f"Expected final value : {expected:,}")
    print(f"Actual final value   : {actual:,}")
    print(f"Updates lost to race : {lost:,}  ({lost / expected * 100:.2f} % of updates lost)   [{t_race:.1f} ms]")
    c1 = [0]; t_py = run_threads(py_nolock, c1)
    c2 = [0]; t_lock = run_threads(py_locked, c2, threading.Lock())
    print("\n--- correct version: threading.Lock around every increment (Python) ---")
    print(f"Final value with Lock: {c2[0]:,} (correct: {c2[0] == expected})")
    print(f"Python loop without lock : {t_py:.1f} ms | with Lock: {t_lock:.1f} ms")
    print(f"Wall-clock penalty introduced by the lock: {t_lock - t_py:+.1f} ms ({t_lock / t_py:.2f}x)")
    if lost == 0:
        print("(No loss in this run - re-run; on a single-core machine races are rare.)")


if __name__ == "__main__":
    main()
