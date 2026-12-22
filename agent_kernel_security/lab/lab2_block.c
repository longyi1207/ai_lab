// Lab 2 loader: load + attach the LSM program, print ring-buffer events. Detaches on exit (nothing is pinned).
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <sys/stat.h>
#include <bpf/libbpf.h>
#include "lab2_block.skel.h"

struct event { unsigned int pid; unsigned long long cgid; char comm[16]; char name[32]; };

static volatile sig_atomic_t stop;
static void on_signal(int sig) { stop = 1; }

static int on_event(void *ctx, void *data, size_t len)
{
    const struct event *e = data;
    printf("EVENT denied open: pid=%u comm=%s file=%s cgroup_id=%llu\n", e->pid, e->comm, e->name, e->cgid);
    return 0;
}

int main(int argc, char **argv)
{
    struct stat st;
    if (argc != 2 || stat(argv[1], &st)) {
        fprintf(stderr, "usage: %s /sys/fs/cgroup/<toy-agent-cgroup>\n", argv[0]);
        return 1;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);

    struct lab2_block_bpf *skel = lab2_block_bpf__open();
    if (!skel) { perror("open"); return 1; }
    skel->rodata->target_cgid = st.st_ino;

    if (lab2_block_bpf__load(skel) || lab2_block_bpf__attach(skel)) {
        fprintf(stderr, "load/attach failed\n");
        lab2_block_bpf__destroy(skel);
        return 1;
    }
    struct ring_buffer *rb = ring_buffer__new(bpf_map__fd(skel->maps.events), on_event, NULL, NULL);
    if (!rb) { perror("ringbuf"); lab2_block_bpf__destroy(skel); return 1; }

    printf("READY lsm/file_open attached, scope cgroup_id=%llu\n", (unsigned long long)st.st_ino);
    while (!stop)
        ring_buffer__poll(rb, 100);
    ring_buffer__consume(rb);

    ring_buffer__free(rb);
    lab2_block_bpf__destroy(skel);
    printf("loader exited, program detached\n");
    return 0;
}
