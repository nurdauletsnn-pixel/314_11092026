"""Logic self-test WITHOUT MPI: runs the 4 ranks as 4 Python threads with a tiny in-process MPI stand-in.
Only for machines that have no mpirun (e.g. a Mac without OpenMPI). The graded run is still `mpirun -np 4 ...`.
Usage: python3 selftest_mock_mpi.py
"""
import threading, queue, sys, numpy as np
import distributed_cuda_solver as ds

class Req:
    def __init__(self, fn=None): self.fn = fn
    def Wait(self):
        if self.fn: self.fn(); self.fn = None

class World:
    PROC_NULL, SUM, MAX = -2, "sum", "max"
    def __init__(s, n=4):
        s.n = n; s.q = {}; s.lock = threading.Lock(); s.bar = threading.Barrier(n); s.tl = threading.local(); s.box = {}
    def queue(s, k):
        with s.lock: return s.q.setdefault(k, queue.Queue())
    @property
    def COMM_WORLD(s): return s.tl.comm
    class Request:
        @staticmethod
        def Waitall(rs):
            for r in rs: r.Wait()

class Comm:
    def __init__(s, w, rank): s.w, s.rank = w, rank
    def Get_rank(s): return s.rank
    def Get_size(s): return s.w.n
    def bcast(s, obj, root=0):
        if s.rank == root: s.w.box["b"] = obj
        s.w.bar.wait(); v = s.w.box["b"]; s.w.bar.wait(); return v
    def Create_cart(s, dims, periods, reorder): return s
    def Get_coords(s, r): return [r // 2, r % 2]
    def Shift(s, axis, disp):
        r, c = divmod(s.rank, 2); P = s.w.PROC_NULL
        if axis == 0: return (P if r == 0 else s.rank - 2), (P if r == 1 else s.rank + 2)
        return (P if c == 0 else s.rank - 1), (P if c == 1 else s.rank + 1)
    def Isend(s, buf, dest, tag):
        if dest != s.w.PROC_NULL: s.w.queue((s.rank, dest, tag)).put(buf.copy())
        return Req()
    def Irecv(s, buf, source, tag):
        if source == s.w.PROC_NULL: return Req()
        def go(): buf[:] = s.w.queue((source, s.rank, tag)).get(timeout=900)
        return Req(go)
    def Barrier(s): s.w.bar.wait()
    def Allreduce(s, send, recv, op):
        s.w.bar.wait(); s.w.box[("a", s.rank)] = send.copy(); s.w.bar.wait()
        vals = [s.w.box[("a", r)] for r in range(s.w.n)]
        recv[:] = np.sum(vals, axis=0) if op == s.w.SUM else np.max(vals, axis=0)
        s.w.bar.wait()

if __name__ == "__main__":
    w = World(); ds.MPI = w
    errs = []
    def run(r):
        w.tl.comm = Comm(w, r)
        try: ds.run_solver("nurdauletsnn-pixel")
        except Exception as e:
            import traceback; traceback.print_exc(); errs.append(e)
    ts = [threading.Thread(target=run, args=(r,)) for r in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    sys.exit(1 if errs else 0)
