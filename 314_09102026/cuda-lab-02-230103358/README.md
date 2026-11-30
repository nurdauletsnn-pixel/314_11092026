# CUDA Lab 02: Advanced Geometries & Stencils

**Student ID:** 230103358
**Allocated GPU Node:** NONE - Numba CUDA simulator (no NVIDIA GPU on this machine)
**CUDA Compute Capability:** n/a (simulated)
**Official Verification Token:** 99748F7CA529519E174D

> Execution mode: SIMULATED run (Numba CUDA simulator, reduced sizes) - re-run on Colab T4 for real GPU numbers

## Task 1 - Warp divergence (N = 4,096, 100 iterations/element, mean of 10 trials, kernel only)

| Kernel | Mean (ms) | Std (ms) | Relative to A |
|---|---|---|---|
| A - Uniform path | 194.232 | 5.612 | 1.00x |
| B - Interleaved divergence (idx % 2) | 188.837 | 1.574 | 0.97x |
| C - Warp-aligned branching (warp_id % 2) | 198.180 | 15.076 | 1.02x |

**Analysis.** A warp executes 32 threads in lock-step (SIMT) with a single program counter. In kernel B the
even and odd lanes of *every* warp want different paths, so the hardware runs path 1 with the odd lanes masked
off and then path 2 with the even lanes masked off: both paths are serialised and each warp costs roughly
`T(path1) + T(path2)` instead of `max` of the two - i.e. up to 2x slower than kernel A. In kernel C the branch
condition is constant inside a warp (`warp_id = idx // 32`), so each warp takes only one path, there is no
intra-warp divergence and the time is close to kernel A (different warps may run different paths in parallel).
(On the simulator the three times are equal because it runs Python threads, not warps - the divergence penalty exists only on real GPU hardware.)

## Task 2 - 1D stencil with halo replication
```
TASK 2 PASSED: MAX DELTA = 0.0
```
Boundary clamping (`idx == 0` reads `d_in[0]`, `idx == N-1` reads `d_in[N-1]`) reproduces `np.pad(mode='edge')`
exactly; the guard `if idx < N` protects the extra threads of the last block (N = 100,007 is not a multiple of 256).

## Task 3 - Grid-stride loop
```
TASK 3 PASSED: all 262,144 elements == 3.0 (launched only 16,384 threads)
```
Only 64 x 256 = 16,384 threads are launched; each thread processes elements `start, start+stride, ...`
with `stride = cuda.gridsize(1)`, so the software problem size is decoupled from the hardware grid.

## Task 4 - Sobel-X (2D grid)
```
TASK 4 PASSED: 128x128 Sobel-X matches CPU reference, max |delta| = 0.00e+00
```
The launch grid is computed from the image size: `blocks = (ceil(cols/16), ceil(rows/16))` with 16x16 blocks;
border pixels are set to 0.0, interior pixels use the 3x3 Sobel-X kernel.

## Self-check
`python verify_submission.py 230103358` -> all [PASS]; token above.
