---
id: path
n: 18
kicker: 动手
title: 学习路线
dek: 两周，每天一到两小时，分六个阶段。每个阶段都有一条“会了”的检验，过不了就先别往下走。
toc: 学习路线
---

:::ask
读完这份材料之后，按什么顺序学，才能在两周后自己写出并改动一个内核拦截程序，同时读得懂别人写的？
:::

### 18.1 总览

| 阶段 | 读 | 做 | 会了的标志 |
|---|---|---|---|
| 0，第 1 天 | 第 0 到 2 章 | 跑通四个实验 | 能说出每道关卡看得到什么、看不到什么 |
| 1，第 2 到 4 天 | 第 3、4 章 | 实验 1，自己写三条 bpftrace | 不看答案写出“只盯一个 cgroup”的脚本 |
| 2，第 5 到 7 天 | 第 5 章 | 实验 2，练习 1 到 3 | 半小时内从空文件写出一个新的 LSM 程序 |
| 3，第 8 到 10 天 | 第 6 到 8 章，对着仓库 | 练习 4、5 | 能指出一段真代码可以从哪里绕过 |
| 4，第 11 到 12 天 | 第 9 章 | 实验 3 和两处改动 | 说得清 Landlock 和 BPF-LSM 的三点差别 |
| 5，第 13 到 14 天 | 第 10 到 16 章 | 实验 4，一次小对账 | 能给一个新系统在位置图上找到格子 |

排法有两个考虑。第一，先动手再读长代码：自己被验证器拒绝过几次，再读别人的程序，才看得出那些古怪写法是在迁就什么。第二，决定该不该做（第 13 到 16 章）放在最后重读一遍，那时你对每个技术判断都有了自己的手感。

### 18.2 阶段 0：先有一张地图（第 1 天）

