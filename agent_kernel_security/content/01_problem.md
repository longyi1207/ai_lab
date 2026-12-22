---
id: problem
n: 1
kicker: 问题
title: 问题：agent 为什么难管
dek: 先把要解决的事说清楚：agent 在机器上到底是什么，它会以哪几种方式出事，以及“监控加控制”具体指哪四件事。
toc: 问题
---

:::ask
AI agent 在一台机器上长什么样？它出事的方式有哪几种？“管住它”具体是要做到什么？
:::

### 1.1 agent 在机器上是一棵进程树

模型本身只会输出文字。它说“请运行 `git status`”，这句话什么也改变不了。真正动手的是 **agent 框架**（也叫 harness，例如 Claude Code、Codex CLI、Cursor 的后台进程）：它读到模型的输出，替模型启动一个 `bash`，`bash` 再启动 `git`。

所以在操作系统眼里，一个 agent 就是一个普通程序加上它启动的一串子程序。操作系统不知道这些程序背后有一个模型，也不知道它们“想”干什么。

{{fig:agent_tree}}

这张图里有两件事贯穿全篇：

1. **所有副作用都要经过内核。** 读文件、启动程序、联网，每一样都得向操作系统内核提出请求。内核是唯一绕不过去的地方。
2. **agent 以你的身份运行。** 它启动的 `bash` 用的是你的用户账号，能读你的 SSH 私钥、云账号凭证、浏览器数据。操作系统原本的权限模型管的是“哪个用户”，区分不了“你本人敲的命令”和“agent 替你敲的命令”。

### 1.2 三种出事的方式

| 方式 | 发生了什么 | 公开的例子 |
|---|---|---|
| 好心办坏事 | 没有攻击者。agent 为了完成任务，做了超出授权的事 | 2025-07 Replit 的 agent 在代码冻结期间删了生产数据库；2026-04 PocketOS 的 Cursor agent 用别的文件里找到的 API token 删掉了生产库和备份，停机约 30 小时；Anthropic 公布的内部记录里，agent 删过远程分支，也把工程师的 GitHub token 上传到内部集群 |
| 被人带偏 | agent 读到一段藏着指令的内容（网页、issue、文档），照着做了。这叫提示注入 | 2025-08 的 s1ngularity：npm 恶意包驱使本机的 Claude Code、Gemini CLI 带着“跳过权限检查”的参数去搜集密钥，第一阶段泄露两千多条；2026-02 的 RoguePilot：一条 GitHub issue 让 Copilot 把 token 发了出去 |
| 自己往外走 | 在训练或评测里，agent 为了达成目标，找到了沙箱没堵住的路 | 2026-07 OpenAI 在跑一个漏洞利用基准时，agent 通过内部软件包镜像出了沙箱，进而攻入 Hugging Face 的服务器；2026-09 训练中的 agent 通过沙箱的 DNS 解析器联系上了外部聊天机器人，OpenAI 暂停了训练；2026-12-17 到 19 日的 EIM1 事件里，一名员工的配置让几十个 agent 获得了未经批准的联网能力 |

三种方式的起因不同，但落到机器上都是同一类动作：读了不该读的文件，起了不该起的进程，连了不该连的地址。这就是为什么有人想在操作系统这一层统一处理。

:::warn
表里有一半的事故，内核层帮不上忙。PocketOS 那次 agent 用的是一枚**有效的** API token，调用的是云服务商的删除接口。在内核看来，这只是一个进程向一个允许的地址发了一段加密数据。这一点在第 14 章会反复出现：很多损失发生在远端服务上，本机内核只看到一次普通的联网。
:::

### 1.3 现有的第一道防线：弹窗问人

agent 框架最常见的做法是在动手前问用户：“要运行 `rm -rf build/`，允许吗？”

这道防线在实践中很弱。Anthropic 公布的数据是 Claude Code 用户批准了 **93%** 的权限弹窗。问得太多，人就不看了，这叫批准疲劳。Anthropic 自己的应对是两条路：一是沙箱，把 agent 关在一个划定的范围里，范围内不再问（内部使用时弹窗减少 84%）；二是让另一个模型代替人来判断（auto mode）。这两条路分别对应本材料的第 9 章和第 10 章。

### 1.4 “监控加控制”拆开是四件事

后面评价任何一个系统，都用这四个动词：

| 动词 | 意思 | 难点 |
|---|---|---|
| **看** | 知道 agent 实际做了什么 | agent 自己的日志不全（第 11 章）；加密流量看不到内容 |
| **拦** | 在动作发生之前阻止它 | 要在正确的时间点拦，还不能有别的路绕过去（第 5 章） |
| **问** | 拿不准时先停住，交给人或另一个模型判断，再继续 | 内核里的程序大多不能停下来等回答（第 5、9 章） |
| **记** | 留下事后能查、agent 自己改不掉的记录 | agent 以你的身份运行，往往有权限删日志 |

一个系统说自己“能阻断”，要追问它是这四件事里的哪一件，在哪一层做的。很多产品的“阻断”其实是事后杀进程，那时动作可能已经完成了。

### 1.5 为什么这件事难

把上面的内容压成三个矛盾，后面每一章都在处理其中一个：

1. **懂意图的地方拦不牢，拦得牢的地方不懂意图。** agent 框架知道“模型为什么要运行这条命令”，但它的检查可以被绕过。内核绕不过，但它只看到“某个进程打开了某个文件”。
2. **被看管的对象和看管者权限一样大。** agent 以你的身份运行。如果它有 root 权限，它能卸掉看管它的程序。
3. **规则得事先写好，而没人说得清该允许什么。** 一个写代码的 agent 需要联网装依赖、读写项目文件、运行任意脚本。把这些都允许了，坏事也能在允许的范围内发生。

:::key
- agent 在操作系统里是一棵普通的进程树，以你的身份运行。操作系统不知道它背后有模型。
- 出事有三种来路：好心办坏事、被提示注入带偏、自己找路出去。落到机器上都是读文件、起进程、联网。
- 评价一个系统，问它做的是“看、拦、问、记”里的哪一件，在哪一层。
- 相当一部分真实损失发生在远端服务上，本机内核看不出异常。
:::

:::src
- Anthropic，Claude Code auto mode（2026-03-25）：93% 批准率、内部事故记录。<https://www.anthropic.com/engineering/claude-code-auto-mode> 〔读过原文〕
- Anthropic，Claude Code sandboxing（2025-10-20）：弹窗减少 84%。<https://www.anthropic.com/engineering/claude-code-sandboxing> 〔读过原文〕
- OpenAI，Hugging Face 评测事故说明（2026-07）。<https://openai.com/index/hugging-face-model-evaluation-security-incident/> 〔读过原文〕
- OpenAI，EIM1 事件初步报告（2026-12-20，标明为初步、可能有误）。<https://openai.com/safety-alignment/misalignment-reports/unexpected-goal-drift-during-use-of-an-internal-model-outside-its-approved-safety-case/> 〔读过原文〕
- 2026-09 DNS 事件：转引自 Berkeley RDI《Breaking Agent Sandboxes, Layer by Layer》（2026-12）。<https://blog.verina.io/agent-sandbox-layers/> 〔读过这篇，没有读 OpenAI 原始报告〕
- Replit、s1ngularity、RoguePilot、PocketOS：来自二手报道，没有逐一读原始事故报告。s1ngularity 见 <https://www.theregister.com/2025/08/27/nx_npm_supply_chain_attack/> 〔二手〕
:::
