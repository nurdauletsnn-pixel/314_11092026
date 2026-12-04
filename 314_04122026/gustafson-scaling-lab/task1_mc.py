"""Task 1 - calibration + embarrassingly parallel quasi-Monte Carlo weak scaling (W(p) = p * N1)."""
import math, sys
from gsl_common import *

ALPHAS = [math.sqrt(q) % 1.0 for q in (2, 3, 5, 7)]          # Kronecker (additive-recurrence) low-discrepancy sequence
EXACT = (0.5 * math.sqrt(math.pi) * math.erf(1.0)) ** 4       # integral of exp(-|x|^2) over [0,1]^4


def mc_kernel(worker_id, n, first_index):
    s = seed_int(worker_id)
    s1, s2, s3, s4 = [((s >> (16 * i)) & 0xFFFF) / 65536.0 for i in range(4)]     # per-worker random shift
    a1, a2, a3, a4 = ALPHAS
    exp = math.exp
    acc = 0.0
    for k in range(first_index, first_index + n):
        x1 = (s1 + k * a1) % 1.0
        x2 = (s2 + k * a2) % 1.0
        x3 = (s3 + k * a3) % 1.0
        x4 = (s4 + k * a4) % 1.0
        acc += exp(-(x1 * x1 + x2 * x2 + x3 * x3 + x4 * x4))
    return acc


def main():
    force = "--force" in sys.argv
    prepare_log("task1", force)
    n1, cal = calibrate(lambda n: mc_kernel(0, n, 0), target(195.0), 200_000)
    cal["N1"] = n1
    save_calibration("task1", cal)
    print(f"calibration: N1 = {n1:,} samples/worker (target T1 = {target(195.0):.0f}s; probe rate {cal['rate_units_per_s']:.3e}/s)", flush=True)
    ref = Ref()
    for p in PS:
        for trial in (1, 2, 3):
            n_total = p * n1
            results, ph, c0, s0, t3 = weak_trial(p, mc_kernel, [(n1, w * n1) for w in range(p)])
            parts = [r["value"] for r in sorted(results, key=lambda r: r["worker_id"])]
            est = sum(parts) / n_total
            digest = sha256_hex(p, n1, [repr(x) for x in parts])
            ru_c, ru_p = finish_reduce(ph, t3, c0, s0)
            rec = build_record("task1", "", p, trial, float(p), {"N1": n1, "N_total": n_total}, ph, results, digest,
                               {"estimate": est, "exact": EXACT, "abs_error": abs(est - EXACT)}, ref,
                               ru_children_delta=ru_c, ru_parent_delta=ru_p)
            append_jsonl("task1", rec)
            print(line(rec), flush=True)
    print("task1 done -> logs/task1.jsonl  (now: git add logs/task1.jsonl && git commit)")


if __name__ == "__main__":
    main()
