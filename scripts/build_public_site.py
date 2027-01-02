#!/usr/bin/env python3
"""Build the crawlable /daily/ pages from the same archive used by the browser.

The output is relative to a GitHub Pages publishing root. Only daily/ is
generated and existing verification files and unrelated paths are left intact.
The HTML and dynamic data export use one SQLite snapshot.
"""

import argparse
import json
import os
import re
import sqlite3
from dataclasses import replace as with_meta
from collections import Counter
from datetime import date, timedelta
from hashlib import sha1, sha256
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from audio_players import prepare_audio
from inline_media import prepare_visuals
from book_highlights import collect_highlights
from archive_store import check_integrity, connect, export_archive, iso_date, practice_reflection, read_articles, read_index, reading_reason
from opportunities import (
    COLUMN_ENGLISH, COLUMN_ID, COLUMN_NAME, load_opportunities, rich_text,
)
from public_seo import (
    HOME_DESCRIPTION, HOME_OG_DESCRIPTION, HOME_OG_TITLE, HOME_TITLE, ORIGIN,
    FeedEntry, PageMeta, article, breadcrumbs, canonical, collection, person, render_head, website, write_feeds, write_sitemap,
)

from seo_topics import BOOKS_TOPIC, article_metadata, load_keywords

PROJECT = Path(__file__).resolve().parents[1]
HOME = "/daily/"
ARCHIVE = "/daily/archive/"
ABOUT = "/daily/about/"
EN_HOME = "/daily/en/"
ASSETS = "/martini-daily/"
PUBLIC_STYLESHEET = ASSETS + "public.css?v=20261228-curator"
THEME_SCRIPT = HOME + "theme.js?v=20261215-newsprint-v3"
THEME_STYLE = HOME + "themes.css?v=20270102-source-entry"
MEDIA_SCRIPT = HOME + "inline-media.js?v=20261230-placeholder"
BILINGUAL_ASSETS = ("language.js", "language.css", "app.js", "archive.js", "montane-read.js")
THEME_ASSETS = ("inline-media.js", "theme.js", "themes.css", "fonts/newspaper-serif.woff2",
                "fonts/OFL-Newspaper-Serif.txt", "fonts/newsprint-fangsong.woff2",
                "fonts/OFL-Zhuque-Fangsong.txt", "images/paper-surface.webp")
BRAND = "马天尼DAILY"
AUTHOR = "Montane"
RESEARCH_FIELDS = ("question", "findings", "limitations", "implications")
CATEGORY_INTROS = {
    "emerging-tech": "追踪人工智能、AI 硬件、智能设备与脑机接口，关注技术怎样拓展人的能力，标明学术发现、机构披露和媒体报道。",
    "brain-cognition": "从认知增强、神经可塑性和元认知等问题出发，选读认知神经科学实验、综述、研究者访谈与书籍。",
    "yoga-science": "关注身体觉察、瑜伽神经科学、内感受与呼吸研究，以及瑜伽哲学、商业与科技，区分研究结果、个人经验和市场披露。",
    "music-tech": "记录 AI 乐器、音乐交互、脑机音乐、音频插件与创作实践，链接到演示、访谈和作品。",
    "fashion-art": "选读时尚文化、科技艺术、数字艺术与生成艺术，关注创作方法与媒介，链接作品、访谈和机构资料。",
    "ai-thinker-watch": "选读 AI 研究者和实践者的新论证，追踪 AI 技术、商业与社会变化及其对人类能力和自主权的影响。",
    "daily-books": "每期选一本书，探索新的理解、判断、表达与行动方式。轮换文学、历史、哲学、认知科学、艺术与身体实践，给出推荐版本和具体读法。",
}
RESERVED_CATEGORY_IDS = {"about", "all", "archive", "articles", "categories", "data", "en", "issues", "topics", COLUMN_ID}
OPPORTUNITIES = HOME + COLUMN_ID + "/"
OPPORTUNITIES_DESCRIPTION = (
    "马天尼DAILY · 离钳近（MontaneDAILY · Money Grip）每日整理贴近收入的生意机会，"
    "写清为什么离钱近、可以怎样切入，并保留来源与证据说明。"
)
CATEGORY_ENGLISH = {
    "emerging-tech": "Emerging Tech",
    "brain-cognition": "Cognitive Science",
    "yoga-science": "Yoga",
    "music-tech": "Music Tech & Instruments",
    "fashion-art": "Fashion & Art",
    "ai-thinker-watch": "AI Thinker Watch",
    "daily-books": "Book of the Day",
    COLUMN_ID: COLUMN_ENGLISH,
}


def issue_path(day):
    return f"{HOME}issues/{day}/"


def category_path(category_id):
    return f"{HOME}{category_id}/"


def opportunities_path(day=None):
    return f"{OPPORTUNITIES}{day}/" if day else OPPORTUNITIES


def column_feed_urls(column_id):
    base = f"{ORIGIN}{HOME}{column_id}/"
    return base + "rss.xml", base + "atom.xml"


def subscribe_label(name):
    return f"订阅 {BRAND} · {name}"


def column_subscribe(column_id, name):
    href = f"{HOME}{column_id}/rss.xml"
    return (
        f'<div class="column-subscribe" id="column-subscribe">'
        f'<a class="button" id="column-subscribe-link" href="{html(href)}">{html(subscribe_label(name))}</a></div>'
    )


def opportunities_entry(count, *, active=False):
    current = ' aria-current="page"' if active else ""
    selected = " is-active" if active else ""
    return (
        f'<a class="filter-item opportunities-entry{selected}" data-column="{COLUMN_ID}" '
        f'href="{OPPORTUNITIES}"{current}><span>{html(COLUMN_NAME)}</span><span>{count}</span></a>'
    )


def article_path(article_id):
    return f"{HOME}articles/{article_id}/"


def topic_path(topic_id, language="zh-CN"):
    return f'{EN_HOME if language == "en" else HOME}topics/{slug(topic_id)}/'


def english_article_path(article_id):
    return f"{EN_HOME}articles/{slug(article_id)}/"


def alternate_paths(chinese, english):
    return (("zh-CN", chinese), ("en", english))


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


def source_date(item, *, english=False):
    day = item.get("publishedAt")
    if not day:
        return ""
    label = "Original peer-reviewed study published" if english else "原始发布日期"
    return f'<span>{label} {time_html(day)}</span>'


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
    if not isinstance(item, str) or not re.fullmatch(r"(?:[a-z0-9][a-z0-9_-]*|yt-[A-Za-z0-9_-]{11})", item):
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
        category_id = slug(category["id"])
        if category_id in RESERVED_CATEGORY_IDS:
            raise ValueError(f"Category {category_id!r} conflicts with a public route")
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
        if not isinstance(note, dict) or any(
            not isinstance(note.get(field), str) or not note[field].strip() for field in RESEARCH_FIELDS
        ):
            raise ValueError(f"Incomplete research notes for {item['id']}")
        active[item["id"]] = dict(note, **{field: note[field].strip() for field in RESEARCH_FIELDS})
    return active


def editorial_reference(value):
    return (isinstance(value, dict) and external(value.get("url"))
            and isinstance(value.get("label"), str) and value["label"].strip())


def validate_editorial(note, item_id):
    sources = note.get("sources") if isinstance(note, dict) else None
    if not (isinstance(sources, list) and sources and isinstance(note.get("lead"), str) and note["lead"].strip()):
        raise ValueError(f"Missing or incomplete Montane interpretation for {item_id}")
    if not all(editorial_reference(reference) for reference in sources):
        raise ValueError(f"Incomplete editorial source for {item_id}")
    if "sections" in note:
        sections = note["sections"]
        if not isinstance(sections, list) or len(sections) < 2 or not all(
            isinstance(section, dict)
            and all(isinstance(section.get(key), str) and section[key].strip() for key in ("title", "text"))
            and editorial_reference(section.get("source"))
            for section in sections
        ):
            raise ValueError(f"Structured editorial for {item_id} needs at least two sourced sections.")
    if "question" in note and (not note.get("sections") or not isinstance(note["question"], str)
                               or not note["question"].strip()):
        raise ValueError(f"Invalid editorial question for {item_id}")
    return note


def load_editorial(source, items):
    path = source / "data" / "editorial-notes.json"
    notes = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(notes, dict):
        raise ValueError("Editorial notes must map article IDs to reading notes.")
    return {item["id"]: validate_editorial(notes[item["id"]], item["id"]) for item in items if item["id"] in notes}


def original_and_support(item):
    urls = [item["url"]]
    supporting = item.get("supportingSource", {}).get("url")
    if external(supporting) and supporting not in urls:
        urls.append(supporting)
    preview = (item.get("book") or {}).get("preview")
    if external(preview) and preview not in urls:
        urls.append(preview)
    return tuple(urls)


def editorial_sources(item, note):
    sources = original_and_support(item)
    if note:
        references = [*note["sources"], *(section["source"] for section in note.get("sections", []))]
        sources = tuple(dict.fromkeys((*sources, *(reference["url"] for reference in references))))
    return sources


def render_editorial(note, *, english=False):
    if note is None:
        return ""
    citations = "".join(
        link(reference["url"], reference["label"], "supporting-link", new_tab=True) for reference in note["sources"]
    )
    sections = note.get("sections", [])
    label = "Montane’s Analysis" if english else ("马天尼解读" if sections else "马天尼速读")
    body = []
    for section in sections:
        reference = section["source"]
        citation = link(reference["url"], reference["label"], "supporting-link", new_tab=True)
        body.append(
            f'<section class="public-editorial-section"><h3>{html(section["title"])}</h3>'
            f'<p class="public-editorial-text">{html(section["text"])}</p>'
            f'<p class="public-editorial-source">{citation}</p></section>'
        )
    if question := note.get("question"):
        question_label = "A question to take further" if english else "继续追问"
        body.append(f'<p class="public-editorial-question"><strong>{question_label}</strong>{html(question)}</p>')
    return (
        '<section class="public-editorial" aria-labelledby="public-editorial-heading">'
        f'<h2 id="public-editorial-heading">{label}</h2>'
        f'<p class="public-editorial-lead">{html(note["lead"])}</p>'
        f'<p class="public-editorial-source">{citations}</p>{"".join(body)}</section>'
    )


