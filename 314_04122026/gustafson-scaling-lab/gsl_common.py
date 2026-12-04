"""Shared helpers for the Gustafson weak-scaling lab (Python standard library only).

GSL_SCALE (env var) multiplies every calibration target time. Leave it unset (=1.0) for the real,
graded-style run. Values < 1 exist only for a quick smoke test of the scripts.
"""
import datetime, getpass, hashlib, json, math, multiprocessing as mp, os, platform, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor

try:                                   # not available on Windows
    import resource
except ImportError:
    resource = None
if os.environ.get("GSL_NO_RESOURCE"):   # test switch: exercise the Windows fallback on Linux/macOS
    resource = None
RU_SOURCE = "getrusage" if resource else "os.times + PeakWorkingSetSize (Windows: no context-switch counters)"

SCALE = float(os.environ.get("GSL_SCALE", "1.0"))
PS = (1, 2, 4, 8)
HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(HERE, "logs")
MASK64 = (1 << 64) - 1


def target(seconds):
    return seconds * SCALE


def login():
    try:
        return os.getlogin()
    except OSError:
        return getpass.getuser()


def seed_hex(worker_id):
    return hashlib.sha256(f"{platform.node()}:{login()}:{worker_id}".encode()).hexdigest()


def seed_int(worker_id):
    return int(seed_hex(worker_id), 16)


def rss_mb(raw):
    return raw / 1048576.0 if sys.platform == "darwin" else raw / 1024.0      # macOS: bytes, Linux: KiB


def _peak_rss_bytes_windows():
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        return pmc.PeakWorkingSetSize
    except Exception:
        return 0


def _ru(who):
    if resource is not None:
        r = resource.getrusage(resource.RUSAGE_SELF if who == "self" else resource.RUSAGE_CHILDREN)
        return {"utime": r.ru_utime, "stime": r.ru_stime, "maxrss_mb": rss_mb(r.ru_maxrss),
                "nvcsw": r.ru_nvcsw, "nivcsw": r.ru_nivcsw}
    if who == "children":
        return {"utime": 0.0, "stime": 0.0, "maxrss_mb": 0.0, "nvcsw": 0, "nivcsw": 0}
    t = os.times()
    return {"utime": t.user, "stime": t.system, "maxrss_mb": _peak_rss_bytes_windows() / 1048576.0, "nvcsw": 0, "nivcsw": 0}


def ru_self():
    return _ru("self")


def ru_children():
    return _ru("children")


def ru_delta(after, before):
    d = {k: after[k] - before[k] for k in ("utime", "stime", "nvcsw", "nivcsw")}
    d["maxrss_mb"] = after["maxrss_mb"]
    return d


def run_worker(fn, worker_id, *args):
    """Executed inside a worker process: runs fn and returns kernel telemetry with the result."""
    before = ru_self()
    t0 = time.perf_counter_ns()
    value = fn(worker_id, *args)
    t1 = time.perf_counter_ns()
    return {"pid": os.getpid(), "worker_id": worker_id, "value": value, "t_ns": t1 - t0,
            "ru": ru_delta(ru_self(), before)}


def _warm(_):
    time.sleep(0.1)          # forces all p worker processes to be spawned during the setup phase
    return os.getpid()


class Ref:
    """Keeps T1 per (task, variant) so that E_weak(p) = T1 / Tp can be logged immediately."""
    def __init__(self):
        self.t1 = {}

    def e_weak(self, key, p, tp):
        if p == 1:
            self.t1.setdefault(key, []).append(tp)
        ref = statistics.mean(self.t1[key]) if key in self.t1 else tp
        return ref / tp


