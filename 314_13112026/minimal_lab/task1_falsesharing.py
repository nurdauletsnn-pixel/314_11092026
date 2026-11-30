"""Phase 1 - false-sharing stride sweep & Karp-Flatt diagnostics (pure Python, shared memory)."""
import ctypes, multiprocessing as mp
from multiprocessing import shared_memory
from harness import run_benchmark, emit_verify_tag
from labio import *

M = 16_000_000 if not QUICK else 800_000


def fs_worker(shm_name: str, slot_idx: int, iters: int) -> None:
    shm = shared_memory.SharedMemory(name=shm_name)
    arr = (ctypes.c_uint64 * 512).from_buffer(shm.buf)
    acc = arr[slot_idx]
    for i in range(iters):
        acc = (acc * 6364136223846793005 + (i | 1)) & 0xFFFFFFFFFFFFFFFF
        arr[slot_idx] = acc                 # forces a store to the shared cache line
    del arr
    shm.close()


def run_once(p, stride):
    shm = shared_memory.SharedMemory(create=True, size=4096)
    try:
        procs = [mp.Process(target=fs_worker, args=(shm.name, t * stride, M // p)) for t in range(p)]
        for pr in procs: pr.start()
        for pr in procs: pr.join()
    finally:
        shm.close(); shm.unlink()


def bench(p, stride):
    return run_benchmark(lambda: run_once(p, stride), warmup=WARMUP, runs=RUNS)


if __name__ == "__main__":
    start_log("phase1")
    hw = hardware(); pphys, plog = hw["p_phys"], hw["p_log"]
    print(f"P_phys={pphys} P_log={plog} cache line={hw['line']} B | M = {M:,} updates | {WARMUP} warm-up + {RUNS} timed runs")
    strides = [1, 2, 4, 8, 16, 32]
    print(f"\nTable 1A - stride sensitivity at p = P_phys = {pphys}")
    print(f"{'stride':>6} {'bytes':>6} {'median ms':>11} {'IQR ms':>9} {'Mops/s':>9}")
    t1a = {}
    for s in strides:
        st = bench(pphys, s)
        t1a[s] = st
        print(f"{s:>6} {s * 8:>6} {st.median_ms:>11.1f} {st.iqr_ms:>9.1f} {M / st.median_ms / 1e3:>9.2f}")
    drop = None
    for a, b in zip(strides, strides[1:]):
        if t1a[b].median_ms < 0.7 * t1a[a].median_ms:
            drop = b; break
    print(f"Execution time drops precipitously at stride {drop} = {drop * 8 if drop else 'n/a'} bytes "
          f"(coherence granule on this CPU)")
    plist = pcounts(plog)
    table1b = {}
    for s in (1, 16):
        print(f"\nTable 1B - Karp-Flatt series, stride = {s} ({s * 8} B)")
        print(f"{'p':>4} {'T ms':>10} {'S':>7} {'E':>7} {'e(p)':>8}")
        rows, t1 = [], None
        for p in plist:
            if p * s > 512:
                continue
            tp = bench(p, s).median_ms
            t1 = t1 or tp
            sp = t1 / tp
            e = (1 / sp - 1 / p) / (1 - 1 / p) if p >= 2 else float("nan")
            rows.append({"p": p, "T": tp, "S": sp, "E": sp / p, "e": e})
            print(f"{p:>4} {tp:>10.1f} {sp:>7.2f} {sp / p:>7.2f} {e:>8.3f}")
        table1b[s] = rows
    tag = emit_verify_tag("PHASE1", STUDENT_ID, t1a[1].median_ms, t1a[16].median_ms)
    print("\n" + tag)
    save("phase1", {"M": M, "strides": {str(s): vars(v) for s, v in t1a.items()}, "drop_stride": drop,
                    "table1b": {str(k): v for k, v in table1b.items()}, "tag": tag, "hw": hw})