def resolve_visual(item):
    value = item.get("image") or {}
    source = value.get("src", "")
    if urlsplit(source).path.lower().endswith((".mp4", ".webm", ".m4v")):
        return None
    if source.startswith("./images/"):
        source = asset_url(source)
    elif not external(source):
        source = None
    if not source:
        return None
    return source


def picture_markup(item, *, detail=False):
    source = resolve_visual(item)
    if not source:
        return ""
    image = item["image"]
    page = image.get("page")
    page = page if external(page) else item["url"]
    visual_class = "public-detail-image" if detail else "card-visual"
    if not detail and image.get("display") in ("contain", "link"):
        visual_class += " preserve-image"
    return (
        f'<a class="{visual_class}" href="{html(page)}" target="_blank" rel="noopener noreferrer">'
        f'<img src="{html(source)}" alt="{html(image.get("alt", ""))}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a>'
    )


def somaflow_attribute(item):
    record = item.get("somaFlow")
    return f' data-somaflow="{html(record["kind"])}"' if record else ""


def source_action(item):
    label = "查看练习依据" if (item.get("somaFlow") or {}).get("kind") == "practice" else "阅读原文"
    return link(item["url"], label, "button original-link", new_tab=True)


def source_name(item):
    if (item.get("somaFlow") or {}).get("kind") == "practice":
        return f'<span class="source-name">{html(item["source"])}</span>'
    return link(item["url"], item["source"], "source-name", new_tab=True)


def reading_guide_markup(item):
    if reflection := practice_reflection(item):
        return f'<p class="practice-reflection"><strong lang="en">Reflection</strong> {html(reflection)}</p>'
    reason = reading_reason(item)
    if not reason or (item.get("book") or {}).get("whyRead"):
        return ""
    return f'<p class="reading-reason"><strong>值得看</strong> {html(reason)}</p>'


def evidence_label(item):
    return item.get("evidence") or item.get("sourceType", "")


def render_card(item, *, category=None):
    item_id = item["id"]
    detail = article_path(item_id)
    title = link(detail, item["title"], "public-card-title article-title-link")
    source = source_name(item)
    picture = card_visual(item) or picture_markup(item)
    audio = item.get("_audio", "")
    issue = item["issueDate"]
    context = time_html(issue)
    category_label = ""
    if category:
        context = f'<a class="supporting-link" href="{html(issue_path(issue))}">{context}</a>'
        category_label = link(category_path(category["id"]), category["name"], "card-category")
    review = " is-reviewed" if item.get("peerReviewed") else ""
    topic = f'<span class="card-topic">{html(item["topic"])}</span>' if item.get("topic") else ""
    tags = "".join(f"<span>{html(tag)}</span>" for tag in item["tags"])
    links = [source_action(item), linked_media_action(item)]
    podcast = item.get("podcast")
    book = item.get("book")
    details = ""
    reading_guide = ""
    if podcast:
        details = f'<p class="podcast-details">{html(podcast["participants"])} · {html(podcast["duration"])}</p>'
        if external(podcast.get("listenUrl")) and podcast["listenUrl"] != item["url"]:
            links.insert(0, link(podcast["listenUrl"], "收听本集", "button original-link", new_tab=True))
    if book:
        details = book_metadata(book)
        reading_guide = book_reading_guide(book)
        if reading_guide:
            links[0] = link(item["url"], "查看书籍", "button original-link", new_tab=True)
    return (
        f'<article class="article-card{" is-text-only" if not audio and not picture else " has-image" if picture else ""}{" is-book" if book else ""}" '
        f'id="article-{item_id}" data-article-id="{item_id}"{somaflow_attribute(item)}><div class="card-body">'
        f'<div class="card-meta">{source}{source_date(item)}'
        f'{topic}<span class="evidence{review}">{html(evidence_label(item))}</span>{category_label}</div>'
        f'<h3>{title}</h3>{details}<p class="card-summary">{html(item["summary"])}</p>{reading_guide_markup(item)}{reading_guide}'
        f'<p class="public-byline">策展与摘要：{AUTHOR} · 期次 {context}</p>'
        f'<div class="card-footer"><div class="tag-list" aria-label="关键词">{tags}</div>'
        f'<div class="card-links">{"".join(links)}</div></div></div>{audio}{picture}</article>'
    )


def book_metadata(book):
    fields = [book["author"], book["edition"], book.get("publisher"), book.get("genre")]
    if book.get("isbn"):
        fields.append(f'ISBN {book["isbn"]}')
    return '<p class="book-details">' + " · ".join(html(field) for field in fields if field) + '</p>'


def book_reading_guide(book):
    if not book.get("whyRead"):
        return ""
    return (
        '<dl class="book-reading-guide"><div><dt>为什么值得读</dt>'
        f'<dd class="reading-reason">{html(book["whyRead"])}</dd></div><div><dt>建议从哪里开始</dt>'
        f'<dd>{html(book["startHere"])}</dd></div></dl>'
    )


def section_markup(name, title, label, cards, count, *, issue_date=None):
    classes = "content-section issue-date-group" if issue_date else "content-section"
    data = f' data-issue-date="{html(issue_date)}"' if issue_date else ""
    return (
        f'<section class="{classes}"{data} aria-labelledby="{html(label)}"><div class="section-heading">'
        f'<div><span>{html(name)}</span><h2 id="{html(label)}">{title}</h2></div>'
        f'<span class="section-count">{count:02}</span></div><div class="article-list">'
        f'{"".join(cards)}</div></section>'
    )


def feed_links():
    return (("RSS", HOME + "rss.xml"), ("Atom", HOME + "atom.xml"))


def public_links(categories, include_archive=True, *, topics=None):
    links = [("首页", HOME)]
    if include_archive:
        links.append(("日期归档", ARCHIVE))
    links.extend((category["name"], category_path(category["id"])) for category in categories)
    links.append(("About", ABOUT))
    links.extend((topic["title"], topic_path(key)) for key, topic in (topics or {}).items())
    links.extend(feed_links())
    return '<nav class="public-links" aria-label="日报导航">' + "".join(link(url, title) for title, url in links) + "</nav>"


def footer_disclosure(content, label="By 梦婷Montane"):
    return (f'<details class="byline-disclosure"><summary>{html(label)}</summary>'
            f'<div class="byline-bubble">{content}</div></details>')


def byline_navigation(categories, topics=None):
    return ('<details class="byline-navigation"><summary>站点导航</summary>'
            f'{public_links(categories, topics=topics)}</details>')


def breadcrumbs_view(items, language="zh-CN"):
    crumbs = [link(path, name) if path else f'<span aria-current="page">{html(name)}</span>' for name, path in items]
    label = "Breadcrumb" if language == "en" else "面包屑"
    return f'<nav class="public-crumbs" aria-label="{label}"><ol>' + "".join(f"<li>{crumb}</li>" for crumb in crumbs) + "</ol></nav>"


