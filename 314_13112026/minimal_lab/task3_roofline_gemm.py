"""Phase 3 - empirical roofline (DRAM bandwidth + FMA peak) and progressive GEMM with a BS sweep."""
import multiprocessing as mp
from array import array
from multiprocessing import shared_memory
from harness import run_benchmark, emit_verify_tag
from labio import *

MB = 64 if not QUICK else 8
FMA_FLOPS = 60_000_000 if not QUICK else 3_000_000
N = 256 if not QUICK else 64
BS_LIST = [8, 16, 32, 64, 96, 128]


def copy_worker(names, start, end):
    a = shared_memory.SharedMemory(name=names[0]); b = shared_memory.SharedMemory(name=names[1])
    mv_a, mv_b = a.buf, b.buf
    mv_a[start:end] = mv_b[start:end]             # native memcpy
    del mv_a, mv_b
    a.close(); b.close()


def fma_worker(flops):
    a, b = 1.0000001, 1e-7
    x0 = x1 = x2 = x3 = x4 = x5 = x6 = x7 = 0.5
    x8 = x9 = x10 = x11 = x12 = x13 = x14 = x15 = 0.25
    for _ in range(flops // 32):                  # 16 FMAs = 32 FLOPs per iteration
        x0 = x0 * a + b; x1 = x1 * a + b; x2 = x2 * a + b; x3 = x3 * a + b
        x4 = x4 * a + b; x5 = x5 * a + b; x6 = x6 * a + b; x7 = x7 * a + b
        x8 = x8 * a + b; x9 = x9 * a + b; x10 = x10 * a + b; x11 = x11 * a + b
        x12 = x12 * a + b; x13 = x13 * a + b; x14 = x14 * a + b; x15 = x15 * a + b
    return x0 + x15


def _views(names):
    sh = [shared_memory.SharedMemory(name=n) for n in names]
    return sh, [s.buf.cast("d") for s in sh]


def gemm_worker(args):
    variant, bs, i0, i1, names = args
    sh, (A, B, C) = _views(names)
    _compute(variant, bs, i0, i1, A, B, C)      # inner frame: its slice views die on return
    for v in (A, B, C):
        v.release()
    for s in sh:
        s.close()


def _compute(variant, bs, i0, i1, A, B, C):
    n = N
    if variant == 1:                                   # naive i-j-k, strided over B
        for i in range(i0, i1):
            for j in range(n):
                dot = 0.0
                for k in range(n):
                    dot += A[i * n + k] * B[k * n + j]
                C[i * n + j] = dot
    elif variant == 2:                                 # i-k-j, unit stride
        for i in range(i0, i1):
            crow = [0.0] * n
            for k in range(n):
                aik = A[i * n + k]
                brow = B[k * n:(k + 1) * n]
                crow = [c + aik * b for c, b in zip(crow, brow)]
            C[i * n:(i + 1) * n] = array("d", crow)
    else:                                              # 6-loop blocked, (i,k,j) micro-kernel
        for i in range(i0, i1):
            C[i * n:(i + 1) * n] = array("d", [0.0] * n)
        for ib in range(i0, i1, bs):
            for kb in range(0, n, bs):
                for jb in range(0, n, bs):
                    j1 = min(jb + bs, n)
                    for i in range(ib, min(ib + bs, i1)):
                        crow = list(C[i * n + jb:i * n + j1])
                        for k in range(kb, min(kb + bs, n)):
                            aik = A[i * n + k]
                            brow = B[k * n + jb:k * n + j1]
                            crow = [c + aik * b for c, b in zip(crow, brow)]
                        C[i * n + jb:i * n + j1] = array("d", crow)


def run_gemm(pool, p, variant, bs, names):
    rows = [N * i // p for i in range(p + 1)]
    if variant == 3:                                   # align row blocks to the tile size
        rows = [min(N, ((N * i // p + bs - 1) // bs) * bs) for i in range(p + 1)]
        rows[-1] = N
    pool.map(gemm_worker, [(variant, bs, rows[i], rows[i + 1], names) for i in range(p)])


if __name__ == "__main__":
    start_log("phase3")
    hw = hardware(); p = hw["p_phys"]
    print(f"P_phys = {p} | L1d={hw['l1d']} L2={hw['l2']} L3={hw['l3']} bytes")
    # ---- 3A roofline
    size = MB * 10 ** 6
    A_ = shared_memory.SharedMemory(create=True, size=size); B_ = shared_memory.SharedMemory(create=True, size=size)
    B_.buf[:1024] = bytes(range(256)) * 4
    bounds = [size * i // p for i in range(p + 1)]
    with mp.Pool(p) as pool:
        st = run_benchmark(lambda: pool.starmap(copy_worker, [((A_.name, B_.name), bounds[i], bounds[i + 1]) for i in range(p)]),
                           warmup=WARMUP, runs=RUNS)
        bw = 2 * MB * 10 ** 6 / (st.median_ms / 1e3) / 1e9
        st2 = run_benchmark(lambda: pool.map(fma_worker, [FMA_FLOPS] * p), warmup=WARMUP, runs=RUNS)
        psus = p * FMA_FLOPS / (st2.median_ms / 1e3) / 1e9
    A_.close(); A_.unlink(); B_.close(); B_.unlink()
    ridge = psus / bw
    print(f"Sustained DRAM bandwidth: {bw:.2f} GB/s | sustained Python compute: {psus:.4f} GFLOP/s | "
          f"ridge point I* = {ridge:.5f} FLOP/B")
    # ---- 3B GEMM
    shs = [shared_memory.SharedMemory(create=True, size=N * N * 8) for _ in range(3)]
    names = [s.name for s in shs]
    A, B, C = [s.buf.cast("d") for s in shs]
    import random
    random.seed(STUDENT_ID)
    for i in range(N * N):
        A[i] = random.random(); B[i] = random.random()
    flops = 2 * N ** 3
    res = {}
    with mp.Pool(p) as pool:
        def timed(v, bs):
            st = run_benchmark(lambda: run_gemm(pool, p, v, bs, names), warmup=WARMUP, runs=max(3, RUNS // 2))
            return st.median_ms, flops / (st.median_ms / 1e3) / 1e9
        t1, g1 = timed(1, 0); c1 = list(C)
        t2, g2 = timed(2, 0); c2 = list(C)
        res["v1"] = (t1, g1); res["v2"] = (t2, g2)
        d12 = max(abs(a - b) for a, b in zip(c1, c2))
        v3 = {}
        for bs in BS_LIST:
            tt, gg = timed(3, bs)
            v3[bs] = (tt, gg, max(abs(a - b) for a, b in zip(c2, C)))
    for v in (A, B, C):
        v.release()
    for s in shs:
        s.close(); s.unlink()
    bs_star = max(v3, key=lambda b: v3[b][1])
    print(f"\nN={N} | footprint 3*N^2*8 = {3 * N * N * 8 / 1e6:.2f} MB | max|V1-V2| = {d12:.2e}")
    print(f"{'variant':<14}{'median ms':>11}{'GFLOP/s':>10}{'W_tile B':>10}{'I FLOP/B':>10}{'%roof':>8}")

    def roof(i):
        return min(psus, i * bw)
    print(f"{'V1 naive':<14}{t1:>11.1f}{g1:>10.4f}{'-':>10}{0.125:>10.3f}{g1 / roof(0.125) * 100:>7.1f}%")
    print(f"{'V2 reordered':<14}{t2:>11.1f}{g2:>10.4f}{'-':>10}{0.125:>10.3f}{g2 / roof(0.125) * 100:>7.1f}%")
    for bs, (tt, gg, dd) in v3.items():
        w = 3 * bs * bs * 8
        i = bs / 12
        print(f"{'V3 BS=' + str(bs):<14}{tt:>11.1f}{gg:>10.4f}{w:>10}{i:>10.2f}{gg / roof(i) * 100:>7.1f}%   max|V3-V2|={dd:.1e}")
    print(f"Optimal tile BS* = {bs_star}: W_tile = {3 * bs_star ** 2 * 8} B vs L1d = {hw['l1d']} B, L2 = {hw['l2']} B")
    tag = emit_verify_tag("PHASE3", STUDENT_ID, g1, v3[bs_star][1])
    print("\n" + tag)
    save("phase3", {"bw": bw, "psus": psus, "ridge": ridge, "n": N, "v1": res["v1"], "v2": res["v2"],
                    "v3": {str(k): v for k, v in v3.items()}, "bs_star": bs_star, "tag": tag, "hw": hw})
