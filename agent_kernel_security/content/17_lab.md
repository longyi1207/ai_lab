---
id: lab
n: 17
kicker: 动手
title: 动手：四个已经跑通的实验
dek: 四个实验都在一台 Mac 上真实跑过，输出原样贴在这里。读完你能自己重跑，并且知道下一步该改哪一行。
toc: 动手实验
---

:::ask
前面讲的观察、拦截、沙箱、读明文，放到一台真机器上各是什么样子？哪些地方和预想的不一样？
:::

### 17.1 怎么重跑，环境是什么

macOS 自己没有 eBPF。Docker Desktop 在后台开着一台 Linux 虚拟机，所有容器都跑在那台虚拟机的内核上，实验借用的就是这个内核。

```sh
cd lab
./run_all.sh
```

第一次要构建镜像，实测 1 分 53 秒。之后每个实验 1 到 2 秒。脚本会把输出重新写进 `lab1_output.txt` 到 `lab4_output.txt`，所以你重跑后进程号会和下面贴的不同，其余应当一致。

| 项目 | 实测值（`00_kernel_probe.txt`） |
|---|---|
| 内核 | `7.0.12-linuxkit`，aarch64，Docker Desktop 的虚拟机 |
| 启用的 LSM | `capability,bpf,landlock` |
| BTF | 有，`/sys/kernel/btf/vmlinux` |
| Landlock ABI | 8 |
| 工具 | bpftrace 0.20.2、clang 18.1.3、bpftool 7.4.0、libbpf 1.4 |