def get_head(template, meta, *schemas):
    clean = re.sub(r'^[ \t]*<meta name="description"[^>]*>\n?', "", template, flags=re.MULTILINE)
    clean = re.sub(r'^[ \t]*<link rel="canonical"[^>]*>\n?', "", clean, flags=re.MULTILINE)
    clean = re.sub(r'^[ \t]*<link rel="stylesheet" href="\./(?:public|themes)\.css(?:\?[^\"]*)?"[^>]*>\n?',
                   "", clean, flags=re.MULTILINE)
    clean = re.sub(r"^[ \t]*<title>[^<>]*</title>\n?", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"^[ \t]*<base\b[^>]*>\n?", "", clean, flags=re.MULTILINE)
    clean = replace(clean, "<head>", f'<head>\n    <base href="{ASSETS}">')
    clean = replace(clean, '<script src="./theme.js"></script>', f'<script src="{THEME_SCRIPT}"></script>')
    return replace(
        clean, "</head>",
        f'    <link rel="stylesheet" href="{PUBLIC_STYLESHEET}">\n'
        f'    <link rel="stylesheet" href="{THEME_STYLE}">\n'
        f'    <script defer src="{MEDIA_SCRIPT}"></script>\n'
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


def static_sidebar(template, issues, categories, items, *, issue=None, category_id=None,
                   opportunities=None, opportunities_active=False, opportunities_day=None):
    articles = issue["articles"] if issue else (item for edition in issues for item in edition["articles"])
    counts = Counter(item["category"] for item in articles)
    archive_total = sum(edition["count"] for edition in issues)
    all_content = issue_path(issue["date"]) if issue else HOME + "?view=all"
    links = [("all", "全部内容", all_content, sum(counts.values()))]
    for cat in categories:
        cat_id = cat["id"]
        href = f'{issue_path(issue["date"])}?category={cat_id}' if issue else category_path(cat_id)
        links.append((cat_id, cat["name"], href, counts[cat_id]))
    category_links = []
    for cat_id, label, href, count in links:
        active = " is-active" if cat_id == (category_id or "all") else ""
        current = ' aria-current="page"' if active else ""
        category_links.append(f'<a class="filter-item{active}" data-category="{cat_id}" href="{href}"{current}>'
                              f'<span>{html(label)}</span><span>{count:02}</span></a>')
    template = replace(template, 'id="category-list" aria-label="分类筛选"></nav>',
                       'id="category-list" aria-label="分类筛选">' + "".join(category_links) + "</nav>")
    if opportunities is not None:
        count = sum(row["count"] for row in opportunities)
        template = replace(
            template, '<button class="button favorites-entry"',
            opportunities_entry(count, active=opportunities_active) + '<button class="button favorites-entry"',
        )

    if opportunities_active:
        recent = iso_date(opportunities[0]["date"]) - timedelta(days=6) if opportunities else None
        all_dates = OPPORTUNITIES
        active = ' is-active' if not opportunities_day else ""
        current = ' aria-current="page"' if not opportunities_day else ""
        total = sum(row["count"] for row in opportunities)
        date_links = [f'<a class="archive-item{active}" id="archive-all-dates" data-date="all" data-clear-date href="{all_dates}"{current}>'
                      f'<span>全部日期</span><span>{total}</span></a>']
        for row in opportunities:
            day = row["date"]
            if recent and iso_date(day) < recent:
                break
            is_current = opportunities_day == day
            current = "date" if is_current else "false"
            active = " is-active" if is_current else ""
            date_links.append(f'<a class="archive-item{active}" data-date="{day}" href="{opportunities_path(day)}" aria-current="{current}">'
                              f'<span>{time_html(day, day.replace("-", "."))}</span><span>{row["count"]}</span></a>')
    else:
        recent = iso_date(issues[0]["date"]) - timedelta(days=6)
        all_dates = category_path(category_id) if category_id else HOME + "?view=all"
        active = ' is-active' if not issue else ""
        current = ' aria-current="page"' if not issue else ""
        date_links = [f'<a class="archive-item{active}" id="archive-all-dates" data-date="all" data-clear-date href="{all_dates}"{current}>'
                      f'<span>全部日期</span><span>{archive_total}</span></a>']
        for row in issues:
            day = row["date"]
            if iso_date(day) < recent:
                break
            is_current = issue and day == issue["date"]
            current = "date" if is_current else "false"
            active = " is-active" if is_current else ""
            href = f'{issue_path(day)}?category={category_id}' if category_id else issue_path(day)
            date_links.append(f'<a class="archive-item{active}" data-date="{day}" href="{href}" aria-current="{current}">'
                              f'<span>{time_html(day, day.replace("-", "."))}</span><span>{row["count"]}</span></a>')
    template = replace(template, 'id="archive-list" aria-label="日期归档"></nav>',
                       'id="archive-list" aria-label="日期归档">' + "".join(date_links) + "</nav>")
    template = replace(template, 'href="./archive.html" aria-label="ALL，查看完整日期归档" hidden',
                       f'href="{ARCHIVE}" aria-label="ALL，查看完整日期归档"')

    if not issue:
        template = replace(template, '<h2 id="source-title">本期来源</h2>', '<h2 id="source-title">来源</h2>')
    source_counts = Counter(item["source"] for item in items)
    first_links = {}
    for item in items:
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


def render_daily(template, meta, revision, sections, footer_content, *schemas):
    template = replace_re(template, script_pattern("data.js"), f'"{HOME}data.js?v={revision}"')
    template = get_head(template, meta, *schemas, person())
    template = template.replace('href="./index.html"', f'href="{HOME}"')
    template = replace(template, '<div class="section-stack" id="section-stack"></div>',
                       '<div class="section-stack" id="section-stack">' + "".join(sections) + "</div>")
    template = replace(template, "<!-- byline-links -->", footer_content)
    app_expression = f'<script src={script_pattern("app.js")}></script>'
    current_script = re.search(app_expression, template)
    if not current_script:
        raise ValueError("Missing app.js script in the daily template")
    template = replace(
        template, current_script.group(),
        f'<script src="{HOME}article-links.js?v={revision}"></script>\n    {current_script.group()}',
    )
    return template, meta


def daily_heading(template, title, index, summary):
    template = replace_re(template, r'<span id="issue-index">[^<]*</span>', f'<span id="issue-index">{html(index)}</span>')
    template = replace_re(template, r'<h1 id="issue-title">.*?</h1>', f'<h1 id="issue-title">{title}</h1>')
    return replace(template, '<p id="issue-summary"></p>', f'<p id="issue-summary">{html(summary)}</p>')


def single_issue_layout(template, issue, issues, categories, opportunities, *, permalink=False):
    """Render the same complete edition on the homepage and its dated page."""
    day = issue["date"]
    by_category = {category["id"]: [item for item in issue["articles"] if item["category"] == category["id"]]
                   for category in categories}
    active = [category for category in categories if by_category[category["id"]]]
    template = static_sidebar(template, issues, categories, issue["articles"], issue=issue, opportunities=opportunities)
    title = time_html(day, chinese_date(day))
    if permalink:
        title = f'<a href="{issue_path(day)}" class="public-card-title">{title}</a>'
    template = daily_heading(template, title, f'ISSUE {issue["number"]}',
                             f'{len(active)} 个栏目 · {issue["count"]} 条内容')
    for key, label in (("prev", "上一期"), ("next", "下一期")):
        short = "previous" if key == "prev" else "next"
        template = replace_re(template, rf'<button class="button" id="{key}-issue"[^>]*>[^<]*</button>',
                              issue_control(f"{key}-issue", issue[f"{short}Date"], label))
    sections = [section_markup(
        cat["short"], link(category_path(cat["id"]), cat["name"], "public-card-title"),
        f'section-{cat["id"]}', [render_card(item) for item in by_category[cat["id"]]], len(by_category[cat["id"]])
    ) for cat in active]
    return template, sections, active


def issue_page(template, issue, issues, categories, revision, topics, opportunities=None):
    template, sections, active = single_issue_layout(template, issue, issues, categories, opportunities)
    day = issue["date"]
    nav = [(BRAND, HOME), ("日期归档", ARCHIVE), (chinese_date(day), issue_path(day))]
    top_titles = [item["title"] for item in issue["articles"][:3]]
    description = f'{chinese_date(day)}的{BRAND}，由 Montane 策展整理 {issue["count"]} 条推荐。包括' + "、".join(top_titles) + "。"
    meta = PageMeta(
        f"{chinese_date(day)}日报 | {BRAND}", description, issue_path(day),
        kind="article", published=day, modified=recorded_update(issue), topics=tuple(cat["name"] for cat in active),
        sources=tuple(dict.fromkeys(item["url"] for item in issue["articles"])),
    )
    return render_daily(template, meta, revision, sections, byline_navigation(categories, topics), article(meta), breadcrumbs(nav))


def archive_page(template, issues, categories, revision, topics):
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
    footer = footer_disclosure(public_links(categories, include_archive=False, topics=topics), "站点导航")
    template = replace(template, '<footer class="calendar-frame public-footer"><div data-theme-picker></div></footer>',
                       f'<footer class="calendar-frame public-footer">{footer}<div data-theme-picker></div></footer>')
    return template, meta


def rich_markup(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return html(value)
    parts = []
    for part in value:
        if isinstance(part, str):
            parts.append(html(part))
        else:
            parts.append(link(part["url"], part["text"], new_tab=True))
    return "".join(parts)


def opportunity_card(item):
    source = ""
    if item.get("source") and item.get("url"):
        source = link(item["url"], item["source"], "source-name", new_tab=True)
    elif item.get("source"):
        source = f'<span class="source-name">{html(item["source"])}</span>'
    topic = f'<span class="card-topic">{html(item["topic"])}</span>' if item.get("topic") else ""
    evidence = f'<span class="evidence">{html(item["evidence"])}</span>' if item.get("evidence") else ""
    category_label = link(OPPORTUNITIES, COLUMN_NAME, "card-category")
    guide = ""
    if item.get("whyClose") or item.get("howToEnter"):
        blocks = []
        if item.get("whyClose"):
            blocks.append(f'<div><dt>为什么离钱近</dt><dd class="reading-reason">{rich_markup(item["whyClose"])}</dd></div>')
        if item.get("howToEnter"):
            blocks.append(f'<div><dt>怎么切入</dt><dd>{rich_markup(item["howToEnter"])}</dd></div>')
        guide = '<dl class="book-reading-guide">' + "".join(blocks) + "</dl>"
    tags = "".join(f"<span>{html(tag)}</span>" for tag in item.get("tags") or [])
    links = []
    for index, row in enumerate(item.get("links") or []):
        css = "button original-link" if index == 0 else "supporting-link"
        links.append(link(row["url"], row["label"], css, new_tab=True))
    footer = ""
    if tags or links:
        footer = (
            f'<div class="card-footer"><div class="tag-list" aria-label="关键词">{tags}</div>'
            f'<div class="card-links">{"".join(links)}</div></div>'
        )
    day = item["issueDate"]
    return (
        f'<article class="article-card is-text-only" id="{html(item["id"])}" data-opportunity-id="{html(item["id"])}">'
        f'<div class="card-body"><div class="card-meta">{source}{topic}{evidence}{category_label}</div>'
        f'<h3><span class="public-card-title">{html(item["title"])}</span></h3>'
        f'<p class="card-summary">{html(item["summary"])}</p>{guide}'
        f'<p class="public-byline">策展与整理：{AUTHOR} · {time_html(day)}</p>'
        f'{footer}</div></article>'
    )


def opportunity_summary(issues, items):
    return f"{BRAND} / MontaneDAILY · {COLUMN_ENGLISH} · {len(issues)} 期 · {len(items)} 条商机"


def opportunities_page(template, issues, categories, daily_issues, revision, topics, *, day=None):
    selected = [issue for issue in issues if day is None or issue["date"] == day]
    if day and not selected:
        raise ValueError(f"No opportunities issue for {day}")
    items = [item for issue in selected for item in issue["items"]]
    route = opportunities_path(day)
    rss_href, atom_href = column_feed_urls(COLUMN_ID)
    if day:
        title = f"{chinese_date(day)} · {COLUMN_NAME} | {BRAND}"
        description = f"{chinese_date(day)}的{BRAND} · {COLUMN_NAME}，整理 {len(items)} 条贴近收入的生意机会，并保留来源与切入方式。"
        heading = time_html(day, chinese_date(day))
        index = f'第 {selected[0]["number"]} 期'
        summary = f"{BRAND} / MontaneDAILY · {COLUMN_ENGLISH} · {len(items)} 条商机"
        modified = day
        nav = [(BRAND, HOME), (COLUMN_NAME, OPPORTUNITIES), (chinese_date(day), route)]
    else:
        title = f"{BRAND} · {COLUMN_NAME} | MontaneDAILY · {COLUMN_ENGLISH}"
        description = OPPORTUNITIES_DESCRIPTION
        heading = html(COLUMN_NAME)
        index = "ALL DATES"
        summary = opportunity_summary(issues, [item for issue in issues for item in issue["items"]])
        modified = issues[0]["date"]
        nav = [(BRAND, HOME), (COLUMN_NAME, route)]
    meta = PageMeta(title, description, route, kind="website", modified=modified,
                    topics=(COLUMN_NAME, COLUMN_ENGLISH), rss_href=rss_href, atom_href=atom_href)
    paths = [(item["title"], opportunities_path(item["issueDate"])) for item in items]
    # Date pages are the crawlable destinations; item titles stay on those pages.
    if day is None:
        paths = [(chinese_date(issue["date"]), opportunities_path(issue["date"])) for issue in issues]
        paths.extend((item["title"], opportunities_path(item["issueDate"])) for item in items)
    sections = []
    for issue in selected:
        day_value = issue["date"]
        title_link = f'<a href="{opportunities_path(day_value)}" class="public-card-title">{time_html(day_value, chinese_date(day_value))}</a>'
        if day:
            title_link = time_html(day_value, chinese_date(day_value))
        cards = [opportunity_card(item) for item in issue["items"]]
        sections.append(section_markup(f'第 {issue["number"]} 期', title_link, f'opp-{day_value}',
                                       cards, len(cards), issue_date=day_value))
    source_items = [{"source": item.get("source") or COLUMN_NAME, "url": item.get("url") or OPPORTUNITIES} for item in items]
    template = static_sidebar(
        template, daily_issues, categories, source_items,
        opportunities=issues, opportunities_active=True, opportunities_day=day,
    )
    template = daily_heading(template, heading, index, summary)
    template = replace(template, '<span>DAILY ISSUE</span>', '<span>马天尼DAILY / MontaneDAILY</span>')
    template = replace(template, '<nav class="issue-nav" aria-label="期刊日期切换">',
                       '<nav class="issue-nav" aria-label="期刊日期切换" hidden>')
    template = replace(template, '<div class="column-subscribe" id="column-subscribe" hidden></div>',
                       column_subscribe(COLUMN_ID, COLUMN_NAME))
    footer = byline_navigation(categories, topics)
    schemas = (collection(meta, paths), breadcrumbs(nav))
    return render_daily(template, meta, revision, sections, footer, *schemas)


def reader_page(meta, title, nav, content, footer, *schemas, return_path=None, indexable=True):
    english = meta.language == "en"
    navigation = breadcrumbs_view(list(nav[:-1]) + [(nav[-1][0], None)], meta.language)
    reader_home = EN_HOME if english else HOME
    wordmark = '<span class="brand-wordmark-en" lang="en">Montane<span class="brand-daily">DAILY</span></span>'
    if not english:
        wordmark = '<span class="brand-wordmark-cn"><span class="brand-name">马天尼</span><span class="brand-daily" lang="en">DAILY</span></span>' + wordmark
    compact = " public-detail-page" if return_path else ""
    return_label = "← Back to the issue" if english else "← 返回本期"
    heading = link(return_path, return_label, "public-detail-return") if return_path else f'<h1>{html(title)}</h1>'
    robots = '' if indexable else '<meta name="robots" content="noindex,follow">'
    return f'''<!doctype html>
<html lang="{meta.language}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#151515">
  {robots}
  <script src="{asset_url("language.js")}?v=20261218"></script>
  <script src="{THEME_SCRIPT}"></script>
  <link rel="stylesheet" href="{asset_url("language.css")}?v=20261218">
  <link rel="stylesheet" href="{asset_url("styles.css")}?v=20261228-curator">
  <link rel="stylesheet" href="{PUBLIC_STYLESHEET}">
  <link rel="stylesheet" href="{THEME_STYLE}">
  <link rel="icon" href="{asset_url("images/wine-glass-oil.png")}">
  <script defer src="{asset_url("byline.js")}"></script>
  <script defer src="{MEDIA_SCRIPT}"></script>
  {render_head(meta, *schemas, breadcrumbs(nav), person())}
</head>
<body class="public-reading{compact}">
  <header class="public-reading-header">
    <div class="public-reading-frame">
      <a class="brand-mark calendar-brand" href="{reader_home}">
        <span class="brand-glass"><img src="{asset_url("images/wine-glass-oil.png")}" width="28" height="28" alt=""></span>
        <span class="brand-wordmark notranslate" translate="no">{wordmark}</span>
      </a>
      {heading}
    </div>
  </header>
  <main class="public-reading-frame">
    {navigation}
    {content}
    <footer class="public-reading-footer public-footer">{footer}<div data-theme-picker></div></footer>
  </main>
</body>
</html>
'''


ABOUT_CHINESE = "马天尼DAILY（马天尼日报，亦称马天尼日刊）是一份关注人类潜能增强（Human Enhancement）的独立研究与科技日刊。"
ABOUT_CONTACT = "mailto:sedanhmt@gmail.com?subject=MontaneDAILY%20%7C%20Consulting"
ABOUT_ENGLISH = (
    "MontaneDAILY, also known by its Chinese names 马天尼日报 and 马天尼日刊, is an independent research and technology daily focused on human enhancement.",
    "I’m Montane, the curator. When I see an instrument that can accompany a musician, I wonder what happens if the player holds back for half a beat. Will the instrument wait?",
    "That’s how I think about human augmentation. What can someone do now, and which decisions are still theirs? "
    "I look for answers in emerging technology, cognitive science, music, fashion, art and yoga. In AI Thinker Watch, I follow the arguments researchers and practitioners make in their own words.",
)


def language_link(path, language):
    label = "English" if language == "en" else "简体中文"
    return f'<p class="public-language"><a href="{path}" lang="{language}" hreflang="{language}">{label}</a></p>'


def about_links(english):
    labels = (("Today’s edition", "Human Enhancement", "Consulting") if english else
              ("今日选读", "人类潜能增强专题", "咨询"))
    topic = topic_path("human-enhancement", "en" if english else "zh-CN")
    return (
        f'<nav class="about-links" aria-label="{"Start reading" if english else "阅读与咨询"}">'
        + link(HOME, labels[0]) + link(topic, labels[1]) + link("#consulting", labels[2]) + '</nav>'
    )


def about_page(footer, brand_names, *, english=False):
    title = "关于马天尼DAILY"
    description = ABOUT_CHINESE + "策展人 Montane 谈选题、研究证据，以及 AI 硬件、音乐科技与人机交互咨询。"
    alternates = alternate_paths(ABOUT, EN_HOME)
    meta = PageMeta(f"{title} | About MontaneDAILY", description, ABOUT, alternates=alternates,
                    topics=("人类潜能增强", "人类能力增强", "Human Enhancement", "Human Augmentation"))
    introduction = "".join(f"<p>{html(paragraph)}</p>" for paragraph in ABOUT_ENGLISH)
    instrument = link(article_path("calculator"), "InstaChord’s KANTAN Play core" if english else "InstaChord 的 KANTAN Play core")
    awareness = link(topic_path("body-awareness"), "Body Awareness" if english else "身体觉察专题")
    if english:
        title = "About MontaneDAILY"
        description = (
            "Meet Montane, curator of MontaneDAILY. Explore the daily, see how I choose stories, "
            "or discuss AI hardware, music technology and human–computer interaction."
        )
        meta = PageMeta(title, description, EN_HOME, language="en", alternates=alternates)
        nav = [(BRAND, HOME), (title, EN_HOME)]
        curator = (
            '<section id="curator" lang="en" aria-label="A note from Montane">'
            f'{introduction}{about_links(True)}'
            '<h2>How I choose what to share</h2>'
            '<p>I choose work that gives me a better question to ask. I link to the original so you can see '
            'where the evidence ends and my interpretation begins.</p>'
            f'<p>{instrument} lets players choose chords by number. '
            'I picked it because I’d like to try playing the same song in a different key. '
            'Could my fingers follow the same path? A product demo alone can’t tell me how easy that feels.</p>'
            f'<p>For the {awareness} collection, I look at what a study actually measured. '
            'A questionnaire can tell us whether people say they notice their breathing more often. '
            'To find out whether they sensed changes in their breathing more accurately, I’d look for a separate test.</p>'
            '</section>'
        )
        consulting = (
            '<h2 id="consulting-title">Discuss a question with Montane</h2>'
            '<p>For a consultation on AI hardware, music technology or human–computer interaction, '
            'tell me who you’re designing for and one decision you’re weighing. '
            'Please leave confidential material out of your first email.</p>'
            f'<p>{link(ABOUT_CONTACT, "Email Montane")} <span>Consulting has no bearing on what I cover.</span></p>'
        )
    else:
        nav = [(BRAND, HOME), (title, ABOUT)]
        curator = (
            '<section id="curator" lang="zh-CN" aria-label="策展人 Montane">'
            f'<p>{html(ABOUT_CHINESE)}</p>'
            '<p>我是 Montane，这份日刊的策展人。看到一件会自动伴奏的乐器，我常常想，如果我故意慢半拍，它会等我吗？</p>'
            '<p>这也是我理解「人类能力增强」（Human Augmentation）的起点。多了这件工具，我能做什么？哪些决定还在我手里？'
            '我在新兴科技、脑认知科学、音乐科技与乐器、时尚艺术和瑜伽研究里找线索，也在 AI Thinker Watch 里读研究者和实践者自己的论述。</p>'
            f'{about_links(False)}'
            '<h2>我怎样选题</h2>'
            '<p>我偏爱能把问题问得更具体的材料。每条推荐都留着原文入口，方便你对照原文，看看哪些是证据，哪些是我的判断。</p>'
            f'<p>{instrument} 用数字选和弦。我选它，是因为想试试同一首歌换个调，手指还能不能沿着原来的路径走。'
            '只看产品演示，我还不知道弹起来顺不顺手。</p>'
            f'<p>{awareness}里，我会先看研究到底测了什么。问卷能记录练习者是否觉得自己更常留意呼吸了。'
            '要知道他们能不能更准确地察觉呼吸的变化，还得另做测试。</p>'
            '</section>'
            '<section lang="en" aria-labelledby="about-english">'
            '<h2 id="about-english">About MontaneDAILY</h2>'
            f'{introduction}</section>'
        )
        consulting = (
            '<h2 id="consulting-title">与 Montane 讨论一个问题</h2>'
            '<p>如果你想咨询 AI 硬件、音乐科技或人机交互方面的问题，欢迎写信说说你在为谁做设计，眼下有哪个具体问题拿不准。初次来信无需提供机密材料。</p>'
            f'<p>{link(ABOUT_CONTACT, "给 Montane 写信")} <span>我独立选题，咨询关系不影响日刊的收录和评价。</span></p>'
        )
    switch = language_link(ABOUT, "zh-CN") if english else language_link(EN_HOME, "en")
    content = (
        f'<div class="public-about">{curator}'
        f'<p class="public-about-slogan" lang="en">Expand Our Possibilities.</p>{switch}'
        f'<aside id="consulting" aria-labelledby="consulting-title">{consulting}</aside></div>'
    )
    site = website(brand_names)
    schema = {
        "@type": "AboutPage",
        "url": meta.url,
        "name": title,
        "alternateName": "About MontaneDAILY",
        "description": meta.description,
        "inLanguage": "en" if english else ["zh-CN", "en"],
        "isPartOf": {"@id": site["@id"]},
        "about": [{"@id": site["@id"]}, {"@id": site["publisher"]["@id"]}],
    }
    return reader_page(meta, title, nav, content, footer, schema, site), meta


def home_page(template, issues, categories, revision, topics, brand_names, opportunities):
    latest = issues[0]
    modified = max(updated(latest, latest["date"]), *(updated(item, item["issueDate"]) for item in latest["articles"]))
    meta = PageMeta(HOME_TITLE, HOME_DESCRIPTION, HOME, modified=modified,
                    topics=tuple(cat["name"] for cat in categories),
                    og_title=HOME_OG_TITLE, og_description=HOME_OG_DESCRIPTION)
    template, sections, _ = single_issue_layout(template, latest, issues, categories, opportunities, permalink=True)
    # Keep these links outside the story list, which the reader replaces on startup.
    intro = (
        '<nav class="home-intro" aria-label="日报导航">'
        '<span>马天尼日报（MontaneDAILY）由 Montane 策展。</span>'
        '<span class="home-links">'
        + link(ABOUT, "关于日报") + link(ARCHIVE, "日期归档")
        + link(topic_path("human-enhancement"), "人类潜能增强")
        + '</span></nav>'
    )
    template = replace(template, '<p id="issue-load-status"', intro + '<p id="issue-load-status"')
    if len(issues) > 1:
        past = ['<nav class="home-editions" aria-label="往期"><span>往期</span>']
        for issue in issues[1:7]:
            day = issue["date"]
            past.append(f'<a href="{issue_path(day)}">{time_html(day, day.replace("-", "."))}</a>')
        past.append(link(ARCHIVE, "日期归档") + '</nav>')
        marker = '<section class="favorites-panel"'
        template = replace(template, marker, "".join(past) + marker)
    aliases = "、".join(brand_names[1:])
    footer = (f'<p class="byline-brand-names">{BRAND}（{html(brand_names[0])}）也写作{html(aliases)}。</p>'
              + byline_navigation(categories, topics))
    return render_daily(template, meta, revision, sections, footer, website(brand_names))


def aggregate_page(template, issues, categories, research, revision, topics, brand_names, *, category=None, editorial=None, opportunities=None):
    if category is None:
        return home_page(template, issues, categories, revision, topics, brand_names, opportunities)
    category_id = category["id"]
    categories_by_id = {cat["id"]: cat for cat in categories}
    populated = []
    for issue in issues:
        matches = [item for item in issue["articles"] if item["category"] == category_id]
        if matches:
            populated.append((issue, matches))
    items = [item for _, matches in populated for item in matches]
    title = category["name"]
    footer = byline_navigation(categories, topics)
    description = CATEGORY_INTROS.get(category_id, f"{BRAND}中的{title}推荐与原文出处。")
    route = category_path(category_id)
    rss_href, atom_href = column_feed_urls(category_id)
    meta = PageMeta(f"{title} | {BRAND}", description, route, kind="website",
                    modified=max(updated(item, item["issueDate"]) for item in items),
                    topics=(title, *category.get("topics", ())),
                    rss_href=rss_href, atom_href=atom_href)
    paths = [(chinese_date(issue["date"]), issue_path(issue["date"])) for issue, _ in populated]
    paths.extend((item["title"], article_path(item["id"])) for item in items if item["id"] in research or item["id"] in (editorial or {}))
    schemas = (collection(meta, paths), breadcrumbs([(BRAND, HOME), (title, route)]))
    sections = []
    for issue, matches in populated:
        day = issue["date"]
        title_link = f'<a href="{issue_path(day)}" class="public-card-title">{time_html(day, chinese_date(day))}</a>'
        cards = [render_card(item, category=categories_by_id[item["category"]]) for item in matches]
        sections.append(section_markup(f'第 {issue["number"]} 期', title_link, f'issue-{day}',
                                       cards, len(cards), issue_date=day))
    if category_id == "daily-books" and BOOKS_TOPIC in topics:
        template = replace(
            template, '<nav class="topic-filter" id="topic-filter" aria-label="栏目主题" hidden></nav>',
            '<nav class="topic-filter" id="topic-filter" aria-label="书籍导航">'
            + link(topic_path(BOOKS_TOPIC), "书籍专题", "button") + '</nav>',
        )
    else:
        related = ((topic["title"], topic_path(key)) for key, topic in topics.items() if topic["category"] == category_id)
        sections.insert(0, topic_navigation(related, "专题"))
    template = static_sidebar(template, issues, categories, items, category_id=category_id, opportunities=opportunities)
    template = daily_heading(template, html(title), "ALL DATES", f'{len(populated)} 个期次 · {len(items)} 条内容')
    template = replace(template, '<span>DAILY ISSUE</span>', '<span>DAILY INDEX</span>')
    template = replace(template, '<nav class="issue-nav" aria-label="期刊日期切换">',
                       '<nav class="issue-nav" aria-label="期刊日期切换" hidden>')
    template = replace(template, '<div class="column-subscribe" id="column-subscribe" hidden></div>',
                       column_subscribe(category_id, title))
    return render_daily(template, meta, revision, sections, footer, *schemas)


def detail_header(title, metadata, summary, byline, *, reason="", research=False):
    meta_line = f'<p class="public-detail-meta">{metadata}</p>' if metadata else ""
    summary_class = "public-detail-summary"
    if research:
        summary_class += " public-research-summary"
    return (
        '<header class="public-detail-header">'
        f'{meta_line}'
        f'<h1>{html(title)}</h1><p class="{summary_class}">{html(summary)}</p>'
        f'{reason}<p class="public-byline">{byline}</p></header>'
    )


def research_page(item, note, category, footer, editorial, details, topics, translation=None):
    route = article_path(item["id"])
    day = item["issueDate"]
    title = item["title"]
    changed = max(updated(item, day), updated(note, day), updated(editorial or {}, day))
    visual = resolve_visual(item)
    if visual and visual.startswith("/"):
        visual = ORIGIN + visual
    nav = [(BRAND, HOME), (category["name"], category_path(category["id"])), (title, route)]
    meta = PageMeta(details["seoTitle"], details["seoDescription"], route,
                    kind="article", published=details["datePublished"], modified=details["dateModified"], image=visual,
                    image_alt=item.get("image", {}).get("alt") if visual else None,
                    topics=(category["name"], *item["tags"]), sources=tuple(row["url"] for row in details["sourceLinks"]))
    if translation:
        meta = with_meta(meta, alternates=alternate_paths(route, english_article_path(item["id"])))
    source = link(item["url"], item["source"], new_tab=True)
    source_type = html(item.get("sourceType", ""))
    evidence = html(evidence_label(item))
    revised = f' · 笔记更新于 {time_html(changed)}' if changed != day else ""
    return_path = f'{issue_path(day)}#article-{item["id"]}'
    byline = (
        f'策展与解读：{AUTHOR} · 收录于 '
        f'<a href="{return_path}">{time_html(day, chinese_date(day))}日报</a>{revised}'
    )
    metadata = (
        f'{source} <span>{source_type} · {evidence}</span> '
        f'{source_date(item)}'
    )
    header = detail_header(title, metadata, item["summary"], byline, reason=reading_guide_markup(item), research=True)
    findings_label = "论文主要主张" if "观点" in evidence_label(item) else "主要发现"
    fields = [("核心研究问题", "question"), (findings_label, "findings"),
              ("证据局限", "limitations"), ("编辑启发", "implications")]
    sections = "".join(f'<section class="public-research-field"><h3>{label}</h3><p>{html(note[field])}</p></section>'
                       for label, field in fields)
    links = link(item["url"], "阅读原文", "button original-link", new_tab=True) + linked_media_action(item)
    support = item.get("supportingSource", {})
    if external(support.get("url")):
        links += link(support["url"], support["label"], "supporting-link", new_tab=True)
    localized = language_link(english_article_path(item["id"]), "en") if translation else ""
    content = (f'<article class="public-research">{localized}{header}'
               f'<p class="public-source-links">{links}</p>{item.get("_audio", "")}{story_figure(item)}'
               f'<div class="public-detail-body">{render_editorial(editorial)}'
               '<section class="public-research-notes" aria-labelledby="research-notes-heading">'
               f'<h2 id="research-notes-heading">研究笔记</h2>{sections}</section>'
               f'{article_topics(details, topics)}</div></article>')
    return reader_page(meta, title, nav, content, footer, article(meta), return_path=return_path), meta


YOUTUBE_PLAYER = re.compile(r"(https://www\.youtube(?:-nocookie)?\.com/embed/)([A-Za-z0-9_-]{11})")


def supplemental_videos(source, items):
    """Bind reviewed video IDs to the original source and primary player, without changing the archive."""
    path = source / "data" / "supplemental-videos.json"
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Expected a list of supplemental videos")
    articles = {item["id"]: item for item in items}
    primary = {}
    for key, item in articles.items():
        player = (item.get("image") or {}).get("embed")
        if player and (match := YOUTUBE_PLAYER.fullmatch(player)):
            primary[key] = match.groups()
    used = {video for _, video in primary.values()}
    extra = {}
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) != {"id", "source", "primary", "video", "alt", "credit"}
                or any(not isinstance(value, str) or not value.strip() for value in entry.values())):
            raise ValueError("Invalid supplemental video metadata")
        key, video = entry["id"], entry["video"]
        if (key not in primary or articles[key]["url"] != entry["source"]
                or articles[key]["image"]["embed"] != entry["primary"]):
            raise ValueError(f"Supplemental video does not match article {key}")
        if key in extra or video in used or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
            raise ValueError(f"Duplicate or invalid supplemental video for {key}")
        used.add(video)
        extra[key] = {
            "embed": primary[key][0] + video, "alt": entry["alt"], "credit": entry["credit"],
            "page": "https://www.youtube.com/watch?v=" + video,
            "license": "https://www.youtube.com/static?template=terms",
        }
    return extra


