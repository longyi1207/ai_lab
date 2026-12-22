---
id: enforce
n: 5
kicker: 核心技术
title: 用 eBPF 拦：BPF-LSM 和几种“拦”
dek: “能阻断”这三个字在不同产品里指的是三种不同的东西。这一章把它们分清，再列出 eBPF 拦截已知的七个洞，最后给你一张看任何同类工具时都能用的提问清单。
toc: 用 eBPF 拦
---

:::ask
这一章回答：

1. 用 eBPF 在内核里拦住一个操作，需要机器满足什么条件？
2. 各家说的“阻断”“拦截”“enforce”，实际发生在哪一刻，操作到底有没有被挡住？
3. agent 场景最想要的“先停住，问一下再决定”，eBPF 能不能做？
4. 一个按第 4 章写出来的拦截程序，会从哪些地方漏？
:::

上一章结尾，实验 2 的程序让假 agent 读密钥失败了，报错是 `Operation not permitted`，文件一个字节都没读到。这是最干净的一种拦法：挂在 LSM 钩子上，在操作发生之前返回一个错误。用 eBPF 写 LSM 钩子上的程序，这个组合通常叫 **BPF-LSM**。本章从它讲起。

### 5.1 BPF-LSM 要开两个开关

BPF-LSM 从内核 5.7 起就有了，但它在一台具体的机器上能不能用，取决于两个开关，缺一个都不行。

| 开关 | 在哪里设 | 怎么查 |
|---|---|---|
| 内核编译时带上了这个功能：`CONFIG_BPF_LSM=y` | 发行版编译内核时决定，用户改不了 | 查内核配置文件 |
| `bpf` 在“已启用的安全模块”列表里 | 列表的默认值在编译时定（`CONFIG_LSM`），可以用内核启动参数 `lsm=...` 覆盖 | `cat /sys/kernel/security/lsm` |

第二个开关是坑所在。很多发行版编译时带了这个功能，默认列表里却没写 `bpf`。这时要改内核启动参数并重启机器才能用。

你的实验环境两个开关都是开的：

{{code:lab:00_kernel_probe.txt:9-11}}

