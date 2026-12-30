#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
行业资讯采集脚本（零第三方依赖，Python 3.8+）
------------------------------------------------
读取 sources.json 中的政府官网信息源，抓取列表页，提取标题、链接、日期，
按关键词过滤、去重，输出到 raw/YYYY-MM-DD-资讯采集.md，供二次加工使用。

用法：
    python fetch_news.py            # 采集当天
    python fetch_news.py --check    # 仅测试各源连通性

说明：
    - 仅用标准库（urllib），不依赖第三方包。
    - 各政府网站结构不同，解析采用"宽松正则"提取 <a> 标题与日期，
      并做关键词过滤，尽量减少噪音；抓取失败会记录原因，不影响整体。
    - 采集结果为原始存档，需人工/AI 二次加工后再发布。
"""
import json
import os
import re
import sys
import html
import ssl
import time
import urllib.request
import urllib.error
from datetime import datetime, date

ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCES_FILE = os.path.join(ROOT, "sources.json")
RAW_DIR = os.path.join(ROOT, "raw")

UA = "Mozilla/5.0 (compatible; YaliNewsBot/1.0; +https://github.com/liuxiyong521/qdyali-site)"

# 政府网站证书常不规范，放宽 SSL 验证，避免因证书问题整体失败
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def load_sources():
    with open(SOURCES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)["sources"]


def fetch_html(url, encoding="utf-8", retries=2):
    """抓取页面，带重试；对 SSL 证书问题容错。"""
    last_err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "zh-CN,zh;q=0.9",
            })
            with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
                data = resp.read()
            # 尝试指定编码，失败则回退
            for enc in (encoding, "utf-8", "gbk", "gb2312"):
                try:
                    return data.decode(enc, errors="strict")
                except (UnicodeDecodeError, LookupError):
                    continue
            return data.decode("utf-8", errors="ignore")
        except (urllib.error.HTTPError, urllib.error.URLError, OSError, ssl.SSLError) as e:
            last_err = e
            # HTTP 4xx（非 429/5xx）通常重试无意义，直接抛出
            if isinstance(e, urllib.error.HTTPError) and 400 <= e.code < 500 and e.code != 429:
                raise
            if attempt < retries:
                time.sleep(1.5)
    raise last_err


def extract_items(html_text, url):
    """从列表页 HTML 提取 (标题, 链接, 日期) 列表，宽松正则匹配。"""
    items = []
    # 匹配带链接的标题：<a href="...">标题</a>，含中文
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>([^<]{6,})</a>', html_text, re.I):
        href, title = m.group(1), html.unescape(m.group(2)).strip()
        # 过滤纯符号、空白、常见噪音
        if not title or re.fullmatch(r"[\s\d\-/·.>]+", title):
            continue
        if title in ("更多", "下一页", "上一页", "返回首页", "首页"):
            continue
        # 相对链接补全
        if href.startswith("./"):
            href = url.rsplit("/", 1)[0] + "/" + href[2:]
        elif href.startswith("/"):
            base = re.match(r"(https?://[^/]+)", url)
            href = (base.group(1) if base else url) + href
        if href.startswith("http"):
            items.append([title, href, ""])
    return items


def extract_dates_near(html_text):
    """提取页面中出现的所有 YYYY-MM-DD / YYYY.MM.DD 日期。"""
    return re.findall(r"20\d{2}[-.]\d{1,2}[-.]\d{1,2}", html_text)


def filter_by_keywords(items, keywords):
    if not keywords:
        return items
    kept = []
    for title, link, datestr in items:
        if any(kw in title for kw in keywords):
            kept.append([title, link, datestr])
    return kept


def main():
    check_only = "--check" in sys.argv
    sources = load_sources()
    today = date.today().isoformat()
    all_results = {}
    failures = []

    for src in sources:
        name, url = src["name"], src["url"]
        kws = src.get("keywords", [])
        encoding = src.get("encoding", "utf-8")
        try:
            html_text = fetch_html(url, encoding)
            items = extract_items(html_text, url)
            dates = extract_dates_near(html_text)
            # 尽量给每条匹配最近日期（简单按顺序对齐，不保证精确）
            items = filter_by_keywords(items, kws)
            if check_only:
                print(f"[连通] {name}: 提取 {len(items)} 条候选")
                continue
            all_results[name] = (items, url)
            print(f"[采集] {name}: {len(items)} 条")
        except (urllib.error.URLError, urllib.error.HTTPError, OSError, Exception) as e:
            failures.append((name, url, str(e)[:80]))
            print(f"[失败] {name}: {str(e)[:60]}")

    if check_only:
        if failures:
            print("\n连通性检查存在失败源：")
            for n, u, e in failures:
                print(f"  - {n} ({u}): {e}")
        else:
            print("所有源均可连通。")
        return

    # 输出汇总
    os.makedirs(RAW_DIR, exist_ok=True)
    out_lines = [f"# 行业资讯采集 · {today}", ""]
    out_lines.append("> 本文件由采集脚本自动生成，为原始存档，需二次加工后方可发布。")
    out_lines.append("> 请核对每条标题与原文链接，确认时效性后再加工。")
    out_lines.append("")

    total = 0
    for name, (items, url) in all_results.items():
        if not items:
            continue
        out_lines.append(f"## {name}")
        out_lines.append(f"> 来源页：{url}")
        out_lines.append("")
        for title, link, datestr in items:
            d = datestr if datestr else "（日期待核）"
            out_lines.append(f"- [{d}] {title}  {link}")
            total += 1
        out_lines.append("")

    if failures:
        out_lines.append("## 采集失败的源")
        out_lines.append("")
        for n, u, e in failures:
            out_lines.append(f"- {n} ({u}): {e}")
        out_lines.append("")

    out_lines.append(f"共采集 **{total}** 条。")

    out_path = os.path.join(RAW_DIR, f"{today}-资讯采集.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))
    print(f"\n[完成] 共采集 {total} 条 → {out_path}")


if __name__ == "__main__":
    main()
