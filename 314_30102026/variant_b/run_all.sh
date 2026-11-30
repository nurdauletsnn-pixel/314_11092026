#!/usr/bin/env bash
cd "$(dirname "$0")" && python exp_a_granularity.py && python exp_b_queue.py && python exp_c_buffered.py && python make_results.py
