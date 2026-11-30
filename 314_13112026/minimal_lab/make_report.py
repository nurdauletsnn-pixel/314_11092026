"""Builds lab_report_230103358.md from results/*.json (run after the five task scripts)."""
from labio import *

p0, p1, p2, p3, p4 = (load(f"phase{i}") for i in range(5))
hw = p0["hw"]
L = []
a = L.append
a(f"# CSS314 Lab - Week 11 - Student {STUDENT_ID}\n")
a("## Hardware baseline\n")
a("| key | value |\n|---|---|")
for k in ("cpu", "p_phys", "p_log", "line", "l1d", "l2", "l3", "python_os"):
    a(f"| {k} | {hw[k]} |")
a(f"\nperf_counter_ns latency: {p0['latency_ns']:.1f} ns\n\n{p0['tag']}\n")
a("## Phase 1 - false sharing\n")
a("| stride | bytes | median ms | IQR ms |\n|---|---|---|---|")
for s, v in p1["strides"].items():
    a(f"| {s} | {int(s) * 8} | {v['median_ms']:.1f} | {v['iqr_ms']:.1f} |")
d = p1["drop_stride"]
a(f"\nSharp drop at stride {d} ({d * 8 if d else 'n/a'} B). Reported cache line: {hw['line']} B.\n")
for s, rows in p1["table1b"].items():
    a(f"Karp-Flatt, stride {s}:\n\n| p | T ms | S | E | e(p) |\n|---|---|---|---|---|")
    for r in rows:
        a(f"| {r['p']} | {r['T']:.1f} | {r['S']:.2f} | {r['E']:.2f} | {r['e']:.3f} |")
    a("")
a("Interpretation: with stride 1 e(p) stays large and grows with p, so the loss is not a fixed serial "
  "fraction but coherence traffic (ping-pong of the shared line). With stride 16 e(p) is near zero.\n")
a(p1["tag"] + "\n")
a("## Phase 2 - scaling\n")
a("| p | strong T ms | S | E | weak T ms | E_weak | S_Gustafson |\n|---|---|---|---|---|---|---|")
for s, w in zip(p2["strong"], p2["weak"]):
    a(f"| {s['p']} | {s['T']:.1f} | {s['S']:.2f} | {s['E']:.2f} | {w['T']:.1f} | {w['E']:.2f} | {w['S']:.2f} |")
a(f"\ns = {p2['s']:.4f}; Amdahl S_inf = {p2['s_inf']:.1f}; theoretical S(P_log) = {p2['s_theory']:.2f}; observed = {p2['s_obs']:.2f}.")
if p2["inflection"]:
    i = p2["inflection"]
    a(f"Marginal gain per worker drops from {i['avg_gain_per_core_up_to_phys']:.3f} (<= P_phys) to "
      f"{i['avg_gain_per_extra_thread']:.3f} (SMT threads): {i['drop_pct']:.1f} % lower.")
a("\n" + p2["tag"] + "\n")
a("## Phase 3 - roofline and GEMM\n")
a(f"Bandwidth {p3['bw']:.2f} GB/s, sustained compute {p3['psus']:.4f} GFLOP/s, ridge I* = {p3['ridge']:.5f} FLOP/B.\n")
a(f"| variant | ms | GFLOP/s |\n|---|---|---|\n| V1 naive | {p3['v1'][0]:.1f} | {p3['v1'][1]:.4f} |\n| V2 reordered | {p3['v2'][0]:.1f} | {p3['v2'][1]:.4f} |")
for bs, v in p3["v3"].items():
    a(f"| V3 BS={bs} | {v[0]:.1f} | {v[1]:.4f} |")
a(f"\nBS* = {p3['bs_star']}. Note: CPython is interpreter-bound, so GEMM stays far below the memory roof "
  "(compute-bound regime); tiling gains come mainly from fewer interpreter-level slice operations and better locality.\n")
a(p3["tag"] + "\n")
a("## Phase 4 - scheduling\n")
a("| strategy | wall ms | lambda |\n|---|---|---|")
for k, v in p4["rows"].items():
    a(f"| {k} | {v[0]:.1f} | {v[1]:.3f} |")
for c, v in p4["dyn"].items():
    a(f"| dynamic C={c} | {v[0]:.1f} | {v[1]:.3f} |")
a(f"\nOptimal chunk C* = {p4['cstar']}. Block static is worst because K(i) grows quadratically, so the last block holds most work (large lambda); "
  "cyclic balances it; dynamic balances best but small C pays lock contention and large C re-introduces imbalance.\n")
a(p4["tag"])
(HERE / f"lab_report_{STUDENT_ID}.md").write_text("\n".join(L), encoding="utf-8")
print("wrote", f"lab_report_{STUDENT_ID}.md")
