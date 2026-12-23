---
id: no-ebpf
n: 9
kicker: 另一条路
title: 不用 eBPF 的一派：Landlock、seccomp、沙箱
dek: 主流的 agent 沙箱几乎都没用 eBPF。这一章讲它们用的是什么、为什么这么选，以及这条路走不到的地方。
toc: 不用 eBPF 的一派
---

:::ask
这一章回答三个问题：Claude Code、Codex、OpenShell 这些 agent 沙箱在 Linux 上靠什么关住进程？它们为什么没有选 eBPF？这条路做不到什么？
:::

### 9.1 先澄清一个名字

你会经常看到“bubblewrap + seccomp-bpf”这种写法。这里的 bpf 和前五章讲的 eBPF 是两样东西。

seccomp 的过滤器用的是老式 BPF，通常写作 cBPF（classic BPF）。它最早是一种用来过滤网络包的极小指令集：没有 map，没有辅助函数，不能循环，也不能顺着指针去读内存。eBPF 是后来在它的基础上大幅扩展出来的。两者名字像，能力差得很远。

| | seccomp 用的 cBPF | 第 4 到 8 章的 eBPF |
|---|---|---|
| 谁能装 | 任何进程，给自己装 | root 或有 CAP_BPF 的进程 |
| 挂在哪 | 只有系统调用入口 | 很多内核挂载点，包括 LSM 钩子 |
| 看得到什么 | 调用号和 6 个整数参数 | 挂载点上的内核对象 |
| 能记状态吗 | 不能 | 能，用 map |
| 装上以后 | 撤不掉，子进程继承 | 可以卸；实验 2 里装载程序一退出规则就没了 |

所以“Codex 用了 seccomp-bpf”的意思是它用了系统调用过滤器，和 eBPF 没有关系。

### 9.2 共同的思路：进程自己把自己关起来

eBPF 的做法是外面站一个有特权的看守，盯着 agent 的进程（第 5 到 7 章）。这一派反过来：启动 agent 的那个程序先给自己上锁，再变成 agent。

具体顺序是这样的。沙箱程序先 fork 出一个子进程。子进程依次做四件事：声明“我以后不再获得新特权”，给自己加上 Landlock 规则，给自己装上 seccomp 过滤器，最后 exec 成 agent。从这一刻起，agent 和它启动的所有后代都带着这些限制，没有任何系统调用能把限制取消。

下面是 sandlock 里做这件事的原文。sandlock 是一个 Rust 写的无特权沙箱，对应论文 arXiv 2605.26298。

{{code:sandlock:crates/sandlock-core/src/context.rs:416-431|hl=417,421-426,431}}

- 第 417 行：`PR_SET_NO_NEW_PRIVS`。意思是“从现在起，我 exec 任何程序，权限都不会变多”。内核要求先做这一步，才允许没有特权的进程给自己装 Landlock 和 seccomp。
- 第 421 到 426 行：加 Landlock 规则。注释里写着 IRREVERSIBLE，不可撤销。
- 第 431 行：接下来装 seccomp 过滤器，同样不可撤销。
- 摘录之后才是 exec 那个不可信的程序。

顺序不能反。如果先 exec 再上锁，上锁的代码就要由不可信的程序自己来跑了。

:::like 像进程自己放弃 IAM 权限
设想一个任务启动后第一件事是调用“把我的权限缩小到只读这一个桶”。这个调用是单向的，它派生的所有子任务都继承缩小后的权限。Landlock 和 seccomp 就是这样的单向降权。

不像的地方：IAM 总有一个管理员能把权限加回来，这里没有。对这个进程来说，限制只能再叠一层更严的，不能放松。
:::

这个思路带来三个直接的好处：不需要 root；没有常驻的看守进程可以被杀掉；限制跟着进程走，子进程逃不出去。

### 9.3 Landlock：按路径和端口给自己降权

