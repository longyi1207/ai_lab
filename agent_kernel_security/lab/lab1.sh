#!/bin/sh
. /lab/common.sh
OUT=/tmp/bt.out
bpftrace -B line /lab/lab1_observe.bt "$CGID" > $OUT 2>&1 &
BT=$!
wait_for READY $OUT || exit 1
echo "===== toy agent's own output ====="
in_toy_cgroup /lab/toyagent.sh
sleep 1; kill -INT $BT; wait $BT
echo; echo "===== what bpftrace saw ====="
cat $OUT
