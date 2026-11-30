"""Builds RESULTS_B.md from results/exp_a|b|c.json."""
import json
from labutil import *


def load(n):
    return json.loads((HERE / "results" / f"{n}.json").read_text())


a, b, c = load("exp_a"), load("exp_b"), load("exp_c")
hw = b["_hw"]


def row(name, d, verdict):
    T = d["T"]
    return (f"| {name} | {T['1']:.3f} | {T['2']:.3f} | {T['4']:.3f} | {T['8']:.3f} | {d['S']['8']:.2f} | "
            f"{d['e']['2']:.3f} | {d['e']['8']:.3f} | {verdict} |")


md = f"""# RESULTS_B - Variant B (Granularity & IPC Contention)

Student ID {STUDENT_ID} | CPU: {hw['cpu']} | logical cores: {hw['logical_cores']} | {hw['os']} | Python {hw['python']}

| Configuration | T1 (s) | T2 (s) | T4 (s) | T8 (s) | S8 | e(2) | e(8) | Verdict |
|---|---|---|---|---|---|---|---|---|
{row('A: Micro (k=1)', a['fine'], 'Master dispatch serialization')}
{row('A: Coarse (k=10000)', a['coarse'], 'Healthy strong scaling (reference)')}
{row('B: Queue Choke', b, 'IPC lock contention explosion')}
{row('C: Buffered Batch', c, 'Amortized synchronization')}

Karp-Flatt e(p) = (p*Tp/T1 - 1)/(p - 1). Flat e => serial fraction; surging e => lock/IPC thrashing.
"""
(HERE / "RESULTS_B.md").write_text(md, encoding="utf-8")
print(md)
