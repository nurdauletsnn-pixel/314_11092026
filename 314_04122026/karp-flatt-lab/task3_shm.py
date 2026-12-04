"""Task 3 - same stencil, zero-copy SharedMemory double buffer (A->B), multiprocessing.Barrier(p) per step."""
import multiprocessing as mp, os, sys, time
from multiprocessing import shared_memory
from kfl_common import *


def shm_worker(w, p, rows, nameA, nameB, barrier, gate, q):
    A, B = shared_memory.SharedMemory(name=nameA), shared_memory.SharedMemory(name=nameB)
    bufs = [A.buf, B.buf]
    r0, r1 = row_bounds(rows, p, w)
    gate.wait()
    t0, wait = time.perf_counter_ns(), 0
    for s in range(STEPS):
        src, dst = bufs[s % 2], bufs[(s + 1) % 2]
        up = bytes(src[(r0 - 1) * COLS:r0 * COLS]) if r0 > 0 else None
        dn = bytes(src[r1 * COLS:(r1 + 1) * COLS]) if r1 < rows else None
        dst[r0 * COLS:r1 * COLS] = step_block(bytes(src[r0 * COLS:r1 * COLS]), up, dn)
        b0 = time.perf_counter_ns()
        barrier.wait()
        wait += time.perf_counter_ns() - b0
    total = time.perf_counter_ns() - t0
    ru = ru_self()
    for b in bufs:
        b.release()
    A.close()
    B.close()
    q.put({"pid": os.getpid(), "total_ns": total, "barrier_wait_ns": wait, "ru": ru})


def run(p, rows):
    ctx = mp.get_context("spawn")
    n = rows * COLS
    A, B = shared_memory.SharedMemory(create=True, size=n), shared_memory.SharedMemory(create=True, size=n)
    A.buf[:n] = init_grid(rows)
    barrier, gate, q = ctx.Barrier(p), ctx.Barrier(p + 1), ctx.Queue()
    procs = [ctx.Process(target=shm_worker, args=(w, p, rows, A.name, B.name, barrier, gate, q)) for w in range(p)]
    for pr in procs:
        pr.start()
    gate.wait()
    res = [q.get() for _ in range(p)]
    for pr in procs:
        pr.join()
    final = bytes((A if STEPS % 2 == 0 else B).buf[:n])
    A.close(); B.close(); A.unlink(); B.unlink()
    return final, res


def main():
    prepare_log("task3", "--force" in sys.argv)
    rows, cal = calibrate(lambda n: step_block(init_grid(n), None, None), target(300.0) / STEPS, 16)
    rows = max(64, rows)
    cal["rows"] = rows
    save_calibration("task3", cal)
    print(f"calibration: grid {rows} x {COLS} bytes, {STEPS} steps (target T1 = {target(300):.0f}s)", flush=True)
    ref, workload = Ref(), f"rows={rows},cols={COLS},steps={STEPS}"
    for p in (1, 2, 4, 8):
        for trial in (1, 2, 3):
            if p == 1:
                with Probe() as pr:
                    grid = init_grid(rows)
                    for _ in range(STEPS):
                        grid = step_block(grid, None, None)
                rec = make_record("task3", "serial", p, trial, workload, pr, sha256_hex(grid), [os.getpid()], ref,
                                  extra={"rows": rows, "steps": STEPS})
            else:
                with Probe() as pr:
                    grid, res = run(p, rows)
                waits = [r["barrier_wait_ns"] / 1e9 for r in res]
                rec = make_record("task3", "shm-barrier", p, trial, workload, pr, sha256_hex(grid), [r["pid"] for r in res], ref,
                                  extra={"rows": rows, "steps": STEPS, "barrier_wait_s_mean": sum(waits) / p, "barrier_wait_s_max": max(waits),
                                         "worker_total_s": [r["total_ns"] / 1e9 for r in res]},
                                  ru_workers=[r["ru"] for r in res])
            append_jsonl("task3", rec)
            print(line(rec), flush=True)
    print("task3 done -> logs/task3.jsonl")


if __name__ == "__main__":
    main()
