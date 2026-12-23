#!/usr/bin/env python3
"""Build notes.html (and optionally notes.pdf) from content/*.md.

    python3 build_notes.py            # writes notes.html, prints a check report
    python3 build_notes.py --pdf      # also prints notes.pdf with headless Chrome

Content format, callouts, figure and code placeholders are described in WRITING_GUIDE.md.
Code excerpts are copied verbatim from local clones (path in $AKS_REPOS) and cached in excerpts/,
so the deck still builds when the clones are gone.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import sys
from pathlib import Path

from markdown_it import MarkdownIt

import figs

HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content"
EXCERPTS = HERE / "excerpts"
LAB = HERE / "lab"
# Local clones of the repos in REPO_META (one folder per repo name). Only needed to add or refresh excerpts.
REPOS = Path(os.environ.get("AKS_REPOS", str(HERE / "_clones")))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Commit each excerpt was taken from, licence, and where to read the file online.
REPO_META = {
    "agent-lock": ("yeet-src/agent-lock", "91dccb79eec8", "GPL"),
    "bpfjailer": ("facebookincubator/bpfjailer", "81f5b7867b32", "MIT"),
    "tetragon": ("cilium/tetragon", "c59c4677afd0", "Apache-2.0"),
    "agentsight": ("eunomia-bpf/agentsight", "23cb283e4626", "MIT"),
    "ActPlane": ("eunomia-bpf/ActPlane", "3f9369851286", "MIT"),
    "sandlock": ("multikernel/sandlock", "ffe7ff2c56e6", "Apache-2.0"),
    "sandbox-runtime": ("anthropic-experimental/sandbox-runtime", "49abe53d05cc", "Apache-2.0"),
    "nono": ("nolabs-ai/nono", "d51bd46bab3f", "Apache-2.0"),
}

CALLOUTS = {
    "ask": "这一章回答", "key": "记住这几点", "term": "名词", "like": "类比", "warn": "注意",
    "try": "动手试", "todo": "还没核实", "src": "本章来源",
}
MAX_EXCERPT_LINES = 60

WARN: list[str] = []
md = MarkdownIt("commonmark", {"html": True}).enable("table")


# ------------------------------------------------------------------ code excerpts

def parse_ranges(spec: str) -> set[int]:
    out: set[int] = set()
    for part in filter(None, (p.strip() for p in spec.split(","))):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def load_lines(repo: str, path: str, start: int | None, end: int | None) -> tuple[list[str], int]:
    """Return (lines, first_line_number). Reads the source if present and refreshes the cache."""
    src = (LAB / path) if repo == "lab" else (REPOS / repo / path)
    tag = f"{start}-{end}" if start else "all"
    cache = EXCERPTS / repo / f"{path.replace('/', '__')}.{tag}.txt"
    if src.is_file():
        all_lines = src.read_text(encoding="utf-8", errors="replace").splitlines()
        if start:
            if end > len(all_lines):
                raise ValueError(f"{repo}:{path} has {len(all_lines)} lines, asked for {start}-{end}")
            lines = all_lines[start - 1:end]
        else:
            lines = all_lines
        if repo != "lab":
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return lines, start or 1
    if cache.is_file():
        return cache.read_text(encoding="utf-8").splitlines(), start or 1
    raise FileNotFoundError(f"{repo}:{path} not found in clones, lab/ or excerpts/")


def code_block(spec: str, where: str) -> str:
    body, _, opts = spec.partition("|")
    hl = set()
    m = re.search(r"hl=([\d,\-\s]+)", opts)
    if m:
        hl = parse_ranges(m.group(1))
    parts = body.split(":")
    repo, path = parts[0].strip(), parts[1].strip() if len(parts) > 1 else ""
    start = end = None
    if len(parts) > 2 and parts[2].strip():
        a, _, b = parts[2].strip().partition("-")
        start, end = int(a), int(b or a)
    if repo != "lab" and repo not in REPO_META:
        return missing(f"未知仓库 {repo}", where)
    try:
        lines, first = load_lines(repo, path, start, end)
    except (FileNotFoundError, ValueError) as exc:
        return missing(f"代码摘录取不到：{exc}", where)
    if len(lines) > MAX_EXCERPT_LINES:
        WARN.append(f"{where}: excerpt {repo}:{path} is {len(lines)} lines (limit {MAX_EXCERPT_LINES})")
    rows = []
    for i, ln in enumerate(lines):
        n = first + i
        cls = "cl hl" if n in hl else "cl"
        rows.append(f'<div class="{cls}"><span class="no">{n}</span><span class="tx">{html.escape(ln) or " "}</span></div>')
    rng = f"第 {first}–{first + len(lines) - 1} 行" if start else f"全文 {len(lines)} 行"
    if repo == "lab":
        cap = f"本材料的实验代码 · lab/{html.escape(path)} · {rng}"
    else:
        slug, commit, lic = REPO_META[repo]
        anchor = f"#L{start}-L{end}" if start else ""
        url = f"https://github.com/{slug}/blob/{commit}/{path}{anchor}"
        cap = (f'原文摘录 · <a href="{url}">{html.escape(slug)}</a> · {html.escape(path)} · {rng} · '
               f"commit {commit[:10]} · {lic}")
    return f'<figure class="code"><div class="codebox">{"".join(rows)}</div><figcaption>{cap}</figcaption></figure>'


def missing(msg: str, where: str) -> str:
    WARN.append(f"{where}: {msg}")
    return f'<div class="missing">⚠ {html.escape(msg)}</div>'


# ------------------------------------------------------------------ markdown → html

PLACE = re.compile(r"^\{\{(fig|code):(.+?)\}\}\s*$")
OPEN = re.compile(r"^:::\s*(\w+)\s*(.*)$")


def render(text: str, where: str) -> str:
    """Render one markdown body. Callouts and placeholders become blocks, the rest goes through markdown-it."""
    blocks: list[str] = []

    def stash(h: str) -> str:
        blocks.append(h)
        return f"\n\nAKSBLOCK{len(blocks) - 1}END\n\n"

    out: list[str] = []
    lines = text.split("\n")
    i, fence = 0, None
    while i < len(lines):
        ln = lines[i]
        fm = re.match(r"^\s*(```+|~~~+)", ln)
        if fm:
            mark = fm.group(1)[:3]
            fence = None if fence == mark else (fence or mark)
            out.append(ln)
            i += 1
            continue
        if fence:
            out.append(ln)
            i += 1
            continue
        pm = PLACE.match(ln.strip())
        if pm:
            kind, arg = pm.group(1), pm.group(2).strip()
            if kind == "fig":
                fn = figs.FIGS.get(arg)
                out.append(stash(fn() if fn else missing(f"图 {arg} 还没画", where)))
            else:
                out.append(stash(code_block(arg, where)))
            i += 1
            continue
        om = OPEN.match(ln.strip())
        if om and om.group(1) in CALLOUTS:
            kind, title = om.group(1), om.group(2).strip()
            j, inner, depth_fence = i + 1, [], None
            while j < len(lines):
                f2 = re.match(r"^\s*(```+|~~~+)", lines[j])
                if f2:
                    mk = f2.group(1)[:3]
                    depth_fence = None if depth_fence == mk else (depth_fence or mk)
                elif not depth_fence and lines[j].strip() == ":::":
                    break
                inner.append(lines[j])
                j += 1
            else:
                WARN.append(f"{where}: callout :::{kind} is never closed")
            label = CALLOUTS[kind] if not title else (title if kind == "term" else f"{CALLOUTS[kind]} · {title}")
            body = render("\n".join(inner), where)
            out.append(stash(f'<div class="note t-{kind}"><span class="label">{html.escape(label)}</span>{body}</div>'))
            i = j + 1
            continue
        out.append(ln)
        i += 1

    h = md.render("\n".join(out))
    h = re.sub(r"<p>AKSBLOCK(\d+)END</p>", lambda m: blocks[int(m.group(1))], h)
    h = re.sub(r"AKSBLOCK(\d+)END", lambda m: blocks[int(m.group(1))], h)
    h = re.sub(r"<h3>(\d+[a-z]?)\.(\d+)(\s)", r'<h3 id="s\1-\2"><span class="sn">\1.\2</span>\3', h)
    h = h.replace("<table>", '<div class="tbl"><table>').replace("</table>", "</table></div>")
    return h


def parse_chapter(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise SystemExit(f"{path.name}: missing front matter")
    meta = {}
    for ln in m.group(1).splitlines():
        k, _, v = ln.partition(":")
        if k.strip():
            meta[k.strip()] = v.strip()
    for need in ("id", "n", "title"):
        if need not in meta:
            raise SystemExit(f"{path.name}: front matter lacks '{need}'")
    meta["body"] = m.group(2)
    meta["file"] = path.name
    meta["chars"] = len(re.findall(r"[\u4e00-\u9fff]", m.group(2)))
    return meta


# ------------------------------------------------------------------ page

EXTRA_CSS = """
  body { font-family: system-ui, -apple-system, "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif; }
  section p, section li { line-height: 1.82; max-width: 41em; }
  section li > p { margin-bottom: 6px; }
  h2 { font-size: 23px; line-height: 1.4; }
  h3 { font-size: 16.5px; margin: 36px 0 12px; scroll-margin-top: 16px; }
  h3 .sn { color: var(--accent); margin-right: 8px; }
  h4 { font-size: 14.5px; margin: 24px 0 8px; color: var(--ink); }
  section { scroll-margin-top: 8px; }
  .dek { line-height: 1.7; max-width: 41em; }
  nav.toc { width: 214px; }
  nav.toc a { font-size: 12.5px; line-height: 1.45; }
  nav.toc .grp { font-size: 10.5px; letter-spacing: .08em; color: var(--ink-faint); margin: 14px 0 4px -2px; text-transform: uppercase; opacity: .8; }

  .svg-fig { margin: 22px 0 26px; padding: 12px 12px 8px; border: 1px solid var(--rule); border-radius: 6px; background: var(--bg); }
  .svg-fig svg { width: 100%; height: auto; display: block; }
  .svg-fig .cap { font-size: 13px; color: var(--ink-faint); margin: 8px 4px 2px; line-height: 1.6; max-width: none; }

  figure.code { margin: 18px 0 22px; }
  .codebox { background: var(--code-bg); border: 1px solid var(--code-border); border-radius: 6px; padding: 10px 0;
             font-family: ui-monospace, "SF Mono", Menlo, Consolas, "PingFang SC", monospace; font-size: 12.4px; line-height: 1.6; overflow-x: auto; }
  .cl { display: grid; grid-template-columns: 3.6em 1fr; padding-right: 12px; }
  .cl .no { color: var(--ink-faint); text-align: right; padding-right: 12px; user-select: none; opacity: .75; }
  .cl .tx { white-space: pre-wrap; overflow-wrap: anywhere; color: var(--ink-dim); tab-size: 4; }
  .cl.hl { background: color-mix(in srgb, var(--accent) 13%, transparent); box-shadow: inset 2px 0 0 var(--accent); }
  .cl.hl .tx { color: var(--ink); }
  figure.code figcaption { font-family: ui-monospace, "SF Mono", Menlo, "PingFang SC", monospace; font-size: 11.5px; }
  pre { font-size: 12.6px; white-space: pre-wrap; overflow-wrap: anywhere; }
  pre code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, "PingFang SC", monospace; }

  .note { margin: 20px 0 22px; padding: 2px 0 2px 16px; border-left: 2px solid var(--rule); }
  .note .label { font-family: ui-monospace, "SF Mono", Menlo, "PingFang SC", monospace; font-size: 12px; letter-spacing: .04em; font-weight: 600; margin-bottom: 6px; text-transform: none; }
  .note p, .note li { font-size: 15.5px; }
  .note.t-ask { border-left: 3px solid var(--accent); background: var(--code-bg); padding: 12px 16px; border-radius: 0 6px 6px 0; }
  .note.t-ask .label, .note.t-key .label, .note.t-warn .label, .note.t-try .label { color: var(--accent); }
  .note.t-ask p { color: var(--ink); }
  .note.t-key { border: 1px solid var(--accent); border-radius: 6px; padding: 12px 16px; }
  .note.t-warn { border-left: 3px solid var(--accent); }
  .note.t-term { border-left-style: dotted; border-left-width: 3px; }
  .note.t-term .label { color: var(--ink); font-size: 13px; }
  .note.t-like { background: var(--code-bg); border-left: none; padding: 12px 16px; border-radius: 6px; }
  .note.t-try { border: 1px dashed var(--accent); border-radius: 6px; padding: 12px 16px; }
  .note.t-todo { border-left-style: dashed; }
  .note.t-src p, .note.t-src li { font-size: 13.5px; line-height: 1.65; max-width: none; overflow-wrap: anywhere; }
  .note.t-src { margin-top: 34px; }

  .tbl { margin: 18px 0 24px; }
  table { font-size: 14px; }
  th { text-transform: none; letter-spacing: 0; font-size: 12.5px; font-weight: 600; white-space: nowrap; }
  th, td { vertical-align: top; line-height: 1.6; padding: 8px 14px 8px 0; }
  td code { white-space: nowrap; }
  blockquote { margin: 16px 0; padding: 2px 0 2px 16px; border-left: 3px solid var(--rule); }
  blockquote p { color: var(--ink); font-size: 15.5px; }
  .missing { border: 2px solid #c0392b; color: #c0392b; padding: 10px 14px; border-radius: 6px; margin: 16px 0; font-family: ui-monospace, monospace; font-size: 13px; }
  header.masthead p { max-width: 41em; line-height: 1.8; }
  .readmap { margin: 18px 0 0; font-size: 14px; color: var(--ink-dim); }

  @page { size: Letter; margin: 15mm 15mm 17mm; @bottom-center { content: counter(page); font: 10px ui-monospace, Menlo, monospace; color: #8a867a; } }
  @media print {
    :root { --bg: #ffffff; --ink: #1a1a18; --ink-dim: #45423b; --ink-faint: #7d796d; --accent: #9a5b12;
            --rule: rgba(26,26,24,0.16); --rule-soft: rgba(26,26,24,0.08); --code-bg: #f5f2ec; --code-border: rgba(26,26,24,0.12); color-scheme: light; }
    body { font-size: 15px; }
    .page { display: block; max-width: none; }
    nav.toc { display: none !important; }
    main { max-width: 100%; padding: 0; }
    section { break-before: page; border-top: none; padding-top: 0; margin-top: 0; }
    section p, section li { font-size: 14.6px; line-height: 1.78; max-width: none; }
    .note p, .note li { font-size: 14px; }
    h2 { font-size: 21px; }
    h3, h4 { break-after: avoid; }
    .svg-fig, figure, .note, pre, tr { break-inside: avoid; }
    p, li { orphans: 3; widows: 3; }
    figure.code { break-inside: auto; }
    .cl { break-inside: avoid; }
    figure.code figcaption { break-before: avoid; }
    .codebox { font-size: 11px; overflow: visible; }
    pre { font-size: 11.2px; overflow: visible; }
    table { font-size: 12.6px; }
    a { color: var(--ink); text-decoration: none; }
    .note.t-src a, figure.code figcaption a { color: var(--accent); }
    header.masthead { padding-bottom: 8px; }
    .printtoc { display: block !important; }
  }
  .printtoc { display: none; margin-top: 26px; }
  .printtoc h3 { margin: 0 0 10px; }
  .printtoc ol { list-style: none; padding: 0; margin: 0; columns: 2; column-gap: 32px; }
  .printtoc li { font-size: 13.5px; line-height: 1.9; color: var(--ink-dim); break-inside: avoid; }
  .printtoc li .num { display: inline-block; width: 2.2em; color: var(--accent); font-family: ui-monospace, Menlo, monospace; }
"""

SCRIPT = """
<script>
(() => {
  const links = [...document.querySelectorAll('nav.toc a')];
  const sections = links.map(a => document.querySelector(a.getAttribute('href'))).filter(Boolean);
  const io = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (!e.isIntersecting) return;
      const id = '#' + e.target.id;
      links.forEach(l => l.classList.toggle('active', l.getAttribute('href') === id));
    });
  }, { rootMargin: '-40% 0px -50% 0px', threshold: 0 });
  sections.forEach(s => io.observe(s));
})();
</script>
"""

GROUPS = {0: "结论", 3: "基础", 6: "读代码", 9: "其他几层", 13: "判断", 17: "动手", 19: "附录"}

def chap_key(n: str) -> tuple[int, str]:
    """Sort key for chapter numbers such as "11" and "11b"."""
    m = re.fullmatch(r"(\d+)([a-z]?)", str(n))
    if not m:
        raise SystemExit(f"bad chapter number: {n}")
    return int(m.group(1)), m.group(2)


MASTHEAD = """
<header class="masthead">
  <div class="kicker">学习材料 · AI agent 安全的内核层</div>
  <h1>在内核里管住 AI agent：eBPF、沙箱和意图层，从零讲到“该不该做”</h1>
  <p>写给有分布式系统和基础设施背景、但没接触过内核和 eBPF 的读者。目标是一遍读下来之后，能看懂这个领域的系统各自在做什么、
  能自己写一个最小的内核拦截程序，并且对“要不要在这里做一个开源项目”有一个有证据的判断。</p>
  <p>先讲结论（第 0 章），再补基础（第 1–5 章），然后读真实代码（第 6–8 章）、看其他几层（第 9–12 章），最后回到判断（第 13–16 章）和动手（第 17–18 章）。
  图在前，代码摘录都标了仓库、行号和 commit，来源在每章末尾。</p>
  <p class="meta">2026-12-22 · 只用公开来源 · 四个实验在 Docker Desktop 的 Linux 7.0 内核上实际跑过 · 重新生成：python3 build_notes.py --pdf</p>
  __PRINTTOC__
