# Task 08 — Amdahl vs. Gustafson with s = α = 0.08, P = 128

## Amdahl
```
S_A = 1 / (s + (1−s)/P) = 1 / (0.08 + 0.92/128)
    = 1 / (0.08 + 0.00719)  = 1 / 0.08719 = 11.4695
```
(Efficiency 11.4695/128 = 8.96 %. Ceiling 1/s = 12.5.)

## Gustafson
```
S_G = P − α(P−1) = 128 − 0.08·127 = 128 − 10.16 = 117.84
```
(Efficiency 92.06 %.)

## Discrepancy
| Measure | Value |
|---|---|
| Absolute difference | 117.84 − 11.47 = 106.37 |
| Ratio S_G/S_A | 10.27× |
| (S_G − S_A)/S_G | **90.27 %** (Amdahl underestimates relative to Gustafson) |
| (S_G − S_A)/S_A | 927.4 % (Gustafson is 9.27× larger) |

## Divergence with P (same fraction 0.08)

| P | S_Amdahl | S_Gustafson | ratio |
|---:|---:|---:|---:|
| 8 | 5.128 | 7.440 | 1.45 |
| 32 | 9.195 | 29.520 | 3.21 |
| 128 | 11.470 | 117.840 | 10.27 |
| 512 | 12.225 | 471.120 | 38.5 |
| 2048 | 12.430 | 1884.240 | 151.6 |
| 16384 | 12.491 | 15073.360 | 1206.7 |

## Why they diverge
Both curves start together at P = 1 (S = 1). Amdahl's slope vanishes (`dS_A/dP → 0`, asymptote
12.5) because the serial fraction is of a *fixed* total work; Gustafson's slope stays
`1 − α = 0.92`, because the serial fraction is of the *parallel time* of a growing
problem. There is **no cross-over** (S_G ≥ S_A for all P ≥ 1 when α = s); they only
agree at P = 1. They describe different experiments, so "the same 0.08" is not the same
physical overhead (Task 03). Using eq. (1) of Task 03, Gustafson's α = 0.08 at P = 128
corresponds to an Amdahl-frame `s = 0.08/(0.08 + 128·0.92) = 0.000679`.
