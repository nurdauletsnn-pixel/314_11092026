#!/usr/bin/env bash
# Week 11 minimal lab. Run from this folder. Set LAB_QUICK=1 for a fast smoke test.
set -e
cd "$(dirname "$0")"
python3 -m pip install -q psutil 2>/dev/null || true
for t in task0_cal task1_falsesharing task2_scaling task3_roofline_gemm task4_scheduling; do
  echo "=== $t ==="; python3 $t.py
done
python3 make_report.py
