#!/usr/bin/env python3
"""run.py: runs the three experiments of the report and writes their numbers to
experiments/results/*.csv. Needs only python3 and a built ./ossim.

    make && python3 experiments/run.py          # all three
    python3 experiments/run.py frames           # or: disk, share
    python3 experiments/plot.py                 # draws the figures (matplotlib)

Every workload and every random choice has a fixed seed, so the numbers are the
same on every machine.
"""
import csv
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "experiments", "results")
TMP = os.path.join(ROOT, "build", "exp")
OSSIM = os.path.join(ROOT, "ossim.exe" if os.path.exists(os.path.join(ROOT, "ossim.exe")) else "ossim")
SEEDS = range(1, 21)


def generate(name, seed, options):
    """A workload from gen/gen.py."""
    path = os.path.join(TMP, f"{name}_{seed}.txt")
    subprocess.run([sys.executable, os.path.join(ROOT, "gen", "gen.py"), "--seed", str(seed),
                    *options.split(), "-o", path], check=True)
    return path


def ossim(workload, options):
    """Run ossim. Returns the key=value numbers of the summary and the cpu
    ticks and response time of every process."""
    text = subprocess.run([OSSIM, workload, *options.split(), "--csv", "-"],
                          check=True, capture_output=True, text=True).stdout
    values = {k: float(v) for k, v in re.findall(r"(\w+)=([\d.]+)", text.split("\nsummary\n")[1])}
    values["done"], values["procs"] = map(int, re.search(r"finished=(\d+)/(\d+)", text).groups())
    rows = list(csv.DictReader(text[text.index("pid,name,"):].splitlines()))
    values["cpu"] = [int(r["cpu_time"]) for r in rows]
    values["response"] = [int(r["response"]) for r in rows]
    return values


def mean(xs):
    return sum(xs) / len(xs)


def write(name, header, rows):
    rows = list(rows)
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"experiments/results/{name}: {len(rows)} rows")


def frames(pool):
    """How do the fault rate and the CPU utilization change when the frames run
    out, and does the replacement policy matter? 6 processes of 12 pages with a
    working set of 4 pages, RR q=4, mean of 20 workloads."""
    files = list(pool.map(lambda s: generate("frames", s,
                 "--procs 6 --pages 12 --working-set 4 --locality 0.9 --bursts 4 "
                 "--cpu-min 20 --cpu-max 60 --arrival-gap 2 --disk-prob 0"), SEEDS))
    jobs = [(p, n) for p in ("fifo", "lru", "clock") for n in (4, 6, 8, 12, 16, 20, 24, 28, 32, 40, 48, 60, 72)]

    def one(job):
        policy, n = job
        rs = [ossim(f, f"--sched rr --quantum 4 --frames {n} --replace {policy}") for f in files]
        return [policy, n, f"{mean([r['fault_rate'] for r in rs]):.4f}",
                f"{mean([r['utilization'] for r in rs]):.2f}",
                sum(r["done"] < r["procs"] for r in rs)]
    write("frames.csv", ["policy", "frames", "fault_rate", "utilization", "unfinished_runs"], pool.map(one, jobs))


def disk(pool):
    """How much do SSTF, SCAN and C-LOOK save over FCFS, and does it depend on
    where the requests are? 16 processes that mostly use the disk, no paging,
    mean of 20 workloads."""
    jobs = [(pat, d) for pat in ("uniform", "hotspot") for d in ("fcfs", "sstf", "scan", "clook")]
    files = {pat: list(pool.map(lambda s: generate(pat, s,
             "--procs 16 --bursts 20 --cpu-min 1 --cpu-max 3 --arrival-gap 2 --disk-prob 1 "
             f"--disk-pattern {pat}"), SEEDS)) for pat in ("uniform", "hotspot")}

    def one(job):
        pat, d = job
        rs = [ossim(f, f"--sched rr --quantum 4 --no-paging --head 100 --disk {d}") for f in files[pat]]
        return [pat, d, f"{mean([r['head_movement'] / r['disk_requests'] for r in rs]):.2f}",
                f"{mean([r['avg_disk_wait'] for r in rs]):.2f}", f"{mean([r['ticks'] for r in rs]):.1f}",
                sum(r["done"] < r["procs"] for r in rs)]
    write("disk.csv", ["pattern", "policy", "movement_per_request", "avg_disk_wait", "ticks", "unfinished_runs"],
          pool.map(one, jobs))


def share(pool):
    """Theme. How fast does each process's share of the CPU approach its share
    of the tickets? Three CPU-bound processes with tickets 3:2:1, quantum 2,
    stopped after T ticks; lottery with 100 seeds. Error = the largest
    |CPU share - ticket share| of the three, in percentage points."""
    workload = os.path.join(ROOT, "workloads", "tickets_long.txt")
    want = [3 / 6, 2 / 6, 1 / 6]

    def one(job):
        sched, ticks = job
        rs = [ossim(workload, f"--sched {sched} --seed {s} --quantum 2 --no-paging --max-ticks {ticks}")
              for s in (range(1, 101) if sched == "lottery" else [1])]
        err = sorted(100 * max(abs(c / sum(r["cpu"]) - w) for c, w in zip(r["cpu"], want)) for r in rs)
        # A process that has not run yet has no response time (-1): leave it out.
        resp = [x for r in rs for x in r["response"] if x >= 0]
        n = len(err)
        return [sched, ticks, n, f"{mean(err):.4f}", f"{err[n // 10]:.4f}", f"{err[n - 1 - n // 10]:.4f}",
                f"{mean(resp):.2f}", f"{mean([r['context_switches'] for r in rs]):.1f}"]
    jobs = [(s, t) for s in ("stride", "lottery", "mlfq", "rr")
            for t in (10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000)]
    write("share.csv", ["sched", "ticks", "runs", "error_mean", "error_p10", "error_p90",
                        "avg_response", "context_switches"], pool.map(one, jobs))


def main():
    todo = {"frames": frames, "disk": disk, "share": share}
    names = sys.argv[1:] or list(todo)
    if any(n not in todo for n in names):
        sys.exit("usage: run.py [frames] [disk] [share]")
    if not os.path.exists(OSSIM):
        sys.exit("build ossim first: make")
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(TMP, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for n in names:
            todo[n](pool)


if __name__ == "__main__":
    main()