def story_figure(item):
    markup = detail_figure(item)
    if item.get("_supplemental"):
        markup += detail_figure({**item, "image": item["_supplemental"]})
    visual = item.get("_visual") or ""
    if item.get("_visual_has_video") and not (item.get("image") or {}).get("embed"):
        return visual + markup
    return markup + visual


LEGACY_LINK_ONLY_EMBEDS_2026_12_24 = frozenset({
    "addac322", "assisttext", "exquis", "gendy", "glayden", "glover", "jam",
    "jambot", "lab-tian", "meetup", "mimu", "muro", "virtualkeys",
})


def is_link_only_embed(item):
    image = item.get("image") or {}
    if image.get("display") == "link":
        return True
    return item.get("issueDate") == "2026-12-24" and item.get("id") in LEGACY_LINK_ONLY_EMBEDS_2026_12_24


link_only_music_video = is_link_only_embed


def linked_media_action(item):
    image = item.get("image") or {}
    page = image.get("page")
    if is_link_only_embed(item) and not image.get("src") and external(page) and page != item["url"]:
        label = image.get("alt") or "查看原站媒体"
        return link(page, label, "original-link supporting-link", new_tab=True)
    return ""


def primary_player(item, *, detail=False):
    image = item.get("image") or {}
    if is_link_only_embed(item):
        return ""
    embed = image.get("embed")
    if not external(embed):
        return ""
    parsed = urlsplit(embed)
    prefix = {"player.vimeo.com": "/video/", "bandcamp.com": "/EmbeddedPlayer/"}.get(parsed.netloc)
    if not (YOUTUBE_PLAYER.fullmatch(embed) or
            (parsed.scheme == "https" and prefix and parsed.path.startswith(prefix))):
        return ""
    square = image.get("display") == "square"
    css = "public-detail-player" if detail else "public-card-player"
    if detail and square:
        css += " public-detail-player-square"
    frame = (f'<iframe class="{css}" src="{html(embed)}" '
             f'title="{html(image.get("alt") or item["title"])}" loading="lazy" '
             'referrerpolicy="strict-origin-when-cross-origin" allow="encrypted-media; picture-in-picture" allowfullscreen></iframe>')
    if detail:
        return frame
    modifier = " media-embed-square" if square else ""
    return f'<div class="card-visual media-embed{modifier}">{frame}</div>'


