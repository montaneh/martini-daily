#!/usr/bin/env python3
"""Build the crawlable /daily/ pages from the same archive used by the browser.

The output is relative to a GitHub Pages publishing root. Only daily/ is
generated and existing verification files and unrelated paths are left intact.
The HTML and dynamic data export use one SQLite snapshot.
"""

import argparse
import json
import re
import sqlite3
from collections import Counter
from datetime import date, timedelta
from hashlib import sha1, sha256
from html import escape, unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from archive_store import check_integrity, connect, export_archive, iso_date, read_articles, read_index
from public_seo import ORIGIN, PageMeta, article, breadcrumbs, collection, person, render_head, website, write_feeds, write_sitemap

PROJECT = Path(__file__).resolve().parents[1]
HOME = "/daily/"
ARCHIVE = "/daily/archive/"
ASSETS = "/martini-daily/"
PUBLIC_STYLESHEET = ASSETS + "public.css?v=20261209-footer-navigation"
BRAND = "马天尼DAILY"
AUTHOR = "Montane"
RESEARCH_FIELDS = ("question", "findings", "limitations", "implications")
CATEGORY_INTROS = {
    "emerging-tech": "追踪 AI、智能硬件和脑机接口的研究、产品与产业变化，标明学术发现、机构披露和媒体报道。",
    "brain-cognition": "从注意、学习、知觉和决策等主题阅读实验、综述、研究者访谈与书籍。",
    "yoga-science": "关注瑜伽的科学证据、练习史、哲学与商业，区分受试人群、观察结果与个人经验。",
    "music-tech": "记录合成、采样、音频工具、乐器及创作流程的实践，链接到可收听的演示、访谈和作品。",
    "fashion-art": "选读时尚、艺术与设计的报道、展览和作品观察，提供馆藏、创作者与机构的一手链接。",
}


def issue_path(day):
    return f"{HOME}issues/{day}/"


def category_path(category_id):
    return f"{HOME}categories/{category_id}/"


def article_path(article_id):
    return f"{HOME}articles/{article_id}/"


def asset_url(path):
    return ASSETS + path.removeprefix("./")


def html(value):
    return escape(str(value), quote=True)


def external(value):
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    return parsed.scheme in ("https", "http") and bool(parsed.hostname) and parsed.username is None


def link(url, label, css="", *, new_tab=False):
    classes = f' class="{html(css)}"' if css else ""
    target = ' target="_blank" rel="noopener noreferrer"' if new_tab else ""
    return f'<a href="{html(url)}"{classes}{target}>{html(label)}</a>'


def time_html(day, label=None):
    return f'<time datetime="{html(day)}">{html(label or day)}</time>'


def chinese_date(day):
    value = iso_date(day)
    return f"{value.year}年{value.month}月{value.day}日"


def recorded_update(item):
    dates = (iso_date(item[key]).isoformat() for key in ("updatedAt", "modifiedAt", "dateModified") if item.get(key))
    return max(dates, default=None)


def updated(item, fallback):
    latest = recorded_update(item)
    return max(latest, fallback) if latest else fallback


