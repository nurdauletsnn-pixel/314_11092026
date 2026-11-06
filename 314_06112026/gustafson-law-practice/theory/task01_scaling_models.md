# Task 01 — Strong Scaling vs. Weak Scaling Foundations

## 1. Two questions, two models

| | Amdahl (1967) | Gustafson–Barsis (1988) |
|---|---|---|
| Question asked | "How much faster can I solve **this** problem on P processors?" | "How much **bigger** a problem can I solve on P processors in the **same time**?" |
| Held constant | Total problem size W | Parallel wall-clock time T_P |
| Scaling type | Strong scaling | Weak scaling |
| Serial fraction measured on | A uniprocessor (share of T_1) | The parallel machine (share of T_P) |
| Formula | S_A(P) = 1 / (s + (1 − s)/P) | S_G(P) = P − α(P − 1) = s + p·P |
| Limit as P → ∞ | 1/s (finite ceiling) | unbounded, ~ (1 − α)·P |

## 2. Behaviour of the problem dimension as P → ∞

**Amdahl.** The problem size is constant, W(P) = W₁ for every P. The parallel part
`(1 − s)·W₁` is cut into ever smaller slices, `(1 − s)·W₁ / P → 0`, while the serial part
`s·W₁` is untouched. In the limit `T_P → s·T_1`, so `S_A → 1/s`: the serial part becomes the
whole runtime.

**Gustafson.** The problem grows with the machine: only the parallelisable part is enlarged,
`W(P) = s·W₁ + P·p·W₁`. Each processor always receives the same amount of work, so
`T_P = s + p = 1` is constant for all P. The serial part is fixed in absolute size and thus a
*constant share of time* but a *vanishing share of the total work*.

## 3. Why "fixed-size" vs. "fixed-time"

* **Amdahl = fixed-size.** The experiment is defined by the problem; time is the *output*
  (T_P = T_1·(s + (1−s)/P) falls with P). Speedup = time saved on a given job.
* **Gustafson = fixed-time.** The experiment is defined by a time budget (an overnight run, a
  forecast that must finish before the weather arrives); problem size is the *output*: the
  largest W that fits in T. Speedup = *work done* per unit time, i.e. how long a serial machine
  would need for the scaled problem relative to the parallel machine's time.

## 4. Philosophical and physical divergence

* Amdahl treats the program as an immutable artefact; Gustafson treats the user's *ambition*
  as elastic. Scientists rarely re-run the same problem faster — they refine the mesh, add
  physics, lengthen the simulation.
* Amdahl's `s` is a property of **algorithm + size**; Gustafson's `α` is a property of **the run
  on the machine** and usually *falls* with problem size, because setup, I/O and sequential
  glue are O(1) or O(N) while compute is O(N^k), k > 1.
* Neither law is wrong; they are one formula in two reference frames (Task 03). Amdahl suits
  latency-critical jobs (a fixed query, real-time inference); Gustafson suits
  throughput/capability computing (climate, CFD, Monte Carlo).
* Physical limits: Gustafson silently needs memory, bandwidth and algorithmic complexity that
  let W grow linearly with P at constant time (Tasks 10, 11, 13).
