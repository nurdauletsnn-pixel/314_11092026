"""Shared helpers for the Week 8 labs (hardware probe, tee-to-file, Amdahl)."""
import os
import platform
import subprocess
import sys
from pathlib import Path

STUDENT_ID = 230103358
STUDENT_NAME = "Nurdaulet Serketay"
QUICK = os.environ.get("LAB_QUICK") == "1"          # tiny smoke-test sizes


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.o = sys.stdout

    def write(self, s):
        self.o.write(s); self.f.write(s)

    def flush(self):
        self.o.flush(); self.f.flush()


def start_log(script_file, name):
    """Mirror the console into <name>_output.txt next to the script."""
    sys.stdout = Tee(Path(script_file).resolve().parent / f"{name}_output.txt")


def sysctl(key):
    try:
        return subprocess.check_output(["sysctl", "-n", key], text=True).strip()
    except Exception:
        return None


def cpu_model():
    if sys.platform == "darwin":
        return sysctl("machdep.cpu.brand_string") or platform.processor()
    if sys.platform.startswith("linux"):
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except Exception:
            pass
    return platform.processor() or platform.machine()


def logical_cores():
    return os.cpu_count() or 1


def physical_cores():
    if sys.platform == "darwin":
        v = sysctl("hw.physicalcpu")
        if v:
            return int(v)
    try:
        import psutil
        v = psutil.cpu_count(logical=False)
        if v:
            return v
    except Exception:
        pass
    return logical_cores()


def banner(title):
    print("=" * 72)
    print(title)
    print("=" * 72)


def amdahl(p, par=0.95):
    return 1.0 / ((1.0 - par) + par / p)
