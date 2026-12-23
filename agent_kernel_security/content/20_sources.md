---
id: sources
n: 20
kicker: 附录
title: 来源和核实状态
dek: 这份材料用了哪些来源、各自核实到什么程度、哪些说法还没有核实。每章末尾有该章的详细来源，这里是汇总。
toc: 来源
---

### 20.1 核实的三个等级

| 标记 | 意思 |
|---|---|
| 读过原文 | 打开过原始页面、论文或代码，引用的数字和原话来自原文 |
| 二手，或只见摘要 | 来自新闻报道、搜索摘要、别人的转述。数字可能不准 |
| 推断 | 我根据已知事实得出的判断，没有来源直接这么说 |

厂商自己报告的数字（Watcher 的检出率、Sysdig 的会话统计、各产品的开销）即使读过原文，也没有独立复核。正文里一律标了“厂商自报”。

### 20.2 读过的代码

所有代码摘录都是从下面这些 commit 里按行号原样取出的，没有改动。

| 仓库 | commit | 许可证 | 在哪一章 |
|---|---|---|---|
| [yeet-src/agent-lock](https://github.com/yeet-src/agent-lock) | 91dccb79ee | GPL | 第 6 章 |
| [facebookincubator/bpfjailer](https://github.com/facebookincubator/bpfjailer) | 81f5b7867b | MIT | 第 7 章 |
| [cilium/tetragon](https://github.com/cilium/tetragon) | c59c4677af | Apache-2.0 | 第 7 章 |
| [eunomia-bpf/agentsight](https://github.com/eunomia-bpf/agentsight) | 23cb283e46 | MIT | 第 8 章 |
| [eunomia-bpf/ActPlane](https://github.com/eunomia-bpf/ActPlane) | 3f93698512 | MIT | 第 8 章 |
| [multikernel/sandlock](https://github.com/multikernel/sandlock) | ffe7ff2c56 | Apache-2.0 | 第 9 章 |
| [anthropic-experimental/sandbox-runtime](https://github.com/anthropic-experimental/sandbox-runtime) | 49abe53d05 | Apache-2.0 | 第 9 章 |
| [nolabs-ai/nono](https://github.com/nolabs-ai/nono) | d51bd46bab | Apache-2.0 | 第 11b 章 |

这些代码只读过，没有编译和运行。第 6 章列出的 agent-lock 的几个漏洞是读代码得出的推断，没有实测。

### 20.3 实际跑过的

第 17 章的四个实验在 Docker Desktop 的 Linux 虚拟机里跑过，内核版本 7.0.12，aarch64。脚本、源码和原始输出都在 `lab/` 目录。实验里的“agent”是一个 shell 脚本，没有接真的模型。

### 20.4 主要文献和文档

**内核机制**

- Linux 内核文档：BPF、LSM、Landlock、seccomp。<https://docs.kernel.org/bpf/>、<https://docs.kernel.org/userspace-api/landlock.html> 〔读过相关页面〕
- `seccomp_unotify(2)` 手册页：“不能用来实现安全策略”的原话。〔读过〕
- Tetragon 文档：拦截动作的局限。<https://tetragon.io/docs/> 〔读过〕
- eBPF 运行时安全开销的综述：arXiv 2608.27511。〔只见摘要〕

**把意图和内核接起来的研究**

- Argus：arXiv 2611.36530。〔读过前半部分〕
- AgentSight：arXiv 2508.02736，以及仓库代码。〔读过代码〕
- ActPlane：仓库代码和文档。〔读过代码〕
- King 等（Amazon），ACE 语料：arXiv 2609.28915。〔按章节读过〕
- guardscope：arXiv 2611.15223。〔按章节读过〕
- Tether：arXiv 2611.25599。〔按章节读过〕
- Agent-Warden：arXiv 2609.38245。〔读过全文〕
- Kairos：arXiv 2610.18457；ContractWarden：arXiv 2609.38248；IntentCap；ZTAC：arXiv 2610.14488。〔多数只读过摘要和部分章节〕
- “Who Guards the Guard?”：arXiv 2612.22175。〔读过〕

**沙箱和它的失败**

- Berkeley RDI，《Breaking Agent Sandboxes, Layer by Layer》（2026-12）。<https://blog.verina.io/agent-sandbox-layers/> 〔读过全文〕
- SandboxEscapeBench：arXiv 2603.02277；英国 AISI 后续：arXiv 2612.03862。〔按章节读过〕
- Matthew Green，《Is sandboxing sufficient to contain rogue agents?》（2026-09-30）。〔读过〕
- Anthropic，Claude Code sandboxing（2025-10-20）和 auto mode（2026-03-25）。〔读过〕
- OpenAI，Hugging Face 评测事故说明（2026-07）；EIM1 初步报告（2026-12-20）。〔读过〕

**产品和标准**

- NVIDIA OpenShell、Microsoft MXC、Agent Hooks 和 Agent Control Specification、AARTS、Open Secure AI Alliance。〔读过仓库说明或公告〕
- Apollo Research Watcher 的网站和文档；AgentDoG 的仓库和论文。〔读过〕
- Sysdig、CrowdStrike、Falco Prempti、Datadog 的产品材料。〔读过厂商页面，功能是否正式发布不完全确定〕
- 加州政府运营局，《AI Safety in 2026 and Beyond》（2026-11-16）。〔读过关于日志的段落〕
- Seldon Lab，Request for Startups Batch 02。<https://seldonlab.com/rfs> 〔读过〕

**社交媒体**

- 2026-12-22 在 X 上检索了 eBPF、agent 沙箱相关讨论，约 270 条。用到的几条在第 15 章和第 16 章注明了链接。这些只是线索，帖子里的数字都没有核实。

### 20.5 还没核实的，汇总

下面这些如果要拿来做决定，应该先补查：

1. **厂商数字。** Watcher 的 92.9% 检出率和不到 1% 误报率、Sysdig 的 20%、12%、82%，都是厂商在自己的数据上报的。
2. **Berkeley 审计的细节。** 各沙箱的具体漏洞因为负责任披露还没公布，审计方法要等后续文章。每个沙箱的问题数是读到的，问题的性质只看到三个匿名案例。
3. **事故。** Replit、s1ngularity、RoguePilot、PocketOS 来自二手报道。Meta 的事故只有二手来源。OpenAI 的 EIM1 报告本身标明是初步的。
4. **“OpenAI 表示要加主机层传感器”。** 来自对事故文件的分节阅读，没有逐字核对原文。
5. **发行版默认配置。** Ubuntu 24.04 默认不启用 BPF-LSM，依据是一个未关闭的缺陷报告。Fedora、Arch、Debian 默认启用是二手说法。Amazon Linux 2023 没查到。
6. **macOS 27 新增的 agent 管控、Jetson 新版内核是否带 BTF。** 只有第三方说法。
7. **几篇论文只读了一部分。** Tether 的攻击方是否知道策略内容、Argus 在会躲的对手下的结果，没有读到。
8. **读代码得出的漏洞。** agent-lock 的三个可疑点没有实测。
9. **学习路线里的外部链接。** 第 18 章列的书和文档是已知存在的资料，今天没有逐个重新打开。

### 20.6 没有查的

- 需要登录才能看的社区（Discord、Slack）里的讨论。
- OpenReview 上未公开的投稿和只在 GitHub 上存在的小型基准。
- 中文社区（知乎、微信公众号）对这些系统的讨论。
- 任何非公开来源。这份材料只用了公开资料。
