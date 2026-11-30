"""Module 2 - memory hierarchy & shared memory (Tasks 9-17)."""
from . import gpu_env  # noqa: F401
from . import sim_compat  # noqa: F401
import time
import numpy as np
from numba import cuda, float32, int64

TPB = 256
RADIUS = 3                    # compile-time halo radius for Task 10
KMAX = 15                     # max (odd) filter length for Task 11
TILE = 16
FIR_WEIGHTS = (np.hanning(66)[1:65] / np.hanning(66)[1:65].sum()).astype(np.float32)  # 64 taps


# Task 09 ---------------------------------------------------------------------------------
@cuda.jit
def copy_strided(in_arr, out_arr, stride):
    i = cuda.grid(1)
    n = in_arr.shape[0]
    if i < n:
        j = (i * stride) % n                     # stride 1 = coalesced, >1 = scattered reads
        out_arr[i] = in_arr[j]


def benchmark_strided_access(in_arr, out_arr, stride, repeats=5):
    """Returns effective bandwidth (GB/s) of the strided copy kernel."""
    n = in_arr.shape[0]
    blocks = (n + TPB - 1) // TPB
    copy_strided[blocks, TPB](in_arr, out_arr, stride)           # warm-up
    cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(repeats):
        copy_strided[blocks, TPB](in_arr, out_arr, stride)
    cuda.synchronize()
    sec = (time.perf_counter() - t0) / repeats
    return 2.0 * n * 4 / sec / 1e9


# Task 10 ---------------------------------------------------------------------------------
@cuda.jit
def stencil_1d_shared(in_arr, out_arr, radius):
    tile = cuda.shared.array(shape=(TPB + 2 * RADIUS), dtype=float32)
    n = in_arr.shape[0]
    t = cuda.threadIdx.x
    g = cuda.grid(1)
    base = cuda.blockIdx.x * cuda.blockDim.x
    # centre + halos with boundary clamping ('nearest')
    idx = min(max(g, 0), n - 1)
    tile[t + RADIUS] = in_arr[idx]
    if t < RADIUS:
        tile[t] = in_arr[max(base + t - RADIUS, 0)]
        tile[t + TPB + RADIUS] = in_arr[min(base + TPB + t, n - 1)]
    cuda.syncthreads()
    if g < n:
        acc = 0.0
        for k in range(-radius, radius + 1):
            acc += tile[t + RADIUS + k]
        out_arr[g] = acc / (2 * radius + 1)


# Task 11 ---------------------------------------------------------------------------------
@cuda.jit
def conv_1d_shared_tiled(x, kernel, y):
    tile = cuda.shared.array(shape=(TPB + KMAX - 1), dtype=float32)
    kk = cuda.shared.array(shape=(KMAX), dtype=float32)
    n = x.shape[0]
    K = kernel.shape[0]
    half = K // 2
    t = cuda.threadIdx.x
    g = cuda.grid(1)
    base = cuda.blockIdx.x * cuda.blockDim.x - half
    if t < K:
        kk[t] = kernel[t]
    # cooperative load of TPB + K - 1 samples, zero padding outside the signal
    for s in range(t, TPB + K - 1, TPB):
        gi = base + s
        tile[s] = x[gi] if (gi >= 0 and gi < n) else 0.0
    cuda.syncthreads()
    if g < n:
        acc = 0.0
        for k in range(K):                       # true convolution: flipped kernel
            acc += kk[k] * tile[t + K - 1 - k]
        y[g] = acc