Landlock 是 5.13 进入内核的一个 LSM。它和 BPF-LSM 挂在同一批 LSM 钩子上（[第 5 章](#enforce)），区别在于它不需要特权，规则是固定格式，不用写程序。

用法分三步：

1. 声明要管哪几类操作，比如读文件、写文件、TCP 连接。被声明的类别从此默认拒绝。
2. 加规则把需要的部分放回来：“`/workspace` 下面允许读写”“只允许连 443 端口”。
3. 调用上锁的系统调用。从这一刻起生效，不可撤销。

因为检查发生在 LSM 钩子上，Landlock 看的是内核已经解析好的那个文件，不看路径字符串。还记得实验 2 里绕过文件名规则的那个硬链接吗？在实验 3 的 Landlock 下，agent 想自己建这个硬链接，这一步就被拒绝了（[第 17 章](#lab)）。

Landlock 的功能是按版本逐步加的，版本号叫 ABI：

| ABI | 内核 | 加了什么 |
|---|---|---|
| 1 | 5.13 | 文件系统访问权限 |
| 2 | 5.19 | 跨目录的链接和改名 |
| 3 | 6.2 | 截断文件 |
| 4 | 6.7 | TCP 的 bind 和 connect，按端口 |
| 5 | 6.10 | 设备上的 ioctl |
| 6 | 6.12 | 隔离抽象 UNIX socket 和信号 |
| 7 | 6.15 | 审计日志开关 |
| 8 | 7.0 | 一次对所有线程生效 |
| 9 | 7.1 | 路径名 UNIX socket |
| 10 | 7.2 | UDP |
| 11 | 7.3 | 上锁时顺带设 NO_NEW_PRIVS |
| 12 | 7.4 | 限制权能和命名空间的使用 |

实验机上的实验环境是 ABI 8。sandlock 要求至少 ABI 6，也就是内核 6.12；OpenShell 要求 ABI 3，也就是 6.2。

Landlock 管不了的事，内核文档自己列了：

- `chdir`、`stat`、`chmod`、`chown`、`flock`、`fcntl`、`access`、`setxattr`、`utime` 这些调用。
- 只能通过 `/proc/<pid>/fd` 够到的文件，以及已经打开的文件描述符上的 ioctl。
- 网络规则只能按端口写，不能按目标地址或域名。
- 规则最多叠 16 层。

它也只会回答允许或拒绝，不能停下来问人。审计日志的开关到 ABI 7 才有。

### 9.4 seccomp 过滤器：在入口挡掉整类调用

回到[第 3 章](#os)那张 open() 旅程图。seccomp 站在第 ① 站，也就是系统调用刚进内核的地方。它在那里只看得到调用号和 6 个整数参数。内核文档的原话是 “BPF programs may not dereference pointers”：过滤器不能顺着指针去读内存。

这决定了它擅长什么。open() 的路径是一个指针，connect() 的地址也是一个指针，过滤器都读不到，所以“只许打开某个目录”这种规则它写不出来。它能写的是“这个调用整个不许用”。sandlock 默认禁掉的清单里有 `mount`、`ptrace`、`bpf`、`unshare`、`io_uring_setup` 等三十多个。

`io_uring` 被整个禁掉是有原因的。通过它提交的操作放在一块共享内存里，不经过系统调用入口，seccomp 看不到（[第 5 章](#enforce)）。sandlock 和 Anthropic 的 sandbox-runtime 的做法一样：把建立和使用 io_uring 的那三个调用都禁掉。

### 9.5 seccomp 用户通知：现成的“先停住，问了再说”

过滤器除了回答允许或拒绝，还有第三种回答：把这次调用交给另一个进程决定。这就是 seccomp 用户通知，5.0 进入内核。

{{fig:seccomp_notify}}

被关住的进程发起系统调用后停住。持有通知描述符的监督进程收到一条消息：谁、哪个调用、6 个整数参数。监督进程判断完后回答，内核再让原进程继续。整个过程不需要 root。

:::like 像一个同步的 admission webhook
Kubernetes 的 API server 在写入对象之前，可以先同步调用一个外部 webhook，由它回答允许还是拒绝。seccomp 用户通知让内核对系统调用做同样的事，监督进程就是那个 webhook。

不像的地方很要紧：webhook 收到的是完整的对象。监督进程收到的只是几个整数，其中的指针要它自己去对方内存里读。它读完以后，内核还会再读一遍。
:::

手册里那句警告就是从这里来的。seccomp_unotify(2) 写的是：这个机制 “can not be used to implement a security policy!”，因为这样做出的决定 “would be inherently race-prone”。

竞态是这样发生的。监督进程读了对方内存里的路径，判断没问题，回答“继续”。内核这时才自己去读那个指针。对方的另一个线程可以在两次读之间把内容换掉。这就是[第 5 章](#enforce)讲过的先检查后使用的竞态（TOCTOU），只是换了个位置。

手册给的正路是：监督进程不回答“继续”，自己替对方把事办了，再把结果交回去。5.9 加的 ADDFD 就是为这个设计的。它让监督进程把自己打开的文件描述符塞给对方，当作这次调用的返回值。

sandlock 的监督循环长这样：

{{code:sandlock:crates/sandlock-core/src/seccomp/notif.rs:3461-3489|hl=3463,3478-3484}}

- 第 3463 行：`recv_notif` 取出一条等待裁决的系统调用。
- 第 3465 到 3475 行可以跳过，它们在处理“通知取到一半，对方进程被杀了”这类边角情况。
- 第 3478 到 3484 行：`handle_notification` 按调用类型分发处理，最后给内核一个回答。

它怎么躲开手册警告的那个坑，写在处理函数的一段注释里：

{{code:sandlock:crates/sandlock-core/src/seccomp/notif.rs:2668-2679}}

三类参数，三条对策：

1. **路径：监督进程根本不读。** 路径规则全部交给 Landlock，因为 Landlock 检查的是内核实际使用的那个对象。
2. **网络地址：监督进程替它连。** 它把地址抄到自己内存里检查，用 `pidfd_getfd` 复制对方的 socket，自己调用 connect，再把结果还回去。内核不会再去读对方的内存。作为兜底，Landlock 同时禁止子进程自己发起任何 TCP 连接。
3. **execve 的参数：冻结后复查。** 先把对方的其他线程冻住，再读一遍参数，和之前读到的一致才放行。冻不住就直接拒绝。

这三条合起来说明一件事：用户通知可以用来做“停下来问”，但要做对，监督进程得替内核干一部分活。sandlock 的 `notif.rs` 一个文件就有四千多行。

### 9.6 其余的零件

**命名空间和 bubblewrap。** 命名空间是内核给一组进程看的一份单独的“视图”：自己的挂载表、自己的网络接口、自己的 pid 编号。容器靠的就是它。bubblewrap 是一个把命名空间包成命令行的小工具。Anthropic 的 sandbox-runtime 用它做了两件事。第一，把整个磁盘以只读方式挂进去，再把允许写的目录单独挂成可写。第二，用 `--unshare-net` 拿掉所有网络接口，唯一的出口是一个通到宿主机代理的 UNIX socket。所以它的“网络规则”实际上是：里面没有网络，外面有一个代理替你决定哪些域名能去。

bubblewrap 自己的 README 说得很直白：它 “is not a complete, ready-made sandbox with a specific security policy”，保护程度完全取决于传给它的参数。它和宿主机共用一个内核，内核有漏洞它就挡不住。

**macOS。** 对应的东西叫 Seatbelt，命令是 `sandbox-exec`，规则是一段类似 Lisp 的文本。手册页标着 DEPRECATED，实际还能用，Claude Code、Codex、MXC 在 macOS 上用的都是它。另一条路是 Endpoint Security，它能在操作发生前让一个用户态程序裁决，但要向 Apple 申请专门的授权才能用。

**Windows。** 对应的是 AppContainer，微软的 MXC 默认用它。eBPF for Windows 这个项目存在，自己标着 work-in-progress。它有网络钩子和一个能拒绝进程创建的钩子，没有找到文件钩子或相当于 LSM 的东西。

**虚拟机一类。** gVisor 在工作负载和宿主内核之间插了一个跑在用户态的“应用内核”，GKE Agent Sandbox 用它。Firecracker 是微型虚拟机，隔离靠硬件虚拟化，官方数字是启动不到 125 毫秒、自身内存占用不到 5 MiB，AWS AgentCore 用它。这两种的边界比前面几种都硬，因为 agent 碰不到宿主内核本身。代价是宿主机只看得到进出虚拟机的磁盘和网络。OpenAI 解释过 Codex 为什么不用虚拟机：它要在用户现有的环境里干活，而 Docker 里跑不了 iOS 工具链。

### 9.7 谁用了什么

| 系统 | Linux 上 | macOS 和 Windows | 用 eBPF 吗 | 状态 |
|---|---|---|---|---|
| Claude Code 沙箱（sandbox-runtime） | bubblewrap + seccomp + 宿主机代理 | Seatbelt | 否 | 开源，7.6k star |
| Codex 沙箱 | bubblewrap + seccomp + 命名空间 | Seatbelt；Windows 在换成 MXC | 否 | 已发布 |
| OpenShell（NVIDIA，已进 CNCF） | Landlock + seccomp 用户通知 + 代理 | 里面跑的仍是 Linux | 主体没有，见 9.9 | 0.1.x，22.7k star |
| MXC（微软） | bubblewrap + seccomp | Seatbelt；AppContainer | 否 | 2026-10-07 正式发布，3.3k star |
| nono | Landlock + seccomp 用户通知 | Seatbelt | 否 | 1.0 之前，5.5k star |
| sandlock | Landlock + seccomp 用户通知 | 不支持 | 否 | 论文加开源，667 star |
| GKE Agent Sandbox | gVisor | 不适用 | 否 | 已发布，日期未核实 |
| AWS AgentCore | Firecracker | 不适用 | 否 | 状态未核实 |

这张表里没有一行的主体是 eBPF。

### 9.8 为什么主流选了这一派

下面六条是我的判断，依据是这些项目自己的文档和本材料的实验。

1. **不要 root。** 装 eBPF 程序要 root 或 CAP_BPF。一个开发者用包管理器装的命令行工具，没法提这个要求。实验 3 的 Landlock 程序是用普通用户、零权能跑的。
2. **笔记本上没有 eBPF。** agent 大多跑在开发者的 macOS 和 Windows 机器上。“启动时默认拒绝”在三个系统上都有对应的机制，MXC 做的事就是把三者包成一个接口。
3. **默认拒绝更容易想清楚。** 沙箱在启动前把允许的东西列全，剩下的全拒绝。eBPF 看守通常是在一个什么都能干的系统上往下减。
4. **需要停下来问的时候，有现成的机制。** seccomp 用户通知直接给了暂停。eBPF 这边只有 Argus 那种绕出来的办法（[第 5 章](#enforce)）。
5. **不怕被卸载。** 限制是进程自己的属性，没有看守进程可杀。
6. **BPF-LSM 在最常见的发行版上默认没开。** Ubuntu 22.04 和 24.04 都是这样（[第 5 章](#enforce)）。

### 9.9 这一派做不到什么

**只能关自己启动的进程。** 规则是启动时套上去的。一个已经在跑的 agent、机器上别的进程，它管不到，也看不到。

**几乎不留记录。** Landlock 拒绝了就返回一个错误码，别的什么也不说。Anthropic 说 Linux 上 “Bubblewrap has no built-in violation reporting”。sandbox-runtime 为此补了一个违规监视器，但它自己的注释写明这些事件只能当诊断线索，不能拿来做决定：

{{code:sandbox-runtime:src/sandbox/linux-violation-monitor.ts:68-75|hl=72-75}}

MXC 细致的拒绝记录只有 Windows 上有。OpenShell 文档里的事件表没有文件系统这一类，它的 issue 列表里挂着几条没关的需求：给每个进程的启动和退出发事件（#4268）、给文件系统拒绝发事件（#4270）、把 BPF-LSM 监控事件导出来（#6693、#6702）。也就是说，沙箱这一派要补“看”的能力时，自己也在往 eBPF 走。

**文件和进程规则启动后改不了。** 任务中途变了，要么重启沙箱，要么一开始就多给。OpenShell 只有网络规则能在线改，因为那部分在代理里。

**粒度有限。** Landlock 的网络规则只到端口，按域名放行要靠用户态的代理。

**允许范围内的事照样能出事。** OpenAI 自己列过 Codex 沙箱的漏洞：能往 `node_modules` 里注入代码、别处的敏感文件仍然可读、可以通过 DNS 往外带数据、MCP 服务器的启动命令默认不进沙箱。拿着合法凭证去调云 API 删库，在沙箱眼里是一次正常的 HTTPS 请求。

**和 eBPF 一样不懂意图。** 它知道进程想连 443 端口，不知道这是在装依赖还是在外传密钥。这是下一章的主题。

:::key
- seccomp-bpf 的 bpf 是老式 cBPF，只看得到系统调用号和整数参数，和 eBPF 无关。
- 这一派的共同做法是进程启动前自己给自己上锁：NO_NEW_PRIVS，Landlock，seccomp，最后 exec。不要 root，不可撤销，子进程继承。
- seccomp 用户通知是 Linux 上现成的“停下来问”。要用对，监督进程必须替对方把事办了，不能读完指针就回答“继续”。
- 主流 agent 沙箱选这一派，主要因为不要 root、三个操作系统都有对应物、不怕被卸载。
- 短板是只管自己启动的进程、几乎不留记录、规则启动后改不了。在补记录这件事上，OpenShell 自己也在引入 BPF-LSM。
:::

:::todo
- “cBPF 最早用来过滤网络包”是通行的说法，这次没有专门找来源核对。
- 没有找到“macOS 上没有 eBPF”的一手说法，这里按通行的理解写。
- Codex 沙箱是否用了 Landlock，两处材料没有对上：OpenAI 2026-11-18 的文章只提 bubblewrap、seccomp 和命名空间；ParseGap 论文（arXiv 2611.29546）提到 Codex CLI 0.171.0 的 “bwrap+Landlock”。
- 别人预先放在允许目录里的硬链接，Landlock 拦不拦得住，实验没有测。
- sandlock 和 sandbox-runtime 的代码只读没跑，行为和性能都没有实测。OpenShell 里 BPF-LSM 监控的代码没有读，只看了 issue 标题和部分正文。
- GKE Agent Sandbox 的正式发布日期有两种说法；AWS AgentCore 的状态没有核实。
:::

:::src
- Landlock：[内核文档](https://docs.kernel.org/userspace-api/landlock.html)、[landlock(7)](https://man7.org/linux/man-pages/man7/landlock.7.html)。ABI 1 到 10 对照手册和文档核过；ABI 11、12 对应的内核版本来自源码标签。
- seccomp：[seccomp_filter 内核文档](https://docs.kernel.org/userspace-api/seccomp_filter.html)、[seccomp_unotify(2)](https://man7.org/linux/man-pages/man2/seccomp_unotify.2.html)。引文对照原文核过。
- bubblewrap：[README](https://github.com/containers/bubblewrap)，引文核过。
- sandlock：[仓库](https://github.com/multikernel/sandlock)，commit `ffe7ff2c56`，摘录行号对照仓库文件核过；论文 [arXiv 2605.26298](https://arxiv.org/abs/2605.26298)。
- sandbox-runtime：[仓库](https://github.com/anthropic-experimental/sandbox-runtime)，commit `49abe53d05`；Anthropic [Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)（2025-10-20）。
- Codex 沙箱：OpenAI [Inside the Codex sandbox](https://openai.com/index/inside-the-codex-sandbox/)（2026-11-18），子代理读的，引文发表前要再核。
- OpenShell：[仓库和架构文档](https://github.com/ai-openshell/openshell)，issue #4268、#4270、#6693、#6702。
- MXC：[仓库](https://github.com/microsoft/mxc)，[正式发布公告](https://blogs.windows.com/windowsdeveloper/2026/10/07/microsoft-execution-containers-policy-driven-containment-for-ai-agents/)（经摘要工具读取）。
- macOS：Apple [Endpoint Security 文档](https://developer.apple.com/documentation/endpointsecurity)；本机 `man sandbox-exec`。Windows：[ebpf-for-windows](https://github.com/microsoft/ebpf-for-windows)、[ntosebpfext](https://github.com/microsoft/ntosebpfext)。
- gVisor：[架构文档](https://gvisor.dev/docs/architecture_guide/platforms/)；Firecracker：[官网](https://firecracker-microvm.github.io/)。
- nono：[仓库](https://github.com/nolabs-ai/nono)，读过文档和审计部分的代码，详见[第 11b 章](#forensics)。
:::
