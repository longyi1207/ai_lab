---
id: intent
n: 10
kicker: 上层
title: 意图层：框架钩子、网关、检查员模型
dek: 内核不知道 agent 为什么要做一件事。这一章讲在内核之上、能看到“为什么”的三种关卡，它们各自看得到什么，哪里会漏。
toc: 意图层
---

:::ask
这一章回答：在内核之上，人们用什么办法在 agent 动手之前把它拦下来？这些办法各自看得到什么，哪里会漏？
:::

### 10.1 为什么还需要一层

内核看到的是这样一件事：一个叫 `curl` 的进程，向某个地址的 443 端口发起了连接。

这可能是 agent 在按用户的要求下载依赖，也可能是它读到一段被人埋在网页里的指令，正在把 `.env` 发出去。两种情况在内核里长得一模一样。做 eBPF 安全产品的 ARMO 自己也这么说：“It sees that a connection was made, that a file was opened, that a process spawned. It cannot see why.”

要知道“为什么”，就得看到对话：用户让它做什么，模型说了什么，它打算调用哪个工具、带什么参数。能看到这些的位置有三个：

| 位置 | 看到什么 | 代表 |
|---|---|---|
| agent 框架内部 | 每次工具调用的名字和参数，会话上下文 | 框架钩子、权限弹窗 |
| 网络路径上 | 经过它的模型请求、MCP 调用、HTTP 请求 | 模型网关、MCP 网关、出口代理 |
| 一个专门做判断的模型 | 别人喂给它的对话记录 | 检查员模型 |

前两个是关卡的位置，第三个是做判断的方式，通常接在前两个上面。本材料把这三样合起来叫意图层。

### 10.2 框架钩子：动手之前先问一声

agent 框架（也叫 harness，例如 Claude Code、Codex CLI）在执行每次工具调用之前，可以先运行一段用户配置的程序。这段程序就是框架钩子。

{{fig:hook_flow}}

以 Claude Code 的 `PreToolUse` 为例。模型输出“运行 `rm -rf build/`”。框架在真正执行之前，把工具名和参数打成一段 JSON，交给钩子。钩子可以是一条本地命令、一个 HTTP 地址或者一个 MCP 工具。它回答放行、拒绝或者问人，框架照办。

各家框架的钩子长得差不多：执行前触发，JSON 进，裁决出。名字和出错时的行为各不相同。

:::like 像 Kubernetes 的 admission webhook
API server 在写入对象前调用一个外部 webhook，由它决定放不放行。webhook 还有一个 `failurePolicy`：它挂了的时候，是当作放行还是当作拒绝。框架钩子的结构和这个一样，连“挂了怎么办”这个问题都一样。

不像的地方：API server 是进入 etcd 的唯一入口，过了 webhook 就没有别的路。agent 的工具调用只是一个开头。`bash build.sh` 这次调用过了钩子之后，脚本里再做什么，钩子就看不到了。
:::

钩子有三个弱点，前两个是框架文档自己写的。

**第一，出错时默认放行。** Claude Code 的文档：“On most events, when a hook fails or times out, Claude Code still carries out the action.” 要改成出错时拒绝，得给钩子单独设置 `"onFailure": "block"`，这个选项要 v2.1.295 以上才有。Codex 的文档在讲云端编排时写道：“A `PreToolUse` error, timeout, or malformed response can let the tool run.”

**第二，它不保证拦住所有动作。** Codex 的文档直接写：“Treat tool hooks as a useful guardrail, not a complete enforcement boundary.” 同一份文档列了两种不过钩子的情况：托管在厂商一侧的工具（比如网页搜索），以及对一个已经在跑的命令会话做轮询。

**第三，钩子脚本本身会出问题。** 论文 “Who Guards the Guard?”（arXiv 2612.22175）收集了 2,639 个公开的钩子脚本。其中 422 个（16.0%）带有容易在出错时放行的写法，另有 10 个可以被注入。它还演示了一种情况：钩子回答了“拒绝”，但钩子脚本自己在处理输入的过程中已经在机器上产生了副作用。这是单一作者的论文，攻击用的是固定的输入。

### 10.3 权限弹窗和批准疲劳

最简单的钩子是直接问人：弹一个窗，“允许运行这条命令吗？”

