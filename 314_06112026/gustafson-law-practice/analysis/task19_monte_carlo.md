# Task 19 — Monte Carlo Path Simulation: The Ideal Weak-Scaling Model

Each process draws `n` independent samples; total samples `n·P`. Per-process compute time
`T_c` (fixed, e.g. 100 s).

## Sources of non-zero serial fraction α

| Source | Model | Scale with P |
|---|---|---|
| Input parsing, model setup, payoff table build | `t_setup` | O(1) (replicated) |
| PRNG seeding / stream creation | Counter-based (Philox/Threefry) or leapfrog/jump-ahead: `t_seed·1` per rank if independent; **if rank 0 generates all seeds**: `P·t_seed` | O(1) or O(P) |
| Statistical correctness (overlapping streams) | not a time cost but needs `O(log N)` jump-ahead | O(1) |
| Reduction of partial sums | linear: `(P−1)·(t_lat + t_op)`; **tree: ⌈log₂P⌉·(t_lat+t_op)** | O(P) / O(log P) |
| Output serialisation (rank 0 writes P records) | `P·t_write` | O(P) |
| Load imbalance (variable-length paths, early exit) | `E[max] − E[mean]` | grows ~ σ√(2 ln P) |

## Quantifying the reduction tree

Take `T_c = 100 s`, `t_lat + t_op = 5 µs` per tree level (typical MPI over fast network),
output of one record per rank 20 ns, setup 50 ms.

Normalised: `α(P) = (t_setup + ⌈log₂P⌉·t_step + [P·t_write])/(T_c + same)`

| P | log₂P | tree reduce time | linear reduce | α (tree + setup) | S(P) = P − α(P−1) | E |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | 4 | 20 µs | 75 µs | 5.0·10⁻⁴ | 15.9925 | 0.99953 |
| 1 024 | 10 | 50 µs | 5.1 ms | 5.0·10⁻⁴ | 1023.49 | 0.99950 |
| 65 536 | 16 | 80 µs | 328 ms | 5.0·10⁻⁴ | 65 503.2 | 0.99950 |

(α ≈ 0.05 s / 100 s = 5·10⁻⁴ dominated by the O(1) setup; the tree reduction adds only
`80 µs/100 s = 8·10⁻⁷`, negligible. A **linear** reduction at P = 65 536 costs 0.33 s =
3.3·10⁻³ — 6× the setup, visibly lowering S.)

## Modified law with tree reduction
`S(P) = (s + p·P)/(1 + γ·⌈log₂P⌉)`, `γ = t_step/T_c = 5·10⁻⁸` ⇒ denominator ≈ 1.0000008 ⇒ the
log-tree is invisible; cost matters only when `T_c` is very short (strong-scaled runs,
e.g. T_c = 10 ms: γ = 5·10⁻⁴ ⇒ E drops ≈ 0.8 % at P = 65 536).

## Dominant practical limits
1. Output/serialisation (O(P)) ⇒ use parallel I/O or reduce statistics first.
2. Load imbalance / OS jitter for the max over P processes.
3. Variance estimate requires second reduction (same order).
4. Statistical efficiency: scaled samples reduce error as `1/√(nP)` — "speedup" in
   accuracy per unit time is `√P` unless the user wants to exploit `P`-fold samples.
