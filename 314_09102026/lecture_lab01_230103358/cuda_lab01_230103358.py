"""
CSS314 | Week 6 (09.10.2026) | LABORATORY EXPERIMENTAL PROTOCOL
Applied Massive Parallelism: CUDA Python, Thread Geometries, and Hardware Latency Pitfalls
Student: Nurdaulet Serketay | ID: 230103358

Sections 1-6 of the protocol in one script (hardware telemetry, CPU-vs-GPU crossover,
missing-guard experiment, thread-coordinate inspector, race condition, 2D vignette, checksum).

    python cuda_lab01_230103358.py            # real GPU (Colab T4) or simulator on a laptop
Writes: lab01_output_230103358.txt, lab01_report_230103358.md
"""
import gpu_env  # noqa: F401  (must be first)
import hashlib
import math
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from numba import cuda

STUDENT_ID = "230103358"
STUDENT_NAME = "Nurdaulet Serketay"
HERE = Path(__file__).resolve().parent


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.o = sys.stdout

    def write(self, s):
        self.o.write(s)
        self.f.write(s)

    def flush(self):
        self.o.flush()
        self.f.flush()


def dev_name():
    n = cuda.get_current_device().name
    return n.decode("utf-8") if isinstance(n, bytes) else str(n)


# ------------------------------------------------------------------ SECTION 1
def section1():
    print("=" * 70 + "\nSECTION 1: HARDWARE TELEMETRY (Task 1.1)\n" + "=" * 70)
    info = {"driver": "N/A (no NVIDIA driver)", "cuda": "N/A", "name": "N/A", "vram": "N/A",
            "cc": "N/A", "max_tpb": "1024 (CUDA architectural limit; simulator)"}
    if not gpu_env.SIMULATED:
        try:
            out = subprocess.check_output(["nvidia-smi"], text=True)
            print(out)
            for line in out.splitlines():
                if "Driver Version" in line:
                    info["driver"] = line.split("Driver Version:")[1].split()[0]
                    info["cuda"] = line.split("CUDA Version:")[1].split()[0]
            q = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader"], text=True)
            info["vram"] = q.strip().splitlines()[0]
        except Exception as e:                                    # pragma: no cover
            print("nvidia-smi failed:", e)
        d = cuda.get_current_device()
        print(f"Device Name: {dev_name()}")
        print(f"Compute Capability: {d.compute_capability}")
        print(f"Multiprocessor Count (SMs): {getattr(d, 'MULTIPROCESSOR_COUNT', 'N/A')}")
        print(f"Max Threads Per Block: {d.MAX_THREADS_PER_BLOCK}")
        print(f"Max Block Dimensions: {d.MAX_BLOCK_DIM_X}, {d.MAX_BLOCK_DIM_Y}, {d.MAX_BLOCK_DIM_Z}")
        print(f"Warp Size: {d.WARP_SIZE}")
        info.update(name=dev_name(), cc=f"{d.compute_capability[0]}.{d.compute_capability[1]}",
                    max_tpb=str(d.MAX_THREADS_PER_BLOCK))
    else:
        print("!! No NVIDIA GPU/driver on this machine -> running on the Numba CUDA SIMULATOR.")
        print("!! Telemetry fields below are N/A; numbers from a real T4 can only come from Colab.")
        print(f"Host: {platform.platform()} | Python {platform.python_version()}")
        print("Warp Size: 32 | Max Threads Per Block: 1024 (architectural limits)")
    return info


# ------------------------------------------------------------------ SECTION 2
def double_cpu_pure(arr):
    out = np.empty_like(arr)
    for i in range(len(arr)):
        out[i] = arr[i] * 2.0
    return out


@cuda.jit
def double_gpu_kernel(d_in, d_out):
    idx = cuda.grid(1)
    if idx < d_in.shape[0]:
        d_out[idx] = d_in[idx] * 2.0


