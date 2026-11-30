#!/usr/bin/env bash
cd "$(dirname "$0")" && for i in 1 2 3 4 5; do python task$i.py; done
