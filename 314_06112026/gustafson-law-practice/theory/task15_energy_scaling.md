# Task 15 — Energy and Power Proportionality under Scaled Speedup

## 1. Power model

Each node draws
* `P_idle` when powered but not computing (static power),
* `P_active` (≥ P_idle) when computing; write `ρ = P_idle / P_active ∈ [0,1]`
  (energy-proportional hardware has ρ → 0; typical servers 0.3–0.6).

## 2. Weak-scaling run on P nodes (wall-clock T, serial fraction α = s, p = 1 − α)

* Serial phase, duration `sT`: 1 node active, P−1 idle
  `E_ser = sT·[P_active + (P−1)·P_idle]`
* Parallel phase, duration `pT`: P nodes active
  `E_par = pT·P·P_active`

```
E_P = E_ser + E_par = T·[ (s + pP)·P_active + s(P−1)·P_idle ]
    = T·[ S(P)·P_active + α(P−1)·P_idle ]                          (1)
```
using `S(P) = s + pP` (Task 02). Term 1 is *useful* energy (S units of work × P_active);
term 2 is the *idle-wait penalty* of the serial section.

## 3. Same wall-clock on 1 node (unscaled problem, 1 unit of work)

```
E_1 = T·P_active                                                   (2)
```

### Total energy ratio
```
E_P / E_1 = S(P) + α(P−1)·ρ                                         (3)
```
P nodes use ≈ S(P) times more energy but complete **S(P) times more work** in the same time.

### Energy per unit of work
```
e_P = E_P / S(P) = T·P_active·[ 1 + α(P−1)ρ / S(P) ]
e_1 = T·P_active
e_P / e_1 = 1 + ρ·α(P−1)/S(P)  →  1 + ρ·α/(1−α)   as P → ∞        (4)
```
The weak-scaled run is **at worst a constant factor `1 + ρα/(1−α)` less energy-efficient**
per unit of work than a single busy node; with energy-proportional nodes (ρ→0) it is equal.

Example α = 0.04, ρ = 0.4:

| P | S | E_P/E_1 | e_P/e_1 |
|---:|---:|---:|---:|
| 16 | 15.4 | 15.64 | 1.0156 |
| 1024 | 983.08 | 999.4 | 1.0167 |
| asymptote | | | 1.0167 |

## 4. If the single core must do the *whole scaled problem*

Run time `S(P)·T`, energy `E_1' = S·T·P_active`. Then
```
E_P − E_1' = T·α(P−1)·P_idle  ≥ 0
```
Same dynamic energy; parallel pays only the static energy of the idle nodes during the serial
phase, but finishes `S(P)` times sooner (energy–delay product improves by ≈ S).

## 5. Observations

* Under strong scaling (Amdahl) the idle term is much larger: P−1 nodes idle for the whole
  serial share of a **fixed** problem, so energy per unit work grows linearly in P.
* Reducing α (overlap I/O, parallel setup) and using power gating / DVFS in serial phases
  (ρ↓) both reduce the penalty linearly.
* Power-proportionality metric: `PP = (E_useful) / E_P = S·P_active / (S·P_active + α(P−1)P_idle)`.
