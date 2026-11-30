"""Phase 0 - hardware topology audit + timer noise floor + VERIFY_HASH[PHASE0]."""
import multiprocessing as mp, time
from harness import emit_verify_tag
from labio import *

if __name__ == "__main__":
    start_log("phase0")
    hw = hardware()
    print("Hardware baseline:")
    for k in ("cpu", "p_phys", "p_log", "line", "l1d", "l2", "l3", "python_os"):
        print(f"  {k:10s}: {hw[k]}")
    print(f"mp.cpu_count() = {mp.cpu_count()}")
    n = 2_000_000 if not QUICK else 200_000
    t0 = time.perf_counter_ns()
    for _ in range(n):
        time.perf_counter_ns()
    avg = (time.perf_counter_ns() - t0) / n
    print(f"Average perf_counter_ns() call latency over {n:,} reads: {avg:.2f} ns")
    tag = emit_verify_tag("PHASE0", STUDENT_ID, avg, float(mp.cpu_count()))
    print(tag)
    save("phase0", {"hw": hw, "latency_ns": avg, "tag": tag})
