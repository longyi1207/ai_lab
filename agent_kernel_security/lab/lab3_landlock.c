// Lab 3: Landlock. An unprivileged process restricts ITSELF, then execs the target; children inherit it.
//   usage: lab3_landlock [--no-tcp] <command> [args...]      (run from the lab directory)
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <linux/landlock.h>

#define FS_RO   (LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_READ_DIR)
#define FS_EXEC (FS_RO | LANDLOCK_ACCESS_FS_EXECUTE)

static void die(const char *what) { perror(what); exit(1); }

static void allow(int ruleset, const char *path, __u64 access)
{
    struct landlock_path_beneath_attr rule = { .parent_fd = open(path, O_PATH | O_CLOEXEC) };
    struct stat st;
    if (rule.parent_fd < 0 || fstat(rule.parent_fd, &st)) die(path);
    if (!S_ISDIR(st.st_mode))   // rules on a single file may not carry directory rights
        access &= LANDLOCK_ACCESS_FS_EXECUTE | LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_WRITE_FILE;
    rule.allowed_access = access;
    if (syscall(SYS_landlock_add_rule, ruleset, LANDLOCK_RULE_PATH_BENEATH, &rule, 0)) die("add_rule");
    close(rule.parent_fd);
    fprintf(stderr, "[landlock] allow %-6s %s\n", (access & LANDLOCK_ACCESS_FS_EXECUTE) ? "read+x" :
            (access & LANDLOCK_ACCESS_FS_WRITE_FILE) ? "rw" : "read", path);
}

int main(int argc, char **argv)
{
    int no_tcp = argc > 1 && !strcmp(argv[1], "--no-tcp");
    char **cmd = argv + 1 + no_tcp;
    if (!cmd[0]) { fprintf(stderr, "usage: %s [--no-tcp] cmd...\n", argv[0]); return 1; }

    int abi = syscall(SYS_landlock_create_ruleset, NULL, 0, LANDLOCK_CREATE_RULESET_VERSION);
    if (abi < 0) die("Landlock unavailable");
    fprintf(stderr, "[landlock] kernel ABI version %d, uid=%d\n", abi, (int)getuid());

    // Everything listed here is DENIED unless a rule below grants it.
    struct landlock_ruleset_attr attr = {
        .handled_access_fs = (LANDLOCK_ACCESS_FS_MAKE_SYM << 1) - 1,   // all ABI-1 rights
    };
    if (abi >= 2) attr.handled_access_fs |= LANDLOCK_ACCESS_FS_REFER;
    if (abi >= 3) attr.handled_access_fs |= LANDLOCK_ACCESS_FS_TRUNCATE;
    if (no_tcp) {
        if (abi < 4) { fprintf(stderr, "no TCP rules before ABI 4\n"); return 1; }
        attr.handled_access_net = LANDLOCK_ACCESS_NET_CONNECT_TCP;     // no allow rule = no TCP connect
        fprintf(stderr, "[landlock] deny all TCP connect\n");
    }
    int rs = syscall(SYS_landlock_create_ruleset, &attr, sizeof(attr), 0);
    if (rs < 0) die("create_ruleset");

    // What a shell + curl need in order to run at all.
    allow(rs, "/usr", FS_EXEC);
    allow(rs, "/etc", FS_RO);
    allow(rs, "/dev/null", LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_WRITE_FILE);
    allow(rs, "./toyagent.sh", FS_EXEC);
    // The agent's actual data: read-only, workspace only. ./secret gets no rule.
    allow(rs, "./workspace", FS_RO);

    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) die("no_new_privs");
    if (syscall(SYS_landlock_restrict_self, rs, 0)) die("restrict_self");
    close(rs);
    execvp(cmd[0], cmd);
    die("execvp");
}
