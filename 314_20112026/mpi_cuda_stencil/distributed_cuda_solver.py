"""CSS314 week 12 - 4-rank MPI + Numba-CUDA anisotropic reaction-diffusion solver.

Real run (Colab T4):   mpirun --allow-run-as-root --oversubscribe -np 4 python3 distributed_cuda_solver.py <github_user>
No NVIDIA driver (e.g. Mac): the Numba CUDA simulator is selected automatically and the problem is
shrunk (NLOCAL=32, STEPS=40) - only for checking the logic; the PTX audit is NOT possible there and
the manifest says so (ptx_audit_passed = false, simulated = true).
"""
import os, sys, json, math, time, hashlib, shutil, subprocess, ctypes.util

if "NUMBA_ENABLE_CUDASIM" not in os.environ and not (shutil.which("nvidia-smi") or ctypes.util.find_library("cuda")):
    os.environ["NUMBA_ENABLE_CUDASIM"] = "1"
SIMULATED = os.environ.get("NUMBA_ENABLE_CUDASIM") == "1"

import numpy as np
try:
    from mpi4py import MPI
except (ImportError, RuntimeError):   # lets the module be imported (and unit-tested with a mock) without MPI
    MPI = None
from numba import cuda, float64

TILE_DIM = 16
SHARED_DIM = TILE_DIM + 2
GLOBAL_N = 512 if not SIMULATED else 64            # global interior is GLOBAL_N x GLOBAL_N
NLOCAL = GLOBAL_N // 2                              # 256 on the real run
STEPS = 400 if not SIMULATED else 40
REPORT_EVERY = STEPS // 4                           # 100 on the real run
LAMBDA_DAMP = 0.15
PTX_TOKENS = ("st.shared.f64", "ld.shared.f64", "bar.sync")


def get_gpu_uuid() -> str:
    try:
        out = subprocess.check_output(["nvidia-smi", "--query-gpu=uuid", "--format=csv,noheader"], encoding="utf-8")
        return out.strip().splitlines()[0].strip()
    except Exception:
        return "SIMULATOR-NO-GPU-UUID"


def derive_student_seed(github_user: str, gpu_uuid: str) -> int:
    return int(hashlib.sha256(f"{github_user.strip()}::{gpu_uuid}".encode("utf-8")).hexdigest()[:16], 16)


# ====================== TASK 1 ======================
def init_distributed_context(github_user: str):
    assert github_user and github_user != "REPLACE_WITH_YOUR_GITHUB_USERNAME", "Set a real GitHub username."
    comm = MPI.COMM_WORLD
    rank, size = comm.Get_rank(), comm.Get_size()
    if size != 4:
        raise RuntimeError(f"Expected exactly 4 MPI ranks (2x2 grid), got {size}.")
    cuda.select_device(0)
    gpu_uuid = get_gpu_uuid() if rank == 0 else None
    gpu_uuid = comm.bcast(gpu_uuid, root=0)
    seed = derive_student_seed(github_user, gpu_uuid)
    cart = comm.Create_cart(dims=[2, 2], periods=[False, False], reorder=False)
    row_rank, col_rank = cart.Get_coords(cart.Get_rank())
    nbr_up, nbr_down = cart.Shift(0, 1)         # (source, dest) = (row-1, row+1)
    nbr_left, nbr_right = cart.Shift(1, 1)
    return {"comm": comm, "cart": cart, "rank": cart.Get_rank(), "size": size, "row_rank": row_rank,
            "col_rank": col_rank, "up": nbr_up, "down": nbr_down, "left": nbr_left, "right": nbr_right,
            "gpu_uuid": gpu_uuid, "seed": seed}


