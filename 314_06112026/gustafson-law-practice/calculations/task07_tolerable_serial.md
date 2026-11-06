# Task 07 — Maximum Tolerable Serial Overhead

Given `P = 8192`, requirement `S(P) ≥ 7500`.

## Derivation
```
S(P) = P − α(P − 1) ≥ S_req
⇔  α(P − 1) ≤ P − S_req
⇔  α ≤ (P − S_req)/(P − 1)
```
(P − 1 > 0, so the inequality direction is preserved.)

## Numbers
```
α_max = (8192 − 7500)/(8192 − 1) = 692/8191 = 0.0844829…
```
**α_max ≈ 0.08448 (8.45 %)**.

## Check
`S = 8192 − 0.0844829·8191 = 8192 − 692.0000 = 7500.0` ✓
Corresponding efficiency: `E = 7500/8192 = 0.9155` (91.55 %).

Interpretation: in general `α_max = (P − S_req)/(P − 1) = (1 − E_req)·P/(P − 1) ≈ 1 − E_req`, so
a required efficiency of 91.55 % tolerates a serial share of 8.45 % of the *parallel*
runtime ≈ the machine idle ratio.
