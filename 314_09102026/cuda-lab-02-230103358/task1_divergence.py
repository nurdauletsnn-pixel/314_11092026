"""Task 1 - Warp divergence microbenchmark (uniform / interleaved / warp-aligned)."""
import gpu_env  # noqa: F401  (must be first: selects GPU or simulator)
import json
import time
from pathlib import Path

import numpy as np
from numba import cuda

N = gpu_env.scale(2 ** 20, 2 ** 12)          # 1,048,576 on a real GPU
ITERS = gpu_env.scale(1000, 100)             # 1,000 iterations per element
TPB = 256
F = np.float32
MUL, ADD, SUB, DIV = F(1.0001), F(0.0001), F(0.0001), F(1.0001)


@cuda.jit
def kernel_uniform(y, n, iters):
    """Kernel A: identical arithmetic for every thread: y = y*1.0001 + 0.0001."""
    i = cuda.grid(1)
    if i < n:
        v = y[i]
        for _ in range(iters):
            v = v * MUL + ADD
        y[i] = v


@cuda.jit
def kernel_divergent(y, n, iters):
    """Kernel B: even/odd interleaved branch -> adjacent threads of one warp diverge."""
    i = cuda.grid(1)
    if i < n:
        v = y[i]
        if i % 2 == 0:
            for _ in range(iters):          # path 1: multiply-accumulate
                v = v * MUL + ADD
        else:
            for _ in range(iters):          # path 2: subtract-divide
                v = (v - SUB) / DIV
        y[i] = v


@cuda.jit
def kernel_warp_aligned(y, n, iters):
    """Kernel C: branch on warp_id = idx // 32 -> whole warps take the same path."""
    i = cuda.grid(1)
    if i < n:
        v = y[i]
        warp_id = i // 32
        if warp_id % 2 == 0:
            for _ in range(iters):
                v = v * MUL + ADD
        else:
            for _ in range(iters):
                v = (v - SUB) / DIV
        y[i] = v


def bench(kernel, d_y, n, iters, trials=10):
    blocks = (n + TPB - 1) // TPB
    kernel[blocks, TPB](d_y, n, iters)              # warm-up launch (compiles)
    cuda.synchronize()
    times = []
    for _ in range(trials):
        t0 = time.perf_counter()
        kernel[blocks, TPB](d_y, n, iters)
        cuda.synchronize()
        times.append((time.perf_counter() - t0) * 1000.0)
    return float(np.mean(times)), float(np.std(times))


def run_benchmarks():
    h = np.ones(N, dtype=np.float32)
    d_y = cuda.to_device(h)                         # transfers are NOT timed
    out = {}
    for name, k in (("A_uniform", kernel_uniform), ("B_interleaved_divergence", kernel_divergent),
                    ("C_warp_aligned", kernel_warp_aligned)):
        m, s = bench(k, d_y, N, ITERS)
        out[name] = {"mean_ms": m, "std_ms": s}
    return out


def main():
    info = gpu_env.device_info()
    print(f"Device: {info['name']} | CC {info['cc']} | N = {N:,} | iterations/element = {ITERS}")
    res = run_benchmarks()
    base = res["A_uniform"]["mean_ms"]
    print(f"{'Kernel':<28}{'mean (ms)':>12}{'std (ms)':>12}{'vs A':>9}")
    for k, v in res.items():
        print(f"{k:<28}{v['mean_ms']:>12.3f}{v['std_ms']:>12.3f}{v['mean_ms'] / base:>8.2f}x")
    res["_meta"] = {"N": N, "iters": ITERS, "device": info}
    Path("results").mkdir(exist_ok=True)
    Path("results/task1.json").write_text(json.dumps(res, indent=2))
    if info["simulated"]:
        print("NOTE: simulator timings measure Python threads, NOT warp divergence. "
              "Run on a real GPU (Colab T4) for meaningful divergence numbers.")


if __name__ == "__main__":
    main()
