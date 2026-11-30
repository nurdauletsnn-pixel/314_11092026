"""Lecture Task 8 - no NVIDIA GPU branch: 1024x1024 matmul, non-tiled vs 16x16 vs 64x64 blocking."""
import time
import numpy as np
from numba import njit, prange
from labcommon import *

N = 1024 if not QUICK else 256


@njit(parallel=True)
def mm_naive(A, B, C):
    n = A.shape[0]
    for i in prange(n):
        for j in range(n):
            s = 0.0
            for k in range(n):
                s += A[i, k] * B[k, j]          # B walks down a column -> cache misses
            C[i, j] = s


@njit(parallel=True)
def mm_tiled(A, B, C, bs):
    n = A.shape[0]
    C[:] = 0.0
    nb = (n + bs - 1) // bs
    for bi in prange(nb):
        i0 = bi * bs
        for k0 in range(0, n, bs):
            for j0 in range(0, n, bs):
                for i in range(i0, min(i0 + bs, n)):
                    for k in range(k0, min(k0 + bs, n)):
                        a = A[i, k]
                        for j in range(j0, min(j0 + bs, n)):
                            C[i, j] += a * B[k, j]


def best(fn, reps=3):
    b = 1e9
    for _ in range(reps):
        t0 = time.perf_counter(); fn(); b = min(b, time.perf_counter() - t0)
    return b * 1000


def main():
    start_log(__file__, "task8")
    banner("TASK 8: Compute Geometry - tiled CPU matrix multiplication (no NVIDIA GPU)")
    rng = np.random.default_rng(STUDENT_ID)
    A = rng.random((N, N)); B = rng.random((N, N)); C = np.zeros((N, N))
    ref = A @ B
    mm_naive(A[:8, :8].copy(), B[:8, :8].copy(), np.zeros((8, 8)))
    mm_tiled(A, B, C, 16)
    rows = []
    t = best(lambda: mm_naive(A, B, C)); ok = np.allclose(C, ref); rows.append(("non-tiled (i-j-k)", t, ok))
    for bs in (16, 64):
        t = best(lambda: mm_tiled(A, B, C, bs)); ok = np.allclose(C, ref); rows.append((f"tiled {bs}x{bs}", t, ok))
    base = rows[0][1]
    print(f"{N}x{N} float64, threads via prange")
    print(f"{'Variant':<20}{'Runtime (ms)':>14}{'vs non-tiled':>14}{'Correct':>9}")
    for n, t, ok in rows:
        print(f"{n:<20}{t:>14.1f}{base / t:>13.2f}x{str(ok):>9}")
    print("Cache-miss latency shows up as the runtime gap: tiling keeps a block of B in L1/L2 and reuses it.")


if __name__ == "__main__":
    main()
