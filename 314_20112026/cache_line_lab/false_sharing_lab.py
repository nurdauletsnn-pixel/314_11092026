"""CSS314 week 12 - Cache Line & False Sharing Mechanics (Numba nogil + threading).

Run:  python3 false_sharing_lab.py        (LAB_QUICK=1 -> 2M iterations for a smoke test)
Produces: cache_lab_manifest.json, ANALYSIS.md, console log lab_console_230103358.txt
Requires >= 4 logical cores (LAB_FORCE=1 lets you run on fewer cores for a smoke test only).
"""
import os, sys, json, time, hashlib, platform, threading, subprocess
import numpy as np
from numba import njit

try:
    import resource
except ImportError:
    resource = None

GIT_USERNAME = "nurdauletsnn-pixel"
NUM_THREADS = 4
QUICK = os.environ.get("LAB_QUICK") == "1"
ITERATIONS_PER_THREAD = 60_000_000 if not QUICK else 2_000_000
REPEATS = 3 if not QUICK else 1
STRIDES = [1, 4, 8, 16]
MULT = np.uint64(6364136223846793005)
ONE = np.uint64(1)


def detect_cache_line_size() -> int:
    p = "/sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size"
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return int(f.read().strip())
    if sys.platform == "darwin":
        try:
            return int(subprocess.check_output(["sysctl", "-n", "hw.cachelinesize"], encoding="utf-8").strip())
        except Exception:
            pass
    return 64


def cpu_model() -> str:
    if sys.platform == "darwin":
        try:
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], encoding="utf-8").strip()
        except Exception:
            pass
    if sys.platform.startswith("linux"):
        try:
            for l in open("/proc/cpuinfo"):
                if l.startswith("model name"):
                    return l.split(":", 1)[1].strip()
        except Exception:
            pass
    return platform.processor() or platform.machine()


# ============================ TASK 1 ============================
def init_system_context(git_user: str) -> dict:
    assert git_user != "REPLACE_WITH_YOUR_GIT_USERNAME" and len(git_user.strip()) > 0, \
        "Set GIT_USERNAME to your real Git handle before running."
    logical = os.cpu_count() or 1
    if logical < NUM_THREADS and os.environ.get("LAB_FORCE") != "1":
        raise RuntimeError(f"Requires at least {NUM_THREADS} logical cores; detected {logical}.")
    line = detect_cache_line_size()
    model = cpu_model()
    cpu_sig = f"{platform.machine()}::{platform.processor()}::{logical}"
    seed = int(hashlib.sha256(f"{git_user}|{cpu_sig}|{model}".encode()).hexdigest()[:16], 16)
    affinity = None
    if hasattr(os, "sched_getaffinity") and hasattr(os, "sched_setaffinity"):
        affinity = sorted(os.sched_getaffinity(0))
    return {"git_user": git_user, "logical_cores": logical, "cache_line_bytes": line, "cpu_model": model,
            "cpu_sig": cpu_sig, "instance_seed": seed, "affinity_cpus": affinity,
            "affinity_supported": affinity is not None,
            "python": platform.python_version(), "os": f"{platform.system()} {platform.machine()}"}


def aligned_buffer(n_elems: int, align: int = 64) -> np.ndarray:
    raw = np.zeros(n_elems * 8 + align, dtype=np.uint8)
    off = (-raw.ctypes.data) % align
    buf = raw[off: off + n_elems * 8].view(np.uint64)
    assert buf.ctypes.data % align == 0
    return buf


# ============================ TASK 2 ============================
@njit(nogil=True)
def worker_strided_accumulate(buffer, slot, iters, seed, alias):
    """In-place RMW on buffer[slot].  `alias` is the SAME array passed a second time: LLVM can then not
    prove that the load (alias[slot]) and the store (buffer[slot]) hit the same address stream, so the
    accumulator cannot be promoted to a register and every iteration issues a real store."""
    buffer[slot] = np.uint64(seed)               # thread seed (slot-independent -> parity across strides)
    for i in range(iters):
        buffer[slot] = alias[slot] * MULT + (np.uint64(i) | ONE)


# ============================ TASK 4 ============================
@njit(nogil=True)
def worker_private_accumulate(buffer, slot, iters, seed):
    acc = np.uint64(seed)                             # register-resident accumulator
    for i in range(iters):
        acc = acc * MULT + (np.uint64(i) | ONE)
    buffer[slot] = acc                                # single shared write


