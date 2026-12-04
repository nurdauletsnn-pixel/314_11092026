"""Task 4 - iso-work N-body weak scaling, N(p) = round(sqrt(p) * N1), 25 timesteps.
Variant 'ipc'  : full coordinate arrays serialised through Pool.map at every timestep.
Variant 'shm'  : zero-copy multiprocessing.shared_memory + multiprocessing.Barrier(p), double-buffered positions.
Both variants run the identical arithmetic -> identical SHA-256 of the final positions."""
import math, multiprocessing as mp, os, platform, random, sys, time
from array import array
from multiprocessing import shared_memory
from gsl_common import *

STEPS = 25
DT = 1e-3
EPS = 1e-2


def initial_state(n):
    rng = random.Random(int(sha256_hex(platform.node(), login(), "nbody", n), 16))
    pos = array("d", [rng.random() for _ in range(3 * n)])         # x[0:n] y[n:2n] z[2n:3n]
    vel = array("d", bytes(8 * 3 * n))
    return pos, vel


def force_step(lo, hi, X, Y, Z, VX, VY, VZ, gm):
    """Advance particles [lo,hi): X,Y,Z full position lists, V* velocity lists for the slice."""
    nx, ny, nz, nvx, nvy, nvz = [], [], [], [], [], []
    sqrt = math.sqrt
    for i in range(lo, hi):
        xi, yi, zi = X[i], Y[i], Z[i]
        ax = ay = az = 0.0
        for xj, yj, zj in zip(X, Y, Z):
            dx = xj - xi
            dy = yj - yi
            dz = zj - zi
            r2 = dx * dx + dy * dy + dz * dz + EPS
            inv = gm / (r2 * sqrt(r2))
            ax += dx * inv
            ay += dy * inv
            az += dz * inv
        vx = VX[i - lo] + ax * DT
        vy = VY[i - lo] + ay * DT
        vz = VZ[i - lo] + az * DT
        nvx.append(vx); nvy.append(vy); nvz.append(vz)
        nx.append(xi + vx * DT); ny.append(yi + vy * DT); nz.append(zi + vz * DT)
    return nx, ny, nz, nvx, nvy, nvz


def bounds(n, p, w):
    return n * w // p, n * (w + 1) // p


# ---------------------------------------------------------------- variant (a): IPC via Pool.map
def ipc_task(args):
    lo, hi, X, Y, Z, VX, VY, VZ, gm = args
    t0 = time.perf_counter_ns()
    out = force_step(lo, hi, X.tolist(), Y.tolist(), Z.tolist(), VX.tolist(), VY.tolist(), VZ.tolist(), gm)
    return os.getpid(), time.perf_counter_ns() - t0, [array("d", a) for a in out]


def run_ipc(p, n):
    gm = 1.0 / n
    t0 = time.perf_counter()
    pos, vel = initial_state(n)
    pool = mp.get_context("spawn").Pool(p)
    pool.map(_noop, range(p), chunksize=1)
    t1 = time.perf_counter()
    X, Y, Z = pos[0:n], pos[n:2 * n], pos[2 * n:3 * n]
    VX, VY, VZ = vel[0:n], vel[n:2 * n], vel[2 * n:3 * n]
    pids, worker_ns, assemble = set(), [0] * p, 0.0
    for _ in range(STEPS):
        jobs = [(*bounds(n, p, w), X, Y, Z, VX[bounds(n, p, w)[0]:bounds(n, p, w)[1]],
                 VY[bounds(n, p, w)[0]:bounds(n, p, w)[1]], VZ[bounds(n, p, w)[0]:bounds(n, p, w)[1]], gm) for w in range(p)]
        outs = pool.map(ipc_task, jobs, chunksize=1)
        a0 = time.perf_counter()
        X, Y, Z, VX, VY, VZ = [array("d") for _ in range(6)]
        for w, (pid, ns, parts) in enumerate(outs):
            pids.add(pid)
            worker_ns[w] += ns
            for dst, src in zip((X, Y, Z, VX, VY, VZ), parts):
                dst.extend(src)
        assemble += time.perf_counter() - a0
    t2 = time.perf_counter()
    pool.close()
    pool.join()
    t3 = time.perf_counter()
    final = array("d")
    final.extend(X); final.extend(Y); final.extend(Z)
    digest = sha256_hex(final.tobytes())
    return digest, {"setup": (t1 - t0) + (t3 - t2), "parallel": t2 - t1}, t3, sorted(pids), worker_ns, assemble


def _noop(_):
    time.sleep(0.1)
    return os.getpid()


