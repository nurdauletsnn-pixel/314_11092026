"""Module 3 - warp intrinsics, scans & atomics (Tasks 18-25)."""
from . import gpu_env  # noqa: F401
from . import sim_compat  # noqa: F401
import numpy as np
from numba import cuda, float32, int32

TPB = 256
FULL = 0xFFFFFFFF
SCAN_N = 1024


# Task 18 ---------------------------------------------------------------------------------
@cuda.jit
def warp_reduce_sum_shfl(in_arr, out_arr):
    warp_sums = cuda.shared.array(32, dtype=float32)
    t = cuda.threadIdx.x
    g = cuda.grid(1)
    v = in_arr[g] if g < in_arr.shape[0] else 0.0
    for d in (16, 8, 4, 2, 1):
        v += cuda.shfl_down_sync(FULL, v, d)      # lane 0 ends with the warp sum
    lane = t % 32
    wid = t // 32
    if lane == 0:
        warp_sums[wid] = v
    cuda.syncthreads()
    if wid == 0:                                  # first warp aggregates the warp sums
        v = warp_sums[lane] if lane < (cuda.blockDim.x + 31) // 32 else 0.0
        for d in (16, 8, 4, 2, 1):
            v += cuda.shfl_down_sync(FULL, v, d)
        if lane == 0:
            out_arr[cuda.blockIdx.x] = v


# Task 19 ---------------------------------------------------------------------------------
@cuda.jit
def warp_vote_analyzer(data, mask_out):
    g = cuda.grid(1)
    pred = g < data.shape[0] and data[g] > 0
    ballot = cuda.ballot_sync(FULL, pred)         # 32-bit activation mask of the warp
    all_true = cuda.all_sync(FULL, pred)
    any_true = cuda.any_sync(FULL, pred)
    if cuda.threadIdx.x % 32 == 0:
        w = g // 32
        # bits 0..31 = ballot; the all/any flags are implied (all: ballot==FULL, any: ballot!=0)
        mask_out[w] = ballot
        _ = all_true and any_true


# Task 20 ---------------------------------------------------------------------------------
@cuda.jit
def scan_hillis_steele(x, out):
    buf = cuda.shared.array((2, SCAN_N), dtype=float32)         # ping-pong buffers
    t = cuda.threadIdx.x
    n = x.shape[0]
    buf[0, t] = x[t] if t < n else 0.0
    cuda.syncthreads()
    src, dst = 0, 1
    stride = 1
    while stride < cuda.blockDim.x:
        if t >= stride:
            buf[dst, t] = buf[src, t] + buf[src, t - stride]
        else:
            buf[dst, t] = buf[src, t]
        cuda.syncthreads()
        src, dst = dst, src
        stride *= 2
    if t < n:
        out[t] = buf[src, t]


# Task 21 ---------------------------------------------------------------------------------
@cuda.jit
def scan_blelloch_work_efficient(x, out):
    """Exclusive Blelloch scan on a power-of-two block (n=blockDim*2 elements/block), then +x."""
    tmp = cuda.shared.array(SCAN_N, dtype=float32)
    t = cuda.threadIdx.x
    n = x.shape[0]
    N2 = 2 * cuda.blockDim.x
    tmp[2 * t] = x[2 * t] if 2 * t < n else 0.0
    tmp[2 * t + 1] = x[2 * t + 1] if 2 * t + 1 < n else 0.0
    offset = 1
    d = N2 >> 1
    while d > 0:                                   # up-sweep (reduce)
        cuda.syncthreads()
        if t < d:
            ai = offset * (2 * t + 1) - 1
            bi = offset * (2 * t + 2) - 1
            tmp[bi] += tmp[ai]
        offset *= 2
        d >>= 1
    if t == 0:
        tmp[N2 - 1] = 0.0                          # zero the root
    d = 1
    while d < N2:                                  # down-sweep
        offset >>= 1
        cuda.syncthreads()
        if t < d:
            ai = offset * (2 * t + 1) - 1
            bi = offset * (2 * t + 2) - 1
            tt = tmp[ai]
            tmp[ai] = tmp[bi]
            tmp[bi] += tt
        d *= 2
    cuda.syncthreads()
    if 2 * t < n:
        out[2 * t] = tmp[2 * t] + x[2 * t]          # exclusive -> inclusive
    if 2 * t + 1 < n:
        out[2 * t + 1] = tmp[2 * t + 1] + x[2 * t + 1]


# Task 22 ---------------------------------------------------------------------------------
@cuda.jit
def histogram_privatized(data, bins_out, num_bins):
    s_bins = cuda.shared.array(256, dtype=int32)
    t = cuda.threadIdx.x
    if t < 256:
        s_bins[t] = 0
    cuda.syncthreads()
    start = cuda.grid(1)
    stride = cuda.gridsize(1)
    for i in range(start, data.shape[0], stride):
        cuda.atomic.add(s_bins, data[i], 1)        # private (shared) atomics
    cuda.syncthreads()
    if t < num_bins:
        cuda.atomic.add(bins_out, t, s_bins[t])    # one global atomic per bin per block


# Task 23 ---------------------------------------------------------------------------------
@cuda.jit
def dynamic_work_queue(queue_in, queue_out, counter):
    i = cuda.grid(1)
    if i < queue_in.shape[0]:
        v = queue_in[i]
        if v % 3 == 0:                              # filter criterion
            slot = cuda.atomic.add(counter, 0, 1)   # claim a tail slot
            queue_out[slot] = v


# Task 24 ---------------------------------------------------------------------------------
@cuda.jit(device=True)
def atomic_cas_float_add(arr_bits, index, val):
    """arr_bits = float32 array viewed as int32. CAS loop emulates atomicAdd(float)."""
    old = arr_bits[index]
    while True:
        assumed = old                              # read current
        new_bits = cuda.float_as_int(cuda.int_as_float(assumed) + val)   # propose
        old = cuda.atomic.cas(arr_bits, index, assumed, new_bits)        # attempt CAS
        if old == assumed:                         # success, else retry
            break


@cuda.jit
def atomic_cas_float_add_kernel(arr_bits, index, val):
    """Every launched thread adds `val` to arr[index] (high-concurrency hammer)."""
    atomic_cas_float_add(arr_bits, index, val)


# Task 25 ---------------------------------------------------------------------------------
@cuda.jit
def sparse_dot_product_atomic(indices, values, dense_vec, result):
    start = cuda.grid(1)
    stride = cuda.gridsize(1)
    for k in range(start, indices.shape[0], stride):
        cuda.atomic.add(result, 0, values[k] * dense_vec[indices[k]])
