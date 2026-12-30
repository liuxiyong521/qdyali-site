#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青岛雅丽咨询 · 官网静态构建脚本
--------------------------------
读取 content/ 下的 Markdown 文章（含 front-matter），生成纯静态 HTML 到 site/。
零第三方依赖，Python 3.8+ 即可运行。

用法：
    python build.py            # 构建全站
    python build.py --check    # 只校验文章格式，不写文件

文章 front-matter 示例（文件开头 --- 包围）：
    ---
    title: 标题
    date: 2026-12-29
    category: ISO认证        # 见 CATEGORIES
    tags: [ISO9001, 质量管理]
    summary: 一句话摘要（用于列表页与 SEO description）
    source: 信息来源名称（可选）
    source_url: 原文链接（可选）
    ---
    正文 Markdown...
"""
import os
import re
import sys
import html
import shutil
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT_DIR = os.path.join(ROOT, "content")
SITE_DIR = os.path.join(ROOT, "site")
POSTS_DIR = os.path.join(SITE_DIR, "posts")

SITE = {
    "name": "青岛雅丽咨询有限公司",
    "short": "雅丽咨询",
    "slogan": "聚焦政策导向 · 助推企业发展",
    "url": "https://liuxiyong521.github.io/qdyali-site",
    "address": "青岛市即墨区万丽国际广场B座730室",
    "phone": "15335326889",
    "email": "yalizixun@126.com",
    "website": "www.qdyalizixun.com",
}

# 资讯分类（顺序即导航/筛选顺序）
CATEGORIES = [
    {"key": "iso", "name": "体系认证", "desc": "ISO9001 / 14001 / 45001 / 16949 / 22163 等管理体系动态与实操解读"},
    {"key": "project", "name": "项目申报", "desc": "工信、科技、发改等部门项目资金申报通知与政策要点"},
    {"key": "policy", "name": "政策解读", "desc": "制造业转型升级、专精特新、高企、数字化相关政策拆解"},
    {"key": "company", "name": "公司动态", "desc": "雅丽咨询的服务案例、活动与最新消息"},
]
CAT_MAP = {c["key"]: c for c in CATEGORIES}


# ---------------------------------------------------------------- front-matter
def parse_front_matter(text):
    """解析 --- 包围的简单 YAML front-matter，返回 (meta, body)。"""
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    raw_meta, body = parts[1], parts[2]
    meta = {}
    for line in raw_meta.split("\n"):
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v.strip('"').strip("'")
    return meta, body.strip()


# ---------------------------------------------------------------- markdown
def inline_md(s):
    """行内：**粗体**、`代码`、[文字](链接)。"""
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def markdown_to_html(md):
    """够用的轻量 Markdown -> HTML（标题、段落、列表、引用、分隔线、粗体、链接）。"""
    lines = md.split("\n")
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        # 标题
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            lvl = min(len(m.group(1)) + 1, 4)  # 文章内 h1 归入 h2 层级
            out.append(f"<h{lvl}>{inline_md(m.group(2))}</h{lvl}>")
            i += 1
            continue
        # 分隔线
        if re.match(r"^(-{3,}|\*{3,})$", line.strip()):
            out.append("<hr>")
            i += 1
            continue
        # 引用
        if line.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(lines[i].lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + inline_md(" ".join(buf)) + "</blockquote>")
            continue
        # 无序列表
        if re.match(r"^\s*[-*]\s+", line):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline_md(x)}</li>" for x in items) + "</ul>")
            continue
        # 有序列表
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline_md(x)}</li>" for x in items) + "</ol>")
            continue
        # 段落
        buf = []
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|>\s?|-\s|\*\s|\d+\.\s)", lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline_md(" ".join(buf)) + "</p>")
    return "\n".join(out)


# ---------------------------------------------------------------- templates
def layout(title, body, desc="", active=""):
    nav_items = [
        ("index.html", "首页"),
        ("news.html", "资讯动态"),
        ("services.html", "服务体系"),
        ("about.html", "关于雅丽"),
        ("contact.html", "联系我们"),
    ]
    nav_html = "".join(
        f'<a href="{href}"{" class=\"active\"" if href == active else ""}>{label}</a>'
        for href, label in nav_items
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="index.html">
      <span class="brand-mark">雅丽</span>
      <span class="brand-text"><strong>青岛雅丽咨询</strong><small>QINGDAO YALI CONSULTING</small></span>
    </a>
    <button class="nav-toggle" aria-label="展开导航" aria-expanded="false">☰</button>
    <nav class="site-nav">{nav_html}</nav>
  </div>
</header>
{body}
<footer class="site-footer">
  <div class="container footer-grid">
    <div class="footer-brand">
      <small>QINGDAO YALI CONSULTING</small>
      <strong>青岛雅丽咨询有限公司</strong>
      <p>聚焦政策导向，助推企业发展。专注企业政策咨询，深耕制造业服务，为制造业企业提供认证咨询、项目申报、知识产权、财税与保险的一站式服务。</p>
    </div>
    <div>
      <h4>快速导航</h4>
      <ul>
        <li><a href="index.html">首页</a></li>
        <li><a href="news.html">资讯动态</a></li>
        <li><a href="services.html">服务体系</a></li>
        <li><a href="about.html">关于雅丽</a></li>
        <li><a href="contact.html">联系我们</a></li>
      </ul>
    </div>
    <div>
      <h4>联系方式</h4>
      <ul>
        <li>地址：{SITE['address']}</li>
        <li>电话：{SITE['phone']}</li>
        <li>邮箱：{SITE['email']}</li>
        <li>网址：{SITE['website']}</li>
      </ul>
    </div>
  </div>
  <div class="copyright container">© {datetime.now().year} 青岛雅丽咨询有限公司 · 聚焦政策导向 助推企业发展</div>
</footer>
<script src="assets/app.js"></script>
</body>
</html>"""


