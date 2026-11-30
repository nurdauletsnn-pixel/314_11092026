import numpy as np
import pytest
from numba import cuda
from scipy.ndimage import uniform_filter1d
from conftest import big
from lab_kernels import module2_memory_hierarchy as m


def test_task09_strided_access_bandwidth_runs():
    n = big(1 << 22, 1 << 12)
    a = cuda.to_device(np.random.rand(n).astype(np.float32)); o = cuda.device_array(n, np.float32)
    bws = {s: m.benchmark_strided_access(a, o, s, repeats=2) for s in (1, 2, 4, 8, 16, 32)}
    assert all(v > 0 for v in bws.values())
    m.copy_strided[(n + 255) // 256, 256](a, o, 1)          # stride 1 is an exact copy
    np.testing.assert_array_equal(o.copy_to_host(), a.copy_to_host())


def test_task10_stencil_shared():
    n = 1000
    x = np.random.rand(n).astype(np.float32); o = cuda.device_array(n, np.float32)
    m.stencil_1d_shared[(n + 255) // 256, 256](x, o, m.RADIUS)
    np.testing.assert_allclose(o.copy_to_host(), uniform_filter1d(x, size=2 * m.RADIUS + 1, mode="nearest"), atol=1e-4)


@pytest.mark.parametrize("K", [3, 7, 15])
def test_task11_conv(K):
    n = 700
    x = np.random.rand(n).astype(np.float32); k = np.random.rand(K).astype(np.float32)
    y = cuda.device_array(n, np.float32)
    m.conv_1d_shared_tiled[(n + 255) // 256, 256](x, k, y)
    np.testing.assert_allclose(y.copy_to_host(), np.convolve(x, k, mode="same"), atol=1e-4)


@pytest.mark.parametrize("n", big([64, 500, 1024], [32, 50]))
def test_task12_matmul(n):
    A = np.random.rand(n, n).astype(np.float32); B = np.random.rand(n, n).astype(np.float32)
    C = cuda.device_array((n, n), np.float32)
    m.matmul_tiled_shared[((n + 15) // 16, (n + 15) // 16), (16, 16)](A, B, C)
    np.testing.assert_allclose(C.copy_to_host(), A @ B, atol=1e-3)


def test_task13_transpose_bank_free():
    M, N = 40, 70
    A = np.random.rand(M, N).astype(np.float32); B = cuda.device_array((N, M), np.float32)
    m.transpose_bank_conflict_free[((N + 31) // 32, (M + 31) // 32), (32, 32)](A, B)
    np.testing.assert_allclose(B.copy_to_host(), A.T, atol=1e-5)


def test_task14_reduction_sum():
    n = 3000
    x = np.random.rand(n).astype(np.float32); bs = cuda.device_array((n + 255) // 256, np.float32)
    m.reduction_sum_shared[(n + 255) // 256, 256](x, bs)
    np.testing.assert_allclose(bs.copy_to_host().sum(), x.sum(), rtol=1e-4)


def test_task15_argmax():
    n = 3000
    x = np.random.rand(n).astype(np.float32); x[1234] = 5.0; x[2500] = 5.0     # tie -> earliest index
    nb = (n + 255) // 256
    v = cuda.device_array(nb, np.float32); i = cuda.device_array(nb, np.int64)
    m.reduction_argmax_shared[nb, 256](x, v, i)
    v, i = v.copy_to_host(), i.copy_to_host()
    b = int(np.argmax(v))
    assert v[b] == x.max() and i[b] == int(np.argmax(x)) == 1234


def test_task16_constant_filter():
    n = 600
    x = np.random.rand(n).astype(np.float32); o = cuda.device_array(n, np.float32)
    m.constant_memory_filter[(n + 255) // 256, 256](x, o)
    np.testing.assert_allclose(o.copy_to_host(), np.convolve(x, m.FIR_WEIGHTS, mode="same"), atol=1e-4)


def test_task17_pinned_transfer():
    r = m.benchmark_pinned_transfer(big(64 << 20, 1 << 20))
    assert r["integrity"]
    if not cuda.is_available() or getattr(cuda, "simulator", False) or hasattr(cuda, "FakeCUDAKernel"):
        pytest.skip("pinned-vs-pageable throughput gain is only meaningful on a real GPU")
    assert r["pinned_GBps"] > 1.5 * r["pageable_GBps"]
