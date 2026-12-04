"""Task 2 - 500-step 2D stencil on a flat bytearray; row blocks exchanged through Pool.map (pickle + pipes) every step."""
import multiprocessing as mp, os, sys, time
from kfl_common import *


def ipc_task(args):
    block, up, down = args
    return os.getpid(), step_block(block, up, down)


def run(p, rows):
    grid = init_grid(rows)
    pids = []
    if p == 1:
        for _ in range(STEPS):
            grid = step_block(grid, None, None)                       # serial reference, no IPC
        return grid, [os.getpid()]
    pool = mp.get_context("spawn").Pool(p)
    try:
        bounds = [row_bounds(rows, p, w) for w in range(p)]
        for _ in range(STEPS):
            jobs = [(grid[a * COLS:b * COLS], grid[(a - 1) * COLS:a * COLS] if a > 0 else None,
                     grid[b * COLS:(b + 1) * COLS] if b < rows else None) for a, b in bounds]
            outs = pool.map(ipc_task, jobs, chunksize=1)
            pids = [o[0] for o in outs]
            grid = b"".join(o[1] for o in outs)
    finally:
        pool.close()
        pool.join()
    return grid, pids


def main():
    prepare_log("task2", "--force" in sys.argv)
    rows, cal = calibrate(lambda n: step_block(init_grid(n), None, None), target(300.0) / STEPS, 16)
    rows = max(64, rows)
    cal["rows"] = rows
    save_calibration("task2", cal)
    print(f"calibration: grid {rows} x {COLS} bytes, {STEPS} steps (target T1 = {target(300):.0f}s)", flush=True)
    ref, workload = Ref(), f"rows={rows},cols={COLS},steps={STEPS}"
    for p in (1, 2, 4, 8):
        for trial in (1, 2, 3):
            with Probe() as pr:
                grid, pids = run(p, rows)
            rec = make_record("task2", "serial" if p == 1 else "ipc-pool", p, trial, workload, pr, sha256_hex(grid), pids, ref,
                              extra={"rows": rows, "cols": COLS, "steps": STEPS})
            append_jsonl("task2", rec)
            print(line(rec), flush=True)
    print("task2 done -> logs/task2.jsonl")


if __name__ == "__main__":
    main()