def load_posts():
    posts = []
    if not os.path.isdir(CONTENT_DIR):
        return posts
    for fn in sorted(os.listdir(CONTENT_DIR)):
        if not fn.endswith(".md") or fn.lower() == "readme.md":
            continue
        path = os.path.join(CONTENT_DIR, fn)
        with open(path, "r", encoding="utf-8") as f:
            meta, body = parse_front_matter(f.read())
        slug = os.path.splitext(fn)[0]
        title = meta.get("title") or slug
        date = str(meta.get("date") or "").strip()
        cat = meta.get("category") or "company"
        cat_key = cat if cat in CAT_MAP else next((k for k, v in CAT_MAP.items() if v["name"] == cat), "company")
        posts.append({
            "slug": slug,
            "file": fn,
            "title": title,
            "date": date,
            "category": cat_key,
            "cat_name": CAT_MAP[cat_key]["name"],
            "tags": meta.get("tags") or [],
            "summary": meta.get("summary") or "",
            "source": meta.get("source") or "",
            "source_url": meta.get("source_url") or "",
            "body_md": body,
            "body_html": markdown_to_html(body),
            "draft": str(meta.get("draft", "")).lower() in ("true", "1", "yes"),
        })
    # 按日期倒序，无日期的排最后
    posts.sort(key=lambda p: (p["date"] or "0000-00-00", p["slug"]), reverse=True)
    return posts


def news_card(p, prefix=""):
    return f"""<article class="news-card" data-cat="{p['category']}">
  <div class="news-meta"><span class="news-cat">{p['cat_name']}</span><span>{p['date'] or '日期未定'}</span></div>
  <h3><a href="{prefix}posts/{p['slug']}.html">{html.escape(p['title'])}</a></h3>
  <p>{html.escape(p['summary'] or '点击查看详情')}</p>
  <a class="more" href="{prefix}posts/{p['slug']}.html">阅读全文 →</a>
</article>"""


