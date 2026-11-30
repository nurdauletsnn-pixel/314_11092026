"""Practice Task 1 - Row-major vs column-major parallel cache traversal (8000 x 8000 float64)."""
import time
import numpy as np
import numba
from numba import njit, prange
from labcommon import *

N = 8000 if not QUICK else 2000


@njit(parallel=True)
def sum_rows(m, nblocks):
    n = m.shape[0]
    part = np.zeros(nblocks)
    for b in prange(nblocks):
        lo, hi = b * n // nblocks, (b + 1) * n // nblocks
        s = 0.0
        for i in range(lo, hi):                 # Mode A: workers own row slices, walk columns linearly
            for j in range(n):
                s += m[i, j]
        part[b] = s
    return part.sum()


@njit(parallel=True)
def sum_cols(m, nblocks):
    n = m.shape[1]
    part = np.zeros(nblocks)
    for b in prange(nblocks):
        lo, hi = b * n // nblocks, (b + 1) * n // nblocks
        s = 0.0
        for j in range(lo, hi):                 # Mode B: workers own column slices, jump a row each step
            for i in range(m.shape[0]):
                s += m[i, j]
        part[b] = s
    return part.sum()


def best(fn, reps=3):
    b = 1e9
    for _ in range(reps):
        t0 = time.perf_counter(); r = fn(); b = min(b, time.perf_counter() - t0)
    return b * 1000, r


def main():
    start_log(__file__, "task1")
    banner("TASK 1: Row-Major vs. Column-Major Parallel Cache Traversal")
    print(f"Student ID: {STUDENT_ID} | logical cores: {logical_cores()} | physical cores: {physical_cores()}")
    m = np.random.default_rng(STUDENT_ID).random((N, N))
    nb = physical_cores()
    sum_rows(m[:64, :64].copy(), nb); sum_cols(m[:64, :64].copy(), nb)       # JIT warm-up
    ta, ra = best(lambda: sum_rows(m, nb))
    tb, rb = best(lambda: sum_cols(m, nb))
    print(f"Matrix {N} x {N} float64 ({m.nbytes / 1e6:.0f} MB), {nb} parallel workers")
    print(f"Mode A (row-major slices)     : {ta:10.2f} ms   sum = {ra:.4f}")
    print(f"Mode B (column-major/strided) : {tb:10.2f} ms   sum = {rb:.4f}")
    print(f"Cache penalty factor (Mode B / Mode A) = {tb / ta:.2f}x")


if __name__ == "__main__":
    main()
