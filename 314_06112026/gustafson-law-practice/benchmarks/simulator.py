#!/usr/bin/env python3
"""Task 21 - Amdahl vs. Gustafson parametric speedup simulator.

Usage examples
--------------
  python simulator.py                                  # defaults -> CSV + plots
  python simulator.py --alphas 0.01 0.05 0.2 --pmax 4096
  python simulator.py --table 0.04 16 64 256 1024      # print a table for one alpha

Constraints (from the task sheet): 1 <= P <= 65536, 0.001 <= alpha <= 0.20.
Outputs:   results/simulator_output.csv   and   plots/amdahl_vs_gustafson.png/.pdf
"""
import argparse, csv, os, sys
import numpy as np

P_MIN, P_MAX = 1, 65536
A_MIN, A_MAX = 0.001, 0.20


def amdahl(P, s):
    """Strong scaling: S = 1 / (s + (1-s)/P)."""
    return 1.0 / (s + (1.0 - s) / P)


def gustafson(P, alpha):
    """Weak scaling: S = P - alpha (P-1)."""
    return P - alpha * (P - 1.0)


def efficiency(S, P):
    return S / P


def validate(ps, alphas):
    if np.any(ps < P_MIN) or np.any(ps > P_MAX):
        sys.exit(f"P must be within [{P_MIN}, {P_MAX}]")
    if np.any(alphas < A_MIN) or np.any(alphas > A_MAX):
        sys.exit(f"alpha must be within [{A_MIN}, {A_MAX}]")


def run(ps, alphas, csv_path):
    rows = []
    for a in alphas:
        for P in ps:
            sa, sg = amdahl(P, a), gustafson(P, a)
            rows.append([int(P), a, sa, sg, efficiency(sa, P), efficiency(sg, P)])
    os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["P", "alpha", "amdahl_speedup", "gustafson_speedup",
                    "amdahl_efficiency", "gustafson_efficiency"])
        w.writerows(rows)
    return rows


def plot(ps, alphas, out_base):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(17, 5))
    cmap = plt.get_cmap("viridis")
    for i, a in enumerate(alphas):
        c = cmap(i / max(1, len(alphas) - 1))
        ax[0].loglog(ps, amdahl(ps, a), "--", color=c, label=f"Amdahl s={a:g}")
        ax[0].loglog(ps, gustafson(ps, a), "-", color=c, label=f"Gustafson α={a:g}")
        ax[1].semilogx(ps, efficiency(amdahl(ps, a), ps), "--", color=c)
        ax[1].semilogx(ps, efficiency(gustafson(ps, a), ps), "-", color=c)
        ax[2].semilogx(ps, gustafson(ps, a) / amdahl(ps, a), "-", color=c, label=f"α=s={a:g}")
    ax[0].loglog(ps, ps, "k:", label="ideal S=P")
    ax[0].set(xlabel="processors P", ylabel="speedup S(P)",
              title="Strong (dashed) vs weak (solid) scaling")
    ax[0].legend(fontsize=6, ncol=2)
    ax[1].set(xlabel="processors P", ylabel="efficiency E = S/P", ylim=(0, 1.02),
              title="Parallel efficiency")
    ax[2].loglog(); ax[2].set(xlabel="processors P", ylabel="S_Gustafson / S_Amdahl",
                              title="Model divergence"); ax[2].legend(fontsize=7)
    for a_ in ax:
        a_.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_base) or ".", exist_ok=True)
    fig.savefig(out_base + ".png", dpi=200)
    fig.savefig(out_base + ".pdf")
    plt.close(fig)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pmin", type=int, default=1)
    ap.add_argument("--pmax", type=int, default=65536)
    ap.add_argument("--points", type=int, default=200, help="log-spaced P samples")
    ap.add_argument("--alphas", type=float, nargs="+", default=[0.001, 0.01, 0.04, 0.08, 0.20])
    ap.add_argument("--csv", default=os.path.join(here, "simulator_output.csv"))
    ap.add_argument("--plot", default=os.path.join(root, "plots", "amdahl_vs_gustafson"))
    ap.add_argument("--no-plot", action="store_true")
    ap.add_argument("--table", nargs="+", metavar=("ALPHA", "P"),
                    help="print table: first value alpha, then P values")
    args = ap.parse_args()

    if args.table:
        a = float(args.table[0]); Ps = np.array([int(x) for x in args.table[1:]], dtype=float)
        validate(Ps, np.array([a]))
        print(f"{'P':>8} {'S_Gust':>12} {'E_Gust':>10} {'S_Amdahl':>10} {'E_Amdahl':>10}")
        for P in Ps:
            g, am = gustafson(P, a), amdahl(P, a)
            print(f"{int(P):>8} {g:>12.4f} {g/P:>10.6f} {am:>10.4f} {am/P:>10.6f}")
        return

    ps = np.unique(np.round(np.logspace(np.log10(args.pmin), np.log10(args.pmax), args.points)))
    alphas = np.array(args.alphas)
    validate(ps, alphas)
    rows = run(ps, alphas, args.csv)
    print(f"wrote {len(rows)} rows -> {args.csv}")
    if not args.no_plot:
        plot(ps, alphas, args.plot)
        print(f"wrote plots -> {args.plot}.png / .pdf")


if __name__ == "__main__":
    main()