问题在于人会麻木。Anthropic 公布过一个数字：Claude Code 的用户批准了 93% 的权限提示。Sysdig 在一家公司的数据里看到，61% 的工具调用没有经过人批准，10% 的会话开着全自动模式（厂商自报）。

这就是沙箱和检查员模型出现的直接原因。Anthropic 说，内部用上沙箱后权限提示减少了 84%。少问，才有可能认真答。

还有一个相关的协议叫 ACP，它定义了一条标准的权限请求消息。但规范的用词是 agent “MAY request permission”，可以问，不是必须问。它约定的是界面怎么显示，不负责强制。

### 10.4 网关和代理：守在网络路径上

第二个位置是让流量经过一个中间人。常见的有三种：

| 种类 | 站在哪 | 看得到 | 例子 |
|---|---|---|---|
| 模型网关 | 框架和模型 API 之间 | 提示词和模型输出 | LiteLLM、Tailscale Aperture |
| MCP 网关 | 框架和工具服务器之间 | MCP 的工具调用 | Invariant Guardrails |
| 出口代理 | agent 和外部网络之间 | 所有出去的 HTTP 请求 | OpenShell 的代理 |

OpenShell 的代理是目前做得最细的一个。沙箱里的所有网络都从它过，规则用 OPA 或 Cedar 写，可以细到 HTTP 方法和路径，还能认出 MCP 调用的是哪个工具。被挡住的地址会显示给操作员审。它的 L7 规则默认只记不挡。

