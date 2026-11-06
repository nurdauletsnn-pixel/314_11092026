# Gustafson's Law & Weak Scaling — Practice Repository

Parallel & Distributed Computing Architecture · Practice Task Sheet (ungraded) · Instructor: Sufyan bin Uzayr
Folder: `gustafson-law-practice/`

## Table of contents
1. [Core mathematical rules](#1-core-mathematical-rules)
2. [Architectural synthesis — when to design for weak scaling](#2-architectural-synthesis)
3. [Execution commands](#3-execution-commands)
4. [Artifact index (Tasks 01–25)](#4-artifact-index)
5. [Key findings per part](#5-key-findings)

## 1. Core mathematical rules

| Quantity | Formula |
|---|---|
| Amdahl (strong, fixed size) | `S_A(P) = 1/(s + (1−s)/P)`, `S_A → 1/s` |
| Gustafson (weak, fixed time) | `S(P) = P − α(P−1) = s + pP`, `s + p = 1` measured on the parallel run |
| Efficiency | `E_G = 1 − α + α/P → 1 − α`; `E_A = 1/(sP + 1 − s) → 0` |
| Link between the two serial fractions | `s_Amdahl = α/(α + P(1−α))` (Task 03) |
| Max tolerable α | `α_max = (P − S_req)/(P − 1)` (e.g. 0.0845 for P = 8192, S ≥ 7500) |
| Memory-bounded (Sun–Ni) | `S = (s + pG(P))/(s + pG(P)/P)` — G = 1 Amdahl, G = P Gustafson |
| With communication | `S_C = (s + pP)/(1 + C(P))`, `C = γ log P` → `E ~ 1/log P` |
| Isoefficiency of a Gustafson program | `W = Θ(P)` (optimal) |
| Energy | `E_P = T[S·P_active + α(P−1)P_idle]` |

## 2. Architectural synthesis

**Design for Gustafson weak scaling when**
* the user's goal is resolution / fidelity / sample count under a fixed deadline (climate, CFD,
  Monte Carlo, particle codes, ML data parallelism with larger batches);
* per-processor work can stay constant: surface-to-volume stays O(1/n) (stencils, Task 17),
  communication is nearest-neighbour or tree-based (O(log P)), and serial setup/I/O is O(1)
  or parallelised;
* memory per node is enough to hold the larger problem (Task 10).

**Design for strong scaling (Amdahl) when** the job is fixed (latency-critical queries, real-time
control, a given test-suite), when problem growth does not change the answer's value, or
when algorithmic complexity makes P-fold growth meaningless (O(N²) all-pairs, Task 18).

**Warning signs that Gustafson will not hold** (Tasks 12, 13, 20): iteration count grows with
size (CG/Jacobi), global collectives or all-to-all (FFT), bisection-limited networks, shared locks,
skewed/irregular workloads, memory-bandwidth saturation.

**Engineering rules of thumb**
1. Measure α *on the parallel machine* at the intended scale; report the frame of reference.
2. Cut O(P) serial work first (I/O, seeding, gather to rank 0) — each 1 pp of α costs ~1 % of the machine.
3. Prefer algorithms with better complexity before adding cores (Barnes–Hut vs all-pairs).
4. Check scaled efficiency with a communication model, not just a constant α.

## 3. Execution commands
```bash
pip install numpy matplotlib scipy
bash run_all.sh                                         # everything (Tasks 21–24)
python3 benchmarks/simulator.py --table 0.04 16 64 256 1024 4096 16384    # Task 06 check
python3 benchmarks/simulator.py --alphas 0.001 0.05 0.2 --pmax 65536     # Task 21
python3 benchmarks/weak_scale_bench/weak_bench.py --threads 1 2 4 6 8 --reps 5   # Task 22/23
python3 benchmarks/fit_gustafson.py && python3 benchmarks/plot_scaling.py         # Task 23/24
```

## 4. Artifact index

| Task | Artifact |
|---|---|
| 01 | [theory/task01_scaling_models.md](theory/task01_scaling_models.md) |
| 02 | [theory/task02_derivation.md](theory/task02_derivation.md) |
| 03 | [theory/task03_serial_invariance.md](theory/task03_serial_invariance.md) |
| 04 | [theory/task04_asymptotic_limits.md](theory/task04_asymptotic_limits.md) |
| 05 | [theory/task05_historical_ncube.md](theory/task05_historical_ncube.md) |
| 06 | [calculations/task06_parametric_table.md](calculations/task06_parametric_table.md) |
| 07 | [calculations/task07_tolerable_serial.md](calculations/task07_tolerable_serial.md) |
| 08 | [calculations/task08_cross_divergence.md](calculations/task08_cross_divergence.md) |
| 09 | [calculations/task09_multicomponent.md](calculations/task09_multicomponent.md) |
| 10 | [calculations/task10_memory_growth.md](calculations/task10_memory_growth.md) |
| 11 | [theory/task11_sun_ni_comparison.md](theory/task11_sun_ni_comparison.md) |
| 12 | [theory/task12_communication_penalty.md](theory/task12_communication_penalty.md) |
| 13 | [theory/task13_failure_cases.md](theory/task13_failure_cases.md) |
| 14 | [theory/task14_isoefficiency.md](theory/task14_isoefficiency.md) |
| 15 | [theory/task15_energy_scaling.md](theory/task15_energy_scaling.md) |
| 16 | [calculations/task16_gemm_scaling.md](calculations/task16_gemm_scaling.md) |
| 17 | [calculations/task17_stencil_scaling.md](calculations/task17_stencil_scaling.md) |
| 18 | [analysis/task18_nbody_scaling.md](analysis/task18_nbody_scaling.md) |
| 19 | [analysis/task19_monte_carlo.md](analysis/task19_monte_carlo.md) |
| 20 | [analysis/task20_graph_processing.md](analysis/task20_graph_processing.md) |
| 21 | [benchmarks/simulator.py](benchmarks/simulator.py), `benchmarks/simulator_output.csv`, [plots/amdahl_vs_gustafson.png](plots/amdahl_vs_gustafson.png) |
| 22 | [benchmarks/weak_scale_bench/](benchmarks/weak_scale_bench/) (`weak_bench.py`, `collect_hardware.py`, README) |
| 23 | `benchmarks/results.csv` (raw, generated by the run), [benchmarks/fit_gustafson.py](benchmarks/fit_gustafson.py) |
| 24 | `plots/scaling_comparison.png/.pdf`, [analysis/task24_hardware_audit.md](analysis/task24_hardware_audit.md), `benchmarks/plot_scaling.py`, `benchmarks/generate_audit.py` |
| 25 | this README |

## 5. Key findings
* **Part I** — Amdahl and Gustafson are the same arithmetic in two reference frames; the
  nCUBE result (≈1000× on 1024 processors with ≈0.4 % serial) is fully consistent with S = P − α(P−1) ≈ 1020.
* **Part II** — α = 0.04: S(16384) = 15 728.68, E = 0.9600; α_max = 0.08448 for S ≥ 7500 on 8192 cores;
  at α = 0.08, P = 128: Amdahl 11.47 vs Gustafson 117.84 (10.27×); 3-phase code α = 0.08, S(512) = 471.12, S(2048) = 1884.24;
  N_max = 5161 (64 nodes) / 10321 (512 nodes) for 16 B/point in 32 GiB nodes.
* **Part III** — Sun–Ni generalises both laws; communication growth turns E → 0 like 1/log P; the Gustafson isoefficiency is Θ(P);
  energy per unit work grows by at most 1 + ρα/(1−α).
* **Part IV** — GEMM: N ∝ P^{1/3}; 3-D stencil: constant comm/comp ratio; Barnes–Hut scales ~linearly in N, direct N-body only as √P;
  Monte Carlo: α dominated by O(1) setup and O(P) output, tree reduction negligible; graph analytics breaks weak scaling.
* **Part V** — reproducible simulator, benchmark, regression and plotting pipeline; run `bash run_all.sh` on your own hardware to produce the empirical dataset.