# ====================== TASK 2 ======================
def initialize_subdomains(ctx):
    n, N = NLOCAL, GLOBAL_N
    h = 1.0 / (N + 1)
    rng = np.random.default_rng(ctx["seed"] % (2 ** 32))
    n_pulses = 3
    cx = rng.uniform(0.25, 0.75, n_pulses); cy = rng.uniform(0.25, 0.75, n_pulses)
    amp = rng.uniform(0.6, 1.0, n_pulses); sig = rng.uniform(0.06, 0.12, n_pulses)
    sx, sy = rng.uniform(0.3, 0.7, 2)
    ii = np.arange(n + 2)
    gi = ctx["row_rank"] * n + ii                 # global row index of local row i  (0 and N+1 are physical walls)
    gj = ctx["col_rank"] * n + ii
    y = (gi / (N + 1))[:, None] * np.ones((1, n + 2))
    x = np.ones((n + 2, 1)) * (gj / (N + 1))[None, :]
    kappa = 0.16 + 0.08 * np.sin(2 * np.pi * x + (ctx["seed"] & 7)) * np.cos(2 * np.pi * y)     # in [0.08, 0.24]
    u = np.zeros((n + 2, n + 2))
    for k in range(n_pulses):
        u += amp[k] * np.exp(-((x - cx[k]) ** 2 + (y - cy[k]) ** 2) / (2 * sig[k] ** 2))
    S = 0.05 * np.exp(-((x - sx) ** 2 + (y - sy) ** 2) / (2 * 0.05 ** 2))
    if ctx["up"] == MPI.PROC_NULL:    u[0, :] = 0.0
    if ctx["down"] == MPI.PROC_NULL:  u[n + 1, :] = 0.0
    if ctx["left"] == MPI.PROC_NULL:  u[:, 0] = 0.0
    if ctx["right"] == MPI.PROC_NULL: u[:, n + 1] = 0.0
    return u, kappa, S, float(kappa.max())


# ====================== TASK 3 ======================
@cuda.jit
def pack_halos_kernel(u, send, n):
    """send = [row1 | row n | col1 | col n], each of length n (owned cells only)."""
    t = cuda.grid(1)
    if t < n:
        send[t] = u[1, t + 1]
        send[n + t] = u[n, t + 1]
        send[2 * n + t] = u[t + 1, 1]
        send[3 * n + t] = u[t + 1, n]


@cuda.jit
def unpack_halos_kernel(u, recv, n, has_up, has_down, has_left, has_right):
    """recv = [from_up | from_down | from_left | from_right]; writes ghost row/col 0 and n+1."""
    t = cuda.grid(1)
    if t < n:
        if has_up:    u[0, t + 1] = recv[t]
        if has_down:  u[n + 1, t + 1] = recv[n + t]
        if has_left:  u[t + 1, 0] = recv[2 * n + t]
        if has_right: u[t + 1, n + 1] = recv[3 * n + t]


def exchange_halos_async(ctx, h_send, h_recv, n):
    """Post tag-matched non-blocking Irecv/Isend for the four neighbours. Returns the request list.
    Tags: 0 = travelling up, 1 = down, 2 = left, 3 = right (receiver uses the same tag as the sender)."""
    cart, reqs = ctx["cart"], []
    seg = lambda b, k: b[k * n:(k + 1) * n]
    # (neighbour, recv segment index, recv tag, send segment index, send tag)
    plan = [(ctx["up"], 0, 1, 0, 0), (ctx["down"], 1, 0, 1, 1), (ctx["left"], 2, 3, 2, 2), (ctx["right"], 3, 2, 3, 3)]
    for nbr, rseg, rtag, sseg, stag in plan:
        reqs.append(cart.Irecv(seg(h_recv, rseg), source=nbr, tag=rtag))
    for nbr, rseg, rtag, sseg, stag in plan:
        reqs.append(cart.Isend(seg(h_send, sseg), dest=nbr, tag=stag))
    return reqs


