# RESULTS_B - Variant B (Granularity & IPC Contention)

Student ID 230103358 | CPU: Apple M2 | logical cores: 8 | macOS-26.2-arm64-arm-64bit | Python 3.12.2

| Configuration | T1 (s) | T2 (s) | T4 (s) | T8 (s) | S8 | e(2) | e(8) | Verdict |
|---|---|---|---|---|---|---|---|---|
| A: Micro (k=1) | 19.145 | 17.283 | 18.742 | 18.782 | 1.02 | 0.805 | 0.978 | Master dispatch serialization |
| A: Coarse (k=10000) | 6.382 | 3.266 | 1.793 | 1.419 | 4.50 | 0.023 | 0.111 | Healthy strong scaling (reference) |
| B: Queue Choke | 2.588 | 3.665 | 3.647 | 4.043 | 0.64 | 1.832 | 1.642 | IPC lock contention explosion |
| C: Buffered Batch | 0.474 | 0.269 | 0.175 | 0.181 | 2.62 | 0.135 | 0.294 | Amortized synchronization |

Karp-Flatt e(p) = (p*Tp/T1 - 1)/(p - 1). Flat e => serial fraction; surging e => lock/IPC thrashing.