def build_article(p):
    tags = "".join(f"<span>{html.escape(t)}</span>" for t in p["tags"])
    src = ""
    if p["source"]:
        link = f'<a href="{html.escape(p["source_url"])}" target="_blank" rel="noopener">{html.escape(p["source"])}</a>' if p["source_url"] else html.escape(p["source"])
        src = f"<br>信息来源：{link}"
    body = f"""
<section class="page-banner">
  <div class="container">
    <span class="kicker">{p['cat_name']}</span>
    <h1>{html.escape(p['title'])}</h1>
  </div>
</section>
<section class="section">
  <div class="container article-wrap">
    <a class="back-link" href="../news.html">← 返回资讯列表</a>
    <div class="article-head">
      <div class="news-meta"><span class="news-cat">{p['cat_name']}</span><span>{p['date'] or '日期未定'}</span></div>
      <p style="color:var(--muted);font-size:15px;">{html.escape(p['summary'])}</p>
    </div>
    <div class="article-body">
      {p['body_html']}
      <div class="article-foot">
        青岛雅丽咨询有限公司 · {SITE['slogan']}{src}
      </div>
    </div>
  </div>
</section>"""
    # 文章页位于 posts/ 子目录，需修正相对资源路径
    page = layout(p["title"] + " - " + SITE["short"], body, p["summary"], active="news.html")
    page = page.replace('href="assets/', 'href="../assets/').replace('src="assets/', 'src="../assets/')
    page = page.replace('href="index.html"', 'href="../index.html"').replace('href="news.html"', 'href="../news.html"')
    page = page.replace('href="services.html"', 'href="../services.html"').replace('href="about.html"', 'href="../about.html"').replace('href="contact.html"', 'href="../contact.html"')
    return page


