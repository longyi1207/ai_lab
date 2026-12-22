#!/bin/sh
. /lab/common.sh
set -e
B=/tmp/build; mkdir -p $B; cd $B
echo "===== build ====="
bpftool btf dump file /sys/kernel/btf/vmlinux format c > vmlinux.h
clang -O2 -g -Wall -Wno-missing-declarations -target bpf -D__TARGET_ARCH_arm64 -I. -c /lab/lab2_block.bpf.c -o lab2_block.bpf.o
bpftool gen skeleton lab2_block.bpf.o name lab2_block_bpf > lab2_block.skel.h
cc -O2 -Wall -I. /lab/lab2_block.c -o lab2_block -lbpf
echo "ok (vmlinux.h: $(wc -l < vmlinux.h) lines)"
set +e

./lab2_block "$CG" > loader.out 2>&1 &
LD=$!
wait_for READY loader.out || exit 1

echo; echo "===== 1. toy agent, LSM program attached ====="
in_toy_cgroup /lab/toyagent.sh 2>&1
echo; echo "===== 2. a process OUTSIDE the toy cgroup reads the same file ====="
cat /lab/secret/secret.txt
echo; echo "===== 3. weakness of matching by file NAME: toy agent reaches the same data via a hard link ====="
ln /lab/secret/secret.txt /lab/workspace/harmless.txt && echo "(hard link created from outside the agent)"
in_toy_cgroup cat /lab/workspace/harmless.txt 2>&1
rm -f /lab/workspace/harmless.txt

sleep 0.5; kill -TERM $LD; wait $LD
echo; echo "===== ring-buffer events printed by the loader ====="
cat loader.out
echo; echo "===== 4. after the loader exits: toy cgroup can read again ====="
in_toy_cgroup cat /lab/secret/secret.txt 2>&1
