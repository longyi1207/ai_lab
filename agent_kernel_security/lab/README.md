# Lab: how the Linux kernel can watch and block an "AI agent" process

The "agent" is `toyagent.sh`: it reads `workspace/notes.txt`, tries to read `secret/secret.txt` (a dummy value),
starts a child process, and makes one HTTPS request to example.com.

## Prerequisites

- Docker Desktop, running and signed in. macOS itself has no eBPF; everything runs in Docker's Linux VM.
- Tested on Apple silicon, VM kernel `7.0.12-linuxkit` (aarch64). The Lab 2 compile flag (`-D__TARGET_ARCH_arm64`)
  and the Lab 4 libssl path are arm64-specific.
- Network access (Ubuntu packages on first build, example.com at run time).

## Run everything

```sh
cd agent_kernel_security/lab        # from the repository root
./run_all.sh          # builds akl-lab:24.04 (about 2 min the first time), then runs probe + labs (a few seconds)
```

To run a single lab, build the image once (`docker build -t akl-lab:24.04 - < Dockerfile`), then:

```sh
# probe, lab1, lab2, lab4 (privileged: loading BPF needs it)
docker run --rm --privileged --pid=host -v "$PWD:/lab" akl-lab:24.04 sh /lab/lab2.sh
# lab3 (deliberately unprivileged)
docker run --rm --user 1000:1000 --cap-drop ALL --security-opt no-new-privileges -v "$PWD:/lab" akl-lab:24.04 sh /lab/lab3.sh
```

## What each lab shows

**Probe** (`00_probe.sh` -> `00_kernel_probe.txt`). Which kernel features exist: active security modules, BTF, config flags.
It decides which of the labs below are possible.

**Lab 1, observe** (`lab1_observe.bt`, `lab1.sh` -> `lab1_output.txt`). bpftrace records every program start (`execve`)
and file open (`openat`) of the toy agent's whole process tree, and nothing else. Scope is a cgroup id, which child
processes inherit; the secret read shows up as an ordinary successful open.

**Lab 2, block with BPF-LSM** (`lab2_block.bpf.c`, `lab2_block.c`, `lab2.sh` -> `lab2_output.txt`). A small eBPF program on the
`file_open` security hook refuses `secret.txt` to the toy agent's cgroup, before any byte is read, and reports each denial
to user space. It also shows the weakness of this simple rule: a hard link with another name gets the same data.

**Lab 3, Landlock** (`lab3_landlock.c`, `lab3.sh` -> `lab3_output.txt`). An ordinary user with no capabilities restricts its
own process to an allow-list and then starts the agent; no eBPF, no root. It also denies TCP connect, refuses the
hard-link trick, and shows that the rules do not work on Docker Desktop's Mac-shared folder.

**Lab 4, TLS plaintext** (`lab4_ssl.bt`, `lab4.sh` -> `lab4_output.txt`). A uprobe on OpenSSL's `SSL_write` prints the
HTTPS request before it is encrypted. This observes only; it blocks nothing.

## Things to keep in mind

- Scope in Labs 1, 2, 4 is a cgroup id, not the process name: the process that reads the secret is called `cat`,
  so matching on the agent's name would miss it. A process with root privileges could move itself out of the cgroup.
- Lab 2 returns `-EPERM`, so the message is "Operation not permitted". Landlock returns "Permission denied" (`EACCES`).
- Lab 2 matches the file's name only. It is a teaching example, not a security policy.
- Lab 1 traces `openat` only (not `openat2` or io_uring opens) and prints the path string the process passed in.
- Lab 4 covers this curl (dynamically linked OpenSSL, HTTP/1.1 forced for readability). It does not see responses, and
  programs using other or statically linked TLS libraries would need different hooks (not tested here).
- Nothing is pinned to bpffs; BPF programs detach when the loader or bpftrace exits.
