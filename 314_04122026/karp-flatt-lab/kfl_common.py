"""Shared helpers for the Karp-Flatt lab (Python standard library only; works on Windows, macOS, Linux).

KFL_SCALE (env var, default 1.0) multiplies every calibration target. Leave it unset for the full run described
in the assignment (~120 min). Smaller values give a shortened run; the value is stored in every log record."""
import datetime, getpass, hashlib, json, math, os, platform, random, statistics, sys, time

try:                                    # not available on Windows
    import resource
except ImportError:
    resource = None
if os.environ.get("KFL_NO_RESOURCE"):    # test switch: exercise the Windows fallback elsewhere
    resource = None
RU_SOURCE = "getrusage" if resource else "os.times + PeakWorkingSetSize (Windows: no context-switch counters)"

SCALE = float(os.environ.get("KFL_SCALE", "1.0"))
HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(HERE, "logs")
MASK64 = (1 << 64) - 1


def target(s):
    return s * SCALE


def login():
    try:
        return os.getlogin()
    except OSError:
        return getpass.getuser()


def seed_hex():
    return hashlib.sha256(f"{platform.node()}:{login()}".encode()).hexdigest()


def seed_int():
    return int(seed_hex(), 16)


def sha256_hex(*parts):
    h = hashlib.sha256()
    for part in parts:
        h.update(part if isinstance(part, (bytes, bytearray)) else repr(part).encode())
    return h.hexdigest()


# ------------------------------------------------------------------ kernel telemetry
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
        rss = r.ru_maxrss / 1048576.0 if sys.platform == "darwin" else r.ru_maxrss / 1024.0
        return {"utime": r.ru_utime, "stime": r.ru_stime, "maxrss_mb": rss, "nvcsw": r.ru_nvcsw, "nivcsw": r.ru_nivcsw}
    if who == "children":
        return {"utime": 0.0, "stime": 0.0, "maxrss_mb": 0.0, "nvcsw": 0, "nivcsw": 0}
    t = os.times()
    return {"utime": t.user, "stime": t.system, "maxrss_mb": _peak_rss_bytes_windows() / 1048576.0, "nvcsw": 0, "nivcsw": 0}


def ru_self():
    return _ru("self")


def ru_children():
    return _ru("children")


def ru_delta(a, b):
    d = {k: a[k] - b[k] for k in ("utime", "stime", "nvcsw", "nivcsw")}
    d["maxrss_mb"] = a["maxrss_mb"]
    return d


class Probe:
    """Wall (perf_counter_ns), CPU (process_time_ns) and rusage deltas around one trial."""
    def __enter__(self):
        self.c0, self.s0 = ru_children(), ru_self()
        self.pt0, self.t0 = time.process_time_ns(), time.perf_counter_ns()
        return self

    def __exit__(self, *exc):
        self.wall_ns = time.perf_counter_ns() - self.t0
        self.cpu_ns = time.process_time_ns() - self.pt0
        self.ru_parent = ru_delta(ru_self(), self.s0)
        self.ru_children = ru_delta(ru_children(), self.c0)
        return False


class Ref:
    """T1 per workload (the serial p=1 trials); gives S, E and Karp-Flatt e(p) at log time."""
    def __init__(self):
        self.t1 = {}

    def add_baseline(self, key, tp):
        self.t1.setdefault(key, []).append(tp)

    def metrics(self, key, p, tp):
        if key not in self.t1:
            return None, None, None, None
        t1 = statistics.mean(self.t1[key])
        s = t1 / tp
        e_karp = (p * tp - t1) / (t1 * (p - 1)) if p > 1 else None
        return t1, s, s / p, e_karp


def make_record(task, variant, p, trial, workload, probe, digest, worker_pids, ref, extra=None, ru_workers=None):
    tp = probe.wall_ns / 1e9
    key = (task, workload)
    if p == 1:
        ref.add_baseline(key, tp)
    t1, s, e_eff, e_kf = ref.metrics(key, p, tp)
    return {
        "task": task, "variant": variant, "p": p, "trial": trial, "workload": workload,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "parent_pid": os.getpid(), "worker_pids": sorted(set(worker_pids)),
        "host": platform.node(), "cpu_count": os.cpu_count(), "python": platform.python_version(), "platform": platform.platform(),
        "perf_counter_ns_wall": probe.wall_ns, "process_time_ns_parent": probe.cpu_ns, "tp_s": tp,
        "t1_ref_s": t1, "speedup": s, "efficiency": e_eff, "karp_flatt_e": e_kf,
        "ru_parent": probe.ru_parent, "ru_children": probe.ru_children, "ru_workers": ru_workers,
        "digest_sha256": digest, "extra": extra or {}, "kfl_scale": SCALE, "rusage_source": RU_SOURCE,
    }


def line(rec):
    kf = rec["karp_flatt_e"]
    return (f"[{rec['task']}/{rec['variant']}] p={rec['p']} trial={rec['trial']} Tp={rec['tp_s']:.2f}s "
            f"S={rec['speedup'] if rec['speedup'] is None else round(rec['speedup'], 2)} "
            f"e(p)={'-' if kf is None else round(kf, 4)} digest={rec['digest_sha256'][:12]}")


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
            sys.exit(f"{path} already has data. Re-run with --force to overwrite (discards earlier telemetry).")
        os.remove(path)


def save_calibration(task, info):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(os.path.join(LOG_DIR, f"{task}_calibration.json"), "w") as f:
        json.dump(info, f, indent=2)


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


# ------------------------------------------------------------------ stencil shared by task 2 (IPC) and task 3 (SharedMemory)
STEPS = 500
COLS = 1024


def init_grid(rows):
    return random.Random(seed_int()).randbytes(rows * COLS)


def compute_row(up, cur, dn):
    left = b"\0" + cur[:-1]
    right = cur[1:] + b"\0"
    return bytes([(4 * c + u + d + l + r) & 255 for c, u, d, l, r in zip(cur, up, dn, left, right)])


def step_block(block, up_row, down_row):
    """Advance one time step for a contiguous block of rows. up_row/down_row: neighbour rows (None = global boundary = zeros)."""
    zero = bytes(COLS)
    n = len(block) // COLS
    rows = [block[i * COLS:(i + 1) * COLS] for i in range(n)]
    out = []
    for r in range(n):
        u = rows[r - 1] if r > 0 else (up_row if up_row is not None else zero)
        d = rows[r + 1] if r < n - 1 else (down_row if down_row is not None else zero)
        out.append(compute_row(u, rows[r], d))
    return b"".join(out)


def row_bounds(rows, p, w):
    return rows * w // p, rows * (w + 1) // p
