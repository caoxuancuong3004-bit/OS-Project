#!/usr/bin/env python3
"""plot.py: draws the figures of the report from experiments/results/*.csv.
Needs matplotlib. Run experiments/run.py first. Writes a .png (slides) and a
.pdf (LaTeX) for each figure."""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID, "axes.titlesize": 10.5,
    "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "lines.linewidth": 2, "lines.markersize": 6, "legend.frameon": False, "pdf.fonttype": 42,
})


def read(name):
    with open(os.path.join(DIR, name)) as f:
        return list(csv.DictReader(f))


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(DIR, f"{name}.{ext}"), dpi=200)
    print(f"experiments/results/{name}.png, .pdf")


def frames():
    rows = [r for r in read("frames.csv") if int(r["frames"]) >= 6]
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.7), layout="constrained")
    for ax, col, scale, title in [
        (axes[0], "fault_rate", 100, "Page faults per 100 references"),
        (axes[1], "utilization", 1, "CPU utilization (%)")]:
        for policy, color, mark in [("fifo", BLUE, "o"), ("lru", ORANGE, "s"), ("clock", AQUA, "^")]:
            mine = [r for r in rows if r["policy"] == policy]
            ax.plot([int(r["frames"]) for r in mine], [scale * float(r[col]) for r in mine],
                    color=color, marker=mark, markeredgecolor="white", label=policy.upper() if policy != "clock" else "Clock")
        ax.axvline(24, color=MUTED, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
        ax.set(title=title, xlabel="physical frames", ylim=(0, None), xlim=(0, 74))
        ax.grid(axis="x", visible=False)
    axes[0].text(25.5, 66, "24 frames = 6 processes\n× 4 working-set pages", color=MUTED, fontsize=9, va="top")
    axes[0].legend(loc="center right")
    fig.supxlabel("Mean of 20 workloads, RR q=4. Not shown: 4 frames, where 2 of the 20 workloads never finish.",
                  fontsize=8.5, color=MUTED)
    save(fig, "frames")


def disk():
    rows = read("disk.csv")
    names = {"fcfs": "FCFS", "sstf": "SSTF", "scan": "SCAN", "clook": "C-LOOK"}
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.5), layout="constrained")
    for ax, col, title in [(axes[0], "movement_per_request", "Head movement per request (cylinders)"),
                           (axes[1], "avg_disk_wait", "Average disk wait (ticks)")]:
        for k, (pattern, color) in enumerate([("uniform", BLUE), ("hotspot", ORANGE)]):
            ys = [float(next(r[col] for r in rows if r["pattern"] == pattern and r["policy"] == p)) for p in names]
            xs = [i + (k - 0.5) * 0.34 for i in range(4)]
            ax.bar(xs, ys, width=0.31, color=color, label=f"{pattern} requests")
            for x, y in zip(xs, ys):
                ax.annotate(f"{y:.0f}", (x, y), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)
        ax.set_xticks(range(4), names.values())
        ax.set_title(title)
        ax.grid(axis="x", visible=False)
        ax.tick_params(length=0)
    axes[0].legend(loc="upper right")
    fig.supxlabel("Mean of 20 workloads, 16 processes, 200 cylinders, head starts at 100.", fontsize=8.5, color=MUTED)
    save(fig, "disk")


def share():
    rows = read("share.csv")
    fig, ax = plt.subplots(figsize=(7.2, 4.1), layout="constrained")
    for sched, color, mark, text in [("mlfq", AQUA, "^", "MLFQ: ignores tickets"),
                                     ("lottery", ORANGE, "s", "Lottery"),
                                     ("stride", BLUE, "o", "Stride")]:
        mine = [r for r in rows if r["sched"] == sched]
        xs = [int(r["ticks"]) for r in mine]
        ys = [float(r["error_mean"]) for r in mine]
        if sched == "lottery":
            ax.fill_between(xs, [float(r["error_p10"]) for r in mine], [float(r["error_p90"]) for r in mine],
                            color=color, alpha=0.15, linewidth=0)
        ax.plot(xs, ys, color=color, marker=mark, markeredgecolor="white")
        ax.annotate(text, (xs[-1], ys[-1]), xytext=(9, 0), textcoords="offset points", va="center",
                    annotation_clip=False)
    ax.set(xscale="log", yscale="log", xlabel="length of the run (ticks)",
           title="Largest gap between CPU share and ticket share (percentage points)", xlim=(8, 600000))
    ax.set_xticks([10, 100, 1000, 10000, 50000], ["10", "100", "1,000", "10,000", "50,000"])
    ax.set_yticks([0.001, 0.01, 0.1, 1, 10], ["0.001", "0.01", "0.1", "1", "10"])
    ax.minorticks_off()
    fig.supxlabel("Tickets 3:2:1, quantum 2. Lottery: mean of 100 seeds, the band holds the middle 80% of them.",
                  fontsize=8.5, color=MUTED)
    save(fig, "share")


if __name__ == "__main__":
    frames()
    disk()
    share()
