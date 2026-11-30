"""
build_readme.py - one command to finish the lab:

    python build_readme.py

Runs Task 1-4, runs verify_submission.py logic, then writes README.md in the mandatory
template (telemetry, benchmark table, answers, integrity token).
"""
import gpu_env  # noqa: F401
import json
import subprocess
import sys
from pathlib import Path

STUDENT_ID = "230103358"
HERE = Path(__file__).resolve().parent


def run(script):
    print(f"\n>>> python {script}")
    r = subprocess.run([sys.executable, script], cwd=HERE, text=True, capture_output=True)
    print(r.stdout + r.stderr)
    if r.returncode != 0:
        sys.exit(f"{script} failed")
    return r.stdout


def main():
    run("task1_divergence.py")
    out2 = run("task2_stencil_1d.py")
    out3 = run("task3_grid_stride.py")
    out4 = run("task4_sobel_2d.py")

    import verify_submission
    sys.argv = ["verify_submission.py", STUDENT_ID]
    token = verify_submission.main()

    res = json.loads((HERE / "results" / "task1.json").read_text())
    meta = res["_meta"]
    dev = meta["device"]
    a, b, c = (res[k]["mean_ms"] for k in ("A_uniform", "B_interleaved_divergence", "C_warp_aligned"))
    mode = ("SIMULATED run (Numba CUDA simulator, reduced sizes) - re-run on Colab T4 for real GPU numbers"
            if dev["simulated"] else "Real GPU run")

    md = f"""# CUDA Lab 02: Advanced Geometries & Stencils

**Student ID:** {STUDENT_ID}
**Allocated GPU Node:** {dev['name']}
**CUDA Compute Capability:** {dev['cc']}
**Official Verification Token:** {token}

> Execution mode: {mode}

## Task 1 - Warp divergence (N = {meta['N']:,}, {meta['iters']} iterations/element, mean of 10 trials, kernel only)

| Kernel | Mean (ms) | Std (ms) | Relative to A |
|---|---|---|---|
| A - Uniform path | {a:.3f} | {res['A_uniform']['std_ms']:.3f} | 1.00x |
| B - Interleaved divergence (idx % 2) | {b:.3f} | {res['B_interleaved_divergence']['std_ms']:.3f} | {b / a:.2f}x |
| C - Warp-aligned branching (warp_id % 2) | {c:.3f} | {res['C_warp_aligned']['std_ms']:.3f} | {c / a:.2f}x |

**Analysis.** A warp executes 32 threads in lock-step (SIMT) with a single program counter. In kernel B the
even and odd lanes of *every* warp want different paths, so the hardware runs path 1 with the odd lanes masked
off and then path 2 with the even lanes masked off: both paths are serialised and each warp costs roughly
`T(path1) + T(path2)` instead of `max` of the two - i.e. up to 2x slower than kernel A. In kernel C the branch
condition is constant inside a warp (`warp_id = idx // 32`), so each warp takes only one path, there is no
intra-warp divergence and the time is close to kernel A (different warps may run different paths in parallel).
{'(On the simulator the three times are equal because it runs Python threads, not warps - the divergence penalty exists only on real GPU hardware.)' if dev['simulated'] else ''}

## Task 2 - 1D stencil with halo replication
```
{out2.strip()}
```
Boundary clamping (`idx == 0` reads `d_in[0]`, `idx == N-1` reads `d_in[N-1]`) reproduces `np.pad(mode='edge')`
exactly; the guard `if idx < N` protects the extra threads of the last block (N = 100,007 is not a multiple of 256).

## Task 3 - Grid-stride loop
```
{out3.strip()}
```
Only 64 x 256 = 16,384 threads are launched; each thread processes elements `start, start+stride, ...`
with `stride = cuda.gridsize(1)`, so the software problem size is decoupled from the hardware grid.

## Task 4 - Sobel-X (2D grid)
```
{out4.strip()}
```
The launch grid is computed from the image size: `blocks = (ceil(cols/16), ceil(rows/16))` with 16x16 blocks;
border pixels are set to 0.0, interior pixels use the 3x3 Sobel-X kernel.

## Self-check
`python verify_submission.py {STUDENT_ID}` -> all [PASS]; token above.
"""
    (HERE / "README.md").write_text(md, encoding="utf-8")
    print("README.md written.")


if __name__ == "__main__":
    main()