def slug(item):
    if not isinstance(item, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", item):
        raise ValueError(f"Invalid public URL identifier {item!r}")
    return item


def load_archive(database):
    with connect(database, "ro") as db, db:
        db.execute("BEGIN")
        check_integrity(db)
        site = json.loads(db.execute("SELECT payload FROM site WHERE id = 1").fetchone()[0])
        categories = [json.loads(row[0]) for row in db.execute("SELECT payload FROM categories ORDER BY position")]
        issues = [dict(issue, articles=read_articles(db, issue["date"])) for issue in read_index(db)]
    if not issues:
        raise ValueError("Cannot build an archive without a published issue.")
    for category in categories:
        slug(category["id"])
    for issue in issues:
        iso_date(issue["date"])
        for item in issue["articles"]:
            slug(item["id"])
            if not external(item["url"]):
                raise ValueError(f"Invalid source URL for {item['id']}")
    return site, categories, issues


def load_research(source, items):
    path = source / "data" / "research-notes.json"
    notes = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(notes, dict):
        raise ValueError("Research notes must map article IDs to editorial fields.")
    active = {}
    for item in items:
        kind = (item.get("evidence") or "").strip()
        if not (item.get("peerReviewed") or item.get("paper") or kind.startswith("预印本")):
            continue
        note = item.get("research") or notes.get(item["id"])
        if note is None:
            # News and entries without independent editorial analysis keep their issue anchor.
            continue
        if not isinstance(note, dict) or any(
            not isinstance(note.get(field), str) or not note[field].strip() for field in RESEARCH_FIELDS
        ):
            raise ValueError(f"Incomplete research notes for {item['id']}")
        active[item["id"]] = dict(note, **{field: note[field].strip() for field in RESEARCH_FIELDS})
    return active


def original_and_support(item):
    urls = [item["url"]]
    supporting = item.get("supportingSource", {}).get("url")
    if external(supporting) and supporting not in urls:
        urls.append(supporting)
    return tuple(urls)


def resolve_visual(item):
    value = item.get("image") or {}
    source = value.get("src", "")
    if source.startswith("./images/"):
        source = asset_url(source)
    elif not external(source):
        source = None
    if not source:
        return None
    return source


def picture_markup(item):
    source = resolve_visual(item)
    if not source:
        return ""
    image = item["image"]
    page = image.get("page")
    page = page if external(page) else item["url"]
    modifier = " preserve-image" if image.get("display") == "contain" else ""
    return (
        f'<a class="card-visual{modifier}" href="{html(page)}" target="_blank" rel="noopener noreferrer">'
        f'<img src="{html(source)}" alt="{html(image.get("alt", ""))}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a>'
    )


def render_card(item, research, *, include_image=True, parent_issue=None):
    item_id = item["id"]
    detail = article_path(item_id) if item_id in research else (
        f'{issue_path(item["issueDate"])}#article-{item_id}' if parent_issue else None
    )
    title = link(detail, item["title"], "public-card-title") if detail else html(item["title"])
    source = link(item["url"], item["source"], "source-name", new_tab=True)
    image = item.get("image") or {}
    picture = picture_markup(item) if include_image else ""
    credit = ""
    if picture and image.get("credit"):
        license_url = image.get("license")
        credit = link(license_url, image["credit"], "image-credit", new_tab=True) if external(license_url) else html(image["credit"])
    issue = parent_issue or item["issueDate"]
    context = time_html(issue)
    if parent_issue:
        context = f'<a class="supporting-link" href="{html(issue_path(issue))}">{context}</a>'
    review = " is-reviewed" if item.get("peerReviewed") else ""
    topic = f'<span class="card-topic">{html(item["topic"])}</span>' if item.get("topic") else ""
    tags = "".join(f"<span>{html(tag)}</span>" for tag in item["tags"])
    links = [link(item["url"], "阅读原文", "button original-link", new_tab=True)]
    podcast = item.get("podcast")
    book = item.get("book")
    details = ""
    if podcast:
        details = f'<p class="podcast-details">{html(podcast["participants"])} · {html(podcast["duration"])}</p>'
        if external(podcast.get("listenUrl")) and podcast["listenUrl"] != item["url"]:
            links.insert(0, link(podcast["listenUrl"], "收听本集", "button original-link", new_tab=True))
    if book:
        details = f'<p class="book-details">{html(book["author"])} · {html(book["edition"])} · ISBN {html(book["isbn"])}</p>'
    if detail and item_id in research:
        links.append(link(detail, "研究笔记", "supporting-link"))
    support = item.get("supportingSource", {})
    if external(support.get("url")):
        links.append(link(support["url"], support["label"], "supporting-link", new_tab=True))
    return (
        f'<article class="article-card{" has-image" if picture else ""}{" is-book" if book else ""}" '
        f'id="article-{item_id}" data-article-id="{item_id}"><div class="card-body">'
        f'<div class="card-meta">{source}<span>原始发布日期 {time_html(item["publishedAt"])}</span>'
        f'{topic}<span class="evidence{review}">{html(item["evidence"])}</span>{credit}</div>'
        f'<h3>{title}</h3>{details}<p class="card-summary">{html(item["summary"])}</p>'
        f'<p class="public-byline">策展与摘要：{AUTHOR} · 期次 {context}</p>'
        f'<div class="card-footer"><div class="tag-list" aria-label="关键词">{tags}</div>'
        f'<div class="card-links">{"".join(links)}</div></div></div>{picture}</article>'
    )


def section_markup(name, title, label, cards, count):
    return (
        f'<section class="content-section" aria-labelledby="{html(label)}"><div class="section-heading">'
        f'<div><span>{html(name)}</span><h2 id="{html(label)}">{title}</h2></div>'
        f'<span class="section-count">{count:02}</span></div><div class="article-list">'
        f'{"".join(cards)}</div></section>'
    )


def feed_links():
    return (("RSS", HOME + "rss.xml"), ("Atom", HOME + "atom.xml"))


def public_links(categories, include_archive=True):
    links = [("首页", HOME)]
    if include_archive:
        links.append(("日期归档", ARCHIVE))
    links.extend((category["name"], category_path(category["id"])) for category in categories)
    links.extend(feed_links())
    return '<nav class="public-links" aria-label="日报导航">' + "".join(link(url, title) for title, url in links) + "</nav>"


def footer_disclosure(content, label=f"By {AUTHOR}"):
    return (f'<details class="byline-disclosure"><summary>{html(label)}</summary>'
            f'<div class="byline-bubble">{content}</div></details>')


def byline_navigation(categories):
    return ('<details class="byline-navigation"><summary>站点导航</summary>'
            f'{public_links(categories)}</details>')


def breadcrumbs_view(items):
    crumbs = [link(path, name) if path else f'<span aria-current="page">{html(name)}</span>' for name, path in items]
    return '<nav class="public-crumbs" aria-label="面包屑"><ol>' + "".join(f"<li>{crumb}</li>" for crumb in crumbs) + "</ol></nav>"


def get_head(template, meta, *schemas):
    clean = re.sub(r'^[ \t]*<meta name="description"[^>]*>\n?', "", template, flags=re.MULTILINE)
    clean = re.sub(r'^[ \t]*<link rel="canonical"[^>]*>\n?', "", clean, flags=re.MULTILINE)
    clean = re.sub(r'^[ \t]*<link rel="stylesheet" href="\./public\.css(?:\?[^\"]*)?"[^>]*>\n?', "", clean, flags=re.MULTILINE)
    clean = re.sub(r"^[ \t]*<title>[^<>]*</title>\n?", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"^[ \t]*<base\b[^>]*>\n?", "", clean, flags=re.MULTILINE)
    clean = replace(clean, "<head>", f'<head>\n    <base href="{ASSETS}">')
    return replace(
        clean, "</head>",
        f'    <link rel="stylesheet" href="{PUBLIC_STYLESHEET}">\n'
        f'{render_head(meta, *schemas)}\n  </head>'
    )


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one template marker: {old[:100]!r}")
    return source.replace(old, new, 1)


def replace_re(source, expression, value):
    changed, count = re.subn(expression, lambda _match: value, source, count=1)
    if count != 1:
        raise ValueError(f"Template marker not found: {expression}")
    return changed


def static_sidebar(template, issue, issues, categories):
    counts = Counter(item["category"] for day in issues for item in day["articles"])
    total = sum(counts.values())
    category_links = [f'<a class="filter-item is-active" data-category="all" href="{HOME}"><span>全部内容</span><span>{total:02}</span></a>']
    category_links.extend(
        f'<a class="filter-item" data-category="{cat["id"]}" href="{category_path(cat["id"])}">'
        f'<span>{html(cat["name"])}</span><span>{counts[cat["id"]]:02}</span></a>'
        for cat in categories if counts[cat["id"]]
    )
    template = replace(template, 'id="category-list" aria-label="分类筛选"></nav>',
                       'id="category-list" aria-label="分类筛选">' + "".join(category_links) + "</nav>")

    recent = iso_date(issues[0]["date"]) - timedelta(days=6)
    date_links = []
    for row in issues:
        day = row["date"]
        if iso_date(day) < recent:
            break
        current = "date" if day == issue["date"] else "false"
        active = " is-active" if day == issue["date"] else ""
        date_links.append(f'<a class="archive-item{active}" data-date="{day}" href="{issue_path(day)}" aria-current="{current}">'
                          f'<span>{time_html(day, day.replace("-", "."))}</span><span>{row["count"]}</span></a>')
    template = replace(template, 'id="archive-list" aria-label="日期归档"></nav>',
                       'id="archive-list" aria-label="日期归档">' + "".join(date_links) + "</nav>")
    template = replace(template, 'href="./archive.html" aria-label="ALL，查看完整日期归档" hidden',
                       f'href="{ARCHIVE}" aria-label="ALL，查看完整日期归档"')

    source_counts = Counter(item["source"] for item in issue["articles"])
    first_links = {}
    for item in issue["articles"]:
        first_links.setdefault(item["source"], item["url"])
    sources = [
        f'<a class="source-item" href="{html(first_links[name])}" target="_blank" rel="noopener noreferrer">'
        f'<span>{html(name)}</span><span>{count}</span></a>'
        for name, count in sorted(source_counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
    return replace(template, 'id="source-list"></div>', 'id="source-list">' + "".join(sources) + "</div>")


def issue_control(element_id, day, label):
    attrs = f'class="button" id="{element_id}" aria-label="{label}"'
    if day:
        attrs += f' href="{issue_path(day)}"'
    else:
        attrs += ' aria-disabled="true"'
    return f'<a {attrs}>{label}</a>'


def script_pattern(file):
    path = re.escape(file)
    return rf"""(?<=src=)(?:"\./{path}(?:\?[^"]*)?"|'\./{path}(?:\?[^']*)?')"""


def issue_or_home(template, issue, issues, categories, research, revision, *, site_description, home=False):
    day = issue["date"]
    active = [category for category in categories if any(item["category"] == category["id"] for item in issue["articles"])]
    nav = [(BRAND, HOME), ("日期归档", ARCHIVE), (chinese_date(day), issue_path(day))]
    top_titles = [item["title"] for item in issue["articles"][:3]]
    description = site_description if home else f'{chinese_date(day)}的{BRAND}，由 Montane 策展整理 {issue["count"]} 条推荐。包括' + "、".join(top_titles) + "。"
    meta = PageMeta(
        BRAND if home else f"{chinese_date(day)}日报 | {BRAND}",
        description, HOME if home else issue_path(day),
        kind="website" if home else "article", published=None if home else day,
        modified=updated(issue, day) if home else recorded_update(issue), topics=tuple(cat["name"] for cat in active),
        sources=tuple(dict.fromkeys(item["url"] for item in issue["articles"])) if not home else (),
    )
    template = replace_re(template, script_pattern("data.js"), f'"{HOME}data.js?v={revision}"')
    template = get_head(template, meta, website(), person()) if home else get_head(
        template, meta, article(meta), breadcrumbs(nav), person()
    )
    template = static_sidebar(template, issue, issues, categories)
    template = template.replace('href="./index.html"', f'href="{HOME}"')
    template = replace_re(template, r'<span id="issue-index">[^<]*</span>', f'<span id="issue-index">ISSUE {html(issue["number"])}</span>')
    template = replace_re(template, r'<h1 id="issue-title">[^<]*</h1>',
                          f'<h1 id="issue-title">{chinese_date(day)}</h1>')
    template = replace(template, '<p id="issue-summary"></p>',
                       f'<p id="issue-summary">{len(active)} 个栏目 · {issue["count"]} 条内容</p>')
    for key, label in (("prev", "上一期"), ("next", "下一期")):
        short = "previous" if key == "prev" else "next"
        template = replace_re(template, rf'<button class="button" id="{key}-issue"[^>]*>[^<]*</button>',
                              issue_control(f"{key}-issue", issue[f"{short}Date"], label))
    footer_content = byline_navigation(categories)
    if home:
        latest_link = link(issue_path(day), f'阅读 {chinese_date(day)} 全部 {issue["count"]} 条内容')
        footer_content = latest_link + footer_content
    else:
        lead = (breadcrumbs_view(nav[:-1] + [(chinese_date(day), None)])
                + f'<p>策展与摘要：{AUTHOR} · 日报发布于 {time_html(day)}。各条目另列原始发布日期与出处。</p>')
        template = replace(template, '<p id="issue-load-status"',
                           f'<div data-seo-root class="public-edition-note">{lead}</div>\n        <p id="issue-load-status"')
    sections = []
    for cat in active:
        items = [item for item in issue["articles"] if item["category"] == cat["id"]]
        if home:
            items = items[:1]
        sections.append(section_markup(
            cat["short"], link(category_path(cat["id"]), cat["name"], "public-card-title"),
            f'section-{cat["id"]}', [render_card(item, research) for item in items], len(items)
        ))
    template = replace(template, '<div class="section-stack" id="section-stack"></div>',
                       '<div class="section-stack" id="section-stack">' + "".join(sections) + "</div>")
    template = replace(template, "<!-- byline-links -->", footer_content)
    app_expression = f'<script src={script_pattern("app.js")}></script>'
    current_script = re.search(app_expression, template)
    if not current_script:
        raise ValueError("Missing app.js script in the homepage template")
    template = replace(
        template, current_script.group(),
        f'<script src="{HOME}article-links.js?v={revision}"></script>\n    {current_script.group()}',
    )
    return template, meta


def archive_page(template, issues, categories, revision):
    nav = [(BRAND, HOME), ("日期归档", ARCHIVE)]
    description = f"按日期浏览{BRAND}的 {len(issues)} 期日报。每一期由 Montane 策展，并保留推荐摘要和原文出处。"
    meta = PageMeta(f"日期归档 | {BRAND}", description, ARCHIVE, kind="website",
                    modified=max(updated(issue, issue["date"]) for issue in issues))
    template = replace_re(template, script_pattern("data/archive.js"), f'"{HOME}data/archive.js?v={revision}"')
    template = get_head(template, meta, collection(meta, [(chinese_date(row["date"]), issue_path(row["date"])) for row in issues]),
                        breadcrumbs(nav), person())
    template = template.replace('href="./index.html"', f'href="{HOME}"')
    listings = []
    for issue in issues:
        day = issue["date"]
        listings.append(f'<li><a href="{issue_path(day)}">{time_html(day, chinese_date(day))}日报</a> '
                        f'<span>第 {html(issue["number"])} 期 · {issue["count"]} 条 · {html(issue["note"])}</span></li>')
    template = replace(template, '<div id="calendar-periods"></div>',
                       '<div id="calendar-periods"><section class="calendar-frame public-archive-list" aria-labelledby="issue-list">'
                       '<h2 id="issue-list">所有已发布的日报</h2><p>' + html(description) + '</p><ol>'
                       + "".join(listings) + "</ol></section></div>")
    template = replace(template, '        <noscript><p class="calendar-frame calendar-message">请启用 JavaScript 以查看归档。</p></noscript>\n', "")
    template = replace(template, '<main class="calendar-main">',
                       '<main class="calendar-main"><div class="calendar-frame">' +
                       breadcrumbs_view(nav[:-1] + [("日期归档", None)]) + '</div>')
    footer = footer_disclosure(public_links(categories, include_archive=False), "站点导航")
    template = replace(template, '    </main>', f'      <footer class="calendar-frame public-footer">{footer}</footer>\n    </main>')
    return template, meta


def reader_page(meta, title, nav, content, footer, *schemas):
    navigation = breadcrumbs_view(list(nav[:-1]) + [(nav[-1][0], None)])
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#151515">
  <link rel="stylesheet" href="{asset_url("styles.css")}?v=20261208-source-filter">
  <link rel="stylesheet" href="{PUBLIC_STYLESHEET}">
  <link rel="icon" href="{asset_url("images/wine-glass-oil.png")}">
  {render_head(meta, *schemas, breadcrumbs(nav), person())}
</head>
<body class="public-reading">
  <header class="public-reading-header">
    <div class="public-reading-frame">
      <a class="brand-mark calendar-brand" href="{HOME}" aria-label="{BRAND} 首页">
        <span class="brand-glass"><img src="{asset_url("images/wine-glass-oil.png")}" width="28" height="28" alt=""></span>
        <span class="brand-wordmark"><span class="brand-name">马天尼</span><span class="brand-daily" lang="en">DAILY</span></span>
      </a>
      <h1>{html(title)}</h1>
    </div>
  </header>
  <main class="public-reading-frame">
    {navigation}
    {content}
    <footer class="public-reading-footer public-footer">{footer}</footer>
  </main>
</body>
</html>
'''


def category_page(category, issues, footer, research):
    cat_id = category["id"]
    grouped = [(issue, [item for item in issue["articles"] if item["category"] == cat_id]) for issue in issues]
    populated = [(issue, items) for issue, items in grouped if items]
    if not populated:
        return None
    description = CATEGORY_INTROS.get(cat_id, f"{BRAND}中的{category['name']}推荐与原文出处。")
    title = category["name"]
    route = category_path(cat_id)
    nav = [(BRAND, HOME), (title, route)]
    meta = PageMeta(f"{title} | {BRAND}", description, route, kind="website",
                    modified=max(updated(item, issue["date"]) for issue, items in populated for item in items),
                    topics=(title, *category.get("topics", ())))
    sections = [section_markup(
        f'第 {issue["number"]} 期',
        link(issue_path(issue["date"]), chinese_date(issue["date"]), "public-card-title"),
        f'issue-{issue["date"]}', [render_card(item, research, include_image=False, parent_issue=issue["date"]) for item in items],
        len(items),
    ) for issue, items in populated]
    paths = [(chinese_date(issue["date"]), issue_path(issue["date"])) for issue, _ in populated]
    paths.extend((item["title"], article_path(item["id"]))
                 for _, items in populated for item in items if item["id"] in research)
    content = (f'<p class="public-category-intro">{html(description)}</p>'
               '<div class="public-section-stack">' + "".join(sections) + "</div>")
    return reader_page(meta, title, nav, content, footer, collection(meta, paths)), meta


def research_page(item, note, category, footer):
    route = article_path(item["id"])
    day = item["issueDate"]
    title = item["title"]
    changed = max(updated(item, day), updated(note, day))
    modification = changed if recorded_update(item) or recorded_update(note) else None
    visual = resolve_visual(item)
    if visual and visual.startswith("/"):
        visual = ORIGIN + visual
    nav = [(BRAND, HOME), (category["name"], category_path(category["id"])), (title, route)]
    meta = PageMeta(f"研究笔记：{title} | {BRAND}", note["findings"], route,
                    kind="article", published=day, modified=modification, image=visual,
                    image_alt=item.get("image", {}).get("alt") if visual else None,
                    topics=(category["name"], *item["tags"]), sources=original_and_support(item))
    source = link(item["url"], item["source"], new_tab=True)
    source_type = html(item["sourceType"])
    evidence = html(item["evidence"])
    revised = f' · 笔记更新于 {time_html(changed)}' if changed != day else ""
    facts = (
        f'<p class="public-byline">策展与解读：{AUTHOR} · 收录于 '
        f'<a href="{issue_path(day)}">{time_html(day, chinese_date(day))}日报</a>{revised}</p>'
        f'<p>原始来源：{source} · {source_type} · {evidence} · 原始发布日期 {time_html(item["publishedAt"])}</p>'
        f'<p class="public-research-summary">{html(item["summary"])}</p>'
    )
    findings_label = "论文主要主张" if "观点" in item["evidence"] else "主要发现"
    fields = [("核心研究问题", "question"), (findings_label, "findings"),
              ("证据局限", "limitations"), ("编辑启发", "implications")]
    sections = "".join(f'<section><h2>{label}</h2><p>{html(note[field])}</p></section>' for label, field in fields)
    links = link(item["url"], "阅读原文", "button original-link", new_tab=True)
    support = item.get("supportingSource", {})
    if external(support.get("url")):
        links += link(support["url"], support["label"], "supporting-link", new_tab=True)
    content = f'<article class="public-research">{facts}{sections}<p class="public-source-links">{links}</p></article>'
    return reader_page(meta, title, nav, content, footer, article(meta)), meta


def write_page(output, page):
    content, meta = page
    target = output / meta.path.strip("/") / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return meta


def build(source, database, output):
    with TemporaryDirectory() as temp:
        snapshot = Path(temp) / "archive.sqlite3"
        with connect(database, "ro") as live, sqlite3.connect(snapshot) as backup:
            live.backup(backup)
        # Empty draft rows must not leak into the navigation or dynamic data.
        with connect(snapshot) as db, db:
            db.execute("DELETE FROM issues WHERE date NOT IN (SELECT issue_date FROM articles)")
        export_archive(snapshot, output / HOME.strip("/"))
        return render_archive(source, snapshot, output)


def render_archive(source, database, output):
    _site, categories, published = load_archive(database)
    issues = [issue for issue in published if issue["articles"]]
    if not issues:
        raise ValueError("Cannot build pages without public content.")
    # Empty draft records have no public page or crawlable date link.
    for index, issue in enumerate(issues):
        issue["previousDate"] = issues[index + 1]["date"] if index + 1 < len(issues) else None
        issue["nextDate"] = issues[index - 1]["date"] if index else None
    items = [item for issue in issues for item in issue["articles"]]
    present = set(item["category"] for item in items)
    categories = [cat for cat in categories if cat["id"] in present]
    research = load_research(source, items)
    categories_by_id = {cat["id"]: cat for cat in categories}
    template = (source / "index.html").read_text(encoding="utf-8")
    intro = re.search(r'<p class="byline-intro">([^<]+)</p>', template)
    if not intro:
        raise ValueError("Missing footer introduction in index.html")
    site_description = unescape(intro[1])
    reading_footer = footer_disclosure(intro[0] + byline_navigation(categories))
    archive = (source / "archive.html").read_text(encoding="utf-8")
    release = output / HOME.strip("/")
    catalog = json.dumps(sorted(research), ensure_ascii=True, separators=(",", ":"))
    links_script = release / "article-links.js"
    links_script.write_text(f"window.MARTINI_PUBLIC_ARTICLE_IDS = {catalog};\n", encoding="utf-8")
    fingerprint = sha256()
    for data_file in [links_script, release / "data.js", *sorted((release / "data").rglob("*.js"))]:
        fingerprint.update(data_file.read_bytes())
    revision = fingerprint.hexdigest()[:16]
    pages = [write_page(output, issue_or_home(template, issues[0], issues, categories, research, revision,
                                              site_description=site_description, home=True))]
    for issue in issues:
        pages.append(write_page(output, issue_or_home(template, issue, issues, categories, research, revision,
                                                       site_description=site_description)))
    feed = pages[1:]
    pages.append(write_page(output, archive_page(archive, issues, categories, revision)))
    for category in categories:
        page = category_page(category, issues, reading_footer, research)
        if page:
            pages.append(write_page(output, page))
    for item in items:
        if item["id"] in research:
            pages.append(write_page(output, research_page(item, research[item["id"]], categories_by_id[item["category"]], reading_footer)))
    write_sitemap(release, pages)
    write_feeds(release, feed)

    files = [
        *(output / page.path.strip("/") / "index.html" for page in pages),
        *(release / name for name in ("sitemap.xml", "rss.xml", "atom.xml", "article-links.js", "data.js")),
        release / "data" / "archive.js", release / "data" / "three-months.js",
        *(release / "data" / "issues" / f"{issue['date']}.js" for issue in issues),
    ]
    entries = {}
    for item in files:
        body = item.read_bytes()
        blob = b"blob " + str(len(body)).encode("ascii") + b"\0" + body
        entries[item.relative_to(output).as_posix()] = sha1(blob).hexdigest()
    (release / "build-manifest.json").write_text(
        json.dumps({"version": 1, "files": entries}, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return len(pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT, help="Source checkout containing the templates")
    parser.add_argument("--database", type=Path, help="SQLite archive, defaults to storage/archive.sqlite3 in the source checkout")
    parser.add_argument("--output", type=Path, required=True, help="Staging GitHub Pages root, generated pages are under daily/")
    args = parser.parse_args()
    database = args.database or args.source / "storage" / "archive.sqlite3"
    try:
        count = build(args.source, database, args.output)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Public site build failed: {error}\n")
    print(f"Built {count} canonical HTML pages under {args.output / 'daily'}/.")


if __name__ == "__main__":
    main()
