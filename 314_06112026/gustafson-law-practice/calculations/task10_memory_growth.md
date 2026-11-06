# Task 10 — Memory Growth vs. Scaled Speedup

## Formulation
Weak scaling: `W(P) = P·W(1)`, memory `M(P) = c·P` (c = bytes per node used, ≤ 32 GiB).
A 3-D grid with `b` bytes per grid point and N³ points needs `b·N³` bytes, hence

```
b·N³ ≤ P · M_node   ⇒   N_max(P) = ( P·M_node / b )^{1/3}  = N_max(1)·P^{1/3}
```
Per-node cap `M_node = 32 GiB = 2³⁵ B = 34 359 738 368 B`.

Assumed `b` (state explicitly; the task does not specify):
* b = 8 B — a single double array
* **b = 16 B — Jacobi/stencil with two double arrays (reference case)**
* b = 24 B — three arrays (e.g. u, u_new, rhs)

## Results

| b | P | Total memory | Grid points | **N_max** (N×N×N) | Per-node sub-cube |
|---:|---:|---:|---:|---:|---:|
| 8 B | 64 | 2 TiB | 2.749·10¹¹ | 6 502 | 1 625³ |
| 8 B | 512 | 16 TiB | 2.199·10¹² | 13 004 | 1 625³ |
| **16 B** | **64** | 2 TiB | 1.374·10¹¹ | **5 161** | 1 290³ |
| **16 B** | **512** | 16 TiB | 1.099·10¹² | **10 321** | 1 290³ |
| 24 B | 64 | 2 TiB | 9.163·10¹⁰ | 4 508 | 1 127³ |
| 24 B | 512 | 16 TiB | 7.330·10¹¹ | 9 016 | 1 127³ |

Check (b = 16, P = 64): `5161³ ≈ 1.375·10¹¹`, × 16 B = 2.2·10¹² B ≈ 2.0 TiB ✓.

## Observations
* Going from 64 to 512 nodes (×8) increases N only by `8^{1/3} = 2×` — the *linear*
  dimension grows as P^{1/3} while the work (∝ N³) grows ∝ P. This is the compatibility
  condition between memory-bound and fixed-time weak scaling **for a 3-D stencil with one
  step**; it holds only if per-node memory is filled to the cap.
* If the solver needs `T ∝ N` time steps (CFL) the work is ∝ N⁴ ∝ P^{4/3} and the runtime
  is not constant (Task 11/13).
* Memory per node being full leaves nothing for halos/MPI buffers: use ~80–90 % of 32 GiB in
  practice (N reduced by ≈ 6–7 %).
