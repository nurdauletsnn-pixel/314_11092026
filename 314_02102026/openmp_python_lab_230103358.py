"""
CSS314 | Week 5 (02.10.2026) | LAB PRACTICUM: OpenMP Multi-Core Scaling in Python
Student : Nurdaulet Serketay | ID: 230103358

Challenge 1: Monte Carlo pi  (Amdahl / speedup / efficiency)
Challenge 2: Mandelbrot      (load imbalance, row vs column decomposition)
Challenge 3: 2D heat stencil (memory-bandwidth bound, float64 vs float32)

Run:   python openmp_python_lab_230103358.py
Needs: pip install numpy numba matplotlib
Writes (next to this script): output_230103358.txt, mandelbrot_output.png,
                               lab_report_230103358.md  (Table 1 + answers A-D)
Set LAB_QUICK=1 to run a ~20x smaller smoke-test.
"""
import os
import sys
import time
import platform
import subprocess
from pathlib import Path

import numpy as np
import numba
from numba import njit, prange

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

STUDENT_NAME = "Nurdaulet Serketay"
STUDENT_ID = "230103358"
HERE = Path(__file__).resolve().parent
QUICK = os.environ.get("LAB_QUICK") == "1"


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
class Tee:
    """Duplicate stdout into output_<ID>.txt so the raw console log is a deliverable."""

    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.o = sys.stdout

    def write(self, s):
        self.o.write(s)
        self.f.write(s)

    def flush(self):
        self.o.flush()
        self.f.flush()


def cpu_model():
    try:
        if sys.platform == "darwin":
            return subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        if sys.platform.startswith("linux"):
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or platform.machine()


MAX_T = numba.config.NUMBA_NUM_THREADS


# ----------------------------------------------------------------------------
# Challenge 1 - Monte Carlo pi
# ----------------------------------------------------------------------------
@njit(parallel=True)
def monte_carlo_pi(n_samples):
    inside_circle = 0
    for i in prange(n_samples):
        x = np.random.uniform(0.0, 1.0)
        y = np.random.uniform(0.0, 1.0)
        if x * x + y * y <= 1.0:
            inside_circle += 1          # Numba turns this into a per-thread reduction
    return (4.0 * inside_circle) / n_samples


def challenge1():
    print("=" * 72)
    print("CHALLENGE 1: The Core Speedometer & Amdahl's Law")
    print("=" * 72)
    print(f"Hardware Threads Detected: {MAX_T}")
    _ = monte_carlo_pi(10_000)                       # JIT warm-up
    samples = 6_000_000 if QUICK else 120_000_000
    counts = sorted({t for t in [1, 2, 4, 8, MAX_T] if t <= MAX_T})
    print(f"{'Threads':<10} | {'Time (s)':<12} | {'Speedup':<10} | {'Efficiency (%)':<15}")
    print("-" * 55)
    rows, t1 = [], None
    for t in counts:
        numba.set_num_threads(t)
        s = time.perf_counter()
        pi_est = monte_carlo_pi(samples)
        el = time.perf_counter() - s
        if t == 1:
            t1, sp, eff = el, 1.0, 100.0
        else:
            sp = t1 / el
            eff = sp / t * 100.0
        rows.append((t, el, sp, eff, pi_est))
        print(f"{t:<10} | {el:<12.4f} | {sp:<9.2f}x | {eff:<15.1f}")
    numba.set_num_threads(MAX_T)
    print(f"pi estimate (last run) = {rows[-1][4]:.6f}  (|error| = {abs(rows[-1][4]-np.pi):.2e})")
    print(f"Numba threading layer: {numba.threading_layer()}")
    return rows, samples


# ----------------------------------------------------------------------------
# Challenge 2 - Mandelbrot
# ----------------------------------------------------------------------------
@njit(parallel=True)
def render_mandelbrot_rows(h, w, max_iter):
    img = np.zeros((h, w), dtype=np.int32)
    for r in prange(h):
        cy = -1.2 + (r / h) * 2.4
        for c in range(w):
            cx = -2.0 + (c / w) * 2.5
            z_real, z_imag = 0.0, 0.0
            it = 0
            while (z_real * z_real + z_imag * z_imag <= 4.0) and (it < max_iter):
                next_real = z_real * z_real - z_imag * z_imag + cx
                z_imag = 2.0 * z_real * z_imag + cy
                z_real = next_real
                it += 1
            img[r, c] = it
    return img