def benchmark_run(N, student_id_seed=1234):
    np.random.seed(student_id_seed)
    h_in = np.random.rand(N).astype(np.float32)
    cpu_limit = gpu_env.scale(1_000_000, 100_000)
    if N <= cpu_limit:
        t0 = time.perf_counter()
        _ = double_cpu_pure(h_in)
        cpu_time_ms = (time.perf_counter() - t0) * 1000.0
    else:
        cpu_time_ms = float("nan")
    threads_per_block = 256
    blocks_per_grid = (N + threads_per_block - 1) // threads_per_block
    d_warmup = cuda.to_device(np.ones(10, dtype=np.float32))
    double_gpu_kernel[1, 32](d_warmup, d_warmup)
    cuda.synchronize()
    t0 = time.perf_counter()
    d_in = cuda.to_device(h_in)
    d_out = cuda.device_array_like(d_in)
    double_gpu_kernel[blocks_per_grid, threads_per_block](d_in, d_out)
    h_out = d_out.copy_to_host()
    cuda.synchronize()
    gpu_total_ms = (time.perf_counter() - t0) * 1000.0
    t0 = time.perf_counter()
    double_gpu_kernel[blocks_per_grid, threads_per_block](d_in, d_out)
    cuda.synchronize()
    gpu_compute_ms = (time.perf_counter() - t0) * 1000.0
    assert np.allclose(h_out, h_in * 2.0)
    return cpu_time_ms, gpu_total_ms, gpu_compute_ms


def section2():
    print("\n" + "=" * 70 + "\nSECTION 2: THE LIE OF GPU SPEED & THE CROSSOVER EXPERIMENT\n" + "=" * 70)
    sizes = gpu_env.scale([100, 1_000, 10_000, 100_000, 1_000_000, 5_000_000, 10_000_000],
                          [100, 1_000, 10_000, 50_000])
    rows, crossover = [], None
    print(f"{'N':>12} | {'CPU (ms)':>12} | {'GPU Total (ms)':>15} | {'GPU Kernel (ms)':>16} | Winner")
    for N in sizes:
        cpu, tot, ker = benchmark_run(N)
        winner = "CPU" if (math.isnan(cpu) is False and cpu < tot) else ("GPU" if not math.isnan(cpu) else "GPU (CPU skipped)")
        if crossover is None and not math.isnan(cpu) and tot < cpu:
            crossover = N
        rows.append((N, cpu, tot, ker, winner))
        print(f"{N:>12,} | {cpu:>12.4f} | {tot:>15.4f} | {ker:>16.4f} | {winner}")
    print(f"\nEmpirical crossover point N* (GPU total < CPU): {crossover if crossover else 'not reached in tested range'}")
    return rows, crossover


# ------------------------------------------------------------------ SECTION 3
@cuda.jit
def defective_kernel(d_arr):
    idx = cuda.grid(1)
    d_arr[idx] = 999.0                     # FORBIDDEN: no bounds check


@cuda.jit
def inspect_threads_kernel(log_block, log_thread, log_global, log_active, N):
    t_idx = cuda.threadIdx.x
    b_idx = cuda.blockIdx.x
    g_idx = cuda.grid(1)
    if g_idx < log_block.shape[0]:
        log_block[g_idx] = b_idx
        log_thread[g_idx] = t_idx
        log_global[g_idx] = g_idx
        log_active[g_idx] = 1 if g_idx < N else 0


