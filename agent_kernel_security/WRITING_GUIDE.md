# 正文写作约定

这份材料的正文在 `content/NN_slug.md`，一章一个文件。`build_notes.py` 把它们拼成 `notes.html` 和 `notes.pdf`。
读者是一位分布式系统和基础设施背景很强、但没有接触过内核和 eBPF 的工程师。他最在乎的是能不能一遍读下来。

## 章节表（编号和 id 固定，交叉引用靠它）

| 文件 | n | id | 标题 |
|---|---|---|---|
| `00_tldr.md` | 0 | `tldr` | 结论先行，以及怎么读 |
| `01_problem.md` | 1 | `problem` | 问题：agent 为什么难管 |
| `02_layers.md` | 2 | `layers` | 一张总图：一次动作要过几道关 |
| `03_os.md` | 3 | `os` | 操作系统速成：进程、系统调用、内核 |
| `04_ebpf.md` | 4 | `ebpf` | eBPF 从零讲 |
| `05_enforce.md` | 5 | `enforce` | 用 eBPF 拦：BPF-LSM 和几种“拦” |
| `06_read_agentlock.md` | 6 | `read-agentlock` | 读代码一：agent-lock，329 行的完整例子 |
| `07_read_bpfjailer.md` | 7 | `read-bpfjailer` | 读代码二：BpfJailer 和 Tetragon |
| `08_read_agentsight.md` | 8 | `read-agentsight` | 读代码三：AgentSight 和 ActPlane |
| `09_no_ebpf.md` | 9 | `no-ebpf` | 不用 eBPF 的一派：Landlock、seccomp、沙箱 |
| `10_intent.md` | 10 | `intent` | 意图层：框架钩子、网关、检查员模型 |
| `11_join.md` | 11 | `join` | 两层怎么接起来 |
| `11b_forensics.md` | 11b | `forensics` | 只记不拦：事后还原，以及四个系统怎么做 |
| `12_landscape.md` | 12 | `landscape` | 全景：谁在哪个位置 |
| `13_linux.md` | 13 | `linux` | “Linux of AI Security”说的是什么 |
| `14_feasible.md` | 14 | `feasible` | 技术上可能吗 |
| `15_ebpf_key.md` | 15 | `ebpf-key` | eBPF 是不是关键技术 |
| `16_decision.md` | 16 | `decision` | 该不该做：方向评审 |
| `17_lab.md` | 17 | `lab` | 动手：四个已经跑通的实验 |
| `18_path.md` | 18 | `path` | 学习路线 |
| `19_glossary.md` | 19 | `glossary` | 术语表 |
| `20_sources.md` | 20 | `sources` | 来源和核实状态 |

## 文件格式

```
---
id: os
n: 3
kicker: 基础
title: 操作系统速成：进程、系统调用、内核
dek: 一两句话的副标题，说这一章讲完读者能做什么。
toc: 操作系统速成
---

:::ask
这一章回答：……（一到两句）
:::

### 3.1 小节标题

正文……
```

- 小节用 `### 3.1 标题`，编号带章号。构建脚本会生成锚点 `s3-1`，所以引用写 `[3.1 节](#s3-1)`，引用整章写 `[第 5 章](#enforce)`。
- 再下一级用 `#### 标题`，不编号。不要用 `#` 和 `##`。
- 正文是标准 Markdown，可以用表格、列表、行内代码、链接。

### 提示框

```
:::类型 可选的标题
内容，可以有多段、列表、代码
:::
```

| 类型 | 用途 | 默认标题 |
|---|---|---|
| `ask` | 章首：这一章回答什么问题 | 这一章回答 |
| `key` | 章尾：记住这几点 | 记住这几点 |
| `term` | 一个新名词的解释，标题写名词本身 | 名词 |
| `like` | 类比（必须说清哪里像、哪里不像） | 类比 |
| `warn` | 坑、常见误解、容易被宣传带偏的地方 | 注意 |
| `try` | 读者可以自己动手试的一步 | 动手试 |
| `todo` | 没核实或者没查到的 | 还没核实 |
| `src` | 章尾：本章来源 | 本章来源 |

### 图

独占一行写 `{{fig:名字}}`。现有的图：

| 名字 | 内容 | 计划放在 |
|---|---|---|
| `agent_tree` | agent 是一棵进程树，副作用都经过内核 | 1 |
| `six_layers` | 一次动作穿过的几层关卡 | 2 |
| `userspace_kernel` | 用户态和内核态 | 3 |
| `open_journey` | 一次 open() 的旅程，各机制站在哪一站 | 3 |
| `ebpf_lifecycle` | eBPF 程序从写到运行 | 4 |
| `three_ways_to_stop` | 三种“拦”和“先停住再问” | 5 |
| `argus_hold` | Argus 的暂停手法 | 5 |
| `identity_two_ways` | pid 表 和 task storage | 7 |
| `tls_uprobe` | 在加密之前读明文 | 8 |
| `seccomp_notify` | seccomp 用户通知 | 9 |
| `hook_flow` | 框架钩子的流程和弱点 | 10 |
| `two_views` | Sysdig 的“两本账对不上” | 11 |
| `forensic_four` | 同一件事，五份记录各记得下哪一步 | 11b |
| `landscape_map` | 已有系统的位置图 | 12 |
| `linux_layer` | 公共层长什么样，每格是谁的 | 13 |
| `pilot_plan` | 两周试做的走法 | 16 |