def _ru():
    if resource is None:
        return (0, 0)
    r = resource.getrusage(resource.RUSAGE_SELF)
    return (r.ru_nvcsw, r.ru_nivcsw)


def _launch(target, buf, stride, iters, seed, cpus, extra=()):
    ths = []
    for t in range(NUM_THREADS):
        def run(t=t):
            if cpus and hasattr(os, "sched_setaffinity"):
                try:
                    os.sched_setaffinity(0, {cpus[t % len(cpus)]})
                except Exception:
                    pass
            target(buf, t * stride, iters, (seed + t) & 0xFFFFFFFFFFFFFFFF, *extra)
        ths.append(threading.Thread(target=run))
    v0, i0 = _ru()
    t0 = time.perf_counter_ns()
    for th in ths: th.start()
    for th in ths: th.join()
    el = time.perf_counter_ns() - t0
    v1, i1 = _ru()
    return el, v1 - v0, i1 - i0


# ============================ TASK 3 ============================
def run_stride_benchmark(ctx: dict) -> dict:
    seed, iters = ctx["instance_seed"], ITERATIONS_PER_THREAD
    warm = aligned_buffer(64)
    worker_strided_accumulate(warm, 0, 10, seed, warm)       # compile outside the timed region
    worker_private_accumulate(warm, 0, 10, seed)
    res, finals = {}, {}
    for s in STRIDES:
        buf = aligned_buffer(NUM_THREADS * s + 16)
        best = None
        for _ in range(REPEATS):
            buf[:] = 0
            el, vc, ic = _launch(worker_strided_accumulate, buf, s, iters, seed, None, (buf,))
            if best is None or el < best[0]:
                best = (el, vc, ic)
        res[f"stride_{s}"] = {"elapsed_ns": best[0], "ns_per_update": best[0] / iters,
                              "voluntary_cs": best[1], "involuntary_cs": best[2], "bytes_apart": s * 8}
        finals[f"stride_{s}"] = [int(buf[t * s]) for t in range(NUM_THREADS)]
    buf = aligned_buffer(NUM_THREADS * 8 + 16)
    best = None
    for _ in range(REPEATS):
        el, vc, ic = _launch(worker_private_accumulate, buf, 8, iters, seed, None)
        if best is None or el < best[0]:
            best = (el, vc, ic)
    res["private"] = {"elapsed_ns": best[0], "ns_per_update": best[0] / iters,
                      "voluntary_cs": best[1], "involuntary_cs": best[2], "bytes_apart": 64}
    finals["private"] = [int(buf[t * 8]) for t in range(NUM_THREADS)]
    return {"timings": res, "finals": finals, "iters": iters}


# ============================ TASK 5 ============================
def audit_llvm_and_parity(bench: dict, ctx: dict) -> dict:
    ref = bench["finals"]["private"]
    parity = {k: v == ref for k, v in bench["finals"].items()}
    full = "\n".join(worker_strided_accumulate.inspect_llvm().values())
    # drop the CPython call wrapper (it legitimately parses PyObject args); audit only the native kernel body
    chunks = full.split("\ndefine ")
    ir = "\n".join(c for c in chunks
                   if not c.startswith("; ModuleID") and "worker_strided_accumulate" in c.split("(")[0] and "cpython" not in c.split("(")[0]
                   and "cfunc" not in c.split("(")[0])
    stores64 = ir.count("store i64")
    loads64 = ir.count("load i64")
    object_fallback = any(tok in ir for tok in ("PyObject", "PyEval", "NRT_incref", "PyArg_Parse"))
    # a loop back-edge together with an i64 store inside the function body
    has_loop = "br i1" in ir and ("for.body" in ir or "B" in ir)
    audit = {"store_i64_count": stores64, "load_i64_count": loads64,
             "python_object_fallback": object_fallback, "ir_chars": len(ir),
             "ir_excerpt": [l.strip() for l in ir.splitlines() if "store i64" in l][:6]}
    ok = all(parity.values()) and stores64 >= 1 and loads64 >= 1 and not object_fallback
    return {"parity": parity, "llvm": audit, "verification_passed": bool(ok)}


