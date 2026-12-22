# Results (run on 2026-12-22)

All four labs and the kernel probe ran. Raw output: `00_kernel_probe.txt`, `lab1_output.txt` ... `lab4_output.txt`,
`timings.txt`.

## Kernel facts

| Item | Value |
|---|---|
| Kernel | `7.0.12-linuxkit`, aarch64 (Docker Desktop VM) |
| Active LSMs | `capability,bpf,landlock` |
| BTF `/sys/kernel/btf/vmlinux` | present (6,710,304 bytes) |
| `CONFIG_BPF_LSM`, `CONFIG_BPF_KPROBE_OVERRIDE`, `CONFIG_SECURITY_LANDLOCK` | all `y` |
| `CONFIG_DEBUG_INFO_BTF`, `CONFIG_UPROBE_EVENTS`, `CONFIG_FUNCTION_ERROR_INJECTION`, `CONFIG_SECCOMP_FILTER` | all `y` |
| `CONFIG_LSM` | `"yama,loadpin,safesetid,integrity,bpf,landlock"` |
| Landlock ABI (from Lab 3) | 8 |

## Per lab

| Step | Ran | Time of final run |
|---|---|---|
| Image build (first time only) | yes | 1 min 53 s |
| Probe | yes | under 1 s |
| Lab 1 observe | yes | 2 s |
| Lab 2 BPF-LSM block | yes | 1 s |
| Lab 3 Landlock | yes, after moving off the shared mount | 1 s |
| Lab 4 SSL_write uprobe | yes | 1 s |

Total session, from starting Docker to these results: about 6 minutes of wall clock.

### Lab 1

```
EXEC  pid=10786  ppid=10784  comm=toyagent.sh  -> /usr/bin/cat cat ./secret/secret.txt
OPEN  pid=10786  comm=cat          ret=3    ./secret/secret.txt
```

`ret=3` is a file descriptor: the read succeeded. Observation alone stops nothing.

### Lab 2

```
cat: ./secret/secret.txt: Operation not permitted
EVENT denied open: pid=10930 comm=cat file=secret.txt cgroup_id=2330
```

The toy agent's other steps still worked (HTTPS 200). A process outside the cgroup read the file, and after the loader
exited the toy cgroup could read it again. **The rule is bypassable:** after a hard link `workspace/harmless.txt` was made
(from outside the agent), the agent's cgroup read the secret through it while the program was attached.

### Lab 3 (uid 1000, `CapEff: 0000000000000000`)

```
cat: ./secret/secret.txt: Permission denied
curl: (7) Failed to connect to example.com port 443 after 4 ms: Couldn't connect to server      <- with --no-tcp
ln: failed to create hard link 'workspace/harmless.txt' => 'secret/secret.txt': Permission denied
```

The hard-link attempt here was made from inside the sandbox. The TCP rule does not cover UDP.

### Lab 4

```
SSL_write pid=11165 comm=curl len=74
GET / HTTP/1.1
Host: example.com
User-Agent: curl/8.5.0
Accept: */*
```

## Problems hit

1. **Docker required sign-in.** For about the first minute, `docker ps` answered "This machine is required to be signed in
   while using Docker Desktop" (`docker info` still printed kernel facts). It then started working with no action taken here.
2. **Landlock on the Mac-shared folder.** First run of Lab 3 ended in `execvp: Permission denied`. On `/lab`
   (filesystem `fakeowner`, Docker Desktop's share) even explicitly allowed files are refused, while the same binary and
   rules work on overlayfs. Lab 3 therefore copies the toy files to `/tmp/toy`; section 4 of its output keeps the failure.
   The likely cause is that Landlock's inode-based rules do not match on that filesystem; that was not verified in source.
3. Cosmetic, fixed: `vmlinux.h` compiler warnings, one stray byte in the Lab 4 dump, a deprecated bpftrace variable name.

## Safety

The only BPF program that denies anything (Lab 2) returns early for every process outside the toy agent's cgroup.
Nothing was pinned. Only the lab directory was mounted from the host, and lab containers ran with `--rm`.
