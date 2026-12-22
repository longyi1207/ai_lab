// Lab 2: BPF-LSM program. Deny opening any file named "secret.txt" -- only for the toy agent's cgroup.
#include "vmlinux.h"
#include <bpf/bpf_helpers.h>
#include <bpf/bpf_tracing.h>
#include <bpf/bpf_core_read.h>

#define EPERM 1

// Set by the loader before load. 0 means "match nothing".
const volatile __u64 target_cgid = 0;

struct event { __u32 pid; __u64 cgid; char comm[16]; char name[32]; };

struct {
    __uint(type, BPF_MAP_TYPE_RINGBUF);
    __uint(max_entries, 64 * 1024);
} events SEC(".maps");

SEC("lsm/file_open")
int BPF_PROG(deny_secret, struct file *file, int ret)
{
    if (ret)                      // an earlier BPF program on this hook said no: keep it
        return ret;

    // Scope check FIRST: every other process on the machine leaves here.
    __u64 cgid = bpf_get_current_cgroup_id();
    if (!target_cgid || cgid != target_cgid)
        return 0;

    char name[32] = {};
    const unsigned char *d_name = BPF_CORE_READ(file, f_path.dentry, d_name.name);
    bpf_probe_read_kernel_str(name, sizeof(name), d_name);
    if (bpf_strncmp(name, 11, "secret.txt"))   // 11 = includes the trailing NUL
        return 0;

    struct event *e = bpf_ringbuf_reserve(&events, sizeof(*e), 0);
    if (e) {
        e->pid = bpf_get_current_pid_tgid() >> 32;
        e->cgid = cgid;
        bpf_get_current_comm(e->comm, sizeof(e->comm));
        __builtin_memcpy(e->name, name, sizeof(e->name));
        bpf_ringbuf_submit(e, 0);
    }
    return -EPERM;                 // the open() fails before any byte can be read
}

char LICENSE[] SEC("license") = "GPL";