默认列表里写了六个名字，[3.9 节](#s3-9) 看到实际启用的却是 `capability,bpf,landlock`。原因是列表里写了、但这个内核没有编译进来的模块会被跳过。

各发行版的现状（2026-12-22 核对）：

| 发行版 | 默认能直接用吗 | 依据 |
|---|---|---|
| Ubuntu 22.04 | 不能。编译了，但默认列表里没有 `bpf` | 官方内核配置 |
| Ubuntu 24.04 | 大概率不能。要求加上 `bpf` 的 bug 仍然挂着没关 | Launchpad bug 2054810 |
| RHEL 9、RHEL 10 | 能 | CentOS Stream 9 和 10 的内核配置（用它代表 RHEL） |
| Google Container-Optimized OS（GKE 节点常用） | 能 | cos-6.12 的内核配置 |
| Bottlerocket（AWS 的容器系统） | 能，`bpf` 在默认列表里 | 6.12 内核配置片段 |
| Fedora、Arch、Debian | 据说能 | 只有二手说法（上面那个 Ubuntu bug 里有人这么写），没直接核对配置 |
| Amazon Linux 2023 | 没核实 | 找不到可读的配置 |

这张表对产品的含义：**在最常见的开发机和 CI 系统 Ubuntu 上，BPF-LSM 默认用不了**，要让用户改启动参数、重启。在托管的 Kubernetes 上，要看云厂商给节点用的是哪个系统。这是 eBPF 拦截类产品在安装环节的第一道门槛。

### 5.2 返回值：只能加拒绝

BPF-LSM 程序的返回值只有两种意思。

- 返回 `0`：我没意见。
- 返回一个负的错误码，例如 `-EPERM`：拒绝。发起操作的进程会收到这个错误。

没有“我批准”这个选项。[3.9 节](#s3-9) 讲过，几个安全模块之间是一票否决：内核挨个问，第一个说“不行”的模块就结束了这次询问。所以如果 SELinux 已经拒绝了，BPF 程序再返回 0 也翻不了案。**BPF-LSM 只能让系统变得更严，不能让它变松。**

这是一个好性质：装一个 BPF-LSM 工具，最坏的结果是多拦了东西，不会在原有的防线上开洞。

顺带一个排查时有用的小知识：错误码是拦截的程序自己选的。实验 2 的程序返回 `-EPERM`，所以报错是 “Operation not permitted”；实验 3 的 Landlock 返回的是另一个错误码，报错是 “Permission denied”。看报错文字有时能猜出是哪一层拦的。

:::like 像 validating admission webhook，不像 mutating
BPF-LSM 程序的权力和 Kubernetes 的 validating webhook 一样：只能拒绝，不能批准 RBAC 已经拒掉的请求，也不能修改请求内容。

不像的地方：webhook 可以配置超时和 `failurePolicy`。BPF-LSM 程序没有“超时”这回事，它就在发起操作的进程的执行路径上同步跑完，几微秒之内必须给出答案，而且手里只有 map 里已经存好的数据。它不能出去问任何人。这一点直接引出 5.4 节的问题。
:::

:::warn 一个容易踩的例外
挂在 cgroup 上的那一类 LSM 程序，返回值的意思是反过来的：返回 0 表示拒绝。读代码时先看清程序是哪一类。
:::

### 5.3 三种“拦”，时间点不同

{{fig:three_ways_to_stop}}

产品宣传里的“阻断”，落到实现上是下面三种机制之一。它们的区别在于：**动手的那一刻，操作是还没开始、刚要开始、还是可能已经做完了。**

**① 在 LSM 钩子上返回错误。** 就是实验 2 的做法。钩子在操作之前，返回错误后操作不会发生。干净，前提是 5.1 节的两个开关都开着。

**② 改写内核函数的返回值。** 用 kprobe 挂在一个内核函数的入口，调用辅助函数 `bpf_override_return`，让这个函数不执行函数体，直接返回你指定的错误。它不依赖 BPF-LSM，但有自己的条件：

- 内核编译时要开 `CONFIG_BPF_KPROBE_OVERRIDE`。
- 只对内核里标记了“允许注入错误”的函数有效，主要是各个系统调用的入口函数。清单在 `/sys/kernel/debug/error_injection/list`。
- 5.7 起还可以用 `fmod_ret` 这种程序改写 `security_` 开头的函数（也就是 LSM 钩子的入口）的返回值。

挂在系统调用入口上用这一招时，要记得那是 [3.10 节](#s3-10) 的第 ① 站：参数里的路径还是程序自己内存里的字符串，有被换掉的风险。

**③ 发信号杀进程。** 程序调用 `bpf_send_signal` 给当前进程发 SIGKILL。问题在于信号管的是进程，管不了已经在内核里进行到一半的那次操作：进程一定会死，也不会再回到用户态往下执行，但正在进行的这一次操作不保证被取消。Tetragon 的官方文档对此写得很直白：

> In contrast with overriding the return value, sending a `SIGKILL` signal does not always stop the operation being performed by the process that triggered the operation. For example, a `SIGKILL` sent in a `write()` system call does not guarantee that the data will not be written to the file. [...] To ensure the operation is not completed, though, the `Signal` action should be combined with the `Override` action.

意思是：在 `write()` 里发 SIGKILL，不保证数据没被写进文件；想确保操作没完成，要把发信号和改写返回值两个动作合用。

把三种放在一起：

| 机制 | 动手的时间点 | 这次操作会不会已经发生 | 需要什么 | 谁在用 |
|---|---|---|---|---|
| ① LSM 钩子返回错误 | 操作之前 | 不会 | BPF-LSM 两个开关 | agent-lock、BpfJailer、Tetragon、ActPlane |
| ② 改写返回值 | 函数入口 | 不会，但在系统调用入口处有竞态 | 特定内核配置，只对部分函数有效 | Tetragon |
| ③ 发信号杀进程 | 任意挂载点 | **可能已经发生** | 5.3 以上内核 | Tetragon、ActPlane 的 kill 动作 |

:::warn 读产品文档时
看到“kill on violation”“终止违规进程”这类说法，默认它是第 ③ 种。它的实际含义是“这个进程不会再做下一件事”，而“这一件事”可能已经做了。对于“把密钥发出去”这类一次就完成的动作，区别很大。
:::

我的判断：第 ② 种之所以还有人用，主要原因是它不需要 `lsm=bpf` 这个开关，在默认没开 BPF-LSM 的 Ubuntu 上也能拦。

### 5.4 “先停住，问了再说”

agent 场景里最自然的需求是这样的：agent 要做一件有风险的事（比如连一个没见过的地址），系统先把这个动作停住，去问一个人或者一个检查员模型，得到答复后再放行或拒绝。问一次少则几十毫秒，多则几分钟。

**eBPF 原生做不到这件事。** 原因有两层。

- 历史上 eBPF 程序完全不允许睡眠，也就是不能停下来等。LWN 的原话是这个假设 “has been built deeply into the BPF machinery”。
- 5.10 起有了“可睡眠”的程序（挂载点写作 `lsm.s/`），但它能睡眠的场合是内核规定的那几种，例如读用户态内存时等待缺页。内核没有提供“把问题发给用户态，然后等它回答”的辅助函数。我们搜过，没有找到。这只说明没找到，不能证明不存在。

所以一个 BPF-LSM 程序在钩子上只能凭 map 里现有的数据当场回答行或不行。

已知的变通办法有四条。

#### 办法一：停进程，重跑系统调用（Argus 论文）

{{fig:argus_hold}}

Argus 是 2026 年 11 月的一篇论文（Virginia Tech 等）。它的做法是让 LSM 钩子上的程序做两件事：给发起操作的进程发 SIGSTOP（作用是暂停，进程还活着），同时返回一个特殊的错误码 `-ERESTARTNOINTR`。论文原文：

> The LSM program sends SIGSTOP to the calling thread group with bpf_send_signal, stopping every thread of the process, and returns -ERESTARTNOINTR. The system call aborts before the kernel acts on it, and the process stops before returning to user space.

这个错误码对内核的含义是“这次系统调用作废，等进程恢复运行时原样重来一遍”。于是进程停在那里。用户态的守护进程去做判断，决定放行就往 map 里写一条授权，再发 SIGCONT 让进程继续。内核自动重跑同一个系统调用，这一次钩子在 map 里查到授权，放行。

要知道的限制：

- 守护进程超时没给结论，进程被杀；守护进程自己退出了，被暂停的进程会一直停着。
- 这是论文原型。评测只用了一个 agent（mini-swe-agent），我们没有找到公开的代码。

#### 办法二：借文件系统来等（非官方技巧）

一篇 2025 年的个人博客演示了一个办法：让可睡眠的 LSM 程序去读一个 FUSE 文件的扩展属性。FUSE 是用户态实现的文件系统，读它的属性会一直等到用户态那个文件系统进程回答为止。等于借这条路把问题送到了用户态。这是一个取巧的用法，内核文档里没有它。

#### 办法三：换一种内核机制

Linux 里有两种机制本来就是为“让用户态裁决”设计的，都不是 eBPF。

- **seccomp 用户通知**：把选定的系统调用转给一个用户态监督进程，被拦的进程原地等待。不需要 root。它有自己的坑，[第 9 章](#no-ebpf) 细讲。
- **fanotify 的权限事件**：文件被打开或访问之前，先问一个用户态监听者。只管文件，需要 `CAP_SYS_ADMIN`，监听者一旦退出，等待中的请求全部放行。

#### 办法四：把“问”挪到上一层

最常见的工程做法是不在内核里问。agent 框架在执行工具调用之前先问（框架钩子，[第 10 章](#intent)），得到的结论变成一组规则写进 map，内核只负责照着执行。内核一侧永远是当场回答，慢的那一步发生在动作开始之前。

这条路的弱点是两层之间的对应关系：上层批准的是“运行这条命令”，内核看到的是这条命令引起的几十个系统调用。怎么把两头对上，是 [第 11 章](#join) 的主题。

### 5.5 已知的七个洞

这一节是本章最重要的部分。每个洞按“现象、原因、认真的工具怎么处理”来讲。

#### 洞一：按路径或名字认文件，会被换个名字绕过

**现象。** 实验 2 的规则是“不许打开名叫 `secret.txt` 的文件”。给同一个文件建一个硬链接 `workspace/harmless.txt`，假 agent 通过新名字把密钥读了出来，程序挂着也没用：

{{code:lab:lab2_output.txt:19-21}}

实验里这个硬链接是从 agent 外面建的。按代码推断，agent 自己建也不会被拦，因为这条规则只管“打开”，不管“建链接”和“改名”；这一点没有单独实测。

**原因。** [3.6 节](#s3-6) 讲过，路径和文件是多对一的。除了硬链接，还有绑定挂载（同一个目录出现在两个位置）、改名、超长路径。agent-lock 用 `bpf_d_path` 取完整路径再做前缀比较，它的 README 自己承认了硬链接这个洞；读代码还能看到，取路径失败时它的处理是放行，所以一条超过 256 字节的路径按代码推断会被放过（没有实测）。

**认真的工具怎么处理。**

- BpfJailer 自己在内核里沿目录项往上走来匹配路径，专门处理挂载和改名。光这一块就有大约 1,800 行，而 agent-lock 整个内核程序才 329 行。“在内核里正确地匹配一个路径”本身就是一个子系统。
- 认 inode 或者给文件打标签，不认名字。
- Landlock 走的是另一条路：规则在创建时就绑定到目录的 inode 上，并且默认禁止把文件链接或移动到另一个目录。实验 3 里同样的硬链接尝试直接被拒绝了。

#### 洞二：先检查后使用的竞态（TOCTOU）

**现象。** 监控程序在系统调用入口读到路径是 `/tmp/ok.txt`，判断无害；内核随后读到的却是 `/etc/shadow`。

**原因。** 系统调用入口处的路径只是一个地址，指向程序自己的内存（[3.10 节](#s3-10) 第 ① 站）。程序的另一个线程可以在监控读完之后、内核读之前，把那块内存里的内容换掉。这件事有公开的实战演示：DEF CON 29 上的 “Phantom Attack”（Rex Guo、Junyuan Zeng）用这类手法绕过了 Falco 和 Tracee 的系统调用监控。Tetragon 自带的示例策略文件开头也印着警告，说系统调用追踪受 TOCTOU 影响。

**怎么处理。** 把决定放在 LSM 钩子上做。那里拿到的是内核自己复制并解析过的对象，程序改不了。Argus 论文对需要拦截的操作就是这么做的。

:::like 这就是并发里的 check-then-act
先 `if (exists(key))` 再 `delete(key)`，两步之间别人插了一脚。解法也一样：让检查和使用落在同一份不可变的数据上。

不像的地方：普通并发 bug 里对方是无意的。这里对方是故意的，而且可以反复尝试直到撞上时间窗。
:::

#### 洞三：io_uring 这条旁路

**现象。** 程序不调用 `openat`、`read`、`connect`，照样完成了打开文件、读内容、联网。

**原因。** io_uring 是 Linux 较新的一套异步读写接口。程序先建一条通道，之后把“请打开这个文件”“请读这段数据”写进共享内存里的队列，内核从队列里取出来执行。这些操作不经过各自原来的系统调用入口。后果是：

- seccomp 看不到通过 io_uring 发起的操作（LWN：“seccomp() has no visibility into ... operations requested via io_uring”）。
- 只挂系统调用 tracepoint 的监控工具对它是瞎的。安全厂商 ARMO 做过一个演示用的 rootkit 来说明这一点（厂商博客）。

**怎么处理。**

- 挂在 LSM 钩子上的程序不受影响。io_uring 发起的打开最终走的还是内核里同一段打开文件的代码，会经过 `file_open` 钩子。这一条是我们读内核代码路径得出的推断，没有实测。
- 干脆禁掉：用 seccomp 禁止 `io_uring_setup` 这个建通道的调用。Sandlock 就是这么做的。
- 内核 7.0 起可以对 io_uring 的操作类型单独设过滤器。

这个洞和洞二是同一个教训：**守在系统调用入口，守的是一扇门；守在 LSM 钩子上，守的是房间本身。**

#### 洞四：ring buffer 丢事件

**现象。** 机器繁忙时，一部分事件没有到达用户态。

**原因。** [4.6 节](#s4-6) 讲过，ring buffer 满了就丢。Falco 的官方文档里专门有一页排障指南，标题就叫 “Falco Is Dropping Syscalls Events”。

**怎么处理。** 分两种情况。只是记录用的事件，丢了就在程序里计数，至少知道丢了多少。和拦截有关的事件不能丢：Argus 的规则是 “An LSM program that cannot record a gated operation denies it”，记不下来就拒绝。

我的判断：对一个有意躲避的 agent 来说，先制造大量无害的文件操作把队列塞满，再做真正想做的事，是一个可以想到的手法。我们没有看到有人系统地测过它。

#### 洞五：出错时放行

**现象。** 拦截程序遇到自己处理不了的情况，选择了放行。

真实的例子：

- agent-lock：取路径的函数返回错误时，直接放行。
- BpfJailer：fork 时如果给子进程分配存储空间失败（内存不够），放行这次 fork，子进程身上就没有任何标记。源码注释写的就是 “Allow the fork rather than deny it”。
- fanotify：监听者退出，等待中的权限请求全部放行。
- 实验 2：加载器退出，程序被摘掉，一切恢复原样。

**原因。** 这是有意的取舍。一个挂在全机每次打开文件路径上的程序，如果出错时拒绝，一个 bug 就可能让整台机器连登录都做不到。所以很多工具默认选择出错时放行。

**怎么处理。** 没有通用答案。能做的是分清楚：哪些失败路径是攻击者可以故意触发的（超长路径、塞满队列、耗尽内存），对这些路径选择出错时拒绝；并且把每一次“因为出错而放行”都计数上报。

:::like 就是 webhook 的 failurePolicy
`Ignore` 保可用性，`Fail` 保安全性，Kubernetes 让你按 webhook 逐个选。

不像的地方：eBPF 这边没有一个统一的配置项。出错时放行还是拒绝，散落在每个程序的每一个 `return 0` 里，只有读代码才知道。
:::

#### 洞六：谁来保护保护者

**现象。** 被监控的 agent 把监控关掉了。

**原因。** 如果 agent 的进程有 root 身份（容器里很常见，实验里的假 agent 就是），它原则上可以：杀掉用户态的守护进程、卸掉 eBPF 程序、直接改 map 里的规则、或者自己装一个 eBPF 程序。

**认真的工具怎么处理。**

- BpfJailer 挂了 `bpf` 这个 LSM 钩子，禁止被管的进程调用 `bpf()` 系统调用；用路径规则把存放自己程序的那个目录藏起来；还支持只允许一个带签名的程序来替换它自己。它的 README 同时写了一个要小心的地方：用它的包装命令启动进程时，如果不去掉权能、不换成非 root 用户，被包装的命令可以把限制从自己身上摘掉。
- Argus 的评测里有一组专门的攻击，让被注入的指令去找到并杀掉 Argus 的守护进程。论文报告没有一次成功关掉，四个模型上的检出率是 15/15、11/15、15/15、9/15。
- 内核 6.18 起支持签名的 BPF 程序，可以用来限制“谁能装程序”。

最省事的一条：**不要让 agent 以 root 身份跑。** 做到这一点，上面大部分手段它都用不了。

:::warn 验证器不等于没有内核 bug
[第 4 章](#ebpf) 说验证器保证你的程序不会搞崩内核。它不保证内核里 eBPF 这个子系统自身没有 bug。BpfJailer 的 README 写着它的测试必须一个一个串行跑，原因是 “concurrent BPF LSM detach can panic affected kernels”，也就是并发卸载 BPF-LSM 程序在受影响的内核上会让内核崩溃。
:::

#### 洞七：哪些进程算“这个 agent”

**现象。** 规则只对 agent 生效，但某个替 agent 干活的进程不在范围内。

圈定范围的几种办法和各自的问题：

| 办法 | 谁在用 | 问题 |
|---|---|---|
| 按进程名 | agent-lock（先按名字认，再记 pid） | 名字不一样的 agent 根本不会被纳入。它的 README 自己写了：“That failure mode looks like success” |
| pid 表，fork 时把父进程那一行抄给子进程 | agent-lock、ActPlane | pid 会被回收重用；进程退出时要清理，清理逻辑容易出错 |
| task storage | BpfJailer | 没有上面两个问题，要 5.11 以上内核 |
| cgroup | 实验 1、实验 2，Tetragon 也用 | 子进程自动继承；但有权限的进程可以把自己挪到别的 cgroup |

这几种办法在 [第 7 章](#read-bpfjailer) 对着代码细讲。

还有一类问题任何一种办法都不能自动解决。agent 不必亲自动手，它可以请机器上一个本来就在运行的、不归你管的服务代劳：让 Docker 守护进程起一个新容器、让定时任务过一会儿执行一条命令、通过 SSH 连回本机。这些动作产生的进程不在 agent 的进程树里，也不在它的 cgroup 里。这是我的判断，依据是这些机制的工作方式；我们读过的几个项目都没有声称处理了它。

#### 七个洞之外

以上都是“内核这一层想拦、但拦漏了”的情况。还有一大类是内核这一层根本无从判断的：agent 用一个合法的密钥、通过一条加密连接、调了一个它本来就被允许访问的云 API，把生产数据库删了。在内核看来，这是一次普通的、指向 `api.某云.com` 的 `connect`。这是下层的固有盲区，要靠上层补，见 [第 10 章](#intent) 和 [第 11 章](#join)。

### 5.6 看到任何一个 eBPF 安全工具时，问这七个问题

| # | 问题 | 为什么问 |
|---|---|---|
| 1 | 它挂在哪一站？系统调用入口、LSM 钩子，还是返回处？ | 决定它会不会被洞二和洞三绕过 |
| 2 | 它说的“阻断”是哪一种？LSM 返回错误、改写返回值、杀进程，还是只告警？ | 决定操作是真没发生，还是已经发生了 |
| 3 | 它怎么认定哪些进程归它管？fork、exec、线程退出、pid 重用之后还认得吗？ | 洞七 |
| 4 | 它按什么认文件？名字、路径字符串、inode，还是标签？硬链接、绑定挂载、超长路径怎么办？ | 洞一 |
| 5 | 它出错时放行还是拒绝？队列满、内存不够、守护进程死掉时分别会怎样？ | 洞四、洞五 |
| 6 | 被它管的进程能不能把它关掉？ | 洞六 |
| 7 | 它要什么内核版本、什么配置、什么权限？在用户真正在用的机器上装得上吗？ | 5.1 节的门槛 |

拿实验 2 那个 47 行的程序来答一遍，作为示范：

| # | 实验 2 的答案 | 评价 |
|---|---|---|
| 1 | 挂在 `file_open` 这个 LSM 钩子上 | 好。不受路径被换掉的影响 |
| 2 | LSM 钩子返回 `-EPERM` | 好。事前拒绝 |
| 3 | 按 cgroup 编号 | 一般。fork 和 exec 自动继承；但假 agent 是 root，按推断可以把自己挪出这个 cgroup（没有实测） |
| 4 | 按路径最后一段的名字 | 差。硬链接实测绕过；改名按推断也能绕过 |
| 5 | 队列满时照样拒绝；读名字失败时按代码会放行；加载器退出后全部放行（实测） | 混合 |
| 6 | 能。假 agent 是 root，杀掉加载器进程，程序就被摘掉 | 差。没有任何自我保护 |
| 7 | 要 BPF-LSM 两个开关、BTF、root | Ubuntu 默认装不上 |

七个问题里只有前两个答得好。这正是这个实验的用处：它是能跑通的最小例子，同时每一个答得不好的地方，都对应着一个真实产品必须补上的工程量。接下来三章读真实项目的代码，看它们各自补了哪几处。

:::key
- BPF-LSM 要两个开关都开：编译时带上，并且 `bpf` 在已启用的安全模块列表里。Ubuntu 默认没开第二个。
- “阻断”有三种：LSM 钩子返回错误（操作没发生）、改写函数返回值（操作没发生，但位置靠前有竞态）、发信号杀进程（操作可能已经发生）。看产品时先分清是哪一种。
- eBPF 程序不能停下来等用户态回答。“先停住再问”要靠变通：Argus 的停进程加重跑系统调用、seccomp 用户通知、fanotify，或者把问的那一步挪到上层。
- 七个已知的洞：按名字认文件、先检查后使用的竞态、io_uring 旁路、丢事件、出错时放行、保护者自身被关、范围圈不全。其中两个（竞态和 io_uring）靠“挂在 LSM 钩子上”就能避开，其余五个每个都是一块独立的工程。
- 内核这一层不知道一次合法的 API 调用是好是坏。这个盲区要靠上层补。
:::

:::todo
- `bpf` 不在已启用列表里时，BPF-LSM 程序是装不进去，还是装进去了但永远不被调用，我们没有实测。
- Fedora、Arch、Debian 默认启用 BPF-LSM 的说法只有二手来源；Ubuntu 24.04 的内核配置文件没能直接打开；Amazon Linux 2023 没查到。
- “内核没有让 eBPF 程序等待用户态回答的机制”是搜索后没有找到，不是穷尽性的结论。Landlock 社区有过一个让用户态参与裁决的提案，我们上一轮查到它没有合入，这一轮没有重新确认。
- io_uring 发起的打开会经过 `file_open` 钩子，是读代码路径的推断，没有实测。
- agent-lock 对超长路径放行、实验 2 里 agent 自己建硬链接或把自己挪出 cgroup，都是按代码推断，没有实测。
- 用无害操作塞满 ring buffer 来掩护真实动作、借别的守护进程之手逃出范围，是我的判断，没有看到公开的系统性测试。
:::

:::src
- BPF-LSM 的启用条件和 `lsm=` 启动参数：[内核文档 LSM 使用说明](https://docs.kernel.org/admin-guide/LSM/index.html)，内核源码 `kernel/bpf/Kconfig`。（读过原文）
- 各发行版的默认配置：[Ubuntu 22.04 内核配置 annotations](https://git.launchpad.net/~ubuntu-kernel/ubuntu/+source/linux/+git/jammy/plain/debian.master/config/annotations?h=master-next)；[Launchpad bug 2054810](https://bugs.launchpad.net/bugs/2054810)；[CentOS Stream 9 的 CONFIG_LSM](https://gitlab.com/redhat/centos-stream/src/kernel/centos-stream-9/-/raw/main/redhat/configs/common/generic/CONFIG_LSM)；[COS 6.12 内核配置](https://cos.googlesource.com/third_party/kernel/+/refs/heads/cos-6.12/arch/x86/configs/lakitu_defconfig)；[Bottlerocket kernel kit](https://github.com/bottlerocket-os/bottlerocket-kernel-kit)。（读过原文；Fedora、Arch、Debian 为二手）
- 返回值语义和一票否决：内核源码 `security/security.c`；[docs.ebpf.io 的 LSM 程序类型页](https://docs.ebpf.io/linux/program-type/BPF_PROG_TYPE_LSM/)，cgroup 一类返回值相反的说明也在这一页。（读过原文）
- `bpf_send_signal`（5.3）、`bpf_override_return` 的两个条件：docs.ebpf.io 的 [bpf_send_signal](https://docs.ebpf.io/linux/helper-function/bpf_send_signal/)、[bpf_override_return](https://docs.ebpf.io/linux/helper-function/bpf_override_return/)；[bpf-helpers(7)](https://man7.org/linux/man-pages/man7/bpf-helpers.7.html)。（读过原文）
- SIGKILL 不保证操作没完成、Override 的内核要求、`fmod_ret` 改写 `security_` 钩子：Tetragon 仓库的 `docs/content/en/docs/concepts/enforcement/_index.md` 和 `concepts/tracing-policy/selectors.md`，线上版本在 [tetragon.io 的 Enforcement 页](https://tetragon.io/docs/concepts/enforcement/)。（读过原文）
- eBPF 程序不能睡眠的历史和可睡眠程序：[LWN 825415](https://lwn.net/Articles/825415/)；[内核文档 kfuncs](https://docs.kernel.org/bpf/kfuncs.html)。（读过原文）
- Argus：[arXiv 2611.36530](https://arxiv.org/abs/2611.36530)，*Kernel-Layer Runtime Defense for LLM Agents Against Indirect Prompt Injection*。暂停机制、丢事件的处理、针对守护进程的攻击结果都出自正文。（读过原文；论文原型）
- 借 FUSE 扩展属性阻塞的技巧：[mbund.dev 的博客文章](https://mbund.dev/posts/userspace-blocking-ebpf/)。（读过原文；个人博客）
- seccomp 用户通知和 fanotify 权限事件：[seccomp_unotify(2)](https://man7.org/linux/man-pages/man2/seccomp_unotify.2.html)、[fanotify(7)](https://man7.org/linux/man-pages/man7/fanotify.7.html)。（读过原文）
- Phantom Attack：[DEF CON 29 议题页](https://infocondb.org/con/def-con/def-con-29/phantom-attack-evading-system-call-monitoring)；Tetragon 对 TOCTOU 的说明：[hooks 文档](https://tetragon.io/docs/concepts/tracing-policy/hooks/) 和仓库里 `examples/tracingpolicy/symlink-override.yaml` 开头的注释。（读过原文）
- io_uring 和 seccomp：[LWN 1054225](https://lwn.net/Articles/1054225/)；内核源码 `io_uring/openclose.c`、`fs/open.c`；7.0 的过滤器见 [kernelnewbies Linux 7.0](https://kernelnewbies.org/Linux_7.0)；[ARMO 的博客](https://www.armosec.io/blog/io_uring-rootkit-bypasses-linux-security/)。（读过原文；ARMO 为厂商博客）
- Falco 丢事件：[Falco 排障文档](https://falco.org/docs/troubleshooting/dropping/)。（读过原文）
- 签名的 BPF 程序：[LWN 1042625](https://lwn.net/Articles/1042625/)。（读过原文）
- agent-lock 和 BpfJailer 的行为：读的是仓库代码，[agent-lock](https://github.com/yeet-src/agent-lock) 的 `src/bpf/jail.bpf.c` 和 README，[BpfJailer](https://github.com/facebookincubator/bpfjailer) 的 `bpfj/enforce/bpf/` 目录、README、`POLICY.md`、`PATH_MATCHING.md`。逐段的代码阅读在第 6、7 章。（读过原文；没有编译运行）
- 实验 2、实验 3 的输出：本目录 `lab/lab2_output.txt`、`lab/RESULTS.md`。
:::