def build_index(posts):
    latest = [p for p in posts if not p["draft"]][:3]
    cards = "\n".join(news_card(p) for p in latest) or '<p class="empty">暂无资讯</p>'
    body = f"""
<section class="hero">
  <div class="container hero-inner">
    <span class="eyebrow">QINGDAO YALI CONSULTING · SINCE 2018</span>
    <h1>聚焦政策导向<br>助推<em>企业发展</em></h1>
    <p class="lead">青岛雅丽咨询有限公司专注企业政策咨询，深耕制造业服务，为制造业企业提供体系认证咨询、工信/科技/发改项目申报、知识产权、财税与保险的一站式服务。</p>
    <div class="hero-tags">
      <span>ISO 9001</span><span>ISO 14001</span><span>ISO 45001</span><span>IATF 16949</span><span>ISO 22163</span><span>专精特新</span><span>高新技术企业</span><span>智能工厂</span>
    </div>
    <div class="hero-actions">
      <a class="btn btn-primary" href="contact.html">免费企业诊断 →</a>
      <a class="btn btn-ghost" href="news.html">查看行业资讯</a>
    </div>
  </div>
</section>

<section class="stats-band">
  <div class="container stats-grid">
    <div class="stat"><strong>20+</strong><span>专业咨询师团队</span></div>
    <div class="stat"><strong>100+</strong><span>服务企事业单位客户</span></div>
    <div class="stat"><strong>100%</strong><span>签订通过协议</span></div>
    <div class="stat"><strong>30+</strong><span>两化融合贯标服务企业</span></div>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section-head center">
      <span class="kicker">SERVICE SCOPE</span>
      <h2>六大业务板块，一站式企业服务</h2>
      <p>从体系认证到项目申报，从知识产权到财税保险，覆盖制造业企业成长的关键环节。</p>
    </div>
    <div class="grid grid-3">
      <div class="card"><span class="num">01</span><h3>体系认证咨询</h3><p>ISO9001、ISO14001、ISO45001 等基础管理体系，以及 IATF 16949 汽车行业、ISO 22163 铁路行业等专项认证一站式辅导。</p><div class="tags"><span>ISO9001</span><span>ISO14001</span><span>ISO45001</span><span>IATF16949</span><span>ISO22163</span></div></div>
      <div class="card"><span class="num">02</span><h3>项目申报</h3><p>高企、专精特新、小巨人、智能工厂、两化融合、DCMM 等 30+ 项目，覆盖工信、科技、发改等部门。</p><div class="tags"><span>专精特新</span><span>高新技术企业</span><span>智能工厂</span></div></div>
      <div class="card"><span class="num">03</span><h3>知识产权</h3><p>商标注册/变更/转让、专利申请、软件著作权、版权登记，为高企认定与项目申报打好知识产权基础。</p><div class="tags"><span>商标</span><span>专利</span><span>软著</span></div></div>
      <div class="card"><span class="num">04</span><h3>工商代办</h3><p>公司注册/变更/注销、股权变更、工商异常处理、个体工商户注册，免费核名、全程代办。</p><div class="tags"><span>注册变更</span><span>股权变更</span></div></div>
      <div class="card"><span class="num">05</span><h3>财税服务</h3><p>代理记账、税务筹划、研发费用加计扣除、审计、高企代账、出口退税，让财务规范支撑项目申报。</p><div class="tags"><span>代理记账</span><span>加计扣除</span><span>审计</span></div></div>
      <div class="card"><span class="num">06</span><h3>企业保险</h3><p>雇主责任险、企业财产险、企业家家庭保障，140余家保险商千款产品，一站比价定制方案。</p><div class="tags"><span>雇主责任险</span><span>财产险</span></div></div>
    </div>
  </div>
</section>

<section class="section section-alt">
  <div class="container">
    <div class="section-head">
      <span class="kicker">LATEST NEWS</span>
      <h2>最新资讯</h2>
      <p>体系认证动态、项目申报通知与政策解读，持续更新。</p>
    </div>
    <div class="news-grid">
      {cards}
    </div>
    <p style="margin-top:28px;text-align:center;"><a class="btn btn-primary" style="background:var(--navy);color:#fff;" href="news.html">查看全部资讯 →</a></p>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="cta">
      <h2>不知道企业能申报哪些政策补贴？</h2>
      <p>第一步：免费企业诊断，梳理可申报项目清单。专业团队为您的企业定制培育方案与申报时间表。</p>
      <a class="btn btn-primary" href="contact.html">立即预约免费诊断 →</a>
    </div>
  </div>
</section>"""
    return layout(SITE["name"] + " - " + SITE["slogan"], body,
                  "青岛雅丽咨询有限公司：ISO9001/14001/45001/16949/22163体系认证咨询，工信/科技/发改项目申报，知识产权、工商代办、财税与企业保险一站式服务。",
                  active="index.html")


def build_news(posts):
    pub = [p for p in posts if not p["draft"]]
    buttons = '<button class="filter-btn active" data-filter="all">全部</button>' + "".join(
        f'<button class="filter-btn" data-filter="{c["key"]}">{c["name"]}</button>' for c in CATEGORIES)
    cards = "\n".join(news_card(p) for p in pub) or '<p class="empty">暂无资讯，敬请期待</p>'
    body = f"""
<section class="page-banner">
  <div class="container">
    <span class="kicker">NEWS &amp; INSIGHTS</span>
    <h1>资讯动态</h1>
    <p>ISO 体系认证动态、工信/科技/发改项目申报通知、制造业政策解读与雅丽咨询最新动态。</p>
  </div>
</section>
<section class="section">
  <div class="container">
    <div class="filter-bar">{buttons}</div>
    <div class="news-grid">{cards}</div>
  </div>
</section>"""
    return layout("资讯动态 - " + SITE["short"], body, "ISO体系认证与工信、科技、发改项目申报资讯", active="news.html")