# ====================== TASK 4 ======================
@cuda.jit
def tiled_stencil_kernel(u, unew, kappa, src, r_start, r_end, c_start, c_end, dt, inv_dx2, inv_dy2, lam):
    smem = cuda.shared.array((SHARED_DIM, SHARED_DIM), dtype=float64)
    tx = cuda.threadIdx.x
    ty = cuda.threadIdx.y
    gi = r_start + cuda.blockIdx.y * TILE_DIM + ty
    gj = c_start + cuda.blockIdx.x * TILE_DIM + tx
    H = u.shape[0]
    W = u.shape[1]
    if gi < H and gj < W:
        smem[ty + 1, tx + 1] = u[gi, gj]
    else:
        smem[ty + 1, tx + 1] = 0.0
    if ty == 0:
        smem[0, tx + 1] = u[gi - 1, gj] if (gi >= 1 and gj < W) else 0.0
    if ty == TILE_DIM - 1:
        smem[TILE_DIM + 1, tx + 1] = u[gi + 1, gj] if (gi + 1 < H and gj < W) else 0.0
    if tx == 0:
        smem[ty + 1, 0] = u[gi, gj - 1] if (gj >= 1 and gi < H) else 0.0
    if tx == TILE_DIM - 1:
        smem[ty + 1, TILE_DIM + 1] = u[gi, gj + 1] if (gj + 1 < W and gi < H) else 0.0
    cuda.syncthreads()
    if gi < r_end and gj < c_end:
        c = smem[ty + 1, tx + 1]
        up = smem[ty, tx + 1]
        dn = smem[ty + 2, tx + 1]
        lf = smem[ty + 1, tx]
        rt = smem[ty + 1, tx + 2]
        kc = kappa[gi, gj]
        k_up = 0.5 * (kappa[gi - 1, gj] + kc)
        k_dn = 0.5 * (kappa[gi + 1, gj] + kc)
        k_lf = 0.5 * (kappa[gi, gj - 1] + kc)
        k_rt = 0.5 * (kappa[gi, gj + 1] + kc)
        lap = (k_dn * (dn - c) - k_up * (c - up)) * inv_dx2 + (k_rt * (rt - c) - k_lf * (c - lf)) * inv_dy2
        unew[gi, gj] = c + dt * (lap - lam * c * c * c + src[gi, gj])


