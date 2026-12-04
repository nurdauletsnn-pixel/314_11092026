"""Task 4 - heavy-tailed Mandelbrot workload; static / medium / fine-grained chunking with Pool.map.
Item i = 128 consecutive pixels of one image row; image is 1024 px wide (8 items per row) over an asymmetric region."""
import multiprocessing as mp, os, sys, time
from array import array
from kfl_common import *

W, PIX, MAXIT = 1024, 128, 1000
X0, X1, Y0, Y1 = -2.1, 0.9, -0.35, 1.15
_H = 1


def set_h(h):
    global _H
    _H = h


def item_cost(i, h=None):
    h = h or _H
    row, seg = divmod(i, W // PIX)
    cy = Y0 + (Y1 - Y0) * row / h
    total = 0
    for k in range(PIX):
        cx = X0 + (X1 - X0) * (seg * PIX + k) / W
        c = complex(cx, cy)
        z = 0j
        n = 0
        while n < MAXIT and z.real * z.real + z.imag * z.imag <= 4.0:
            z = z * z + c
            n += 1
        total += n
    return total


def run(p, m, regime):
    h = m // (W // PIX)
    if p == 1:
        return [item_cost(i, h) for i in range(m)], [os.getpid()]
    chunk = {"static": m // p, "medium": max(1, m // (8 * p)), "dynamic": 1}[regime]
    pool = mp.get_context("spawn").Pool(p, initializer=set_h, initargs=(h,))
    try:
        pids = [w.pid for w in pool._pool]
        out = pool.map(item_cost, range(m), chunksize=chunk)
    finally:
        pool.close()
        pool.join()
    return out, pids


def main():
    prepare_log("task4", "--force" in sys.argv)

    def kern(n):
        h = max(1, n // (W // PIX))
        for i in range(n):
            item_cost(i, h)

    m, cal = calibrate(kern, target(240.0), 64)
    m = max(8 * 64, (m // 8) * 8)
    cal["M"] = m
    save_calibration("task4", cal)
    print(f"calibration: M = {m:,} items, image {W} x {m // (W // PIX)} px (target T1 = {target(240):.0f}s)", flush=True)
    ref, workload = Ref(), f"M={m}"
    plan = [("serial", 1, "serial", 1)] + [("pool", 4, r, 1) for r in ("static", "medium", "dynamic")] + \
           [("pool", 8, r, t) for r in ("static", "medium", "dynamic") for t in (1, 2)]
    for kind, p, regime, trial in plan:
        with Probe() as pr:
            counts, pids = run(p, m, regime)
        digest = sha256_hex(array("Q", counts).tobytes())
        chunk = None if p == 1 else {"static": m // p, "medium": max(1, m // (8 * p)), "dynamic": 1}[regime]
        rec = make_record("task4", regime, p, trial, workload, pr, digest, pids, ref,
                          extra={"M": m, "chunksize": chunk, "max_item_iters": max(counts), "min_item_iters": min(counts)})
        append_jsonl("task4", rec)
        print(line(rec), flush=True)
    print("task4 done -> logs/task4.jsonl")


if __name__ == "__main__":
    main()
