# Experiments

```
make
python3 experiments/run.py     # writes results/*.csv, about 15 seconds each
python3 experiments/plot.py    # draws results/*.png and *.pdf, needs matplotlib
```

All workloads and random choices have fixed seeds, so the numbers repeat.

## 1. Page faults and CPU utilization against the number of frames

**Question.** What happens when the frames run out, and does the policy matter?
**Method.** 20 generated workloads of 6 processes, 12 pages each, working set 4
pages, locality 0.9. RR q=4, FIFO / LRU / Clock, 4 to 72 frames. Mean of the 20.
**Result** (`frames.png`).

| Frames | Faults per 100 references: FIFO / LRU / Clock | CPU utilization (%): FIFO / LRU / Clock |
|---|---|---|
| 12 | 46.6 / 48.4 / 47.6 | 25.7 / 25.0 / 25.0 |
| 24 | 20.6 / 16.9 / 18.1 | 52.7 / 61.0 / 58.5 |
| 72 | 9.7 / 9.7 / 9.7 | 76.8 / 76.8 / 76.8 |

**Discussion.** The working sets together need 6 x 4 = 24 frames. Below that the
fault rate climbs quickly and the CPU waits for the disk: thrashing. The policy
matters in the middle, where LRU is best and Clock lies between LRU and FIFO.
With 72 frames every page fits and only the first reference to a page faults.
With very few frames all three are equally bad, FIFO even slightly better at 12.
**Limit.** With 4 frames 2 of the 20 workloads never finish (they thrash until
`--max-ticks`), so the means of that row in `frames.csv` say little.

## 2. The four disk schedulers

**Question.** How much do SSTF, SCAN and C-LOOK save over FCFS, and does it
depend on where the requests are?
**Method.** 20 generated workloads of 16 processes that mostly use the disk,
uniform or hotspot requests, no paging, 200 cylinders, head at 100.
**Result** (`disk.png`).

| Policy | Cylinders per request: uniform / hotspot | Disk wait in ticks: uniform / hotspot |
|---|---|---|
| FCFS | 67.6 / 44.3 | 73.5 / 50.5 |
| SSTF | 19.2 / 15.4 | 23.7 / 18.4 |
| SCAN | 23.4 / 24.8 | 26.1 / 25.5 |
| C-LOOK | 25.2 / 19.4 | 29.5 / 23.9 |

**Discussion.** All three beat FCFS by far. SSTF moves least. C-LOOK beats SCAN on
hotspot requests, because SCAN always goes on to the edge of the disk even when
nobody waits there; on uniform requests SCAN is a little better.
**Limit.** ossim reports only the mean wait. SSTF can starve a far request, and a
mean does not show that.

## 3. Theme: CPU share against ticket share

**Question.** How fast does each process's share of the CPU approach its share of
the tickets, and what does the randomness of lottery cost?
**Method.** `workloads/tickets_long.txt`: three CPU-bound processes, tickets 3:2:1,
quantum 2, stopped after T = 10 to 50000 ticks. Lottery with 100 seeds. Error = the
largest |CPU share - ticket share| of the three processes.
**Result** (`share.png`).

| Scheduler | Error at T=100 / 1000 / 10000 (points) | Avg response | Switches at T=1000 |
|---|---|---|---|
| Stride | 0.67 / 0.067 / 0.0067 | 2.0 | 417 |
| Lottery | 7.5 / 2.6 / 0.77 | 5.3 | 304 |
| MLFQ | 13.3 / 13.3 / 13.3 | 2.0 | 301 |
| RR | 16.0 / 16.6 / 16.7 | 2.0 | 500 |

**Discussion.** Stride is never more than a few quanta away from the exact share, so
its error falls like 1/T: 100 times longer, 100 times smaller. The error of lottery
is that of a random sample and falls like 1/sqrt(T): 100 times longer, only 10 times
smaller. MLFQ and RR do not know the tickets, so their error never goes away. Lottery
switches less often because the same process can win twice in a row, but for the same
reason a process can wait long for its first turn.
**Limit.** All processes are CPU-bound. A lottery process that blocks early in its
quantum gets less than its share (compensation tickets would fix that; not done).
