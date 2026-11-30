import numpy as np
from numba import cuda
from conftest import big
from lab_kernels import module3_warp_atomics as m


def test_task18_warp_reduce():
    n = 1000
    x = np.random.rand(n).astype(np.float32); nb = (n + 255) // 256
    o = cuda.device_array(nb, np.float32)
    m.warp_reduce_sum_shfl[nb, 256](x, o)
    np.testing.assert_allclose(o.copy_to_host().sum(), x.sum(), rtol=1e-4)


def test_task19_warp_vote():
    d = np.concatenate([np.ones(32), -np.ones(32), np.where(np.arange(32) % 2 == 0, 1, -1)]).astype(np.float32)
    d = np.concatenate([d, -np.ones(32)])               # 4 warps
    o = cuda.device_array(4, np.uint32)
    m.warp_vote_analyzer[1, 128](d, o)
    o = o.copy_to_host()
    assert o[0] == 0xFFFFFFFF and o[1] == 0 and o[2] == 0x55555555 and o[3] == 0


def test_task20_hillis_steele():
    n = 1024
    x = np.random.rand(n).astype(np.float32); o = cuda.device_array(n, np.float32)
    m.scan_hillis_steele[1, n](x, o)
    np.testing.assert_allclose(o.copy_to_host(), np.cumsum(x), atol=1e-2)


def test_task21_blelloch():
    n = 1000
    x = np.random.rand(n).astype(np.float32); o = cuda.device_array(n, np.float32)
    m.scan_blelloch_work_efficient[1, 512](x, o)
    np.testing.assert_allclose(o.copy_to_host(), np.cumsum(x), atol=1e-2)


def test_task22_histogram():
    n = big(1_000_000, 20_000)
    d = np.random.randint(0, 256, n).astype(np.uint8)
    bins = cuda.to_device(np.zeros(256, np.int32))
    m.histogram_privatized[4, 256](d, bins, 256)
    np.testing.assert_equal(bins.copy_to_host(), np.histogram(d, bins=256, range=(0, 256))[0])


def test_task23_work_queue():
    n = 3000
    q = np.random.randint(0, 100, n).astype(np.int32)
    out = cuda.to_device(np.full(n, -1, np.int32)); cnt = cuda.to_device(np.zeros(1, np.int32))
    m.dynamic_work_queue[(n + 255) // 256, 256](q, out, cnt)
    c = int(cnt.copy_to_host()[0]); ref = q[q % 3 == 0]
    assert c == len(ref)
    assert sorted(out.copy_to_host()[:c].tolist()) == sorted(ref.tolist())


def test_task24_cas_float_add():
    arr = np.zeros(4, np.float32)
    bits = cuda.to_device(arr.view(np.int32))
    n = 1024
    m.atomic_cas_float_add_kernel[4, 256](bits, 2, np.float32(0.5))
    res = bits.copy_to_host().view(np.float32)
    np.testing.assert_allclose(res[2], 0.5 * n, rtol=1e-4)


def test_task25_sparse_dot():
    n, nnz = 1000, 300
    dense = np.random.rand(n).astype(np.float32)
    idx = np.random.choice(n, nnz, replace=False).astype(np.int32)
    val = np.random.rand(nnz).astype(np.float32)
    r = cuda.to_device(np.zeros(1, np.float32))
    m.sparse_dot_product_atomic[2, 64](idx, val, dense, r)
    np.testing.assert_allclose(r.copy_to_host()[0], np.dot(dense[idx], val), rtol=1e-4)
