# =============================================================================
#  OpenMP Multithreading & Performance Engineering in Python
#  Instructor - Sufyan bin Uzayr
#  Student : Nurdaulet Serketay   |   Student ID : 230103358
#  Run     : python openmp_lab_230103358.py      (local multi-core machine)
# =============================================================================

# SECTION 0: LOCAL OPENMP ENVIRONMENT & DETERMINISTIC SEED HARNESS
import os
os.environ["NUMBA_THREADING_LAYER"] = "omp"  # Force native OpenMP runtime (libgomp / iomp)
# Allow a pool of at least 8 OpenMP workers so the 1/2/4/8 thread sweep always works
# (on a 4-core machine 8 threads simply oversubscribe the cores).
os.environ.setdefault("NUMBA_NUM_THREADS", str(max(8, os.cpu_count() or 1)))

import time, hashlib, json, math
import numpy as np
import numba as nb
from numba import njit, prange, set_num_threads, get_num_threads, get_thread_id

STUDENT_NAME = "Nurdaulet Serketay"  # <-- Enter your full name
STUDENT_ID = 230103358               # <-- Enter your numeric Student ID

assert isinstance(STUDENT_ID, int) and STUDENT_ID > 0, "Set a valid numeric STUDENT_ID!"
assert (os.cpu_count() or 1) >= 4, "Local multi-core CPU (>=4 logical cores) required; no Colab!"


# Trigger OpenMP layer initialization and verify backend
@njit(parallel=True)
def _omp_probe():
    acc = 0
    for i in prange(64):
        acc += get_thread_id() + 1
    return acc


_ = _omp_probe()
assert nb.threading_layer() == "omp", f"Expected 'omp' layer, got {nb.threading_layer()}"

rng = np.random.default_rng(STUDENT_ID)

# Student-specific OpenMP parameters
N_T1 = 4_000_000 + (STUDENT_ID % 991) * 1024
BINS_T1 = 48 + (STUDENT_ID % 17)
ITERS_T2 = 35_000_000 + (STUDENT_ID % 503) * 10_000
PAD_STRIDE = 8 + (STUDENT_ID % 5) * 8  # >= 8 int64 slots (>= 64 bytes cache-line isolation)
ROWS_T3 = 12_000 + (STUDENT_ID % 257) * 16
SKEW_MOD = 37 + (STUDENT_ID % 19)
GRID_H = 384 + (STUDENT_ID % 4) * 32
GRID_W = 512 + (STUDENT_ID % 5) * 32
OMEGA_SOR = np.float64(1.72 + (STUDENT_ID % 11) * 0.015)

data_t1 = rng.integers(0, BINS_T1, size=N_T1, dtype=np.int32)
weights_t1 = rng.uniform(0.25, 2.50, size=N_T1).astype(np.float64)

print(f"Backend: {nb.threading_layer()} | Logical Cores: {os.cpu_count()} | Student: {STUDENT_ID}")

THREAD_SWEEP = (1, 2, 4, 8)


def timed(fn, *args, repeats=3):
    """Best-of-N wall-clock time (seconds) and the last result."""
    best, res = float("inf"), None
    for _ in range(repeats):
        t0 = time.perf_counter()
        res = fn(*args)
        best = min(best, time.perf_counter() - t0)
    return best, res


def banner(title):
    print("\n" + "=" * 78 + f"\n{title}\n" + "=" * 78)


print(f"Parameters: N_T1={N_T1:,} BINS_T1={BINS_T1} ITERS_T2={ITERS_T2:,} PAD_STRIDE={PAD_STRIDE} "
      f"ROWS_T3={ROWS_T3:,} SKEW_MOD={SKEW_MOD} GRID={GRID_H}x{GRID_W} OMEGA={float(OMEGA_SOR):.3f}")


# =============================================================================
# TASK 1: RACE-CONDITION FORENSICS & THREAD-PRIVATE HISTOGRAM REDUCTION
# =============================================================================
banner("TASK 1: Race-condition forensics & thread-private histogram")


# TASK 1 STARTER: UNSAFE CONCURRENT ACCUMULATION
@njit(parallel=True)
def buggy_hist_omp(indices, weights, num_bins):
    hist = np.zeros(num_bins, dtype=np.int64)
    w_sums = np.zeros(num_bins, dtype=np.float64)
    for i in prange(indices.shape[0]):
        b = indices[i]
        hist[b] += 1             # Data race across OpenMP threads
        w_sums[b] += weights[i]  # Non-associative floating-point race
    return hist, w_sums


