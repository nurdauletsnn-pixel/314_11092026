#!/usr/bin/env python3
"""Collect hardware facts for the Task 24 hardware audit -> analysis/hardware_info.json"""
import json, os, platform, subprocess, sys


def sh(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return None


info = {"system": platform.system(), "machine": platform.machine(), "python": sys.version.split()[0],
        "logical_cpus": os.cpu_count()}
if platform.system() == "Darwin":
    keys = {"cpu_brand": "machdep.cpu.brand_string", "physical_cpus": "hw.physicalcpu",
            "logical_cpus_sysctl": "hw.logicalcpu", "perf_cores": "hw.perflevel0.physicalcpu",
            "eff_cores": "hw.perflevel1.physicalcpu", "l1d_bytes": "hw.l1dcachesize",
            "l1i_bytes": "hw.l1icachesize", "l2_bytes": "hw.l2cachesize",
            "l2_perf_bytes": "hw.perflevel0.l2cachesize", "l2_eff_bytes": "hw.perflevel1.l2cachesize",
            "cacheline_bytes": "hw.cachelinesize", "mem_bytes": "hw.memsize"}
    for name, key in keys.items():
        info[name] = sh(f"sysctl -n {key}")
    info["model"] = sh("sysctl -n hw.model")
    info["thermal_note"] = sh("pmset -g therm | head -5")
elif platform.system() == "Linux":
    info["lscpu"] = sh("lscpu")
    info["mem_kb"] = sh("grep MemTotal /proc/meminfo")
    info["numa"] = sh("lscpu | grep -i numa")
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "analysis", "hardware_info.json")
out = os.path.abspath(out)
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(info, open(out, "w"), indent=2)
print(json.dumps(info, indent=2)); print("wrote", out)
