#!/bin/sh
# Runs inside a privileged container: print facts about the Docker Desktop VM kernel.
mountpoint -q /sys/kernel/security || mount -t securityfs securityfs /sys/kernel/security
echo "== uname -a";            uname -a
echo "== /sys/kernel/security/lsm"; cat /sys/kernel/security/lsm; echo
echo "== BTF";                 ls -l /sys/kernel/btf/vmlinux
echo "== /proc/cmdline";       cat /proc/cmdline
echo "== /proc/config.gz"
for k in BPF_LSM LSM BPF_KPROBE_OVERRIDE SECURITY_LANDLOCK DEBUG_INFO_BTF UPROBE_EVENTS FUNCTION_ERROR_INJECTION SECCOMP_FILTER BPF_SYSCALL DYNAMIC_FTRACE_WITH_DIRECT_CALLS; do
  zcat /proc/config.gz | grep -E "^CONFIG_$k=|^# CONFIG_$k is not set" || echo "CONFIG_$k absent from config"
done
echo "== tool versions";       bpftrace --version; clang --version | head -1; bpftool version 2>&1 | head -3; curl --version | head -1
echo "== curl TLS library";    ldd "$(command -v curl)" | grep -iE 'ssl|tls|curl'; ldd /usr/lib/aarch64-linux-gnu/libcurl.so.4 | grep -iE 'ssl|tls'