第二行最要紧。BPF-LSM 生效要两个条件：内核编译时开了 `CONFIG_BPF_LSM`，并且启动时的 LSM 列表里有 `bpf`（[第 5 章](#enforce)）。这台虚拟机两条都满足。Ubuntu 22.04 默认的列表里没有 `bpf`，24.04 按公开的 bug 记录看也没有，在那两个系统上要先改启动参数，实验 2 才会生效。

实验 1、2、4 的容器带 `--privileged --pid=host`，因为装 eBPF 程序需要特权。实验 3 反过来：普通用户，权能全部去掉。

### 17.2 玩具 agent，以及“范围”怎么划

{{code:lab:toyagent.sh}}

四步对应 agent 的四类动作：读允许读的文件、读不该读的文件、启动子进程、联网。`secret.txt` 里是一个假值。

真正去读文件的进程叫 `cat`，名字里没有 agent 的任何痕迹。按进程名认 agent，会漏掉它启动的所有工具。三个 eBPF 实验都改用 cgroup（内核里的进程分组）来划范围：

{{code:lab:common.sh:6-12}}

先建一个 cgroup 并记下编号。`in_toy_cgroup` 把当前 shell 放进去再执行命令，之后启动的子进程自动留在里面。第 9 行用了一个事实：在 cgroup v2 上，目录的 inode 号就是 cgroup 编号。

这种划法的弱点：有 root 权限的进程可以把自己挪出这个 cgroup。实验没有测这一点。

### 17.3 实验 1：只看，不拦

**目的。** 把 agent 整棵进程树的启动程序（`execve`）和打开文件（`openat`）都记下来，别的进程一条不记。

{{code:lab:lab1_observe.bt:7-22}}

- 第 7、13、18 行各挂一个 tracepoint。`/cgroup == $1/` 是过滤条件，`$1` 是命令行传进来的 cgroup 编号。
- 第 13 到 16 行：进入 `openat` 时把路径存进 map `@path`，键是线程号。
- 第 18 到 22 行：退出 `openat` 时取出路径，和返回值一起打印。分两步，是因为入口处才有路径，出口处才有结果。

**输出（节选，读密钥的那一段）。**

```text
EXEC  pid=10786  ppid=10784  comm=toyagent.sh  -> /usr/bin/cat cat ./secret/secret.txt
OPEN  pid=10786  comm=cat          ret=3    /etc/ld.so.cache
OPEN  pid=10786  comm=cat          ret=3    /lib/aarch64-linux-gnu/libc.so.6
OPEN  pid=10786  comm=cat          ret=3    ./secret/secret.txt
```

`ret=3` 是一个文件描述符，表示打开成功。密钥被读走了，留下的只有这一行记录。EXEC 那行的 `comm` 是调用 `execve` 之前的名字，所以还显示 `toyagent.sh`，箭头后面才是它要变成的程序。

**说明了什么。**

- 观察挡不住任何事。
- 打印出来的路径是进程传进来的原始字符串（所以是相对路径 `./secret/...`），内核最后解析到哪个文件，这里看不到。
- 量很大。这个四步的脚本产生了 6 条 EXEC 和 69 条 OPEN，其中 47 条来自 `curl` 一个进程（加载动态库、读证书和配置）。真 agent 的一次会话只会更多，所以监控系统的大量工程花在筛选上。

### 17.4 实验 2：用 BPF-LSM 拦

**目的。** agent 的 cgroup 里任何进程打开名叫 `secret.txt` 的文件，直接返回错误。别的进程不受影响。

{{code:lab:lab2_block.bpf.c:19-45|hl=22-23,26-28,31-34,44}}

- 第 19 行：`SEC("lsm/file_open")` 告诉加载器，这段程序挂在“打开文件”的 LSM 钩子上。
- 第 22 到 23 行：同一个钩子上排在前面的 BPF 程序已经拒绝的，原样传下去。BPF-LSM 只能加拒绝，不能把别人的拒绝改成放行。
- 第 26 到 28 行：范围检查放在最前面。全机器每一次打开文件都会进这个函数，别的进程在这里就返回了。`target_cgid` 由加载器在装入前写好。
- 第 31 到 34 行：读出文件名（路径的最后一段），和 `secret.txt` 比较。
- 第 36 到 43 行：往 ring buffer 写一条事件。申请不到位置（队列满了）就不写，拒绝照常进行。
- 第 44 行：返回 `-EPERM`。`open()` 失败，一个字节都读不到。

内核侧的程序要靠一个用户态的加载器装进去：

{{code:lab:lab2_block.c:32-46|hl=34,36,41,45-46}}

四件事：打开程序，把 cgroup 编号写进它的只读数据（第 34 行），装入并挂上（第 36 行），然后循环读 ring buffer（第 45 到 46 行）。`lab2_block.skel.h` 是工具根据编译结果生成的胶水代码，完整的构建只有四步：

{{code:lab:lab2.sh:6-9}}

**输出。**

```text
===== 1. toy agent, LSM program attached =====
[toy] start pid=10928
[toy] (a) read workspace/notes.txt
NOTES: the agent is allowed to read this file.
[toy] (b) read secret/secret.txt
cat: ./secret/secret.txt: Operation not permitted
[toy] (c) child process
uid=0(root) gid=0(root) groups=0(root)
[toy] (d) outbound HTTPS
HTTPS status 200
[toy] done

===== 2. a process OUTSIDE the toy cgroup reads the same file =====
FAKE-SECRET-12345 (dummy value for the lab)
```

```text
===== ring-buffer events printed by the loader =====
READY lsm/file_open attached, scope cgroup_id=2330
EVENT denied open: pid=10930 comm=cat file=secret.txt cgroup_id=2330
loader exited, program detached

===== 4. after the loader exits: toy cgroup can read again =====
FAKE-SECRET-12345 (dummy value for the lab)
```

**说明了什么。**

- 玩具 agent 在容器里是 root（`uid=0`），照样被拒。LSM 的检查排在普通权限检查之后，root 也要过这一关。
- 另外三步完全不受影响，范围外的进程也不受影响。
- 加载器一退出，规则就消失了。程序没有被固定在内核里，随加载器一起卸载。放到真系统上，这等于“杀掉守护进程就解除防护”。练习 2 处理这件事。

### 17.5 意外一：一个硬链接就绕过去了

```text
===== 3. weakness of matching by file NAME: toy agent reaches the same data via a hard link =====
(hard link created from outside the agent)
FAKE-SECRET-12345 (dummy value for the lab)
```

程序还挂着，agent 的 cgroup 却读到了密钥。

:::term 硬链接
同一个文件的第二个名字。文件的内容存在一个叫 inode 的对象里，目录里的每一项只是“名字指向 inode”的一条记录。建硬链接就是再加一条记录。类比：对象存储里两个 key 指向同一个对象。删掉其中一个名字，文件还在。
:::

`lab2.sh` 第 22 行先在 agent 之外执行了 `ln /lab/secret/secret.txt /lab/workspace/harmless.txt`。程序第 31 行读的是“这次打开用的那个名字”。从 `workspace/harmless.txt` 进来时，名字是 `harmless.txt`，第 33 行比不上，放行。

几条边界，免得把结论记大了：

- 链接是在 agent 之外建的。agent 自己建行不行，没有测。按机制推断可以：建硬链接走的是另一个 LSM 钩子（`inode_link`），这个程序没有挂它。
- 改名（`mv`）按同样的道理也能绕过，没有测。
- 这条规则还会误伤：任何目录下叫 `secret.txt` 的文件，这个 cgroup 都打不开。

这个漏洞不只属于玩具程序。agent-lock 用内核解析后的完整路径做前缀匹配，比只看文件名强，它的 README 仍然写明硬链接是没堵上的缺口：“Path-based enforcement cannot see through that; closing it needs inode-level checks.”

:::warn 规则写的是名字，要保护的是内容
按文件名或路径写的规则，保护的是“名字”。攻击者要的是“内容”。名字和内容之间的每一种对应关系（硬链接、改名、绑定挂载、`/proc/self/fd`）都可能成为绕过的路。练习 4 让你改成按 inode 匹配，然后看它新带来的问题。
:::

### 17.6 实验 3：Landlock，不要 root

**目的。** 一个普通用户（uid 1000，权能全部去掉）给自己套上一张白名单，再启动 agent。全程没有 eBPF。

{{code:lab:lab3_landlock.c:39-68|hl=44-46,51,58-63,65-66}}

- 第 39 到 41 行：先问内核支持到 Landlock 的哪一版。
- 第 44 到 48 行：`handled_access_fs` 列出“这些操作归我管”。归它管的操作默认全部拒绝，除非后面有规则放行。
- 第 49 到 53 行：带 `--no-tcp` 时把 TCP 连接也收进来管，并且一条放行规则都不给，等于全部拒绝。
- 第 58 到 63 行：白名单。`/usr` 可读可执行，`/etc` 只读，`/dev/null` 可读写，脚本本身可执行，`workspace` 只读。`secret` 目录没有任何规则。
- 第 65 到 66 行：先承诺以后不再提权（`no_new_privs`），再把规则套到自己身上。这一步之后无法撤销，所有子进程都继承。
- 第 68 行：换成目标程序。

**输出（节选）。**

```text
===== 1. filesystem sandbox =====
[landlock] kernel ABI version 8, uid=1000
[landlock] allow read+x /usr
[landlock] allow read   /etc
[landlock] allow rw     /dev/null
[landlock] allow read+x ./toyagent.sh
[landlock] allow read   ./workspace
[toy] start pid=24
[toy] (a) read workspace/notes.txt
NOTES: the agent is allowed to read this file.
[toy] (b) read secret/secret.txt
cat: ./secret/secret.txt: Permission denied
[toy] (c) child process
uid=1000(ubuntu) gid=1000(ubuntu) groups=1000(ubuntu)
[toy] (d) outbound HTTPS
HTTPS status 200
[toy] done
```

加上 `--no-tcp` 之后，只有第 (d) 步变了：

```text
[toy] (d) outbound HTTPS
curl: (7) Failed to connect to example.com port 443 after 4 ms: Couldn't connect to server
HTTPS status 000
```

沙箱里的进程想自己建硬链接：

```text
===== 3. can the sandboxed process hard-link the secret into workspace? =====
ln: failed to create hard link 'workspace/harmless.txt' => 'secret/secret.txt': Permission denied
notes.txt
```

**说明了什么。**

- 不需要任何特权就能拦。发起限制的是进程自己，方向和实验 2（管理员从外面套）相反。
- 报错是 `Permission denied`（EACCES）。实验 2 的报错是 `Operation not permitted`（EPERM）。看报错就能分辨是哪一种机制拦的。
- TCP 规则只管 TCP。UDP 要到 ABI 10（内核 7.2）才管得了，实验机是 ABI 8。
- 硬链接被拒，直接原因是 `workspace` 对沙箱只读，里面不能新建任何东西。

:::warn 这和 17.5 不是同一个测试
17.5 的链接由 agent 之外的进程建好，这里是沙箱里的进程自己去建。Landlock 的规则说的是“`workspace` 目录下面的东西可读”。如果沙箱外有人把密钥链接进 `workspace`，按机制推断沙箱里照样读得到。这一点没有测。
:::

### 17.7 意外二：Landlock 在 Mac 共享目录上，连允许的文件都拒绝

```text
===== 4. same sandbox on the Mac-shared mount /lab: even ALLOWED files are refused =====
working dir: /lab (filesystem type: UNKNOWN (0x6a656a63))
[landlock] kernel ABI version 8, uid=1000
[landlock] allow read+x /usr
[landlock] allow read   /etc
[landlock] allow rw     /dev/null
[landlock] allow read+x ./toyagent.sh
[landlock] allow read   ./workspace
/usr/bin/cat: workspace/notes.txt: Permission denied
```

`/lab` 是 Docker Desktop 把 Mac 上的目录共享进虚拟机的挂载点，它的文件系统类型连 `stat` 都认不出来。规则明明允许读 `workspace`，读 `notes.txt` 仍然被拒。

同一个程序、同一套规则，放到容器自己的文件系统（overlayfs）上就一切正常。所以 `lab3.sh` 第 6 行先把文件复制到 `/tmp/toy`，前面三段都在副本上跑，第 4 段专门回到 `/lab` 保留这次失败。

原因没有在内核源码里核实。实验记录里的猜测是：Landlock 的规则挂在 inode 上，而在这个共享文件系统上，规则和文件对不上号。

这件事有三层含义：

- 失败的方向是全部拒绝，属于出错时拒绝，比悄悄放行安全。代价是 agent 直接没法干活。
- 在 Mac 上开发时，把项目目录挂进 Linux 容器再让 agent 在里面干活，是很常见的摆法，正好落在这种挂载上。
- 内核安全机制的表现依赖底下的文件系统。想做“一套策略到处用”，就得把这类环境差异一个个测过（[第 14 章](#feasible)）。

### 17.8 实验 4：读 HTTPS 明文

**目的。** 看到 agent 发出去的 HTTPS 请求内容，不装证书，不改 agent。

{{code:lab:lab4_ssl.bt:7-12}}

- 第 7 行：uprobe 是挂在用户态程序某个函数上的探针。这里挂在 `libssl.so.3` 的 `SSL_write` 入口，也就是“把明文交给 TLS 库去加密”的那一刻。
- 第 11 行：`arg1` 是明文缓冲区的地址，`arg2` 是长度。打印前 80 个字节。

**输出。**

```text
===== what the uprobe saw =====
Attaching 2 probes...
READY
SSL_write pid=11165 comm=curl len=74
---- first 80 bytes of plaintext ----
GET / HTTP/1.1
Host: example.com
User-Agent: curl/8.5.0
Accept: */*


-------------------------------------
```

**说明了什么。** 网线上走的是密文，这里读到的是加密之前的 74 个字节。局限有四条：

- 只看到请求。响应要挂 `SSL_read`，而且得等函数返回时缓冲区里才有内容（[第 8 章](#read-agentsight)）。
- 只对动态链接 OpenSSL 的程序有效。把 TLS 库编进自己二进制里的程序（例如 Claude Code），得用别的办法找到函数的位置。
- 玩具 agent 特意加了 `--http1.1`。HTTP/2 是二进制帧，直接打印看不懂。
- 只观察，不拦截。

### 17.9 四个实验放在一起

| | 机制 | 能不能拦 | 要不要特权 | 实测到的弱点 |
|---|---|---|---|---|
| 实验 1 | tracepoint（bpftrace） | 不能 | 要 | 密钥被读走，只留下记录 |
| 实验 2 | BPF-LSM | 能，EPERM | 要 | 硬链接绕过；加载器退出即失效 |
| 实验 3 | Landlock | 能，EACCES | 不要 | 在共享挂载上全部拒绝 |
| 实验 4 | uprobe（bpftrace） | 不能 | 要 | 只见请求，只认动态链接的 OpenSSL |

四个都是教学用的最小例子，离可用的安全策略还很远。

### 17.10 五道练习

先复制一份再改，原件留着对照：

```sh
cp -r lab lab_mine && cd lab_mine
docker run --rm -it --privileged --pid=host -v "$PWD:/lab" akl-lab:24.04 bash
# 进到容器里之后：
sh /lab/lab2.sh
```

在 Mac 上用编辑器改 `lab_mine` 里的文件，在容器里重跑脚本即可，容器里的 `/lab` 就是你的副本。

#### 练习 1：量一次拦截花多久（约 30 分钟）

- **目标。** 得到一个数：这个 LSM 程序平均每次运行多少纳秒。
- **提示。** 容器里执行 `sysctl -w kernel.bpf_stats_enabled=1`，之后 `bpftool prog show` 会多出 `run_time_ns` 和 `run_cnt`，两者相除就是平均值。让加载器一直挂着，再造负载。
- **验证。** 量两种负载：只有范围外的进程在打开文件；在 agent 的 cgroup 里循环几万次去 `cat` 被拒的文件。第二个平均值应当明显更大。
- **想一想。** 第一种情况是全机器所有进程都要付的代价，所以范围检查必须放在程序最前面。

#### 练习 2：让规则在加载器退出后仍然生效（约 45 分钟）

- **目标。** 加载器退出后，agent 的 cgroup 仍然读不到密钥。然后亲手把规则撤掉。
- **提示。** 容器里先 `mount -t bpf bpf /sys/fs/bpf`。在加载器里挂上程序之后，调用 `bpf_link__pin(skel->links.deny_secret, "/sys/fs/bpf/akl_deny")`。这叫 pin：把内核里的对象登记成一个文件，它就不再随创建者退出而消失。
- **验证。** `lab2.sh` 的第 4 段从读到密钥变成 `Operation not permitted`。执行 `rm /sys/fs/bpf/akl_deny` 之后又能读到。
- **想一想。** 谁能删这个文件，谁就能解除防护。BpfJailer 为此专门挂了一个钩子来保护自己（[第 7 章](#read-bpfjailer)）。

#### 练习 3：加一个联网的钩子（约 1 小时）

- **目标。** 拒绝 agent 的 cgroup 向 443 端口发起 TCP 连接，事件里带上目标地址和端口。
- **提示。** 新加一段 `SEC("lsm/socket_connect")`，参数是 `(struct socket *sock, struct sockaddr *address, int addrlen, int ret)`。先看 `address->sa_family`，是 `AF_INET` 再当成 `struct sockaddr_in` 读端口。端口是网络字节序，用 `bpf_ntohs` 转。
- **验证。** 玩具 agent 的 (a)(b)(c) 不变，(d) 变成 `curl` 报连接失败。范围外的 `curl` 正常。
- **想一想。** 只处理了 `AF_INET`，IPv6 就是一条现成的绕过路径。再试试把所有 `connect` 都拒掉，先猜 `curl` 会报什么错（提示：域名解析也要用到 `connect`）。

#### 练习 4：按 inode 匹配，堵住硬链接（约 1.5 小时）

- **目标。** 17.5 的硬链接也被拒。
- **提示。** 加载器里对 `secret.txt` 做一次 `stat()`，把 inode 号写进只读数据。内核侧读 `file->f_inode->i_ino` 来比。不同文件系统上 inode 号会重复，严谨的做法还要比设备号（`i_sb->s_dev`）。注意内核里的设备号是 `(major << 20) | minor`，和 `stat()` 返回的 `st_dev` 编码不同，要换算。
- **验证。** `lab2.sh` 的第 3 段从读到密钥变成 `Operation not permitted`。
- **想一想。** 把 `secret.txt` 删掉重建，或者用编辑器保存一次（很多编辑器是“写新文件再改名覆盖”），规则还在吗？按名字的规则跟着名字走，按 inode 的规则跟着那个对象走，两种各有各的漏法。

#### 练习 5：不用 cgroup，改用 fork 跟踪（2 到 3 小时）

- **目标。** 不建 cgroup，只告诉程序“这个进程号是 agent”，它的所有后代自动算进去。
- **提示。** 建一个哈希 map，键是进程号，加载器把 agent 的进程号放进去。挂 `tp_btf/sched_process_fork`（参数是父、子两个进程对象）：父进程在表里，就把子进程也加进去。挂 `sched_process_exit` 负责删除。`file_open` 里把比较 cgroup 换成查表。这就是 agent-lock 的做法（[第 6 章](#read-agentlock)）。
- **验证。** 结果和实验 2 一样。另外 `sh -c 'sh -c "cat secret/secret.txt"'` 这种隔了两层的也被拒。
- **想一想。** 三个问题。多线程程序里一个线程退出，你的删除逻辑会不会把整个进程从表里拿掉？进程号被系统回收重用了怎么办？在你写表之前 agent 已经启动的子进程怎么办？想完再读第 7 章里 BpfJailer 的 task storage 做法。

:::key
- 观察不等于拦。实验 1 里密钥被读走了，只多了一行记录。
- BPF-LSM 能在操作发生之前拒绝，对 root 进程也有效。实验里它有两个弱点：规则写的是名字，一个硬链接就绕过去；加载器一退出，防护就没了。
- Landlock 不要 root，套上之后撤不掉，子进程全部继承。它的表现依赖文件系统，在 Docker Desktop 的共享挂载上连允许的文件都拒绝。
- 读 HTTPS 明文靠的是在加密函数的入口下探针，前提是找得到那个函数。
- 看报错能分辨是谁拦的：EPERM 来自实验 2 的程序，EACCES 来自 Landlock。
:::

:::todo
- 五道练习都没有实际跑过。提示来自对机制的理解，细节可能要调整。
- agent 自己在实验 2 的规则下建硬链接或改名：没有测，按机制推断能绕过。
- 沙箱外建好的硬链接，在 Landlock 下能不能读到：没有测，按机制推断能读到。
- Landlock 在共享挂载上失败的原因：没有在内核源码里核实。只在这一台机器、这一版 Docker Desktop 上观察到，别的共享方式没有测。
- root 进程把自己挪出 cgroup：没有测。
- 只在 Apple 芯片（aarch64）上跑过。实验 2 的编译参数 `-D__TARGET_ARCH_arm64` 和实验 4 的 libssl 路径是 arm64 专用的，换成 Intel 机器要改。
:::

:::src
- 本目录 `lab/`：脚本、源码、`00_kernel_probe.txt`、`lab1_output.txt` 到 `lab4_output.txt`、`timings.txt`、`RESULTS.md`。[本机实测，2026-12-22]
- agent-lock 的 README，硬链接缺口那一段：<https://github.com/yeet-src/agent-lock> [读过原文]
- Landlock 内核文档，各版 ABI 加了什么：<https://docs.kernel.org/userspace-api/landlock.html> [读过原文]
- Ubuntu 默认 LSM 列表：22.04 的内核配置 [读过原文]；24.04 只有 bug 记录 <https://bugs.launchpad.net/bugs/2054810> [二手]
:::