def build_services():
    body = """
<section class="page-banner">
  <div class="container">
    <span class="kicker">OUR SERVICES</span>
    <h1>服务体系</h1>
    <p>六大业务板块，一站式企业服务：认证咨询、项目申报、知识产权、工商代办、财税服务、企业保险。</p>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section-head"><span class="kicker">CERTIFICATION</span><h2>体系认证一站式辅导，助力企业合规经营</h2></div>
    <div class="grid grid-2">
      <div class="card"><h3>基础管理体系</h3><ul class="dots"><li>ISO9001 质量管理体系</li><li>ISO14001 环境管理体系</li><li>ISO45001 职业健康安全管理体系</li><li>知识产权贯标（GB/T29490）</li></ul></div>
      <div class="card"><h3>数字化与信息安全</h3><ul class="dots"><li>两化融合管理体系（GB/T23001）</li><li>DCMM 数据管理能力成熟度</li><li>ITSS 信息技术服务标准</li><li>ISO27001 信息安全管理体系</li></ul></div>
      <div class="card"><h3>行业专项认证</h3><ul class="dots"><li>IATF 16949 汽车行业质量管理体系</li><li>ISO 22163 铁路行业管理体系</li><li>CMMI 软件能力成熟度集成</li><li>CCRC 信息安全服务资质</li></ul></div>
      <div class="card"><h3>产品与环保认证</h3><ul class="dots"><li>AAA级信用企业评价</li><li>CCC强制性产品认证 / CE认证</li><li>CMMM 智能制造能力成熟度</li><li>新建项目三同时报告</li></ul></div>
    </div>
  </div>
</section>

<section class="section section-alt">
  <div class="container">
    <div class="section-head"><span class="kicker">PROJECT DECLARATION</span><h2>项目申报：专精特新“金字塔”</h2><p>由下至上难度递进，企业可按自身条件逐级申报。除获得政府奖励资金外，更能在细分领域提升知名度，打造“专精特新”品牌形象。</p></div>
    <div class="pyramid">
      <div class="pyr-row top"><div class="lvl"><i></i><div><strong>国家级专精特新“小巨人”</strong></div></div><div class="reward">奖励 50万—600万</div></div>
      <div class="pyr-row"><div class="lvl"><i></i><div><strong>省/市隐形冠军 · 单项冠军</strong></div></div><div class="reward">奖励 50万—100万</div></div>
      <div class="pyr-row"><div class="lvl"><i></i><div><strong>省级 · 瞪羚企业</strong></div></div><div class="reward">奖励 30万—50万</div></div>
      <div class="pyr-row"><div class="lvl"><i></i><div><strong>专精特新技术改造（技术改造综合奖补）</strong></div></div><div class="reward">补设备投资12% 最高100万-600万</div></div>
      <div class="pyr-row"><div class="lvl"><i></i><div><strong>市级专精特新中小企业（申报起点）</strong></div></div><div class="reward">无抵押贷款，贴息40%、高级职称举荐制</div></div>
    </div>
    <p style="margin-top:18px;font-size:13px;color:var(--muted);">注：以上奖励金额为政策区间参考，具体以企业所在地最新政策及当年申报通知为准。</p>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section-head"><span class="kicker">PROJECT LIST</span><h2>30+ 政策项目全覆盖</h2></div>
    <div class="grid grid-2">
      <div class="card"><h3>企业资质类</h3><ul class="dots"><li>高新技术企业认定</li><li>两化融合贯标AAA</li><li>DCMM 数据管理能力</li><li>省市企业技术中心</li><li>省市工程研究中心</li><li>省市技术创新中心</li><li>专精特新中小企业</li><li>专精特新小巨人</li></ul></div>
      <div class="card"><h3>转型升级类</h3><ul class="dots"><li>智能工厂</li><li>数字化车间</li><li>自动化生产线</li><li>机器换人项目</li><li>省市首台套技术装备</li><li>工业设计中心</li><li>制造业创新中心</li></ul></div>
      <div class="card"><h3>标杆荣誉类</h3><ul class="dots"><li>隐形冠军</li><li>单项冠军</li><li>瞪羚企业</li><li>独角兽企业</li><li>重点小巨人</li><li>专家工作站</li><li>高企上市入库</li><li>安全生产标准化</li></ul></div>
      <div class="card"><h3>专项资金类</h3><ul class="dots"><li>专精特新企业技术改造项目</li><li>技术改造综合奖补项目</li><li>产业链协作配套补助</li><li>两化融合专项资金</li><li>技术创新项目</li></ul></div>
    </div>
  </div>
</section>

<section class="section section-alt">
  <div class="container">
    <div class="section-head"><span class="kicker">HIGH-TECH ENTERPRISE</span><h2>高企认定 + 三年运维</h2><p>认定只是开始，三年运维决定能否通过复审。</p></div>
    <div class="grid grid-4">
      <div class="card"><h3>知识产权规划</h3><ul class="dots"><li>专利分析与技术挖掘</li><li>软件著作权申报规划</li><li>知识产权布局咨询</li></ul></div>
      <div class="card"><h3>数据系统维护</h3><ul class="dots"><li>国家高企平台年报、快报</li><li>青岛科技大数据平台月报</li><li>各项指标实时监控</li></ul></div>
      <div class="card"><h3>财务规范辅导</h3><ul class="dots"><li>研发费用规范与加计扣除</li><li>高新收入归集辅导</li><li>年度审计与涉税咨询</li></ul></div>
      <div class="card"><h3>科研项目管理</h3><ul class="dots"><li>研发项目规划与立项</li><li>结题报告与成果转化</li><li>科技型中小企业入库</li></ul></div>
    </div>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section-head"><span class="kicker">FINANCE &amp; BUSINESS</span><h2>财税与工商：从注册到财税的全程管家</h2></div>
    <div class="grid grid-2">
      <div class="card"><h3>工商代办</h3><ul class="dots"><li>公司注册 / 变更 / 注销 / 转让</li><li>股权变更 / 法人变更 / 迁址</li><li>章证补办 / 工商异常处理</li><li>个体工商户注册</li><li>免费核名 全程代办</li></ul></div>
      <div class="card"><h3>财税服务</h3><ul class="dots"><li>代理记账 / 税务筹划 / 旧账梳理</li><li>研发费用加计扣除 / 汇算清缴</li><li>高新企业代账 / 专项资金归集</li><li>年度审计 / 专项审计 / 验资报告</li><li>出口退税 / 社保代办 / 创业补贴</li></ul></div>
    </div>
    <div class="section-head" style="margin-top:44px;"><span class="kicker">ENTERPRISE INSURANCE</span><h2>企业保险：为经营和家庭风险兜底</h2></div>
    <div class="grid grid-2">
      <div class="card"><h3>生产型企业保障</h3><ul class="dots"><li>雇主责任保险</li><li>团体意外险</li></ul></div>
      <div class="card"><h3>企业家家庭保障</h3><ul class="dots"><li>商业医疗保险 / 重大疾病保险</li><li>教育年金 / 养老年金</li><li>增额终身寿险</li><li>高端养老社区（泰康47城48个项目）</li></ul></div>
    </div>
    <p style="margin-top:18px;font-size:13px;color:var(--muted);">全保险服务平台合作资源：140+ 保险产品合作商，1000+ 优势产品可对比，覆盖人保、平安、太平洋、中国人寿等主流险企，一站比价。</p>
  </div>
</section>

<section class="section section-alt">
  <div class="container">
    <div class="section-head"><span class="kicker">HOW WE WORK</span><h2>我们的服务方式</h2></div>
    <div class="steps">
      <div class="step"><span class="sn">STEP 01</span><h3>免费企业诊断</h3><p>梳理可申报项目清单，明确企业现状与差距。</p></div>
      <div class="step"><span class="sn">STEP 02</span><h3>定制培育方案</h3><p>明确申报时间表与年度规划，分步落地。</p></div>
      <div class="step"><span class="sn">STEP 03</span><h3>全程辅导落地</h3><p>材料编制与申报辅导，专业团队全程跟进。</p></div>
      <div class="step"><span class="sn">STEP 04</span><h3>签订技术服务协议</h3><p>签订合同、风险共担，专业团队入驻启动。</p></div>
    </div>
  </div>
</section>"""
    return layout("服务体系 - " + SITE["short"], body,
                  "青岛雅丽咨询服务：ISO9001/14001/45001/16949/22163认证咨询，专精特新、高企、智能工厂等项目申报，知识产权、财税、保险一站式服务。",
                  active="services.html")