# Weights are float64 in [0.25, 2.5): their mantissa ULP is >= 2**-54, so
# w * 2**54 is an EXACT integer.  Accumulating these exact integers (split into
# a 32-bit low limb and a high limb, both far from int64 overflow) makes every
# partial sum exact, so the final value does not depend on how prange split the
# iterations between threads -> bit-identical results for 1, 2, 4, 8 threads.
FIX_SHIFT = 54
FIX_SCALE = float(2 ** FIX_SHIFT)
LO_MASK = np.int64(0xFFFFFFFF)


@njit(parallel=True)
def safe_hist_omp(indices, weights, num_bins):
    max_threads = get_num_threads()
    # Thread-private buffers: every worker writes ONLY its own row (tid)
    priv_hist = np.zeros((max_threads, num_bins), dtype=np.int64)
    priv_hi = np.zeros((max_threads, num_bins), dtype=np.int64)
    priv_lo = np.zeros((max_threads, num_bins), dtype=np.int64)
    worker_hits = np.zeros(max_threads * 8, dtype=np.int64)  # padded call counter (8 x int64 = 64 B)
    scale = 2.0 ** 54
    for i in prange(indices.shape[0]):
        tid = get_thread_id()
        b = indices[i]
        q = np.int64(weights[i] * scale)  # exact fixed-point image of the weight
        priv_hist[tid, b] += 1
        priv_hi[tid, b] += q >> 32
        priv_lo[tid, b] += q & np.int64(0xFFFFFFFF)
        worker_hits[tid * 8] += 1
    # Deterministic row-wise reduction 0 .. max_threads-1 (after the parallel region)
    hist = np.zeros(num_bins, dtype=np.int64)
    hi = np.zeros(num_bins, dtype=np.int64)
    lo = np.zeros(num_bins, dtype=np.int64)
    for t in range(max_threads):
        for b in range(num_bins):
            hist[b] += priv_hist[t, b]
            hi[b] += priv_hi[t, b]
            lo[b] += priv_lo[t, b]
    w_sums = np.empty(num_bins, dtype=np.float64)
    for b in range(num_bins):
        # integer -> float conversions are exact here; one final rounding only
        w_sums[b] = (np.float64(hi[b]) * 4294967296.0 + np.float64(lo[b])) / scale
    hits = np.empty(max_threads, dtype=np.int64)
    for t in range(max_threads):
        hits[t] = worker_hits[t * 8]
    return hist, w_sums, hits


# --- Part 1: empirical race demonstration -----------------------------------
set_num_threads(1)
ref_hist, ref_wsums = buggy_hist_omp(data_t1, weights_t1, BINS_T1)  # 1 thread = race-free reference
assert int(ref_hist.sum()) == N_T1
exact_ref_hist = np.bincount(data_t1, minlength=BINS_T1).astype(np.int64)
assert np.array_equal(ref_hist, exact_ref_hist)

set_num_threads(8)
buggy_hist_omp(data_t1, weights_t1, BINS_T1)  # warm-up
race_log = []
for run in range(10):
    h, w = buggy_hist_omp(data_t1, weights_t1, BINS_T1)
    lost = int(N_T1 - np.sum(h))
    max_cnt_diff = int(np.max(np.abs(h - ref_hist)))
    max_w_diff = float(np.max(np.abs(w - ref_wsums)))
    race_log.append({"run": run + 1, "lost_counts": lost,
                     "max_count_discrepancy": max_cnt_diff,
                     "max_weight_discrepancy": max_w_diff})
    print(f"  buggy run {run + 1:2d} @8T: lost={lost:>9,} | max |hist-ref|={max_cnt_diff:>8,} "
          f"| max |wsum-ref|={max_w_diff:.6e}")
total_lost = sum(r["lost_counts"] for r in race_log)
print(f"  Total lost updates over 10 runs: {total_lost:,}")