def _grid(r0, r1, c0, c1):
    return (((c1 - c0) + TILE_DIM - 1) // TILE_DIM, ((r1 - r0) + TILE_DIM - 1) // TILE_DIM), (TILE_DIM, TILE_DIM)


def launch_stencil(stream, d, r0, r1, c0, c1, p):
    if r1 <= r0 or c1 <= c0:
        return
    g, b = _grid(r0, r1, c0, c1)
    tiled_stencil_kernel[g, b, stream](d["u"], d["un"], d["k"], d["S"], r0, r1, c0, c1, p["dt"], p["inv_dx2"], p["inv_dy2"], LAMBDA_DAMP)


def _stage_a(ctx, d, st):
    n = NLOCAL
    pack_halos_kernel[(n + 127) // 128, 128, st](d["u"], d["send"], n)
    d["send"].copy_to_host(ctx["h_send"], stream=st)


def _stage_c_exchange_done(ctx, d, reqs, st):
    n = NLOCAL
    MPI.Request.Waitall(reqs)
    d["recv"].copy_to_device(ctx["h_recv"], stream=st)
    unpack_halos_kernel[(n + 127) // 128, 128, st](d["u"], d["recv"], n, ctx["up"] != MPI.PROC_NULL,
                                                   ctx["down"] != MPI.PROC_NULL, ctx["left"] != MPI.PROC_NULL,
                                                   ctx["right"] != MPI.PROC_NULL)


def step_serialized(ctx, d, p, s_main):
    n = NLOCAL
    _stage_a(ctx, d, s_main); s_main.synchronize()
    reqs = exchange_halos_async(ctx, ctx["h_send"], ctx["h_recv"], n)
    _stage_c_exchange_done(ctx, d, reqs, s_main); s_main.synchronize()
    launch_stencil(s_main, d, 1, n + 1, 1, n + 1, p)               # whole owned block after the ghosts arrived
    s_main.synchronize()
    d["u"], d["un"] = d["un"], d["u"]


def step_overlapped(ctx, d, p, s_bnd, s_int):
    n = NLOCAL
    _stage_a(ctx, d, s_bnd)                                         # Stage A
    s_bnd.synchronize()                                             # Stage B
    reqs = exchange_halos_async(ctx, ctx["h_send"], ctx["h_recv"], n)
    launch_stencil(s_int, d, 2, n, 2, n, p)                         # deep interior overlaps with MPI
    _stage_c_exchange_done(ctx, d, reqs, s_bnd)                     # Stage C
    launch_stencil(s_bnd, d, 1, 2, 1, n + 1, p)                     # row 1
    launch_stencil(s_bnd, d, n, n + 1, 1, n + 1, p)                 # row n
    launch_stencil(s_bnd, d, 2, n, 1, 2, p)                         # col 1
    launch_stencil(s_bnd, d, 2, n, n, n + 1, p)                     # col n
    s_bnd.synchronize(); s_int.synchronize()
    d["u"], d["un"] = d["un"], d["u"]


# ====================== TASK 5 ======================
def _setup_device(ctx, u0, k0, S0):
    n = NLOCAL
    d = {"u": cuda.to_device(u0.copy()), "un": cuda.to_device(u0.copy()), "k": cuda.to_device(k0), "S": cuda.to_device(S0),
         "send": cuda.device_array(4 * n, dtype=np.float64), "recv": cuda.device_array(4 * n, dtype=np.float64)}
    return d


def _reductions(ctx, d, p, step):
    cart = ctx["cart"]
    u = d["u"].copy_to_host(); prev = d["un"].copy_to_host()          # after the swap `un` holds step-1
    n = NLOCAL
    loc = np.array([u[1:n + 1, 1:n + 1].sum() * p["dx"] * p["dy"]], dtype=np.float64)
    res = np.array([((u[1:n + 1, 1:n + 1] - prev[1:n + 1, 1:n + 1]) ** 2).sum() * p["dx"] * p["dy"]], dtype=np.float64)
    E = np.zeros(1); R = np.zeros(1)
    cart.Allreduce(loc, E, op=MPI.SUM)
    cart.Allreduce(res, R, op=MPI.SUM)
    return float(E[0]), float(math.sqrt(R[0]))


def _run_mode(ctx, mode, u0, k0, S0, p, steps=None, quiet=False):
    steps = steps or STEPS
    d = _setup_device(ctx, u0, k0, S0)
    s_bnd, s_int = cuda.stream(), cuda.stream()
    trace = [(0, _reductions(ctx, d, p, 0)[0], 0.0)]
    cuda.synchronize(); ctx["cart"].Barrier()
    t0 = time.perf_counter()
    for step in range(1, steps + 1):
        if mode == "serialized":
            step_serialized(ctx, d, p, s_bnd)
        else:
            step_overlapped(ctx, d, p, s_bnd, s_int)
        if step % REPORT_EVERY == 0 and not quiet:
            E, R = _reductions(ctx, d, p, step)
            trace.append((step, E, R))
            if ctx["rank"] == 0:
                print(f"[{mode:10s}] step {step:4d}  E = {E:.12e}  ||du||_2 = {R:.6e}", flush=True)
    cuda.synchronize(); ctx["cart"].Barrier()
    ms = (time.perf_counter() - t0) * 1e3
    return d["u"].copy_to_host(), ms, trace


def ptx_audit():
    if SIMULATED:
        return {"available": False, "reason": "Numba CUDA simulator: no PTX is generated", "counts": {}, "passed": False}
    asm = tiled_stencil_kernel.inspect_asm()
    text = "\n".join(asm.values()) if isinstance(asm, dict) else str(asm)
    counts = {t: text.count(t) for t in PTX_TOKENS}
    return {"available": True, "counts": counts, "passed": all(v > 0 for v in counts.values())}


def run_solver(github_user: str):
    ctx = init_distributed_context(github_user)
    rank = ctx["rank"]
    u0, k0, S0, kmax = initialize_subdomains(ctx)
    n = NLOCAL
    dx = dy = 1.0 / (GLOBAL_N + 1)
    kmax_g = kmax_global(ctx, kmax)                  # collective: must be called by EVERY rank
    dt_max = dx * dx / (4.0 * kmax_g)
    p = {"dx": dx, "dy": dy, "inv_dx2": 1 / dx ** 2, "inv_dy2": 1 / dy ** 2, "dt": 0.4 * dt_max}
    ctx["h_send"] = cuda.pinned_array(4 * n, dtype=np.float64)
    ctx["h_recv"] = cuda.pinned_array(4 * n, dtype=np.float64)
    if rank == 0:
        print(f"ranks=4 (2x2) | sim={SIMULATED} | local {n}x{n} (+halo) | steps={STEPS} | dt={p['dt']:.3e} | dt_max={dt_max:.3e} | "
              f"kappa_max={kmax_g:.4f} | seed={ctx['seed']:#018x}", flush=True)
    for m in ("serialized", "overlapped"):          # untimed 2-step warm-up so JIT compilation is excluded from both timings
        _run_mode(ctx, m, u0, k0, S0, p, steps=2, quiet=True)
    uS, ms_ser, tr_ser = _run_mode(ctx, "serialized", u0, k0, S0, p)
    uO, ms_ovl, tr_ovl = _run_mode(ctx, "overlapped", u0, k0, S0, p)
    local_diff = float(np.max(np.abs(uS[1:n + 1, 1:n + 1] - uO[1:n + 1, 1:n + 1])))
    diff = np.zeros(1); ctx["cart"].Allreduce(np.array([local_diff]), diff, op=MPI.MAX)
    ms_s = np.zeros(1); ms_o = np.zeros(1)
    ctx["cart"].Allreduce(np.array([ms_ser]), ms_s, op=MPI.MAX); ctx["cart"].Allreduce(np.array([ms_ovl]), ms_o, op=MPI.MAX)
    audit = ptx_audit()
    if rank == 0:
        energies = [e for _, e, _ in tr_ovl]
        monotone = all(b <= a + 1e-15 for a, b in zip(energies, energies[1:]))
        parity_ok = bool(diff[0] < 1e-12)
        manifest = {
            "GITHUB_USERNAME": github_user, "mpi_ranks": 4, "cart_dims": [2, 2], "instance_seed": ctx["seed"],
            "gpu_uuid": ctx["gpu_uuid"], "simulated": SIMULATED,
            "global_grid": [GLOBAL_N, GLOBAL_N], "local_padded_shape": [n + 2, n + 2], "steps": STEPS,
            "dt": p["dt"], "dx": dx, "kappa_max": kmax_g, "dt_max": dt_max,
            "serialized_ms": float(ms_s[0]), "overlapped_ms": float(ms_o[0]),
            "overlap_speedup": float(ms_s[0] / ms_o[0]),
            "energy_trace": [{"step": s, "energy": e, "l2_residual": r} for s, e, r in tr_ovl],
            "energy_monotone_nonincreasing": monotone,
            "parity_max_diff": float(diff[0]), "parity_passed": parity_ok,
            "ptx_audit": audit, "ptx_audit_passed": audit["passed"],
            "forbidden_gather_used": False,
        }
        with open("submission_manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        print(json.dumps({k: manifest[k] for k in ("serialized_ms", "overlapped_ms", "parity_max_diff", "ptx_audit_passed", "simulated")}, indent=2))
        print("wrote submission_manifest.json")


def kmax_global(ctx, local_kmax):
    out = np.zeros(1)
    ctx["cart"].Allreduce(np.array([local_kmax]), out, op=MPI.MAX)
    return float(out[0])


if __name__ == "__main__":
    user = sys.argv[1] if len(sys.argv) > 1 else "nurdauletsnn-pixel"
    run_solver(user)
