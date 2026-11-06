#!/usr/bin/env python3
"""Task 23 - mean/std per configuration and least-squares extraction of alpha_observed.

Reads  results.csv (raw runs)  and writes
   results_summary.csv   mean / std / std-error of wall time and scaled speedup per P
   fit_result.json       alpha estimates (constrained and unconstrained), R^2

Scaled speedup (Gustafson) for P workers:
     S(P) = T_1(scaled problem) / T_P  with   T_1(scaled) = a1 + P*b1
where a1, b1 are the mean serial / parallel phase times measured with P = 1
(serial work is fixed, parallel work grows with P).

Fits
  (A) constrained model S = P - alpha (P-1):   alpha = sum (P-1)(P-S) / sum (P-1)^2
  (B) free linear regression S = s + p P (polyfit):  alpha_B = 1 - slope, intercept reported
"""
import csv, json, os, sys
from collections import defaultdict
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "results.csv")

runs = defaultdict(list)
with open(src) as f:
    for r in csv.DictReader(f):
        runs[int(r["P"])].append((float(r["total_s"]), float(r["serial_s"]), float(r["parallel_s"])))
Ps = sorted(runs)
if 1 not in runs:
    sys.exit("results.csv must contain P = 1 runs (baseline)")
a1 = np.mean([x[1] for x in runs[1]]); b1 = np.mean([x[2] for x in runs[1]])

rows = []
for P in Ps:
    arr = np.array(runs[P]); n = len(arr)
    mean_t, std_t = arr[:, 0].mean(), arr[:, 0].std(ddof=1) if n > 1 else 0.0
    t1_scaled = a1 + P * b1
    S = t1_scaled / mean_t
    S_se = S * (std_t / mean_t) / np.sqrt(n)
    rows.append(dict(P=P, n_runs=n, mean_total_s=mean_t, std_total_s=std_t,
                     mean_serial_s=arr[:, 1].mean(), mean_parallel_s=arr[:, 2].mean(),
                     scaled_speedup=S, speedup_stderr=S_se, efficiency=S / P))

P_arr = np.array([r["P"] for r in rows], float); S_arr = np.array([r["scaled_speedup"] for r in rows])
d = P_arr - 1.0
alpha_A = float(np.sum(d * (P_arr - S_arr)) / np.sum(d * d)) if np.sum(d * d) > 0 else float("nan")
res = S_arr - (P_arr - alpha_A * d)
dof = max(len(P_arr) - 2, 1)
alpha_A_se = float(np.sqrt(np.sum(res ** 2) / dof / np.sum(d * d))) if np.sum(d * d) > 0 else float("nan")
ss_tot = np.sum((S_arr - S_arr.mean()) ** 2)
r2 = float(1 - np.sum(res ** 2) / ss_tot) if ss_tot > 0 else float("nan")
slope, intercept = np.polyfit(P_arr, S_arr, 1)

serial_frac_expected = (a1 / (a1 + b1))
out = dict(source=os.path.basename(src), baseline_serial_s=float(a1), baseline_parallel_s=float(b1),
           alpha_observed=alpha_A, alpha_stderr=alpha_A_se, r_squared=r2,
           alpha_free_fit=float(1 - slope), free_slope=float(slope), free_intercept=float(intercept),
           alpha_from_phase_timing_P1=float(serial_frac_expected), thread_counts=Ps)
with open(os.path.join(here, "results_summary.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
json.dump(out, open(os.path.join(here, "fit_result.json"), "w"), indent=2)

print(f"{'P':>4} {'n':>2} {'mean T [s]':>11} {'std':>8} {'S(P)':>8} {'±se':>7} {'E':>6}")
for r in rows:
    print(f"{r['P']:>4} {r['n_runs']:>2} {r['mean_total_s']:>11.4f} {r['std_total_s']:>8.4f} "
          f"{r['scaled_speedup']:>8.3f} {r['speedup_stderr']:>7.3f} {r['efficiency']:>6.3f}")
print(f"\nalpha_observed (constrained LS) = {alpha_A:.4f} ± {alpha_A_se:.4f}   R^2 = {r2:.4f}")
print(f"alpha (free linear fit)          = {1 - slope:.4f}   (intercept {intercept:.3f}, slope {slope:.4f})")
print(f"serial share at P=1 from phase timers = {serial_frac_expected:.4f}")
