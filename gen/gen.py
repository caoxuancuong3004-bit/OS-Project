#!/usr/bin/env python3
"""gen.py: random workload generator for ossim.

    python3 gen/gen.py --seed 7 -o workloads/gen/seed7.txt
    ./ossim workloads/gen/seed7.txt --sched rr --frames 8 --replace lru --disk sstf

The same options and the same seed always give the same file. Only
Random.random() is used, because its sequence for a given seed is the same in
every Python 3 version.

Every generated workload can finish: a process holds at most one lock and
always signals it, so there is no deadlock.
"""
import argparse
import random
import sys

# Limits of ossim (include/sim.h)
MAX_PROCS, MAX_REFS, MAX_PAGES = 64, 512, 1024
MAX_BURSTS = 25         # at most 5 ops per burst, and MAX_OPS is 128


def parse_args():
    ap = argparse.ArgumentParser(
        description="Random workload generator for ossim",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    a = ap.add_argument
    a("--seed", type=int, default=1, help="same seed, same file")
    a("--procs", type=int, default=5, help="number of processes")
    a("--arrival-gap", type=int, default=4, help="ticks between two arrivals, 0..N")
    a("--bursts", type=int, default=3, help="cpu bursts per process, 1..N")
    a("--cpu-min", type=int, default=2, help="shortest cpu burst")
    a("--cpu-max", type=int, default=12, help="longest cpu burst")
    a("--prio-max", type=int, default=4, help="priorities are 1..N")
    a("--pages", type=int, default=8, help="pages per process")
    a("--locality", type=float, default=0.8,
      help="probability that a reference stays in the working set")
    a("--working-set", type=int, default=3, help="pages in the working set")
    a("--disk-prob", type=float, default=0.5,
      help="probability of a disk request between two bursts (otherwise io)")
    a("--disk-pattern", choices=["uniform", "sequential", "hotspot"], default="uniform")
    a("--cylinders", type=int, default=200, help="use the same value for ossim --cylinders")
    a("--io-max", type=int, default=10, help="longest io, in ticks")
    a("--lock-prob", type=float, default=0.0,
      help="probability that a burst is followed by a critical section")
    a("-o", "--output", help="output file (default: standard output)")
    o = ap.parse_args()

    for ok, msg in [
        (1 <= o.procs <= MAX_PROCS, f"--procs must be in 1..{MAX_PROCS}"),
        (o.arrival_gap >= 0, "--arrival-gap must be >= 0"),
        (1 <= o.bursts <= MAX_BURSTS, f"--bursts must be in 1..{MAX_BURSTS}"),
        (1 <= o.cpu_min <= o.cpu_max <= MAX_REFS,
         f"need 1 <= --cpu-min <= --cpu-max <= {MAX_REFS}"),
        (o.prio_max >= 1, "--prio-max must be >= 1"),
        (1 <= o.pages <= MAX_PAGES, f"--pages must be in 1..{MAX_PAGES}"),
        (1 <= o.working_set <= o.pages, "--working-set must be in 1..pages"),
        (o.cylinders >= 1, "--cylinders must be >= 1"),
        (o.io_max >= 1, "--io-max must be >= 1"),
        (all(0 <= p <= 1 for p in (o.locality, o.disk_prob, o.lock_prob)),
         "probabilities must be in 0..1"),
    ]:
        if not ok:
            ap.error(msg)
    return o


class Generator:
    def __init__(self, opt):
        self.opt = opt
        self.rng = random.Random(opt.seed)
        o = opt
        # sequential: where the next request goes. hotspot: centres of 2 busy areas.
        self.next_cyl = self.rint(0, o.cylinders - 1)
        self.hot = [self.rint(0, o.cylinders - 1) for _ in range(2)]

    def rint(self, lo, hi):
        """A random integer in lo..hi, both included."""
        return lo + int(self.rng.random() * (hi - lo + 1))

    def chance(self, p):
        return self.rng.random() < p

    def refs(self, n, base):
        """n page references. The working set is the --working-set pages from
        `base` on (it wraps round). A reference stays in it with probability
        --locality, otherwise it goes to any page of the process."""
        o = self.opt
        out = []
        for _ in range(n):
            if self.chance(o.locality):
                out.append((base + self.rint(0, o.working_set - 1)) % o.pages)
            else:
                out.append(self.rint(0, o.pages - 1))
        return out

    def cylinder(self):
        """The next disk request.
        uniform     anywhere on the disk
        sequential  1..5 cylinders after the previous request of the workload
        hotspot     80% within 5% of the disk of a hot spot, 20% anywhere"""
        o = self.opt
        if o.disk_pattern == "sequential":
            c = self.next_cyl
            self.next_cyl = (c + self.rint(1, 5)) % o.cylinders
            return c
        if o.disk_pattern == "hotspot" and self.chance(0.8):
            spread = max(1, o.cylinders // 20)
            c = self.hot[self.rint(0, 1)] + self.rint(-spread, spread)
            return min(max(c, 0), o.cylinders - 1)
        return self.rint(0, o.cylinders - 1)

    def cpu(self, n, base):
        return f"    cpu {n} refs={','.join(map(str, self.refs(n, base)))}"

    def process(self, number, arrive):
        o = self.opt
        lines = [f"process G{number} arrive={arrive} prio={self.rint(1, o.prio_max)} pages={o.pages}"]
        bursts = self.rint(1, o.bursts)
        for b in range(bursts):
            base = self.rint(0, o.pages - 1)        # each burst is a new phase
            lines.append(self.cpu(self.rint(o.cpu_min, o.cpu_max), base))
            if self.chance(o.lock_prob):
                lines += ["    wait lock", self.cpu(self.rint(1, 3), base), "    signal lock"]
            if b < bursts - 1:
                if self.chance(o.disk_prob):
                    lines.append(f"    disk {self.cylinder()}")
                else:
                    lines.append(f"    io {self.rint(1, o.io_max)}")
        return lines + ["end", ""]

    def workload(self):
        o = self.opt
        shown = " ".join(f"{k}={v}" for k, v in sorted(vars(o).items()) if k != "output")
        lines = ["# Generated by gen/gen.py. Options:", f"# {shown}", ""]
        if o.lock_prob > 0:
            lines += ["semaphore lock 1", ""]
        arrive = 0
        for i in range(1, o.procs + 1):
            lines += self.process(i, arrive)
            arrive += self.rint(0, o.arrival_gap)
        return "\n".join(lines)


def main():
    opt = parse_args()
    text = Generator(opt).workload()
    if opt.output:
        with open(opt.output, "w", encoding="ascii", newline="\n") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