# Task 12 ---------------------------------------------------------------------------------
@cuda.jit
def matmul_tiled_shared(A, B, C):
    sA = cuda.shared.array((TILE, TILE), dtype=float32)
    sB = cuda.shared.array((TILE, TILE), dtype=float32)
    tx, ty = cuda.threadIdx.x, cuda.threadIdx.y
    row = cuda.blockIdx.y * TILE + ty
    col = cuda.blockIdx.x * TILE + tx
    M, Kd = A.shape
    N = B.shape[1]
    acc = float32(0.0)
    for ph in range((Kd + TILE - 1) // TILE):
        ac = ph * TILE + tx
        br = ph * TILE + ty
        sA[ty, tx] = A[row, ac] if (row < M and ac < Kd) else 0.0
        sB[ty, tx] = B[br, col] if (br < Kd and col < N) else 0.0
        cuda.syncthreads()
        for k in range(TILE):
            acc += sA[ty, k] * sB[k, tx]
        cuda.syncthreads()
    if row < M and col < N:
        C[row, col] = acc


# Task 13 ---------------------------------------------------------------------------------
@cuda.jit
def transpose_bank_conflict_free(A, B):
    tile = cuda.shared.array((32, 33), dtype=float32)    # +1 column padding
    M, N = A.shape
    x = cuda.blockIdx.x * 32 + cuda.threadIdx.x
    y = cuda.blockIdx.y * 32 + cuda.threadIdx.y
    if y < M and x < N:
        tile[cuda.threadIdx.y, cuda.threadIdx.x] = A[y, x]
    cuda.syncthreads()
    xo = cuda.blockIdx.y * 32 + cuda.threadIdx.x
    yo = cuda.blockIdx.x * 32 + cuda.threadIdx.y
    if yo < N and xo < M:
        B[yo, xo] = tile[cuda.threadIdx.x, cuda.threadIdx.y]


# Task 14 ---------------------------------------------------------------------------------
@cuda.jit
def reduction_sum_shared(in_arr, block_sums):
    sm = cuda.shared.array(TPB, dtype=float32)
    t = cuda.threadIdx.x
    g = cuda.grid(1)
    sm[t] = in_arr[g] if g < in_arr.shape[0] else 0.0
    cuda.syncthreads()
    s = TPB // 2
    while s > 0:                                  # sequential addressing, stride >>= 1
        if t < s:
            sm[t] += sm[t + s]
        cuda.syncthreads()
        s >>= 1
    if t == 0:
        block_sums[cuda.blockIdx.x] = sm[0]


# Task 15 ---------------------------------------------------------------------------------
@cuda.jit
def reduction_argmax_shared(in_arr, block_max_vals, block_max_indices):
    sv = cuda.shared.array(TPB, dtype=float32)
    si = cuda.shared.array(TPB, dtype=int64)
    t = cuda.threadIdx.x
    g = cuda.grid(1)
    if g < in_arr.shape[0]:
        sv[t] = in_arr[g]
        si[t] = g
    else:
        sv[t] = -3.4e38
        si[t] = 9223372036854775807
    cuda.syncthreads()
    s = TPB // 2
    while s > 0:
        if t < s:
            ov, oi = sv[t + s], si[t + s]
            if ov > sv[t] or (ov == sv[t] and oi < si[t]):     # earliest index on ties
                sv[t] = ov
                si[t] = oi
        cuda.syncthreads()
        s >>= 1
    if t == 0:
        block_max_vals[cuda.blockIdx.x] = sv[0]
        block_max_indices[cuda.blockIdx.x] = si[0]


# Task 16 ---------------------------------------------------------------------------------
@cuda.jit
def constant_memory_filter(signal, out):
    w = cuda.const.array_like(FIR_WEIGHTS)        # constant memory broadcast
    i = cuda.grid(1)
    n = signal.shape[0]
    if i < n:
        acc = 0.0
        K = w.shape[0]
        for k in range(K):                        # np.convolve(mode='same'): y[i] = sum_k w[k] x[i+(K-1)//2-k]
            j = i + (K - 1) // 2 - k
            if j >= 0 and j < n:
                acc += w[k] * signal[j]
        out[i] = acc


# Task 17 ---------------------------------------------------------------------------------
def benchmark_pinned_transfer(size_bytes):
    """Host->device bandwidth (GB/s), pageable vs pinned, plus integrity check."""
    n = size_bytes // 4
    pageable = np.random.rand(n).astype(np.float32)
    pinned = cuda.pinned_array(n, dtype=np.float32)
    pinned[:] = pageable

    def bw(host):
        d = cuda.to_device(host); cuda.synchronize()          # warm-up
        t0 = time.perf_counter()
        for _ in range(5):
            d = cuda.to_device(host)
        cuda.synchronize()
        return size_bytes * 5 / (time.perf_counter() - t0) / 1e9, d

    bw_pageable, _ = bw(pageable)
    bw_pinned, d_pin = bw(pinned)
    ok = np.array_equal(d_pin.copy_to_host(), pageable)
    return {"pageable_GBps": bw_pageable, "pinned_GBps": bw_pinned,
            "ratio": bw_pinned / bw_pageable, "integrity": ok}
