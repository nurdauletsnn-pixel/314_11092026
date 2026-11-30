"""Lecture Task 4 - Work stealing & scheduling under skew."""
import threading, time, queue
from labcommon import *

N_ITEMS = 1000
WORKERS = 4
SCALE = 1.0 if not QUICK else 0.3


def cost(i):
    time.sleep(0.0001 * (i % 20) * SCALE)


def run_static():
    chunk = N_ITEMS // WORKERS
    ends = [0.0] * WORKERS
    def w(k):
        for i in range(k * chunk, (k + 1) * chunk):
            cost(i)
        ends[k] = time.perf_counter()
    return launch(w, ends)


def run_dynamic(chunk):
    lock = threading.Lock(); nxt = [0]
    ends = [0.0] * WORKERS
    def w(k):
        while True:
            with lock:
                s = nxt[0]; nxt[0] += chunk
            if s >= N_ITEMS:
                break
            for i in range(s, min(s + chunk, N_ITEMS)):
                cost(i)
        ends[k] = time.perf_counter()
    return launch(w, ends)


def launch(w, ends):
    ths = [threading.Thread(target=w, args=(k,)) for k in range(WORKERS)]
    t0 = time.perf_counter()
    for t in ths: t.start()
    for t in ths: t.join()
    total = (time.perf_counter() - t0) * 1000
    delta = (max(ends) - min(ends)) * 1000
    return total, delta


def main():
    start_log(__file__, "task4")
    banner("TASK 4: Work Stealing & Scheduling Under Skew")
    print(f"{N_ITEMS} items, cost = sleep(0.0001*(i%20)), {WORKERS} workers")
    print(f"{'Strategy':<34}{'Total (ms)':>12}{'Finish delta max-min (ms)':>28}")
    for name, f in (("A: Static equal blocks", run_static),
                    ("B: Dynamic queue, chunk=1", lambda: run_dynamic(1)),
                    ("B: Dynamic queue, chunk=5", lambda: run_dynamic(5))):
        total, delta = f()
        print(f"{name:<34}{total:>12.1f}{delta:>28.1f}")
    print("Dynamic scheduling lets a worker that finishes early take the next chunk, so the first-to-last "
          "finish gap shrinks versus static equal blocks.")

if __name__ == "__main__":
    main()