# --- Part 2: deterministic thread-private kernel -----------------------------
t1_results = {}
for nt in THREAD_SWEEP:
    set_num_threads(nt)
    safe_hist_omp(data_t1, weights_t1, BINS_T1)  # warm-up / compile
    dt, (h, w, hits) = timed(safe_hist_omp, data_t1, weights_t1, BINS_T1)
    t1_results[nt] = (h, w, hits, dt)
    active = int(np.count_nonzero(hits))
    print(f"  safe_hist_omp @{nt}T: {dt * 1e3:8.2f} ms | active workers={active}/{nt} | "
          f"worker_hits={hits.tolist()}")
    assert int(h.sum()) == N_T1, "safe kernel lost updates!"
    assert np.array_equal(h, exact_ref_hist)
    assert int(hits.sum()) == N_T1
    if nt > 1:
        assert active > 1, "Multi-thread participation not proven!"

base_h, base_w = t1_results[1][0], t1_results[1][1]
for nt in THREAD_SWEEP:
    assert np.array_equal(t1_results[nt][0], base_h)
    assert t1_results[nt][1].tobytes() == base_w.tobytes(), f"w_sums not bit-identical at {nt} threads"
print("  [OK] safe_hist_omp is bit-identical across 1, 2, 4, 8 threads")
print(f"  max |safe w_sums - sequential float reference| = {float(np.max(np.abs(base_w - ref_wsums))):.3e}")

hist_t1, wsums_t1 = t1_results[8][0], t1_results[8][1]

DIAGNOSIS_T1 = (
    "The buggy kernel performs an unsynchronised read-modify-write on hist[b] and w_sums[b]: two OpenMP "
    "threads can load the same old value, both add to it, and the second store overwrites the first, so "
    "increments are silently lost and the total drifts below N_T1 from run to run. "
    "Even if every integer increment were made atomic, floating-point addition is not associative: "
    "(a+b)+c and a+(b+c) round differently because each partial sum is rounded to 53 mantissa bits. "
    "The OpenMP scheduler and the thread count decide which weights land in which partial sum and in "
    "what order they are combined, so the low bits of w_sums change between runs and between 1, 2, 4 "
    "and 8 threads. "
    "My safe kernel removes the race with thread-private rows indexed by get_thread_id(), and removes "
    "order dependence by accumulating each weight as an exact 2^54-scaled integer and merging rows in a "
    "fixed 0..max_threads-1 order, which makes the result bit-identical for every thread count."
)


# =============================================================================
# TASK 2: ELIMINATING CACHE-LINE FALSE SHARING
# =============================================================================
banner("TASK 2: Cache-line false sharing (MESI) vs padded thread state")


# LLVM is smart: in the starter kernel it notices that state[tid] is a loop-invariant
# address and keeps the value in a register, writing memory only once after the loop.
# That would hide the hardware effect we want to measure. These two tiny intrinsics
# perform the same `arr[...] ^= val` with relaxed (monotonic) atomic load/store
# instructions: on x86/ARM they compile to ordinary MOV/LDR/STR (no lock prefix,
# no extra semantics), but the compiler is not allowed to remove or hoist them, so
# the memory store really happens on EVERY iteration, exactly as the lab requires.
from numba import types
from numba.core import cgutils
from numba.extending import intrinsic


@intrinsic
def _mem_xor_1d(typingctx, arr, i, val):
    def codegen(context, builder, sig, args):
        aryty = sig.args[0]
        ary = context.make_array(aryty)(context, builder, args[0])
        ptr = cgutils.get_item_pointer(context, builder, aryty, ary, [args[1]])
        v = context.cast(builder, args[2], sig.args[2], aryty.dtype)
        old = builder.load_atomic(ptr, "monotonic", 8)
        builder.store_atomic(builder.xor(old, v), ptr, "monotonic", 8)
        return context.get_dummy_value()
    return types.void(arr, i, val), codegen


@intrinsic
def _mem_xor_2d(typingctx, arr, i, j, val):
    def codegen(context, builder, sig, args):
        aryty = sig.args[0]
        ary = context.make_array(aryty)(context, builder, args[0])
        ptr = cgutils.get_item_pointer(context, builder, aryty, ary, [args[1], args[2]])
        v = context.cast(builder, args[3], sig.args[3], aryty.dtype)
        old = builder.load_atomic(ptr, "monotonic", 8)
        builder.store_atomic(builder.xor(old, v), ptr, "monotonic", 8)
        return context.get_dummy_value()
    return types.void(arr, i, j, val), codegen