def card_visual(item):
    reviewed_visual = item.get("_visual") or ""
    if item.get("_visual_has_video") or is_link_only_embed(item):
        return reviewed_visual or primary_player(item)
    return primary_player(item) or reviewed_visual


def detail_figure(item):
    image = item.get("image") or {}
    embed = image.get("embed")
    media = primary_player(item, detail=True) or picture_markup(item, detail=True)
    if not media:
        return ""
    credit = image.get("credit")
    caption = ""
    if credit:
        page = image.get("page") or embed or item["url"]
        license_url = image.get("license")
        attribution = link(page, credit, "image-credit", new_tab=True) if external(page) else html(credit)
        if external(license_url) and license_url != page:
            attribution += " · " + link(license_url, "许可", "image-license", new_tab=True)
        caption = f'<figcaption>{attribution}</figcaption>'
    return f'<figure class="public-detail-figure">{media}{caption}</figure>'


def story_page(item, note, category, footer, details, topics):
    day = item["issueDate"]
    item_id = item["id"]
    title = item["title"]
    route = article_path(item_id)
    issue = issue_path(day)
    return_path = f'{issue}#article-{item_id}'
    visual = resolve_visual(item)
    if visual and visual.startswith("/"):
        visual = ORIGIN + visual
    nav = [(BRAND, HOME), (category["name"], category_path(category["id"])), (title, route)]
    changed = max(filter(None, (recorded_update(item), recorded_update(note or {}), day)))
    meta = PageMeta(details["seoTitle"], details["seoDescription"], route,
                    kind="article", published=details["datePublished"], modified=details["dateModified"],
                    image=visual, image_alt=(item.get("image") or {}).get("alt"),
                    topics=(category["name"], *item["tags"]), sources=tuple(row["url"] for row in details["sourceLinks"]))
    metadata = (
        f'{source_name(item)} <span>{html(evidence_label(item))}</span> '
        f'{source_date(item)}'
    )
    byline = (
        f'策展与摘要：{AUTHOR} · 收录于 <a href="{issue}">{time_html(day, chinese_date(day))}日报</a>'
        f'{f" · 更新于 {time_html(changed)}" if changed != day else ""}'
    )
    header = detail_header(title, metadata, item["summary"], byline, reason=reading_guide_markup(item))
    body = []
    book = item.get("book")
    podcast = item.get("podcast")
    actions = [source_action(item), linked_media_action(item)]
    if book:
        reading_guide = book_reading_guide(book)
        body.extend((book_metadata(book), reading_guide))
        if reading_guide:
            actions[0] = link(item["url"], "查看书籍", "button original-link", new_tab=True)
        if external(book.get("preview")):
            actions.append(link(book["preview"], "打开出版社试读", "supporting-link", new_tab=True))
    audio = item.get("_audio", "")
    if podcast:
        body.append(f'<p class="podcast-details">{html(podcast["participants"])} · {html(podcast["duration"])}</p>')
        if external(podcast.get("listenUrl")) and (not audio or podcast["listenUrl"] != item["url"]):
            actions.append(link(podcast["listenUrl"], "收听本集", "supporting-link", new_tab=True))
    support = item.get("supportingSource") or {}
    if external(support.get("url")):
        actions.append(link(support["url"], support["label"], "supporting-link", new_tab=True))
    tags = ''.join(f'<span>{html(tag)}</span>' for tag in item["tags"])
    content = (
        f'<article class="public-reader-detail{" public-detail-editorial" if note else ""}" '
        f'data-article-id="{item_id}"{somaflow_attribute(item)}>'
        f'{header}<div class="tag-list" aria-label="关键词">{tags}</div>'
        f'<p class="public-source-links">{"".join(actions)}</p>{audio}{story_figure(item)}'
        f'<div class="public-detail-body">{"".join(body)}{render_editorial(note)}'
        f'{article_topics(details, topics)}</div></article>'
    )
    return reader_page(meta, title, nav, content, footer, article(meta), return_path=return_path, indexable=note is not None), meta


