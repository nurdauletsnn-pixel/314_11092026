"""
sim_compat.py - makes warp intrinsics (shfl / vote / ballot / float bit-casts) work inside the
Numba CUDA *simulator*, which lacks them. Only active when NUMBA_ENABLE_CUDASIM=1; on a real GPU
this module does nothing. Emulation uses block-wide barriers, so every thread of the block must
reach the intrinsic (true for all kernels in this lab).
"""
import struct
import threading
from . import gpu_env

_WX = {}

if gpu_env.SIMULATED:
    from numba.cuda.simulator.kernelapi import FakeCUDAModule

    def _xchg(val):
        th = threading.current_thread()
        b = th.blockIdx
        d = _WX.setdefault((b.x, b.y, b.z), {})
        d[th.thread_id] = val
        th.syncthreads()
        return th, d

    def shfl_down_sync(self, mask, val, delta, width=32):
        th, d = _xchg(val)
        lane = th.thread_id % 32
        src = th.thread_id + delta if lane + delta < 32 else th.thread_id
        r = d[src]
        th.syncthreads()
        return r

    def shfl_sync(self, mask, val, src_lane, width=32):
        th, d = _xchg(val)
        r = d[(th.thread_id // 32) * 32 + src_lane]
        th.syncthreads()
        return r

    def ballot_sync(self, mask, pred):
        th, d = _xchg(bool(pred))
        base = (th.thread_id // 32) * 32
        r = sum((1 << l) for l in range(32) if d.get(base + l, False))
        th.syncthreads()
        return r

    def all_sync(self, mask, pred):
        th, d = _xchg(bool(pred))
        base = (th.thread_id // 32) * 32
        r = all(d.get(base + l, True) for l in range(32))
        th.syncthreads()
        return r

    def any_sync(self, mask, pred):
        th, d = _xchg(bool(pred))
        base = (th.thread_id // 32) * 32
        r = any(d.get(base + l, False) for l in range(32))
        th.syncthreads()
        return r

    def float_as_int(self, f):
        return struct.unpack("<i", struct.pack("<f", f))[0]

    def int_as_float(self, i):
        return struct.unpack("<f", struct.pack("<i", i))[0]

    def syncwarp(self, mask=0xFFFFFFFF):
        threading.current_thread().syncthreads()

    for _f in (shfl_down_sync, shfl_sync, ballot_sync, all_sync, any_sync,
               float_as_int, int_as_float, syncwarp):
        setattr(FakeCUDAModule, _f.__name__, _f)