def build_about():
    body = """
<section class="page-banner">
  <div class="container">
    <span class="kicker">ABOUT US</span>
    <h1>关于雅丽咨询</h1>
    <p>专注企业政策咨询，深耕制造业服务。</p>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="grid grid-2" style="align-items:start;">
      <div>
        <div class="section-head" style="margin-bottom:20px;"><span class="kicker">企业概况</span><h2>聚焦政策导向，助推企业发展</h2></div>
        <p style="color:#2b3a48;margin-bottom:14px;">青岛雅丽咨询有限公司创建于 2018 年，核心办公室位于青岛市即墨区万丽国际广场。</p>
        <p style="color:#2b3a48;margin-bottom:14px;">公司专注于知识产权、企业体系认证咨询、工信/科技/发改等部门项目资金申报、标准化建设、精益生产与企业管理变革、高企认定等咨询服务，为制造业企业提供智能工厂顶层设计、企业转型升级路径图、软硬件一体化工业 4.0 解决方案。</p>
        <p style="color:var(--muted);font-size:14px;">国家两化融合服务联盟单位 · 两化融合专业AAA级咨询资质 · 工程咨询资质</p>
        <p style="color:var(--navy);font-weight:600;margin-top:10px;">经营理念：专业、高效、诚信、务实</p>
      </div>
      <div class="grid grid-2">
        <div class="card"><span class="num">20+</span><h3>专业咨询师团队</h3></div>
        <div class="card"><span class="num">100+</span><h3>服务企事业单位客户</h3></div>
        <div class="card"><span class="num">100%</span><h3>签订通过协议</h3></div>
        <div class="card"><span class="num">30+</span><h3>两化融合贯标服务企业</h3></div>
      </div>
    </div>
  </div>
</section>

<section class="section section-alt">
  <div class="container">
    <div class="section-head"><span class="kicker">WHY US</span><h2>为什么选择雅丽咨询</h2></div>
    <div class="adv-list">
      <div class="adv-item"><div class="idx">01</div><div><h3>资质背书，专业度有保障</h3><p>国家两化融合服务联盟单位，两化融合AAA咨询资质、工程咨询单位资质，CCAA注册咨询师；国家商标局备案商标代理机构。</p></div></div>
      <div class="adv-item"><div class="idx">02</div><div><h3>签订合同，风险共担</h3><p>与服务企业签订协议，将咨询结果与服务费用挂钩，以结果说话。</p></div></div>
      <div class="adv-item"><div class="idx">03</div><div><h3>深耕制造业，懂政策更懂工厂</h3><p>20 年制造业工作经验，100+ 制造业服务经验，做到从企业全流程一条龙服务。</p></div></div>
    </div>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section-head"><span class="kicker">OUR PATH</span><h2>发展历程</h2></div>
    <div class="steps" style="grid-template-columns:1fr;max-width:760px;">
      <div class="step"><span class="sn">2018</span><h3>公司成立</h3><p>青岛雅丽咨询有限公司创建，扎根青岛即墨，服务制造业企业。</p></div>
      <div class="step"><span class="sn">持续深耕</span><h3>体系认证与项目申报</h3><p>形成认证咨询、项目申报、知识产权、财税、保险六大业务板块。</p></div>
      <div class="step"><span class="sn">面向未来</span><h3>数字化转型服务</h3><p>为制造业企业提供智能工厂顶层设计与工业 4.0 解决方案。</p></div>
    </div>
  </div>
</section>"""
    return layout("关于雅丽 - " + SITE["short"], body,
                  "青岛雅丽咨询有限公司创建于2018年，位于青岛市即墨区，专注制造业企业政策咨询、体系认证、项目申报、知识产权与财税服务。",
                  active="about.html")


