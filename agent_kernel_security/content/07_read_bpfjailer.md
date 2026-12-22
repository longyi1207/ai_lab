---
id: read-bpfjailer
n: 7
kicker: 读代码
title: 读代码二：BpfJailer 和 Tetragon
dek: 一个是 Meta 内部系统的开源重写，一个是 Cilium 项目下的通用工具。这一章看它们比 329 行的例子多做了什么，以及它们自己承认拦不住什么。
toc: 读代码二：BpfJailer 和 Tetragon
---

:::ask
同样是“用 LSM 钩子拦”，一个按生产环境的要求写的系统，比上一章那个 329 行的例子多做了哪些事？策略能不能不写 C，只写配置文件？
:::

### 7.1 BpfJailer：把上一章的洞逐个补一遍

BpfJailer 是 Meta 开源的强制访问控制系统（MIT）。README 第一段就说明：它是内部闭源版本的完全重写，“completely experimental”，出了问题不算安全漏洞。所以把它当成一份设计参考来读，不要当成可以直接上生产的东西。

规模差了两个数量级。agent-lock 挂 1 个 LSM 钩子；BpfJailer 挂了 63 个不同的钩子，内核一侧大约 15,200 行，用户态 C++ 大约 18,300 行（行数是我数的，约数）。

:::term 角色（role）和 pod
角色是策略文件里一组有名字的规则。pod 是一个正在运行的“关押实例”，绑定一个角色。这里的 pod 和 Kubernetes 的 Pod 没有关系，只是重名。
:::

上一章结尾归纳了四个问题。BpfJailer 对每一个都给了更重的答案：

| 上一章的问题 | BpfJailer 的做法 | 小节 |
|---|---|---|
| 身份靠进程名和一张 pid 表 | 数据直接挂在内核的任务对象上；可执行文件自带角色标记 | 7.2、7.3 |
| 策略只有一个目录 | 用 TOML 写角色，编译成内核里的数据结构 | 7.4 |
| 被关的进程能不能把看守拆掉 | 连 `bpf()` 系统调用本身也拦 | 7.5 |
| 按路径字符串判断，出错时放行 | 自己沿着目录项往上走，路径太深时拒绝 | 7.6 |

### 7.2 身份：把数据挂在任务对象上

{{fig:identity_two_ways}}

{{code:bpfjailer:bpfj/enforce/bpf/maps.h:16-25|hl=21}}

- 第 21 行：map 的类型是 task storage。它没有“按 pid 查”这一步。程序手里有任务对象的指针，直接取挂在它上面的那份数据。任务没了，数据跟着没。所以不存在 pid 被回收后误伤别人的问题，也不需要一个 exit 钩子去删。
- 第 16–19 行的注释：每个任务各带一份，线程也算。上一章“一个线程退出，整个进程掉出名单”那个洞，在这种设计里不会出现。

:::like
task storage 像把租户信息放进请求自己的上下文对象里，跟着请求走。pid 表像另外维护一张“请求 ID 到租户”的外部表，表和实际情况可能对不上。不像的地方：上下文对象是应用自己的东西；这里是往内核的数据结构上挂东西，要 5.11 以后的内核才支持。
:::

继承发生在 fork 的时候：

{{code:bpfjailer:bpfj/enforce/bpf/jailer.bpf.c:41-70|hl=45,61-65}}