# TASK 2 BASELINE: CONTIGUOUS CACHE-LINE CONTENTION
@njit(parallel=True)
def unpadded_state_omp(iters, seed_val):
    n_threads = get_num_threads()
    state = np.zeros(n_threads, dtype=np.int64)
    for t in prange(n_threads):
        tid = get_thread_id()
        x = np.int64(seed_val + tid * 1315423911)
        for step in range(iters):
            x = (x * np.int64(6364136223846793005) + np.int64(1442695040888963407)) & np.int64(0x7FFFFFFFFFFFFFFF)
            # state[tid] ^= (x >> 17)  -- same operation, store forced to memory each iteration:
            _mem_xor_1d(state, tid, x >> 17)  # Writes directly to shared cache line on every iteration!
    return state


@njit(parallel=True)
def padded_state_omp(iters, seed_val):
    n_threads = get_num_threads()
    # Each worker owns a full PAD_STRIDE-slot row (>= 64 bytes) -> its slot [tid, 0]
    # lives on a different cache line from every other worker's slot.
    padded_state = np.zeros((n_threads, PAD_STRIDE), dtype=np.int64)
    for t in prange(n_threads):
        tid = get_thread_id()
        x = np.int64(seed_val + tid * 1315423911)
        for step in range(iters):
            x = (x * np.int64(6364136223846793005) + np.int64(1442695040888963407)) & np.int64(0x7FFFFFFFFFFFFFFF)
            # padded_state[tid, 0] ^= (x >> 17) -- store kept INSIDE the loop (not hoisted)
            _mem_xor_2d(padded_state, tid, 0, x >> 17)
    return padded_state


assert PAD_STRIDE * 8 >= 64, "padding must give >= 64 bytes between workers"
t2_times = {}
for nt in THREAD_SWEEP:
    set_num_threads(nt)
    unpadded_state_omp(1000, STUDENT_ID)  # warm-up
    padded_state_omp(1000, STUDENT_ID)    # warm-up
    t_un, s_un = timed(unpadded_state_omp, ITERS_T2, STUDENT_ID, repeats=2)
    t_pd, s_pd = timed(padded_state_omp, ITERS_T2, STUDENT_ID, repeats=2)
    assert np.array_equal(s_un, s_pd[:, 0]), f"padded != unpadded at {nt} threads"
    t2_times[nt] = (t_un, t_pd)
    if nt == 8:
        state_t2 = s_pd[:, 0].copy()
    print(f"  @{nt}T  unpadded={t_un:7.3f} s | padded={t_pd:7.3f} s | "
          f"padded speedup={t_un / t_pd:5.2f}x | exact equality OK")

SPEEDUP_T2_8T = t2_times[8][0] / t2_times[8][1]
print(f"  Speedup (unpadded / padded) at 8 threads: {SPEEDUP_T2_8T:.2f}x")

DIAGNOSIS_T2 = (
    "In unpadded_state_omp all workers write neighbouring 8-byte slots of one int64 array, so up to eight "
    "slots share a single 64-byte cache line even though no data is logically shared. "
    "Under the MESI protocol a core must hold a line in the Modified/Exclusive state before it can write it, "
    "so each store by one thread sends an invalidation that moves every other core's copy to Invalid; the "
    "next store by another thread then has to fetch the line back through L2/L3 or the interconnect. "
    "The line ping-pongs between cores on every iteration, which is why adding threads stalls or even slows "
    "down the run instead of scaling. "
    f"padded_state_omp gives each worker its own row of PAD_STRIDE={PAD_STRIDE} int64 values "
    f"({PAD_STRIDE * 8} bytes), so slot [tid, 0] sits on a private cache line that stays Modified in that "
    "core's L1 and the coherence traffic disappears while the computed values stay exactly equal. "
    f"Measured on this machine at 8 threads: unpadded {t2_times[8][0]:.3f} s vs padded {t2_times[8][1]:.3f} s "
    f"(unpadded/padded ratio {SPEEDUP_T2_8T:.2f}x); the gap grows with the number of physical cores that "
    "really run concurrently, because each extra core adds another participant to the cache-line ping-pong."
)


# =============================================================================
# TASK 3: IRREGULAR WORKLOAD SKEW & CHUNKED LOAD BALANCING
# =============================================================================
banner("TASK 3: Workload skew - static prange vs balanced chunk scheduler")

work_units_t3 = np.array([40 + ((r * 7919 + STUDENT_ID) % SKEW_MOD) ** 2 for r in range(ROWS_T3)],
                         dtype=np.int64)