@njit(parallel=True)
def render_mandelbrot_cols(h, w, max_iter):
    img = np.zeros((h, w), dtype=np.int32)
    for c in prange(w):
        cx = -2.0 + (c / w) * 2.5
        for r in range(h):
            cy = -1.2 + (r / h) * 2.4
            z_real, z_imag = 0.0, 0.0
            it = 0
            while (z_real * z_real + z_imag * z_imag <= 4.0) and (it < max_iter):
                next_real = z_real * z_real - z_imag * z_imag + cx
                z_imag = 2.0 * z_real * z_imag + cy
                z_real = next_real
                it += 1
            img[r, c] = it
    return img


def challenge2():
    print()
    print("=" * 72)
    print("CHALLENGE 2: Load Imbalance & Dynamic Scheduling (Mandelbrot)")
    print("=" * 72)
    _ = render_mandelbrot_rows(100, 100, 50)
    _ = render_mandelbrot_cols(100, 100, 50)
    H, W, MAX_IT = (600, 600, 300) if QUICK else (2500, 2500, 1000)

    t0 = time.perf_counter()
    grid_rows = render_mandelbrot_rows(H, W, MAX_IT)
    t_rows = time.perf_counter() - t0
    t1 = time.perf_counter()
    grid_cols = render_mandelbrot_cols(H, W, MAX_IT)
    t_cols = time.perf_counter() - t1

    print(f"Row-Parallel Render Time:    {t_rows:.3f} s")
    print(f"Column-Parallel Render Time: {t_cols:.3f} s")
    print(f"Outputs identical: {np.array_equal(grid_rows, grid_cols)}")

    plt.figure(figsize=(8, 8))
    plt.imshow(grid_rows, cmap="magma", extent=[-2.0, 0.5, -1.2, 1.2])
    plt.title(f"Mandelbrot {H}x{W} (Render: {t_rows:.2f}s)")
    plt.axis("off")
    plt.savefig(HERE / "mandelbrot_output.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("Saved image: mandelbrot_output.png")

    # imbalance illustration: work (iterations) in the top 20% vs the central 20% of rows
    work_per_row = grid_rows.sum(axis=1).astype(np.float64)
    top20 = work_per_row[: int(0.2 * H)].sum()
    mid20 = work_per_row[int(0.4 * H): int(0.6 * H)].sum()
    print(f"Work in top-20% rows: {top20:.3e} iterations | centre-20% rows: {mid20:.3e} "
          f"iterations | ratio centre/top = {mid20 / max(top20, 1):.1f}x")
    return t_rows, t_cols, (H, W), top20, mid20


# ----------------------------------------------------------------------------
# Challenge 3 - Heat stencil
# ----------------------------------------------------------------------------
@njit(parallel=True)
def heat_step(u, u_next, alpha=0.20):
    rows, cols = u.shape
    for i in prange(1, rows - 1):
        for j in range(1, cols - 1):
            u_next[i, j] = u[i, j] + alpha * (
                u[i + 1, j] + u[i - 1, j] + u[i, j + 1] + u[i, j - 1] - 4.0 * u[i, j]
            )


def run_heat(dtype, grid, steps):
    u = np.zeros((grid, grid), dtype=dtype)
    u_next = np.zeros_like(u)
    for a in (u, u_next):
        a[0, :] = 100.0
        a[:, 0] = 100.0
    heat_step(u, u_next)                      # warm-up (compiles for this dtype)
    u[:] = 0; u_next[:] = 0
    for a in (u, u_next):
        a[0, :] = 100.0
        a[:, 0] = 100.0
    start = time.perf_counter()
    for _ in range(steps):
        heat_step(u, u_next)
        u, u_next = u_next, u
    elapsed = time.perf_counter() - start
    mcells = (grid * grid * steps) / elapsed / 1e6
    return elapsed, mcells


def challenge3():
    print()
    print("=" * 72)
    print("CHALLENGE 3: Stencil Computation & Memory Bandwidth (2D heat)")
    print("=" * 72)
    G, S = (400, 50) if QUICK else (1500, 300)
    e64, m64 = run_heat(np.float64, G, S)
    print(f"[float64] Heat Diffusion Complete: {e64:.3f} s")
    print(f"[float64] Throughput: {m64:.2f} Megacells/sec")
    e32, m32 = run_heat(np.float32, G, S)
    print(f"[float32] Heat Diffusion Complete: {e32:.3f} s")
    print(f"[float32] Throughput: {m32:.2f} Megacells/sec")
    print(f"float64 -> float32 runtime factor: {e64 / e32:.2f}x faster")
    # thread scaling of the stencil (shows the memory wall)
    scal = []
    for t in sorted({1, 2, 4, MAX_T}):
        if t > MAX_T:
            continue
        numba.set_num_threads(t)
        e, m = run_heat(np.float64, G, max(S // 3, 10))
        scal.append((t, e))
    numba.set_num_threads(MAX_T)
    base = scal[0][1]
    print("Stencil thread scaling (float64, reduced step count):")
    for t, e in scal:
        sp = base / e
        print(f"   threads={t:<3d} time={e:7.3f}s  speedup={sp:5.2f}x  efficiency={sp / t * 100:5.1f}%")
    return (e64, m64), (e32, m32), scal, (G, S)


# ----------------------------------------------------------------------------
# report
# ----------------------------------------------------------------------------
def write_report(c1, c2, c3, hw):
    rows, samples = c1
    t_rows, t_cols, (H, W), top20, mid20 = c2
    (e64, m64), (e32, m32), scal, (G, S) = c3
    t1 = rows[0][1]
    tmax = rows[-1][1]
    smax = rows[-1][2]
    emax = rows[-1][3]
    faster = "Row-parallel" if t_rows < t_cols else "Column-parallel"
    md = []
    a = md.append
    a(f"# CSS314 Week 5 - OpenMP Multi-Core Scaling in Python\n")
    a(f"**Student:** {STUDENT_NAME}  |  **ID:** {STUDENT_ID}  |  **Date:** 02.10.2026 (Week 5)\n")
    a(f"**Hardware / CPU:** {hw['cpu']}  |  **Logical threads:** {MAX_T}  |  **OS:** {hw['os']}  |  "
      f"**Python:** {platform.python_version()}  |  **Numba:** {numba.__version__}  |  "
      f"**Threading layer:** {numba.threading_layer()}\n")
    a("## Table 1 - Student Result Scorecard\n")
    a("| Benchmark Challenge | Active Threads | Array Size / Samples | Time (seconds) | Speedup | Efficiency (%) |")
    a("|---|---|---|---|---|---|")
    for t, el, sp, eff, _ in rows:
        label = "1 Thread (Base)" if t == 1 else (f"{t} Threads" if t in (2, 4) else f"{t} Threads (Max)" if t == MAX_T else f"{t} Threads")
        a(f"| Challenge 1: Monte Carlo | {label} | {samples:,} | {el:.4f} | {sp:.2f}x | {eff:.1f}% |")
    a(f"| Challenge 2: Mandelbrot (Rows) | Max Threads ({MAX_T}) | {H} x {W} | {t_rows:.3f} | N/A | N/A |")
    a(f"| Challenge 2: Mandelbrot (Cols) | Max Threads ({MAX_T}) | {H} x {W} | {t_cols:.3f} | N/A | N/A |")
    a(f"| Challenge 3: Heat Stencil (float64) | Max Threads ({MAX_T}) | {G} x {G} x {S} | {e64:.3f} | N/A | N/A |")
    a(f"| Challenge 3: Heat Stencil (float32) | Max Threads ({MAX_T}) | {G} x {G} x {S} | {e32:.3f} | N/A | N/A |")
    a("")
    a(f"Challenge 3 throughput: float64 = {m64:.2f} Mcells/s, float32 = {m32:.2f} Mcells/s.\n")
    a("## Challenge 1 - answers\n")
    a(f"**A.** T_1 (1 thread) = **{t1:.4f} s**, T_max ({rows[-1][0]} threads) = **{tmax:.4f} s** "
      f"(speedup {smax:.2f}x, efficiency {emax:.1f}%).\n")
    a("**B. Why warm-up?** Numba compiles `monte_carlo_pi` lazily on the first call (type inference, LLVM "
      "optimisation, machine-code generation, thread-pool start-up). That one-off cost is hundreds of "
      "milliseconds and is unrelated to the algorithm; without the warm-up call on 10 000 samples the first "
      "measured run (T_1) would contain compilation time, inflate the baseline and produce fake super-linear "
      "speedups for every later thread count.\n")
    a(f"**C. Did efficiency stay at 100%?** No: efficiency at {rows[-1][0]} threads is {emax:.1f}%. "
      "Reasons: (1) Amdahl's law - the serial part (thread launch, final reduction, the Python call) does "
      "not shrink; (2) SMT/hyper-threading or P-core/E-core limits - logical threads beyond the physical "
      "(or performance) cores share execution ports and caches, so each extra thread adds far less than one "
      "core of throughput; (3) thermal/frequency throttling and shared power budget when all cores are busy; "
      "(4) memory-bus contention matters little here because Monte Carlo is compute-bound, but it dominates "
      "in Challenge 3.\n")
    a("**D. Why is `inside_circle += 1` safe in `prange`?** Numba recognises the in-place `+=` on a scalar "
      "inside a `prange` loop as a **reduction variable**. It gives every worker thread its own private "
      "copy (initialised to the identity 0), each thread increments only its own copy with no sharing, and "
      "after the loop the private partial counts are combined with `+` into the original variable. This is "
      "the same as OpenMP's `reduction(+:inside_circle)` clause, so there is no data race and no lost update.\n")
    a("## Challenge 2 - answers\n")
    a(f"**A.** t_rows = {t_rows:.3f} s, t_cols = {t_cols:.3f} s -> **{faster}** decomposition was faster "
      f"({max(t_rows, t_cols) / min(t_rows, t_cols):.2f}x). Rows win when each thread writes whole contiguous "
      "rows of the C-order `img` array; columns make each thread write strided elements.\n")
    a("**B. Cache lines.** NumPy is C-contiguous (row-major): `img[r, c]` and `img[r, c+1]` are adjacent in "
      "memory, 64 bytes (16 int32; 128 B lines on Apple M-series) share one cache line. With row-parallel "
      "work each thread writes complete cache lines of its own rows. With column-parallel work consecutive "
      "writes of one thread are `W*4` bytes apart (a new cache line every write) and neighbouring columns "
      "handled by *different* threads land in the *same* cache line, causing false sharing and "
      "cache-line ping-pong between cores. Writing `img[c, r]` vs `img[r, c]` is exactly this stride swap.\n")
    a(f"**C. Load imbalance.** Work per pixel ranges from 2-3 iterations (far outside the set) to MAX_IT "
      f"(inside). Measured: the centre 20% of rows costs {mid20 / max(top20, 1):.1f}x more iterations than the "
      "top 20%. With static scheduling the thread that owns the top 20% of rows finishes almost immediately "
      "and idles at the implicit barrier while the thread owning the centre rows still computes, so the "
      "run takes as long as the slowest thread. OpenMP `schedule(dynamic, chunk)` (and Numba's work-stealing "
      "chunk queue) hands out small chunks of rows on demand: a thread that finishes early simply grabs "
      "the next chunk, so all threads finish at about the same time.\n")
    a("**D.** Exported image: `mandelbrot_output.png` (attached in this folder).\n")
    a("## Challenge 3 - answers\n")
    a(f"**A.** float64: {e64:.3f} s, {m64:.2f} Mcells/s (see Table 1).\n")
    a(f"**B.** With float32 the runtime changed by a factor of **{e64 / e32:.2f}x** ({e64:.3f} s -> {e32:.3f} s). "
      "A 5-point stencil does ~6 FLOPs per cell but moves 8 bytes (float64) in and out per cell: arithmetic "
      "intensity is well below 1 FLOP/byte, so the kernel is limited by DRAM bandwidth, not by the ALUs. "
      "Halving the element size halves the bytes that must cross the memory bus (and doubles the cells per "
      "cache line), so throughput improves by up to ~2x although the compute capability did not change.\n")
    a("**C. Roofline.** Attainable performance = min(peak FLOP/s, AI x memory bandwidth). For the stencil "
      "AI ~ 0.1-0.2 FLOP/B, so the sloped (bandwidth) roof applies. Once the cores together saturate the "
      "memory controllers, doubling the cores adds execution units but not bytes/s, so speedup flattens. "
      "Measured scaling of the stencil:\n")
    a("| Threads | Time (s) | Speedup | Efficiency |")
    a("|---|---|---|---|")
    base = scal[0][1]
    for t, e in scal:
        a(f"| {t} | {e:.3f} | {base / e:.2f}x | {base / e / t * 100:.1f}% |")
    a("")
    (HERE / f"lab_report_{STUDENT_ID}.md").write_text("\n".join(md), encoding="utf-8")


def main():
    sys.stdout = Tee(HERE / f"output_{STUDENT_ID}.txt")
    hw = {"cpu": cpu_model(), "os": f"{platform.system()} {platform.release()} ({platform.machine()})"}
    print(f"Student: {STUDENT_NAME} | ID: {STUDENT_ID}")
    print(f"Hardware / CPU: {hw['cpu']} | OS: {hw['os']}")
    print(f"Python {platform.python_version()} | Numba {numba.__version__} | NumPy {np.__version__}")
    print(f"Date & Section: 02.10.2026 / Week 5{'  [QUICK MODE]' if QUICK else ''}")
    c1 = challenge1()
    c2 = challenge2()
    c3 = challenge3()
    write_report(c1, c2, c3, hw)
    print(f"\nReport written: lab_report_{STUDENT_ID}.md")


if __name__ == "__main__":
    main()
