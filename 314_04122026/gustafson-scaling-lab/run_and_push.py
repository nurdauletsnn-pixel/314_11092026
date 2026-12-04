"""Cross-platform one-shot runner (Windows / macOS / Linux): scripts commit -> task1..4 (commit + push after EACH)
-> verify (RESULTS.txt) -> final commit.  Usage, from anywhere inside the cloned repo:
    python 314_04122026/gustafson-scaling-lab/run_and_push.py
Resumable: tasks whose logs/taskN.jsonl already exist are skipped (delete a partial log to redo that task)."""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS = [("task1_mc.py", "task1", "Week 13 | feat: task 1 monte carlo weak-scaling telemetry"),
         ("task2_membw.py", "task2", "Week 13 | feat: task 2 memory bandwidth telemetry"),
         ("task3_serial_dom.py", "task3", "Week 13 | feat: task 3 serial aggregation telemetry"),
         ("task4_nbody_weak.py", "task4", "Week 13 | feat: task 4 n-body ipc vs shared memory telemetry")]


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=HERE, check=check)


def keep_awake():
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)       # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    elif sys.platform == "darwin":
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])


def main():
    if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=HERE, capture_output=True).returncode != 0:
        sys.exit("Not inside a git repository - clone the repo first.")
    branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=HERE, text=True).strip()
    keep_awake()
    git("add", "-A", ".")
    git("commit", "-m", "Week 13 | feat: gustafson-scaling-lab scripts + verifier", check=False)
    git("push", "origin", branch)
    for script, name, msg in TASKS:
        log = os.path.join(HERE, "logs", f"{name}.jsonl")
        if os.path.exists(log) and os.path.getsize(log) > 0:
            print(f">>> logs/{name}.jsonl exists - skipping {script}", flush=True)
            continue
        print(f">>> {time.strftime('%H:%M:%S')} running {script}", flush=True)
        subprocess.run([sys.executable, script], cwd=HERE, check=True)
        git("add", "logs")
        git("commit", "-m", msg)
        git("push", "origin", branch)
    out = subprocess.run([sys.executable, "verify_gustafson.py"], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    print(out.stdout)
    with open(os.path.join(HERE, "RESULTS.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(out.stdout)
    git("add", "RESULTS.txt")
    git("commit", "-m", "Week 13 | chore: verification results", check=False)
    git("push", "origin", branch)
    print("DONE", time.strftime("%H:%M:%S"), "(verifier exit code %d)" % out.returncode)


if __name__ == "__main__":
    main()
