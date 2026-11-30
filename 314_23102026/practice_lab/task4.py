"""Practice Task 4 (CPU-only branch) - IPC pipe serialisation vs zero-copy shared memory."""
import multiprocessing as mp
from multiprocessing import shared_memory
import time
import numpy as np
from labcommon import *

SIZES = [100_000, 1_000_000, 10_000_000] if not QUICK else [100_000, 1_000_000]


def pipe_child(conn):
    arr = conn.recv()                          # Path A: pickled copy through an OS pipe
    conn.send(float(arr.sum()))


def shm_child(name, n, conn):
    shm = shared_memory.SharedMemory(name=name)
    arr = np.ndarray((n,), dtype=np.float64, buffer=shm.buf)   # Path B: zero-copy view
    conn.recv()                                                # wait until the parent filled the buffer
    conn.send(float(arr.sum()))
    del arr
    shm.close()


def path_a(data):
    parent, child = mp.Pipe()
    p = mp.Process(target=pipe_child, args=(child,)); p.start()
    t0 = time.perf_counter()
    parent.send(data); r = parent.recv()
    el = (time.perf_counter() - t0) * 1000
    p.join()
    return el, r


def path_b(data):
    shm = shared_memory.SharedMemory(create=True, size=data.nbytes)
    parent, child = mp.Pipe()
    p = mp.Process(target=shm_child, args=(shm.name, data.size, child)); p.start()
    t0 = time.perf_counter()
    np.ndarray(data.shape, dtype=data.dtype, buffer=shm.buf)[:] = data      # one memcpy into shared RAM
    parent.send("go")                                                       # tiny control message only
    r = parent.recv()
    el = (time.perf_counter() - t0) * 1000
    p.join(); shm.close(); shm.unlink()
    return el, r


def main():
    start_log(__file__, "task4")
    banner("TASK 4: IPC Overhead (CPU-only: no NVIDIA GPU)")
    print(f"{'N':>12} | {'Path A pipe/pickle (ms)':>24} | {'Path B shared_memory (ms)':>26} | A/B")
    for n in SIZES:
        data = np.random.default_rng(STUDENT_ID).random(n)
        ta, ra = path_a(data); tb, rb = path_b(data)
        assert abs(ra - rb) < 1e-6 * n
        print(f"{n:>12,} | {ta:>24.2f} | {tb:>26.2f} | {ta / tb:.1f}x")
    print("Path A serialises (pickle) and copies the array through a kernel pipe buffer; "
          "Path B maps the same physical pages into both processes.")


if __name__ == "__main__":
    mp.freeze_support()
    main()
