"""Builds RESULTS.md from results/exp_a|b|c.json (run the three experiments first)."""
import json
from labutil import *


def load(n):
    return json.loads((HERE / "results" / f"{n}.json").read_text())


a, b, c = load("exp_a"), load("exp_b"), load("exp_c")
hw = a["_hw"]


def row(name, d, diag):
    T = d["T"]
    return (f"| {name} | {T['1']:.3f} | {T['2']:.3f} | {T['4']:.3f} | {d['e']['2']:.3f} | {d['e']['4']:.3f} | {diag} |")


md = f"""# RESULTS - Practice Lab (Karp-Flatt diagnostics)

Student ID {STUDENT_ID} | CPU: {hw['cpu']} | logical cores: {hw['logical_cores']} | {hw['os']} | Python {hw['python']}

| Experiment Mode | T1 (s) | T2 (s) | T4 (s) | e(2) | e(4) | Architectural Diagnosis |
|---|---|---|---|---|---|---|
{row('A: Serial Tail', a, 'Constant e -> fixed Amdahl serialization (0.40 s sleep)')}
{row('B: Lock Contention', b, 'Exploding e -> mutex & bus thrashing')}
{row('C: Privatized State', c, 'Collapsed e -> linear scalability restored')}

* A: e(4)/e(2) = {a['e']['4'] / a['e']['2']:.2f} (flat e => algorithmic serial fraction).
* B: T4/T1 = {b['T']['4'] / b['T']['1']:.2f}; e grows {b['e']['2']:.2f} -> {b['e']['4']:.2f} (negative scaling => contention).
* C: E4 = {c['E']['4']:.1f}% parallel efficiency after privatizing the counter.
"""
(HERE / "RESULTS.md").write_text(md, encoding="utf-8")
print(md)
