"""Task 1 - calibration + GIL (ThreadPoolExecutor) vs process isolation (ProcessPoolExecutor).
Workload: N items of {16 modular exponentiations mod 2^127-1 + a segmented prime sieve with prime-gap scan}.
Sweeps use the sub-workload N/4 (T1 measured on that same sub-workload), as allowed by the assignment."""
import multiprocessing as mp, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from kfl_common import *

SEG = 2048
M127 = (1 << 127) - 1
_SP = None


def small_primes(limit=70000):
    global _SP
    if _SP is None:
        sieve = bytearray([1]) * (limit + 1)
        sieve[0:2] = b"\0\0"
        for i in range(2, int(limit ** 0.5) + 1):
            if sieve[i]:
                sieve[i * i::i] = bytes(len(range(i * i, limit + 1, i)))
        _SP = [i for i in range(limit + 1) if sieve[i]]
    return _SP


def item(i, seed):
    x = ((seed ^ (i * 0x9E3779B97F4A7C15)) % M127) | 2
    for k in range(16):
        x = pow(x, 65537 + 2 * k, M127)
    lo = 1_000_000_000 + i * SEG
    hi = lo + SEG
    seg = bytearray([1]) * SEG
    for q in small_primes():
        if q * q >= hi:
            break
        start = (-lo) % q
        if start < SEG:
            seg[start::q] = bytes((SEG - 1 - start) // q + 1)
    pos = [j for j in range(SEG) if seg[j]]
    gap = max((b - a for a, b in zip(pos, pos[1:])), default=0)
    return len(pos), gap, x


def block(a, b):
    seed = seed_int()
    cnt = gap = acc = 0
    for i in range(a, b):
        c, g, x = item(i, seed)
        cnt += c
        gap = max(gap, g)
        acc = (acc + x) & MASK64
    return cnt, gap, acc


def block_proc(a, b):
    t0 = time.perf_counter_ns()
    r = block(a, b)
    return os.getpid(), time.perf_counter_ns() - t0, r


def block_thread(a, b):
    t0 = time.perf_counter_ns()
    r = block(a, b)
    return threading.get_ident(), time.perf_counter_ns() - t0, r


def combine(parts):
    return (sum(p[0] for p in parts), max(p[1] for p in parts), sum(p[2] for p in parts) & MASK64)


def run(variant, p, n):
    bounds = [(n * w // p, n * (w + 1) // p) for w in range(p)]
    if variant == "serial":
        return [(os.getpid(), 0, block(0, n))]
    if variant == "thread":
        with ThreadPoolExecutor(max_workers=p) as ex:
            return [f.result() for f in [ex.submit(block_thread, a, b) for a, b in bounds]]
    with ProcessPoolExecutor(max_workers=p, mp_context=mp.get_context("spawn")) as ex:
        return [f.result() for f in [ex.submit(block_proc, a, b) for a, b in bounds]]


def main():
    prepare_log("task1", "--force" in sys.argv)
    n_full, cal = calibrate(lambda n: block(0, n), target(780.0), 20)
    n = max(8, n_full // 4)
    cal.update({"N_full_for_T1_target": n_full, "N_sub_used": n, "note": "sweeps use N/4; baseline T1 measured on N/4"})
    save_calibration("task1", cal)
    print(f"calibration: N = {n_full:,} items for T1={target(780):.0f}s; sweeps use N/4 = {n:,} items (T1 ~ {target(195):.0f}s)", flush=True)
    ref, workload = Ref(), f"N={n}"
    plan = [("serial", 1)] * 3 + [(v, p) for v in ("thread", "process") for p in (2, 4, 8) for _ in range(3)]
    trial_no = {}
    for variant, p in plan:
        trial_no[(variant, p)] = trial_no.get((variant, p), 0) + 1
        with Probe() as pr:
            parts = run(variant, p, n)
        digest = sha256_hex(n, combine([x[2] for x in parts]))
        pids = [x[0] for x in parts]
        rec = make_record("task1", variant, p, trial_no[(variant, p)], workload, pr, digest, pids, ref,
                          extra={"N": n, "worker_ns": [x[1] for x in parts], "result": list(combine([x[2] for x in parts]))})
        append_jsonl("task1", rec)
        print(line(rec), flush=True)
    print("task1 done -> logs/task1.jsonl")


if __name__ == "__main__":
    main()