def topic_navigation(links, label):
    links = "".join(link(path, title) for title, path in links)
    return f'<nav class="public-topic-links" aria-label="{html(label)}"><strong>{html(label)}</strong>{links}</nav>' if links else ""


def article_topics(details, topics):
    return topic_navigation(((topics[key]["title"], topic_path(key)) for key in details["topics"]), "相关专题")


def load_topic_content(source, config, items):
    topics = json.loads((source / "data" / "seo-topics.json").read_text(encoding="utf-8"))
    groups = {group["topic"]: group for group in config["groups"] if group.get("topic")}
    item_ids = {item["id"] for item in items}
    for key, row in topics.items():
        if key not in groups or set(row["related"]) - topics.keys():
            raise ValueError(f"Unknown topic or related topic: {key}")
        for content in (row, *([row["english"]] if "english" in row else [])):
            if not content["title"].strip() or not content["description"].strip() or len(content["intro"]) < 2:
                raise ValueError(f"Topic needs an authored introduction: {key}")
        if key == BOOKS_TOPIC:
            row["featured"] = [item["id"] for item in items if item.get("book")]
        elif set(row["featured"]) - item_ids or not row["featured"]:
            raise ValueError(f"Topic has missing featured articles: {key}")
        note = row.get("curatorNote")
        if note:
            if not (note["question"].strip() and note["paragraphs"] and note["sources"]):
                raise ValueError(f"Missing curator evidence: {key}")
            if not all(external(ref["url"]) and ref["url"].startswith("https://") and ref["label"].strip()
                       for ref in note["sources"]):
                raise ValueError(f"Invalid curator reference: {key}")
            if note.get("issue") is not None:
                iso_date(note["issue"]["date"])
        for reference in [*row.get("references", []), *row.get("research", [])]:
            if not external(reference["url"]):
                raise ValueError(f"Invalid public topic source: {key}")
        for reference in row.get("research", []):
            if reference.get("publishedAt") is not None:
                iso_date(reference["publishedAt"])
        row["category"] = groups[key]["category"]
    return topics


