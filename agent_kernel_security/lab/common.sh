# Sourced inside the privileged lab containers.
mountpoint -q /sys/kernel/security || mount -t securityfs securityfs /sys/kernel/security
mountpoint -q /sys/kernel/debug    || mount -t debugfs debugfs /sys/kernel/debug
mountpoint -q /sys/kernel/tracing  || mount -t tracefs tracefs /sys/kernel/tracing

# The toy agent gets its own cgroup. Every descendant inherits it, so it identifies the whole tree.
CG=/sys/fs/cgroup/akl_toy
mkdir -p "$CG"
CGID=$(stat -c %i "$CG")          # on cgroup v2 the directory inode IS the cgroup id
trap 'rmdir "$CG" 2>/dev/null' EXIT

in_toy_cgroup() { sh -c 'echo $$ > "$0/cgroup.procs"; exec "$@"' "$CG" "$@"; }

wait_for() {  # wait_for <pattern> <file>
  for _ in $(seq 1 100); do grep -q "$1" "$2" 2>/dev/null && return 0; sleep 0.2; done
  echo "TIMEOUT waiting for '$1'"; cat "$2"; return 1
}