CHUNK_T3 = 16


@njit(inline="always")
def _row_score(r, units):
    s = 0.0
    x = r * 1.0e-3
    for k in range(units):
        s += math.sin(x) * math.cos(x) + math.sqrt(abs(x) + 1.0)
        x += 1.0e-4
    return s


@njit(parallel=True)
def static_skew_omp(work_units):
    n = work_units.shape[0]
    n_threads = get_num_threads()
    out = np.zeros(n, dtype=np.float64)
    ops = np.zeros(n_threads * PAD_STRIDE, dtype=np.int64)  # padded per-thread op counter
    for r in prange(n):  # Numba default: contiguous static blocks per thread
        tid = get_thread_id()
        out[r] = _row_score(r, work_units[r])
        ops[tid * PAD_STRIDE] += work_units[r]
    res = np.empty(n_threads, dtype=np.int64)
    for t in range(n_threads):
        res[t] = ops[t * PAD_STRIDE]
    return out, res


@njit
def build_balanced_schedule(work_units, chunk, n_workers):
    """Deterministic chunk scheduler.

    1) Cut the rows into chunks of `chunk` consecutive rows.
    2) Sort chunks by cost (largest first)  -> stride/cost permutation.
    3) Hand every chunk to the worker with the smallest accumulated cost
       (greedy LPT = what a dynamic 'steal the next chunk' queue converges to,
       but computed deterministically so the result does not depend on OS noise).
    Returns a CSR-style list of chunk ids per worker.
    """
    n = work_units.shape[0]
    n_chunks = (n + chunk - 1) // chunk
    cost = np.zeros(n_chunks, dtype=np.int64)
    for c in range(n_chunks):
        for r in range(c * chunk, min(n, (c + 1) * chunk)):
            cost[c] += work_units[r]
    order = np.argsort(-cost, kind="mergesort")
    load = np.zeros(n_workers, dtype=np.int64)
    owner = np.empty(n_chunks, dtype=np.int64)
    for k in range(n_chunks):
        c = order[k]
        w = 0
        for j in range(1, n_workers):
            if load[j] < load[w]:
                w = j
        owner[c] = w
        load[w] += cost[c]
    counts = np.zeros(n_workers + 1, dtype=np.int64)
    for c in range(n_chunks):
        counts[owner[c] + 1] += 1
    for w in range(n_workers):
        counts[w + 1] += counts[w]
    fill = counts[:-1].copy()
    chunk_list = np.empty(n_chunks, dtype=np.int64)
    for c in range(n_chunks):
        chunk_list[fill[owner[c]]] = c
        fill[owner[c]] += 1
    return counts, chunk_list


@njit(parallel=True)
def balanced_skew_omp(work_units, chunk):
    n = work_units.shape[0]
    n_threads = get_num_threads()
    offsets, chunk_list = build_balanced_schedule(work_units, chunk, n_threads)
    out = np.zeros(n, dtype=np.float64)
    ops = np.zeros(n_threads * PAD_STRIDE, dtype=np.int64)
    # One OpenMP worker per prange slot; each worker drains its own queue of 16-row chunks.
    for w in prange(n_threads):
        tid = get_thread_id()
        for k in range(offsets[w], offsets[w + 1]):
            c = chunk_list[k]
            for r in range(c * chunk, min(n, (c + 1) * chunk)):
                out[r] = _row_score(r, work_units[r])
                ops[tid * PAD_STRIDE] += work_units[r]
    res = np.empty(n_threads, dtype=np.int64)
    for t in range(n_threads):
        res[t] = ops[t * PAD_STRIDE]
    return out, res


def imbalance(ops):
    act = ops[ops > 0]
    return float(act.max() / act.min()) if act.size else float("nan")


t3 = {}
for nt in THREAD_SWEEP:
    set_num_threads(nt)
    static_skew_omp(work_units_t3[:64])
    balanced_skew_omp(work_units_t3[:64], CHUNK_T3)
    ts, (out_s, ops_s) = timed(static_skew_omp, work_units_t3, repeats=2)
    tb, (out_b, ops_b) = timed(balanced_skew_omp, work_units_t3, CHUNK_T3, repeats=2)
    diff = float(np.max(np.abs(out_s - out_b)))
    assert diff < 1e-11, f"static vs balanced mismatch {diff}"
    assert int(ops_s.sum()) == int(work_units_t3.sum()) == int(ops_b.sum())
    t3[nt] = (ts, tb, imbalance(ops_s), imbalance(ops_b))
    print(f"  @{nt}T static={ts:7.3f} s (LIR {t3[nt][2]:.3f}x) | balanced={tb:7.3f} s "
          f"(LIR {t3[nt][3]:.3f}x) | max|diff|={diff:.1e}")
    if nt == 8:
        out_t3 = out_b.copy()
        ops_static_8, ops_bal_8 = ops_s, ops_b

