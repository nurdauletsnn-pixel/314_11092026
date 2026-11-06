#!/usr/bin/env python3
"""Task 22 - Empirical weak-scaling benchmark (Python multiprocessing).

Workload: midpoint-rule integration of 4/(1+x^2) on [0,1] (= pi).
  * parallel phase : every one of P worker processes integrates its own sub-interval with
                     exactly k sub-intervals  -> per-worker work is CONSTANT, total ~ P*k
                     (weak scaling).
  * serial phase   : the master integrates serial_frac*k intervals alone (stands in for
                     input parsing / set-up / verification).  Its size does NOT depend on P,
                     so the expected serial fraction of the parallel run is about
                     serial_frac/(1+serial_frac).

Output (CSV, one row per run):
  P,rep,k,serial_n,serial_s,parallel_s,total_s,max_worker_s,pi_error

Usage
-----
  python weak_bench.py                               # auto thread list, 5 reps, writes ../results.csv
  python weak_bench.py --threads 1 2 4 8 --reps 5 --k 20000000
  python weak_bench.py --quick                       # tiny smoke test
"""
import os
# keep every worker strictly single-threaded (numpy/BLAS must not add hidden parallelism)
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse, csv, math, multiprocessing as mp, time
import numpy as np

BLOCK = 32_768


def integrate(a, b, n):
    h = (b - a) / n
    total, done = 0.0, 0
    while done < n:
        m = min(BLOCK, n - done)
        x = a + (np.arange(done, done + m, dtype=np.float64) + 0.5) * h
        total += float(np.sum(4.0 / (1.0 + x * x)))
        done += m
    return total * h


def worker(task):
    a, b, n = task
    t0 = time.perf_counter()
    r = integrate(a, b, n)
    return r, time.perf_counter() - t0


def run_once(pool, P, k, serial_n):
    t0 = time.perf_counter()
    if serial_n > 0:
        integrate(0.0, 1.0, serial_n)                       # serial phase (master only)
    t1 = time.perf_counter()
    tasks = [(i / P, (i + 1) / P, k) for i in range(P)]     # parallel phase
    results = pool.map(worker, tasks, chunksize=1)
    total_val = sum(r for r, _ in results)
    t2 = time.perf_counter()
    return dict(serial_s=t1 - t0, parallel_s=t2 - t1, total_s=t2 - t0,
                max_worker_s=max(t for _, t in results), pi_error=abs(total_val - math.pi))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--threads", type=int, nargs="+", help="worker counts (default: auto up to hardware concurrency)")
    ap.add_argument("--k", type=int, default=20_000_000, help="intervals per worker (constant under weak scaling)")
    ap.add_argument("--serial-frac", type=float, default=0.02, help="master-only work as fraction of k")
    ap.add_argument("--reps", type=int, default=5, help="independent runs per configuration")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results.csv"))
    ap.add_argument("--quick", action="store_true", help="tiny smoke test (k=200000, 2 reps)")
    args = ap.parse_args()

    hw = os.cpu_count() or 1
    if args.threads:
        threads = sorted(set(args.threads))
    else:
        threads = sorted({1, 2, 3, 4, 6, 8, 12, 16, 24, 32, hw} & set(range(1, hw + 1))) or [1]
        threads = [t for t in threads if t <= hw]
    if args.quick:
        args.k, args.reps = 200_000, 2
    if len(threads) < 5:
        print(f"WARNING: only {len(threads)} thread counts {threads} (<5 required by Task 23); "
              f"pass e.g. --threads 1 2 3 4 6 8 (oversubscribes beyond {hw} cores).")
    serial_n = int(args.serial_frac * args.k)
    print(f"hardware concurrency={hw} threads={threads} k={args.k} serial_n={serial_n} reps={args.reps}")

    ctx = mp.get_context("spawn")            # same behaviour on macOS / Linux / Windows
    rows = []
    for P in threads:
        with ctx.Pool(P) as pool:
            pool.map(worker, [(0.0, 1.0, 1000)] * P, chunksize=1)   # warm-up (spawn + imports)
            for rep in range(1, args.reps + 1):
                r = run_once(pool, P, args.k, serial_n)
                rows.append(dict(P=P, rep=rep, k=args.k, serial_n=serial_n, **r))
                print(f"P={P:3d} rep={rep} total={r['total_s']:.4f}s serial={r['serial_s']:.4f}s "
                      f"parallel={r['parallel_s']:.4f}s err={r['pi_error']:.1e}")

    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["P", "rep", "k", "serial_n", "serial_s", "parallel_s",
                                          "total_s", "max_worker_s", "pi_error"])
        w.writeheader(); w.writerows(rows)
    print("wrote", out)


if __name__ == "__main__":
    main()
