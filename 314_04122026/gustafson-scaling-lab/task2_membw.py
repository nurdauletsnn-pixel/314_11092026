"""Task 2 - memory-bandwidth / cache-contention weak scaling (W(p) = p * M1 array('Q') elements, 40 sweeps)."""
import math, os, sys
from array import array
from gsl_common import *

SWEEPS = 40
C = 6364136223846793005


def mem_kernel(worker_id, m, sweeps):
    s = seed_int(worker_id)
    a = array("Q", bytes(8 * m))
    gcd = math.gcd
    for sw in range(sweeps):
        st = m // 4 + ((s >> (sw % 48)) % max(1, m // 2))          # large pseudo-random stride -> cache-hostile
        st = max(1, st)
        while gcd(st, m) != 1:
            st += 1
        st %= m or 1
        if st == 0:
            st = 1
        idx = (s + sw * 7919) % m
        for _ in range(m):
            a[idx] = (a[idx] * C + idx + sw) & MASK64              # read-modify-write
            idx += st
            if idx >= m:
                idx -= m
    return sum(a) & MASK64


def phys_bytes():
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError, OSError):
        pass
    try:                                    # Windows
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        ms = MS()
        ms.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        return int(ms.ullTotalPhys) or (8 << 30)
    except Exception:
        return 8 << 30


def main():
    force = "--force" in sys.argv
    prepare_log("task2", force)
    start = max(20_000, int(8_000_000 * min(1.0, SCALE * 10)))
    units, cal = calibrate(lambda n: mem_kernel(0, n, 2), target(150.0), start)     # units = elements for 2 sweeps
    m1 = max(1000, units * 2 // SWEEPS)
    cap = int(phys_bytes() * 0.45 / (8 * max(PS)))
    cal["M1_uncapped"] = m1
    if m1 > cap:
        m1 = cap
        cal["capped_by_ram"] = True
        print(f"WARNING: M1 capped to {m1:,} elements to keep p=8 below ~45% of RAM; T1 will be < 150 s", flush=True)
    cal["M1"] = m1
    save_calibration("task2", cal)
    print(f"calibration: M1 = {m1:,} elements/worker ({m1 * 8 / 1e6:.0f} MB each)", flush=True)
    ref = Ref()
    for p in PS:
        for trial in (1, 2):
            results, ph, c0, s0, t3 = weak_trial(p, mem_kernel, [(m1, SWEEPS)] * p)
            sums = [r["value"] for r in sorted(results, key=lambda r: r["worker_id"])]
            digest = sha256_hex(p, m1, sums)
            ru_c, ru_p = finish_reduce(ph, t3, c0, s0)
            rec = build_record("task2", "", p, trial, float(p), {"M1": m1, "sweeps": SWEEPS, "footprint_mb": p * m1 * 8 / 1e6},
                               ph, results, digest, {"checksums": sums}, ref, ru_children_delta=ru_c, ru_parent_delta=ru_p)
            append_jsonl("task2", rec)
            print(line(rec), flush=True)
    print("task2 done -> logs/task2.jsonl")


if __name__ == "__main__":
    main()