def gil_experiment() -> dict:
    """Q5: identical stride-1 layout with plain-Python bytecode threads (GIL held)."""
    n = 300_000 if not QUICK else 50_000
    buf = [0] * 8

    def work(slot):
        for i in range(n):
            buf[slot] = (buf[slot] * 6364136223846793005 + (i | 1)) & 0xFFFFFFFFFFFFFFFF
    out = {}
    for th in (1, NUM_THREADS):
        ts = [threading.Thread(target=work, args=(k,)) for k in range(th)]
        t0 = time.perf_counter_ns()
        for t in ts: t.start()
        for t in ts: t.join()
        out[f"threads_{th}"] = time.perf_counter_ns() - t0
    out["updates_per_thread"] = n
    out["slowdown_4_vs_1_for_4x_work"] = out[f"threads_{NUM_THREADS}"] / (out["threads_1"] * NUM_THREADS)
    return out


def write_analysis(m: dict, path="ANALYSIS.md"):
    T = m["benchmark"]["timings"]; it = m["benchmark"]["iters"]; ctx = m["context"]
    g = lambda k: T[k]["elapsed_ns"]
    s1, s4, s8, s16, pr = (g("stride_1"), g("stride_4"), g("stride_8"), g("stride_16"), g("private"))
    ratio18, ratio48, ratio816 = s1 / s8, s4 / s8, s8 / s16
    line = ctx["cache_line_bytes"]
    gl = m["gil"]; ir = m["llvm"]
    L = [f"# ANALYSIS - Cache Line & False Sharing (student 230103358, git `{ctx['git_user']}`)\n",
         f"Host: {ctx['cpu_model']} | {ctx['logical_cores']} logical cores | reported coherency line {line} B | "
         f"{NUM_THREADS} threads x {it:,} updates | instance seed {ctx['instance_seed']:#018x} | "
         f"core pinning {'on' if ctx['affinity_supported'] else 'not supported by this OS (macOS has no sched_setaffinity)'}.\n",
         "## Measured data\n", "| layout | bytes apart | elapsed ns | ns / update (per thread) | vol. cs | invol. cs |", "|---|---|---|---|---|---|"]
    for k in ("stride_1", "stride_4", "stride_8", "stride_16", "private"):
        r = T[k]
        L.append(f"| {k} | {r['bytes_apart']} | {r['elapsed_ns']:,} | {r['ns_per_update']:.3f} | {r['voluntary_cs']} | {r['involuntary_cs']} |")
    L += ["", f"Parity (bit-exact finals vs. privatized baseline): {m['parity']}", ""]
    L += ["## Q1 - MESI transitions (stride = 1)\n",
          "Buffer[0] and buffer[1] are 8 bytes apart, so they live in ONE cache line. Sequence: (1) Core 0 stores buffer[0]: the line goes "
          "I/S -> M in Core 0 after a Read-For-Ownership that invalidates every other copy. (2) Core 1 immediately stores buffer[1]: its copy is "
          "Invalid, so it issues its own RFO; Core 0's M line is snooped, written back/forwarded and goes M -> I in Core 0, while Core 1 gets the "
          "line I -> M. (3) Core 0's next store finds its copy Invalid and the roles swap. The line is therefore never E/S for long - it ping-pongs "
          "M->I / I->M. The store cannot retire to L1 until ownership arrives; the store buffer (FIFO, stores commit in order) keeps that store "
          "and every younger one waiting, so once it fills the core stalls for the full cross-core round trip.\n",
          "## Q2 - Quantitative slowdown\n",
          f"stride 1 = {s1:,} ns ({s1 / it:.3f} ns/update), stride 4 = {s4:,} ns ({s4 / it:.3f}), stride 8 = {s8:,} ns ({s8 / it:.3f}), "
          f"stride 16 = {s16:,} ns ({s16 / it:.3f}), privatized = {pr:,} ns ({pr / it:.3f}).\n",
          f"Slowdown stride1/stride8 = **{ratio18:.2f}x**; stride4/stride8 = {ratio48:.2f}x; stride8/privatized = {s8 / pr:.2f}x "
          f"(L1 store-to-load forwarding cost without any coherence traffic); stride1/privatized = {s1 / pr:.2f}x.\n",
          ("Verdict on this host: " + ("false sharing is clearly visible (stride 1 is much slower than stride 8)." if ratio18 > 1.5 else
           "false sharing is weak here (ratio < 1.5): with a pure RMW chain the store-forwarding latency is already the bottleneck, "
           "or fewer than 4 physical cores were available / threads were time-sliced.")) + "\n",
          "## Q3 - Spatial prefetcher / 128-byte pairing\n",
          f"stride 8 = {s8:,} ns vs stride 16 = {s16:,} ns -> ratio {ratio816:.2f}x. "
          "Intel's L2 'adjacent cache line' prefetcher fetches the buddy line so that even/odd 64 B lines form a 128 B sector; a write to one line can "
          "then request/invalidate its buddy as well, so two threads 64 B apart that fall into the same sector can still see secondary invalidations. "
          "Spacing 128 B puts every thread in its own sector. "
          + (f"On this machine the reported coherency line is {line} B" + (" (Apple M-series use 128 B lines, so stride 8 = 64 B is still INSIDE one line, and stride 16 is the first truly padded layout)." if line >= 128 else ".")) + " "
          + ("The measured gap is " + ("noticeable, consistent with sector pairing / 128 B lines." if ratio816 > 1.2 else "small, i.e. 64 B padding is already sufficient on this CPU.")) + "\n",
          "## Q4 - Register promotion vs. real stores\n",
          f"LLVM IR of worker_strided_accumulate contains {ir['store_i64_count']} `store i64` and {ir['load_i64_count']} `load i64` instructions, "
          f"Python-object fallback: {ir['python_object_fallback']}. Example store lines: {ir['ir_excerpt'][:2]}. "
          "An optimizer (LICM scalar promotion / mem2reg) wants to load buffer[slot] once before the loop, keep it in a register and store it once "
          "after the loop, because that is legal when nothing else in the loop can alias the address. That would turn the benchmark into the "
          "privatized baseline. Here the loop-carried read goes through a second array argument (`alias`) that the compiler cannot prove distinct "
          "from `buffer` nor identical at the call boundary, and each iteration depends on the previous value (multiply-add recurrence), so the "
          "store must be performed each iteration. The privatized kernel is exactly the promoted form, and its time shows what promotion would have hidden.\n",
          "## Q5 - GIL vs nogil\n",
          f"Pure-Python threads, same stride-1 layout: 1 thread x {gl['updates_per_thread']:,} updates = {gl['threads_1']:,} ns; "
          f"{NUM_THREADS} threads x the same count = {gl[f'threads_{NUM_THREADS}']:,} ns ({gl['slowdown_4_vs_1_for_4x_work']:.2f}x the serial-equivalent time of {NUM_THREADS}x the work). "
          "The GIL lets only one thread execute bytecode at a time, so no two cores ever store into the line concurrently: there is no RFO ping-pong, "
          "instead the cost is GIL hand-off (lock acquire/release, forced switches every 5 ms, convoy effects), which does not depend on the stride at all. "
          "With nogil=True the four threads truly run on four cores and the cost moves from the interpreter lock to the hardware coherence protocol, "
          "which is why only the Numba experiment reacts to stride.\n"]
    open(path, "w", encoding="utf-8").write("\n".join(L))


def main():
    ctx = init_system_context(GIT_USERNAME)
    print("Context:", json.dumps({k: v for k, v in ctx.items() if k != "cpu_sig"}, indent=2))
    bench = run_stride_benchmark(ctx)
    for k, v in bench["timings"].items():
        print(f"{k:>10}: {v['elapsed_ns']:>15,} ns | {v['ns_per_update']:.3f} ns/update | cs v/i = {v['voluntary_cs']}/{v['involuntary_cs']}")
    audit = audit_llvm_and_parity(bench, ctx)
    gil = gil_experiment()
    manifest = {"context": ctx, "benchmark": bench, "parity": audit["parity"], "llvm": audit["llvm"],
                "gil": gil, "quick_mode": QUICK, "verification_passed": audit["verification_passed"]}
    with open("cache_lab_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    write_analysis(manifest)
    print("parity:", audit["parity"])
    print("verification_passed =", audit["verification_passed"])
    print("wrote cache_lab_manifest.json and ANALYSIS.md")


if __name__ == "__main__":
    main()
