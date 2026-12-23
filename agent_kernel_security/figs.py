"""SVG figures for the agent-kernel-security deck.

Each figure is a function returning an HTML string. Colours come from the page's CSS variables,
so figures follow light and dark themes. `Fig` warns at build time when a label looks wider than its box.
"""
import html as _h

FONT = "ui-monospace,'SF Mono',Menlo,'PingFang SC','Hiragino Sans GB',monospace"
SIZES = {"t": 12.5, "s": 11, "h": 12, "ly": 10, "acc": 11, "big": 14}
STYLE = f"""<style>
.t{{font:600 12.5px {FONT};fill:var(--ink)}}
.s{{font:11px {FONT};fill:var(--ink-dim)}}
.h{{font:600 12px {FONT};fill:var(--accent)}}
.ly{{font:600 10px {FONT};fill:var(--ink-faint)}}
.acc{{font:600 11px {FONT};fill:var(--accent)}}
.big{{font:600 14px {FONT};fill:var(--ink)}}
.box{{fill:var(--bg);stroke:var(--ink-faint);stroke-opacity:.55;stroke-width:1}}
.hi{{fill:var(--bg);stroke:var(--accent);stroke-width:1.5}}
.dim{{fill:none;stroke:var(--ink-faint);stroke-opacity:.6;stroke-dasharray:4 3}}
.band{{fill:var(--ink-faint);fill-opacity:.10;stroke:none}}
.arr{{stroke:var(--ink-faint);stroke-width:1.2;fill:none;marker-end:url(#ah)}}
.arrhi{{stroke:var(--accent);stroke-width:1.4;fill:none;marker-end:url(#ahi)}}
.arrd{{stroke:var(--ink-faint);stroke-width:1.1;fill:none;stroke-dasharray:4 3;marker-end:url(#ah)}}
.ln{{stroke:var(--ink-faint);stroke-opacity:.6;stroke-width:1;fill:none}}
.lnd{{stroke:var(--ink-faint);stroke-opacity:.6;stroke-width:1;fill:none;stroke-dasharray:3 3}}
</style>
<defs>
<marker id="ah" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" style="fill:var(--ink-faint)"/></marker>
<marker id="ahi" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" style="fill:var(--accent)"/></marker>
</defs>"""

WARNINGS = []


def est(s, size):
    """Rough rendered width: CJK glyphs are about one em, ASCII about 0.61 em in a monospace face."""
    return sum(size * (1.0 if ord(c) > 0x2E7F else 0.61) for c in s)