def build_contact():
    body = f"""
<section class="page-banner">
  <div class="container">
    <span class="kicker">CONTACT US</span>
    <h1>联系我们</h1>
    <p>期待与贵企业携手，专业、高效、诚信、务实。</p>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="contact-grid">
      <div class="contact-item"><div class="ico">📍</div><div><small>公司地址</small><strong>{SITE['address']}</strong></div></div>
      <div class="contact-item"><div class="ico">📞</div><div><small>联系电话</small><strong>{SITE['phone']}</strong></div></div>
      <div class="contact-item"><div class="ico">✉️</div><div><small>电子邮箱</small><strong>{SITE['email']}</strong></div></div>
      <div class="contact-item"><div class="ico">🌐</div><div><small>公司网址</small><strong>{SITE['website']}</strong></div></div>
    </div>
  </div>
</section>

<section class="section section-alt">
  <div class="container">
    <div class="section-head"><span class="kicker">COOPERATION</span><h2>我们能为贵企业解决什么？</h2></div>
    <div class="grid grid-2">
      <div class="card"><h3>如果您的企业正在——</h3><ul class="dots"><li>不知道可以申报哪些政策补贴</li><li>高企认定不知道该如何规划</li><li>想做 ISO 认证但不知从何入手</li><li>研发费用不会归集加计扣除</li><li>财务不规范影响项目申报</li><li>员工工伤、企业财产缺少保障</li></ul></div>
      <div class="card"><h3>我们的服务方式</h3><ul class="dots"><li>第一步：免费企业诊断，梳理可申报项目清单</li><li>第二步：定制培育方案，明确申报时间表</li><li>第三步：全程辅导落地，材料编制与申报</li><li>第四步：签订技术服务协议，专业团队入驻启动</li></ul></div>
    </div>
  </div>
</section>"""
    return layout("联系我们 - " + SITE["short"], body,
                  "联系青岛雅丽咨询有限公司：青岛市即墨区万丽国际广场B座730室，电话15335326889，邮箱yalizixun@126.com。",
                  active="contact.html")


