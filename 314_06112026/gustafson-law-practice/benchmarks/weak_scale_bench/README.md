# Weak-scaling benchmark (Task 22)

Python `multiprocessing` implementation (no compilation needed).

## Requirements
Python ≥ 3.9, `numpy`, `matplotlib` (plots only).
```bash
pip install numpy matplotlib
```

## What it does
* Parallel phase: each of `P` worker processes integrates 4/(1+x²) over its own sub-interval of [0,1]
  with exactly `k` midpoint intervals → per-worker work is constant, total work ∝ P (weak scaling).
* Serial phase: the master does `serial_frac·k` intervals alone, independent of `P`
  (stand-in for set-up/verification). Expected α ≈ serial_frac/(1+serial_frac) ≈ 0.0196 for the default 0.02.
* Reports per-run `serial_s`, `parallel_s`, `total_s`, slowest worker, and |π error|.

## Run
```bash
# from the repository folder gustafson-law-practice/
python benchmarks/weak_scale_bench/weak_bench.py                 # auto thread list, 5 reps -> benchmarks/results.csv
python benchmarks/weak_scale_bench/weak_bench.py --threads 1 2 4 6 8 --reps 5 --k 20000000
python benchmarks/weak_scale_bench/weak_bench.py --quick         # smoke test
```
Tips for clean data: plug the laptop in, close other applications, run once as warm-up, keep the
machine cool, and do not use more workers than physical (performance) cores for the fit.

## Optional C++/OpenMP variant (if you prefer to compile)
Not included; the Python harness is the submitted implementation. The loop in `integrate()` maps
directly to `#pragma omp parallel for reduction(+:sum)` with `schedule(static)`.