def list_section(css, label, entries):
    if not entries:
        return ""
    return (f'<section class="{css}"><h2>{label}</h2><ul>'
            + "".join(f"<li>{entry}</li>" for entry in entries) + "</ul></section>")


def curator_note(content):
    note = content.get("curatorNote")
    if not note:
        return ""
    refs = [link(ref["url"], ref["label"], new_tab=True) for ref in note["sources"]]
    if note.get("issue"):
        refs.insert(0, link(issue_path(note["issue"]["date"]), note["issue"]["label"]))
    return (
        '<section class="curator-note" id="curator-note">'
        f'<small>策展笔记 · Montane</small> · {time_html(content["updatedAt"])}'
        f'<h2>{html(note["question"])}</h2>'
        + "".join(f"<p>{html(line)}</p>" for line in note["paragraphs"])
        + '<p class="public-topic-links">' + " · ".join(refs) + '</p></section>'
    )


def topic_page(key, topics, items, research, details, footer, *, translations=None, english=False):
    topic = topics[key]
    books = key == BOOKS_TOPIC
    language = "en" if english else "zh-CN"
    content = topic["english"] if english else topic
    title = content["title"]
    route = topic_path(key, language)
    alternates = alternate_paths(topic_path(key), topic_path(key, "en")) if translations else ()
    matched = [item for item in items if key in details[item["id"]]["topics"]]
    by_id = {item["id"]: item for item in matched}
    featured = [by_id[item_id] for item_id in topic["featured"]]
    if english:
        featured = [by_id[item_id] for item_id in translations if item_id in by_id]
    if not featured:
        raise ValueError(f"No editorial selections for public topic: {key}")
    modified = max(topic["updatedAt"], *(details[item["id"]]["dateModified"] for item in (featured if english else matched)))
    meta = PageMeta(f'{title} | {"MontaneDAILY" if english else BRAND}', content["description"], route,
                    modified=modified, language=language, alternates=alternates)
    nav = [("MontaneDAILY", EN_HOME), (title, route)] if english else [(BRAND, HOME), (title, route)]
    labels = (("Selected reading", "Research and evidence", "Earlier editions", "Related topics", "References")
              if english else ("全部书目" if books else "精选阅读", "最新研究与证据", "历史收录", "相关专题", "背景资料"))

    def article_row(item):
        item_id = item["id"]
        if english:
            translated = translations[item_id]
            return translated["title"], english_article_path(item_id), translated["summary"]
        return item["title"], article_path(item_id), item["summary"]

    featured_links = [article_row(item) for item in featured]
    picks = []
    for item, (heading, path, summary) in zip(featured, featured_links):
        metadata = ""
        if books:
            day = item["issueDate"]
            edition = link(issue_path(day), f'{chinese_date(day)}收录', "supporting-link")
            metadata = book_metadata(item["book"]) + f'<p>{edition}</p>'
        picks.append(f'{link(path, heading)}{metadata}<p>{html(summary)}</p>')
    dated = []
    for item in (featured if english else matched):
        if item["id"] not in research:
            continue
        heading, path, _ = article_row(item)
        note = (translations[item["id"]] if english else research[item["id"]])["findings"]
        evidence = "Peer-reviewed research" if english else evidence_label(item)
        day = item.get("publishedAt")
        prefix = f"{time_html(day)} · " if day else ""
        dated.append((day or "", f'{link(path, heading)} <small>{prefix}{html(evidence)}</small><p>{html(note)}</p>'))
    if not english:
        for row in topic.get("research", []):
            day = row.get("publishedAt")
            prefix = f"{time_html(day)} · " if day else ""
            dated.append((day or "", f'{link(row["url"], row["title"], new_tab=True)} '
                          f'<small>{prefix}{html(row["evidence"])}</small><p>{html(row["summary"])}</p>'))
    if not dated and not books:
        raise ValueError(f"No research or benchmark references for public topic: {key}")
    history = []
    archived = [] if books else featured if english else matched
    for day in sorted({item["issueDate"] for item in archived}, reverse=True):
        issue_name = f'{day} edition (Chinese)' if english else f"{chinese_date(day)}日报"
        entries = (article_row(item) for item in archived if item["issueDate"] == day)
        history.append(link(issue_path(day), issue_name)
                       + "<ul>" + "".join(f"<li>{link(path, heading)}</li>" for heading, path, _ in entries) + "</ul>")
    related = []
    for related_key in topic["related"]:
        label = topics[related_key]["title"]
        if english:
            label = f"{label} (Chinese)"
        related.append(link(topic_path(related_key), label))
    references = [link(row["url"], row["label"], new_tab=True) for row in content.get("references", [])]
    swap = language_link(topic_path(key), "zh-CN") if english else language_link(topic_path(key, "en"), "en")
    body = ('<div class="public-topic">'
            + (swap if alternates else "")
            + '<div class="topic-intro">' + "".join(f"<p>{html(paragraph)}</p>" for paragraph in content["intro"]) + '</div>'
            + curator_note(content)
            + list_section("topic-featured", labels[0], picks)
            + list_section("topic-research", labels[1], [entry for _, entry in sorted(dated, key=lambda row: row[0], reverse=True)])
            + list_section("topic-history", labels[2], history)
            + list_section("topic-related", labels[3], related)
            + list_section("topic-references", labels[4], references)
            + ('<p class="public-topic-links">' + link(ABOUT + "#consulting", "与 Montane 讨论一个问题") + '</p>'
               if content.get("curatorNote") else "")
            + '</div>')
    schema = collection(meta, [(heading, path) for heading, path, _ in featured_links])
    return reader_page(meta, title, nav, body, footer, schema), meta


def english_research_page(item, translation, details, footer):
    title = translation["title"]
    page = english_article_path(item["id"])
    chinese = article_path(item["id"])
    meta = PageMeta(details["seoTitle"], details["seoDescription"], page, kind="article",
                    published=details["datePublished"], modified=details["dateModified"],
                    language="en", alternates=alternate_paths(chinese, page), topics=tuple(translation["keywords"]),
                    sources=tuple(row["url"] for row in details["sourceLinks"]))
    nav = [("MontaneDAILY", EN_HOME), (title, page)]
    labels = ("Research question", "Main findings", "Limits of the evidence", "Editorial implications")
    sections = "".join(f'<section class="public-research-field"><h3>{label}</h3>'
                       f'<p>{html(translation[field])}</p></section>' for label, field in zip(labels, RESEARCH_FIELDS))
    original = link(item["url"], item["source"], "button original-link", new_tab=True)
    references = ""
    for index, row in enumerate(details["sourceLinks"][1:], start=1):
        references += link(row["url"], f"Supporting source {index}", "supporting-link", new_tab=True)
    day = item["issueDate"]
    return_path = f'{issue_path(day)}#article-{item["id"]}'
    byline = f'Curated and interpreted by {AUTHOR} · Published {time_html(meta.published)}'
    metadata = source_date(item, english=True)
    header = detail_header(title, metadata, translation["summary"], byline, research=True)
    content = (f'<article class="public-research">{language_link(chinese, "zh-CN")}{header}'
               f'<p class="public-source-links">{original}{references}</p>'
               f'<div class="public-detail-body">{render_editorial(translation["editorial"], english=True)}'
               '<section class="public-research-notes" aria-labelledby="research-notes-heading">'
               f'<h2 id="research-notes-heading">Research notes</h2>{sections}</section></div></article>')
    return reader_page(meta, title, nav, content, footer, article(meta), return_path=return_path), meta


def output_revision(output):
    return (output / HOME.strip("/") / "data/en/version").read_text(encoding="ascii").strip()


