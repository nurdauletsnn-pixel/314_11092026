"""Task 3 - arbitrary-size vector scaling with a grid-stride loop (64 x 256 threads only)."""
import gpu_env  # noqa: F401
import numpy as np
from numba import cuda

THREADS_PER_BLOCK = 256
BLOCKS_PER_GRID = 64                              # 16,384 hardware threads << N


@cuda.jit
def grid_stride_scale_kernel(d_arr, factor, N):
    start = cuda.grid(1)
    stride = cuda.gridsize(1)
    for i in range(start, N, stride):
        d_arr[i] = d_arr[i] * factor


def run_grid_stride(h_arr, factor):
    h_arr = np.ascontiguousarray(h_arr, dtype=np.float32)
    d_arr = cuda.to_device(h_arr)
    grid_stride_scale_kernel[BLOCKS_PER_GRID, THREADS_PER_BLOCK](d_arr, np.float32(factor), h_arr.shape[0])
    cuda.synchronize()
    return d_arr.copy_to_host()


def main():
    N = gpu_env.scale(16_777_216, 2 ** 18)        # 2^24 on a real GPU
    factor = 3.0
    h = np.ones(N, dtype=np.float32)
    res = run_grid_stride(h, factor)
    assert res.shape[0] == N
    assert np.all(res == factor), "some elements were not scaled"
    print(f"TASK 3 PASSED: all {N:,} elements == {factor} "
          f"(launched only {BLOCKS_PER_GRID * THREADS_PER_BLOCK:,} threads)")


if __name__ == "__main__":
    main()