LIR_STATIC_8T, LIR_BAL_8T = t3[8][2], t3[8][3]
print(f"  8T ops per thread static  : {ops_static_8.tolist()}")
print(f"  8T ops per thread balanced: {ops_bal_8.tolist()}")
assert LIR_BAL_8T < 1.15, f"Load Imbalance Ratio {LIR_BAL_8T:.3f} >= 1.15"
print(f"  [OK] Load Imbalance Ratio @8T: static {LIR_STATIC_8T:.3f}x -> balanced {LIR_BAL_8T:.3f}x (< 1.15)")

DIAGNOSIS_T3 = (
    "Numba's prange splits the rows into one contiguous static block per OpenMP thread, so the split is "
    "equal in row count but not in work: work_units grows with the square of the skew factor, and a thread "
    "whose block holds more expensive rows becomes a straggler while the others wait idle at the implicit "
    "barrier at the end of the parallel region. "
    f"For my ID the skew pattern (r*7919 + ID) % {SKEW_MOD} is well spread, so the static split measured a "
    f"Load Imbalance Ratio of {LIR_STATIC_8T:.3f}x at 8 threads, but nothing in static scheduling guarantees "
    "this for other cost patterns. "
    f"My balanced_skew_omp cuts the rows into chunks of {CHUNK_T3} rows, sorts the chunks by cost (largest "
    "first) and gives each chunk to the worker with the smallest accumulated load - the same assignment a "
    "dynamic chunk-stealing queue converges to, but deterministic and without atomics (Numba has no CPU "
    "atomic API). Each OpenMP worker then drains its own chunk queue inside a prange(n_threads) region and "
    "counts its operations in a padded per-thread array; the measured ratio is "
    f"{LIR_BAL_8T:.3f}x (< 1.15x) and every row score is identical to the static version."
)


# =============================================================================
# TASK 4: PARALLEL RED-BLACK SOR WAVEFRONT PDE SOLVER
# =============================================================================
banner("TASK 4: Red-Black SOR Laplace solver")

SOR_SWEEPS = 600


def make_grid():
    U = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    U[0, :] = 100.0
    U[-1, :] = -50.0
    U[:, 0] = 25.0 * np.sin(np.linspace(0, np.pi, GRID_H))
    U[:, -1] = 75.0 * np.cos(np.linspace(0, np.pi / 2, GRID_H))
    return U


@njit(parallel=True)
def sor_red_black_step(U, omega, color, max_buf):
    """One colour sweep. color=0 -> red cells (r+c)%2==0, color=1 -> black cells.

    All neighbours of a cell have the other colour, so they are read-only during
    this sweep and rows can be updated in parallel without races.
    Per-thread maxima go into a padded buffer (one cache line per worker)."""
    H, W = U.shape
    n_threads = get_num_threads()
    for t in range(n_threads):
        max_buf[t * PAD_STRIDE] = 0.0
    for r in prange(1, H - 1):
        tid = get_thread_id()
        local_max = max_buf[tid * PAD_STRIDE]
        c0 = 1 + ((r + 1 + color) % 2)
        for c in range(c0, W - 1, 2):
            old = U[r, c]
            new = (1.0 - omega) * old + 0.25 * omega * (U[r - 1, c] + U[r + 1, c] + U[r, c - 1] + U[r, c + 1])
            U[r, c] = new
            d = abs(new - old)
            if d > local_max:
                local_max = d
        max_buf[tid * PAD_STRIDE] = local_max
    m = 0.0
    for t in range(n_threads):
        if max_buf[t * PAD_STRIDE] > m:
            m = max_buf[t * PAD_STRIDE]
    return m


