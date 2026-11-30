import numpy as np
import pytest
from numba import cuda
from conftest import big
from lab_kernels import module1_execution_model as m


@pytest.mark.parametrize("N", [1, 255, 256, 1024, big(1000003, 5003)])
def test_task01_vector_add(N):
    a = np.random.rand(N).astype(np.float32); b = np.random.rand(N).astype(np.float32)
    out = cuda.device_array(N, np.float32)
    m.vector_add_1d[(N + 255) // 256, 256](a, b, out)
    np.testing.assert_allclose(out.copy_to_host(), a + b, atol=1e-5)


def test_task02_grid_stride():
    N = big(10_000_000, 20_000)
    x = np.random.rand(N).astype(np.float32); out = cuda.device_array(N, np.float32)
    m.vector_scale_grid_stride[8, 256](x, np.float32(2.5), out)      # grid << N
    np.testing.assert_allclose(out.copy_to_host(), x * 2.5, atol=1e-5)


def test_task03_matrix_add():
    M, N = big((513, 1021), (37, 50))
    A = np.random.rand(M, N).astype(np.float32); B = np.random.rand(M, N).astype(np.float32)
    C = cuda.device_array((M, N), np.float32)
    m.matrix_add_2d[((N + 15) // 16, (M + 15) // 16), (16, 16)](A, B, C)
    np.testing.assert_allclose(C.copy_to_host(), A + B, atol=1e-5)


def test_task04_transpose_naive():
    M, N = 33, 70
    A = np.random.rand(M, N).astype(np.float32); B = cuda.device_array((N, M), np.float32)
    m.matrix_transpose_naive[((N + 15) // 16, (M + 15) // 16), (16, 16)](A, B)
    np.testing.assert_allclose(B.copy_to_host(), A.T, atol=1e-5)


def test_task05_volume_3d():
    D, H, W = big((33, 47, 65), (9, 11, 13))
    vol = cuda.device_array((D, H, W), np.int32)
    m.volume_init_3d[((W + 7) // 8, (H + 7) // 8, (D + 7) // 8), (8, 8, 8)](vol, D, H, W)
    z, y, x = np.meshgrid(np.arange(D), np.arange(H), np.arange(W), indexing="ij")
    np.testing.assert_equal(vol.copy_to_host(), (z * 10000 + y * 100 + x).astype(np.int32))


@pytest.mark.parametrize("dt", [np.uint8, np.float32])
def test_task06_grayscale(dt):
    H, W = 20, 31
    img = (np.random.rand(H, W, 3) * 255).astype(dt)
    g = cuda.device_array((H, W), np.float32)
    m.rgb_to_grayscale[((W + 15) // 16, (H + 15) // 16), (16, 16)](img, g)
    ref = 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]
    np.testing.assert_allclose(g.copy_to_host(), ref, atol=1e-3)


def test_task07_lerp():
    N = 1000
    a, b, t = (np.random.rand(N).astype(np.float32) for _ in range(3))
    out = cuda.device_array(N, np.float32)
    m.vector_lerp[(N + 255) // 256, 256](a, b, t, out)
    np.testing.assert_allclose(out.copy_to_host(), (1 - t) * a + t * b, atol=1e-5)


def test_task08_threshold():
    N = 5000
    x = np.random.rand(N).astype(np.float32); mask = cuda.device_array(N, np.uint8)
    m.vector_threshold[4, 256](x, np.float32(0.5), mask)
    np.testing.assert_equal(mask.copy_to_host(), (x >= 0.5).astype(np.uint8))