def write_page(output, page, *, alias=None):
    content, meta = page
    # These files and the text packs must come from this exact Pages release.
    content = re.sub(r'((?:src|href)=")(?:\./|/martini-daily/)(language\.js|language\.css|app\.js|archive\.js|montane-read\.js)(?:\?[^"]*)?"',
                     lambda match: f'{match[1]}{HOME}{match[2]}?v={output_revision(output)}"', content)
    target = output / (alias or meta.path).strip("/") / "index.html"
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
            highlights = collect_highlights(source / "editions", {
                row[0] for row in db.execute("SELECT DISTINCT issue_date FROM articles WHERE category = 'daily-books'")
            })
        export_archive(snapshot, output / HOME.strip("/"), book_supplements=highlights)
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
    editorial = load_editorial(source, items)
    categories_by_id = {cat["id"]: cat for cat in categories}
    keywords = load_keywords(source)
    brand = keywords["brand"]
    brand_names = (brand["english"], *brand["aliases"],
                   *(row["name"] for aliases in brand["searchAliases"].values() for row in aliases if row["enabled"]))
    topics = load_topic_content(source, keywords, items)
    translations = json.loads((source / "data" / "seo-english.json").read_text(encoding="utf-8"))["articles"]
    for item_id, translation in translations.items():
        if item_id not in research or any(not translation[field].strip() for field in ("title", "summary", *RESEARCH_FIELDS)):
            raise ValueError(f"English translation needs an existing research note and complete prose: {item_id}")
        validate_editorial(translation.get("editorial"), f"{item_id} (English)")
    details = {}
    english_details = {}
    for item in items:
        item_id = item["id"]
        day = item["issueDate"]
        note, edit = research.get(item_id), editorial.get(item_id)
        translation = translations.get(item_id)
        curated = [key for key, topic in topics.items() if item_id in topic["featured"]]
        references = editorial_sources(item, edit)
        rendered = dict(item, summary=note["findings"] if note else edit["lead"] if edit else item["summary"])
        details[item_id] = article_metadata(
            rendered, keywords, canonical_url=canonical(article_path(item_id)), author=AUTHOR,
            modified=max(updated(note or {}, day), updated(edit or {}, day)),
            curated_topics=curated + (translation["topics"] if translation else []), source_links=references,
        )
        if translation:
            translated = dict(item, title=translation["title"], summary=translation["summary"],
                              issueDate=translation["publishedAt"], tags=translation["keywords"],
                              seo={"primaryKeyword": translation["keywords"][0]}, topic="")
            english_details[item_id] = article_metadata(
                translated, keywords, canonical_url=canonical(english_article_path(item_id)), author=AUTHOR,
                modified=recorded_update(translation), curated_topics=translation["topics"],
                language="en", source_links=editorial_sources(item, translation["editorial"]),
            )
    # Research topics need evidence. The book collection needs a real entry from the archive.
    topics = {
        key: topic for key, topic in topics.items()
        if (bool(topic["featured"]) if key == BOOKS_TOPIC else topic.get("research") or
            any(item_id in research and key in row["topics"] for item_id, row in details.items()))
    }
    for row in [*details.values(), *english_details.values()]:
        row["topics"] = [key for key in row["topics"] if key in topics]
    for topic in topics.values():
        topic["related"] = [key for key in topic["related"] if key in topics]
    opportunities = load_opportunities(source)
    template = (source / "index.html").read_text(encoding="utf-8")
    intro = re.search(r'<p class="byline-intro">([^<]+)</p>', template)
    if not intro:
        raise ValueError("Missing footer introduction in index.html")
    reading_footer = footer_disclosure(intro[0] + byline_navigation(categories, topics))
    english_topic_ids = [key for key, topic in topics.items()
                         if "english" in topic and any(key in row["topics"] for row in english_details.values())]
    english_navigation = [("About MontaneDAILY", EN_HOME),
                          *((topics[key]["english"]["title"], topic_path(key, "en")) for key in english_topic_ids),
                          ("中文日报", HOME)]
    english_footer = footer_disclosure(
        '<p class="byline-intro">Montane curates research, books and listening on technology, cognition, music, art and bodily practice. Each recommendation links to its original source.</p>'
        '<details class="byline-navigation"><summary>Site navigation</summary>'
        '<nav class="public-links" aria-label="Site navigation">'
        + "".join(link(path, title) for title, path in english_navigation) + '</nav></details>'
    )
    archive = (source / "archive.html").read_text(encoding="utf-8")
    release = output / HOME.strip("/")
    translation_files = [f'data/en/{key}.json' for key in
                         ('common', 'topics', *(issue['date'] for issue in issues))]
    # In the importer's first (private) build, a new issue may not have a pack yet.
    theme_assets = [release / name for name in (*THEME_ASSETS, *BILINGUAL_ASSETS, *translation_files)
                    if name not in translation_files or (source / name).is_file()]
    for path in theme_assets:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((source / path.relative_to(release)).read_bytes())
    version_file = release / "data/en/version"
    version_file.parent.mkdir(parents=True, exist_ok=True)
    stamp = sha256()
    for file in theme_assets:
        if file.name in BILINGUAL_ASSETS or file.parent == version_file.parent:
            stamp.update(file.name.encode())
            stamp.update(file.read_bytes())
    version_file.write_text(stamp.hexdigest()[:16], encoding="ascii")
    theme_assets.append(version_file)
    catalog = json.dumps(sorted(item["id"] for item in items), ensure_ascii=True, separators=(",", ":"))
    research_catalog = json.dumps(sorted(research), ensure_ascii=True, separators=(",", ":"))
    supplemental = supplemental_videos(source, items)
    for item in items:
        item["_supplemental"] = supplemental.get(item["id"])
    prepare_visuals(source, items)
    for item in items:
        if not (card_visual(item) or resolve_visual(item)):
            item["_visual"] = (
                '<div class="source-visual"><figure>'
                '<img class="daily-visual-placeholder" width="640" height="360" loading="lazy"'
                f' decoding="async" alt="" src="{asset_url("images/daily-visual-placeholder.png")}">'
                '</figure></div>'
            )
    card_visuals = {item["id"]: markup for item in items if (markup := card_visual(item))}
    visuals = json.dumps(card_visuals, ensure_ascii=False, separators=(",", ":"))
    players = json.dumps(prepare_audio(source, items), ensure_ascii=False, separators=(",", ":"))
    links_script = release / "article-links.js"
    links_script.write_text(f"window.MARTINI_PUBLIC_ARTICLE_IDS = {catalog};\n"
                            f"window.MARTINI_RESEARCH_ARTICLE_IDS = {research_catalog};\n"
                            f"window.MARTINI_AUDIO_PLAYERS = {players};\n"
                            f"window.MARTINI_VISUALS = {visuals};\n", encoding="utf-8")
    fingerprint = sha256()
    for data_file in [links_script, release / "data.js", *sorted((release / "data").rglob("*.js"))]:
        fingerprint.update(data_file.read_bytes())
    revision = fingerprint.hexdigest()[:16]
    pages = [write_page(output, aggregate_page(template, issues, categories, research, revision, topics, brand_names, opportunities=opportunities))]
    for issue in issues:
        pages.append(write_page(output, issue_page(template, issue, issues, categories, revision, topics, opportunities=opportunities)))
    feed = pages[1:]
    pages.append(write_page(output, archive_page(archive, issues, categories, revision, topics)))
    pages.append(write_page(output, about_page(reading_footer, brand_names)))
    pages.append(write_page(output, about_page(english_footer, brand_names, english=True)))
    aliases = []
    column_feeds = []
    for category in categories:
        page = aggregate_page(template, issues, categories, research, revision, topics, brand_names, category=category, editorial=editorial, opportunities=opportunities)
        pages.append(write_page(output, page))
        alias = f'{HOME}categories/{category["id"]}/'
        write_page(output, page, alias=alias)
        aliases.append(alias)
        entries = []
        for item in items:
            if item["category"] != category["id"]:
                continue
            detail = details[item["id"]]
            entries.append(FeedEntry(
                item["title"], item["summary"], canonical(article_path(item["id"])),
                item["issueDate"], detail.get("dateModified"),
            ))
        if entries:
            folder = release / category["id"]
            write_feeds(
                folder, entries,
                title=f"{BRAND} · {category['name']}",
                description=CATEGORY_INTROS.get(category["id"], f"{BRAND}中的{category['name']}推荐与原文出处。"),
                link=canonical(category_path(category["id"])),
                rss_href=column_feed_urls(category["id"])[0],
                atom_href=column_feed_urls(category["id"])[1],
            )
            column_feeds.extend((folder / "rss.xml", folder / "atom.xml"))
    if opportunities:
        pages.append(write_page(output, opportunities_page(
            template, opportunities, categories, issues, revision, topics)))
        for issue in opportunities:
            pages.append(write_page(output, opportunities_page(
                template, opportunities, categories, issues, revision, topics, day=issue["date"])))
        opp_entries = [
            FeedEntry(
                item["title"], item["summary"],
                canonical(opportunities_path(item["issueDate"])) + "#" + item["id"],
                item["issueDate"],
            )
            for issue in opportunities for item in issue["items"]
        ]
        folder = release / COLUMN_ID
        write_feeds(
            folder, opp_entries,
            title=f"{BRAND} · {COLUMN_NAME}",
            description=OPPORTUNITIES_DESCRIPTION,
            link=canonical(OPPORTUNITIES),
            rss_href=column_feed_urls(COLUMN_ID)[0],
            atom_href=column_feed_urls(COLUMN_ID)[1],
        )
        column_feeds.extend((folder / "rss.xml", folder / "atom.xml"))
    for item in items:
        item_id = item["id"]
        category = categories_by_id[item["category"]]
        if item_id in research:
            pages.append(write_page(output, research_page(
                item, research[item_id], category, reading_footer, editorial.get(item_id), details[item_id], topics,
                translations.get(item_id))))
            if item_id in translations:
                pages.append(write_page(output, english_research_page(
                    item, translations[item_id], english_details[item_id], english_footer)))
        else:
            pages.append(write_page(output, story_page(item, editorial.get(item_id), category, reading_footer, details[item_id], topics)))
    for key in topics:
        localized = {item_id: translations[item_id] for item_id, row in english_details.items()
                     if key in row["topics"]} if key in english_topic_ids else None
        pages.append(write_page(output, topic_page(key, topics, items, research, details, reading_footer,
                                                  translations=localized)))
        if localized:
            pages.append(write_page(output, topic_page(key, topics, items, research, details, english_footer,
                                                      translations=localized, english=True)))
    seo_index = release / "data" / "article-seo.json"
    seo_index.write_text(json.dumps({"articles": details, "translations": english_details, "topics": list(topics)},
                                    ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    summary_only = {article_path(item["id"]) for item in items
                    if item["id"] not in research and item["id"] not in editorial}
    write_sitemap(release, [page for page in pages if page.path not in summary_only])
    write_feeds(release, feed)

    files = [
        *theme_assets,
        *(output / page.path.strip("/") / "index.html" for page in pages),
        *(output / alias.strip("/") / "index.html" for alias in aliases),
        *(release / name for name in ("sitemap.xml", "rss.xml", "atom.xml", "article-links.js", "data.js")),
        *column_feeds,
        release / "data" / "archive.js", release / "data" / "three-months.js", seo_index,
        *(release / "data" / "issues" / f"{issue['date']}.js" for issue in issues),
    ]
    # Draft previews can precede translation. Production must only serve paired releases.
    if os.environ.get("GITHUB_REPOSITORY") == "montaneh/montaneh.github.io":
        from translate_reading import collect, verify
        verify(collect(release), release / 'data/en')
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