def section3():
    print("\n" + "=" * 70 + "\nSECTION 3: THREAD GEOMETRY & BOUNDARY MEMORY CORRUPTION\n" + "=" * 70)
    N = 1000
    h_arr = np.zeros(N, dtype=np.float32)
    d_arr = cuda.to_device(h_arr)
    print("Launching defective kernel with 1024 threads on 1000-element array...")
    observed = ""
    try:
        defective_kernel[4, 256](d_arr)
        cuda.synchronize()
        print("Execution finished (or did it crash?). Checking host copy...")
        h_result = d_arr.copy_to_host()
        print(f"Elements processed: {len(h_result)}. Last element: {h_result[-1]}")
        observed = (f"No Python exception. Kernel returned normally; host copy has {len(h_result)} elements, "
                    f"last element = {h_result[-1]}. Threads 1000-1023 wrote 999.0 past the end of the buffer "
                    f"(silent VRAM corruption or an asynchronous CUDA_ERROR_ILLEGAL_ADDRESS on a later sync).")
    except Exception as e:
        observed = f"{type(e).__name__}: {str(e)[:200]}"
        print("Defective kernel raised ->", observed)
    print("Observed behaviour:", observed)

    N, tpb = 37, 8
    bpg = (N + tpb - 1) // tpb
    total = bpg * tpb
    log = [cuda.device_array(total, dtype=np.int32) for _ in range(4)]
    inspect_threads_kernel[bpg, tpb](*log, N)
    cuda.synchronize()
    lb, lt, lg, la = [x.copy_to_host() for x in log]
    print(f"\n{'Global ID':<10} | {'Block ID':<10} | {'Thread ID':<10} | {'Status':<10}")
    print("-" * 50)
    for i in range(32, 40):
        status = "ACTIVE" if la[i] == 1 else "IDLE (GUARDED)"
        print(f"{lg[i]:<10} | {lb[i]:<10} | {lt[i]:<10} | {status:<10}")
    calc = dict(blocks=bpg, threads=total, active=int(la.sum()), idle=int(total - la.sum()))
    print(f"\nTotal Blocks Allocated: {calc['blocks']} | Total Hardware Threads Launched: {calc['threads']}")
    print(f"Active Working Threads: {calc['active']} | Idle Guarded Threads: {calc['idle']}")
    return observed, calc


# ------------------------------------------------------------------ SECTION 4
@cuda.jit
def naive_sum_kernel(d_arr, d_total):
    idx = cuda.grid(1)
    if idx < d_arr.shape[0]:
        d_total[0] += d_arr[idx]           # DATA RACE


@cuda.jit
def atomic_sum_kernel(d_arr, d_total):
    idx = cuda.grid(1)
    if idx < d_arr.shape[0]:
        cuda.atomic.add(d_total, 0, d_arr[idx])


def section4():
    print("\n" + "=" * 70 + "\nSECTION 4: THE RACE CONDITION CRIME SCENE\n" + "=" * 70)
    N = gpu_env.scale(50_000, 4_000)                    # 50,000 ones on a real GPU
    h = np.ones(N, dtype=np.float32)
    d_arr = cuda.to_device(h)
    bpg = (N + 255) // 256
    trials = []
    print(f"Array: {N:,} ones (expected sum = {float(N):,.1f})")
    print(f"{'Trial':<8}{'Target':>12}{'Naive output':>16}{'Lost updates':>16}")
    for t in range(1, 6):
        d_total = cuda.to_device(np.zeros(1, dtype=np.float32))
        naive_sum_kernel[bpg, 256](d_arr, d_total)
        cuda.synchronize()
        v = float(d_total.copy_to_host()[0])
        trials.append(v)
        print(f"Trial {t:<2}{float(N):>12.1f}{v:>16.1f}{float(N) - v:>16.1f}")
    d_total = cuda.to_device(np.zeros(1, dtype=np.float32))
    atomic_sum_kernel[bpg, 256](d_arr, d_total)
    cuda.synchronize()
    atomic_val = float(d_total.copy_to_host()[0])
    print(f"Atomic Sum Output: {atomic_val} (exactly {float(N):,.1f}? {'Yes' if atomic_val == float(N) else 'No'})")

    def timeit(k):
        dt = cuda.to_device(np.zeros(1, dtype=np.float32))
        k[bpg, 256](d_arr, dt); cuda.synchronize()          # warm-up
        t0 = time.perf_counter()
        for _ in range(5):
            dt = cuda.to_device(np.zeros(1, dtype=np.float32))
            k[bpg, 256](d_arr, dt)
        cuda.synchronize()
        return (time.perf_counter() - t0) / 5 * 1000.0

    tn, ta = timeit(naive_sum_kernel), timeit(atomic_sum_kernel)
    print(f"Naive Kernel Time: {tn:.3f} ms vs. Atomic Kernel Time: {ta:.3f} ms")
    return trials, atomic_val, tn, ta, N


