# Task 13 — Boundary Case: When Gustafson Fails

Gustafson's premise: enlarge the problem P-fold ⇒ work per processor stays constant ⇒
`T_P` stays constant. It fails when (i) enlarging the problem changes the *work per
processor*, or (ii) the parallel time acquires a P-dependent term.

## Case A — Conjugate Gradient / Jacobi / Gauss–Seidel on a 3-D Poisson problem

* **Weak-scaling plan:** grid of N³ points with `N³ ∝ P`, so local block size n³ is fixed.
* **What breaks:** the *number of iterations* needed to reach a fixed tolerance depends on the
  condition number, κ ∝ N² (Jacobi: iterations ∝ N²; CG: ∝ N). With `N = n·P^{1/3}`:
  * Jacobi: iterations ∝ P^{2/3}
  * CG: iterations ∝ P^{1/3}
* Time per iteration is constant (halo exchange of fixed-size faces), so
  `T_P ∝ P^{1/3}` (CG) or `P^{2/3}` (Jacobi). Work is **not** ∝ P; it is ∝ P^{4/3} (CG).
* Additionally each CG iteration needs 2 global dot products → `MPI_Allreduce` with
  latency ∝ log P, a synchronisation point that cannot overlap with computation.
* **Consequence:** runtime grows with P; measured "scaled efficiency" falls
  `E ~ P^{-1/3}` even with α ≈ 0. Fix: multigrid / preconditioners with iteration counts
  independent of N, pipelined CG (hides the reduction).

## Case B — 3-D FFT (spectral solvers, density functional theory)

* Work `~ N³ log N³` total, data `N³`; weak scaling keeps N³/P fixed.
* The transpose step is an **all-to-all**: every processor exchanges data with every other.
  Per-processor message volume is constant (N³/P), but the traffic crosses the
  network's **bisection**, whose bandwidth scales as P^{2/3} (3-D torus) or less.
  Required time `T_comm ∝ P / P^{2/3} = P^{1/3}` and the message count per node is P−1
  (latency term ∝ P).
* Further the `log N` factor makes work per processor grow as `log P` slowly.
* **Consequence:** `C(P) ∝ P^{1/3}` (bandwidth) or `P` (latency), so Task 12's model
  gives falling efficiency. Real codes use pencil decomposition (2 smaller all-to-alls) and
  topology-aware mapping to soften — not remove — the problem.

## Case C (extra) — Shared-counter / lock contention

A work-queue guarded by one lock or an atomic counter: `T_P = T_compute + k·P·t_lock`.
Critical section time grows linearly in P: scaling stalls irrespective of problem size.

## Why constant-time premise breaks — taxonomy

| Mechanism | Symptom |
|---|---|
| Work not linear in size (extra iterations, log factors) | T_P grows |
| Global collectives / barriers | C(P) ∝ log P or P |
| Bisection-limited communication | C(P) ∝ P^{1/3}…P |
| Contention on shared resources (locks, I/O, memory controller) | serial fraction α(P) ↑ |
| Load imbalance growing with P (stragglers, jitter) | T_P = max over P tasks ↑ |
