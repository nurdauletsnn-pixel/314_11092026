"""Lecture Task 3 - Cache-line contention (false sharing): unpadded vs padded vs local."""
import threading, time
import numpy as np
from numba import njit
from labcommon import *

ITERS = 50_000_000 if not QUICK else 5_000_000


@njit(nogil=True)
def hammer(dst, src, slot, iters):
    # dst and src are the SAME buffer; the compiler cannot prove that, so every iteration performs
    # a real load + store on the shared cache line (no register promotion).
    for _ in range(iters):
        dst[slot] = src[slot] + 1


@njit(nogil=True)
def local_version(dst, slot, iters):
    acc = 0
    for _ in range(iters):
        acc += 1                       # private register
    dst[slot] = acc                    # one write at the very end


def run(kind, nthreads):
    stride = 8 if kind == "padded" else 1          # 8 x int64 = 64 bytes
    buf = np.zeros(nthreads * stride + 8, dtype=np.int64)
    if kind == "local":
        target = lambda i: local_version(buf, i * 8, ITERS)
    else:
        target = lambda i: hammer(buf, buf, i * stride, ITERS)
    ths = [threading.Thread(target=target, args=(i,)) for i in range(nthreads)]
    t0 = time.perf_counter()
    for t in ths: t.start()
    for t in ths: t.join()
    el = time.perf_counter() - t0
    assert all(buf[i * stride] == ITERS for i in range(nthreads)) or kind == "local" and all(buf[i * 8] == ITERS for i in range(nthreads))
    return el


def main():
    start_log(__file__, "task3")
    banner("TASK 3: Cache Line Contention (False Sharing)")
    n = max(2, physical_cores())
    print(f"Threads = physical cores = {n} | {ITERS:,} increments per thread")
    hammer(np.zeros(16, np.int64), np.zeros(16, np.int64), 0, 10)       # JIT warm-up
    local_version(np.zeros(16, np.int64), 0, 10)
    res = {k: min(run(k, n) for _ in range(3)) for k in ("unpadded", "padded", "local")}
    print(f"Unpadded shared_counts[i] (adjacent int64, 1 cache line): {res['unpadded'] * 1000:10.1f} ms")
    print(f"Padded (64-byte spacing, separate lines)                : {res['padded'] * 1000:10.1f} ms")
    print(f"Local variable, single write at the end                 : {res['local'] * 1000:10.1f} ms")
    print(f"Execution ratio Unpadded / Padded = {res['unpadded'] / res['padded']:.2f}x")
    print(f"Execution ratio Unpadded / Local  = {res['unpadded'] / res['local']:.2f}x")
    print("Note: Apple Silicon uses 128-byte lines, so 64-byte padding may remove only part of the sharing.")


if __name__ == "__main__":
    main()
