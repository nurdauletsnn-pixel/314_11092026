"""Lecture Task 7 - Arithmetic intensity vs memory bottleneck (copy vs sin*cos+tan)."""
import time
import numpy as np
import numba
from numba import njit, prange
from labcommon import *

N = 30_000_000 if not QUICK else 3_000_000


@njit(parallel=True)
def kernel_copy(a, b):
    for i in prange(a.size):
        b[i] = a[i]


@njit(parallel=True)
def kernel_trig(a, b):
    for i in prange(a.size):
        b[i] = np.sin(a[i]) * np.cos(a[i]) + np.tan(a[i])


def timed(k, a, b, t):
    numba.set_num_threads(t)
    k(a, b)
    best = 1e9
    for _ in range(5):
        t0 = time.perf_counter(); k(a, b); best = min(best, time.perf_counter() - t0)
    return best


def main():
    start_log(__file__, "task7")
    banner("TASK 7: Arithmetic Intensity vs. Memory Bottlenecks")
    mc = numba.config.NUMBA_NUM_THREADS
    a = np.random.default_rng(STUDENT_ID).random(N); b = np.empty_like(a)
    counts = sorted({1, 2, mc})
    eff = {}
    for name, k in (("Kernel A (memory-bound vector copy)", kernel_copy),
                    ("Kernel B (compute-bound sin*cos+tan)", kernel_trig)):
        print(f"\n{name}  N={N:,}")
        print(f"{'Cores':>6} | {'Time (ms)':>10} | {'Speedup':>8} | {'Efficiency':>10}")
        t1 = None
        for t in counts:
            el = timed(k, a, b, t)
            t1 = el if t1 is None else t1
            sp = t1 / el; e = sp / t
            print(f"{t:>6} | {el * 1000:>10.2f} | {sp:>7.2f}x | {e * 100:>9.1f}%")
        eff[name] = e
    ea, eb = list(eff.values())
    print(f"\nEfficiency at {counts[-1]} cores: A (copy) = {ea * 100:.1f}%   B (trig) = {eb * 100:.1f}%")
    if ea < eb - 0.05:
        print("CONCLUSION: Kernel A (vector copy) stalled in scaling due to memory-channel saturation: it moves "
              "bytes but does ~0 FLOPs per byte, so extra cores just wait for DRAM, while Kernel B (sin/cos/tan, "
              "hundreds of FLOPs per element) keeps scaling with the core count.")
    else:
        print("CONCLUSION: neither kernel stalled clearly on this machine/core count (the memory system had enough "
              "bandwidth for the cores used); Kernel A is still the one that would saturate the memory channels "
              "first because its arithmetic intensity is ~0 FLOP/byte.")


if __name__ == "__main__":
    main()
