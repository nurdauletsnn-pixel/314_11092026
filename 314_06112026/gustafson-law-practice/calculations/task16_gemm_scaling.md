# Task 16 — Dense Matrix Multiplication Scaling (GEMM)

## Derivation
Work `W(N) = c·N³` (2N³ flops), memory `M(N) = 3·8·N²` bytes (A, B, C in double precision).
Per-processor work with P processors (ideal division): `W/P`. Constant parallel time
(Gustafson) ⇒ per-processor work constant:

```
c·N(P)³ / P = c·N(1)³   ⇒   N(P) = N(1)·P^{1/3}                       (1)
```
Consequences
* Total memory `∝ N² = N₁²·P^{2/3}`; memory **per processor** `∝ P^{-1/3}` (shrinks) — memory
  is not the binding constraint under fixed-time scaling; the nodes are *under-filled*.
* If instead memory is filled (`N² ∝ P`, i.e. `N = N₁·P^{1/2}`; Sun–Ni, Task 11) the work is
  `P^{3/2}` and the time grows as `P^{1/2}`.
* Communication (2-D / SUMMA): per processor `O(N²/√P)` words, vs compute `O(N³/P)`.
  With (1): comm/comp ratio ∝ `(N²/√P)/(N³/P) = √P/N ∝ P^{1/2−1/3} = P^{1/6}` — slowly growing
  communication share, so strict constant time requires extra care (3-D / 2.5-D algorithms).

## Scaling targets (N₁ = 4096 for P = 1; time-constant rule N = N₁·P^{1/3})

| P | P^{1/3} | N(P) (fixed time) | Mem. total (3·8·N² B) | Mem. per proc | N (memory-filled, ∝P^{1/2}) |
|---:|---:|---:|---:|---:|---:|
| 1 | 1.000 | 4 096 | 0.40 GB | 0.40 GB | 4 096 |
| 8 | 2.000 | 8 192 | 1.61 GB | 0.20 GB | 11 585 |
| 64 | 4.000 | 16 384 | 6.44 GB | 0.10 GB | 32 768 |
| 512 | 8.000 | 32 768 | 25.8 GB | 0.05 GB | 92 682 |
| 4 096 | 16.000 | 65 536 | 103 GB | 0.025 GB | 262 144 |

(Computed by `benchmarks/simulator.py`-style formulas; N rounded.)

Exactness: `P` being perfect cubes (1, 8, 64, 512, 4096) gives integer factors.
Note the flop count grows by exactly P (e.g. P = 64: 16384³/4096³ = 64) ✓.