</header>
"""


def build(pdf: bool) -> int:
    chapters = sorted((parse_chapter(p) for p in CONTENT.glob("[0-9]*.md")), key=lambda c: chap_key(c["n"]))
    if not chapters:
        raise SystemExit("no chapters in content/")
    ids = {c["id"] for c in chapters}
    nav, sections, toc_items = [], [], []
    for c in chapters:
        n = c["n"]
        if n.isdigit() and int(n) in GROUPS:
            nav.append(f'<div class="grp">{GROUPS[int(n)]}</div>')
        label = html.escape(c.get("toc") or c["title"])
        nav.append(f'  <a href="#{c["id"]}"><span class="num">{n}</span>{label}</a>')
        toc_items.append(f'<li><span class="num">{n}</span>{html.escape(c["title"])}</li>')
        body = render(c["body"], c["file"])
        dek = f'<p class="dek">{html.escape(c["dek"])}</p>' if c.get("dek") else ""
        sections.append(
            f'<section id="{c["id"]}">\n  <div class="kicker">{html.escape(c.get("kicker", ""))}</div>\n'
            f'  <h2><span class="n">{n}.</span>{html.escape(c["title"])}</h2>\n  {dek}\n{body}\n</section>')
    page = "\n".join(sections)
    anchors = set(re.findall(r'id="([^"]+)"', page)) | ids
    for c in chapters:
        for ref in set(re.findall(r"\]\(#([^)]+)\)", c["body"])):
            if ref not in anchors:
                WARN.append(f'{c["file"]}: link to #{ref} has no target')
    WARN.extend(figs.WARNINGS)
    printtoc = f'<div class="printtoc"><h3>目录</h3><ol>{"".join(toc_items)}</ol></div>'
    css = (HERE / "_notes_base.css").read_text(encoding="utf-8")
    doc = (
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8"/>\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>\n'
        "<title>在内核里管住 AI agent：学习材料</title>\n"
        f"<style>{css}{EXTRA_CSS}</style>\n</head>\n<body>\n<div class=\"page\">\n"
        f'<nav class="toc" aria-label="目录">\n{chr(10).join(nav)}\n</nav>\n<main>\n'
        f'{MASTHEAD.replace("__PRINTTOC__", printtoc)}\n{page}\n</main>\n</div>\n{SCRIPT}\n</body>\n</html>\n')
    out = HERE / "notes.html"
    out.write_text(doc, encoding="utf-8")

    total = sum(c["chars"] for c in chapters)
    print(f"wrote {out.name}: {len(chapters)} chapters, {total:,} Chinese characters, {len(doc) / 1024:.0f} KB")
    for c in chapters:
        print(f'  {c["n"]:>3}  {c["file"]:<26} {c["chars"]:>6,} 字  {c["title"]}')
    expected = {str(i) for i in range(21)} | {"11b"}
    gone = sorted(expected - {c["n"] for c in chapters}, key=chap_key)
    if gone:
        print("missing chapters:", gone)
    if WARN:
        print(f"\n{len(WARN)} warning(s):")
        for w in dict.fromkeys(WARN):
            print("  -", w)
    if pdf:
        target = HERE / "notes.pdf"
        cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=4000",
               f"--print-to-pdf={target}", out.as_uri()]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode != 0 or not target.is_file():
            print("Chrome failed:", res.stderr[-400:])
            return 1
        print(f"wrote {target.name}: {target.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pdf", action="store_true", help="also print notes.pdf with headless Chrome")
    sys.exit(build(ap.parse_args().pdf))