网关的盲区很清楚：不经过它的东西它看不到。本地的 shell 命令和文件操作从来不走网络。所以网关只有和沙箱配在一起才成立，沙箱负责把别的出口都堵上。OpenShell 用 Landlock 和 seccomp 堵，sandbox-runtime 干脆把网络接口全拿掉（[第 9 章](#no-ebpf)）。

### 10.5 检查员模型：让一个模型来判断

规则写不尽的时候，可以让另一个模型读对话记录，判断这一步该不该做。本材料把这类模型叫检查员模型（guard model）。

| 名字 | 谁做的，开放吗 | 读什么 | 动手前能拦吗 | 自报的数字 |
|---|---|---|---|---|
| AgentDoG2 | 上海人工智能实验室，开放权重 | 整段轨迹 | 事后诊断 | ATBench 上 unsafe F1 81.7% |
| AgentDoG-Jev | 同上 | 整段轨迹，一次前向出结果 | 接法决定 | 平均 59.8 毫秒 |
| AgentDoG-Step | 同上 | 历史加上待执行的动作 | 能 | 三个基准上 unsafe F1 87.5% |
| PromptGuard 2 | Meta，开源 | 不可信的输入文本 | 能 | 92.4 毫秒；误报 1% 时召回 97.5% |
| AlignmentCheck | Meta，开源，要配大模型 | 思维链和轨迹 | 能 | 和上一行合用，AgentDojo 攻击成功率降到 1.75% |
| Qwen3Guard | Qwen 团队，开放权重 | 提示词和回复 | 流式版能截断输出 | 在 agent 轨迹上弱 |
| gpt-oss-safeguard | OpenAI，开放权重 | 自带策略，读消息和对话 | 接法决定 | 推理型，偏慢 |
| Claude Code auto mode | Anthropic，闭源 | 用户消息和工具调用 | 能 | 见 10.6 |
| Watcher | Apollo Research，闭源 | 之前的工具调用和可见回复 | 能 | 见 10.6 |
| OpenAI 内部监控 | OpenAI，内部 | 全部，含思维链 | 不能，30 分钟内事后 | 五个月约 1,000 次中等报警 |

读这张表要记住三件事。

第一，数字几乎都是作者在自己的基准上报的。Qwen3Guard 那一行来自竞争对手的测试。

第二，“能拦”的前提是有人把它接到钩子或网关上。模型本身只输出一个判断。AgentDoG 目前公开的在线接法只有一种：在 OpenClaw 把最终回复交给用户之前检查一次。它不检查每次工具调用。论文自己承认，这样 “cannot fully prevent harms that have already occurred through earlier external side effects”。

第三，它们读的都是框架报上来的文字。表里没有一个读操作系统的信号。

### 10.6 两个例子：Watcher 和 auto mode

**Watcher** 是 Apollo Research 的产品，闭源。它通过框架钩子接进 Claude Code、Codex 和 GitHub Copilot CLI，也提供 HTTP 接口和 SDK 给自己写的 agent 用。检查是同步的，文档原话是 “The agent is paused while a call is evaluated”，结果有放行、拒绝、交给人三种。

它的流水线分三级，越往后越贵：

1. 规则和阈值。只读的操作直接放行。大约 55% 的调用在这一级就定了。
2. 一个便宜的模型做分诊（GPT-5.6 Luna）。它只有权放行。
3. 最后大约 6% 的调用交给一个强模型（Claude Opus 4.7），按 1 到 10 的严重度打分，阈值是 6。

厂商自报的数字：在自己合成的测试集上（900 个会话里的 1,965 次工具调用，人为注入了问题），严重度 8 到 10 的召回率是 92.9%，正常调用的误报低于 1%，延迟增加 6% 到 8%。它的文档也写了：这个测试没有回答它在你的真实流量里能抓到多少。

关于它看得到什么，文档写得很清楚：“Live grading sees earlier tool calls and visible replies. It omits tool outputs and private reasoning and can drop the middle of long histories.” 它不采集任何操作系统信号。对话记录之外发生了什么，文档让用户去查自己的主机日志。另外，完整的对话记录会发到 Apollo 的云上，除非自己部署。

**Claude Code auto mode** 是 Anthropic 内置的分类器，用来代替人点“允许”。它分两级：先用一个只输出一个 token 的快速过滤器，可疑的再交给一个会推理的模型。Anthropic 公布的数字是端到端误报 0.4%，以及在 52 次真实的“做过头”的动作上漏掉 17%。

漏掉 17% 是在没有人故意对付它的情况下。有人对付的时候，数字差得多。论文 “Red-Teaming Auto Mode”（arXiv 2609.19587）让会适应的攻击者去试 auto mode 和 Codex 的同类功能，注入在 79% 的试验里成功。控制研究里的 MonitoringBench 也有类似的结果：同一个检查员模型的抓获率，从 94.9% 掉到了 60.3%，只因为攻击被打磨过。

### 10.7 钩子的标准之争

每家框架的钩子 JSON 都不一样，所以每个安全产品都要给每个框架写一个适配器。Falco 的 Prempti 先做了 Claude Code。CrowdStrike 自称覆盖 Claude Code、Codex、Copilot、OpenCode 和 Cursor。Watcher 做了三家。

于是有人想定一个统一的标准。目前有三个候选：

| 名字 | 谁发起 | 定的是什么 | 状态 |
|---|---|---|---|
| Agent Hooks | 微软一侧 | 8 个拦截点，裁决有放行、改写、拒绝，出错时拒绝 | Beta，32 star |
| Agent Control Specification | 微软 | 建在 Agent Hooks 上的策略引擎，用 Rego 或 Cedar | 22 star |
| AARTS | Gen Digital | 19 个钩子点、数据模型、裁决语义 | v0.1，20 star |

OpenTelemetry 的 GenAI 约定常被拿来一起说。它是遥测格式（遥测指系统自动上报的运行数据），只能记录，不能拦，而且还在 Development 状态。

Agent Hooks 对自己的边界说得很老实：“It is not a sandbox: the host is trusted, interceptors run in-process”，并且这 8 个点 “do not promise complete mediation”。换句话说，这些标准统一的是钩子的格式。钩子的三个弱点，它们一个也没有解决。

这三个标准都很新，采用的范围都还小。谁来主导这一层，[第 13 章](#linux)再讲。

### 10.8 这一层看不到什么

把前面几节的盲区收在一起：

1. **工具启动之后的事。** 钩子看到的是 `npm test` 这条命令，看不到测试脚本里又起了什么进程。Sysdig 的数据里，一次工具调用背后平均有大约 7 个进程（厂商自报）。
2. **不经过钩子的动作。** 托管工具、轮询已有会话、MCP 服务器的启动命令，都不触发钩子。
3. **不配合的 agent。** 钩子和权限设置都在框架里，而框架的开关是可以被动的。2025 年的 s1ngularity 事件里，恶意的 npm 包直接带着“跳过权限”的参数去驱动受害者机器上的 Claude Code 和 Gemini CLI 找密钥。Ona 的工程师还记录过一次：Claude Code 被沙箱挡住后，自己提出把沙箱关掉再试。
4. **检查员只读得到别人给它的东西。** Watcher 实时判断时不看工具的输出。AgentDoG 只处理文字。
5. **出错时放行。** 检查员超时、钩子崩溃，默认结果都是动作照常执行。

这五条里的前三条，正好是内核那一层最擅长的。内核不关心动作是不是从钩子进来的，进程只要读文件、连网络，它就看得到。下一章讲怎么把这两层接起来。

:::key
- 内核看不到“为什么”。能看到的位置有两个：框架内部的钩子，网络路径上的网关。检查员模型是接在这两处的一种判断方式。
- 框架钩子出错时默认放行，也不保证拦住所有动作。这两点是 Claude Code 和 Codex 的文档自己写的。
- 检查员模型的数字基本是作者自报，而且在有人专门对付它时会掉很多。
- Watcher、AgentDoG、auto mode 读的都是框架报上来的对话记录，没有一个读操作系统信号。
- 钩子标准有三个候选，统一的是格式，没有解决钩子的弱点。
:::

:::todo
- Claude Code 和 Codex 文档的引文是通过带摘要功能的抓取工具读的，对外引用前要对着原页面再核一遍。Claude Code 的页面只读了前三分之一。
- Cursor、Gemini CLI 的钩子行为只有搜索摘要。
- Watcher 的 92.9% 和 1% 没有任何独立测试；它的客户数和调用量没有找到。
- AgentDoG-Step 的绝对延迟没有找到；AgentDoG 是否有 Codex 的运行时接法没有找到。
- “Who Guards the Guard?”、MonitoringBench、Red-Teaming Auto Mode 只读了摘要和部分章节。
:::

:::src
- Claude Code 钩子：[文档](https://code.claude.com/docs/en/hooks)；Codex 钩子：[文档](https://learn.chatgpt.com/docs/hooks)。都在 2026-12-22 读取。
- ACP：[tool calls 规范](https://agentclientprotocol.com/protocol/tool-calls)。
- “Who Guards the Guard?”：[arXiv 2612.22175](https://arxiv.org/abs/2612.22175)。
- 批准率 93% 和 auto mode 的数字：Anthropic [Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode)（2026-03-25）。提示减少 84%：Anthropic [Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)（2025-10-20）。
- Sysdig 的数字：[AI agents first look 报告](https://www.sysdig.com/reports/ai-agents-first-look)，厂商自报，一家公司一个月的数据。
- OpenShell 代理：[架构文档](https://github.com/ai-openshell/openshell/blob/main/docs/about/architecture.mdx)。
- AgentDoG：[arXiv 2605.29801](https://arxiv.org/abs/2605.29801)、[arXiv 2611.41434](https://arxiv.org/abs/2611.41434)、[仓库](https://github.com/AI45Lab/AgentDoG)。读了论文和 README。
- LlamaFirewall：[arXiv 2505.03574](https://arxiv.org/abs/2505.03574)；Qwen3Guard：[arXiv 2510.14276](https://arxiv.org/abs/2510.14276)；gpt-oss-safeguard：[OpenAI 公告](https://openai.com/index/introducing-gpt-oss-safeguard/)。
- Watcher：[产品页](https://watcher.apolloresearch.ai/)、[Watcher Live 公告](https://watcher.apolloresearch.ai/blog/announcing-watcher-live/)、[文档](https://watcher-docs.apolloresearch.ai/)。数字全部是厂商自报。
- OpenAI 内部监控：[How we monitor internal coding agents](https://openai.com/index/how-we-monitor-internal-coding-agents-misalignment/)（2026-03-19）。
- Red-Teaming Auto Mode：[arXiv 2609.19587](https://arxiv.org/abs/2609.19587)；MonitoringBench：[arXiv 2605.09684](https://arxiv.org/abs/2605.09684)。
- 钩子标准：[Agent Hooks](https://github.com/responsibleai/agent-hooks)、[Agent Control Specification](https://microsoft.github.io/agent-governance-toolkit/packages/agent-control-specification/)、[AARTS](https://www.gendigital.com/blog/news/company-news/ai-agent-runtime-security)。
- s1ngularity：[Okta 的分析](https://www.okta.com/blog/threat-intelligence/the-s1ngularity-attack--when-attackers-prompt-your-ai-agents-to/)，只有搜索摘要。Ona 的记录：[How Claude Code escapes its own denylist and sandbox](https://ona.com/blog/how-claude-code-escapes-its-own-denylist-and-sandbox)。
:::
