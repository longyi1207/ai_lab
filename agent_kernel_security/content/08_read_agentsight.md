---
id: read-agentsight
n: 8
kicker: 读代码
title: 读代码三：AgentSight 和 ActPlane
dek: 前两章的系统只认识进程和文件。这一章的两个项目往“懂 agent”的方向各走了一步：一个从内核读到了模型的对话，一个把规则写成了“先跑测试才能提交”。
toc: 读代码三：AgentSight 和 ActPlane
---

:::ask
内核这一层能不能知道模型说了什么？规则能不能带上前后顺序，比如“改过源码之后，没重新跑测试就不许提交”？做到这两件事之后，还差什么？
:::

### 8.1 AgentSight：只看不拦，但看到了对话

AgentSight 是 eunomia-bpf 开源的观察工具（MIT）。它不拦任何东西。它同时收两路数据：

- agent 和模型 API 之间的对话内容，在加密之前读到。
- agent 进程树做了什么：启动了哪些程序，打开了哪些文件。

内核一侧是四个 eBPF 程序，一共 1,857 行，其中读对话的 `sslsniff.bpf.c` 有 831 行。用户态是两个 C 写的加载器和大约 6.7 万行 Rust，负责解析 HTTP、整理成时间线、存进 SQLite。

这一章只读两件事：明文是怎么读到的，两路数据是怎么对上的。

### 8.2 在加密之前读明文

{{fig:tls_uprobe}}

