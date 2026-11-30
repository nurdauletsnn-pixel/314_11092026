# CUDA Python Lab - Week 7 (16.10.2026) - Student 230103358, Nurdaulet Serketay

Implemented: **Tasks 01-25** (Module 1 execution model, Module 2 memory hierarchy, Module 3 warps/atomics).
Tasks 26-50 (PDE/N-body/FFT, CuPy streams/graphs, deep-learning kernels) are intentionally not included.

```
pip install -r requirements.txt
python autograder.py                 # all 25 tests
python generate_submission_token.py 230103358 "Nurdaulet Serketay"
```
No NVIDIA GPU (e.g. MacBook): the Numba CUDA simulator is selected automatically and sizes are
reduced; warp intrinsics are emulated by `lab_kernels/sim_compat.py`. On Colab (T4) the same code
runs on the real GPU with the handout sizes.
