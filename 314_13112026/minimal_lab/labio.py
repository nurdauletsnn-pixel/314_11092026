"""Small helpers shared by the phase scripts: hardware probe, results JSON, tee log."""
import json, os, platform, subprocess, sys
from pathlib import Path

STUDENT_ID = 230103358
HERE = Path(__file__).resolve().parent
QUICK = os.environ.get("LAB_QUICK") == "1"
WARMUP, RUNS = (1, 5) if not QUICK else (1, 3)      # handout default is 2 warm-ups + 7 timed runs


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8"); self.o = sys.stdout
    def write(self, s):
        self.o.write(s); self.f.write(s)
    def flush(self):
        self.o.flush(); self.f.flush()


def start_log(name):
    (HERE / "results").mkdir(exist_ok=True)
    sys.stdout = Tee(HERE / "results" / f"{name}_console.txt")


def _sysctl(key):
    try:
        return subprocess.check_output(["sysctl", "-n", key], text=True).strip()
    except Exception:
        return None


def hardware():
    hw = {"cpu": platform.processor(), "p_phys": None, "p_log": os.cpu_count(), "line": 64,
          "l1d": None, "l2": None, "l3": None,
          "python_os": f"Python {platform.python_version()} / {platform.system()} {platform.machine()}"}
    if sys.platform == "darwin":
        hw["cpu"] = _sysctl("machdep.cpu.brand_string") or hw["cpu"]
        hw["p_phys"] = int(_sysctl("hw.physicalcpu") or 0) or None
        hw["line"] = int(_sysctl("hw.cachelinesize") or 64)
        for k, key in (("l1d", "hw.l1dcachesize"), ("l2", "hw.l2cachesize"), ("l3", "hw.l3cachesize")):
            v = _sysctl(key)
            hw[k] = int(v) if v and v.isdigit() else None
    elif sys.platform.startswith("linux"):
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    hw["cpu"] = line.split(":", 1)[1].strip(); break
            out = subprocess.check_output(["lscpu"], text=True)
            for line in out.splitlines():
                if line.startswith("Core(s) per socket"):
                    c = int(line.split(":")[1]); s = 1
                    hw["p_phys"] = c
                if line.startswith("Socket(s)") and hw["p_phys"]:
                    hw["p_phys"] *= int(line.split(":")[1])
        except Exception:
            pass
    if not hw["p_phys"]:
        try:
            import psutil
            hw["p_phys"] = psutil.cpu_count(logical=False)
        except Exception:
            pass
    hw["p_phys"] = hw["p_phys"] or hw["p_log"]
    return hw


def save(name, data):
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"{name}.json").write_text(json.dumps(data, indent=2))


def load(name):
    return json.loads((HERE / "results" / f"{name}.json").read_text())


def pcounts(p_log):
    """1, 2, 4, ... plus P_log itself."""
    out, p = [], 1
    while p < p_log:
        out.append(p); p *= 2
    out.append(p_log)
    return sorted(set(out))
