# Task 18 — N-Body Gravitational Problem Scaling

Goal: choose particle count `N(P)` such that time per iteration stays constant.

## A. Direct all-pairs, O(N²)
Total work `W = k·N²`, ideal parallel time `T = k N²/P`. Constant T ⇒

```
N(P) = N₁·√P            (work per processor fixed, but total work grows as P)
```
* Particles per processor `N/P = N₁/√P` **shrinks** — fewer particles per core, but each must
  see all `N` particles: data replicated / communicated `O(N)` per processor per step
  (all-gather of positions): `C ∝ N·t_byte = N₁√P·t_byte`.
* The serial part (integrator, I/O) is O(N) ⇒ grows `√P`, while parallel time is constant
  ⇒ `α(P) = O(N₁√P)/T` **increases** unless the serial part is also parallel.
* Ratio serial/parallel: `a/(b/P) ∝ √P / 1` → worsens as `P^{1/2}` (O(N) serial vs. O(N²)/P parallel time constant).
* Communication/computation per processor: `N / (N²/P) = P/N = P/(N₁√P) = √P/N₁` → **degrades as √P**.

## B. Barnes–Hut tree code, O(N log N)
`T = k N log N / P` constant ⇒ `N log N = P·N₁ log N₁` ⇒

```
N(P) ≈ P·N₁·log N₁ / log N(P)  ≈ P · N₁ · (1 − O(log P / log N₁))     (nearly linear)
```
* Particles per processor stays ≈ constant (slowly decreasing by `log` factor).
* Serial tree-build phase (if not parallelised) is O(N log N) vs parallel force O(N log N)/P — the
  *same order*, so the serial part is `P`-times larger than parallel part ⇒ it must be
  parallelised (space-filling-curve domain decomposition).
* Remaining serial/global work: top-of-tree broadcast `O(log N)`, load balance — small ⇒
  `α` ≈ constant + `log P` term ⇒ Gustafson holds approximately.
* Communication: locally essential tree exchange `O((N/P)^{2/3} + log P)` per processor ⇒
  surface-to-volume ratio like a stencil.

## Comparison

| Property (fixed time/iteration) | Direct O(N²) | Barnes–Hut O(N log N) |
|---|---|---|
| N(P) | N₁·P^{1/2} | ≈ N₁·P / log-factor |
| Particles/processor | ∝ P^{-1/2} | ≈ const |
| Serial O(N) part vs. T | grows P^{1/2} | grows ≈ P (if serial, ∝ N) |
| Required parallel steps | all-gather O(N) | tree exchange, ~ surface |
| Gustafson fit | poor (work ∝ N², memory ∝ N ⇒ N only ∝ √P) | good |

Example (N₁ = 10⁴, P = 1024): direct `N = 10⁴·√1024 = 3.2·10⁵`; tree code: solving
`N ln N = 1024·10⁴·ln 10⁴` numerically gives `N ≈ 6.0·10⁶` — about 19× more particles
than the direct method at the same time per iteration.

Takeaway: algorithmic improvement (O(N²) → O(N log N)) is worth more than raw P; and a
fixed-time weak-scaling campaign on an O(N²) method makes the *particle count* grow far
slower than machine size.
