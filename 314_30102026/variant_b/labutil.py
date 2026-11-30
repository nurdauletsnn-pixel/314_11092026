"""Helpers: hardware probe, Karp-Flatt metric, JSON results, tee."""
import json, os, platform, subprocess, sys
from pathlib import Path

STUDENT_ID = "230103358"
QUICK = os.environ.get("LAB_QUICK") == "1"
HERE = Path(__file__).resolve().parent


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8"); self.o = sys.stdout
    def write(self, s):
        self.o.write(s); self.f.write(s)
    def flush(self):
        self.o.flush(); self.f.flush()


def start_log(name):
    sys.stdout = Tee(HERE / f"{name}_output.txt")


def cpu_model():
    try:
        if sys.platform == "darwin":
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or platform.machine()


def karp_flatt(t1, tp, p):
    """e(p) = (p*Tp/T1 - 1)/(p - 1)"""
    return (p * tp / t1 - 1.0) / (p - 1.0)


def report(runtimes, label):
    """Print T, speedup, efficiency and Karp-Flatt for p>=2; returns dict."""
    t1 = runtimes[1]
    out = {"T": {str(p): t for p, t in runtimes.items()}, "e": {}, "S": {}, "E": {}}
    for p, tp in sorted(runtimes.items()):
        sp = t1 / tp
        out["S"][str(p)] = sp
        out["E"][str(p)] = sp / p * 100
        if p >= 2:
            e = karp_flatt(t1, tp, p)
            out["e"][str(p)] = e
            print(f"[{label}] P={p:2d} | Time={tp:7.3f}s | Speedup={sp:5.2f}x | Eff={sp / p * 100:6.1f}% | Karp-Flatt e={e:7.3f}")
        else:
            print(f"[{label}] P={p:2d} | Time={tp:7.3f}s | (baseline)")
    return out


def save(name, data):
    (HERE / "results").mkdir(exist_ok=True)
    data["_hw"] = {"cpu": cpu_model(), "logical_cores": os.cpu_count(), "os": platform.platform(),
                   "python": platform.python_version()}
    (HERE / "results" / f"{name}.json").write_text(json.dumps(data, indent=2))