def solve_pde_omp(sweeps=SOR_SWEEPS):
    U = make_grid()
    max_buf = np.zeros(max(8, get_num_threads()) * PAD_STRIDE, dtype=np.float64)
    history = np.empty(sweeps, dtype=np.float64)
    for it in range(sweeps):
        d_red = sor_red_black_step(U, OMEGA_SOR, 0, max_buf)    # Red sweep (barrier at region end)
        d_black = sor_red_black_step(U, OMEGA_SOR, 1, max_buf)  # Black sweep uses new Red values
        history[it] = max(d_red, d_black)
    return U, history


t4 = {}
for nt in THREAD_SWEEP:
    set_num_threads(nt)
    solve_pde_omp(2)  # warm-up / compile
    dt, (U, hist_delta) = timed(solve_pde_omp, repeats=2)
    t4[nt] = (dt, U, hist_delta)

U1 = t4[1][1]
for nt in THREAD_SWEEP:
    dt, U, hd = t4[nt]
    max_abs_diff = float(np.max(np.abs(U - U1)))
    assert max_abs_diff < 1e-9, f"SOR mismatch at {nt} threads: {max_abs_diff}"
    print(f"  @{nt}T  {dt:7.3f} s | speedup={t4[1][0] / dt:5.2f}x | final max_delta={hd[-1]:.3e} | "
          f"max_abs_diff vs 1T={max_abs_diff:.1e}")
print(f"  Residual history: sweep1={t4[1][2][0]:.3e}, sweep100={t4[1][2][99]:.3e}, "
      f"sweep600={t4[1][2][-1]:.3e}")
grid_t4 = t4[8][1]

DIAGNOSIS_T4 = (
    "Plain Gauss-Seidel reads U[r-1,c] and U[r,c-1] that were just written in the same sweep, a loop-carried "
    "dependency that makes a parallel row loop non-deterministic. Red-Black ordering colours the grid like a "
    "checkerboard; every 5-point neighbour of a red cell is black and vice versa, so each half-sweep only "
    "reads the other colour and all rows can be updated by prange in parallel. The end of each prange region "
    "is an OpenMP barrier, so the black sweep always sees the finished red values, which is why every thread "
    "count gives the same grid. The max_delta residual is reduced through a padded per-thread array, so there "
    "is no race and no false sharing on the residual."
)


# =============================================================================
# SUMMARY TABLE
# =============================================================================
banner("SUMMARY: wall-clock timings across 1, 2, 4, 8 OpenMP threads")
print(f"{'Threads':>8} | {'T1 safe hist':>12} | {'T2 unpadded':>11} | {'T2 padded':>9} | "
      f"{'T3 static':>9} | {'T3 balanced':>11} | {'T4 SOR':>8}")
for nt in THREAD_SWEEP:
    print(f"{nt:>8} | {t1_results[nt][3] * 1e3:>9.2f} ms | {t2_times[nt][0]:>9.3f} s | "
          f"{t2_times[nt][1]:>7.3f} s | {t3[nt][0]:>7.3f} s | {t3[nt][1]:>9.3f} s | {t4[nt][0]:>6.3f} s")


# FINAL SECTION: DETERMINISTIC VERIFICATION & TELEMETRY BUNDLE
set_num_threads(8 if (os.cpu_count() or 1) >= 8 else os.cpu_count())

for idx, diag in enumerate([DIAGNOSIS_T1, DIAGNOSIS_T2, DIAGNOSIS_T3], start=1):
    assert isinstance(diag, str) and len(diag.strip()) >= 80, f"Complete DIAGNOSIS_T{idx}!"

checksum_blob = (
    f"{STUDENT_ID}|"
    f"{int(np.sum(hist_t1))}|{float(np.sum(wsums_t1)):.4f}|"
    f"{int(np.bitwise_xor.reduce(state_t2))}|"
    f"{float(np.sum(out_t3)):.6f}|"
    f"{float(np.sum(grid_t4)):.6f}"
)
lab_digest = hashlib.sha256(checksum_blob.encode()).hexdigest()[:20].upper()

bundle = {
    "instructor": "Instructor - Sufyan bin Uzayr",
    "student_name": STUDENT_NAME,
    "student_id": STUDENT_ID,
    "omp_layer": nb.threading_layer(),
    "cpu_cores": os.cpu_count(),
    "verification_digest": lab_digest,
}
print("=== OPENMP PYTHON LAB VERIFICATION BUNDLE ===")
print(json.dumps(bundle, indent=2))