# ---------------------------------------------------------------- variant (b): shared memory + Barrier
def shm_worker(w, p, n, pos_name, vel_name, barrier, gate, q):
    pos_shm, vel_shm = shared_memory.SharedMemory(name=pos_name), shared_memory.SharedMemory(name=vel_name)
    pos, vel = pos_shm.buf.cast("d"), vel_shm.buf.cast("d")
    lo, hi = bounds(n, p, w)
    gm = 1.0 / n
    before = ru_self()
    gate.wait()
    t0 = time.perf_counter_ns()
    for s in range(STEPS):
        cur, nxt = (s % 2) * 3 * n, ((s + 1) % 2) * 3 * n
        X, Y, Z = (pos[cur + k * n: cur + (k + 1) * n].tolist() for k in range(3))
        VX, VY, VZ = (vel[k * n + lo: k * n + hi].tolist() for k in range(3))
        out = force_step(lo, hi, X, Y, Z, VX, VY, VZ, gm)
        for k in range(3):
            pos[nxt + k * n + lo: nxt + k * n + hi] = array("d", out[k])
            vel[k * n + lo: k * n + hi] = array("d", out[3 + k])
        barrier.wait()
    ns = time.perf_counter_ns() - t0
    ru = ru_delta(ru_self(), before)
    pos.release(); vel.release(); pos_shm.close(); vel_shm.close()
    q.put({"pid": os.getpid(), "worker_id": w, "t_ns": ns, "ru": ru})


def run_shm(p, n):
    ctx = mp.get_context("spawn")
    t0 = time.perf_counter()
    pos0, vel0 = initial_state(n)
    pos_shm = shared_memory.SharedMemory(create=True, size=2 * 3 * n * 8)
    vel_shm = shared_memory.SharedMemory(create=True, size=3 * n * 8)
    pos, vel = pos_shm.buf.cast("d"), vel_shm.buf.cast("d")
    pos[0:3 * n] = pos0
    vel[0:3 * n] = vel0
    barrier, gate, q = ctx.Barrier(p), ctx.Barrier(p + 1), ctx.Queue()
    procs = [ctx.Process(target=shm_worker, args=(w, p, n, pos_shm.name, vel_shm.name, barrier, gate, q)) for w in range(p)]
    for pr in procs:
        pr.start()
    gate.wait()
    t1 = time.perf_counter()
    res = [q.get() for _ in range(p)]
    t2 = time.perf_counter()
    for pr in procs:
        pr.join()
    final_off = (STEPS % 2) * 3 * n
    final = array("d", bytes(8 * 3 * n))
    t3 = time.perf_counter()                       # teardown of processes done; reduce starts
    final[0:3 * n] = array("d", pos[final_off:final_off + 3 * n].tolist())
    digest = sha256_hex(final.tobytes())
    t4 = time.perf_counter()
    pos.release(); vel.release()
    pos_shm.close(); vel_shm.close(); pos_shm.unlink(); vel_shm.unlink()
    t5 = time.perf_counter()
    return digest, {"setup": (t1 - t0) + (t3 - t2) + (t5 - t4), "parallel": t2 - t1, "reduce": t4 - t3}, res


# ---------------------------------------------------------------- driver
def main():
    force = "--force" in sys.argv
    prepare_log("task4", force)

    def kern(units):
        m = max(2, int(math.sqrt(units)))
        pos, _ = initial_state(m)
        force_step(0, m, pos[0:m].tolist(), pos[m:2 * m].tolist(), pos[2 * m:3 * m].tolist(), [0.0] * m, [0.0] * m, [0.0] * m, 1.0 / m)

    pairs, cal = calibrate(kern, target(160.0) / STEPS, 40_000)
    n1 = max(8, int(math.sqrt(pairs)))
    cal["N1"] = n1
    save_calibration("task4", cal)
    print(f"calibration: N1 = {n1} particles (T1 target {target(160.0):.0f}s over {STEPS} steps)", flush=True)
    ref = Ref()
    for p in PS:
        n = int(round(math.sqrt(p) * n1))
        for variant in ("ipc", "shm"):
            c0, s0 = ru_children(), ru_self()
            if variant == "ipc":
                digest, ph, t3, pids, wns, assemble = run_ipc(p, n)
                results = [{"pid": pids[min(i, len(pids) - 1)], "worker_id": i, "t_ns": wns[i], "ru": {"utime": 0.0, "stime": 0.0, "nvcsw": 0, "nivcsw": 0, "maxrss_mb": 0.0}} for i in range(p)]
                ru_c, ru_p = finish_reduce(ph, t3, c0, s0)
                extra = assemble
                for r in results:
                    r["ru"] = {"utime": ru_c["utime"] / p, "stime": ru_c["stime"] / p, "nvcsw": ru_c["nvcsw"] // p,
                               "nivcsw": ru_c["nivcsw"] // p, "maxrss_mb": ru_c["maxrss_mb"]}      # pool children aggregate / p
                wpids = pids
            else:
                digest, ph, results = run_shm(p, n)
                ru_c, ru_p = ru_delta(ru_children(), c0), ru_delta(ru_self(), s0)
                extra, wpids = 0.0, sorted(r["pid"] for r in results)
            w_ratio = (n / n1) ** 2
            rec = build_record("task4", variant, p, 1, w_ratio, {"N1": n1, "N": n, "steps": STEPS, "pairs_per_step": n * n}, ph,
                               results, digest, {"mechanism": "Pool.map" if variant == "ipc" else "SharedMemory+Barrier", "ru_workers_source": "RUSAGE_CHILDREN split evenly" if variant == "ipc" else "per-worker getrusage"}, ref,
                               extra_serial=extra, ru_children_delta=ru_c, ru_parent_delta=ru_p, worker_pids=wpids)
            append_jsonl("task4", rec)
            print(line(rec), flush=True)
    print("task4 done -> logs/task4.jsonl")


if __name__ == "__main__":
    main()