- 第 45 行：`lsm.s/task_alloc`。这是内核创建新任务的过程中调用的 LSM 钩子，`.s` 表示这段程序可以睡眠（[第 5 章](#enforce)）。agent-lock 在这里用的是 tracepoint，只能看。LSM 钩子可以拒绝：返回错误，这次 fork 就失败。
- 第 41–44 行和第 51–54 行：先把前面的结论 `lsm_ret` 传下去。这段注释说得很清楚：忽略它，会把别的安全模块的拒绝变成允许。
- 第 59–65 行：取父亲的数据。父亲没被关，孩子也不管。
- 第 67–70 行：策略正在热替换时，直接拒绝这次 fork。宁可让业务失败一次，也不留下一个没登记的孩子。

第 71–100 行在处理引用计数，可以跳过。真正的“复制”在后面：

{{code:bpfjailer:bpfj/enforce/bpf/jailer.bpf.c:101-125|hl=102-104,118-120}}

- 第 102–103 行：用父亲的数据给孩子建一份。这就是继承。
- 第 105–116 行：建失败时把刚才加的引用计数退回去，可以跳过。
- 第 118–120 行：建失败之后，这次 fork 被放行。注释原话是 “Allow the fork rather than deny it, as the internal jailer does”。这是这个系统里少数几个出错时放行的地方：内核内存不足时，孩子会在没有任何限制的情况下跑起来。

### 7.3 exec 时按文件上的标记定角色

“哪个程序算 agent”，agent-lock 靠进程名。BpfJailer 让管理员在可执行文件上打一个标记，写明角色名，exec 的时候由内核去读。

:::term xattr（扩展属性）
文件系统里挂在文件上的键值对，和权限位、所有者一样属于文件的元数据。命令行用 `getfattr` 和 `setfattr` 读写。
:::

{{code:bpfjailer:bpfj/enforce/bpf/jailer.bpf.c:130-174|hl=157-160,170-174}}

- 第 130 行：`bprm_creds_from_file` 是 exec 过程中、新程序开始运行之前的一个 LSM 钩子。
- 第 136–153 行是前置检查，可以跳过。
- 第 155–160 行：读可执行文件的 xattr。没有这个属性，这个程序就不登记，返回 0。
- 第 162–168 行：热替换期间拒绝。
- 第 170–174 行：属性里写的角色在策略里找不到，拒绝这次 exec。这里选的是出错时拒绝。

除了 xattr，还有三条进门的路：用 `bpfjctl wrap` 包一层启动；非 root 进程通过 `bpfjsrv` 这个服务自己申请；或者配一个 `base-role`，让机器上所有进程都进同一个角色。源码开头的注释说，按 cgroup 和按可执行文件路径登记这两种方式还留在内部版本里。

### 7.4 策略：用 TOML 写，编进一块共享内存

{{code:bpfjailer:examples/unpriv-enroll/policy.toml:27-37}}

`[roles.sandbox]` 定义了一个叫 sandbox 的角色。读这类配置只要认两个后缀。`-pod` 表示只能碰自己 pod 里的对象，例如 `kill-pod = true` 是只能给同一个 pod 里的进程发信号。`-any` 表示这一类全放开，例如 `fs-any = true` 是文件不限制。

没写到的操作大多默认拒绝。这个例子里没有出现 `bpf`，所以这个角色不能调用 `bpf()`。同一个文件里的注释解释了为什么：这样关在里面的 shell 才没办法删掉自己在看守 map 里的记录然后走出去。

路径规则是另一种写法：一组 `path` 加 `allow`，最长匹配优先，`*` 匹配一级目录，不支持 `**`。

这些规则在内核里怎么存？agent-lock 把“一个目录”放在全局变量里。BpfJailer 的规则是一张图，放不进普通的 map：

{{code:bpfjailer:bpfj/lib/bpf/heap.h:22-26}}

:::term arena
一块内核里的 eBPF 程序和用户态都能直接读写的共享内存，Linux 6.9 起可用。普通 map 只能存定长的“行”，arena 里可以放用指针连起来的数据结构。
:::

用户态把 TOML 解析完，在 arena 里建好这张图。内核程序做判决时顺着指针走。代价是门槛很高：README 要求 Linux 6.16 和 clang 22，并且写明 clang 20 和 21 编出来的程序过不了验证器。

### 7.5 自我保护：连 bpf() 也拦

{{code:bpfjailer:bpfj/enforce/bpf/bpf_enforce.bpf.c:318-348|hl=336-338,340-342,347}}

- 第 318 行：`lsm/bpf` 是任何进程调用 `bpf()` 系统调用时的检查点。
- 第 336–338 行：装载策略的那个受信进程例外。
- 第 340–342 行：角色允许的话放行。
- 第 344–347 行：其余的记一条事件，返回 `-EPERM`。

为什么要拦：map 也是通过 `bpf()` 读写的。被关的进程如果能调 `bpf()`，就能改看守的数据。

:::like
这像准入 webhook 必须把自己的配置对象也保护起来，否则被管的人可以先把 webhook 删掉。不像的地方：这里的代价更大，被关的进程里从此跑不了任何 eBPF 观测工具。
:::

### 7.6 路径：不用字符串，沿着目录项往上走

:::term dentry（目录项）
内核里表示“某个目录下的某个名字”的对象。每个打开的文件连着一个 dentry，dentry 连着父目录的 dentry，一直连到根。
:::

BpfJailer 不调 `bpf_d_path`。它从文件的 dentry 出发，一级一级往上走到根，每一级的名字和编译好的通配规则比。判决的核心是这一段：

{{code:bpfjailer:bpfj/enforce/bpf/fs_enforce.bpf.c:118-149|hl=127-131,136,147}}

- 第 119–126 行：调用匹配器。把它当黑盒：给它一个 dentry，它返回匹配上了几条规则。
- 第 127–131 行：路径太深，超过匹配器的上限，拒绝。agent-lock 在同样的情况下放行。
- 第 136–148 行：没匹配上，或者权限不够，记一条带原因的事件，返回 `-EACCES`。

匹配器背后有三个设计点，都写在仓库的 `PATH_MATCHING.md` 和 `POLICY.md` 里：

- 所有匹配都按 1 号进程看到的挂载情况来算。普通用户可以自己建一个挂载命名空间，用 bind mount 给一个文件造出第二条路径。按字符串比的做法会被这条新路径骗过。
- 匹配结果有缓存。文件被改名、删除、建链接时，另外四段挂在 `vfs_rename` 等函数出口的程序会把缓存作废。
- 光匹配器一个头文件就有大约 1,800 行，是 agent-lock 整个程序的五倍多。

它仍然有放行的分支。README 写明：在 1 号进程的挂载视图里解析不到的文件，放行。同一个文件的第 87–90 行：匹配器拿不到工作内存时，返回 0。

### 7.7 BpfJailer 的门槛和已知问题

| 项目 | 内容 |
|---|---|
| 内核 | Linux 6.16 以上，开启 BPF-LSM |
| 编译器 | clang 22 以上 |
| 网络 | 没有 IP 层的规则。socket 钩子遇到不是 Unix socket 的连接直接返回 |
| 已经打开的文件 | 登记之前打开的、继承来的文件描述符不会被收回 |
| 出错时放行的地方 | fork 时内存不足；匹配器拿不到工作内存；文件在 1 号进程的挂载视图里解析不到 |
| 测试 | 必须串行跑。README 的原话：“concurrent BPF LSM detach can panic affected kernels” |
| 成熟度 | 自称完全实验性 |

### 7.8 Tetragon：策略是一份 YAML，内核程序是通用的

Tetragon 是 Cilium 项目下的工具（Apache-2.0）。它的思路和前两个相反。内核里的 eBPF 程序是通用的，预先编好。“挂在哪里、筛什么、怎么处置”全写在一份 YAML 里。这份 YAML 是 Kubernetes 的自定义资源，名字叫 TracingPolicy。

{{fig:tetragon_generic}}

{{code:tetragon:examples/tracingpolicy/lsm_bprm_check.yaml:2-27|hl=7-8,13-17,20-22,24-25}}

- 第 7–8 行：挂在 `bprm_check_security` 这个 LSM 钩子上，也就是 exec 时的检查点。
- 第 13–17 行：只管 zsh 和 bash 这两个程序发起的 exec。
- 第 18–22 行：只管要执行的文件路径以某个字符串结尾的情况。
- 第 24–25 行：动作是 Override，让这次检查返回 -1。效果是 bash 执行不了那个程序。
- 第 26–27 行：同时上报一条事件。

换一种动作，是直接杀进程：

{{code:tetragon:examples/tracingpolicy/sandbox/linux-namespaces/kill_unprivileged_user_namespace.yaml:24-40|hl=26,39-40}}

- 第 26 行：挂在内核函数 `create_user_ns` 上，用的是 kprobe。
- 第 32–37 行：筛出没有 `CAP_SYS_ADMIN` 权能的进程。
- 第 39–40 行：动作是 Sigkill。

同一个文件开头的注释提醒：不要在跑着浏览器的桌面机器上用，浏览器会被杀掉。

用户态是一个 Go 写的常驻程序。它读 YAML，把通用程序挂到 YAML 点名的地方，再把筛选条件序列化后写进 map。内核程序每次被触发时读这些 map。换策略不需要重新编译任何内核代码。

### 7.9 三种动作在代码里的位置

所有动作在通用程序的同一个 `switch` 里分发：

{{code:tetragon:bpf/process/generic_calls.h:1093-1126|hl=1097-1101,1120}}

- 第 1093–1096 行：Signal 和 Sigkill 走同一条路。
- 第 1097–1101 行：`enforce_mode` 为真才真的发信号，否则只记一笔。同一段程序因此既能拦也能只监控。
- 第 1104–1105 行：Override，先取出 YAML 里写的错误码。
- 第 1107–1118 行是用户态函数的变体，可以跳过。
- 第 1120 行：对内核函数，调 `do_override_action`。它只做一件事：把错误码写进一张叫 `override_tasks` 的 map，键是当前线程。

错误码写进去之后，由挂在同一个函数上的第二段程序取出来用：

{{code:tetragon:bpf/process/bpf_generic_kprobe.c:178-210|hl=184-188,203-209}}

- 第 178–191 行：kprobe 的做法。查这个线程有没有留下错误码，有就调 `override_return`，让被挂的函数不执行、直接返回这个值，然后把记录删掉。
- 第 196–210 行：`fmod_ret` 的做法。这类程序自己的返回值会顶替原函数的返回值。它用在 `security_` 开头的函数上。

对照[第 5 章](#enforce)的分类：`lsmhooks` 加 Override 是第 ① 种（检查点返回错误）；kprobe 加 Override 是第 ② 种（改写返回值）；Sigkill 是第 ③ 种（发信号）。

### 7.10 文档自己说的局限

Tetragon 的文档把两件事写得很直白。第一件，Sigkill 不等于拦住：

{{code:tetragon:docs/content/en/docs/concepts/enforcement/_index.md:29-35}}

意思是：发 `SIGKILL` 不一定能阻止进程正在做的那次操作。在 `write()` 里发的 `SIGKILL`，不保证数据没写进文件。要确保操作不完成，得把 Signal 和 Override 一起用。

第二件，Override 有内核条件。同一份文档的 selectors 一节写明：它用的是内核的错误注入机制，内核编译时要开 `CONFIG_BPF_KPROBE_OVERRIDE`，而且只有内核源码里明确标注允许注入错误的函数才能被改写。

还有一条写在示例策略自己的文件头上：

{{code:tetragon:examples/tracingpolicy/symlink-override.yaml:1-5}}

意思是：这只是示例，不提供安全保证；在系统调用入口做追踪，存在先检查后使用的竞态（TOCTOU）。程序读到的路径字符串还在用户态内存里，另一个线程可以在检查之后把它换掉（[第 3 章](#os)）。

### 7.11 三个系统放在一起

| | agent-lock | BpfJailer | Tetragon |
|---|---|---|---|
| 怎么认进程 | 进程名，加一张 pid 表 | task storage，加文件上的 xattr | 自己维护的进程表，加 cgroup 编号 |
| 策略写在哪 | 一个目录参数 | TOML 角色 | YAML，点名内核函数或钩子 |
| 靠什么拦 | LSM 返回值 | LSM 返回值 | LSM 返回值、改写返回值、发信号 |
| 路径怎么比 | `bpf_d_path` 加字符串前缀 | 沿 dentry 往上走，通配规则 | 沿 dentry 往上走，前缀树 |
| 网络 | 不管 | 只管 Unix socket | 可以挂任意内核函数 |
| 内核要求 | BPF-LSM 和 BTF | 6.16 以上 | 随功能变化，同一份源码编出多个内核版本的变体 |

### 7.12 如果自己设计，各抄哪一点

这一节是我的判断。

从 agent-lock 抄：

- 判决和上报放在同一个钩子里，上报的就是判决本身。
- 审计模式的开关，先看再拦。
- 没有 BPF-LSM 就拒绝启动，不假装有保护。
- 仓库里带一个扮演越狱者的自测脚本。

从 BpfJailer 抄：

- task storage 加 `task_alloc` 钩子做继承。
- 默认拒绝；路径太深时拒绝。
- 拦 `bpf()` 保护自己。
- 每个能拒绝的程序第一行先传 `lsm_ret`。

从 Tetragon 抄：

- 策略是数据，内核程序通用，换策略不用重新过一遍编译和验证。
- 同一段程序里内置“只监控”模式。
- 把 Sigkill 的局限写进文档。

三个系统都没有做的事有两件。第一，它们都不知道某次 `open()` 是哪一次工具调用引起的，规则里没有“意图”这个概念。第二，它们都只有放行和拒绝，没有“先停住，问了再说”。这两件事分别是[第 8 章](#read-agentsight)和[第 11 章](#join)的主题。

:::key
- 认进程的稳妥做法是把数据挂在任务对象上（task storage），在 `task_alloc` 钩子里继承。pid 表是省事的做法。
- 看守必须保护自己：被关的进程不能调用 `bpf()`。
- 在内核里比路径是一个大工程。难点在挂载、改名和缓存，字符串比较只是其中最小的一块。
- 策略可以做成数据，由一段通用的内核程序解释。Tetragon 用 YAML 加 map，BpfJailer 用 TOML 加 arena。
- “阻断”要看是哪一种。只有返回错误码的才是事前拒绝，Sigkill 不保证那次操作没完成，Tetragon 自己的文档就这么写。
:::

:::todo
- 三个系统都没有构建和运行，所有行为描述来自读源码和它们自己的文档。
- BpfJailer 的路径匹配器，我只读了 `PATH_MATCHING.md` 和判决入口，没有逐行读匹配器本身。
- 谁有权修改可执行文件上的角色 xattr、这个属性怎么防篡改，我没有在代码里追到底。README 提到可以配合 fs-verity 签名使用。
- Tetragon 在各个出错分支上是放行还是拒绝，没有逐项核对，所以 7.11 的表里没有这一行。
- 行数统计是用工具粗数的，包含注释。
:::

:::src
- [facebookincubator/bpfjailer](https://github.com/facebookincubator/bpfjailer)，commit `81f5b7867b`，MIT。读过原文：`bpfj/enforce/bpf/` 下的 `jailer.bpf.c`、`maps.h`、`bpf_enforce.bpf.c`、`fs_enforce.bpf.c` 的相关段落，`bpfj/lib/bpf/heap.h`，`examples/unpriv-enroll/policy.toml`，README，`POLICY.md` 的 Paths and patterns 一节，`PATH_MATCHING.md` 的前三节。
- [cilium/tetragon](https://github.com/cilium/tetragon)，commit `c59c4677af`，Apache-2.0。读过原文：`bpf/process/generic_calls.h`、`bpf/process/bpf_generic_kprobe.c` 的相关段落，`examples/tracingpolicy/` 下的三个示例，文档 `concepts/enforcement/_index.md` 和 `concepts/tracing-policy/selectors.md` 的 Override 一节。
- 钩子数量、代码行数来自对仓库的机械统计。
:::