- **读。** 第 0、1、2 章。
- **做。** 按 [17.1 节](#s17-1) 跑通 `run_all.sh`，把四个输出文件各看一遍，看不懂的地方先放着。
- **会了的标志。** 合上材料，能说出一次工具调用从上到下经过哪几道关卡，每一道看得到什么、看不到什么；能说出四个实验各用了哪一种机制。

### 18.3 阶段 1：内核基础和“看”（第 2 到 4 天）

- **读。** 第 3、4 章。外部资料读 ebpf.io 的入门页，以及《Learning eBPF》里讲程序结构和验证器的部分。
- **做。** 逐行读实验 1（[17.3 节](#s17-3)）。然后自己写三条 bpftrace 脚本：只打印某个 cgroup 里的 `execve`；统计每个进程调用 `openat` 的次数；打印每次 `connect` 的目标端口。
- **会了的标志。** 三条里的第一条，不看实验 1 的脚本就能写出来。能解释 tracepoint 打印的路径为什么不能当证据（第 3 章里 `open()` 的那张旅程图）。能说出验证器拒绝一段程序的两种常见原因。

### 18.4 阶段 2：拦（第 5 到 7 天）

- **读。** 第 5 章。实验 2 的两个源文件，加上 `lab2.sh` 第 6 到 9 行的构建步骤。外部资料读 libbpf-bootstrap 仓库里的 `minimal` 和 `bootstrap` 两个例子，以及内核文档里讲 LSM 程序的那一页。
- **做。** [17.10 节](#s17-10) 的练习 1、2、3：量延迟、pin 住、加联网钩子。
- **会了的标志。** 从空文件开始，半小时内写出并挂上一个新的 LSM 程序。能讲清三种“拦”在时间点上的差别（检查点返回错误、改写返回值、发信号），以及 eBPF 自己为什么做不到“先停住，等用户态回答”。

### 18.5 阶段 3：读真代码（第 8 到 10 天）

- **读。** 第 6、7、8 章，每一章都对着仓库读。顺序如下。

| 顺序 | 仓库和文件 | 看什么 |
|---|---|---|
| 1 | agent-lock，`src/bpf/jail.bpf.c` | 一个文件里的完整思路：划范围、判断、拒绝、记录 |
| 2 | agent-lock，`README.md` 的 “What it can't see” | 这种做法会从哪里漏 |
| 3 | bpfjailer，`bpfj/enforce/bpf/jailer.bpf.c` | 用 task storage 继承身份的写法 |
| 4 | bpfjailer，`bpfj/enforce/bpf/bpf_enforce.bpf.c`，从第 312 行起 | 拦截程序怎么防止自己被卸掉 |
| 5 | bpfjailer，`PATH_MATCHING.md` 和 `POLICY.md` | 在内核里匹配路径为什么难；一套正经策略需要哪些词汇 |
| 6 | tetragon，`docs/content/en/docs/concepts/enforcement/_index.md` | 改写返回值和发信号杀进程的差别，三十多行 |
| 7 | tetragon，`bpf/process/generic_calls.h`，从第 1018 行的 `do_action` 起 | 用数据描述的策略怎么变成动作 |
| 8 | agentsight，`bpf/sslsniff.bpf.c` | 实验 4 的完整版：入口存地址，返回时取内容 |
| 9 | ActPlane，`README.md` 的规则例子，再看 `bpf/taint.h` | 规则怎么编译成内核里的表 |

- **做。** 练习 4、5：按 inode 匹配，用 fork 跟踪代替 cgroup。
- **会了的标志。** 能指出第 6 章列的 agent-lock 几处疑点各在哪几行。能解释 task storage 相比进程号表解决了哪两个问题。能说出 AgentSight 抓不到哪一类 agent 的流量，原因是什么。

仓库地址：<https://github.com/yeet-src/agent-lock>、<https://github.com/facebookincubator/bpfjailer>、<https://github.com/cilium/tetragon>、<https://github.com/eunomia-bpf/agentsight>、<https://github.com/eunomia-bpf/ActPlane>。这些代码只读不跑：BpfJailer 要 6.16 以上的内核，它的 README 讲测试的部分还提到，并发卸载 LSM 程序在受影响的内核上可能引发崩溃。

### 18.6 阶段 4：不用 eBPF 的一派（第 11 到 12 天）

- **读。** 第 9 章。Landlock 的内核文档，重点看“管不了什么”那一节。`seccomp_unotify(2)` 手册页，重点看关于竞态的警告。sandlock 仓库（<https://github.com/multikernel/sandlock>）`crates/sandlock-core/src/` 下的 `context.rs`、`landlock_policy.rs`、`seccomp/notif.rs`。
- **做。** 逐行读实验 3（[17.6 节](#s17-6)），再做两处改动。第一，给 `workspace` 加上写权限，先预测“沙箱里的进程现在能不能把密钥硬链接进来”，再试。第二，把实验搬回 `/lab`，亲眼看一次 [17.7 节](#s17-7) 的失败。
- **会了的标志。** 说得清 Landlock 和 BPF-LSM 在三点上的差别：谁来套、要不要特权、能不能撤。能解释手册为什么说 seccomp 用户通知不能单独用来做安全决定，以及 sandlock 怎么避开这个问题。

### 18.7 阶段 5：意图层，两层相接，然后回到决定（第 13 到 14 天）

- **读。** 第 10、11、12 章，然后重读第 13 到 16 章。
- **做。** 实验 4（[17.8 节](#s17-8)）。再做一次小对账：在容器里跑一个真的命令行 agent，给它配一个执行前的框架钩子把每次工具调用记下来，同时开着实验 1 的脚本，然后把两份记录并排比。这就是第 16 章试做计划里“量”那一步的缩小版。
- **会了的标志。** 拿到一个没见过的系统，能在第 12 章的位置图上放对格子并说出理由。能各举一个例子：内核看得到而框架钩子看不到的事；框架钩子看得到而内核看不到的事。

### 18.8 外部资料

| 资料 | 用来干什么 | 什么时候看 |
|---|---|---|
| ebpf.io，<https://ebpf.io/what-is-ebpf/> | 入门概念，生态索引 | 阶段 1 |
| Liz Rice，《Learning eBPF》，O'Reilly，2023 | 从头系统讲一遍，篇幅不大 | 阶段 1 到 2 通读 |
| bpftrace 文档，<https://github.com/bpftrace/bpftrace> | 一行脚本的语法 | 阶段 1 |
| libbpf-bootstrap，<https://github.com/libbpf/libbpf-bootstrap> | 最小的可编译工程模板 | 阶段 2 |
| 内核文档 BPF 部分，<https://docs.kernel.org/bpf/> | 权威参考：验证器、map 类型、LSM 程序 | 阶段 2 起当手册查 |
| eBPF Docs，<https://docs.ebpf.io/> | 每个辅助函数和程序类型从哪个内核版本开始有 | 查版本时 |
| Tetragon 文档，<https://tetragon.io/docs/> | 生产级系统怎么描述策略，怎么写明拦截的局限 | 阶段 3 |
| Landlock 内核文档，<https://docs.kernel.org/userspace-api/landlock.html> | 全部接口，各版 ABI，管不了什么 | 阶段 4 |
| `seccomp_unotify(2)`，<https://man7.org/linux/man-pages/man2/seccomp_unotify.2.html> | 用户通知的用法和警告 | 阶段 4 |
| Brendan Gregg，《BPF Performance Tools》，Addison-Wesley，2019 | 观察类工具大全，偏性能分析 | 当工具书，按需查 |

两本书里，第一本值得通读，第二本不用。内核文档读起来硬，适合带着具体问题去查。

:::key
- 顺序是：地图、看、拦、读真代码、另一派、意图层、回到决定。
- 每个阶段留下一件自己写的东西：一条脚本、一个改过的程序，或者半页笔记。
- 检验标准都是“不看材料能做出来或讲出来”，读懂了不算。
- 两周之后你应当有：五道练习的代码，一份小对账的结果，以及对第 16 章那个决定的自己的看法。
:::

:::todo
- 写这一章时没有重新打开上表里的任何链接。其中内核文档的 BPF 和 Landlock 页面、`seccomp_unotify(2)` 手册页、docs.ebpf.io、Tetragon 文档站的一个页面，在本次核对内核事实时打开过；ebpf.io、libbpf-bootstrap、bpftrace 文档和两本书的出版信息来自记忆。
- libbpf-bootstrap 里除了 `minimal` 和 `bootstrap`，记得还有一个 LSM 的例子，没有核对。
- 阶段 5 的“小对账”没有做过，能不能在一个晚上做完是估计。
- 两周的总量按每天一到两小时估，没有人照着走过。
:::

:::src
- 本材料第 17 章的实验和练习。[本机实测，练习未跑]
- 仓库里的文件路径和行号，对着本次克隆的版本核过：agent-lock、bpfjailer、tetragon、agentsight、ActPlane、sandlock。[读过原文]
- 外部资料见 18.8 节的表，核实状态见上面的“还没核实”。
:::
