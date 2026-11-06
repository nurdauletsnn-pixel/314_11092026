# Task 05 — Deconstructing the "Amdahl's Pessimism" Fallacy

> Note: figures below are taken from the well-known 1988 CACM paper *Development of Parallel
> Methods for a 1024-Processor Hypercube* (Gustafson, Montry, Benner, Sandia National
> Laboratories) and Gustafson's *Reevaluating Amdahl's Law*. Please double-check exact
> values against the original before quoting in a report.

## Historical context

* In the mid-1980s, Amdahl's Law was widely read as a proof that massively parallel machines
  were pointless: with 1 % serial work, no machine can exceed 100×; "the speedup of 1000 on
  1000 processors is impossible".
* Sandia's team built a 1024-processor **nCUBE/10** hypercube (each node a custom 32-bit CPU
  with local memory, ~0.5 MB per node, message passing, no shared memory).
* They ran three real applications — **beam-stress analysis (finite elements/strain)**,
  **baffled surface-wave simulation**, and **unstable fluid-flow (vortex) model** — and
  reported speedups of roughly **1000×–1020× on 1024 processors**, winning the first
  Gordon Bell Prize (1988).

## Why it "appeared impossible"

Their measured serial fraction (on the parallel machine) was about **0.4 %**.
Applying the Amdahl formula with s = 0.004 and P = 1024:

```
S_A = 1 / (0.004 + 0.996/1024) = 1 / 0.004973 ≈ 201
```
and the hard ceiling `1/s = 250`. Observed ≈ 1000 is **5× above Amdahl's absolute limit**.

## How problem expansion dismantles the ceiling

1. Amdahl assumes that **the same problem** is run on every machine size.
2. The Sandia team did not run a 1-processor-sized problem on 1024 processors; they ran a
   problem **1024× larger** (more grid points / elements), using the 1024 local memories.
   Per-processor work stayed the same, runtime stayed about the same.
3. Serial work (input, setup, mesh generation glue) did **not** grow with the mesh, so its
   share of the *parallel* wall-clock time stayed ≈ 0.4 %.
4. The speedup must therefore be measured against the serial time for the *scaled* problem
   — which is the quantity `s + P·p`:

```
S_G = P − α(P−1) = 1024 − 0.004·1023 = 1019.9   (efficiency 99.6 %)
```
matching the observed 1000+.

## Lessons

* A speedup "violating Amdahl" is not a violation: the preconditions of Amdahl (fixed W)
  were not satisfied.
* The experiment showed that for PDE-type problems (surface-to-volume communication,
  Task 17) large machines do pay off if problems are made large.
* The reconstruction also hides careful engineering: scaled problem size was limited by
  per-node memory, communication was nearest-neighbour on a hypercube (no global collectives
  in the hot loop), and the serial fraction was explicitly measured, not assumed.
