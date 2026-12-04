"""Integrity auditor + ASCII results table.   Usage: python3 verify_gustafson.py | tee RESULTS.txt
Options: --min-seconds N  (default 5700 = 95 min; lower it ONLY for smoke tests)"""
import json, os, statistics, subprocess, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECT = {"task1": (4 * 3, {""}), "task2": (4 * 2, {""}), "task3": (4 * 2, {""}), "task4": (4 * 2, {"ipc", "shm"})}
REQUIRED = ("parent_pid", "worker_pids", "t_setup_s", "t_parallel_s", "t_reduce_s", "tp_s", "alpha_p", "e_weak",
            "s_scaled", "ru_workers", "digest_sha256", "timestamp_utc", "p", "trial", "w_ratio")
PS = (1, 2, 4, 8)


def main():
    min_s = float(os.environ.get("GSL_MIN_SECONDS", "5700"))
    if "--min-seconds" in sys.argv:
        min_s = float(sys.argv[sys.argv.index("--min-seconds") + 1])
    ok, total_s, data = True, 0.0, {}

    def check(cond, msg):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + msg)
        ok = ok and cond
        return cond

    for task, (n_expected, variants) in EXPECT.items():
        path = os.path.join(HERE, "logs", f"{task}.jsonl")
        if not check(os.path.exists(path), f"{task}: logs/{task}.jsonl exists"):
            continue
        recs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        data[task] = recs
        check(len(recs) == n_expected, f"{task}: {len(recs)} records (expected {n_expected})")
        check(all(all(k in r for k in REQUIRED) for r in recs), f"{task}: every record has the required telemetry fields")
        check(all(r["worker_pids"] and r["parent_pid"] not in r["worker_pids"] for r in recs), f"{task}: worker PIDs recorded and distinct from parent PID")
        check({r["variant"] for r in recs} == variants and {r["p"] for r in recs} == set(PS), f"{task}: all p in {PS} and variants {sorted(variants)} present")
        stamps = [r["timestamp_utc"] for r in recs]
        check(stamps == sorted(stamps), f"{task}: timestamps strictly chronological")
        by = defaultdict(set)
        for r in recs:
            by[(r["variant"], r["p"])].add(r["digest_sha256"])
        check(all(len(v) == 1 for v in by.values()), f"{task}: digest identical across repeated trials of the same (variant, p)")
        total_s += sum(r["tp_s"] for r in recs)
    if "task4" in data:
        d = defaultdict(dict)
        for r in data["task4"]:
            d[r["p"]][r["variant"]] = r["digest_sha256"]
        check(all(len(v) == 2 and v["ipc"] == v["shm"] for v in d.values()), "task4: IPC and SharedMemory output hashes are identical for every p")
    check(total_s >= min_s, f"cumulative recorded execution {total_s:,.0f}s >= {min_s:,.0f}s ({min_s / 60:.0f} min)")
    try:
        ts = [int(x) for x in subprocess.check_output(["git", "-C", HERE, "log", "--format=%ct", "--", "."], text=True, stderr=subprocess.DEVNULL).split()]
        span = (max(ts) - min(ts)) / 60 if ts else 0
        check(len(ts) >= 5, f"git: {len(ts)} commits touching this folder so far (commit RESULTS.txt afterwards -> need >= 6 in total)")
        check(span >= 95 or min_s < 5700, f"git: commit span {span:.0f} min (need >= 95)")
    except Exception:
        print("WARN  git history not readable here (run inside the git repo)")

    print()
    hdr = f"{'task':<6}{'variant':<8}{'p':>2} {'W(p)/W1':>8} {'Tp (s)':>10} {'alpha_p':>9} {'E_weak':>8} {'S_scaled':>9} {'S_ideal':>8}"
    print(hdr)
    print("-" * len(hdr))
    for task, recs in data.items():
        for variant in sorted({r["variant"] for r in recs}):
            sub = [r for r in recs if r["variant"] == variant]
            t1 = statistics.mean(r["tp_s"] for r in sub if r["p"] == 1)
            for p in PS:
                rows = [r for r in sub if r["p"] == p]
                if not rows:
                    continue
                tp = statistics.mean(r["tp_s"] for r in rows)
                al = statistics.mean(r["alpha_p"] for r in rows)
                print(f"{task:<6}{variant or '-':<8}{p:>2} {statistics.mean(r['w_ratio'] for r in rows):>8.2f} {tp:>10.2f} {al:>9.4f} {t1 / tp:>8.3f} {p - al * (p - 1):>9.3f} {p:>8}")
        print()
    print("RESULT:", "ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
