# Task 17 — 3-D Stencil Hydrodynamics (7-point stencil)

## Setup
Global cube `N×N×N`, P processors. Work `O(N³)` per step (≈ 8 flops/point), halo exchange
across faces `O(N²)` words. Weak scaling: global volume ∝ P:  `N³ = P·n³` where `n` is the
fixed local edge, so `N = n·P^{1/3}`.

## Surface-to-volume ratio — 3-D (block) decomposition
Each processor owns an `n×n×n` block (`n³` updates, `6n²` halo words):

```
comm/comp = 6n² / (8n³)  = 3 / (4n)       — independent of P
```
Under weak scaling the ratio is **constant** (neither improves nor degrades), so α stays
constant and Gustafson's assumption holds.

## Contrast: other decompositions (same global N = n·P^{1/3})
| Decomposition | Local block | Halo per proc | comm/comp |
|---|---|---|---|
| 3-D blocks | n×n×n | 6n² | ∝ 1/n (const) |
| 2-D pencils (√P×√P) | N/√P × N/√P × N | 4N²/√P | ∝ `(N²/√P)/(N³/P) = √P/N` = `P^{1/2−1/3}/n` = **P^{1/6}** ↑ |
| 1-D slabs | N/P × N × N | 2N² | `P/N`  ∝ **P^{2/3}** ↑↑ |

## Strong-scaling comparison (fixed N)
Local block edge `N/P^{1/3}`; `comm/comp = (6/8)·P^{1/3}/N` → **degrades** with P (surface-to-volume
grows as the block shrinks), reproducing Amdahl-like behaviour.

## Numbers (n = 128, 8 B per word, 1 flop-pass: 8 flops/point)
| P | N | local updates | halo words / step | comm/comp (words/flop) |
|---:|---:|---:|---:|---:|
| 8 | 256 | 2 097 152 | 98 304 | 0.00586 |
| 64 | 512 | 2 097 152 | 98 304 | 0.00586 |
| 512 | 1 024 | 2 097 152 | 98 304 | 0.00586 |
| 4 096 | 2 048 | 2 097 152 | 98 304 | 0.00586 |

(6·128² = 98 304; 8·128³ = 16 777 216 flops; 98 304/16 777 216 = 0.00586.)
(Note: for P < 27 some faces are physical boundaries and carry less traffic.)

## Conclusion
Stencils are the textbook Gustafson-friendly workload: surface-to-volume is O(1/n) at fixed
local size, nearest-neighbour exchange is independent of P, and the overall serial fraction is
dominated by setup/I/O. This is also why the Sandia nCUBE results (Task 05) worked.
Caveat: global operations (time-step reduction for CFL, residual norms) add `log P`.
