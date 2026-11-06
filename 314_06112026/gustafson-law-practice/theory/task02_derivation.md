# Task 02 — Formal Derivation of Scaled Speedup

## Setup and notation

* P — number of processors.
* On the **parallel machine** the total wall-clock time is normalised: `s + p = 1`
  * `s` — time spent in the serial section (one processor busy, P−1 idle),
  * `p` — time spent in the parallel section (all P processors busy).
* `α ≡ s` — the serial fraction *of the parallel run*.

## Step 1 — Work executed on the parallel machine, in units of "one-processor seconds"

| Line | Statement | Justification |
|---|---|---|
| 1 | Serial section does `s` units of work | One processor works for time s |
| 2 | Parallel section does `P·p` units of work | P processors each work for time p, perfectly divided |
| 3 | Total work `W = s + P·p` | Sum of 1 and 2 |

## Step 2 — Time needed by a single processor for the *same* (scaled) problem

A uniprocessor executes serial work at the same rate, so it needs one second per unit of work:

```
T_1(scaled) = s + P·p                                   (1)
```
(We assume the scaled problem could fit; otherwise see Sun–Ni, Task 11.)

## Step 3 — Scaled speedup

```
S(P) = T_1(scaled) / T_P = (s + P·p) / (s + p)          (2)
```
Since `s + p = 1`:

```
S(P) = s + p·P                                          (3)   ← first form
```

## Step 4 — Convert to the α form

Substitute `p = 1 − s = 1 − α`:

```
S(P) = α + (1 − α)·P
     = α + P − αP
     = P − α(P − 1)                                     (4)   ← second form  ∎
```

## Step 5 — Sanity checks

| Case | Result | Meaning |
|---|---|---|
| α = 0 | S = P | perfectly parallel, linear speedup |
| α = 1 | S = P − (P − 1) = 1 | fully serial, no gain |
| P = 1 | S = 1 | trivial |
| dS/dP | = 1 − α | **slope** of the speedup line; "every extra core gives 1−α of a core" |

## Step 6 — Parallel efficiency

```
E(P) = S(P)/P = 1 − α·(P − 1)/P  →  1 − α  as P → ∞       (5)
```

## Remark: relation to Amdahl

If the serial fraction on a uniprocessor is `s₁` for the *scaled* problem, then
`s₁ = s/(s + P·p)` and Amdahl's law with this s₁ reproduces (3) exactly. The two laws
are algebraically consistent; they only disagree if one uses the *same numeric s* in both
(Task 03).