def build_record(task, variant, p, trial, w_ratio, params, ph, results, digest, summary, ref,
                 extra_serial=0.0, ru_children_delta=None, ru_parent_delta=None, worker_pids=None):
    tp = ph["setup"] + ph["parallel"] + ph["reduce"]
    alpha = (ph["setup"] + ph["reduce"] + extra_serial) / tp
    ru_sum = {"utime": 0.0, "stime": 0.0, "nvcsw": 0, "nivcsw": 0, "maxrss_mb": 0.0}
    for r in results:
        for k in ("utime", "stime", "nvcsw", "nivcsw"):
            ru_sum[k] += r["ru"][k]
        ru_sum["maxrss_mb"] = max(ru_sum["maxrss_mb"], r["ru"]["maxrss_mb"])
    return {
        "task": task, "variant": variant, "p": p, "trial": trial, "w_ratio": w_ratio, "params": params,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "parent_pid": os.getpid(),
        "worker_pids": worker_pids if worker_pids is not None else sorted(r["pid"] for r in results),
        "host": platform.node(), "cpu_count": os.cpu_count(),
        "python": platform.python_version(), "platform": platform.platform(),
        "t_setup_s": ph["setup"], "t_parallel_s": ph["parallel"], "t_reduce_s": ph["reduce"],
        "t_serial_extra_s": extra_serial, "tp_s": tp, "alpha_p": alpha,
        "e_weak": ref.e_weak((task, variant), p, tp), "s_scaled": p - alpha * (p - 1),
        "worker_t_s": [r["t_ns"] / 1e9 for r in results],
        "ru_workers": ru_sum, "ru_children_delta": ru_children_delta, "ru_parent_delta": ru_parent_delta,
        "digest_sha256": digest, "summary": summary, "gsl_scale": SCALE, "rusage_source": RU_SOURCE,
    }


def weak_trial(p, worker_fn, worker_args):
    """One trial with ProcessPoolExecutor. Returns (results, phases, children_ru_delta, parent_ru_delta, t_start)."""
    c0, s0 = ru_children(), ru_self()
    t0 = time.perf_counter()
    ex = ProcessPoolExecutor(max_workers=p, mp_context=mp.get_context("spawn"))
    list(ex.map(_warm, range(p)))
    t1 = time.perf_counter()
    futs = [ex.submit(run_worker, worker_fn, w, *worker_args[w]) for w in range(p)]
    results = [f.result() for f in futs]
    t2 = time.perf_counter()
    ex.shutdown(wait=True)
    t3 = time.perf_counter()
    ph = {"setup": (t1 - t0) + (t3 - t2), "parallel": t2 - t1}
    return results, ph, c0, s0, t3


def finish_reduce(ph, t3, c0, s0):
    ph["reduce"] = time.perf_counter() - t3
    return ru_delta(ru_children(), c0), ru_delta(ru_self(), s0)


def append_jsonl(task, rec):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(os.path.join(LOG_DIR, f"{task}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def prepare_log(task, force):
    path = os.path.join(LOG_DIR, f"{task}.jsonl")
    os.makedirs(LOG_DIR, exist_ok=True)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        if not force:
            sys.exit(f"{path} already has data. Re-run with --force to overwrite (this discards earlier telemetry).")
        os.remove(path)


def calibrate(kernel, target_s, start_n):
    """kernel(n) runs n work units in THIS process (time ~ linear in n). Returns (n_for_target, info)."""
    p1 = min(max(target_s / 40.0, 0.05), 1.0)
    p2 = min(max(target_s / 10.0, 0.2), 10.0)
    n = start_n
    while True:
        t0 = time.perf_counter()
        kernel(n)
        dt = time.perf_counter() - t0
        if dt >= p1:
            break
        n = int(n * min(10.0, max(2.0, 1.2 * p1 / max(dt, 1e-6))))
    n2 = max(n, int(n / dt * p2))
    t0 = time.perf_counter()
    kernel(n2)
    dt2 = time.perf_counter() - t0
    rate = n2 / dt2
    n_target = max(1, int(rate * target_s))
    return n_target, {"probe_n": n2, "probe_s": dt2, "rate_units_per_s": rate, "target_s": target_s, "n_target": n_target}


def save_calibration(task, info):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(os.path.join(LOG_DIR, f"{task}_calibration.json"), "w") as f:
        json.dump(info, f, indent=2)


def sha256_hex(*parts):
    h = hashlib.sha256()
    for part in parts:
        h.update(part if isinstance(part, bytes) else repr(part).encode())
    return h.hexdigest()


def line(rec):
    return (f"[{rec['task']}{'/' + rec['variant'] if rec['variant'] else ''}] p={rec['p']} trial={rec['trial']} "
            f"Tp={rec['tp_s']:.2f}s setup={rec['t_setup_s']:.2f} par={rec['t_parallel_s']:.2f} red={rec['t_reduce_s']:.2f} "
            f"alpha={rec['alpha_p']:.4f} E={rec['e_weak']:.3f} S={rec['s_scaled']:.2f} rss={rec['ru_workers']['maxrss_mb']:.0f}MB "
            f"digest={rec['digest_sha256'][:12]}")
