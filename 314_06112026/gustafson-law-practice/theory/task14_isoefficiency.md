# Task 14 — Isoefficiency Relation with Gustafson Scaling

## 1. Definitions (Grama, Gupta, Kumar)

* `W` = serial work (time of the best serial algorithm), `T_P` = parallel time.
* Total overhead `T_o(W, P) = P·T_P − W`.
* Efficiency `E = W/(W + T_o) = 1/(1 + T_o/W)`.
* Constant efficiency requires `W = K·T_o(W, P)` with `K = E/(1−E)`: the **isoefficiency
  function** is the solution `W = f(P)`.

## 2. Gustafson's program as an overhead function

Normalised parallel time `T_P = s + p = 1` per run, serial work in the scaled problem
`W = s + P·p`.
Overhead: `T_o = P·T_P − W = P(s + p) − (s + P·p) = (P − 1)·s`.

So the only overhead is **idle processors during the serial phase** (P−1 idle for time s).

## 3. Isoefficiency function

Constant efficiency: `W = K·(P−1)·s`. Now with fixed absolute serial time `s` (the Gustafson
assumption), this gives

```
W(P) = Θ(P)                                          (isoefficiency function)
```
i.e. the problem must grow **linearly in P** — which is precisely what weak scaling does
(`W = s + P·p`). Plugging in: `E = W/(W+T_o) = (s+Pp)/(Ps + Pp) = (s + Pp)/P` ✓ equal to
Gustafson's `E(P) = S/P`. The constant is `E → p = 1−α`.

## 4. Interpretation and ranking

* Θ(P) is the **best (smallest) possible** isoefficiency: since `W ≥ P` is needed to give each
  processor at least one unit of work, no algorithm can beat linear isoefficiency. Gustafson
  programs are therefore "perfectly scalable" in the Kumar sense.
* Compare with other overhead functions:

| Overhead T_o | Isoefficiency | Verdict |
|---|---|---|
| (P−1)·s (Gustafson) | Θ(P) | ideal |
| P·log P (tree reduction per step) | Θ(P log P) | good |
| P^{3/2}  (2-D mesh all-to-all) | Θ(P^{3/2}) | memory pressure |
| Amdahl (serial part = s·W): T_o = s·W·(P−1) | none: T_o/W = s(P−1) grows with P for every W | not scalable |

* **Critique.** (1) Gustafson's isoefficiency assumes *serial time independent of W*. If the
  serial part is a fixed *fraction* of W (Amdahl's model), no growth of W helps. (2) Isoefficiency
  Θ(P) in *work* may not be reachable in *memory*: memory per node is `W(P)/P`; for GEMM,
  `W = Θ(P^{3/2})` in work with N² ∝ P memory, so a memory-feasible function
  differs from the time-constant one (Task 16). (3) The metric says nothing about the
  absolute value of efficiency, only about how to hold it.
