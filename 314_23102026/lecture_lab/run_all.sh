#!/usr/bin/env bash
# Runs lecture tasks 1-8 (each writes taskN_output.txt). Task 9 (audit.txt) is run after the commits.
cd "$(dirname "$0")" && for i in 1 2 3 4 5 6 7 8; do python task$i.py; done
