#!/usr/bin/env python3
"""Static site generator for the course website.

Source of truth:
  content/module-{1..8}.json   per-module lesson content
  content/site_content.py      hand-written pages (home, syllabus, about, glossary, quiz)

Output: HTML pages + assets at the project root.
Run: python build.py
"""
from __future__ import annotations

import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
sys.path.insert(0, CONTENT)

import site_content as SC  # noqa: E402
import labs_content as LC  # noqa: E402

COURSE = SC.COURSE
MODULES = []

TONE_TAG = {"key": "要点", "warn": "注意", "tip": "提示", "note": "说明"}


# ---------------------------------------------------------------- utilities
def esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def inline(text: str) -> str:
    """Escape then apply **bold** / `code` markup."""
    out = esc(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


def plain(text: str) -> str:
    return re.sub(r"[*`]", "", str(text))


def slug_anchor(prefix: str, n: int) -> str:
    return f"{prefix}-{n}"


# ---------------------------------------------------------------- blocks
def render_blocks(blocks) -> str:
    out = []
    for b in blocks or []:
        kind = b.get("kind")
        if kind == "p":
            out.append(f'<p class="p">{inline(b["text"])}</p>')
        elif kind == "ul":
            items = "".join(f"<li>{inline(i)}</li>" for i in b["items"])
            out.append(f'<ul class="list">{items}</ul>')
        elif kind == "cards":
            cards = "".join(
                f'<div class="card"><span class="card-num">{esc(c.get("num", ""))}</span>'
                f'<h4>{inline(c["title"])}</h4><p>{inline(c["text"])}</p></div>'
                for c in b["items"]
            )
            out.append(f'<div class="cards">{cards}</div>')
        elif kind == "compare":
            cols = []
            for side in ("left", "right"):
                s = b[side]
                items = "".join(f"<li>{inline(i)}</li>" for i in s["items"])
                cols.append(
                    f'<div class="cmp cmp-{esc(s["tone"])}"><h4>{inline(s["title"])}</h4>'
                    f'<ul>{items}</ul></div>'
                )
            out.append(f'<div class="compare">{"".join(cols)}</div>')
        elif kind == "callout":
            tag = TONE_TAG.get(b["tone"], "说明")
            out.append(
                f'<aside class="callout callout-{esc(b["tone"])}">'
                f'<span class="callout-tag">{tag}</span>'
                f'<div><h4>{inline(b["title"])}</h4><p>{inline(b["text"])}</p></div></aside>'
            )
        elif kind == "steps":
            items = "".join(
                f'<li><span class="step-idx">{i:02d}</span><div>'
                f'<h4>{inline(s["title"])}</h4><p>{inline(s["text"])}</p></div></li>'
                for i, s in enumerate(b["items"], 1)
            )
            out.append(f'<ol class="steps">{items}</ol>')
        elif kind == "table":
            head = "".join(f"<th>{inline(h)}</th>" for h in b["head"])
            rows = "".join(
                "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>"
                for row in b["rows"]
            )
            out.append(
                f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead>'
                f"<tbody>{rows}</tbody></table></div>"
            )
        elif kind == "code":
            cap = ""
            if b.get("caption"):
                cap = f'<figcaption>{inline(b["caption"])}</figcaption>'
            lang = b.get("lang") or "text"
            out.append(
                f'<figure class="code">{cap}<pre class="code-pre" data-lang="{esc(lang)}">'
                f'<code>{esc(b["text"])}</code></pre></figure>'
            )
        elif kind == "checklist":
            items = "".join(f"<li>{inline(i)}</li>" for i in b["items"])
            out.append(f'<ul class="checklist">{items}</ul>')
        elif kind == "flow":
            items = "".join(
                f'<li><h4>{inline(s["title"])}</h4><p>{inline(s["text"])}</p></li>'
                for s in b["items"]
            )
            out.append(f'<ol class="flow">{items}</ol>')
        elif kind == "metrics":
            items = "".join(
                f'<div class="metric"><strong>{inline(m["value"])}</strong>'
                f'<span>{inline(m["label"])}</span></div>'
                for m in b["items"]
            )
            out.append(f'<div class="metrics">{items}</div>')
        elif kind == "quote":
            cite = f'<cite>{inline(b["cite"])}</cite>' if b.get("cite") else ""
            out.append(f'<blockquote class="quote"><p>{inline(b["text"])}</p>{cite}</blockquote>')
        else:
            raise ValueError(f"unknown block kind: {kind}")
    return "\n".join(out)


def block_text(blocks) -> str:
    """Plain text used for the search index."""
    parts = []
    for b in blocks or []:
        for key in ("text", "title"):
            if isinstance(b.get(key), str):
                parts.append(b[key])
        if isinstance(b.get("items"), list):
            for it in b["items"]:
                if isinstance(it, str):
                    parts.append(it)
                elif isinstance(it, dict):
                    parts.extend(str(it.get(k, "")) for k in ("title", "text", "value", "label"))
        for side in ("left", "right"):
            if isinstance(b.get(side), dict):
                parts.append(str(b[side].get("title", "")))
                parts.extend(b[side].get("items", []))
        if isinstance(b.get("head"), list):
            parts.extend(b["head"])
        if isinstance(b.get("rows"), list):
            for row in b["rows"]:
                parts.extend(row)
    return plain(" ".join(p for p in parts if p))


# ---------------------------------------------------------------- chrome
def head(title: str, desc: str, page_class: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230E5B43'/%3E%3Ctext x='16' y='22' font-family='Helvetica,Arial' font-size='14' font-weight='700' fill='%23FBFAF7' text-anchor='middle'%3EAI%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="assets/css/site.css">
</head>
<body class="{page_class}">
<a class="skip" href="#main">跳到正文</a>
"""


def module_menu(current: int | None = None) -> str:
    out = []
    for m in MODULES:
        cls = " is-current" if current == m["id"] else ""
        out.append(
            f'<a class="nav-menu-item{cls}" href="module-{m["id"]}.html">'
            f'<span class="mm-day">D{m["day"]}</span>'
            f'<span class="mm-body"><strong>{esc(m["no"])}　{esc(m["title"])}</strong>'
            f'<em>{esc(m["time"])} · {esc(m["duration"])}</em></span></a>'
        )
    return "".join(out)


def header(active: str, current: int | None = None) -> str:
    def a(href, label, key):
        cls = ' class="is-active"' if active == key else ""
        return f'<a href="{href}"{cls}>{label}</a>'

    return f"""<header class="site-header" id="top">
  <div class="wrap header-inner">
    <a class="brand" href="index.html" aria-label="课程首页">
      <span class="brand-mark">AI</span>
      <span class="brand-text"><strong>AI辅助研发提效</strong><em>课程教学网站</em></span>
    </a>
    <nav class="nav" id="site-nav" aria-label="主导航">
      {a("index.html", "首页", "home")}
      {a("syllabus.html", "课程大纲", "syllabus")}
      <div class="nav-drop" data-drop>
        <button class="nav-drop-btn" type="button" aria-expanded="false" aria-controls="mod-menu">
          八模块<span class="caret" aria-hidden="true"></span>
        </button>
        <div class="nav-menu" id="mod-menu">{module_menu(current)}</div>
      </div>
      {a("labs.html", "实操工坊", "labs")}
      {a("cases.html", "案例库", "cases")}
      {a("resources.html", "速查资源", "resources")}
      {a("glossary.html", "术语表", "glossary")}
      {a("quiz.html", "自测", "quiz")}
    </nav>
    <div class="header-side">
      <a class="progress-pill" href="syllabus.html" data-progress hidden aria-label="学习进度">
        <span data-progress-num>0</span><em>/8</em>
      </a>
      <button class="nav-toggle" type="button" aria-label="打开导航" aria-expanded="false" aria-controls="site-nav">
        <span></span><span></span>
      </button>
    </div>
  </div>
</header>
"""


def footer() -> str:
    mods = "".join(
        f'<a href="module-{m["id"]}.html">D{m["day"]} · {esc(m["title"])}</a>' for m in MODULES
    )
    return f"""<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-brand">
      <span class="brand-mark">AI</span>
      <p><strong>{esc(COURSE["title"])}</strong><br>{esc(COURSE["org"])} · 一线技术人员培训</p>
    </div>
    <div class="footer-col">
      <h5>课程</h5>
      <a href="syllabus.html">课程大纲</a><a href="labs.html">实操工坊</a>
      <a href="cases.html">案例库</a><a href="quiz.html">自测闯关</a>
    </div>
    <div class="footer-col">
      <h5>八个模块</h5>
      {mods}
    </div>
    <div class="footer-col">
      <h5>资料</h5>
      <a href="resources.html">速查表与模板</a><a href="glossary.html">术语表</a>
      <a href="about.html">讲师与课程说明</a><a href="search.html">站内检索</a>
    </div>
  </div>
  <div class="wrap footer-base">
    <span>内容整理自两天课程课件（共 {COURSE["slides"]} 页）· 内部培训使用</span>
    <span>{esc(COURSE["instructor"])} · {esc(COURSE["days"])}</span>
  </div>
</footer>
<button class="to-top" type="button" data-to-top aria-label="回到顶部">↑</button>
<script src="assets/js/site.js" defer></script>
</body>
</html>
"""


def page(title, desc, active, body, current=None, page_class="") -> str:
    return head(title, desc, page_class) + header(active, current) + f'<main id="main">\n{body}\n</main>' + footer()


def write(name: str, content: str) -> None:
    path = os.path.join(ROOT, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    print(f"  wrote {name} ({len(content):,} bytes)")


# ---------------------------------------------------------------- shared pieces
def section_header(kicker: str, title: str, lead: str, num: str = "") -> str:
    n = f'<span class="sec-num">{num}</span>' if num else ""
    return (
        f'<div class="sec-head">{n}<div><p class="kicker">{esc(kicker)}</p>'
        f'<h2>{inline(title)}</h2><p class="lead">{inline(lead)}</p></div></div>'
    )


DAY_CN = {1: "第一天", 2: "第二天"}


def module_card(m) -> str:
    return f"""<a class="module-card" href="module-{m['id']}.html" data-day="{m['day']}">
  <span class="mc-day">{DAY_CN[m['day']]} · Day {m['day']}</span>
  <span class="mc-no">{esc(m['no'])}</span>
  <h3>{esc(m['title'])}</h3>
  <p>{esc(m['subtitle'])}</p>
  <span class="mc-foot"><em>{esc(m['time'])} · {esc(m['duration'])}</em><span class="mc-arrow" aria-hidden="true">→</span></span>
</a>"""


def mini_module(m) -> str:
    return f"""<a class="mini-mod" href="module-{m['id']}.html">
  <span class="mm-index">{m['id']:02d}</span>
  <span class="mm-text"><strong>{esc(m['title'])}</strong><em>{esc(m['time'])} · {esc(m['duration'])}</em></span>
  <span class="mm-arrow" aria-hidden="true">→</span>
</a>"""


# ---------------------------------------------------------------- home
def build_home() -> None:
    stats = "".join(
        f'<div><strong>{esc(v)}</strong><span>{esc(k)}</span></div>' for k, v in SC.HOME["stats"]
    )
    pains = "".join(
        f'<article class="pain"><span class="pain-no">{i:02d}</span>'
        f'<h3>{inline(p["title"])}</h3><p>{inline(p["text"])}</p></article>'
        for i, p in enumerate(SC.HOME["pains"], 1)
    )
    day1 = "".join(mini_module(m) for m in MODULES if m["day"] == 1)
    day2 = "".join(mini_module(m) for m in MODULES if m["day"] == 2)
    abilities = "".join(
        f'<article class="ability"><span class="ability-no">{a["num"]}</span>'
        f'<h3>{inline(a["title"])}</h3><p>{inline(a["text"])}</p></article>'
        for a in SC.HOME["abilities"]
    )
    audience = "".join(
        f"<tr><td>{inline(r[0])}</td><td>{inline(r[1])}</td></tr>" for r in SC.HOME["audience"]
    )

    body = f"""
<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <p class="eyebrow">{esc(COURSE["org"])} · {esc(COURSE["audience"])}培训</p>
      <h1>AI辅助研发提效<br><span>与智能体应用实战</span></h1>
      <p class="hero-lead">第一天把 AI 用进需求、编码、测试、评审的日常流程；第二天把大模型装配成能自己规划、调用工具、完成任务的智能体。两天八个模块，从“会用工具”走到“建成系统”。</p>
      <div class="hero-actions">
        <a class="btn btn-primary" href="syllabus.html">查看课程大纲</a>
        <a class="btn btn-ghost" href="module-1.html">从模块一开始</a>
      </div>
      <dl class="hero-meta">
        <div><dt>课时</dt><dd>2天 · 12小时</dd></div>
        <div><dt>模块</dt><dd>8个</dd></div>
        <div><dt>课件</dt><dd>{COURSE["slides"]}页</dd></div>
        <div><dt>主讲</dt><dd>{esc(COURSE["instructor"])}</dd></div>
      </dl>
    </div>
    <aside class="hero-card" aria-label="两天路线">
      <p class="hc-label">两天路线</p>
      <div class="hc-day">
        <span class="hc-badge">DAY 1</span>
        <strong>用起来</strong>
        <p>概念速通 · AI编码智能体 · 全栈借力与MCP · 团队规范与安全红线 · Harness工程</p>
      </div>
      <div class="hc-day">
        <span class="hc-badge">DAY 2</span>
        <strong>建起来</strong>
        <p>智能体应用构建 · 提示词工程 · 综合实战路演 · 保密前提下的AI办公</p>
      </div>
      <p class="hc-foot">09:00–17:30 · 案例与实操约占 60%</p>
      <a class="hc-link" href="syllabus.html">两天完整时间表 <span aria-hidden="true">→</span></a>
    </aside>
  </div>
</section>

<section class="stats-strip" aria-label="课程数据">
  <div class="wrap stats-grid">{stats}</div>
</section>

<section class="band" id="why">
  <div class="wrap">
    <div class="band-head">
      <p class="eyebrow">课程缘起</p>
      <h2>工具已经装好了，差距在“怎么用进流程”</h2>
      <p class="band-lead">这场培训不是讲 AI 是什么，而是回应一线团队真实存在的六个卡点——每一条都对应后面某个模块的具体方法。</p>
    </div>
    <div class="pains">{pains}</div>
  </div>
</section>

<section class="band band-alt" id="route">
  <div class="wrap">
    <div class="band-head">
      <p class="eyebrow">两天八模块</p>
      <h2>第一天练“用起来”，第二天练“建起来”</h2>
      <p class="band-lead">上午讲方法、下午做产出，每个模块都以一场动手实操收尾，产出直接进入当天的复盘与第二天的实战。</p>
    </div>
    <div class="route-grid">
      <div class="route-col">
        <div class="route-head"><span class="route-day">DAY 1</span><h3>AI辅助研发提效实战</h3><p>把 AI 用进日常研发流程</p></div>
        {day1}
      </div>
      <div class="route-col">
        <div class="route-head"><span class="route-day">DAY 2</span><h3>智能体应用构建与保密办公</h3><p>把大模型装配成能干活的系统</p></div>
        {day2}
      </div>
    </div>
  </div>
</section>

<section class="band" id="abilities">
  <div class="wrap">
    <div class="band-head">
      <p class="eyebrow">学习成果</p>
      <h2>两天之后，你应该能做到这五件事</h2>
      <p class="band-lead">这五条既是课程目标，也是回岗后的验收标准。</p>
    </div>
    <div class="abilities">{abilities}</div>
  </div>
</section>

<section class="band band-alt" id="format">
  <div class="wrap format-grid">
    <div>
      <p class="eyebrow">课堂方式</p>
      <h2>三分讲、七分练，混编小组作战</h2>
      <div class="format-items">
        <div><strong>60%</strong><span>案例与实操占比，每个模块都有一场动手产出</span></div>
        <div><strong>5–6组</strong><span>约 30 人按岗位混编，开发、算法、平台、数据、骨干同组</span></div>
        <div><strong>每天6小时</strong><span>上午 09:00–12:00，下午 14:30–17:30，茶歇与午休固定</span></div>
      </div>
    </div>
    <div class="audience-card">
      <p class="side-label">培训对象与侧重</p>
      <table class="mini-table"><tbody>{audience}</tbody></table>
    </div>
  </div>
</section>

<section class="band" id="teacher">
  <div class="wrap teacher-grid">
    <div class="teacher-mark" aria-hidden="true">关</div>
    <div>
      <p class="eyebrow">主讲</p>
      <h2>{esc(COURSE["instructor"])}</h2>
      <p class="band-lead">{inline(SC.HOME["instructor_note"])}</p>
      <p class="teacher-meta">两天课程 · 八场实操 · 六份方法资产　|　课程咨询与素材更新请见 <a href="about.html">课程说明</a></p>
    </div>
  </div>
</section>

<section class="cta-band">
  <div class="wrap cta-inner">
    <div><p class="eyebrow">开始学习</p><h2>从模块一开始：先看清边界，再谈提效</h2></div>
    <div class="cta-actions">
      <a class="btn btn-light" href="module-1.html">进入模块一</a>
      <a class="btn btn-outline-light" href="search.html">站内检索</a>
    </div>
  </div>
</section>
"""
    write("index.html", page(
        f"{COURSE['title']} · 课程教学网站",
        f"{COURSE['org']}两天内部培训：八个模块、八场实操，从AI编码提效到智能体应用构建与保密办公。",
        "home", body, page_class="page-home"))


# ---------------------------------------------------------------- syllabus
def build_syllabus() -> None:
    def sched(rows):
        out = []
        for r in rows:
            kind = r[0]
            cls = "row-break" if kind in ("茶歇", "午休") else ""
            out.append(
                f'<tr class="{cls}"><td class="t-time">{esc(r[1])}</td>'
                f'<td class="t-kind">{esc(r[0])}</td><td>{esc(r[2])}</td><td class="t-dur">{esc(r[3])}</td></tr>'
            )
        return "".join(out)

    day1_rows = sched(SC.SYLLABUS["day1"])
    day2_rows = sched(SC.SYLLABUS["day2"])

    overview = []
    for m in MODULES:
        pts = "".join(f"<li>{inline(s['title'])}</li>" for s in m["sections"])
        overview.append(f"""<article class="syl-mod" id="m{m['id']}">
  <div class="syl-head">
    <span class="syl-no">{esc(m['no'])}</span>
    <div class="syl-title"><h3><a href="module-{m['id']}.html">{esc(m['title'])}</a></h3>
      <p>{esc(m['subtitle'])}</p></div>
    <span class="syl-time">{esc(m['time'])}<em>{esc(m['duration'])}</em></span>
  </div>
  <p class="syl-goal">{inline(m['goal'])}</p>
  <ul class="syl-points">{pts}</ul>
  <a class="syl-link" href="module-{m['id']}.html">进入本模块 <span aria-hidden="true">→</span></a>
</article>""")

    goals = "".join(
        f'<article class="goal-col"><h3>{esc(g["title"])}</h3><ul class="list">'
        + "".join(f"<li>{inline(i)}</li>" for i in g["items"]) + "</ul></article>"
        for g in SC.SYLLABUS["goals"]
    )

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>课程大纲</span></nav>
    <p class="eyebrow">Curriculum</p>
    <h1>课程大纲</h1>
    <p class="page-lead">两天、八个模块、八场实操。第一天解决“用起来”，第二天解决“建起来”，全部内容基于公司统一 AI 能力与模型渠道。</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="#day1">第一天时间表</a>
      <a class="btn btn-ghost" href="#day2">第二天时间表</a>
    </div>
  </div>
</section>

<section class="band" id="day1">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">Day 1 · 09:00–17:30</p>
      <h2>第一天：AI辅助研发提效实战</h2>
      <p class="band-lead">从概念速通到 Harness 工程，四个模块逐层把 AI 嵌入研发流程。</p></div>
    <div class="table-wrap sched-wrap"><table class="sched">
      <thead><tr><th>时间</th><th>环节</th><th>内容</th><th>时长</th></tr></thead>
      <tbody>{day1_rows}</tbody></table></div>
  </div>
</section>

<section class="band band-alt" id="day2">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">Day 2 · 09:00–17:30</p>
      <h2>第二天：智能体应用构建与保密办公</h2>
      <p class="band-lead">从工具调用、RAG、工作流到提示词评测，最后回到保密前提下的日常办公。</p></div>
    <div class="table-wrap sched-wrap"><table class="sched">
      <thead><tr><th>时间</th><th>环节</th><th>内容</th><th>时长</th></tr></thead>
      <tbody>{day2_rows}</tbody></table></div>
  </div>
</section>

<section class="band" id="modules">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">模块总览</p><h2>八个模块，一张地图</h2>
      <p class="band-lead">每个模块都标注了知识点清单、案例与实操，可单独进入复习。</p></div>
    <div class="syl-list">{"".join(overview)}</div>
  </div>
</section>

<section class="band band-alt" id="goals">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">培训目标</p><h2>知识、能力、态度三个维度</h2></div>
    <div class="goal-grid">{goals}</div>
  </div>
</section>
"""
    write("syllabus.html", page("课程大纲 · " + COURSE["title"],
                                "两天八个模块的完整时间表、知识点清单与培训目标。",
                                "syllabus", body))


# ---------------------------------------------------------------- module pages
def build_module(m, prev_m, next_m) -> None:
    toc = []
    for i, s in enumerate(m["sections"], 1):
        toc.append(f'<li><a href="#s{i}"><span>{i:02d}</span>{esc(s["title"])}</a></li>')
    toc.append('<li><a href="#case"><span>★</span>案例：' + esc(m["case"]["title"]) + "</a></li>")
    toc.append('<li><a href="#lab"><span>◎</span>实操：' + esc(m["lab"]["title"]) + "</a></li>")
    toc.append('<li><a href="#takeaways"><span>✓</span>本模块要点</a></li>')
    toc.append('<li><a href="#cheatsheet"><span>▤</span>一页速查</a></li>')

    map_cards = "".join(
        f'<div class="map-card"><span>{esc(c["code"])}</span><h4>{inline(c["title"])}</h4>'
        f'<p>{inline(c["desc"])}</p></div>'
        for c in m["map"]
    )
    outcomes = "".join(f"<li>{inline(o)}</li>" for o in m["outcomes"])

    secs = []
    for i, s in enumerate(m["sections"], 1):
        secs.append(f"""<section class="lesson" id="s{i}">
  <div class="sec-head"><span class="sec-num">{i:02d}</span><div>
    <p class="kicker">{esc(s["kicker"])}</p>
    <h2>{inline(s["title"])}</h2>
    <p class="lead">{inline(s["lead"])}</p></div></div>
  {render_blocks(s["blocks"])}
</section>""")

    case = m["case"]
    case_bg = "".join(f"<p>{inline(x)}</p>" for x in case["background"])
    case_steps = "".join(
        f'<li><span class="step-idx">{i:02d}</span><div><p>{inline(x)}</p></div></li>'
        for i, x in enumerate(case["approach"], 1))
    metrics = "".join(
        f'<div class="metric"><strong>{inline(r["value"])}</strong><span>{inline(r["label"])}</span></div>'
        for r in case["results"])
    lessons = "".join(f"<li>{inline(x)}</li>" for x in case["lessons"])

    lab = m["lab"]
    lab_steps = "".join(
        f'<li><span class="step-idx">{i:02d}</span><div><h4>{inline(s["title"])}</h4>'
        f'<p>{inline(s["text"])}</p></div></li>'
        for i, s in enumerate(lab["steps"], 1))
    lab_deliver = "".join(f"<li>{inline(x)}</li>" for x in lab["deliverables"])
    lab_criteria = "".join(f"<li>{inline(x)}</li>" for x in lab["criteria"])

    takeaways = "".join(f"<li>{inline(x)}</li>" for x in m["takeaways"])
    cheats = "".join(
        f'<div class="cheat"><h4>{inline(c["title"])}</h4><ul>'
        + "".join(f"<li>{inline(i)}</li>" for i in c["items"]) + "</ul></div>"
        for c in m["cheatsheet"])

    prev_link = (f'<a class="pager prev" href="module-{prev_m["id"]}.html"><span>上一模块</span>'
                 f'<strong>{esc(prev_m["no"])}　{esc(prev_m["title"])}</strong></a>') if prev_m else \
        '<a class="pager prev" href="syllabus.html"><span>返回</span><strong>课程大纲</strong></a>'
    next_link = (f'<a class="pager next" href="module-{next_m["id"]}.html"><span>下一模块</span>'
                 f'<strong>{esc(next_m["no"])}　{esc(next_m["title"])}</strong></a>') if next_m else \
        '<a class="pager next" href="quiz.html"><span>下一步</span><strong>自测闯关</strong></a>'

    body = f"""
<nav class="crumbs wrap" aria-label="面包屑">
  <a href="index.html">首页</a><span>/</span><a href="syllabus.html">课程大纲</a>
  <span>/</span><span>{esc(m["no"])}</span>
</nav>

<header class="mod-hero" data-day="{m['day']}">
  <div class="wrap">
    <div class="mod-hero-top">
      <p class="eyebrow">{DAY_CN[m['day']]} · {esc(m['time'])} · {esc(m['duration'])}</p>
      <h1><span class="mh-no">{esc(m['no'])}</span>{esc(m['title'])}</h1>
      <p class="mod-sub">{esc(m['subtitle'])}</p>
    </div>
    <div class="mod-goal">
      <p class="side-label">本模块目标</p>
      <p class="goal-text">{inline(m['goal'])}</p>
      <ul class="outcome-list">{outcomes}</ul>
    </div>
  </div>
</header>

<div class="wrap mod-layout">
  <aside class="mod-side" aria-label="本模块目录">
    <details class="side-details" open>
      <summary class="side-label">本模块目录</summary>
      <ol class="side-toc">{"".join(toc)}</ol>
    </details>
    <div class="side-actions">
      <button class="btn btn-small btn-ghost" type="button" data-complete="{m['id']}" data-complete-label="标记已学完">标记已学完</button>
      <a class="btn btn-small btn-ghost" href="quiz.html?m={m['id']}">本模块自测</a>
    </div>
  </aside>

  <article class="mod-body">
    <section class="map-block">
      <div class="sec-head"><span class="sec-num">◎</span><div>
        <p class="kicker">学习地图</p><h2>本模块的{SC.CN_NUM.get(len(m["map"]), len(m["map"]))}个抓手</h2>
        <p class="lead">先看全景，再逐节深入——每一节都能独立复习。</p></div></div>
      <div class="map-grid">{map_cards}</div>
    </section>
    {"".join(secs)}

    <section class="lesson case-block" id="case">
      <div class="sec-head"><span class="sec-num">★</span><div>
        <p class="kicker">{esc(case['kicker'])}</p><h2>{inline(case['title'])}</h2>
        <p class="lead">从背景到做法再到结果，重点看“哪些动作带来了变化”。</p></div></div>
      <div class="case-grid">
        <div class="case-col"><h4>背景</h4>{case_bg}</div>
        <div class="case-col"><h4>做法</h4><ol class="steps compact">{case_steps}</ol></div>
      </div>
      <div class="metrics case-metrics">{metrics}</div>
      <div class="case-lessons"><h4>关键经验</h4><ul class="list">{lessons}</ul></div>
    </section>

    <section class="lesson lab-block" id="lab">
      <div class="sec-head"><span class="sec-num">◎</span><div>
        <p class="kicker">{esc(lab['kicker'])} · {esc(lab['duration'])}</p><h2>{inline(lab['title'])}</h2>
        <p class="lead">{inline(lab['goal'])}</p></div></div>
      <ol class="steps">{lab_steps}</ol>
      <div class="lab-meta">
        <div><h4>交付物</h4><ul class="checklist">{lab_deliver}</ul></div>
        <div><h4>验收要点</h4><ul class="list">{lab_criteria}</ul></div>
      </div>
    </section>

    <section class="lesson takeaways" id="takeaways">
      <p class="kicker">本模块要点</p>
      <h2>带走这 {len(m['takeaways'])} 条</h2>
      <ol class="take-list">{takeaways}</ol>
    </section>

    <section class="lesson" id="cheatsheet">
      <div class="sec-head"><span class="sec-num">▤</span><div>
        <p class="kicker">一页速查</p><h2>贴在工位上的那一页</h2>
        <p class="lead">回顾时只看这一块，就够用了。</p></div></div>
      <div class="cheat-grid">{cheats}</div>
      <p class="cheat-more"><a href="resources.html">查看全部速查表与模板 <span aria-hidden="true">→</span></a></p>
    </section>

    <nav class="pager-row" aria-label="模块导航">{prev_link}{next_link}</nav>
  </article>
</div>
"""
    write(f"module-{m['id']}.html", page(
        f"{m['no']} {m['title']} · {COURSE['title']}",
        f"{m['no']}：{m['subtitle']}。{plain(m['goal'])}",
        "modules", body, current=m["id"], page_class="page-module"))


# ---------------------------------------------------------------- labs
def prompt_card(p, idx: int) -> str:
    title = re.sub(r"^P\d+\s+", "", p["title"])
    return f"""<article class="prompt">
  <div class="prompt-head">
    <div class="prompt-title"><span class="prompt-tag">P{idx}</span>
      <h4>{inline(title)}</h4></div>
    <button class="copy-btn" type="button" data-copy aria-label="复制这条提示词">复制</button>
  </div>
  <p class="prompt-when"><span>何时用</span>{inline(p['when'])}</p>
  <pre class="prompt-body"><code>{esc(p['text'])}</code></pre>
</article>"""


def build_labs() -> None:
    tiles = []
    for lab in LC.LABS:
        m = MODULES[lab["id"] - 1]
        tiles.append(f"""<a class="lab-tile" href="#lab-{lab['id']}" data-day="{m['day']}">
  <span class="lt-top"><span class="lt-no">{lab['no']}</span><span class="lt-dur">{esc(lab['duration'])}</span></span>
  <strong class="lt-title">{inline(lab['title'])}</strong>
  <span class="lt-foot"><span>{len(lab['steps'])} 步</span><span>{len(lab['prompts'])} 条提示词</span><span class="lt-arrow" aria-hidden="true">→</span></span>
</a>""")

    chips = "".join(
        f'<a class="lab-chip" href="#lab-{lab["id"]}" data-chip="{lab["id"]}">'
        f'<span>{lab["id"]:02d}</span>{esc(lab["no"])}</a>'
        for lab in LC.LABS)

    plays = []
    for lab in LC.LABS:
        mid = lab["id"]
        day = MODULES[mid - 1]["day"]
        prep = "".join(f"<li>{inline(x)}</li>" for x in lab["prep"])
        steps = "".join(
            f"""<li><span class="ps-n">{s['n']}</span><div><h4>{inline(s['title'])}</h4>
  <p class="ps-do">{inline(s['do'])}</p>
  <p class="ps-expect"><span>看到</span>{inline(s['expect'])}</p></div></li>"""
            for s in lab["steps"])
        prompts = "".join(prompt_card(p, i) for i, p in enumerate(lab["prompts"], 1))
        deliver = "".join(f"<li>{inline(x)}</li>" for x in lab["deliverables"])
        criteria = "".join(f"<li>{inline(x)}</li>" for x in lab["criteria"])
        pitfalls = "".join(f"<li>{inline(x)}</li>" for x in lab["pitfalls"])
        plays.append(f"""<section class="lab-play" id="lab-{mid}" data-day="{day}" data-lab="{mid}">
  <header class="play-head">
    <span class="ph-index" aria-hidden="true">{mid:02d}</span>
    <div class="ph-main">
      <p class="play-kicker"><span class="pk-no">{mid:02d}</span>{esc(lab['no'])} · {esc(lab['duration'])} · <a href="module-{mid}.html#lab">对应讲义</a></p>
      <h2>{inline(lab['title'])}</h2>
      <p class="play-scene">{inline(lab['scene'])}</p>
    </div>
    <dl class="ph-meta">
      <div><dt>步骤</dt><dd>{len(lab['steps'])}</dd></div>
      <div><dt>提示词</dt><dd>{len(lab['prompts'])}</dd></div>
      <div><dt>时长</dt><dd>{esc(lab['duration'])}</dd></div>
    </dl>
  </header>
  <div class="play-cols">
    <div class="play-main">
      <div class="play-block"><p class="play-label">准备</p><ul class="prep-list">{prep}</ul></div>
      <div class="play-block"><p class="play-label">操作步骤</p><ol class="play-steps">{steps}</ol></div>
      <div class="play-block"><p class="play-label">提示词 · 可直接复制</p>
        <p class="play-hint">尖括号 <code>&lt;…&gt;</code> 处换成你自己的项目信息；一条提示词只做一件事，确认输出再进下一步。</p>
        <div class="prompts">{prompts}</div>
      </div>
    </div>
    <aside class="play-side">
      <div class="side-card">
        <div class="side-block"><h4>交付物</h4><ul class="checklist">{deliver}</ul></div>
        <div class="side-block"><h4>验收要点</h4><ul class="list">{criteria}</ul></div>
      </div>
      <a class="side-link" href="module-{mid}.html#lab">回到讲义中的实操小节 <span aria-hidden="true">→</span></a>
    </aside>
  </div>
  <div class="pitfalls"><h4>常见踩坑</h4><ul>{pitfalls}</ul></div>
</section>""")

    rhythm = "".join(
        f'<li><span class="rh-n">{i:02d}</span><h4>{inline(t)}</h4><p>{inline(d)}</p></li>'
        for i, (t, d) in enumerate([
            ("先看验收", "先读交付物与验收要点，再决定投入多少时间、砍掉哪些范围。"),
            ("按步粘贴", "一条提示词只做一件事；把 <…> 换成自己的项目信息。"),
            ("对照验收", "让 AI 逐条给证据，跑不通就带着报错回去，别让它「再看看」。"),
            ("组内互评", "用同一套标准互相挑刺，记录必须修改项，比自我感觉可靠。"),
        ], 1))

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>实操工坊</span></nav>
    <p class="eyebrow">Workshops</p>
    <h1>实操工坊</h1>
    <p class="page-lead">八个模块、八场实操。每场都有可直接复制的提示词与逐步操作：照着做，就能在 30–85 分钟里跑出可带走的产出。</p>
    <div class="stats-inline">
      <span><strong>8</strong>场实操</span><span><strong>{sum(len(l["prompts"]) for l in LC.LABS)}</strong>条提示词</span><span><strong>60%</strong>课堂时间</span><span><strong>5–6</strong>人一组</span>
    </div>
  </div>
</section>

<section class="band band-tight">
  <div class="wrap">
    <div class="band-head band-head-row">
      <div><p class="eyebrow">怎么做</p><h2>每场实操都遵循同一套节奏</h2></div>
      <p class="band-aside">先复述、再确认、后自检：一条提示词只做一件事。</p>
    </div>
    <ol class="rhythm">{rhythm}</ol>
  </div>
</section>

<section class="band band-alt band-tight">
  <div class="wrap">
    <div class="band-head band-head-row">
      <div><p class="eyebrow">全部实操</p><h2>八场实操清单</h2></div>
      <p class="band-aside">点开任意一场，直接跳到步骤与提示词。</p>
    </div>
    <div class="lab-grid">{"".join(tiles)}</div>
  </div>
</section>

<div class="lab-switch-wrap">
  <nav class="wrap lab-switch" aria-label="实操快速跳转">{chips}</nav>
</div>

<section class="band lab-playbook">
  <div class="wrap">
    {"".join(plays)}
  </div>
</section>
"""
    write("labs.html", page("实操工坊 · " + COURSE["title"],
                            "八场实操的提示词与逐步操作：每场都能照着做，含交付物与验收标准。",
                            "labs", body, page_class="page-labs"))


# ---------------------------------------------------------------- cases
def build_cases() -> None:
    cards = []
    for m in MODULES:
        c = m["case"]
        results = "".join(f'<div class="metric"><strong>{inline(r["value"])}</strong>'
                          f'<span>{inline(r["label"])}</span></div>' for r in c["results"])
        bg = "".join(f"<p>{inline(x)}</p>" for x in c["background"])
        approach = "".join(f"<li>{inline(x)}</li>" for x in c["approach"])
        lessons = "".join(f"<li>{inline(x)}</li>" for x in c["lessons"])
        cards.append(f"""<article class="case-card" data-day="{m['day']}" id="case-{m['id']}">
  <p class="case-kicker">{esc(c['kicker'])} · {esc(m['no'])}</p>
  <h3>{inline(c['title'])}</h3>
  <div class="metrics">{results}</div>
  <div class="case-body">
    <div><h4>背景</h4>{bg}</div>
    <div><h4>做法</h4><ul class="list">{approach}</ul></div>
  </div>
  <div class="case-take"><h4>关键经验</h4><ul class="list">{lessons}</ul></div>
  <a class="lab-link" href="module-{m['id']}.html#case">在模块{esc(SC.CN_NUM[m['id']])}中查看完整拆解 <span aria-hidden="true">→</span></a>
</article>""")

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>案例库</span></nav>
    <p class="eyebrow">Cases</p>
    <h1>案例库</h1>
    <p class="page-lead">六个案例、两条场景推演。重点不在“他们做成了什么”，而在“哪几个动作带来了变化”。</p>
  </div>
</section>
<section class="band">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">读案例的方法</p><h2>先看数字，再看动作</h2>
      <p class="band-lead">每个案例都按“背景—做法—结果—经验”排列，读完请回答：如果换到我们团队，第一步做什么？</p></div>
    <div class="cases-grid">{"".join(cards)}</div>
  </div>
</section>
"""
    write("cases.html", page("案例库 · " + COURSE["title"],
                             "AI编码提效与智能体落地的六个案例与经验拆解。",
                             "cases", body, page_class="page-cases"))


# ---------------------------------------------------------------- resources
def build_resources() -> None:
    groups = []
    for m in MODULES:
        items = "".join(
            f'<div class="cheat"><h4>{inline(c["title"])}</h4><ul>'
            + "".join(f"<li>{inline(i)}</li>" for i in c["items"]) + "</ul></div>"
            for c in m["cheatsheet"])
        groups.append(f"""<article class="res-group" id="res-m{m['id']}">
  <div class="res-head"><span class="res-no">{m['id']:02d}</span>
    <div><h3>{esc(m['no'])}　{esc(m['title'])}</h3><p>{esc(m['subtitle'])}</p></div>
    <a class="res-link" href="module-{m['id']}.html">模块页 <span aria-hidden="true">→</span></a></div>
  <div class="cheat-grid">{items}</div>
</article>""")

    tpl = []
    for t in SC.RESOURCES["templates"]:
        tpl.append(f"""<article class="tpl">
  <div class="tpl-head"><h3>{inline(t['title'])}</h3><p>{inline(t['desc'])}</p></div>
  <figure class="code"><figcaption>{inline(t['caption'])}</figcaption>
    <pre class="code-pre"><code>{esc(t['text'])}</code></pre></figure>
</article>""")

    redlines = "".join(f"<li>{inline(x)}</li>" for x in SC.RESOURCES["redlines"])

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>速查资源</span></nav>
    <p class="eyebrow">Reference</p>
    <h1>速查资源</h1>
    <p class="page-lead">把八节课的清单压缩成八页速查，外加五份可直接复制的模板与一张红线清单。建议打印后贴在工位。</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="#templates">拿模板</a>
      <a class="btn btn-ghost" href="#redlines">看红线</a>
    </div>
  </div>
</section>

<section class="band" id="cheats">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">一页速查</p><h2>按模块归档的清单</h2>
      <p class="band-lead">每条都可以在对应模块里找到出处与讲解。</p></div>
    {"".join(groups)}
  </div>
</section>

<section class="band band-alt" id="templates">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">模板</p><h2>五份可以直接复制的模板</h2>
      <p class="band-lead">占位符用尖括号标出，替换成自己团队的内容即可。</p></div>
    {"".join(tpl)}
  </div>
</section>

<section class="band" id="redlines">
  <div class="wrap redline-grid">
    <div>
      <p class="eyebrow">红线</p>
      <h2>不可逾越的三条线</h2>
      <p class="band-lead">违反任何一条，提效的收益都不足以抵消风险。</p>
      <a class="btn btn-ghost" href="module-3.html#s1">回到模块三 · 安全红线</a>
    </div>
    <ul class="redline-list">{redlines}</ul>
  </div>
</section>
"""
    write("resources.html", page("速查资源 · " + COURSE["title"],
                                 "八个模块的速查清单、可直接复制的五份模板与三条安全红线。",
                                 "resources", body, page_class="page-resources"))


# ---------------------------------------------------------------- glossary
def build_glossary() -> None:
    groups = []
    for g in SC.GLOSSARY:
        terms = "".join(
            f'<div class="term" id="term-{esc(t["en"].lower().replace(" ", "-"))}">'
            f'<h3>{inline(t["zh"])}'
            + (f'<em>{esc(t["en"])}</em>' if t["en"].lower() != t["zh"].lower() else "")
            + "</h3>"
            f'<p>{inline(t["def"])}</p>'
            f'<span class="term-ref">见 <a href="module-{t["mod"]}.html#s{t.get("sec", 1)}">'
            f'模块{esc(SC.CN_NUM[t["mod"]])}</a></span></div>'
            for t in g["terms"])
        groups.append(f"""<section class="gloss-group">
  <div class="gloss-head"><h2>{esc(g['title'])}</h2><p>{esc(g['desc'])}</p></div>
  <div class="term-grid">{terms}</div>
</section>""")

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>术语表</span></nav>
    <p class="eyebrow">Glossary</p>
    <h1>术语表</h1>
    <p class="page-lead">两天课程里反复出现的 {SC.GLOSSARY_COUNT} 个术语。卡住的时候先查这里，再回对应模块。</p>
    <div class="gloss-filter">
      <label class="sr-only" for="gloss-q">筛选术语</label>
      <input id="gloss-q" type="search" placeholder="输入关键词筛选，如：RAG、护栏、脱敏" autocomplete="off">
      <span class="gloss-count" data-gloss-count></span>
    </div>
  </div>
</section>
<section class="band">
  <div class="wrap gloss-wrap">{"".join(groups)}
    <p class="empty-hint" data-empty hidden>没有匹配的术语，换个关键词试试。</p>
  </div>
</section>
"""
    write("glossary.html", page("术语表 · " + COURSE["title"],
                                f"课程涉及的 {SC.GLOSSARY_COUNT} 个核心术语与一句话解释。",
                                "glossary", body, page_class="page-glossary"))


# ---------------------------------------------------------------- quiz
def build_quiz() -> None:
    groups = []
    for g in SC.QUIZ:
        qs = []
        for i, q in enumerate(g["items"], 1):
            opts = "".join(
                f'<button class="q-opt" type="button" data-ok="{1 if j == q["answer"] else 0}">'
                f'<span class="q-key">{"ABCD"[j]}</span><span>{inline(o)}</span></button>'
                for j, o in enumerate(q["options"]))
            qs.append(f"""<li class="q-item" data-mod="{g['mod']}">
  <p class="q-text"><span class="q-no">{i:02d}</span>{inline(q["q"])}</p>
  <div class="q-opts">{opts}</div>
  <p class="q-exp" hidden>{inline(q["explain"])}</p>
</li>""")
        groups.append(f"""<section class="quiz-group" data-group="{g['mod']}">
  <div class="quiz-head"><p class="kicker">模块{esc(SC.CN_NUM[g['mod']])} · {esc(g['title'])}</p>
    <h2>先自测，再回看</h2></div>
  <ol class="quiz-list">{"".join(qs)}</ol>
</section>""")

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>自测</span></nav>
    <p class="eyebrow">Self-check</p>
    <h1>自测闯关</h1>
    <p class="page-lead">{SC.QUIZ_COUNT} 道题，覆盖八个模块的关键结论。选完立刻看到解析；答错的题，建议回对应模块的同一知识点再看一遍。</p>
    <div class="quiz-bar">
      <div class="quiz-score"><strong data-score>0</strong><span>/ {SC.QUIZ_COUNT} 已答对</span></div>
      <button class="btn btn-ghost btn-small" type="button" data-quiz-reset>重新开始</button>
    </div>
  </div>
</section>
<section class="band">
  <div class="wrap">
    <div class="quiz-wrap">{"".join(groups)}</div>
  </div>
</section>
"""
    write("quiz.html", page("自测闯关 · " + COURSE["title"],
                            f"{SC.QUIZ_COUNT} 道题检验两天课程的关键结论。",
                            "quiz", body, page_class="page-quiz"))


# ---------------------------------------------------------------- about
def build_about() -> None:
    audience = "".join(
        f"<tr><td><strong>{inline(r[0])}</strong></td><td>{inline(r[1])}</td></tr>"
        for r in SC.HOME["audience"])
    goals = "".join(
        f'<article class="goal-col"><h3>{esc(g["title"])}</h3><ul class="list">'
        + "".join(f"<li>{inline(i)}</li>" for i in g["items"]) + "</ul></article>"
        for g in SC.SYLLABUS["goals"])
    rules = "".join(f"<li>{inline(x)}</li>" for x in SC.ABOUT["rules"])
    faq = "".join(
        f'<details class="faq"><summary>{inline(f["q"])}</summary><p>{inline(f["a"])}</p></details>'
        for f in SC.ABOUT["faq"])

    body = f"""
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>课程说明</span></nav>
    <p class="eyebrow">About</p>
    <h1>课程说明</h1>
    <p class="page-lead">{inline(SC.ABOUT["intro"])}</p>
  </div>
</section>

<section class="band">
  <div class="wrap about-grid">
    <div class="teacher-card">
      <div class="teacher-mark" aria-hidden="true">关</div>
      <h2>{esc(COURSE["instructor"])}</h2>
      <p class="teacher-role">{esc(COURSE["org"])} · 一线技术人员</p>
      <p>{inline(SC.ABOUT["instructor"])}</p>
    </div>
    <div class="about-facts">
      <div><span>课程时长</span><strong>2天 · 12小时</strong></div>
      <div><span>模块数量</span><strong>8个模块</strong></div>
      <div><span>课件规模</span><strong>{COURSE["slides"]}页</strong></div>
      <div><span>授课对象</span><strong>约30人 · 混编5–6组</strong></div>
      <div><span>授课形式</span><strong>演示 + 案例 + 实操 + 路演</strong></div>
      <div><span>课堂节奏</span><strong>上午09:00–12:00 · 下午14:30–17:30</strong></div>
    </div>
  </div>
</section>

<section class="band band-alt">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">培训对象</p><h2>五类岗位，同一个课堂，各有侧重</h2></div>
    <div class="table-wrap"><table><thead><tr><th>岗位</th><th>学习侧重</th></tr></thead>
      <tbody>{audience}</tbody></table></div>
  </div>
</section>

<section class="band">
  <div class="wrap">
    <div class="band-head"><p class="eyebrow">培训目标</p><h2>知识、能力、态度</h2></div>
    <div class="goal-grid">{goals}</div>
  </div>
</section>

<section class="band band-alt">
  <div class="wrap two-col">
    <div>
      <p class="eyebrow">课堂约定</p>
      <h2>四条互动约定</h2>
      <ul class="list">{rules}</ul>
    </div>
    <div>
      <p class="eyebrow">常见问题</p>
      <h2>关于这门课</h2>
      <div class="faq-list">{faq}</div>
    </div>
  </div>
</section>
"""
    write("about.html", page("课程说明 · " + COURSE["title"],
                             "课程定位、讲师、培训对象、学习目标与课堂约定。",
                             "about", body, page_class="page-about"))


# ---------------------------------------------------------------- search
def build_search() -> None:
    body = """
<section class="page-head">
  <div class="wrap">
    <nav class="crumbs" aria-label="面包屑"><a href="index.html">首页</a><span>/</span><span>站内检索</span></nav>
    <p class="eyebrow">Search</p>
    <h1>站内检索</h1>
    <p class="page-lead">输入关键词，搜索全部知识点、速查表与术语。例如“护栏”“工具描述”“脱敏”“评测”。</p>
    <div class="search-box">
      <label class="sr-only" for="q">搜索课程内容</label>
      <input id="q" type="search" placeholder="输入关键词…" autocomplete="off" autofocus>
      <span class="search-hint" data-search-hint>共 0 条内容</span>
    </div>
    <div class="search-suggest"><span>试试：</span>
      <button type="button" data-suggest="工具描述">工具描述</button>
      <button type="button" data-suggest="护栏">护栏</button>
      <button type="button" data-suggest="RAG">RAG</button>
      <button type="button" data-suggest="脱敏">脱敏</button>
      <button type="button" data-suggest="评测">评测</button>
    </div>
  </div>
</section>
<section class="band">
  <div class="wrap"><div class="search-results" data-results></div></div>
</section>
<script src="assets/js/search-index.js" defer></script>
"""
    write("search.html", page("站内检索 · " + COURSE["title"],
                              "检索课程全部知识点、速查表与术语。",
                              "search", body, page_class="page-search"))


def build_search_index() -> None:
    entries = []
    for m in MODULES:
        for i, s in enumerate(m["sections"], 1):
            entries.append({
                "p": m["id"], "a": f"module-{m['id']}.html#s{i}",
                "t": plain(s["title"]), "k": plain(s["kicker"]),
                "l": plain(s["lead"]), "x": block_text(s["blocks"])[:600],
            })
        c = m["case"]
        entries.append({"p": m["id"], "a": f"module-{m['id']}.html#case",
                        "t": plain(c["title"]), "k": "案例",
                        "l": plain(c["background"][0]), "x": plain(" ".join(c["approach"]))[:400]})
        entries.append({"p": m["id"], "a": f"module-{m['id']}.html#lab",
                        "t": plain(m["lab"]["title"]), "k": "实操",
                        "l": plain(m["lab"]["goal"]), "x": ""})
    for lab in LC.LABS:
        entries.append({
            "p": lab["id"], "a": f"labs.html#lab-{lab['id']}",
            "t": plain(lab["title"]), "k": f"实操 · {lab['no']}",
            "l": plain(lab["scene"]),
            "x": plain(" ".join(p["title"] + " " + p["text"] for p in lab["prompts"]))[:700],
        })
    for g in SC.GLOSSARY:
        for t in g["terms"]:
            entries.append({"p": t["mod"], "a": f"glossary.html#term-{t['en'].lower().replace(' ', '-')}",
                            "t": plain(t["zh"]), "k": "术语 · " + plain(t["en"]),
                            "l": plain(t["def"]), "x": ""})
    for i, t in enumerate(SC.RESOURCES["templates"], 1):
        entries.append({"p": 0, "a": f"resources.html#templates", "t": plain(t["title"]),
                        "k": "模板", "l": plain(t["desc"]), "x": plain(t["text"])[:400]})
    payload = json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
    def js(s):
        return s.replace("\\", "\\\\").replace("'", "\\'")
    content = "window.SEARCH_INDEX = JSON.parse('" + js(payload) + "');\n"
    path = os.path.join(ROOT, "assets", "js", "search-index.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    print(f"  wrote assets/js/search-index.js ({len(entries)} entries)")


# ---------------------------------------------------------------- main
def main() -> None:
    global MODULES
    MODULES = load_modules()
    print(f"Loaded {len(MODULES)} modules")
    build_home()
    build_syllabus()
    for i, m in enumerate(MODULES):
        build_module(m, MODULES[i - 1] if i else None,
                     MODULES[i + 1] if i + 1 < len(MODULES) else None)
    build_labs()
    build_cases()
    build_resources()
    build_glossary()
    build_quiz()
    build_about()
    build_search()
    build_search_index()
    print("Build complete.")


def load_modules():
    mods = []
    for i in range(1, 9):
        path = os.path.join(CONTENT, f"module-{i}.json")
        if not os.path.exists(path):
            sys.exit(f"missing {path}")
        with open(path, encoding="utf-8") as fh:
            mods.append(json.load(fh))
    return mods


if __name__ == "__main__":
    main()
