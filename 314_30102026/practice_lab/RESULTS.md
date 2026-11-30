# RESULTS - Practice Lab (Karp-Flatt diagnostics)

Student ID 230103358 | CPU: Apple M2 | logical cores: 8 | macOS-26.2-arm64-arm-64bit | Python 3.12.2

| Experiment Mode | T1 (s) | T2 (s) | T4 (s) | e(2) | e(4) | Architectural Diagnosis |
|---|---|---|---|---|---|---|
| A: Serial Tail | 3.678 | 2.128 | 1.365 | 0.157 | 0.162 | Constant e -> fixed Amdahl serialization (0.40 s sleep) |
| B: Lock Contention | 4.525 | 12.759 | 12.303 | 4.639 | 3.292 | Exploding e -> mutex & bus thrashing |
| C: Privatized State | 0.495 | 0.266 | 0.158 | 0.074 | 0.093 | Collapsed e -> linear scalability restored |

* A: e(4)/e(2) = 1.03 (flat e => algorithmic serial fraction).
* B: T4/T1 = 2.72; e grows 4.64 -> 3.29 (negative scaling => contention).
* C: E4 = 78.1% parallel efficiency after privatizing the counter.
