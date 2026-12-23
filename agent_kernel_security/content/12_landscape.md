---
id: landscape
n: 12
kicker: 全景
title: 全景：谁在哪个位置
dek: 把前面讲过的系统放到一张图和几张表里，回答“现在有没有成熟的 eBPF agent 监控加控制系统”，再看大公司把力气花在了哪。
toc: 全景
---

:::ask
这一章回答三个问题：前面出现过的几十个系统，各自在什么位置？现在有没有一个成熟的、用 eBPF 做的 agent 监控加控制系统？大公司的注意力在哪？
:::

### 12.1 一张位置图

前面几章讲的东西可以用两个问题来分类。

横轴问：它懂不懂 agent 的意图？分三档。完全不懂，只看进程、文件、网络。靠框架钩子或网关懂。把意图和内核事件接上了。

纵轴问：它拦不拦得住？也分三档。只观察。能拒绝。能停下来问了再决定。

{{fig:landscape_map}}

读这张图只要记住一个规律：越往右上，越是 2026 年才出现的论文原型；成熟的东西都在左边两列。右上角那一格是最有价值的位置，现在里面没有一个产品。

### 12.2 按家族看

下面按家族把系统列出来。成熟度一栏照各项目自己的说法写，star 数是 2026-12-22 查的。

#### 一、通用的 eBPF 安全工具

这些工具早于 agent，为服务器和容器设计。

| 系统 | 是什么 | 能拦吗 | 成熟度 | 谁做的 |
|---|---|---|---|---|
| Falco | 规则引擎，发现异常就报警 | 否 | 成熟 | CNCF，Sysdig |
| Tetragon | 观察加拦截 | 改返回值、发 SIGKILL | 成熟；没有官方的 agent 策略库 | Cilium，Isovalent |
| KubeArmor | 用 LSM 限制容器 | 能 | 成熟；上游没有 agent 策略集 | AccuKnox |
| Tracee | 观察和检测 | 否 | 开源；没有 agent 功能 | Aqua |
| Datadog Workload Protection | 检测 | 对 agent 只有检测 | 商业产品 | Datadog |

#### 二、用 eBPF 关 agent

| 系统 | 是什么 | 能拦吗 | 成熟度 | 谁做的 |
|---|---|---|---|---|
| BpfJailer 内部版 | 按角色关进程的强制访问控制 | 网络、文件、IPC、exec 等 | Meta 内部生产，铺到大部分基础设施 | Meta |
| BpfJailer 开源版 | 内部版的重写 | 能；没有 TCP 和 UDP 规则 | 自称 “completely experimental”，115 star | Meta |
| agent-lock | 按路径拦文件打开 | 只管打开文件 | 42 star | yeet-src |
| Ona Veto | 按内容哈希禁止运行某些程序 | 只拦 exec | 企业版功能，只在 Ona 自己的环境里 | Ona，2026-08 起属 OpenAI |
| Nirmata Runtime | 把 Kubernetes 策略延伸到运行时 | 能 | 1.0 之前，15 star | Nirmata |
| Shirudo | 让 AI agent 给运行中的系统写防护规则 | 能 | 要开发版内核和 TPM | OpenAI 和 Cisco |