class Fig:
    def __init__(self, name, h, title=None, sub=None, w=720):
        self.name, self.w, self.h, self.o = name, w, h, []
        if title:
            self.text(24, 22, title, "h")
        if sub:
            self.text(24, 38, sub, "s")

    def text(self, x, y, s, c="s", anchor=None, maxw=None):
        if maxw is not None and est(s, SIZES.get(c, 11)) > maxw + 1:
            WARNINGS.append(f"{self.name}: '{s}' is about {est(s, SIZES.get(c, 11)):.0f}px, box allows {maxw:.0f}px")
        a = f' text-anchor="{anchor}"' if anchor else ""
        self.o.append(f'<text x="{x}" y="{y}" class="{c}"{a}>{_h.escape(s)}</text>')

    def box(self, x, y, w, h, title=None, lines=(), c="box", center=False, tc="t"):
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" class="{c}"/>')
        tx, anchor = (x + w / 2, "middle") if center else (x + 11, None)
        ty = y + 19
        if title:
            self.text(tx, ty, title, tc, anchor, maxw=w - 16)
            ty += 17
        for ln in lines:
            self.text(tx, ty, ln, "s", anchor, maxw=w - 16)
            ty += 15

    def band(self, x, y, w, h):
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" class="band"/>')

    def arrow(self, x1, y1, x2, y2, c="arr", label=None, dx=0, dy=-6, lc="ly", anchor="middle"):
        self.o.append(f'<path d="M{x1} {y1} L{x2} {y2}" class="{c}"/>')
        if label:
            self.text((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, label, lc, anchor)

    def poly(self, pts, c="arr"):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.o.append(f'<path d="{d}" class="{c}"/>')

    def line(self, x1, y1, x2, y2, c="ln"):
        self.o.append(f'<path d="M{x1} {y1} L{x2} {y2}" class="{c}"/>')

    def html(self, cap=None):
        body = "".join(self.o)
        capn = f'<p class="cap">{cap}</p>' if cap else ""
        return (f'<div class="svg-fig"><svg viewBox="0 0 {self.w} {self.h}" xmlns="http://www.w3.org/2000/svg" '
                f'role="img">{STYLE}{body}</svg>{capn}</div>')


# ---------------------------------------------------------------- §1

def agent_tree():
    f = Fig("agent_tree", 300, "一个 AI agent 在机器上的样子：一棵进程树，所有副作用都要经过内核")
    f.box(24, 52, 150, 62, "模型（在云上）", ["只会输出文字：", "“请运行 git status”"], c="dim")
    f.box(24, 150, 150, 78, "agent 框架进程", ["例：claude、codex", "把模型的文字", "变成真正的动作"], c="hi")
    f.arrow(99, 114, 99, 148, label="工具调用", dx=34, dy=4)
    f.box(230, 60, 120, 44, "bash", ["框架启动的子进程"])
    f.box(230, 126, 120, 44, "git / npm", ["bash 启动的"])
    f.box(230, 192, 120, 44, "python 脚本", ["agent 自己写的"])
    f.arrow(174, 176, 228, 86)
    f.arrow(174, 186, 228, 148)
    f.arrow(174, 198, 228, 212)
    f.band(402, 46, 106, 208)
    f.text(455, 66, "内核", "t", "middle")
    f.text(455, 84, "每次读文件、", "s", "middle")
    f.text(455, 99, "起进程、联网", "s", "middle")
    f.text(455, 114, "都要经过这里", "s", "middle")
    f.text(455, 150, "系统调用", "acc", "middle")
    f.text(455, 166, "open()", "s", "middle")
    f.text(455, 181, "execve()", "s", "middle")
    f.text(455, 196, "connect()", "s", "middle")
    for y in (82, 148, 214):
        f.arrow(350, y, 400, y)
    f.box(560, 52, 136, 50, "文件", ["代码、~/.ssh、.env"])
    f.box(560, 126, 136, 50, "别的进程", ["数据库、浏览器"])
    f.box(560, 200, 136, 50, "网络", ["GitHub、云 API"])
    for y in (77, 151, 225):
        f.arrow(508, y, 558, y)
    f.text(24, 282, "要点：模型只产生文字。真正动手的是框架和它启动的那一串进程，它们在操作系统眼里和普通程序没有区别。", "s")
    return f.html("“监控 agent”在操作系统这一层的意思，就是盯住这棵进程树发出的系统调用。")


# ---------------------------------------------------------------- §2

def six_layers():
    f = Fig("six_layers", 372, "一次动作从上到下穿过的几层：每层都能设关卡，但看到的东西不一样")
    rows = [
        ("模型厂商（API 一侧）", "看到：提示词、模型输出、工具调用请求", "例：厂商自己的分类器和事后审查", False),
        ("agent 框架的钩子", "看到：工具名、参数、会话上下文", "例：Claude Code hooks、Watcher、Sysdig、AgentDoG", False),
        ("网关和代理", "看到：经过它的网络请求和 MCP 调用", "例：OpenShell 的代理、MCP 网关", False),
        ("操作系统内核", "看到：进程、文件、网络连接（真实发生的）", "例：eBPF/LSM、Landlock、seccomp、Seatbelt", True),
        ("虚拟机边界", "看到：进出虚拟机的磁盘和网络", "例：Firecracker、gVisor", False),
    ]
    y = 44
    for title, see, eg, hi in rows:
        f.box(120, y, 480, 56, title, [see, eg], c="hi" if hi else "box")
        y += 62
    f.arrow(60, 60, 60, 340, c="arrhi")
    f.text(60, 50, "越往上", "acc", "middle")
    f.text(40, 190, "越懂", "s", "middle")
    f.text(40, 205, "“为什么”", "s", "middle")
    f.arrow(660, 340, 660, 60, c="arr")
    f.text(660, 356, "越往下", "ly", "middle")
    f.text(672, 190, "越难", "s", "middle")
    f.text(672, 205, "被绕过", "s", "middle")
    f.text(60, 356, "越容易被绕过", "ly", "middle")
    f.text(660, 50, "越不懂意图", "ly", "middle")
    return f.html("整份材料的主线：上层懂意图但可以被绕过，下层绕不过但不懂意图。没有哪一层两样都有，所以问题变成“怎么把两层接起来”。")


# ---------------------------------------------------------------- §3

def open_journey():
    f = Fig("open_journey", 330, "一次 open(\"/home/me/.ssh/id_rsa\") 的旅程，以及各种机制站在哪一站")
    f.text(24, 62, "用户态", "ly")
    f.text(24, 172, "内核态", "ly")
    f.line(24, 108, 696, 108, "lnd")
    f.box(80, 44, 130, 48, "程序调用 open()", ["参数：路径字符串"])
    f.box(80, 130, 130, 60, "① 系统调用入口", ["只有调用号和", "几个整数参数"])
    f.box(250, 130, 130, 60, "② 解析路径", ["跟着目录、链接、", "挂载点找到文件"])
    f.box(420, 130, 130, 60, "③ 安全检查点", ["LSM 钩子：", "“允许打开吗？”"], c="hi")
    f.box(590, 130, 106, 60, "④ 真正打开", ["返回文件", "描述符"])
    f.arrow(145, 92, 145, 128)
    f.arrow(210, 160, 248, 160)
    f.arrow(380, 160, 418, 160)
    f.arrow(550, 160, 588, 160)
    f.poly([(643, 130), (643, 68), (212, 68)])
    f.text(430, 62, "返回结果（成功，或者错误码）", "ly", "middle")
    f.text(145, 218, "seccomp", "acc", "middle")
    f.text(145, 234, "只看得到数字，", "s", "middle")
    f.text(145, 249, "读不了路径内容", "s", "middle")
    f.text(145, 272, "tracepoint / kprobe", "acc", "middle")
    f.text(145, 288, "能读路径，但读的是", "s", "middle")
    f.text(145, 303, "程序还能改的那份", "s", "middle")
    f.text(485, 218, "BPF-LSM、Landlock", "acc", "middle")
    f.text(485, 234, "看到的是内核已经认定", "s", "middle")
    f.text(485, 249, "的那个文件，能直接拒绝", "s", "middle")
    f.text(643, 218, "fexit / kretprobe", "acc", "middle")
    f.text(643, 234, "事后才看到，", "s", "middle")
    f.text(643, 249, "拦不住了", "s", "middle")
    return f.html("同一次 open()，在不同站点看到的信息不一样。越靠后，看到的越接近“真正会发生的事”，也越难被骗。")


def userspace_kernel():
    f = Fig("userspace_kernel", 210, "用户态和内核态：程序想碰任何外部东西，都得“请内核代办”")
    f.box(24, 44, 672, 60, None, c="dim")
    f.text(36, 62, "用户态：普通程序在这里跑。它只能算数、改自己的内存。", "t")
    f.box(60, 72, 110, 24, "agent 框架", center=True, tc="s")
    f.box(190, 72, 110, 24, "bash", center=True, tc="s")
    f.box(320, 72, 110, 24, "git", center=True, tc="s")
    f.box(450, 72, 110, 24, "curl", center=True, tc="s")
    f.band(24, 132, 672, 60)
    f.text(36, 152, "内核态：操作系统核心。管文件、进程、网络、内存，权限最高。", "t")
    f.text(36, 174, "eBPF 程序、LSM 钩子、seccomp 过滤器都在这一层运行。", "s")
    for x in (115, 245, 375, 505):
        f.arrow(x, 96, x, 130)
    f.text(600, 120, "↑ 系统调用", "acc", "middle")
    return f.html("类比：用户态程序像业务服务，内核像数据库或 API server。业务服务不能直接改磁盘，只能发请求；请求过不过，内核说了算。")


# ---------------------------------------------------------------- §4

def ebpf_lifecycle():
    f = Fig("ebpf_lifecycle", 300, "一段 eBPF 程序从写出来到在内核里跑起来")
    xs = [24, 142, 260, 378, 496, 614]
    items = [
        ("① 写", ["一小段 C", "函数"]),
        ("② 编译", ["clang 编成", "BPF 字节码"]),
        ("③ 装入", ["bpf() 系统调", "用，要特权"]),
        ("④ 验证", ["验证器逐条", "检查，不过", "就拒绝"]),
        ("⑤ 翻译", ["JIT 变成", "机器码"]),
        ("⑥ 挂上", ["挂到一个", "内核事件上"]),
    ]
    for i, (x, (t, ls)) in enumerate(zip(xs, items)):
        f.box(x, 48, 96, 78, t, ls, c="hi" if i == 3 else "box")
        if i < 5:
            f.arrow(x + 96, 87, xs[i + 1] - 2, 87)
    f.text(24, 152, "用户态", "ly")
    f.text(378, 152, "内核态", "ly")
    f.line(366, 44, 366, 140, "lnd")
    f.band(24, 170, 672, 108)
    f.text(36, 190, "运行时：事件一发生（比如有进程要打开文件），内核就调用这段程序", "t")
    f.box(40, 204, 190, 60, "eBPF 程序", ["读事件的参数，查 map，", "决定放行或拒绝"], c="hi")
    f.box(270, 204, 170, 60, "map", ["内核里的键值表，", "两边都能读写"])
    f.box(480, 204, 200, 60, "ring buffer", ["内核到用户态的队列，", "用来送事件记录"])
    f.arrow(230, 226, 268, 226)
    f.arrow(268, 244, 232, 244)
    f.poly([(135, 264), (135, 272), (580, 272), (580, 266)])
    return f.html("验证器是关键一步：它要在装入前证明这段程序一定会结束、不会乱读内存。很多看起来奇怪的写法，都是为了让验证器放行。")


def three_ways_to_stop():
    f = Fig("three_ways", 318, "“拦住”有三种，时间点不同，效果也不同")
    f.line(60, 92, 690, 92)
    f.text(60, 60, "时间 →", "ly")
    for x, lab in ((150, "进程发起操作"), (330, "内核安全检查点"), (500, "操作真正执行"), (640, "操作完成")):
        f.line(x, 84, x, 100)
        f.text(x, 76, lab, "s", "middle")
    f.box(250, 116, 164, 64, "① 检查点返回错误", ["BPF-LSM 返回 -EPERM", "操作根本没发生"], c="hi")
    f.arrow(330, 116, 330, 102, c="arrhi")
    f.box(60, 116, 172, 64, "② 改写返回值", ["函数一进门就让它", "直接失败返回"])
    f.arrow(150, 116, 150, 102)
    f.box(440, 116, 250, 64, "③ 发信号杀进程", ["进程会被杀掉，", "但这次操作可能已经做完"])
    f.arrow(560, 116, 560, 102)
    f.band(60, 204, 630, 96)
    f.text(74, 224, "④ 先停住，问了再说（agent 场景最想要的）", "t")
    f.text(74, 244, "eBPF 自己做不到：非睡眠的 eBPF 程序不能停下来等用户态回答。", "s")
    f.text(74, 262, "已有的办法：seccomp 用户通知、fanotify 权限事件，或 Argus 论文的“停进程 + 重跑系统调用”。", "s")
    f.text(74, 280, "详见 5.4 节。", "s")
    return f.html("只有 ① 是干净的“事前拒绝”。③ 常被宣传成“阻断”，但 Tetragon 自己的文档说它不保证操作没完成。")


def argus_hold():
    f = Fig("argus_hold", 330, "Argus 的做法：让 eBPF“假装”能暂停（论文原型）")
    lanes = [(110, "agent 的进程"), (330, "内核（LSM 钩子里的 eBPF）"), (580, "用户态守护进程")]
    for x, lab in lanes:
        f.text(x, 52, lab, "t", "middle")
        f.line(x, 60, x, 312, "lnd")
    steps = [
        (78, 110, 330, "① 发起敏感操作（例如 connect）", "arr"),
        (112, 330, 580, "② 这次操作没有授权：记一条事件", "arr"),
        (146, 330, 110, "③ 给进程发 SIGSTOP，并返回“请重来”", "arrhi"),
        (196, 580, 580, "④ 守护进程判断（可以问模型或人）", None),
        (230, 580, 330, "⑤ 允许：往 map 里写一条授权", "arr"),
        (264, 580, 110, "⑥ 发 SIGCONT，进程醒来", "arrhi"),
        (298, 110, 330, "⑦ 内核自动重跑同一个系统调用，这次查到授权，放行", "arr"),
    ]
    for y, x1, x2, lab, cls in steps:
        if cls:
            f.arrow(x1, y, x2, y, c=cls)
            f.text(min(x1, x2) + 8, y - 6, lab, "s")
        else:
            f.text(x1 + 8, y, lab, "s")
    f.text(118, 168, "（进程停在这里，什么也做不了）", "ly")
    return f.html("关键在第 ③ 步的返回值 -ERESTARTNOINTR：它告诉内核“这次系统调用之后原样重来一遍”。来源：arXiv 2611.36530，我读过原文。")


# ---------------------------------------------------------------- §7

def identity_two_ways():
    f = Fig("identity", 250, "怎么记住“哪些进程属于这个 agent”：两种做法")
    f.box(24, 44, 320, 186, "做法一：pid 表 + 跟踪 fork", c="box")
    f.box(40, 76, 130, 50, "哈希表", ["pid → 规则"])
    f.box(196, 76, 132, 50, "fork 事件", ["把父进程那一行", "抄给子进程"])
    f.arrow(196, 101, 172, 101)
    f.text(40, 150, "简单，agent-lock 和 ActPlane 用它。", "s")
    f.text(40, 168, "问题：pid 会被系统回收重用；", "s")
    f.text(40, 184, "进程退出时要记得删；", "s")
    f.text(40, 200, "事件丢了，子进程就漏网。", "s")
    f.box(376, 44, 320, 186, "做法二：task storage", c="hi")
    f.box(392, 76, 288, 50, "数据直接挂在内核的进程对象上", ["进程在，数据就在；进程没了，数据自动没"])
    f.text(392, 150, "BpfJailer 用它（5.11 起可用）。", "s")
    f.text(392, 168, "fork 时在 task_alloc 钩子里复制；", "s")
    f.text(392, 184, "exec 不换进程对象，所以自动保留。", "s")
    f.text(392, 200, "没有 pid 重用问题。", "s")
    return f.html("第三种做法是用 cgroup：把 agent 放进一个 cgroup，子进程自动继承。实验机上跑的实验 2 用的就是这种。")


# ---------------------------------------------------------------- §8

def tls_uprobe():
    f = Fig("tls_uprobe", 232, "加密流量怎么被读到：在“加密之前”那一刻下钩子")
    f.box(24, 56, 150, 62, "agent 框架", ["把提示词拼成", "HTTP 请求（明文）"])
    f.box(214, 56, 150, 62, "SSL_write()", ["TLS 库的函数：", "收明文，出密文"], c="hi")
    f.box(404, 56, 130, 62, "内核 socket", ["只看到密文"])
    f.box(574, 56, 122, 62, "模型 API", ["api.anthropic", ".com 等"])
    f.arrow(174, 87, 212, 87)
    f.arrow(364, 87, 402, 87)
    f.arrow(534, 87, 572, 87)
    f.arrow(289, 160, 289, 120, c="arrhi")
    f.text(289, 176, "uprobe 挂在这里", "acc", "middle")
    f.text(289, 194, "函数入口处，参数里就是明文缓冲区的地址", "s", "middle")
    f.text(469, 150, "在这里抓包", "ly", "middle")
    f.text(469, 165, "只能看到乱码", "ly", "middle")
    f.text(24, 218, "前提：得在那个程序的二进制里找到 SSL_write 的位置。系统自带的 libssl 好找；自带 TLS 库的程序要逐个适配。", "s")
    return f.html("AgentSight 用这个办法读到 agent 发给模型的内容，不需要装证书，也不需要改 agent。实验机上的实验 4 复现了它。")


# ---------------------------------------------------------------- §9

def seccomp_notify():
    f = Fig("seccomp_notify", 320, "seccomp 用户通知：把系统调用转给一个用户态“监督进程”裁决")
    lanes = [(110, "被关住的进程"), (340, "内核（seccomp）"), (590, "监督进程（用户态）")]
    for x, lab in lanes:
        f.text(x, 52, lab, "t", "middle")
        f.line(x, 60, x, 232, "lnd")
    steps = [
        (80, 110, 340, "① connect(地址指针)", "arr"),
        (114, 340, 590, "② 通知：谁、哪个调用、6 个整数参数", "arr"),
        (164, 590, 340, "④ 回答：放行 / 报错 / 我替它做完", "arr"),
        (198, 340, 110, "⑤ 把结果交还给进程", "arr"),
    ]
    for y, x1, x2, lab, cls in steps:
        f.arrow(x1, y, x2, y, c=cls)
        f.text(min(x1, x2) + 8, y - 6, lab, "s")
    f.text(598, 138, "③ 去读对方内存里的", "s")
    f.text(598, 153, "地址，然后做决定", "s")
    f.text(118, 140, "（这期间进程是停住的）", "ly")
    f.band(24, 246, 672, 62)
    f.text(36, 266, "坑：第 ③ 步读到的内容，和内核在放行之后自己再读一遍的内容，可能不是同一份。", "t")
    f.text(36, 286, "进程的另一个线程可以在中间把地址指向的内容换掉。所以手册明说：不要靠它做安全决策，除非监督进程自己替它把事办了。", "s")
    return f.html("这是 Linux 上现成的“先停住，问了再说”机制，不需要 root。Sandlock、OpenShell、nono 都在用。")


# ---------------------------------------------------------------- §10

def hook_flow():
    f = Fig("hook_flow", 250, "agent 框架的钩子：动手之前先问一声")
    f.box(24, 60, 130, 64, "模型输出", ["“运行", " rm -rf build/”"], c="dim")
    f.box(190, 60, 150, 64, "框架：执行前钩子", ["把工具名和参数", "打成 JSON 发出去"], c="hi")
    f.box(384, 44, 150, 96, "策略引擎或检查员", ["规则：正则、黑白名单", "或一个模型来判断", "", "回答：放行/拒绝/问人"])
    f.box(574, 60, 122, 64, "真正执行", ["启动子进程"])
    f.arrow(154, 92, 188, 92)
    f.arrow(340, 82, 382, 82)
    f.arrow(382, 104, 342, 104)
    f.poly([(265, 124), (265, 176), (635, 176), (635, 126)])
    f.text(450, 170, "放行后才执行", "ly", "middle")
    f.band(24, 196, 672, 40)
    f.text(36, 214, "两个弱点：钩子超时或出错时，多数框架默认照常执行；脚本一旦跑起来，里面再做什么钩子就看不到了。", "s")
    f.text(36, 229, "Claude Code 和 Codex 的官方文档都这么写。", "s")
    return f.html("Watcher、Sysdig 的“阻断”、Falco Prempti、AgentDoG-Step 都接在这个位置。")


# ---------------------------------------------------------------- §11

def two_views():
    f = Fig("two_views", 250, "同一批 agent 会话，两本账对不上（Sysdig 首份报告：1 家公司、300 多台设备、1 个月）")
    f.box(40, 50, 290, 150, "agent 自己的日志", ["记了 37.4 万次工具调用"], c="box")
    f.box(390, 50, 290, 150, "内核看到的", ["记了 260 万个进程"], c="hi")
    f.text(54, 112, "12% 的会话，", "t")
    f.text(54, 130, "内核一侧没有记录", "s")
    f.text(54, 162, "（多数不启动新进程）", "ly")
    f.text(404, 112, "20% 的会话，", "t")
    f.text(404, 130, "agent 日志里一次工具调用都没有", "s")
    f.text(404, 154, "读凭证文件的动作，", "t")
    f.text(404, 172, "82% 在 agent 日志里找不到", "s")
    f.text(24, 226, "平均每次工具调用背后大约有 7 个进程。数字是厂商自报的，没有独立复核。", "s")
    return f.html("这是“为什么需要内核这一层”最直接的证据，也是“为什么光有内核不够”的证据：两边都不完整。")


# ---------------------------------------------------------------- §12

def landscape_map():
    f = Fig("landscape", 380, "已有系统的位置：横轴是懂不懂意图，纵轴是拦不拦得住")
    x0, y0, x1, y1 = 110, 60, 690, 320
    f.line(x0, y1, x1, y1)
    f.line(x0, y0, x0, y1)
    xs = {0: 195, 1: 385, 2: 590}
    ys = {0: 290, 1: 200, 2: 110}
    for k, lab in ((0, "不懂意图"), (1, "靠框架钩子或网关懂"), (2, "意图和系统事件接上了")):
        f.text(xs[k], 340, lab, "ly", "middle")
    for k, lab in ((0, "只观察"), (1, "能拒绝"), (2, "能暂停询问")):
        f.text(100, ys[k] + 4, lab, "ly", "end")
    f.line(290, y0, 290, y1, "lnd")
    f.line(488, y0, 488, y1, "lnd")
    f.line(x0, 155, x1, 155, "lnd")
    f.line(x0, 245, x1, 245, "lnd")
    f.box(492, 64, 194, 88, None, c="hi")
    pts = [
        (0, 0, ["Falco", "Agent-Warden、logira"]),
        (0, 1, ["BpfJailer、Tetragon", "Landlock 类：nono、MXC"]),
        (0, 2, ["Sandlock", "（seccomp 用户通知）"]),
        (1, 0, ["OTel 遥测", "OpenAI 内部事后审查"]),
        (1, 1, ["Sysdig、CrowdStrike", "Prempti、OpenShell 代理"]),
        (1, 2, ["Watcher、auto mode", "AgentDoG-Step（钩子层）"]),
        (2, 0, ["AgentSight", "King 等（Amazon）"]),
        (2, 1, ["ActPlane、Tether", "ContractWarden、IntentCap"]),
        (2, 2, ["Argus、Kairos", "都是 2026 年的论文原型"]),
    ]
    for cx, cy, lines in pts:
        yy = ys[cy] - 12
        for i, ln in enumerate(lines):
            f.text(xs[cx], yy + i * 16, ln, "t" if i == 0 else "s", "middle", maxw=186)
    f.text(24, 368, "右上角最有价值，目前只有论文。成熟的产品都在左边两列。", "s")
    return f.html("位置是我按公开材料归的类。一个系统常常跨格，这里取它最突出的能力。")


# ---------------------------------------------------------------- §13

def linux_layer():
    f = Fig("linux_layer", 392, "如果真有一个“公共层”，它会长什么样，每一格现在是谁的")
    f.text(24, 60, "上层", "ly")
    f.text(24, 150, "中间", "ly")
    f.text(24, 268, "下层", "ly")
    f.box(70, 44, 200, 56, "检查员和监控", ["Watcher、AgentDoG、", "厂商自己的分类器"])
    f.box(284, 44, 200, 56, "策略", ["OPA/Rego、Cedar、", "各家自定义格式"])
    f.box(498, 44, 198, 56, "审计和取证", ["SIEM、合规报告"])
    f.box(70, 122, 626, 96, "公共层：事件格式 + 裁决协议", c="hi")
    f.text(84, 162, "事件格式：OCSF（OpenShell 在用）、OpenTelemetry GenAI（还在开发状态）", "s")
    f.text(84, 180, "钩子契约：Agent Hooks + Agent Control Specification（微软发起）、AARTS（Gen）", "s")
    f.text(84, 198, "组织：Linux 基金会 Open Secure AI Alliance，300 多家成员", "s")
    f.box(70, 240, 148, 70, "框架钩子适配", ["每个框架一个", "Sysdig、CrowdStrike", "已各做一套"])
    f.box(230, 240, 148, 70, "Linux 内核", ["Landlock+seccomp：", "OpenShell、MXC", "eBPF：零散"])
    f.box(390, 240, 148, 70, "macOS / Windows", ["Seatbelt、", "AppContainer：", "MXC 统一封装"])
    f.box(550, 240, 146, 70, "网关和代理", ["OpenShell 代理、", "MCP 网关"])
    for x in (144, 304, 464, 623):
        f.arrow(x, 240, x, 220)
    for x in (170, 384, 597):
        f.arrow(x, 122, x, 102)
    f.band(70, 328, 626, 50)
    f.text(84, 348, "还没人占稳的两块：把“这次工具调用”和“它引起的内核事件”用同一个编号串起来；", "s")
    f.text(84, 366, "以及量一量监控方拿到内核数据之后，面对会躲的 agent 能多发现多少。", "s")
    return f.html("每一格都已经有大公司或基金会在做。公共层靠的是分发渠道和成员数量，单个人很难靠设计得更好赢下来。")


# ---------------------------------------------------------------- §16

def pilot_plan():
    f = Fig("pilot_plan", 250, "建议的走法：先用两周买信息，再决定要不要投入")
    xs = [24, 198, 372, 546]
    items = [
        ("0 · 学（3–5 天）", ["跑通本材料的 4 个实验", "做第 17 章的 5 道练习", "产出：自己写的拦截程序"]),
        ("1 · 量（约 1 周）", ["真 agent + 内核探针", "量“两本账”差多少", "产出：一张覆盖率表"]),
        ("2 · 比（约 1 周）", ["同一批任务，监控方", "有无内核数据各跑一遍", "产出：一张对比表"]),
        ("决定点", ["对照终止条件：", "继续做成基准 / 转去", "给上游提补丁 / 停"]),
    ]
    for i, (x, (t, ls)) in enumerate(zip(xs, items)):
        f.box(x, 50, 150, 96, t, ls, c="hi" if i == 3 else "box")
        if i < 3:
            f.arrow(x + 150, 98, xs[i + 1] - 2, 98)
    f.band(24, 168, 672, 66)
    f.text(36, 188, "每一步都有独立的产出，停在哪一步都不白做。", "t")
    f.text(36, 208, "第 0 步学到的东西无论如何有用；第 1 步的表可以直接发出来；第 2 步的结果正反都是一个可发表的发现。", "s")
    f.text(36, 226, "到决定点为止不需要花钱，也不需要找客户。", "s")
    return f.html("这是“先做能在两周内证伪的那一小块”的走法，不是产品路线图。")


FIGS = {fn.__name__: fn for fn in (
    agent_tree, six_layers, open_journey, userspace_kernel, ebpf_lifecycle, three_ways_to_stop, argus_hold,
    identity_two_ways, tls_uprobe, seccomp_notify, hook_flow, two_views, landscape_map, linux_layer, pilot_plan)}


# ---------------------------------------------------------------- §6–8 code-reading figures

def agentlock_flow():
    f = Fig("agentlock_flow", 322, "agent-lock 对一次 open() 的判决流程")
    f.box(24, 50, 112, 56, "cat 调 open()", ["agent 的子进程"])
    f.box(148, 50, 116, 56, "lsm/file_open", ["agent-lock 的", "内核程序"], c="hi")
    f.box(276, 50, 128, 56, "查名单", ["pid 在表里？进程", "名对上就登记"])
    f.box(422, 50, 128, 56, "bpf_d_path", ["把内核对象", "还原成路径"])
    f.box(568, 50, 128, 56, "路径三分类", ["按前缀比较"])
    for x1, x2 in ((136, 146), (264, 274), (404, 420), (550, 566)):
        f.arrow(x1, 78, x2, 78)
    f.arrow(340, 106, 340, 124)
    f.text(340, 138, "不是 agent 的进程：", "s", "middle")
    f.text(340, 153, "直接放行", "s", "middle")
    f.arrow(486, 106, 486, 124, c="arrhi")
    f.text(486, 138, "取不到路径：", "acc", "middle")
    f.text(486, 153, "也放行（一个洞）", "acc", "middle")
    f.poly([(632, 106), (632, 176)], "ln")
    f.line(122, 176, 632, 176)
    for x in (122, 336, 574):
        f.arrow(x, 176, x, 192)
    f.box(24, 194, 196, 56, "在项目目录里", ["放行，并上报一条事件"])
    f.box(238, 194, 196, 56, "在系统目录白名单里", ["放行，不上报"])
    f.box(452, 194, 244, 56, "其余路径", ["返回 -EPERM，并上报一条事件", "cat 看到 Operation not permitted"], c="hi")
    f.text(24, 282, "上报的事件写进 ring buffer，用户态的面板程序读出来显示。", "s")
    f.text(24, 300, "另有两个小程序维护名单：fork 时把父进程那一行抄给子进程，exit 时删掉。", "s")
    return f.html("一个文件 329 行，做的就是这张图。每个方框对应第 6 章的一节。")


def tetragon_generic():
    f = Fig("tetragon_generic", 308, "Tetragon：策略是数据，内核里跑的是同一段通用程序")
    f.box(24, 50, 176, 84, "TracingPolicy（YAML）", ["挂哪个函数或钩子", "筛选条件", "动作"])
    f.box(230, 50, 190, 84, "Tetragon 常驻程序（Go）", ["读 YAML。不为每条策略", "生成新的内核代码"])
    f.arrow(200, 92, 228, 92)
    f.text(24, 170, "用户态", "ly")
    f.text(24, 200, "内核态", "ly")
    f.line(24, 178, 696, 178, "lnd")
    f.band(80, 190, 616, 104)
    f.box(96, 206, 150, 72, "map", ["YAML 里的筛选条件", "和动作，存成数据"])
    f.box(280, 206, 180, 72, "通用 eBPF 程序", ["预先编好。① 按 map 里", "的条件筛选 ② 执行动作"], c="hi")
    f.box(494, 200, 190, 86, "三种动作", ["Post：上报事件", "Sigkill：发信号杀进程", "Override：改返回值（两步）"])
    f.poly([(270, 134), (270, 158), (171, 158), (171, 204)])
    f.text(100, 152, "把条件写进 map", "ly")
    f.arrow(370, 134, 370, 204)
    f.text(378, 156, "把通用程序挂到", "ly")
    f.text(378, 170, "YAML 点名的位置", "ly")
    f.arrow(246, 242, 278, 242)
    f.arrow(460, 242, 492, 242)
    return f.html("Override 分两步：通用程序先把“这个线程要改返回值”记进 override_tasks，由挂在同一函数上的第二段程序真正去改。")


def actplane_pipeline():
    f = Fig("actplane_pipeline", 300, "ActPlane：规则怎么从一行文字变成内核里的判决，再回到模型")
    f.box(24, 50, 182, 62, "规则文本", ["kill exec \"git\" \"branch\"", "if AGENT"])
    f.box(230, 50, 160, 62, "用户态编译器", ["把每条规则", "变成表里的一行"])
    f.box(426, 50, 150, 62, "ts_rules", ["内核里的规则表"])
    f.arrow(206, 81, 228, 81)
    f.arrow(390, 81, 424, 81)
    f.band(24, 150, 672, 92)
    f.box(40, 162, 170, 68, "标签表", ["ts_proc：进程带的标签", "ts_file：文件带的标签"])
    f.box(246, 162, 180, 68, "固定的内核程序", ["在每个挂载点查规则表，", "读写标签，做出判决"], c="hi")
    f.box(462, 162, 104, 68, "动作", ["notify", "block / kill"])
    f.box(588, 162, 96, 68, "原因", ["写进", "一个文件"])
    f.poly([(501, 112), (501, 134), (336, 134), (336, 160)])
    f.arrow(246, 188, 212, 188)
    f.arrow(212, 206, 244, 206)
    f.arrow(426, 196, 460, 196)
    f.arrow(566, 196, 586, 196)
    f.text(24, 268, "agent 框架的 PostToolUse 钩子读到这个文件，把“为什么被拦”作为下一轮输入送回模型。", "s")
    f.text(24, 286, "内核程序是预先编好的，换规则只是换表里的数据，不用重新过验证器。", "s")
    return f.html("这是“意图和内核相接”的一种做法：规则里写的是 agent 层面的条件（if AGENT），执行在内核。")


FIGS.update({fn.__name__: fn for fn in (agentlock_flow, tetragon_generic, actplane_pipeline)})


# ---------------------------------------------------------------- §11b

def forensic_four():
    f = Fig("forensic_four", 372, "同一件事，五份记录：谁记得下哪一步", "按公开的机制推演，没有实测")
    xs, w = [128, 244, 360, 476, 592], 108
    steps = [("① 决定", "模型要跑脚本"), ("② 启动", "脚本进程起来"), ("③ 读和写", "读凭证，写文件"),
             ("④ 接手", "别的程序读走它"), ("⑤ 外传", "传到外网")]
    for i, (x, (a, b)) in enumerate(zip(xs, steps)):
        f.box(x, 50, w, 46, a, [b], c="box", center=True)
        if i < 4:
            f.arrow(x + w, 73, xs[i + 1] - 1, 73)
    rows = [
        ("agent 日志", [("一行命令", 1), ("没有", 0), ("没有", 0), ("没有", 0), ("没有", 0)]),
        ("AgentSight", [("模型的原话", 2), ("有", 2), ("有", 2), ("没有", 0), ("没有", 0)]),
        ("Sysdig", [("工具和参数", 2), ("有", 2), ("读凭证，有", 2), ("没公开", 1), ("没公开", 1)]),
        ("nono", [("管控的命令", 1), ("主命令", 1), ("拒绝；放行不记", 1), ("沙箱外", 0), ("沙箱外", 0)]),
        ("Agent-Warden", [("没有", 0), ("有", 2), ("有", 2), ("连得上", 2), ("不看网络", 0)]),
    ]
    for r, (name, cells) in enumerate(rows):
        y = 110 + r * 44
        f.text(20, y + 22, name, "t", maxw=104)
        for x, (s, lv) in zip(xs, cells):
            f.box(x, y, w, 34, c=("dim", "box", "hi")[lv])
            f.text(x + w / 2, y + 21, s, ("ly", "s", "acc")[lv], "middle", maxw=w - 8)
    f.text(20, 350, "粗框：记得下。细框：只有一部分，或者没有公开说明。虚线：记不下。", "s")
    return f.html("没有一行是全满的。第 ④ 步是进程树断掉的地方，只有 Agent-Warden 顺着文件连了过去。")


FIGS["forensic_four"] = forensic_four
