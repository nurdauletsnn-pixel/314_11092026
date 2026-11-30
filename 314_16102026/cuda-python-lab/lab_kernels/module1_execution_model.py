"""Module 1 - CUDA execution model (Tasks 1-8)."""
from . import gpu_env  # noqa: F401  (selects GPU / simulator before numba.cuda import)
from . import sim_compat  # noqa: F401
import math
import numpy as np
from numba import cuda


# Task 01 ---------------------------------------------------------------------------------
@cuda.jit
def vector_add_1d(a, b, out):
    i = cuda.grid(1)
    if i < out.shape[0]:
        out[i] = a[i] + b[i]


# Task 02 ---------------------------------------------------------------------------------
@cuda.jit
def vector_scale_grid_stride(x, alpha, out):
    start = cuda.grid(1)
    stride = cuda.gridsize(1)                   # gridDim.x * blockDim.x
    for i in range(start, x.shape[0], stride):
        out[i] = x[i] * alpha


# Task 03 ---------------------------------------------------------------------------------
@cuda.jit
def matrix_add_2d(A, B, C):
    col = cuda.blockIdx.x * cuda.blockDim.x + cuda.threadIdx.x
    row = cuda.blockIdx.y * cuda.blockDim.y + cuda.threadIdx.y
    if row < C.shape[0] and col < C.shape[1]:
        C[row, col] = A[row, col] + B[row, col]


# Task 04 ---------------------------------------------------------------------------------
@cuda.jit
def matrix_transpose_naive(A, B):
    col = cuda.blockIdx.x * cuda.blockDim.x + cuda.threadIdx.x
    row = cuda.blockIdx.y * cuda.blockDim.y + cuda.threadIdx.y
    if row < A.shape[0] and col < A.shape[1]:
        B[col, row] = A[row, col]               # coalesced read, strided write


# Task 05 ---------------------------------------------------------------------------------
@cuda.jit
def volume_init_3d(vol, D, H, W):
    x, y, z = cuda.grid(3)
    if x < W and y < H and z < D:
        flat = z * H * W + y * W + x            # index flattening formula
        vol.reshape(D * H * W)[flat] = z * 10000 + y * 100 + x


# Task 06 ---------------------------------------------------------------------------------
@cuda.jit
def rgb_to_grayscale(img_rgb, img_gray):
    x, y = cuda.grid(2)
    if y < img_gray.shape[0] and x < img_gray.shape[1]:
        img_gray[y, x] = (0.299 * img_rgb[y, x, 0] + 0.587 * img_rgb[y, x, 1]
                          + 0.114 * img_rgb[y, x, 2])


# Task 07 ---------------------------------------------------------------------------------
@cuda.jit
def vector_lerp(a, b, t, out):
    i = cuda.grid(1)
    if i < out.shape[0]:
        out[i] = cuda.fma(t[i], b[i] - a[i], a[i])   # a + t*(b-a) == (1-t)*a + t*b


# Task 08 ---------------------------------------------------------------------------------
@cuda.jit
def vector_threshold(x, thresh, mask):
    start = cuda.grid(1)
    stride = cuda.gridsize(1)
    for i in range(start, x.shape[0], stride):
        mask[i] = np.uint8(x[i] >= thresh)       # predication, no divergent branch
