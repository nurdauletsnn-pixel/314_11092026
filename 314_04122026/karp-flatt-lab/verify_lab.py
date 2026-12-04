"""Hash verifier, runtime auditor and ASCII table.   Usage: python verify_lab.py | tee RESULTS.txt  (run_and_push.py does this for you)
Env: KFL_MIN_SECONDS (default 7000 = ~117 min)."""
import json, os, statistics, subprocess, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECT = {"task1": 21, "task2": 12, "task3": 12, "task4": 10}
REQUIRED = ("parent_pid", "worker_pids", "perf_counter_ns_wall", "process_time_ns_parent", "ru_parent", "digest_sha256",
            "timestamp_utc", "p", "trial", "variant", "workload", "tp_s")


def main():
    min_s = float(os.environ.get("KFL_MIN_SECONDS", "7000"))
    ok, total_s, data = True, 0.0, {}

    def check(cond, msg):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + msg)
        ok = ok and cond
        return cond

    for task, n_exp in EXPECT.items():
        path = os.path.join(HERE, "logs", f"{task}.jsonl")
        if not check(os.path.exists(path), f"{task}: logs/{task}.jsonl exists"):
            continue
        recs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        data[task] = recs
        check(len(recs) == n_exp, f"{task}: {len(recs)} records (expected {n_exp})")
        check(all(all(k in r for k in REQUIRED) for r in recs), f"{task}: required telemetry fields present in every record")
        check(all(r["p"] == 1 or r["parent_pid"] not in r["worker_pids"] or r["variant"] == "thread" for r in recs), f"{task}: worker PIDs distinct from parent PID (threads excepted)")
        stamps = [r["timestamp_utc"] for r in recs]
        check(stamps == sorted(stamps), f"{task}: timestamps chronological")
        base = {r["digest_sha256"] for r in recs if r["p"] == 1}
        check(len(base) == 1 and all(r["digest_sha256"] in base for r in recs), f"{task}: every multi-worker output hash matches the p=1 baseline hash")
        total_s += sum(r["tp_s"] for r in recs)
    if "task2" in data and "task3" in data:
        check({r["digest_sha256"] for r in data["task2"]} == {r["digest_sha256"] for r in data["task3"]}, "task3: final grid SHA-256 equals task2 bit-for-bit")
    check(total_s >= min_s, f"total recorded wall-clock {total_s:,.0f}s >= {min_s:,.0f}s ({min_s / 60:.0f} min)")
    try:
        ts = [int(x) for x in subprocess.check_output(["git", "-C", HERE, "log", "--format=%ct", "--", "."], text=True, stderr=subprocess.DEVNULL).split()]
        span = (max(ts) - min(ts)) / 60 if ts else 0
        check(len(ts) >= 5, f"git: {len(ts)} commits touching this folder so far (commit RESULTS.txt afterwards -> need >= 6 in total)")
        check(span >= 0.9 * min_s / 60, f"git: commit span {span:.0f} min (need >= {0.9 * min_s / 60:.0f})")
    except Exception:
        print("WARN  git history not readable here")
    scales = {r["kfl_scale"] for rs in data.values() for r in rs}
    print(f"INFO  workload scale factor(s) used: {sorted(scales)} (1.0 = full run)")

    print()
    hdr = f"{'task':<6}{'variant':<10}{'p':>2} {'T1 (s)':>9} {'Tp (s)':>9} {'S(p)':>7} {'E(p)':>7} {'e(p) KF':>9}"
    print(hdr)
    print("-" * len(hdr))
    for task, recs in data.items():
        for workload in sorted({r["workload"] for r in recs}):
            sub = [r for r in recs if r["workload"] == workload]
            t1 = statistics.mean(r["tp_s"] for r in sub if r["p"] == 1)
            for variant in sorted({r["variant"] for r in sub if r["p"] > 1}, key=lambda v: v):
                for p in (2, 4, 8):
                    rows = [r for r in sub if r["variant"] == variant and r["p"] == p]
                    if not rows:
                        continue
                    tp = statistics.mean(r["tp_s"] for r in rows)
                    s = t1 / tp
                    print(f"{task:<6}{variant:<10}{p:>2} {t1:>9.2f} {tp:>9.2f} {s:>7.2f} {s / p:>7.3f} {(p * tp - t1) / (t1 * (p - 1)):>9.4f}")
        print()
    print("RESULT:", "ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
