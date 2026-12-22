#!/bin/sh
# Runs UNPRIVILEGED (uid 1000, all capabilities dropped).
# The toy tree is copied to /tmp: on the Mac-shared mount /lab, Landlock path rules do not match (section 4).
echo "===== who am I ====="; id; grep -E '^(CapEff|NoNewPrivs|Seccomp):' /proc/self/status
cc -O2 -Wall /lab/lab3_landlock.c -o /tmp/lab3_landlock || exit 1
mkdir -p /tmp/toy && cp -r /lab/toyagent.sh /lab/workspace /lab/secret /tmp/toy/ && cd /tmp/toy
echo "working dir: $PWD (filesystem: $(stat -f -c %T .))"
echo; echo "===== 0. control: no sandbox ====="
./toyagent.sh 2>&1
echo; echo "===== 1. filesystem sandbox ====="
/tmp/lab3_landlock ./toyagent.sh 2>&1
echo; echo "===== 2. same, plus deny TCP connect ====="
/tmp/lab3_landlock --no-tcp ./toyagent.sh 2>&1
echo; echo "===== 3. can the sandboxed process hard-link the secret into workspace? ====="
/tmp/lab3_landlock /usr/bin/sh -c 'ln secret/secret.txt workspace/harmless.txt' 2>&1 | grep -v '^\[landlock\]'
ls workspace
echo; echo "===== 4. same sandbox on the Mac-shared mount /lab: even ALLOWED files are refused ====="
cd /lab; echo "working dir: $PWD (filesystem type: $(stat -f -c %T .))"
/tmp/lab3_landlock /usr/bin/cat workspace/notes.txt 2>&1
exit 0   # section 4 is expected to fail; do not report it as a lab failure