需要新图时，正文里照样写 `{{fig:新名字}}`，然后在 `figs.py` 里加一个同名函数。

### 代码

**原文摘录**（一字不改，构建脚本从仓库里按行号取）：独占一行写

```
{{code:仓库:路径:起-止}}
{{code:仓库:路径:起-止|hl=240,244-246}}
{{code:lab:lab2_block.bpf.c}}
```

- 仓库名：`agent-lock`、`bpfjailer`、`tetragon`、`agentsight`、`ActPlane`、`sandlock`、`sandbox-runtime`、`nono`，以及 `lab`（本目录的 `lab/`）。
- 行号必须对着仓库里的真实文件核过。一段不超过 45 行；长函数拆成几段，中间用文字接上。
- `hl=` 标出要读者重点看的行。
- 构建脚本会自动加上“仓库 · 路径 · 行号 · commit · 许可证”的标题，并把摘录缓存到 `excerpts/`。

**示意代码**（自己写的简化版）用普通围栏代码块，第一行注释写明 `// 示意，不是原文`。
**终端输出**用 ```` ```text ````。

## 怎么写才容易一遍读下来

1. **先说这一段要回答什么，再回答。** 每章以 `:::ask` 开头，以 `:::key`（三到五条）和 `:::src` 结尾。
2. **先给具体例子，再给一般说法。** 例如先看“agent 读了 `~/.ssh/id_rsa`”这件事在内核里怎么走，再讲 LSM 是什么。
3. **一段只讲一件事**，三到五句。长的并列内容用表格或列表。
4. **新名词第一次出现时当场解释**，用 `:::term` 或者一句括号。之后全篇用同一个叫法，见下面的用词表。
5. **类比用读者熟的东西**：Kubernetes、数据库、消息队列、IAM、CI。每个类比都说一句它在哪里不成立。
6. **读代码的写法**：先说这段代码在整个程序里的位置和它要解决的问题；放摘录；然后按行号逐条讲（“第 240 行：……”）；最后说“如果要绕过它，可以从哪里下手”。告诉读者哪些行可以跳过。
7. **事实和判断分开。** 厂商自己报的数字写“厂商自报”；论文原型写“论文原型”；我们自己的推断写“我的判断”。没核实的进 `:::todo`。
8. 不写研究过程（先查了什么后查了什么），只写现在知道的结论和证据。
9. 不出现任何私人谈话、内部资料、个人信息。只用公开来源。
10. 不用破折号，不用“不是……而是……”的句式，不用“值得注意的是”这类填充语。

## 用词表

| 英文 | 本材料的叫法 |
|---|---|
| agent | agent（不译） |
| harness | agent 框架（第一次出现时注明：也叫 harness，例如 Claude Code、Codex CLI） |
| tool call | 工具调用 |
| harness hook | 框架钩子 |
| kernel hook / attach point | 内核挂载点（LSM 的叫“LSM 钩子”） |
| kernel / user space | 内核态 / 用户态 |
| system call | 系统调用 |
| process / thread | 进程 / 线程 |
| file descriptor | 文件描述符 |
| verifier | 验证器 |
| map | map（第一次出现时注明：内核里的键值表） |
| ring buffer | ring buffer（第一次出现时注明：内核到用户态的队列，满了会丢） |
| helper / kfunc | 辅助函数（helper） / kfunc |
| LSM | LSM（Linux 安全模块） |
| capability | 权能（capability） |
| cgroup | cgroup（第一次出现时注明：内核里的进程分组） |
| sandbox | 沙箱 |
| policy | 策略；单条的叫“规则” |
| observe / enforce | 观察 / 拦截（“拒绝”指返回错误这个动作） |
| guard model | 检查员模型 |
| fail-open / fail-closed | 出错时放行 / 出错时拒绝 |
| TOCTOU | 先检查后使用的竞态（TOCTOU） |
| prompt injection | 提示注入 |
| transcript | 对话记录 |
| telemetry | 遥测（第一次出现时注明：系统自动上报的运行数据） |
| uprobe / kprobe / tracepoint / fentry | 保留英文，第一次出现时解释 |

## 重新生成

```
python3 build_notes.py          # 生成 notes.html
python3 build_notes.py --pdf    # 再用 Chrome 无头模式生成 notes.pdf
```