def main():
    check_only = "--check" in sys.argv
    posts = load_posts()
    errors = []
    for p in posts:
        if not p["title"]:
            errors.append(f"{p['file']}: 缺少 title")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", p["date"] or ""):
            errors.append(f"{p['file']}: date 需为 YYYY-MM-DD（当前：{p['date']!r}）")
        if not p["summary"]:
            errors.append(f"{p['file']}: 缺少 summary")
        if p["category"] not in CAT_MAP:
            errors.append(f"{p['file']}: category 非法（{p['category']}）")
    if errors:
        print("[校验失败]")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print(f"[校验通过] 共 {len(posts)} 篇文章")
    if check_only:
        return

    os.makedirs(POSTS_DIR, exist_ok=True)
    # 清理旧文章页，避免重命名后残留
    for fn in os.listdir(POSTS_DIR):
        if fn.endswith(".html"):
            os.remove(os.path.join(POSTS_DIR, fn))

    with open(os.path.join(SITE_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index(posts))
    with open(os.path.join(SITE_DIR, "news.html"), "w", encoding="utf-8") as f:
        f.write(build_news(posts))
    with open(os.path.join(SITE_DIR, "services.html"), "w", encoding="utf-8") as f:
        f.write(build_services())
    with open(os.path.join(SITE_DIR, "about.html"), "w", encoding="utf-8") as f:
        f.write(build_about())
    with open(os.path.join(SITE_DIR, "contact.html"), "w", encoding="utf-8") as f:
        f.write(build_contact())
    for p in posts:
        with open(os.path.join(POSTS_DIR, p["slug"] + ".html"), "w", encoding="utf-8") as f:
            f.write(build_article(p))
    print(f"[构建完成] 首页/资讯/服务/关于/联系 + {len(posts)} 篇文章 → site/")


if __name__ == "__main__":
    main()
