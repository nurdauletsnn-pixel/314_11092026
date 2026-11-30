"""Lecture Task 1 - Hardware probe & serial baseline (single thread)."""
import platform, time
import numpy as np
from labcommon import *

N = 20_000_000 if not QUICK else 1_000_000


def main():
    start_log(__file__, "task1")
    banner("TASK 1: Hardware Probe & Serial Baseline")
    print(f"Student ID : {STUDENT_ID}")
    print(f"OS         : {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"CPU model  : {cpu_model()}")
    print(f"Logical cores (os.cpu_count) : {logical_cores()} | physical cores: {physical_cores()}")
    rng = np.random.default_rng(STUDENT_ID)
    a = rng.random(N, dtype=np.float64)                       # seeded with the Student ID
    t0 = time.perf_counter()
    s = float(a.sum())                                        # single-threaded
    mean = s / N
    var = float(((a - mean) ** 2).sum() / N)                  # serial pass 2
    std = var ** 0.5
    ms = (time.perf_counter() - t0) * 1000.0
    print(f"Elements   : {N:,} float64 (seed = {STUDENT_ID})")
    print(f"Sum        : {s:.6f}")
    print(f"Std dev    : {std:.8f}")
    print(f"Wall-clock (serial sum + std) : {ms:.3f} ms")


if __name__ == "__main__":
    main()
