# ANALYSIS - Cache Line & False Sharing (student 230103358, git `nurdauletsnn-pixel`)

Host: Apple M2 | 8 logical cores | reported coherency line 128 B | 4 threads x 60,000,000 updates | instance seed 0xbe950a0d4c062704 | core pinning not supported by this OS (macOS has no sched_setaffinity).

## Measured data

| layout | bytes apart | elapsed ns | ns / update (per thread) | vol. cs | invol. cs |
|---|---|---|---|---|---|
| stride_1 | 8 | 170,937,500 | 2.849 | 0 | 380 |
| stride_4 | 32 | 175,287,333 | 2.921 | 0 | 734 |
| stride_8 | 64 | 165,824,292 | 2.764 | 0 | 341 |
| stride_16 | 128 | 164,496,834 | 2.742 | 0 | 95 |
| private | 64 | 60,436,000 | 1.007 | 0 | 45 |

Parity (bit-exact finals vs. privatized baseline): {'stride_1': True, 'stride_4': True, 'stride_8': True, 'stride_16': True, 'private': True}

## Q1 - MESI transitions (stride = 1)

Buffer[0] and buffer[1] are 8 bytes apart, so they live in ONE cache line. Sequence: (1) Core 0 stores buffer[0]: the line goes I/S -> M in Core 0 after a Read-For-Ownership that invalidates every other copy. (2) Core 1 immediately stores buffer[1]: its copy is Invalid, so it issues its own RFO; Core 0's M line is snooped, written back/forwarded and goes M -> I in Core 0, while Core 1 gets the line I -> M. (3) Core 0's next store finds its copy Invalid and the roles swap. The line is therefore never E/S for long - it ping-pongs M->I / I->M. The store cannot retire to L1 until ownership arrives; the store buffer (FIFO, stores commit in order) keeps that store and every younger one waiting, so once it fills the core stalls for the full cross-core round trip.

## Q2 - Quantitative slowdown

stride 1 = 170,937,500 ns (2.849 ns/update), stride 4 = 175,287,333 ns (2.921), stride 8 = 165,824,292 ns (2.764), stride 16 = 164,496,834 ns (2.742), privatized = 60,436,000 ns (1.007).

Slowdown stride1/stride8 = **1.03x**; stride4/stride8 = 1.06x; stride8/privatized = 2.74x (L1 store-to-load forwarding cost without any coherence traffic); stride1/privatized = 2.83x.

Verdict on this host: false sharing is weak here (ratio < 1.5): with a pure RMW chain the store-forwarding latency is already the bottleneck, or fewer than 4 physical cores were available / threads were time-sliced.

## Q3 - Spatial prefetcher / 128-byte pairing

stride 8 = 165,824,292 ns vs stride 16 = 164,496,834 ns -> ratio 1.01x. Intel's L2 'adjacent cache line' prefetcher fetches the buddy line so that even/odd 64 B lines form a 128 B sector; a write to one line can then request/invalidate its buddy as well, so two threads 64 B apart that fall into the same sector can still see secondary invalidations. Spacing 128 B puts every thread in its own sector. On this machine the reported coherency line is 128 B (Apple M-series use 128 B lines, so stride 8 = 64 B is still INSIDE one line, and stride 16 is the first truly padded layout). The measured gap is small, i.e. 64 B padding is already sufficient on this CPU.

## Q4 - Register promotion vs. real stores

LLVM IR of worker_strided_accumulate contains 3 `store i64` and 2 `load i64` instructions, Python-object fallback: False. Example store lines: ['store i64 %arg.seed, ptr %.66, align 8', 'store i64 %.reass, ptr %.66, align 8, !alias.scope !6, !noalias !0']. An optimizer (LICM scalar promotion / mem2reg) wants to load buffer[slot] once before the loop, keep it in a register and store it once after the loop, because that is legal when nothing else in the loop can alias the address. That would turn the benchmark into the privatized baseline. Here the loop-carried read goes through a second array argument (`alias`) that the compiler cannot prove distinct from `buffer` nor identical at the call boundary, and each iteration depends on the previous value (multiply-add recurrence), so the store must be performed each iteration. The privatized kernel is exactly the promoted form, and its time shows what promotion would have hidden.

## Q5 - GIL vs nogil

Pure-Python threads, same stride-1 layout: 1 thread x 300,000 updates = 29,832,959 ns; 4 threads x the same count = 123,990,250 ns (1.04x the serial-equivalent time of 4x the work). The GIL lets only one thread execute bytecode at a time, so no two cores ever store into the line concurrently: there is no RFO ping-pong, instead the cost is GIL hand-off (lock acquire/release, forced switches every 5 ms, convoy effects), which does not depend on the stride at all. With nogil=True the four threads truly run on four cores and the cost moves from the interpreter lock to the hardware coherence protocol, which is why only the Numba experiment reacts to stride.
