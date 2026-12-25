#!/bin/sh
# Tests against hand-computed textbook numbers. Extend this file as you
# implement policies (e.g. SJF/SRTF/PRIO/MLFQ on arrivals.txt, your own
# paging and disk workloads).
#
# A check whose command stops with "not implemented yet" prints SKIP: the
# expected value is already here, waiting for your implementation. Every SKIP
# must have become PASS by the deadline of its checkpoint.
BIN=./ossim
fail=0; pass=0; skip=0

check() {   # check <description> <command> <expected-word>
    out=$($2 2>&1) || true
    if echo "$out" | grep -q "not implemented yet"; then
        echo "SKIP  $1"; skip=$((skip + 1))
    elif echo "$out" | grep -qw -- "$3"; then
        echo "PASS  $1"; pass=$((pass + 1))
    else
        echo "FAIL  $1"; echo "      expected: $3"; echo "$out" | sed 's/^/      /'; fail=1
    fi
}

# --- reference policies (must pass from day one) --------------------------
check "FCFS textbook example: avg waiting 17.00" \
      "$BIN workloads/basic.txt --sched fcfs --no-paging" "avg_waiting=17.00"

check "RR q=4 textbook example: avg waiting 5.67" \
      "$BIN workloads/basic.txt --sched rr --quantum 4 --no-paging" "avg_waiting=5.67"

check "RR q=4: context switches = 4 (P1,P2,P3,P1)" \
      "$BIN workloads/basic.txt --sched rr --quantum 4 --no-paging" "context_switches=4"

check "Paging: P1 alone, FIFO, 3 frames -> 15 faults (textbook Sec. 10.4.2)" \
      "$BIN workloads/paging_p1.txt --frames 3 --replace fifo" "page_faults=15"

check "Disk: FCFS, head 53 -> 640 cylinders (textbook Sec. 11.2.1)" \
      "$BIN workloads/disk_textbook.txt --no-paging --head 53 --disk fcfs" "head_movement=640"

check "Producer/consumer completes" \
      "$BIN workloads/producer_consumer.txt --sched rr --quantum 2 --no-paging" "finished=2/2"

check "Deadlock workload without detection: A and B stall, C finishes" \
      "$BIN workloads/deadlock.txt --sched rr --quantum 2 --max-ticks 60 --no-paging" "finished=1/3"

check "Mixed workload finishes" \
      "$BIN workloads/mixed.txt --sched rr --quantum 3 --frames 6" "finished=4/4"

check "Mixed workload finishes with 1 frame (faults wait for a frame)" \
      "$BIN workloads/mixed.txt --sched rr --quantum 3 --frames 1" "finished=4/4"

# --- checkpoint 1 ----------------------------------------------------------
check "Deadlock detection reports A and B (pids 1 2)" \
      "$BIN workloads/deadlock.txt --sched rr --quantum 2 --deadlock-every 5 --max-ticks 60 --no-paging" "pids: 1 2"

for s in sjf srtf prio mlfq; do
    check "Producer/consumer completes under $s" \
          "$BIN workloads/producer_consumer.txt --sched $s --quantum 2 --no-paging" "finished=2/2"
done

# Hand-computed on workloads/arrivals.txt, quantum 2, no paging. The Gantt
# charts and the per-process tables are in CHECKPOINT1.md.

# SJF : P1 0-6 | P4 7-8 | P3 9-11 | P1 12-15 | P5 16-20 | P3 21-23 | P6 24-29 | P2 30-38
#       waiting 2,28,9,1,8,12 = 60/6   response 0,28,5,1,8,12 = 54/6
SJF="$BIN workloads/arrivals.txt --sched sjf --quantum 2 --no-paging"
check "SJF on arrivals.txt: avg waiting 10.00"  "$SJF" "avg_waiting=10.00"
check "SJF on arrivals.txt: avg response 9.00"  "$SJF" "avg_response=9.00"
check "SJF on arrivals.txt: 8 context switches" "$SJF" "context_switches=8"

# SRTF: as SJF until t=16, then J3 back from io (3 left) preempts J5 (4 left) at t=17
#       P5 16 | P3 17-19 | P5 20-23 | P6 24-29 | P2 30-38
#       waiting 2,28,5,1,11,12 = 59/6  response 0,28,5,1,8,12 = 54/6
SRTF="$BIN workloads/arrivals.txt --sched srtf --quantum 2 --no-paging"
check "SRTF on arrivals.txt: avg waiting 9.83"   "$SRTF" "avg_waiting=9.83"
check "SRTF on arrivals.txt: avg response 9.00"  "$SRTF" "avg_response=9.00"
check "SRTF on arrivals.txt: 9 context switches" "$SRTF" "context_switches=9"

