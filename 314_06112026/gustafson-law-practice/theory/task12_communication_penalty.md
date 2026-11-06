# Task 12 — Communication Overhead Penalty Integration

## 1. Model

Classic Gustafson: `T_P = s + p = 1` (normalised), serial work `s`, per-processor parallel
work `p`. Add a communication/synchronisation term `C(P) ≥ 0` (in the same normalised
units) that is incurred in the parallel run:

```
T_P = s + p + C(P) = 1 + C(P)                              (1)
```

The scaled work done is unchanged (`s + P·p`; communication is not useful work), so:

```
S_C(P) = (s + p·P) / (1 + C(P)) = [P − α(P−1)] / (1 + C(P))      (2)
E_C(P) = S_C(P)/P = [1 − α(P−1)/P] / (1 + C(P))                  (3)
```

Interpretation: communication acts like extra time during which no useful scaled work is done.
Treating it as extra serial-like time, the effective non-useful fraction of the run is
`α_eff(P) = (α + C(P)) / (1 + C(P))` (share of the wall clock not spent in the parallel section).

## 2. Standard communication models

| Pattern | C(P) | Example |
|---|---|---|
| Tree reduction / broadcast | `γ·log₂P` | MPI_Allreduce, residual norm |
| 2-D nearest neighbour in a 3-D problem, constant surface | `γ` (constant) | halo exchange |
| Non-weak-scaled halo (grid kept 2-D ∝ √P) | `γ·√P` | 2-D mesh network diameter, naive 2-D transposes |
| All-to-all with limited bisection | `γ·P` | FFT transpose |

## 3. Asymptotic behaviour

**C = γ log₂P.** `S_C ≈ (1−α)P/(γ log₂ P)` ⇒ `E_C ~ (1−α)/(γ log₂ P) → 0`, slowly.
Example α = 0.04, γ = 0.005 (0.5 % of the compute time per tree level):

| P | C | S_C | E_C |
|---:|---:|---:|---:|
| 64 | 0.030 | 59.7 | 0.933 |
| 1024 | 0.050 | 936.3 | 0.914 |
| 16384 | 0.070 | 14 699 | 0.897 |
| 1 048 576 | 0.100 | 915 121 | 0.873 |

**C = γ√P.** `E_C ~ (1−α)/(γ√P)`: efficiency falls much faster. Efficiency drops to 0.5 when
`1 + C ≈ 2(1−α)`, i.e. `C ≈ 0.92`; for γ = 0.005 this happens at `√P = 184`, `P ≈ 3.4·10⁴`.

**Peak:** since `S_C ≈ (1−α)P/(1+C(P))`, its derivative stays positive for any
sub-linear `C(P)`, so speedup always keeps growing but *efficiency* decays. If `C(P) ∝ P`
speedup saturates at `(1−α)/γ`: Gustafson degenerates into an Amdahl-like ceiling.

## 4. Inverse use (design rule)

Maximum tolerable C for efficiency ≥ E*:  `C_max(P) = (1 − α(P−1)/P)/E* − 1`.
For α = 0.04, E* = 0.9, P → ∞: `C_max = 0.96/0.9 − 1 = 0.0667`, i.e. communication may take at
most 6.7 % of the compute time.

## 5. Extended model with latency–bandwidth (optional)

`C(P) = [t_lat·⌈log₂P⌉ + m·t_byte·f(P)] / T_comp` where `m` is message size and `f(P)` the
volume-per-node function of the pattern; this lets one fit γ from a micro-benchmark
(`ping-pong` / `osu_allreduce`).
