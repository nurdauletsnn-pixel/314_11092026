"""Task 3 - parallel candidate extraction + centralised serial merge (expanding alpha_p)."""
import hashlib, math, struct, sys
from array import array
from gsl_common import *

KEEP_PER_WORKER = 500_000


def collide_kernel(worker_id, k, mbits):
    prefix = seed_hex(worker_id).encode()
    sha, pk, frm = hashlib.sha256, struct.Struct("<Q").pack, int.from_bytes
    mask = (1 << mbits) - 1
    keys = array("Q")
    for i in range(k):
        v = frm(sha(prefix + pk(i)).digest()[:8], "little")
        if v & mask == 0:                                   # local filter
            keys.append((v >> mbits) & 0xFFFFFFFF)          # 32-bit truncated hash -> cross-worker collisions
    return keys


def serial_merge(results):
    """Single-threaded in the parent: concat, dedup, sort (timsort = merge sort), neighbour cross-correlation."""
    allk = []
    for r in sorted(results, key=lambda r: r["worker_id"]):
        allk.extend(r["value"])
    total = len(allk)
    uniq = set(allk)
    dups = total - len(uniq)
    sk = sorted(uniq)
    corr, close, prev = 0, 0, sk[0] if sk else 0
    for key in sk[1:]:
        corr = (corr + prev * key) & MASK64
        if key - prev < 64:
            close += 1
        prev = key
    digest = sha256_hex(array("Q", sk).tobytes(), (total, dups, corr, close))
    return digest, {"candidates": total, "duplicates": dups, "unique": len(uniq), "xcorr": corr, "close_pairs": close}


def main():
    force = "--force" in sys.argv
    prepare_log("task3", force)
    k1, cal = calibrate(lambda n: collide_kernel(0, n, 4), target(150.0), 100_000)
    keep = min(KEEP_PER_WORKER, max(1, k1 // 8))
    mbits = max(0, round(math.log2(max(1.0, k1 / keep))))
    cal.update({"K1": k1, "mbits": mbits, "expected_keep_per_worker": k1 >> mbits})
    save_calibration("task3", cal)
    print(f"calibration: K1 = {k1:,} candidates/worker, keep ~{k1 >> mbits:,}/worker (mbits={mbits})", flush=True)
    ref = Ref()
    for p in PS:
        for trial in (1, 2):
            results, ph, c0, s0, t3 = weak_trial(p, collide_kernel, [(k1, mbits)] * p)
            digest, summ = serial_merge(results)
            ru_c, ru_p = finish_reduce(ph, t3, c0, s0)
            rec = build_record("task3", "", p, trial, float(p), {"K1": k1, "mbits": mbits}, ph, results, digest, summ, ref,
                               ru_children_delta=ru_c, ru_parent_delta=ru_p)
            append_jsonl("task3", rec)
            print(line(rec), flush=True)
    print("task3 done -> logs/task3.jsonl")


if __name__ == "__main__":
    main()
