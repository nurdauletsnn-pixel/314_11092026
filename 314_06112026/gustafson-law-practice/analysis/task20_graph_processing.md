# Task 20 — Parallel Graph Traversal & Irregular Workloads

## Why Gustafson's weak scaling is hard for BFS / PageRank on power-law graphs

### 1. "Scaling the problem" is ill-defined
For stencils, doubling the volume doubles work uniformly. For graphs one scales
`|V|` and `|E|` (Graph500 "scale" parameter: |V| = 2^scale, |E| = 16|V|), but diameter,
degree distribution and component structure change with size — the work per processor is
not guaranteed constant: BFS visits every edge once (O(|V|+|E|)), yet frontier shapes differ.

### 2. Irregular memory access
Each edge traversal is a random access into a vertex array: ~1 cache miss per edge.
Throughput is bound by memory latency/DRAM random-access rate (GTEPS), not FLOPS; adding
cores saturates memory controllers: per-node work rate stops being constant.
Arithmetic intensity ≈ 0.

### 3. Frontier imbalance (BFS)
Frontier size per level goes `1 → few → millions → few`. Early/late levels have too little
parallelism; the middle level is huge. Per-level barrier ⇒ `T = Σ_levels max_p(t_p)` — the
level count (diameter, small for power-law) is constant but each level needs a global sync
`O(log P)`; effective parallel fraction of the *time* is low.

### 4. Power-law degree skew (PageRank, BFS)
A few hub vertices have degree ~|V|^{0.5–1}. With 1-D vertex partitioning, the rank that owns
a hub does O(d_max) work: **load imbalance grows with graph size** and `T_P = max_p T_p`
rises with P. Remedies: 2-D (edge) partitioning, vertex delegation (hub replication),
degree-aware ordering.

### 5. Communication volume
Random partitioning cuts almost all edges: cut ≈ `(1 − 1/P)·|E|`. Per-processor traffic
`≈ |E|/P` — constant under weak scaling in *volume* but **all-to-all in pattern** ⇒
bisection-bound (Task 13 case B), message size small ⇒ latency/overhead-bound. Unlike
stencil halos (surface ∝ n²), graph cuts do not shrink relative to volume (no
surface-to-volume effect; "the surface IS the volume").

### 6. Data-dependent synchronisation
PageRank needs one global reduction per iteration (convergence test); BFS needs
level-synchronous termination detection; asynchronous variants need atomics → contention
on hub vertices.

### 7. Evaluation (stencil vs graph)

| Property | Dense LA / stencil | Power-law graph |
|---|---|---|
| Work/proc under N∝P | constant | varies (skew, diameter) |
| Locality | high (blocks, halos) | low (random) |
| Surface/volume | O(1/n) | ≈ 1 |
| Balance | static | dynamic, skewed |
| Bound by | FLOPs/bandwidth | latency, message rate |
| α(P) | ~constant | grows with P |

### Practical metric
Graph500 reports **TEPS** under weak scaling (scale ∝ log₂P): good results show
*sub-linear but steady* TEPS growth rather than constant time; α_eff is often 5–30 % and
rises with P ⇒ `S(P) ≪ P − α(P−1)` with fixed α. Hence graph analytics is the standard
example of a workload that is *weak-scaling-unfriendly* and rewarded by
algorithm-level fixes (direction-optimising BFS, 2-D partitioning, communication
aggregation).
