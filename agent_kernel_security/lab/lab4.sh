#!/bin/sh
. /lab/common.sh
echo "===== curl's TLS library ====="; curl --version | head -1
ldd /usr/lib/aarch64-linux-gnu/libcurl.so.4 | grep libssl
OUT=/tmp/bt.out
BPFTRACE_MAX_STRLEN=96 bpftrace -B line /lab/lab4_ssl.bt "$CGID" > $OUT 2>&1 &
BT=$!
wait_for READY $OUT || exit 1
echo; echo "===== toy agent ====="
in_toy_cgroup /lab/toyagent.sh 2>&1
sleep 1; kill -INT $BT; wait $BT
echo; echo "===== what the uprobe saw ====="
cat $OUT
