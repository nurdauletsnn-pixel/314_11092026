# Task 06 — Parametric Speedup Across Processor Densities (α = 0.04)

Formulas: `S(P) = P − α(P−1)`, `E(P) = S(P)/P`.

| P | Work: α(P−1) | S(P) | E(P) | Lost cores `P − S` |
|---:|---:|---:|---:|---:|
| 16 | 0.04·15 = 0.60 | 15.4000 | 0.962500 | 0.60 |
| 64 | 0.04·63 = 2.52 | 61.4800 | 0.960625 | 2.52 |
| 256 | 0.04·255 = 10.20 | 245.8000 | 0.960156 | 10.20 |
| 1 024 | 0.04·1023 = 40.92 | 983.0800 | 0.960039 | 40.92 |
| 4 096 | 0.04·4095 = 163.80 | 3 932.2000 | 0.960010 | 163.80 |
| 16 384 | 0.04·16383 = 655.32 | 15 728.6800 | 0.960002 | 655.32 |

## Evaluation of efficiency degradation

* Efficiency `E = 1 − α + α/P` falls from 0.9625 to 0.96000 while P grows 1024×: total drop
  only 0.0025 (0.26 %).
* The decay is **hyperbolic (α/P)**, not logarithmic or linear: each ×4 in P removes ¼ of the
  remaining excess `E − (1 − α)`: 0.0025 → 0.000625 → 0.000156 → 0.000039 → …
* The *absolute* number of wasted cores `α(P−1)` grows linearly (0.6 → 655), but this is a
  constant 4 % of the machine.
* Contrast with Amdahl at s = 0.04, which would give `S_A(16384) ≈ 24.96` (E = 0.15 %).

Reproduce: `python benchmarks/simulator.py --table 0.04 16 64 256 1024 4096 16384`.
