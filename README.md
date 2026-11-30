# Nurdaulet Serketay | ID: 230103358 01-N 03-P

## Repository structure

Folders are named `314_DDMMYYYY` after the date of the course week. Each lab is run from its own folder (see `run_all.sh` or the command in the table).

| Folder | Week | Contents | Run |
|---|---|---|---|
| `314_18092026`, `314_25092026` | 3-4 | Practice work, OpenMP Amdahl lab | - |
| `314_02102026` | 5 | OpenMP-style Python lab: Monte Carlo, Mandelbrot, heat stencil, report | `python3 openmp_python_lab_230103358.py` |
| `314_09102026` | 6 | CUDA lab 02 (`cuda-lab-02-230103358`) and lecture lab 01 (Colab notebook) | `python3 build_readme.py` / `python3 cuda_lab01_230103358.py` |
| `314_16102026/cuda-python-lab` | 7 | CUDA Python lab, modules 1-3 (tasks 1-25), tests, autograder | `python3 -m pytest -q` |
| `314_23102026` | 8 | `lecture_lab` (tasks 1-9, `audit.txt`) and `practice_lab` (tasks 1-5) | `bash run_all.sh` |
| `314_30102026` | 9 | `practice_lab` (experiments A-C) and `variant_b` | `bash run_all.sh` |
| `314_06112026` | 10 | Gustafson's law practice | - |
| `314_13112026/minimal_lab` | 11 | Phases 0-4: false sharing, scaling, roofline/GEMM, scheduling, report | `bash run_all.sh` |
| `314_20112026` | 12 | `cache_line_lab` (false sharing, Numba) and `mpi_cuda_stencil` (MPI + CUDA, Colab) | `python3 false_sharing_lab.py` / notebook on Colab |
