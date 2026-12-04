# gustafson-scaling-lab
Gustafson's law & weak-scaling analysis in pure Python (standard library only). Student 230103358.

Files: `gsl_common.py` (shared helpers), `task1_mc.py`, `task2_membw.py`, `task3_serial_dom.py`, `task4_nbody_weak.py`,
`verify_gustafson.py`, `logs/*.jsonl` (raw telemetry), `RESULTS.txt` (stdout of the verifier).

Run order (each task takes 20-45 min; keep the Mac awake with `caffeinate -i`):
    caffeinate -i python3 task1_mc.py
    caffeinate -i python3 task2_membw.py
    caffeinate -i python3 task3_serial_dom.py
    caffeinate -i python3 task4_nbody_weak.py
    python3 verify_gustafson.py | tee RESULTS.txt
Commit logs/taskN.jsonl right after each task finishes.
