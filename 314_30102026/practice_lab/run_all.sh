#!/usr/bin/env bash
cd "$(dirname "$0")" && python exp_a_serial.py && python exp_b_contention.py && python exp_c_fixed.py && python make_results.py
