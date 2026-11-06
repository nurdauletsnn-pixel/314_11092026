#!/usr/bin/env bash
# Reproduce every executable artefact (Tasks 21-24). Run from the repository folder.
set -euo pipefail
cd "$(dirname "$0")"
python3 benchmarks/simulator.py                                  # Task 21: CSV + overlay plots
python3 benchmarks/weak_scale_bench/collect_hardware.py          # Task 24: hardware facts
python3 benchmarks/weak_scale_bench/weak_bench.py                # Task 22/23: raw data -> benchmarks/results.csv
python3 benchmarks/fit_gustafson.py                              # Task 23: regression, alpha_observed
python3 benchmarks/plot_scaling.py                               # Task 24: scaling_comparison.png/.pdf
python3 benchmarks/generate_audit.py                             # Task 24: analysis/task24_hardware_audit.md
echo "done"
