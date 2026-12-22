---
id: linux
n: 13
kicker: 判断
title: “Linux of AI Security”说的是什么
dek: 这个说法的出处、它原本指什么、和“在内核层做一个各家都能接的公共层”是不是一回事，以及如果真有这样一个公共层，现在每一块是谁的。
toc: “Linux of AI Security”
---

:::ask
“Linux of AI Security”这个想法，和“在 Watcher、AgentDoG 这类系统之下做一个内核层的公共底座，让操作系统、模型厂商、agent 框架甚至机器人都能接”是同一件事吗？
:::

### 13.1 出处和原话

这个说法来自 Seldon Lab（一家投 AI 安全创业公司的加速器）2025 年 12 月 9 日发布的第二期创业方向征集。原话是：

> When billions of agents flood the internet, we need a new operating system for the web. We are funding the "Linux of AI Security." These are decentralized, open-source protocols that allow for "forkable" defense which can be rapidly adapted by the community without waiting for centralized gatekeepers. This includes agent-to-agent infrastructure that manages trust, reputation, and coordination failures in multi-agent environments…

逐句看它指的东西：

- “a new operating system **for the web**”：对象是互联网，不是一台机器的操作系统。
- “decentralized, open-source **protocols**”：要的是协议。
- “**agent-to-agent** infrastructure that manages trust, reputation, and coordination failures”：管的是 agent 和 agent 之间怎么互信、怎么记信誉、怎么防连锁出错。

所以原文说的是**多个 agent 之间的开放协议**。“Linux”在这里是个比喻，取的是“开源、可以分叉、不等中心化把关者”这层意思，和 Linux 内核没有关系。我没有找到别人用过这个原词。

### 13.2 两个想法哪里重合，哪里不同

| | Seldon 原文 | “内核层公共底座”这个理解 |
|---|---|---|
| 管的对象 | agent 之间的交互 | 一个 agent 在一台机器上的行为 |
| 形态 | 网络协议 | 内核探针、策略格式、事件格式 |
| 要解决的失败 | 互不信任、信誉、连锁故障 | 越权读写、外泄、逃出沙箱 |
| 共同点 | 开源、中立、谁都能接、不被单一厂商把持 | 同左 |

两者精神上一致，对象不同。把内核层的想法叫做“Linux of AI Security”不算错，但它不是 Seldon 征集的那个东西。如果拿这个想法去对 Seldon 的征集，需要自己论证为什么单机的行为管控是多 agent 信任的地基。

### 13.3 如果真有这样一个公共层，它由哪几块组成

把“各种系统都能简单接入”拆开，至少要四样东西：

1. **事件格式**：下层用同一种格式上报“发生了什么”。
2. **裁决协议**：上层用同一种方式回答“允许、拒绝、先问人”。
3. **各平台的适配**：Linux、macOS、Windows、各家 agent 框架、网关，每个都要有人写。
4. **一个中立的归属**：不属于任何一家要卖产品的公司。

{{fig:linux_layer}}

### 13.4 每一块现在是谁的

这四样在 2026 年都已经有人在做，而且是大公司和基金会在做：

| 这一块 | 谁在做 | 状态 |
|---|---|---|
| 中立归属 | **Open Secure AI Alliance**：NVIDIA 2026 年 7 月发起，9 月 14 日并入 Linux 基金会，12 月 15 日时有 300 多家成员。自述范围覆盖“模型和推理、agent 和上下文、身份和策略、执行、隔离以及底层基础设施” | 已成立，贡献的项目包括 NVIDIA OpenShell、Cisco DefenseClaw、Palo Alto 的 Agent Guard 等 |
| 钩子契约和裁决协议 | **Agent Hooks** 加 **Agent Control Specification**（微软发起，MIT 许可）；**AARTS**（Gen Digital） | 都很早期，GitHub 上各只有二三十颗星。两套在竞争 |
| 事件格式 | **OCSF**（OpenShell 的审计日志在用）；**OpenTelemetry GenAI 语义约定** | OTel 这部分仍是开发状态，没有进程号或 cgroup 这类字段 |
| Linux 适配 | **OpenShell**（Landlock 加 seccomp 加代理，Apache 许可，已进 CNCF）；**MXC** 的 Linux 后端（bubblewrap 加 seccomp） | 已发布，有大厂采用 |
| macOS 和 Windows 适配 | **MXC**（微软，MIT 许可）：一份 JSON 策略，背后分别用 AppContainer、Seatbelt、bubblewrap。Copilot、Codex、OpenShell 已接入 | 2026-10-07 正式发布 |
| 上层检查员 | Watcher（Apollo，闭源）、AgentDoG（开源权重）、各厂商自己的分类器 | 都只吃 agent 框架报上来的对话记录 |

Linux 这个比喻本身也说明了问题。Linux 成为底座靠的是大量公司一起往里贡献代码，并且各家发行版把它当默认选项。这个领域里对应的事正在 Linux 基金会名下发生。一个新来的个人项目，现实的位置是其中某一块的贡献者。

### 13.5 现有的公共层缺什么

它们自己说得很清楚。Agent Hooks 的文档写道：它“不是沙箱”，八个钩子点“不承诺完整拦截”。这些契约都是 agent 框架进程内部的约定，约定的是“框架在动手前后要通知谁”。

缺的那一块是**来自操作系统的事实**：

- Watcher 的文档写明实时打分时不包含工具输出，也不采集操作系统信号，建议用户自己去看主机日志。
- AgentDoG 的输入是文字形式的行动轨迹。
- 没有一个钩子标准定义了“这次工具调用实际引起了哪些进程、文件、网络动作”这样的字段。

这正是“在 Watcher、AgentDoG 之上做创新”最具体的落点：**给上层检查员补上它们现在拿不到的那份内核事实。** 这比“做一个公共底座”小得多，也更没人占。第 16 章会评估它值不值得做。

:::key
- “Linux of AI Security”是 Seldon Lab 2025 年 12 月提出的，原意是 agent 之间互信和协调的开放协议，与内核无关。
- 内核层公共底座和它精神相通，对象不同。
- 公共层的每一块（归属、钩子契约、事件格式、各平台适配）都已有大公司或基金会在做。
- 现有公共层明确不包含操作系统层的事实。这是留下来的空当。
:::

:::todo
- Seldon 是否有第三期征集或非公开的更新，没有查到。
- Agent Hooks 和 AARTS 除发起方自己以外的采用情况，没有找到。
:::

:::src
- Seldon Lab，Request for Startups Batch 02（2025-12-09）。<https://seldonlab.com/rfs> 〔读过原文〕
- Open Secure AI Alliance：Linux 基金会公告和成员数。〔读过公告〕
- Agent Hooks 和 Agent Control Specification。<https://microsoft.github.io/agent-governance-toolkit/packages/agent-control-specification/> 〔读过文档〕
- AARTS。<https://www.gendigital.com/blog/news/company-news/ai-agent-runtime-security> 〔读过〕
- Microsoft MXC。<https://github.com/microsoft/mxc> 〔读过仓库说明，星数和发布日期来自 GitHub〕
- NVIDIA OpenShell。<https://github.com/NVIDIA/OpenShell> 〔读过仓库和部分 issue〕
- Watcher 文档。<https://watcher-docs.apolloresearch.ai/> 〔读过〕
:::
