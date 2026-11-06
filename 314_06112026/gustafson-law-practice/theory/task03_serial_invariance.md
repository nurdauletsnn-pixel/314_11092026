# Task 03 — The Serial Fraction Invariance Paradox

## The apparent contradiction

Amdahl: a 5 % serial fraction caps speedup at 20×, forever.
Gustafson: with 5 % serial fraction on 1024 cores the speedup is ≈ 972×.
Both use "a 5 % serial fraction". How can both hold?

## Resolution: the two fractions are *different quantities*

Let the scaled workload have serial time `a` and parallel time `b` **measured on one processor**
(`a` stays constant, `b = P·p` grows with P). Define

* `α` (Gustafson) = fraction of the **parallel run** spent serial = `a / (a + b/P)`,
* `s` (Amdahl)   = fraction of the **serial run** spent serial   = `a / (a + b)`.

### Analytical link

From `α = a/(a + b/P)`:  `a + b/P = a/α`, so `b/P = a(1 − α)/α`, `b = P·a(1−α)/α`.

Then

```
s = a / (a + b) = 1 / (1 + P(1−α)/α) = α / (α + P(1−α))          (1)
```

So for a Gustafson-compliant code the Amdahl-frame fraction `s` is **not** constant: it
shrinks roughly like 1/P. Insert it into Amdahl's law with D = α + P(1−α):

```
s = α/D,   1 − s = P(1−α)/D
S_A = 1 / ( s + (1−s)/P ) = 1 / ( α/D + (1−α)/D ) = D
    = α + P(1−α) = P − α(P−1)                                    (2)  ∎
```
Equation (2) is exactly Gustafson. **Amdahl's formula and Gustafson's formula are the same
function once the serial fraction is measured in a consistent frame.**

## Frame of reference

| | Amdahl frame (uniprocessor) | Gustafson frame (parallel machine) |
|---|---|---|
| Serial fraction | s = a/(a+b) — depends on problem size | α = a/(a + b/P) — what a profiler on the cluster reports |
| Behaviour as the problem grows (a fixed, b ↑) | s → 0 | α → const (if b/P is held fixed) |
| Natural for | Fixed problem | Fixed per-processor load |

Measuring on the parallel machine bakes the *problem-size adaptation* into α. A serial
section that costs 1 s while the parallel section costs 99 s per core is 1 % serial on the
cluster regardless of whether the equivalent serial run would take 1 + 99·1024 s. On a single
core the same code would show s ≈ 10⁻⁵, i.e. the "serial overhead" has effectively vanished
from the uniprocessor view because the problem became huge.

## Critical comments

1. **Invariance is an assumption.** Gustafson requires that the serial time `a` does not grow
   with W (true for parameter parsing, setup; false for e.g. a serial reduction of P partial
   results, which grows ∝ P — see Task 12/19).
2. **α measured at one P is not portable** to another P unless per-processor load is held
   constant.
3. **Practical advice:** report which frame a quoted serial fraction refers to; convert with
   eq. (1) when comparing papers.
