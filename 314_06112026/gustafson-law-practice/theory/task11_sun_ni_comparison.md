# Task 11 — Sun–Ni Memory-Bounded Speedup vs. Gustafson

## 1. Formulations

Let `s` and `p = 1 − s` be the serial/parallel fractions of the **base** (P = 1) problem and let
`G(P)` be the factor by which the **parallel** workload grows when the memory of P nodes is used.

| Model | Workload growth G(P) | Speedup |
|---|---|---|
| Amdahl (fixed-size) | G = 1 | S = 1 / (s + p/P) |
| Gustafson (fixed-time) | G = P | S = s + p·P |
| **Sun–Ni (memory-bounded)** | G(P) arbitrary | **S_SN = (s + p·G(P)) / (s + p·G(P)/P)** |

Checks: G = 1 gives Amdahl, G = P gives `(s + pP)/(s + p) = s + pP` = Gustafson. Sun–Ni
is therefore the general family; Amdahl and Gustafson are special cases.

## 2. Choosing G(P) from memory

If memory grows as `M(P) = P·M₁` and a problem of size N needs memory `m(N)` and work `w(N)`,
the largest problem satisfies `m(N_P) = P·m(N₁)`, giving `G(P) = w(N_P)/w(N₁)`.

| Algorithm | Memory | Work | G(P) |
|---|---|---|---|
| Vector ops, Monte Carlo, particle-in-cell with fixed density | O(N) | O(N) | **P** (= Gustafson) |
| Dense GEMM / LU | O(N²) | O(N³) | **P^{3/2}** |
| 3-D stencil, one time step | O(N³) | O(N³) | P |
| 3-D stencil, T ∝ N time steps (CFL) | O(N³) | O(N⁴) | P^{4/3} |
| FFT | O(N) | O(N log N) | ≈ P·log(P·N₁)/log N₁ (slightly > P) |

## 3. Where Gustafson mis-predicts

**Gustafson underestimates** (real speedup is higher) when `G(P) > P`, i.e. work is
super-linear in memory (GEMM: G = P^{3/2}). With P = 64: Gustafson multiplies parallel work by
64, Sun–Ni by 512. Sun–Ni speedup, `s = 0.04`:
`(0.04 + 0.96·512)/(0.04 + 0.96·8) = 491.56/7.72 ≈ 63.7` vs Gustafson `64 − 0.04·63 = 61.5`.
(But the **runtime is not constant** — it grows by `P^{1/2}`; Sun–Ni is a *fixed-memory*,
not a fixed-time model.)

**Gustafson overestimates** when

1. `G(P) < P` — memory is exhausted *before* the P-fold work is reached
   (e.g. algorithms with O(N^{<1}) work per memory unit, or when P-fold work cannot be
   stored because per-node memory is replicated: each node keeps a full copy of some table);
2. the memory-bound problem takes **much longer** than the baseline and the user's time budget
   is truly fixed (Gustafson would then require `G < P` for super-linear algorithms; see
   Task 16: GEMM can only scale N ∝ P^{1/3} at constant time);
3. serial/communication cost grows with the scaled problem (Task 12);
4. memory per node is *not* the constraint but bandwidth is (memory-bound kernels saturate
   the DRAM channels, so adding cores adds no throughput).

## 4. Summary

| Regime | Preferred model |
|---|---|
| Hard deadline, problem free to grow | Gustafson |
| Hard memory limit, willing to wait | Sun–Ni |
| Fixed job | Amdahl |

Sun–Ni exposes that Gustafson's "constant-time" scaling is a *special case* in which
work is linear in memory.