三点说明。BpfJailer 内部版是全表里唯一一个大规模生产部署、并且明确说用来关 AI agent 的 BPF-LSM 系统，但它没有任何懂意图的部分（[第 7 章](#read-bpfjailer)）。Shirudo 里的 agent 是操作者，不是被管的对象。这六个都在位置图最左边一列。

#### 三、用 eBPF 看 agent

| 系统 | 是什么 | 能拦吗 | 成熟度 | 谁做的 |
|---|---|---|---|---|
| AgentSight | 抓模型流量的明文，加系统事件 | 否 | 开源，840 star | UCSC，eunomia-bpf |
| MCPSpy | 抓 MCP 消息 | 否 | 个人项目，524 star | 个人 |
| logira | 记录和检测 | 否 | 个人项目，82 star | 个人 |
| Agent-Warden | 进程和文件的溯源记录，能跨进程顺着文件追 | 否 | 论文，没看到代码 | 中国科大，长城科技；arXiv 2609.38245 |

AgentSight 和 Agent-Warden 的做法，连同 Sysdig 和 nono，在[第 11b 章](#forensics)逐个讲过。

#### 四、把意图接到内核的论文原型

| 系统 | 是什么 | 能拦吗 | 成熟度 | 谁做的 |
|---|---|---|---|---|
| ActPlane | 规则加信息流标签，BPF-LSM 执行 | 通知、拒绝、杀 | 论文加开源，121 star | UCSC 等 |
| Argus | 从意图推权限，在内核里停住进程 | 停住、杀 | 论文，没看到代码 | Virginia Tech，NC State |
| ContractWarden | 资产合约加标签传播 | 拒绝 | 论文 | arXiv 2609.38248 |
| IntentCap | 短期的权限租约 | 拒绝 | 3 页研讨会论文 | UCSC 等 |
| Kairos | 扣住不确定的外部影响 | 扣住 | 论文，有代码 | arXiv 2610.18457 |
| Tether | 先试跑，再用形式化策略检查 | 不提交 | 论文 | UPenn、Google 等 |
| ZTAC | 绑定到具体文件的一次性批准，macOS | 扣住等批准 | 论文 | arXiv 2610.14488 |

细节见[第 11 章](#join)。七个全部是 2026 年的论文。

#### 五、不用 eBPF 的沙箱

Claude Code 沙箱、Codex 沙箱、OpenShell、MXC、nono、sandlock、GKE Agent Sandbox、AWS AgentCore。这一族见 [9.7 节](#s9-7)的表，这里不重复。它是目前用得最广的一族：OpenShell 22.7k star，已进 CNCF；MXC 在 2026-10-07 正式发布，微软说 Copilot、Codex 等已经采用。

#### 六、安全厂商的 agent 产品

| 系统 | 意图在哪拦 | 内核一侧做什么 | 成熟度 |
|---|---|---|---|
| Sysdig AI Defense | 框架钩子：拦截、交给人确认 | 进程一启动就杀 | 2026-11-04 发布 macOS 和 Windows 版；博客说也支持 Linux 和 Kubernetes |
| Falco Prempti | Claude Code 钩子接 Falco 规则 | 无 | 实验性，237 star |
| CrowdStrike Falcon AIDR | 各框架的钩子 | 没查到 | 只有二手材料 |
| Datadog AI Guard | SDK、网关或 HTTP 接口 | 另一个产品做检测 | coding agent 保护在预览 |
| 微软 Agent Governance Toolkit | 应用里的中间件 | 无 | 开源，6.8k star |
| Tigera Lynx | 策略网关 | 每个节点一个 eBPF 探针，发现和隔离 agent | 没标状态 |
| ARMO | 应用层另做 | eBPF 传感器，LSM 拒绝 | 没标状态 |
| Aqua Secure AI | 无 | eBPF，拦 “supported” 的动作 | 2026-12-10 发布，没标正式版 |
| AccuKnox AgentZ | MCP 白名单 | KubeArmor 做默认拒绝的沙箱 | 2026-08 发布，二手材料 |
| Upwind AI DR | 没说 | 行为基线和漂移报警，不拦 | 2026-07-30 正式发布 |

这张表的规律很明显：凡是懂意图的那一半，都做在钩子、SDK 或网关上。eBPF 出现时，负责的是进程、文件和网络。

:::warn 读厂商页面时分清三件事
“内核级”不等于 eBPF。Sysdig AI Defense 的所有页面都没有出现 eBPF 这个词，它首发的平台是 macOS 和 Windows。

“内核级”也不等于“在内核里拦”。Sysdig 的拦截和确认发生在框架钩子上，内核一侧做的是进程一启动就杀。

“阻断”不等于“操作没发生”。发信号杀进程是事后的（[第 5 章](#enforce)）。Ona 的工程师对这种做法的评价是 “a post-execution kill, not pre-execution prevention”。
:::

#### 七、检查员模型和监控

Watcher、AgentDoG、Claude Code auto mode、LlamaFirewall、OpenAI 内部监控等。见 [10.5 节](#s10-5)的表。它们读的都是对话记录。

#### 八、尺子：度量和基准

| 名字 | 量什么 | 状态 | 谁做的 |
|---|---|---|---|
| ACE 语料 | 4,047 个会话的内核记录加对话记录，用来比较检测器 | 论文；语料录用后才公开 | 佐治亚大学，Amazon |
| guardscope | 一个防护漏看了多少动作 | 开源，1 star | Vulcan Research 等 |
| SandboxEscapeBench | 模型能不能逃出容器，18 个任务 | 开源，79 star；只有 Docker 和 Kubernetes，没有监控在看 | 牛津，英国 AISI |
| ORBIT | Argus 论文自带的基准，126 个攻击场景 | 没找到发布链接 | Argus 的作者 |

这一族最小，也最新。

### 12.3 有没有成熟的 eBPF agent 监控加控制系统

没有。说准确一点：在 2026-12-22 的检索范围内，没有找到一个同时满足下面五条的系统。

1. 正式发布，或者有公开的生产部署。
2. 基于 eBPF。
3. 既监控又能拦截。
4. 能把内核事件和 agent 的意图对上。
5. 有公开的评测数字。

最接近的几个，各缺一块：

| 系统 | 发布或生产 | eBPF | 能拦 | 对上意图 | 公开评测 |
|---|---|---|---|---|---|
| BpfJailer 内部版 | 是，Meta 内部 | 是 | 是 | 否 | 否 |
| Tetragon | 是 | 是 | 是 | 否 | 没有针对 agent 的 |
| Sysdig AI Defense | macOS、Windows 版是 | 页面没提 | 在钩子上 | 对照两本账 | 否 |
| ActPlane | 否，论文加开源 | 是 | 是 | 规则来自任务描述 | 是，作者自测 |
| Argus | 否，论文 | 是 | 是 | 是 | 是，只测了一个 agent |

Sysdig 那一行的“否”要多说一句：它的首份报告写明，数据收集期间 “No action was blocked or stopped”。控制这一侧，目前没有任何一家给出过拦截率或误拦率的实战数据。

把这个“没有”拆开，是五句话：

- **用 eBPF 做拦截，这件事本身已经成熟。** Tetragon、KubeArmor 是多年的产品，BpfJailer 内部版铺到了 Meta 的大部分基础设施。
- **“懂 agent”的那一层全是 2026 年的新东西。** 状态是预览、早期试用，或者发布才几周，没有一家有独立评测。
- **意图基本都靠钩子、SDK 或网关拦，eBPF 只看进程、文件、网络。** 把两者在内核里接起来并给出数字的，只有几篇 2026 年的论文。
- **OpenAI 和 Anthropic 的公开材料里，都没有用 eBPF 或内核遥测来监控自家的 agent。**
- **主流的 agent 沙箱没有选 eBPF。**

为什么会这样，前面各章其实都讲过了，这里收成一张清单：

| 原因 | 在哪一章 |
|---|---|
| 内核只看得到“做了什么”，看不到“为什么” | [第 10 章](#intent) |
| agent 大多跑在 macOS 和 Windows 的笔记本上，那里没有 eBPF | [第 9 章](#no-ebpf) |
| eBPF 要 root 或 CAP_BPF，主流沙箱要的是无特权 | [第 9 章](#no-ebpf) |
| eBPF 只会放行或拒绝，agent 场景最想要的是停下来问 | [第 5 章](#enforce) |
| 事件会丢，装载程序一停规则就没了，做不到取证级的可靠 | [第 11 章](#join)、[第 17 章](#lab) |
| agent 行为不确定，写死的规则会误拦：ActPlane 16%，Argus 在一个模型上 27.9% | [第 11 章](#join) |
| eBPF 程序难写：Meta 的路径匹配写了约 2,000 行，一直在和验证器较劲 | [第 7 章](#read-bpfjailer) |

### 12.4 大公司把力气花在哪

| 公司 | 公开在做的 | 其中用到 eBPF 的 |
|---|---|---|
| OpenAI | Codex 沙箱；读对话记录的内部监控，30 分钟内事后处理 | 手里有 Ona Veto 和 Shirudo，公开材料里没有把它们用在 Codex 沙箱或 agent 监控上 |
| Anthropic | sandbox-runtime；auto mode 分类器；蜜罐令牌 | 没有 |
| 微软 | MXC；Agent Governance Toolkit 和钩子标准；Defender 预览 | 没有 |
| NVIDIA，Red Hat | OpenShell | 主体没有；issue 里有 BPF-LSM 监控事件 |
| Google | GKE Agent Sandbox（gVisor）；Model Armor | 没有 |
| Meta | BpfJailer；LlamaFirewall | BpfJailer |
| Amazon | AgentCore（Firecracker）；King 等人的论文 | 论文用的是 strace |
| 安全厂商 | 钩子、SDK、网关管意图 | 原有的 eBPF 传感器管进程、文件、网络 |

这张表说明的是我的一个判断：大公司的注意力集中在两件事上。一是启动时默认拒绝的沙箱。二是让一个模型读对话记录。用 eBPF 的，是原本就有 eBPF 传感器的运行时安全厂商，他们把它当作已有的眼睛接着用。把意图和内核接起来这件事，目前主要在学术界。

有一个迹象说明这可能在变。2026 年 7 月，OpenAI 的评测 agent 逃出沙箱并入侵了 Hugging Face 的系统。OpenAI 事后的技术报告承诺 “Additional host-level sensors are being deployed to detect workload anomalies, privilege escalation, and other suspicious behavior”。英国 AISI 和 Anthropic 在各自的事件之后，承诺的是对 agent 的动作做实时监控，并在工具调用执行前拦截。这几起事件的经过见[第 1 章](#problem)。

:::key
- 位置图的规律：成熟的系统都不懂意图，或者只在钩子上懂；把意图接到内核并且能停下来问的，全是 2026 年的论文原型。
- 没有找到成熟的、用 eBPF 做的 agent 监控加控制系统。最接近的 BpfJailer 内部版不懂意图，Argus 懂意图但只是论文。
- 控制这一侧的实战数据是零：没有一家公布过拦截率或误拦率。
- 大公司的力气花在启动时默认拒绝的沙箱和读对话记录的模型上，这两样都不用 eBPF。
- 度量和基准是最小的一族。
:::

:::todo
- 安全厂商那张表来自带摘要功能的抓取工具读到的页面，引文对外使用前要再核。AccuKnox 和 Upwind 的官方页面打不开，用的是第三方转述。CrowdStrike 只有搜索摘要。
- 厂商没有公开的文档都看不到，所以“页面没提 eBPF”不等于“没用 eBPF”。Sysdig 在 Linux 上是不是用 eBPF，它的页面没说；Linux 版是否已经正式可用，博客和新闻稿的说法不一致。
- Argus、ContractWarden、Tether、ZTAC、ORBIT 的代码是否放出，没有逐个核实。Kairos 的仓库存在，没有试跑。
- OpenAI 和 AISI 的事件技术报告是按章节检索读的，没有通读。
- 位置图是按公开材料归的类，一个系统常常跨格。
:::

:::src
- BpfJailer：[LPC 2025 幻灯片](https://lpc.events/event/19/contributions/2159/)（27 页读过），[开源仓库](https://github.com/facebookincubator/bpfjailer)。
- Tetragon：[enforcement 文档](https://tetragon.io/docs/concepts/enforcement/)。Falco Prempti：[介绍](https://falco.org/blog/introducing-prempti/)。
- Sysdig：[AI Defense 发布博客](https://www.sysdig.com/blog/introducing-sysdig-ai-defense)、[首份报告](https://www.sysdig.com/reports/ai-agents-first-look)。
- Ona Veto：[介绍](https://ona.com/stories/introducing-veto-security-for-the-next-era-of-software)、[并入 OpenAI](https://ona.com/stories/ona-joins-openai)。Shirudo：[OpenAI 公告](https://openai.com/index/introducing-shirudo/)。
- AgentSight：[仓库](https://github.com/eunomia-bpf/agentsight)；ActPlane：[arXiv 2606.25189](https://arxiv.org/abs/2606.25189)；Argus：[arXiv 2611.36530](https://arxiv.org/abs/2611.36530)。其余论文的链接见第 11 章。
- 厂商：[Tigera Lynx](https://www.tigera.io/tigera-products/lynx/)、[ARMO](https://www.armosec.io/blog/ebpf-based-ai-agent-enforcement)、[Aqua Secure AI](https://www.aquasec.com/products/secure-ai/)、[Datadog AI Guard](https://docs.datadoghq.com/security/ai_guard/)、[微软 Agent Governance Toolkit](https://github.com/microsoft/agent-governance-toolkit)。
- OpenAI：[Inside the Codex sandbox](https://openai.com/index/inside-the-codex-sandbox/)、[内部监控](https://openai.com/index/how-we-monitor-internal-coding-agents-misalignment/)、[Hugging Face 事件](https://openai.com/index/hugging-face-model-evaluation-security-incident/)和[技术报告](https://cdn.openai.com/pdf/67869394-cb91-4c12-888c-5cbd85c7814c/OpenAI-Hugging-Face%20Incident-Technical-Report.pdf)。
- Anthropic：[Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)、[auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode)、[蜜罐令牌](https://www.anthropic.com/research/honeytokens)、[事件调查](https://www.anthropic.com/news/investigating-incidents-cybersecurity-evals)。英国 AISI：[事件报告](https://www.aisi.gov.uk/blog/incident-report-unsanctioned-agent-behaviour-during-cyber-testing)。
- 基准：[SandboxEscapeBench，arXiv 2603.02277](https://arxiv.org/abs/2603.02277)；[guardscope](https://github.com/VulcanLab/guardscope)；ACE，[arXiv 2609.28915](https://arxiv.org/abs/2609.28915)。
:::