# ------------------------------------------------------------------ SECTION 5
@cuda.jit
def radial_vignette_2d(d_canvas, width, height, center_x, center_y):
    x, y = cuda.grid(2)
    if x < width and y < height:
        dx = float(x - center_x)
        dy = float(y - center_y)
        dist = math.sqrt(dx * dx + dy * dy)
        max_dist = math.sqrt(float(center_x ** 2 + center_y ** 2))
        intensity = 1.0 - (dist / max_dist)
        if intensity < 0.0:
            intensity = 0.0
        d_canvas[y, x] = intensity


def section5():
    print("\n" + "=" * 70 + "\nSECTION 5: 2D GRID IMAGE/MATRIX PROCESSING (radial vignette)\n" + "=" * 70)
    WIDTH = HEIGHT = gpu_env.scale(1024, 128)
    canvas = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    d_canvas = cuda.to_device(canvas)
    threads_2d = (16, 16)
    blocks_2d = ((WIDTH + 15) // 16, (HEIGHT + 15) // 16)
    radial_vignette_2d[blocks_2d, threads_2d](d_canvas, WIDTH, HEIGHT, WIDTH // 2, HEIGHT // 2)
    cuda.synchronize()
    res = d_canvas.copy_to_host()
    c = WIDTH // 2
    print(f"Generated 2D matrix shape: {res.shape}. Center value: {res[c, c]:.3f}")
    print(f"Blocks in X: {blocks_2d[0]} | Blocks in Y: {blocks_2d[1]} | Total Blocks: {blocks_2d[0] * blocks_2d[1]}")
    print(f"Pixel at center ({c},{c}) = {res[c, c]:.6f} | Pixel at corner (0,0) = {res[0, 0]:.6f}")
    return d_canvas, blocks_2d, float(res[c, c]), float(res[0, 0]), WIDTH


# ------------------------------------------------------------------ SECTION 6
def generate_lab_checksum(student_id_str, d_canvas, exp_table_crossover):
    h = hashlib.sha256()
    h.update(student_id_str.strip().encode("utf-8"))
    h.update(gpu_env.device_info()["name"].encode("utf-8"))
    h.update(d_canvas.copy_to_host()[:10, :10].tobytes())
    h.update(str(exp_table_crossover).encode("utf-8"))
    digest = h.hexdigest()[:16].upper()
    print("=" * 60)
    print(f"OFFICIAL VERIFICATION CHECKSUM TOKEN: {digest}")
    print("=" * 60)
    return digest


def main():
    sys.stdout = Tee(HERE / f"lab01_output_{STUDENT_ID}.txt")
    print(f"Student: {STUDENT_NAME} | ID: {STUDENT_ID} | Session: 09.10.2026 | "
          f"Mode: {'SIMULATOR' if gpu_env.SIMULATED else 'REAL GPU'}")
    info = section1()
    rows, crossover = section2()
    observed, calc = section3()
    trials, atomic_val, tn, ta, n_sum = section4()
    d_canvas, blocks_2d, centre, corner, W = section5()
    print("\n" + "=" * 70 + "\nSECTION 6: FINAL AI-IMMUNE VERIFICATION CHECKSUM\n" + "=" * 70)
    crossover_n = crossover if crossover else 100000
    token = generate_lab_checksum(STUDENT_ID, d_canvas, crossover_n)

    r = []
    a = r.append
    a(f"# CUDA Lab 01 - Laboratory Experimental Protocol\n\n**Student:** {STUDENT_NAME} | **ID:** {STUDENT_ID} | "
      f"**Date:** 09.10.2026 | **Mode:** {'Numba CUDA SIMULATOR (no NVIDIA GPU) - reduced sizes' if gpu_env.SIMULATED else 'real GPU'}\n")
    a("## Task 1.1 - Hardware telemetry\n")
    for k, lab in (("driver", "NVIDIA Driver Version"), ("cuda", "CUDA Version supported by driver"),
                   ("name", "Allocated GPU name"), ("vram", "Total VRAM"),
                   ("cc", "Compute capability"), ("max_tpb", "Max threads per block")):
        a(f"- {lab}: **{info[k]}**")
    a("\n## Section 2 - Crossover experiment\n")
    a("| N | CPU (ms) | GPU Total (ms) | GPU Kernel Only (ms) | Winner |\n|---|---|---|---|---|")
    for N, cpu, tot, ker, w in rows:
        a(f"| {N:,} | {cpu:.4f} | {tot:.4f} | {ker:.4f} | {w} |")
    a(f"\n**Q1. Crossover N\\*** = {crossover if crossover else 'not reached in the tested range'}.\n")
    n0 = rows[0]
    pct = (1 - n0[3] / n0[2]) * 100 if n0[2] > 0 else 0
    a(f"**Q2.** At N = 100 the CPU needs {n0[1]:.4f} ms but the GPU round trip needs {n0[2]:.4f} ms, of which only "
      f"{n0[3]:.4f} ms is the kernel (~{pct:.0f}% of the elapsed time is not computation). The rest is fixed latency: "
      "two PCIe transfers (host->device, device->host), device allocation, kernel-launch overhead and driver "
      "synchronisation. For tiny arrays this latency dwarfs 100 multiplications; the GPU only wins when "
      "the amount of parallel work amortises that fixed cost.\n")
    a("## Section 3 - Missing guard & thread inspector\n")
    a(f"**Observed behaviour of the defective kernel:** {observed}\n")
    a(f"For N = 37, block size 8: total blocks = **{calc['blocks']}**, hardware threads launched = **{calc['threads']}**, "
      f"active threads = **{calc['active']}**, idle guarded threads = **{calc['idle']}**.\n")
    a("## Section 4 - Race condition\n")
    a(f"Array of {n_sum:,} ones (expected sum {float(n_sum):,.1f}).\n")
    a("| Trial | Target | Naive output | Lost updates |\n|---|---|---|---|")
    for i, v in enumerate(trials, 1):
        a(f"| {i} | {float(n_sum):,.1f} | {v:.1f} | {float(n_sum) - v:.1f} |")
    a(f"\nAtomic sum = {atomic_val} -> {'exactly the expected sum (Yes)' if atomic_val == float(n_sum) else 'No'}. "
      f"Naive kernel {tn:.3f} ms vs atomic kernel {ta:.3f} ms.\n")
    a("**Why atomics are slower:** an atomic read-modify-write on one address is executed by the memory system "
      "(L2) one request at a time; thousands of threads that target `total[0]` are serialised in a queue, so the "
      "kernel loses its parallelism and becomes latency-bound on a single address. The naive kernel is faster "
      "only because it is wrong (updates overwrite each other).\n")
    a("## Section 5 - 2D vignette\n")
    a(f"Grid dimensions: blocks X = {blocks_2d[0]}, blocks Y = {blocks_2d[1]}, total = {blocks_2d[0] * blocks_2d[1]} "
      f"(image {W}x{W}, 16x16 threads). Centre pixel = {centre:.6f}; corner pixel (0,0) = {corner:.6f}.\n")
    a(f"## Section 6 - Verification checksum\n\n**TOKEN: `{token}`**\n")
    (HERE / f"lab01_report_{STUDENT_ID}.md").write_text("\n".join(r), encoding="utf-8")
    print(f"\nReport written: lab01_report_{STUDENT_ID}.md")


if __name__ == "__main__":
    main()