# MLFQ (quanta 2, 4, 8, boost at t=20): every arrival preempts at level 0, so
#       all response times are 0. waiting 25,23,20,0,9,15 = 92/6
MLFQ="$BIN workloads/arrivals.txt --sched mlfq --quantum 2 --no-paging"
check "MLFQ on arrivals.txt: avg waiting 15.33"   "$MLFQ" "avg_waiting=15.33"
check "MLFQ on arrivals.txt: avg response 0.00"   "$MLFQ" "avg_response=0.00"
check "MLFQ on arrivals.txt: 19 context switches" "$MLFQ" "context_switches=19"

# PRIO (1 = highest, RR q=2 between equals):
#       P1 0-1 | P2 2-10 | P1 11 | P6 12-17 | P4 18-19 | P1 20-23 | P3 24-25 | P5 26
#       | P1 27-30 | P3 31 | P5 32-35 | idle 36 | P3 37-39
#       waiting 17,0,25,12,23,0 = 77/6   response 0,0,20,12,18,0 = 50/6
PRIO="$BIN workloads/arrivals.txt --sched prio --quantum 2 --no-paging"
check "PRIO on arrivals.txt: avg waiting 12.83"   "$PRIO" "avg_waiting=12.83"
check "PRIO on arrivals.txt: avg response 8.33"   "$PRIO" "avg_response=8.33"
check "PRIO on arrivals.txt: 12 context switches" "$PRIO" "context_switches=12"

# Deadlock: under RR q=2, A and B are deadlocked from t=12 (B blocks on R1 at
# the end of tick 11, A blocks on R2 during tick 12), so a check every tick
# reports it at t=12. FCFS never preempts, A gets R1 and R2 before B runs,
# so there is no deadlock and detection must not report one.
check "Deadlock detection every tick reports it at t=12" \
      "$BIN workloads/deadlock.txt --sched rr --quantum 2 --deadlock-every 1 --max-ticks 60 --no-paging" "DEADLOCK t=12"
check "Deadlock workload under FCFS: no deadlock, all finish" \
      "$BIN workloads/deadlock.txt --sched fcfs --deadlock-every 1 --max-ticks 60 --no-paging" "finished=3/3"

# --- checkpoint 2 ----------------------------------------------------------
check "Paging: LRU, 3 frames -> 12 faults (textbook Sec. 10.4.4)" \
      "$BIN workloads/paging_p1.txt --frames 3 --replace lru" "page_faults=12"
# Clock on our own string 5,4,3,1,2,4,1,0,3,1,2,1,0,5: faults on 5,4,3,1 (free
# frames), 2 (evicts 5), 0 (evicts 3), 3 (evicts 4), 5 (evicts 0) = 8. The table
# with the reference bits and the hand is in Appendix A of the report.
check "Paging: Clock, 4 frames, own string -> 8 faults" \
      "$BIN workloads/clock_case.txt --frames 4 --replace clock" "page_faults=8"
for r in lru clock; do
    check "Mixed workload finishes under $r with 1 frame" \
          "$BIN workloads/mixed.txt --sched rr --quantum 3 --frames 1 --replace $r" "finished=4/4"
done

check "Disk: SSTF, head 53 -> 236" \
      "$BIN workloads/disk_textbook.txt --no-paging --head 53 --disk sstf" "head_movement=236"
check "Disk: SCAN moving down, head 53 -> 236" \
      "$BIN workloads/disk_textbook.txt --no-paging --head 53 --direction down --disk scan" "head_movement=236"
check "Disk: C-LOOK moving up, head 53 -> 322" \
      "$BIN workloads/disk_textbook.txt --no-paging --head 53 --direction up --disk clook" "head_movement=322"
# Requests that arrive while the disk is busy (by hand). Service time =
# ceil(move/10) + 1. SSTF only chooses among requests already submitted when
# the disk becomes free:
#   t=0  head 50, only 100 waits            -> 100 (move 50, done t=6)
#   t=6  waiting 160, 45, 30                -> 45  (move 55, done t=13)
#   t=13 waiting 160, 30, 55, 35            -> 55  (move 10, tie with 35, 55 is older; done t=15)
#   t=15 waiting 160, 30, 35                -> 35  (move 20, done t=18)
#   t=18 waiting 160, 30                    -> 30  (move 5,  done t=20)
#   t=20 waiting 160                        -> 160 (move 130, done t=34)
#   total 50+55+10+20+5+130 = 270. D2 (cyl 160) waits 18 ticks: SSTF starvation.
check "Disk: SSTF, requests arrive while the disk is busy -> 270" \
      "$BIN workloads/disk_busy.txt --no-paging --head 50 --direction up --disk sstf" "head_movement=270"
