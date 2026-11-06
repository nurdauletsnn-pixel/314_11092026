# Task 09 — Multi-Component Workload Partitioning

| Phase | Share of parallel time | Serial? |
|---|---:|---|
| A: disk I/O + parameter broadcast | 2 % | yes (single reader/rank 0; broadcast serialised) |
| B: boundary message-passing sync | 6 % | treated as non-scaling (per the task: serial) |
| C: core domain flux | 92 % | parallel |

## Aggregate serial fraction
`α = 0.02 + 0.06 = 0.08` (8 %); `p = 0.92`.

## Scaled speedup
```
S(512)  = 512  − 0.08·511  = 512  − 40.88  = 471.12   E = 0.9202
S(2048) = 2048 − 0.08·2047 = 2048 − 163.76 = 1884.24  E = 0.9200
```
Per-phase view (P = 2048): useful work from C = 0.92·2048 = 1884.16; serial A+B contributes
0.08 → total 1884.24 ✓.

## Sensitivity / remarks
* Phase B is really communication that overlaps across ranks, so it is *not* strictly serial
  in all codes. If only A were serial (α = 0.02): S(512) = 501.78, S(2048) = 2007.06.
  Attributing B as serial is the conservative (worst-case) assumption.
* Each 1 pp of α costs ≈ 1 % of the machine at large P. The best optimisation targets:
  parallel I/O (MPI-IO) for A (−2 pp) and communication/computation overlap for B (−6 pp).
* If A grows with P (reading P restart files serially), α becomes α(P) — see Task 12.
