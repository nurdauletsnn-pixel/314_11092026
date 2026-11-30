"""Practice Task 3 - Prefix scan: serial vs 2-pass parallel chunked scan, with verification."""
import sys, time
import numpy as np
from numba import njit, prange
from labcommon import *

N = 2_000_000


@njit
def scan_serial(a):
    out = np.empty_like(a)
    out[0] = a[0]
    for i in range(1, a.size):
        out[i] = out[i - 1] + a[i]
    return out


@njit(parallel=True)
def scan_parallel(a, chunks):
    n = a.size
    out = np.empty_like(a)
    sums = np.zeros(chunks, dtype=a.dtype)
    for c in prange(chunks):                       # pass 1: local inclusive scans + chunk totals
        lo, hi = c * n // chunks, (c + 1) * n // chunks
        s = 0
        for i in range(lo, hi):
            s += a[i]; out[i] = s
        sums[c] = s
    offs = np.zeros(chunks, dtype=a.dtype)         # offset reduction (tiny, serial)
    for c in range(1, chunks):
        offs[c] = offs[c - 1] + sums[c - 1]
    for c in prange(chunks):                       # pass 2: apply offsets
        lo, hi = c * n // chunks, (c + 1) * n // chunks
        o = offs[c]
        for i in range(lo, hi):
            out[i] += o
    return out


def best(fn, reps=7):
    b = 1e9
    for _ in range(reps):
        t0 = time.perf_counter(); r = fn(); b = min(b, time.perf_counter() - t0)
    return b * 1000, r


def main():
    start_log(__file__, "task3")
    banner("TASK 3: Prefix Scan (Step Efficiency vs. Work Efficiency)")
    a = np.random.default_rng(STUDENT_ID).integers(1, 11, N).astype(np.int64)
    chunks = logical_cores() * 4
    scan_serial(a[:100]); scan_parallel(a[:100], 4)
    ts, s = best(lambda: scan_serial(a))
    tp, p = best(lambda: scan_parallel(a, chunks))
    ok = p[-1] == s[-1] and np.array_equal(p, s)
    print(f"{N:,} integers in [1,10], seed {STUDENT_ID}, {chunks} chunks")
    print(f"Serial Time (ms): {ts:.3f} | Parallel Time (ms): {tp:.3f} | Speedup: {ts / tp:.2f}x | "
          f"Verification: {'PASS' if ok else 'FAIL'}")
    print(f"last element serial = {s[-1]}, parallel = {p[-1]}")
    if p[-1] != s[-1]:
        print("ASSERTION FAILED: parallel_output[-1] != serial_output[-1]")
        sys.exit(1)


if __name__ == "__main__":
    main()