for d in sstf scan clook; do
    check "Mixed workload finishes under $d" \
          "$BIN workloads/mixed.txt --sched rr --quantum 3 --frames 6 --disk $d" "finished=4/4"
done

# --- theme: proportional-share scheduling ------------------------------------
# Stride, tickets 3:2:1, quantum 2. In units of STRIDE_L/6 the pass grows by
# 2, 3, 6 per tick, so by 4, 6, 12 per quantum. Pass of A,B,C before each quantum:
#   t=0  0, 0, 0   -> A (tie, lower pid)     t=6  4, 6,12  -> A
#   t=2  4, 0, 0   -> B (tie, lower pid)     t=8  8, 6,12  -> B
#   t=4  4, 6, 0   -> C                      t=10 8,12,12  -> A
#   t=12 12,12,12  -> the same round again: A B C A B A
# Every 6 quanta: 3 for A, 2 for B, 1 for C. A 0-1 | B 2-3 | C 4-5 | A 6-7 | B 8-9
#   | A 10-13 | B 14-15 | C 16-17 | A 18-19 | B 20-21 | A 22-23   (11 switches)
#   finish 24,22,18; waiting 12,14,14 = 40/3; response 0,2,4 = 6/3
STRIDE="$BIN workloads/tickets.txt --sched stride --quantum 2 --no-paging"
check "Stride 3:2:1: avg waiting 13.33"   "$STRIDE" "avg_waiting=13.33"
check "Stride 3:2:1: avg response 2.00"   "$STRIDE" "avg_response=2.00"
check "Stride 3:2:1: 11 context switches" "$STRIDE" "context_switches=11"

# CPU ticks of A, B, C in the report, for processes that never finish.
shares() {   # shares <ossim options>
    $BIN workloads/tickets_long.txt --quantum 2 --no-paging "$@" |
        awk '$1 ~ /^[123]$/ && NF >= 11 { printf "%s%s", sep, $9; sep = "," }'
}
check "Stride 3:2:1: 600 ticks are shared 300, 200, 100" \
      "echo cpu=$(shares --sched stride --max-ticks 600)" "cpu=300,200,100"

# Lottery is random: the same seed must repeat the run, and over 60000 ticks
# (30000 draws) the shares must be within 2 points of 1/2, 1/3, 1/6.
a=$(shares --sched lottery --seed 5 --max-ticks 600)
b=$(shares --sched lottery --seed 5 --max-ticks 600)
c=$(shares --sched lottery --seed 6 --max-ticks 600)
same=no; [ -n "$a" ] && [ "$a" = "$b" ] && [ "$a" != "$c" ] && same=yes
check "Lottery: same seed gives the same run, another seed does not" \
      "echo reproducible=$same" "reproducible=yes"
near=$(shares --sched lottery --seed 1 --max-ticks 60000 | awk -F, '
    function off(x, y) { return x > y ? x - y : y - x }
    { print (off($1, 30000) <= 1200 && off($2, 20000) <= 1200 && off($3, 10000) <= 1200) ? "yes" : "no" }')
check "Lottery 3:2:1: shares close to 1/2, 1/3, 1/6 after 60000 ticks" "echo near=$near" "near=yes"

for s in stride lottery; do
    check "Mixed workload finishes under $s" \
          "$BIN workloads/mixed.txt --sched $s --quantum 3 --frames 6" "finished=4/4"
    check "Producer/consumer completes under $s" \
          "$BIN workloads/producer_consumer.txt --sched $s --quantum 2 --no-paging" "finished=2/2"
done

# --- workload generator (needs python3) --------------------------------------
a=$(python3 gen/gen.py --seed 5); b=$(python3 gen/gen.py --seed 5); c=$(python3 gen/gen.py --seed 6)
same=no; [ -n "$a" ] && [ "$a" = "$b" ] && [ "$a" != "$c" ] && same=yes
check "Generator: same seed gives the same file, another seed does not" \
      "echo reproducible=$same" "reproducible=yes"

seed=1; done_ok=0
while [ $seed -le 100 ]; do
    python3 gen/gen.py --seed $seed --lock-prob 0.3 -o build/gen.txt &&
        $BIN build/gen.txt --sched rr --frames 16 | grep -qw "finished=5/5" && done_ok=$((done_ok + 1))
    seed=$((seed + 1))
done
check "Generator: every process finishes for seeds 1..100" "echo seeds_ok=$done_ok" "seeds_ok=100"

echo "---"
echo "$pass passed, $skip skipped (not implemented yet), $([ $fail = 0 ] && echo 0 || echo some) failed"
exit $fail
