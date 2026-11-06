#!/usr/bin/env python3
"""Task 24 - publication-quality plots: ideal, Gustafson fit, measured points (std-error bars), Amdahl.

Needs results_summary.csv and fit_result.json (run fit_gustafson.py first).
Output: plots/scaling_comparison.png (300 dpi) and plots/scaling_comparison.pdf (vector).
"""
import csv, json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
fit = json.load(open(os.path.join(here, "fit_result.json")))
rows = list(csv.DictReader(open(os.path.join(here, "results_summary.csv"))))
P = np.array([int(r["P"]) for r in rows], float)
S = np.array([float(r["scaled_speedup"]) for r in rows])
SE = np.array([float(r["speedup_stderr"]) for r in rows])
a = min(max(fit["alpha_observed"], 0.0), 1.0)

pp = np.linspace(1, max(P) * 1.05, 400)
gus = pp - a * (pp - 1)
amd = 1 / (a + (1 - a) / pp)

plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3})
fig, ax = plt.subplots(1, 2, figsize=(12, 4.8))
ax[0].plot(pp, pp, "k:", lw=1.5, label="ideal linear speedup  S = P")
ax[0].plot(pp, gus, "-", color="tab:blue", lw=2, label=f"Gustafson fit  (α = {fit['alpha_observed']:.3f})")
ax[0].plot(pp, amd, "--", color="tab:red", lw=2, label=f"Amdahl, same fraction  s = {fit['alpha_observed']:.3f}")
ax[0].errorbar(P, S, yerr=SE, fmt="o", color="tab:green", capsize=4, ms=6, label="measured (mean ± s.e., n runs)")
ax[0].set(xlabel="worker processes P", ylabel="scaled speedup S(P)", title="Weak-scaling speedup")
ax[0].legend(fontsize=8)

ax[1].plot(pp, gus / pp, "-", color="tab:blue", lw=2, label="Gustafson fit")
ax[1].plot(pp, amd / pp, "--", color="tab:red", lw=2, label="Amdahl (same fraction)")
ax[1].errorbar(P, S / P, yerr=SE / P, fmt="o", color="tab:green", capsize=4, label="measured")
ax[1].axhline(1.0, color="k", ls=":")
ax[1].set(xlabel="worker processes P", ylabel="parallel efficiency S/P", ylim=(0, 1.15),
          title="Parallel efficiency")
ax[1].legend(fontsize=8)
fig.suptitle(f"Empirical weak scaling vs. theory — α_observed = {fit['alpha_observed']:.4f} "
             f"± {fit['alpha_stderr']:.4f}, R² = {fit['r_squared']:.3f}", fontsize=11)
fig.tight_layout()
os.makedirs(os.path.join(root, "plots"), exist_ok=True)
base = os.path.join(root, "plots", "scaling_comparison")
fig.savefig(base + ".png", dpi=300); fig.savefig(base + ".pdf")
print("wrote", base + ".png /.pdf")
