# Task 04 — Asymptotic Analysis of Parallel Efficiency

## 1. Gustafson efficiency

```
E_G(P) = S_G(P)/P = [P − α(P−1)]/P = 1 − α + α/P
```

**Limit.**

```
lim_{P→∞} E_G(P) = lim (1 − α + α/P) = 1 − α          (since α/P → 0)
```

*Proof.* For any ε > 0 choose `P > α/ε`; then `|E_G(P) − (1−α)| = α/P < ε`. ∎

Properties:
* `E_G` decreases monotonically in P (dE/dP = −α/P² < 0) but is **bounded below by 1 − α > 0**.
* Example α = 0.04: E → 0.96; P = 16: 0.9625; P = 16384: 0.960002.
* Equivalent to `S_G(P) ~ (1−α)·P` — asymptotically linear speedup.

## 2. Amdahl efficiency

```
E_A(P) = S_A(P)/P = 1/(P·s + (1 − s))
```

**Limit.** Denominator → ∞ for any s > 0, therefore

```
lim_{P→∞} E_A(P) = 0,      with   E_A(P) ≈ 1/(s·P)   for P ≫ 1/s
```

*Proof.* Given ε, take `P > (1/ε − (1−s))/s`; then `E_A < ε`. ∎

For s = 0 the limit is 1 (ideal).

## 3. Comparison (same numeric α = s = 0.04)

| P | E_Gustafson | E_Amdahl |
|---:|---:|---:|
| 16 | 0.9625 | 0.6250 |
| 64 | 0.9606 | 0.2841 |
| 256 | 0.9602 | 0.0897 |
| 1024 | 0.9600 | 0.0239 |
| 16384 | 0.9600 | 0.00152 |

(Amdahl: `E = 1/(0.04P + 0.96)`; P=16 → 1/1.6 = 0.625.)

## 4. Deductions

* Under Amdahl the machine is increasingly **wasted**: with s = 4 %, 1024 cores deliver 25×
  (2.4 % utilisation).
* Under Gustafson a constant fraction `1 − α` of the machine does useful scaled work forever.
* The *only* difference is whether the work grows with P. Efficiency is a property of
  (algorithm, scaling rule), not of the machine alone.
* Caveat: if α itself grows with P (communication, Task 12), `E_G → 0` as well — e.g.
  `α(P) = γ·log P` gives `E ~ 1 − γ log P`, eventually negative ⇒ the model breaks.
