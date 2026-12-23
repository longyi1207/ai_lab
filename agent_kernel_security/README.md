# 在内核里管住 AI agent：学习材料

一份从零讲起的中文学习材料：AI agent 在操作系统层怎么被监控和拦截，eBPF、Landlock、seccomp 各自做什么，
agent 框架的钩子和检查员模型在哪一层，这几层怎么接起来，以及在这里做一个开源项目是否值得。

- 阅读：[`notes.pdf`](notes.pdf)（192 页），或者用浏览器打开 `notes.html`（左侧有目录）。
- 动手：[`lab/`](lab/) 里有四个已经跑通的实验，见 `lab/README.md` 和正文第 17 章。
- 状态：2026-12-22 第一版。只用公开来源。各章末尾列了来源和没核实的内容，第 20 章有汇总。

## 目录

| 路径 | 内容 |
|---|---|
| `content/NN_slug.md` | 正文，一章一个文件 |
| `figs.py` | 19 张示意图（SVG，随明暗主题变色） |
| `build_notes.py` | 把正文、图、代码摘录拼成 `notes.html`，可选生成 `notes.pdf` |
| `excerpts/` | 从各开源仓库按行号原样取出的代码摘录缓存，文件名里带路径和行号 |
| `lab/` | 实验脚本、源码、原始输出、`RESULTS.md` |
| `WRITING_GUIDE.md` | 正文格式、提示框、图和代码占位符的写法，用词表 |
| `_notes_base.css` | 版式，和 `compute_pause_verification/` 共用同一套 |

## 重新生成

```sh
pip install markdown-it-py
python3 build_notes.py          # 生成 notes.html，并打印检查报告
python3 build_notes.py --pdf    # 再用 Chrome 无头模式生成 notes.pdf（macOS 上的 Chrome 路径写在脚本里）
```

只改文字和图时，不需要任何外部仓库，代码摘录从 `excerpts/` 读。
要新增或更新摘录时，把对应仓库克隆到一个目录下（每个仓库一个子目录，名字见 `build_notes.py` 里的 `REPO_META`），
再用 `AKS_REPOS=那个目录 python3 build_notes.py` 运行。摘录的 commit 和许可证也记在 `REPO_META` 里。

## 代码摘录的来源和许可证

正文引用了下列项目的少量源码片段用于讲解，每段都标了仓库、路径、行号和 commit：
agent-lock（GPL）、bpfjailer（MIT）、tetragon（Apache-2.0）、agentsight（MIT）、ActPlane（MIT）、
sandlock（Apache-2.0）、sandbox-runtime（Apache-2.0）、nono（Apache-2.0）。这些片段的版权属于各自的作者。
