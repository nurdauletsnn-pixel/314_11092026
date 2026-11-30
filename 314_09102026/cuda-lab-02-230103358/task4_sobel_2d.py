"""Task 4 - 2D Sobel-X convolution with boundary-safe 2D indexing."""
import gpu_env  # noqa: F401
import numpy as np
from numba import cuda

THREADS_2D = (16, 16)


@cuda.jit
def sobel_x_kernel(d_in, d_out, rows, cols):
    col, row = cuda.grid(2)
    if row < rows and col < cols:
        if 0 < row < rows - 1 and 0 < col < cols - 1:
            d_out[row, col] = (
                -1.0 * d_in[row - 1, col - 1] + 1.0 * d_in[row - 1, col + 1]
                - 2.0 * d_in[row, col - 1] + 2.0 * d_in[row, col + 1]
                - 1.0 * d_in[row + 1, col - 1] + 1.0 * d_in[row + 1, col + 1]
            )
        else:
            d_out[row, col] = 0.0                 # outer border pixels


def run_sobel(h_img):
    h_img = np.ascontiguousarray(h_img, dtype=np.float32)
    rows, cols = h_img.shape
    d_in = cuda.to_device(h_img)
    d_out = cuda.device_array((rows, cols), dtype=np.float32)
    blocks = ((cols + THREADS_2D[0] - 1) // THREADS_2D[0],
              (rows + THREADS_2D[1] - 1) // THREADS_2D[1])
    sobel_x_kernel[blocks, THREADS_2D](d_in, d_out, rows, cols)
    cuda.synchronize()
    return d_out.copy_to_host()


def cpu_sobel_x(img):
    out = np.zeros_like(img)
    out[1:-1, 1:-1] = (-img[:-2, :-2] + img[:-2, 2:] - 2 * img[1:-1, :-2] + 2 * img[1:-1, 2:]
                       - img[2:, :-2] + img[2:, 2:])
    return out


def main():
    n = gpu_env.scale(2048, 128)                  # 2048 x 2048 on a real GPU
    rng = np.random.default_rng(230103358)
    img = rng.random((n, n), dtype=np.float32)
    res = run_sobel(img)
    ref = cpu_sobel_x(img)
    assert np.allclose(res, ref, atol=1e-4), "GPU Sobel != CPU Sobel"
    assert np.all(res[0, :] == 0) and np.all(res[-1, :] == 0)
    assert np.all(res[:, 0] == 0) and np.all(res[:, -1] == 0)
    print(f"TASK 4 PASSED: {n}x{n} Sobel-X matches CPU reference, "
          f"max |delta| = {float(np.max(np.abs(res - ref))):.2e}")


if __name__ == "__main__":
    main()