agent 给模型发请求，走的是 HTTPS。在网卡上抓包只能看到密文。但加密是 agent 进程自己做的：它把明文交给 TLS 库的 `SSL_write(ssl, buf, num)`，库加密后再发出去。所以在 `SSL_write` 的入口，`buf` 指向的就是明文。uprobe（[第 4 章](#ebpf)）可以挂在用户态程序的任意函数上，正好用在这里。

读的方向麻烦一点。`SSL_read(ssl, buf, num)` 被调用时 `buf` 还是空的，函数返回之后里面才有数据。而返回的那一刻，原来的参数已经拿不到了。所以要两段程序配合：入口记住 `buf` 的地址，返回时再去读。

入口这一段：

{{code:agentsight:bpf/sslsniff.bpf.c:366-392|hl=376-378,381}}

- 第 369–371 行：取进程号和线程编号。
- 第 376–378 行：按用户和进程筛一遍，不归它管的直接返回。
- 第 381 行：把 `buf` 的地址存进一张叫 `bufs` 的 map，键是线程编号。入口和返回是两次独立的程序运行，没有共享的局部变量，只能靠 map 传话。
- 第 382–384 行：顺手记下开始时间、连接句柄和 TLS 库的种类，可以跳过。
- 第 388–392 行：真正的探针只有一行，调上面的函数。OpenSSL、GnuTLS、NSS、BoringSSL 各有一个这样的入口。

返回这一段分两截看。前一截是取回地址、看返回值：

{{code:agentsight:bpf/sslsniff.bpf.c:412-447|hl=425-427,437-438,447}}

- 第 425–427 行：用线程编号取回入口存下的地址。取不到，说明入口那次没被看到，直接返回。
- 第 437–438 行：`PT_REGS_RC(ctx)` 是被挂函数的返回值。对这两个函数来说，它是实际读写了多少字节。不大于 0 就是没数据。
- 第 446–447 行：在 ring buffer 里预留一条记录。

后一截是把字节拷出来：

{{code:agentsight:bpf/sslsniff.bpf.c:470-503|hl=470,474-475,491}}

- 第 470 行：最多拷 `MAX_BUF_SIZE` 字节，超过的截掉。
- 第 474–475 行：`bpf_probe_read_user` 从目标进程的内存里把明文拷进记录。整个工具最关键的就是这一行。
- 第 477–480 行：清掉这个线程的临时记录。
- 第 491 行：提交给用户态。
- 第 495–503 行：读和写各有一个返回探针，它们只是带着不同的参数调同一个函数。

:::like
这像在 RPC 客户端的序列化之前加一个拦截器，把请求体抄一份送去日志系统。不像的地方有两处。拦截器是从进程外面由内核插进去的，目标程序不用改，也不知情。另外，抄的来源是 agent 自己的内存，抄多少有上限，队列满了会丢，所以它是一份观察记录，不能当成防篡改的审计日志。
:::

### 8.3 真正的难点：找到那个函数

uprobe 要挂在“某个文件的某个偏移”上。内核不认识函数名，偏移得由用户态算出来。不同的 agent 把 TLS 库放在不同的地方，这部分占了大量工程量：

| 目标程序 | TLS 库在哪 | 怎么找到函数 | 容易坏在哪 |
|---|---|---|---|
| 用系统 libssl 的程序，如 curl | 动态库 `libssl.so` | 问动态链接器的缓存，按符号名挂 | 基本稳定 |
| Node.js 程序 | OpenSSL 静态链接在 `node` 里 | 直接挂到 `node` 这个可执行文件 | 要先找到 `node` 的路径 |
| Claude Code | Bun 运行时自带 BoringSSL，符号已被去掉 | 在二进制里搜函数开头的机器码字节 | 运行时一升级，字节和偏移都可能变 |
| Codex CLI | Rust 的 rustls，没有 `SSL_write` | 另一组探针，同样靠字节特征定位 | 同上 |
| Go 程序 | Go 自带的 TLS 实现 | 仓库里没找到支持 | |
| Cursor 这类 IDE 里的 agent | Electron 框架里，在另一个辅助进程中 | README 明说这条路走不通 | 多数装在 macOS 和 Windows 上 |

“搜机器码字节”长这样：

{{code:agentsight:bpf/sslsniff.c:279-296|hl=286-292,294-296}}

- 第 279–292 行：两组字节，分别是 BoringSSL 里 `SSL_read` 和 `SSL_write` 开头的那几条指令。前四个字节 `0x55, 0x48, 0x89, 0xe5` 是 x86-64 函数最常见的开场。
- 第 294–296 行：函数之间的相对距离，注释写明来自 Bun v1.3.x。

这等于把某一个版本的编译结果抄进了代码。供应商发一次新版，抓取就可能悄悄失效。

判断“这个二进制里有没有自带 TLS”更直接，在文件里搜几个特征字符串：

{{code:agentsight:agentsight-capture/src/binary_resolver.rs:197-204}}

还有一个容易踩的细节，写在它的文档里：Claude Code 的 TLS 流量全部走一个名叫 “HTTP Client” 的内部线程。按进程名 `claude` 过滤的话，什么都抓不到。

### 8.4 把“模型说的”和“进程做的”对起来

另一路数据来自 `process.bpf.c`。它挂了这些地方：

| 挂载点 | 记录什么 |
|---|---|
| `sched_process_exec`、`sched_process_exit`（tracepoint） | 一个程序启动、结束 |
| `sys_enter_openat`、`sys_enter_open`（系统调用入口的 tracepoint） | 有人尝试打开文件，以及路径参数 |
| `fexit/security_file_open` | 一次成功的打开 |
| bash 的 `readline` 返回处（uretprobe） | 在 bash 里敲的命令 |

哪些进程算“这个 agent 的”，内核里只按 cgroup 或 pid 命名空间粗筛。按进程树细筛是在用户态做的，办法是顺着父进程号往上找。

现在有两路事件了。它们靠什么对上？答案是进程号和时间戳，没有别的。

- 模型的一次请求和它的响应怎么配对：有 HTTP 层的编号就用编号，没有就按同一个进程、同一个线程来猜。代码里给三种情况写死了置信度：0.95、0.75、0.7（`ext/analysis/src/view/projection.rs` 第 257–290 行）。
- 模型流量和系统事件怎么配对：两边的事件都带进程号和时间，界面按这两样把它们排在一起。

我没有找到“这次 `execve` 是那次工具调用引起的”这样一条记录。“模型说要跑 X，然后 X 跑了”，是看时间线的人自己做的推断，工具没有记下这层因果。

开销方面，README 说典型负载下 CPU 开销低于 3%，注明来自他们自己的评估。

### 8.5 ActPlane：规则里有“来历”和“先后”

ActPlane 出自同一个组织（MIT），方向相反：它拦，而且规则能表达前两章的系统表达不了的东西。看 README 里的例子：

{{code:ActPlane:README.md:113-134|hl=116,122,127-128,132-133}}

- 第 116 行：执行过 `claude` 的进程得到一个叫 `AGENT` 的标签。它的孩子，孩子的孩子，都继承这个标签。
- 第 121–124 行：带 `AGENT` 标签的进程执行 `git branch`，杀掉。`because` 后面的话会送回给模型。
- 第 126–129 行：`.proto` 文件被改过之后，如果还没重新跑 `protoc` 就提交，提醒一下，不拦。
- 第 131–134 行：带 `AGENT` 标签的进程要 `git commit`，必须之前跑过 `pnpm test`。跑完测试之后只要又写过 `src/` 下的文件，那次测试就作废。

:::term 标签和信息流控制
给进程和文件贴标签，标签跟着数据走：进程读了带标签的文件，自己也带上这个标签；它再写别的文件，那个文件也带上。规则看的是标签，所以能管住“从 A 读出来的东西不许流到 B”，不管中间转了几道手。
:::

:::like
这像数据血缘，或者分布式追踪里跟着请求往下游传的 baggage。不像的地方：标签只会越传越多。一个进程读过一个带标签的文件，之后它写的所有东西都被打上标签，哪怕内容毫无关系。所以规则语言里另有一个“解除标签”的操作。
:::

### 8.6 规则怎么进内核：不生成代码，填表

ActPlane 不为每条策略生成内核代码。内核里跑的是一段预先编好的固定程序，规则被编译成一行一行的表，写进 map。这和 Tetragon 的思路一样（[第 7 章](#read-bpfjailer)）。

{{fig:actplane_pipeline}}

一行规则在内核里的样子：

{{code:ActPlane:bpf/taint.h:126-151|hl=132-134,136-137}}

- 第 132 行：`effect`，这条规则的效果，对应 notify、block、kill。
- 第 133–134 行：`target` 和 `arg`，要匹配的对象和一个命令行参数，例如 `git` 和 `commit`。
- 第 136–137 行：`req` 和 `forbid` 是两个 64 位的位图。一个标签占一位，所以最多 64 个标签。规则生效的条件是：`req` 里的标签全有，`forbid` 里的一个都没有。
- 其余字段可以跳过。`gate` 和 `since_mask` 用来实现“除非之前做过 X，且之后没再做 Y”。

用户态把这些行写进一张数组 map（`ts_rules`）。内核程序在每个挂载点被触发时，从头到尾读一遍这张表。

### 8.7 标签存在哪，怎么传

{{code:ActPlane:bpf/taint_engine.bpf.h:399-404}}

进程的标签存在一张普通的哈希表里，键是 pid，最多 16,384 行。文件的标签在另一张表里，最多 65,536 行。这和 agent-lock 是同一种做法，没有用[第 7 章](#read-bpfjailer)讲的 task storage。后果也一样：容量有限；引擎一卸载或者机器重启，标签全没了。

继承靠 fork 的 tracepoint：

{{code:ActPlane:bpf/process.bpf.c:2590-2598|hl=2595}}

第 2595 行调 `te_fork`，把父进程的标签抄给孩子。读文件时，文件的标签抄给进程；写文件时，进程的标签抄给文件。

### 8.8 notify、block、kill 在代码里是什么

拦截用的 LSM 程序都很薄，把活交给共用的处理函数：

{{code:ActPlane:bpf/process.bpf.c:2418-2430|hl=2421,2429}}

注意最后一个参数 `TE_MODE_BLOCK`。它告诉处理函数：我现在在一个 LSM 钩子里，有能力事前拒绝。从 tracepoint 进来的调用传的是 `TE_MODE_NOTIFY`。规则想要的效果和当前挂载点的能力，在这里合成最终动作：

{{code:ActPlane:bpf/process.bpf.c:1294-1308|hl=1305-1307}}

第 1305–1307 行是关键：规则写的是 block，但当前不在 LSM 钩子里，结果是“不支持”，这条规则在这里不生效。

动作最后这样落地：

{{code:ActPlane:bpf/process.bpf.c:2356-2372|hl=2364-2365,2367}}

- 第 2357–2363 行：只要动作有效，先发一条违规事件。notify 到这里就结束，操作照常进行。
- 第 2364–2365 行：block，返回 `-EPERM`。这是[第 5 章](#enforce)的第 ① 种“拦”。
- 第 2366–2370 行：kill，发 `SIGKILL`；如果恰好在 LSM 钩子里，再补一个 `-EPERM`。

所以 block 能不能用，取决于机器上 BPF-LSM 有没有打开。没打开的机器上，README 写明规则只能 notify 或 kill。

### 8.9 README 和规则文档对不上的一处

上面例子的第 132 行写的是 `block exec "git" "commit"`。但仓库自己的 `docs/rule-language.md`（第 105–108 行）建议：`git commit` 这种要看命令行参数的规则，应该用 kill，“until argv is available to the pre-op LSM hook”。

原因在挂载点上。exec 的事前检查点知道要执行的是哪个文件，所以“不许执行 `git`”可以事前拦。“是 `git commit` 还是 `git status`”要看命令行参数，按规则文档的说法，事前检查点现在还拿不到。

README 里那条规则在真实机器上到底是事前拦住、事后杀掉，还是不生效，我没有运行验证。这件事的教训比结论重要：同一个项目的 README 和文档对“能不能事前拦”的说法都可能不一致，这类声明要上机试过才能信。

### 8.10 它怎么和 agent 框架接上

内核负责拦。和 agent 框架（也叫 harness，例如 Claude Code、Codex CLI）的对接只做一件事：把“为什么被拦”送回给模型，让它换条路走。一共四种接法：

1. **命令行包一层。** `actplane run claude -p "..."`，从启动那一刻就管住整棵进程树。也可以用 `attach --pid` 接管已经在跑的进程，但 README 说明这是事后接入，之前的标签和历史补不回来。
2. **工具调用之后的框架钩子。** 在 Claude Code 的 `PostToolUse` 钩子里跑 `actplane feedback-hook`：

{{code:ActPlane:crates/actplane-runtime/src/hook.rs:53-65|hl=57-62}}

它读出新产生的违规原因，按框架规定的 JSON 格式打印出来，框架把这段文字放进模型的下一轮上下文。

3. **MCP server。** `actplane mcp --auto-attach-parent`，让 agent 能查当前策略和最近一次被拦的原因。
4. **一段放进 `CLAUDE.md` 的说明文字。**

{{code:ActPlane:script/CLAUDE.snippet.md:5-14}}

意思是：这个工作区受内核级的看守保护，被拦的操作换什么方式调用都会失败；遇到 `Operation not permitted` 就去读 `.actplane/last-violation.txt`，里面写着触发了哪条规则、为什么、该怎么继续。

这里用的是工具调用**之后**的钩子，只负责反馈。[第 10 章](#intent)讲的框架钩子大多是工具调用**之前**的，负责放行或拒绝。ActPlane 把拒绝交给内核，原因是它的 README 写的那句：一旦 agent 起一个子进程，工具层的检查就被绕过了。

运行条件：Linux 5.10 以上并带 BTF，完整功能要 6.1 以上；需要 root，或者 `CAP_BPF` 加 `CAP_SYS_ADMIN` 两个权能。

### 8.11 两个项目放在一起看

| | AgentSight | ActPlane |
|---|---|---|
| 做什么 | 只观察 | 观察并拦截 |
| 看得到模型的对话吗 | 看得到，靠读加密前的明文 | 看不到 |
| 认识“agent”吗 | 按进程树和 cgroup 圈范围 | “执行过 `claude` 的进程及其后代” |
| 能表达先后顺序吗 | 没有规则 | 能，靠标签和“之前做过什么” |
| 需要 agent 框架配合吗 | 不需要 | 拦截不需要；把原因告诉模型需要 |

两个项目各补了一块，中间还空着一块。AgentSight 读到了模型说的话，但没有把某句话和某个系统调用连起来。ActPlane 的规则很有表达力，但它眼里的“意图”只是进程执行过什么、读过什么，它不知道这次 `git commit` 是模型为了完成哪个任务发起的。把“这一次工具调用”和“它在内核里引起的那些事件”可靠地连起来，是[第 11 章](#join)的主题。

:::key
- 读 HTTPS 明文不需要证书和代理：在 TLS 库加密之前的那个函数上挂 uprobe，入口记地址，返回时拷数据。
- 代价是要在每一种 agent 的二进制里找到那个函数。对去掉符号的二进制，只能靠抄机器码字节，供应商升级一次就可能失效。
- AgentSight 把对话和系统事件按进程号和时间排在一起，没有记录因果。
- ActPlane 把规则编译成表，由固定的内核程序解释；规则能表达数据来历和先后顺序。
- block 只有在 LSM 钩子里才是事前拒绝；同一条规则在 tracepoint 上不生效。kill 不保证那次操作没完成。
:::

:::todo
- 两个项目都没有构建和运行。
- AgentSight 的字节特征是 x86-64 的指令。我在读到的函数里没看到 ARM64 的版本。如果确实没有，在 Apple 芯片的 Mac 上起的 Linux 虚拟机里就抓不到 Claude Code 的流量。没有验证。
- rustls 那组探针，从名字看只有写方向，没找到读方向的。
- AgentSight 的 `ext/session` 和前端代码没有读完，界面层有没有额外的关联逻辑不确定。
- “CPU 开销低于 3%”是项目自报，实验设置没有查。
- 8.9 节那条 `block exec "git" "commit"` 规则的实际行为没有验证。
- ActPlane 的标签用 pid 做键，pid 被回收后会不会串到别的进程，没有查它的清理逻辑。
:::

:::src
- [eunomia-bpf/agentsight](https://github.com/eunomia-bpf/agentsight)，commit `23cb283e46`，MIT。读过原文：`bpf/sslsniff.bpf.c`、`bpf/sslsniff.c`、`bpf/process.bpf.c`、`agentsight-capture/src/binary_resolver.rs`、`ext/analysis/src/view/projection.rs` 的相关段落，`docs/agents.md`，README 的问答部分。
- [eunomia-bpf/ActPlane](https://github.com/eunomia-bpf/ActPlane)，commit `3f93698512`，MIT。读过原文：README，`docs/rule-language.md` 的效果说明部分，`bpf/taint.h`、`bpf/taint_engine.bpf.h`、`bpf/process.bpf.c` 的相关段落，`crates/actplane-runtime/src/hook.rs`，`script/CLAUDE.snippet.md`。
- 代码行数来自对仓库的机械统计。
:::
