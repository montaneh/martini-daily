#!/usr/bin/env python3
"""Validate the generated Martini DAILY site before shipping it."""

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from hashlib import sha1
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from public_seo import (
    ATOM_NS, BASE, HOME_DESCRIPTION, HOME_OG_DESCRIPTION, HOME_OG_TITLE, HOME_TITLE,
    ORIGIN, SITE_URL, SITEMAP_NS, canonical,
)


SOURCE = Path(__file__).resolve().parents[1]
SHARED_PREFIX = "/martini-daily/"
ABOUT_PATH = BASE + "about/"
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())


@dataclass
class Element:
    name: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)

    def find(self, name=None, *, css=None, visible_only=False):
        for child in self.children:
            if isinstance(child, Element):
                if visible_only and (child.name in ("script", "style", "template") or "hidden" in child.attrs):
                    continue
                classes = child.attrs.get("class", "").split()
                if (name is None or child.name == name) and (css is None or css in classes):
                    yield child
                yield from child.find(name, css=css, visible_only=visible_only)

    def text(self):
        if self.name in ("script", "style", "template") or "hidden" in self.attrs:
            return ""
        return " ".join(
            child.text() if isinstance(child, Element) else child
            for child in self.children
        ).strip()


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.root = Element("document")
        self.stack = [self.root]
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        element = Element(tag, {name: value or "" for name, value in attrs})
        self.stack[-1].children.append(element)
        if tag not in VOID:
            self.stack.append(element)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in reversed(range(1, len(self.stack))):
            if self.stack[index].name == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exactly_one(elements, message):
    values = list(elements)
    require(len(values) == 1, message)
    return values[0]


def page_type(path):
    if path == BASE:
        return "home"
    if path == ABOUT_PATH:
        return "about"
    if path == BASE + "archive/":
        return "archive"
    if re.fullmatch(r"/daily/issues/\d{4}-\d{2}-\d{2}/", path):
        return "issue"
    if path.startswith(BASE + "articles/") and path.count("/") == 4:
        return "article"
    if re.fullmatch(r"/daily/[a-z0-9][a-z0-9_-]*/", path) and path.split("/")[2] not in {"all", "articles", "categories", "data", "issues"}:
        return "category"
    raise ValueError(f"Unsupported canonical path: {path}")


def article_type(doc, path):
    research = list(doc.find("article", css="public-research"))
    detail = list(doc.find("article", css="public-reader-detail"))
    require(len(research) + len(detail) == 1, f"{path}: expected a single article detail layout")
    if research:
        return "research"
    return "editorial" if "public-detail-editorial" in detail[0].attrs.get("class", "").split() else "detail"


def parse_timestamp(value):
    require(bool(value), "Missing date")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    require("T" in value, f"Expected an ISO 8601 date or timestamp: {value}")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(stamp.tzinfo is not None, f"A timestamp needs a timezone: {value}")
    return stamp


def read_sitemap(output):
    root = ET.parse(output / "daily/sitemap.xml").getroot()
    require(root.tag == f"{{{SITEMAP_NS}}}urlset", "Expected a Sitemap 0.9 urlset")
    pages = {}
    for row in root:
        loc = row.findtext(f"{{{SITEMAP_NS}}}loc", default="")
        path = urlsplit(loc).path
        require(loc == canonical(path), f"Sitemap URL is not canonical: {loc}")
        require(path not in pages, f"Duplicate URL in sitemap: {loc}")
        updated = row.findtext(f"{{{SITEMAP_NS}}}lastmod")
        if updated is not None:
            parse_timestamp(updated)
        pages[path] = updated
    require({BASE, ABOUT_PATH, BASE + "archive/"}.issubset(pages), "Missing home, About or archive URL")
    require(any(page_type(path) == "issue" for path in pages), "Missing published issues")
    return pages


def read_documents(output, sitemap, manifest):
    docs = {}
    types = {}
    aliases = {}
    for path in sitemap:
        if page_type(path) != "category":
            continue
        relative = f'daily/categories/{path.removeprefix(BASE)}index.html'
        body = (output / relative).read_bytes()
        require(body == (output / path.lstrip("/") / "index.html").read_bytes(),
                f"{relative}: legacy route differs from {path}")
        blob = b"blob " + str(len(body)).encode("ascii") + b"\0" + body
        require(manifest.get(relative) == sha1(blob).hexdigest(), f"{relative}: missing or stale release manifest entry")
        aliases[relative] = path
    for file in sorted((output / BASE.strip("/")).rglob("index.html")):
        if file.relative_to(output).as_posix() in aliases:
            continue
        path = "/" + file.parent.relative_to(output).as_posix() + "/"
        doc = Document(file.read_text(encoding="utf-8")).root
        kind = page_type(path)
        if kind == "article":
            kind = article_type(doc, path)
        docs[path] = doc
        types[path] = kind
    expected = {path for path, kind in types.items() if kind != "detail"}
    require(expected == sitemap.keys(), f"Sitemap and indexable page inventory differ: {sorted(expected ^ sitemap.keys())}")
    return docs, types, aliases


def verify_head(doc, path, *, indexable):
    title = exactly_one(doc.find("title"), f"{path}: expected a single document title").text()
    require(bool(title), f"{path}: empty document title")
    values = {}
    for meta in doc.find("meta"):
        key = meta.attrs.get("name") or meta.attrs.get("property")
        if not key:
            continue
        key = key.lower()
        require(key not in values, f"{path}: duplicate metadata for {key}")
        values[key] = meta.attrs.get("content", "")
    require("width=device-width" in values.get("viewport", ""), f"{path}: missing mobile viewport")
    robots, googlebot = (set(re.split(r"[,\s]+", values.get(key, "").lower()))
                         for key in ("robots", "googlebot"))
    blocked = robots | googlebot
    require(not blocked.intersection({"nofollow", "none"}), f"{path}: robots blocks following links")
    if indexable:
        require("noindex" not in blocked, f"{path}: robots blocks this page")
    else:
        require({"noindex", "follow"}.issubset(robots) and "index" not in blocked,
                f"{path}: repeated detail summaries must use noindex,follow")
    links = list(doc.find("link"))
    target = exactly_one(
        (element for element in links if "canonical" in element.attrs.get("rel", "").split()),
        f"{path}: expected a single canonical link",
    )
    require(target.attrs.get("href") == canonical(path), f"{path}: HTML canonical differs from sitemap")
    for suffix, mime in (("rss", "application/rss+xml"), ("atom", "application/atom+xml")):
        require(any(
            "alternate" in item.attrs.get("rel", "").split()
            and item.attrs.get("href") == SITE_URL + suffix + ".xml"
            and item.attrs.get("type") == mime
            for item in links
        ), f"{path}: missing {suffix} discovery link")
    keys = (
        "description", "og:type", "og:site_name", "og:title", "og:url",
        "og:description", "og:image", "twitter:card", "twitter:title",
        "twitter:description", "twitter:image",
    )
    require(all(values.get(key) for key in keys), f"{path}: incomplete SEO or social metadata")
    require(values["og:url"] == canonical(path), f"{path}: Open Graph URL is not canonical")
    page_copy = (title, values["description"])
    if path == BASE:
        require(page_copy == (HOME_TITLE, HOME_DESCRIPTION), f"{path}: incorrect home search metadata")
    if path == ABOUT_PATH:
        require(values["og:type"] == "website", f"{path}: About must use website metadata")
    open_graph_copy = (HOME_OG_TITLE, HOME_OG_DESCRIPTION) if path == BASE else page_copy
    require(
        (values["og:title"], values["og:description"]) == open_graph_copy,
        f"{path}: incorrect Open Graph text",
    )
    require((values["twitter:title"], values["twitter:description"]) == page_copy,
            f"{path}: Twitter and document text disagree")
    return title, values["description"]


def verify_schema(doc, path, kind, lastmod, visible_dates):
    script = exactly_one(
        (element for element in doc.find("script") if element.attrs.get("type") == "application/ld+json"),
        f"{path}: expected one JSON-LD graph",
    )
    graph = json.loads("".join(script.children))
    require(graph.get("@context") == "https://schema.org", f"{path}: invalid Schema.org context")
    nodes = graph.get("@graph", [])
    types = {entry.get("@type"): entry for entry in nodes}
    primary = {"home": "WebSite", "about": "AboutPage", "issue": "Article", "archive": "CollectionPage",
               "category": "CollectionPage", "research": "Article", "detail": "Article", "editorial": "Article"}[kind]
    needed = {primary, "Person"} | ({"BreadcrumbList"} if kind != "home" else set())
    require(needed.issubset(types), f"{path}: missing Schema.org nodes {needed - types.keys()}")
    require(types["Person"].get("name") == "Montane", f"{path}: incorrect Schema.org author")
    data = types[primary]
    require(data.get("url") == canonical(path), f"{path}: structured data URL differs from sitemap")
    if kind == "about":
        require(bool(data.get("name")) and bool(data.get("description")), f"{path}: incomplete AboutPage")

    if primary == "Article":
        require(data.get("author", {}).get("name") == "Montane", f"{path}: missing Article author")
        require(data.get("mainEntityOfPage") == canonical(path), f"{path}: wrong Article mainEntityOfPage")
        published = data.get("datePublished")
        parse_timestamp(published)
        require(published in visible_dates, f"{path}: Article date not present in visible HTML")
        if kind == "issue":
            require(published == path.strip("/").split("/")[-1], f"{path}: Article date differs from issue date")
            heading = exactly_one((h for h in doc.find("h1") if h.attrs.get("id") == "issue-title"),
                                  f"{path}: missing issue heading")
            heading_date = exactly_one(heading.find("time"), f"{path}: missing issue date in heading")
            require(heading_date.attrs.get("datetime") == published, f"{path}: heading date differs from issue date")
            require(not list(doc.find(css="public-edition-note")), f"{path}: repeated issue introduction")
        require(bool(data.get("headline")) and bool(data.get("description")), f"{path}: incomplete Article")
        require(bool(data.get("citation")) and bool(data.get("isBasedOn")), f"{path}: missing Article source links")
        require(bool(data.get("about")), f"{path}: missing Article topics")
    if data.get("dateModified"):
        parse_timestamp(data["dateModified"])
        if kind != "detail":
            require(data["dateModified"] == lastmod, f"{path}: sitemap and structured modification date differ")
    if kind != "home":
        crumbs = types["BreadcrumbList"].get("itemListElement", [])
        require(len(crumbs) >= 2, f"{path}: incomplete BreadcrumbList")
        require(crumbs[0].get("item") == SITE_URL, f"{path}: BreadcrumbList does not begin at home")
        require(crumbs[-1].get("item") == canonical(path), f"{path}: BreadcrumbList ends elsewhere")
        require(
            [item.get("position") for item in crumbs] == list(range(1, len(crumbs) + 1)),
            f"{path}: breadcrumbs not ordered",
        )
    return data


def original_source(element, path):
    anchor = exactly_one(
        (link for link in element.find("a", css="original-link") if link.text() == "阅读原文"),
        f"{path}: missing original source link",
    )
    href = anchor.attrs.get("href", "")
    url = urlsplit(href)
    require(url.scheme in ("https", "http") and bool(url.netloc), f"{path}: invalid original source URL")
    return href


def verify_readable(doc, path, kind):
    h1 = exactly_one(doc.find("h1", visible_only=True), f"{path}: expected a single visible primary heading")
    require(bool(h1.text()), f"{path}: empty primary heading")
    main = exactly_one(doc.find("main"), f"{path}: expected a single main element")
    require("Montane" in main.text(), f"{path}: missing visible Montane byline or attribution")
    if kind == "about":
        require(h1.text() == "关于马天尼DAILY", f"{path}: incorrect About heading")
        about = exactly_one(main.find(css="public-about", visible_only=True), f"{path}: missing About content")
        sections = list(about.find("section", visible_only=True))
        require([section.attrs.get("lang") for section in sections] == ["zh-CN", "en"],
                f"{path}: About must have visible Chinese and English sections")
        chinese, english = sections
        zh_paragraphs = tuple(p.text() for p in chinese.find("p", visible_only=True))
        require(zh_paragraphs == (
            "马天尼DAILY（马天尼日报，亦称马天尼日刊）是一份关注人类潜能增强（Human Enhancement）的独立研究与科技日刊。",
            "我们每日追踪全球新兴科技、脑认知科学、音乐科技与乐器、时尚艺术及瑜伽科学领域的研究、"
            "创新产品和思想，探索技术如何拓展人的认知、创造力与身体感知。",
        ), f"{path}: incorrect Chinese brand introduction")
        en_heading = exactly_one(english.find("h2", visible_only=True), f"{path}: missing English About heading")
        require(en_heading.text() == "About MontaneDAILY", f"{path}: incorrect English heading")
        en_paragraphs = tuple(p.text() for p in english.find("p", visible_only=True))
        require(len(en_paragraphs) == 2 and all(en_paragraphs), f"{path}: missing English introduction")
        slogan = exactly_one(about.find("p", css="public-about-slogan", visible_only=True),
                             f"{path}: missing About slogan")
        require(slogan.attrs.get("lang") == "en" and slogan.text() == "Expand Our Possibilities.",
                f"{path}: incorrect About slogan")
        return zh_paragraphs + en_paragraphs
    if kind == "archive":
        links = [link for link in main.find("a") if link.attrs.get("href", "").startswith(BASE + "issues/")]
        require(bool(links), f"{path}: no archive entries available without JavaScript")
        return None
    if kind in ("home", "issue", "category"):
        footer = exactly_one(main.find("footer", css="site-footer", visible_only=True), f"{path}: missing site footer")
        about_link = exactly_one(footer.find("a", css="footer-about", visible_only=True),
                                 f"{path}: missing footer About link")
        require(about_link.attrs.get("href") == ABOUT_PATH and any(about_link.find("img", visible_only=True)),
                f"{path}: footer About link must contain the brand logo and point to About")
        about_label = exactly_one(about_link.find("span", css="footer-about-label", visible_only=True),
                                  f"{path}: missing visible footer About label")
        require(about_label.text() == "About", f"{path}: incorrect footer About label")
        cards = list(main.find("article", css="article-card"))
        require(bool(cards), f"{path}: no stories available without JavaScript")
        summaries = []
        for card in cards:
            heading = exactly_one(card.find("h3"), f"{path}: missing story heading")
            article_id = card.attrs.get("data-article-id")
            title_link = exactly_one(heading.find("a", visible_only=True), f"{path}: heading cannot open its detail")
            require(article_id and title_link.text() and title_link.attrs.get("href") == f"{BASE}articles/{article_id}/",
                    f"{path}: story title links to the wrong detail")
            summary = exactly_one(card.find("p", css="card-summary"), f"{path}: missing story summary")
            require(bool(summary.text()), f"{path}: empty story summary")
            summaries.append(summary.text())
            require(any(element.attrs.get("datetime") for element in card.find("time")), f"{path}: missing story date")
            original = original_source(card, path)
            require(
                any(link.attrs.get("href") == original and link.text() for link in card.find("a", css="source-name")),
                f"{path}: original source and publisher link disagree",
            )
        return tuple(summaries) if kind == "category" else None
    if kind in ("detail", "editorial"):
        return verify_detail(main, path, kind)
    research = exactly_one(main.find("article", css="public-research"), f"{path}: missing readable research article")
    summary = exactly_one(research.find("p", css="public-research-summary"), f"{path}: missing research summary")
    require(bool(summary.text()), f"{path}: empty research summary")
    original_source(research, path)
    require("原始发布日期" in research.text(), f"{path}: missing visible original publication date")
    disclosure = exactly_one(research.find("details", css="public-research-notes", visible_only=True),
                             f"{path}: missing research notes disclosure")
    label = exactly_one(disclosure.find("summary"), f"{path}: missing research notes label")
    require("open" not in disclosure.attrs and label.text() == "研究笔记",
            f"{path}: research notes must start collapsed")
    headings = set()
    notes = []
    for section in disclosure.find("section", css="public-research-field", visible_only=True):
        name = exactly_one(section.find("h2"), f"{path}: missing research section heading").text()
        paragraphs = " ".join(element.text() for element in section.find("p")).strip()
        require(bool(paragraphs), f"{path}: empty research section {name}")
        headings.add(name)
        notes.append(paragraphs)
    required_headings = {"核心研究问题", "证据局限", "编辑启发"}
    require(
        required_headings.issubset(headings) and bool(headings.intersection({"主要发现", "论文主要主张"})),
        f"{path}: research sections are incomplete",
    )
    return tuple(notes) + verify_editorial(research, path)


def verify_editorial(article, path, *, required=False):
    blocks = list(article.find("section", css="public-editorial", visible_only=True))
    if not blocks and not required:
        return ()
    editorial = exactly_one(blocks, f"{path}: missing readable editorial")
    heading = exactly_one(editorial.find("h2", visible_only=True), f"{path}: missing editorial heading")
    sections = list(editorial.find("section", css="public-editorial-section", visible_only=True))
    expected_heading = "马天尼解读" if sections else "马天尼速读"
    require(heading.text() == expected_heading and editorial.attrs.get("aria-labelledby") == heading.attrs.get("id"),
            f"{path}: editorial label doesn't identify its section")
    lead = exactly_one(editorial.find("p", css="public-editorial-lead", visible_only=True),
                       f"{path}: missing editorial lead")
    require(bool(lead.text()), f"{path}: editorial lead is empty")
    citations = list(editorial.find("p", css="public-editorial-source", visible_only=True))
    require(len(citations) == len(sections) + 1, f"{path}: missing or unmatched editorial citations")
    for citation in citations:
        links = list(citation.find("a", visible_only=True))
        require(bool(links), f"{path}: missing editorial source links")
        for reference in links:
            url = urlsplit(reference.attrs.get("href", ""))
            require(bool(reference.text()) and url.scheme in ("https", "http") and url.netloc,
                    f"{path}: invalid editorial source link")
    require(not sections or len(sections) >= 2, f"{path}: expanded editorial needs distinct sections")
    headings = set()
    notes = [lead.text()]
    for section in sections:
        title = exactly_one(section.find("h3", visible_only=True), f"{path}: editorial needs a section title").text()
        paragraph = exactly_one(section.find("p", css="public-editorial-text", visible_only=True),
                                f"{path}: missing editorial section text").text()
        exactly_one(section.find("p", css="public-editorial-source", visible_only=True),
                    f"{path}: the editorial section needs a source")
        require(title and title not in headings and paragraph and paragraph not in notes,
                f"{path}: empty or duplicate editorial section")
        headings.add(title)
        notes.append(paragraph)
    return tuple(notes)


def verify_detail(main, path, kind):
    article = exactly_one(main.find("article", css="public-reader-detail", visible_only=True),
                          f"{path}: missing readable article detail")
    require(article.attrs.get("data-article-id") == path.rstrip("/").split("/")[-1],
            f"{path}: detail content does not match its URL")
    summary = exactly_one(article.find("p", css="public-detail-summary", visible_only=True), f"{path}: missing detail summary")
    require(bool(summary.text()), f"{path}: empty detail summary")
    require("Montane" in article.text(), f"{path}: missing editorial byline")
    dates = [element.attrs.get("datetime") for element in article.find("time", visible_only=True) if element.text()]
    require(len(dates) >= 2, f"{path}: source and issue dates must both be readable")
    for value in dates:
        parse_timestamp(value)
    issue = re.compile(rf"{BASE}issues/(\d{{4}}-\d{{2}}-\d{{2}})/")
    require(any(
        match[1] in dates
        for link in article.find("a", visible_only=True)
        if (match := issue.fullmatch(urlsplit(link.attrs.get("href", "")).path))
    ), f"{path}: missing link to the story's edition")
    original_source(article, path)
    for player in article.find("iframe", visible_only=True):
        embed = urlsplit(player.attrs.get("src", ""))
        require(embed.scheme == "https" and bool(embed.hostname) and bool(player.attrs.get("title", "").strip()),
                f"{path}: detail player must have a secure source and an accessible title")
    if kind == "detail":
        require(not verify_editorial(article, path), f"{path}: curated detail has inconsistent indexability")
        return None
    notes = verify_editorial(article, path, required=True)
    require(summary.text() not in notes, f"{path}: editorial repeats the story summary")
    return notes


def verify_byline(doc, path, expected_intro):
    byline = exactly_one(doc.find("details", css="byline-disclosure"), f"{path}: missing footer disclosure")
    summary = next(iter(byline.find("summary")), None)
    require(summary is not None and "open" not in byline.attrs, f"{path}: footer disclosure must start closed")
    intros = list(byline.find("p", css="byline-intro"))
    if page_type(path) == "archive":
        require(summary.text() == "站点导航" and not intros, f"{path}: archive footer must remain navigation-only")
    else:
        require(summary.text() == "By Montane", f"{path}: missing By Montane entry")
        require([p.text() for p in intros] == [expected_intro], f"{path}: footer introduction differs from index.html")
        bubble = exactly_one(byline.find("div", css="byline-bubble"), f"{path}: missing byline bubble")
        require(not any(isinstance(child, Element) and child.name == "a" for child in bubble.children),
                f"{path}: unexpected call-to-action in the byline bubble")
        require(any(script.attrs.get("src") in ("./byline.js", SHARED_PREFIX + "byline.js") and "defer" in script.attrs
                    for script in doc.find("script")), f"{path}: missing click-away behavior")


def verify_issue_numbers(docs):
    dated = sorted((path, doc) for path, doc in docs.items() if page_type(path) == "issue")
    numbers = {}
    for number, (path, doc) in enumerate(dated, 1):
        day = path.strip("/").split("/")[-1]
        numbers[day] = f"{number:03d}"
        label = exactly_one((span for span in doc.find("span") if span.attrs.get("id") == "issue-index"),
                            f"{path}: missing issue number")
        require(label.text() == f"ISSUE {numbers[day]}", f"{path}: issue number must follow publication order")
    for path, doc in docs.items():
        for section in doc.find("section", css="issue-date-group"):
            day = section.attrs["data-issue-date"]
            label = next(section.find("span")).text()
            require(label == f"第 {numbers[day]} 期", f"{path}: wrong issue number for {day}")

    archive = exactly_one(docs[BASE + "archive/"].find("section", css="public-archive-list"),
                          "Missing issue list in archive")
    for row in archive.find("li"):
        day = exactly_one(row.find("time"), "Archive entry needs a date").attrs["datetime"]
        label = exactly_one(row.find("span"), f"Archive entry for {day} needs an issue number").text()
        require(label.startswith(f"第 {numbers[day]} 期 · "), f"Wrong archive issue number for {day}")


def verify_aggregates(docs):
    catalog = {}
    for path, doc in docs.items():
        if page_type(path) != "issue":
            continue
        day = path.strip("/").split("/")[-1]
        sections = doc.find("section", css="content-section")
        cards = {}
        for section in sections:
            category = section.attrs.get("aria-labelledby", "").removeprefix("section-")
            cards.update({card.attrs["id"]: BASE + category + "/" for card in section.find("article", css="article-card")})
        catalog[day] = cards

    category_counts = Counter(path.removeprefix(BASE).strip("/") for cards in catalog.values() for path in cards.values())
    category_counts["all"] = sum(category_counts.values())
    for path, doc in docs.items():
        kind = page_type(path)
        if kind in ("home", "category", "issue"):
            counts = {}
            for anchor in doc.find("a", css="filter-item"):
                spans = list(anchor.find("span"))
                category = anchor.attrs.get("data-category")
                require(len(spans) == 2 and category not in counts, f"{path}: malformed category count")
                counts[category] = spans[1].text()
            require(counts == {category: f"{count:02}" for category, count in category_counts.items()},
                    f"{path}: sidebar category counts differ from the full archive")
        if kind not in ("home", "category"):
            continue
        aggregate = list(doc.find("section", css="issue-date-group"))
        expected = {day: {key: category for key, category in cards.items() if kind == "home" or category == path}
                    for day, cards in catalog.items()}
        dates = [section.attrs.get("data-issue-date") for section in aggregate]
        require(dates == sorted((day for day in expected if expected[day]), reverse=True),
                f"{path}: missing or misordered issue groups")
        for section, day in zip(aggregate, dates):
            heading = exactly_one(section.find("h2"), f"{path}: {day} needs one issue heading")
            destination = BASE + "issues/" + day + "/"
            require(any(anchor.attrs.get("href") == destination for anchor in heading.find("a")),
                    f"{path}: missing dated permalink for {day}")
            actual = {}
            for card in section.find("article", css="article-card"):
                badge = exactly_one(card.find("a", css="card-category"), f"{path}: missing card category link")
                actual[card.attrs["id"]] = badge.attrs.get("href")
            require(actual == expected[day], f"{path}: issue group {day} differs from the issue's articles")

        date_control = exactly_one(
            (anchor for anchor in doc.find("a", css="archive-item") if anchor.attrs.get("id") == "archive-all-dates"),
            f"{path}: missing all-dates link",
        )
        expected_href = BASE + "?view=all" if kind == "home" else path
        require(date_control.attrs.get("href") == expected_href, f"{path}: wrong all-dates URL")


def public_path(path, output, source):
    if path.startswith(SHARED_PREFIX):
        root, relative = source, path.removeprefix(SHARED_PREFIX)
    else:
        root, relative = output, path.lstrip("/")
    location = (root / relative).resolve()
    require(location.is_relative_to(root.resolve()), f"Local URL leaves site root: {path}")
    return location / "index.html" if path.endswith("/") else location


def verify_links(doc, path, pages, ids, output, source, asset_cache):
    base_tags = list(doc.find("base"))
    require(len(base_tags) <= 1, f"{path}: multiple base URLs")
    base = urljoin(canonical(path), base_tags[0].attrs.get("href", "")) if base_tags else canonical(path)
    require(urlsplit(base).netloc == urlsplit(ORIGIN).netloc, f"{path}: unexpected external document base")
    neighbors = set()
    for target in ("a", "link", "img", "script", "iframe"):
        for link in doc.find(target):
            attr = "href" if target in ("a", "link") else "src"
            if attr not in link.attrs:
                continue
            href = link.attrs[attr]
            require(bool(href), f"{path}: empty {target} {attr}")
            parsed = urlsplit(urljoin(base, href))
            if parsed.scheme in ("mailto", "tel") and target == "a":
                continue
            require(parsed.scheme in ("http", "https"), f"{path}: unsupported link scheme in {href}")
            if parsed.netloc != urlsplit(ORIGIN).netloc:
                continue
            local = unquote(parsed.path)
            require(parsed.scheme == "https", f"{path}: insecure same-site URL {href}")
            if local in pages and target == "a":
                if parsed.query:
                    classes = set(link.attrs.get("class", "").split())
                    filtered_category = parsed.query.removeprefix("category=")
                    valid_filter = ((local == BASE and parsed.query == "view=all") or
                                    (page_type(local) == "issue" and parsed.query.startswith("category=")
                                     and BASE + filtered_category + "/" in pages
                                     and page_type(BASE + filtered_category + "/") == "category"))
                    require(classes.intersection({"archive-item", "filter-item"}) and valid_filter,
                            f"{path}: unsupported query state in navigation {href}")
                neighbors.add(local)
                if parsed.fragment:
                    require(unquote(parsed.fragment) in ids[local], f"{path}: missing anchor {href}")
            elif local not in asset_cache:
                if target == "a":
                    require(
                        local.removesuffix("index.html") not in pages and local + "/" not in pages
                        and not local.startswith(BASE + "categories/"),
                        f"{path}: indexed navigation uses a file or redirect alias {href}",
                    )
                require(public_path(local, output, source).is_file(), f"{path}: broken internal link {href}")
                asset_cache.add(local)
    return neighbors


def verify_feeds(output, pages):
    rss = ET.parse(output / "daily/rss.xml").getroot()
    require(rss.tag == "rss" and rss.get("version") == "2.0", "Unexpected RSS format")
    channel = rss.find("channel")
    require(channel is not None and channel.findtext("link") == SITE_URL, "Wrong RSS channel URL")
    rss_items = channel.findall("item")
    rss_urls = set()
    for item in rss_items:
        url = item.findtext("link")
        require(url and url == canonical(urlsplit(url).path), "Noncanonical link in RSS")
        require(item.findtext("guid") == url, f"RSS GUID differs from the URL: {url}")
        require(item.findtext("description") and item.findtext("title"), f"Incomplete RSS entry: {url}")
        require(parsedate_to_datetime(item.findtext("pubDate", "")) is not None, f"Invalid RSS date: {url}")
        rss_urls.add(url)

    atom = ET.parse(output / "daily/atom.xml").getroot()
    ns = {"a": ATOM_NS}
    require(atom.tag == f"{{{ATOM_NS}}}feed", "Unexpected Atom format")
    require(atom.findtext("a:id", namespaces=ns) == SITE_URL, "Wrong Atom feed ID")
    require(atom.findtext("a:author/a:name", namespaces=ns) == "Montane", "Wrong Atom author")
    require(isinstance(parse_timestamp(atom.findtext("a:updated", namespaces=ns)), datetime), "Wrong Atom feed update date")
    atom_items = atom.findall("a:entry", ns)
    atom_urls = set()
    for item in atom_items:
        url = item.findtext("a:id", namespaces=ns)
        link = item.find("a:link[@rel='alternate']", ns)
        require(url and link is not None and link.get("href") == url, "Atom entry has mismatched URL and ID")
        require(item.findtext("a:summary", namespaces=ns) and item.findtext("a:title", namespaces=ns),
                f"Incomplete Atom entry: {url}")
        published = parse_timestamp(item.findtext("a:published", namespaces=ns))
        updated = parse_timestamp(item.findtext("a:updated", namespaces=ns))
        require(isinstance(published, datetime) and isinstance(updated, datetime) and updated >= published,
                f"Invalid Atom dates: {url}")
        atom_urls.add(url)

    require(len(rss_items) == len(rss_urls) and len(atom_items) == len(atom_urls), "Duplicate entries in feeds")
    require(bool(rss_urls) and rss_urls == atom_urls, "RSS and Atom feed entries differ or are missing")
    require(canonical(ABOUT_PATH) not in rss_urls, "About must not appear in the issue feeds")
    require(rss_urls.issubset({canonical(path) for path in pages}), "A feed references a non-sitemap URL")
    return len(rss_urls)


def check(output, source):
    sitemap = read_sitemap(output)
    manifest = json.loads((output / BASE.strip("/") / "build-manifest.json").read_text(encoding="utf-8"))["files"]
    docs, types, aliases = read_documents(output, sitemap, manifest)
    expected_files = {path.lstrip("/") + "index.html" for path in docs} | aliases.keys()
    require(expected_files == {name for name in manifest if name.endswith("/index.html")},
            "Build manifest and generated HTML page inventory differ")
    template = Document((source / "index.html").read_text(encoding="utf-8")).root
    intro = exactly_one(template.find("p", css="byline-intro"), "Missing footer introduction in index.html").text()
    require(bool(intro), "Empty footer introduction in index.html")
    verify_byline(template, BASE, intro)
    verify_aggregates(docs)
    verify_issue_numbers(docs)
    ids = {}
    for path, doc in docs.items():
        all_ids = [element.attrs["id"] for element in doc.find() if "id" in element.attrs]
        ids[path] = set(all_ids)
        require(len(all_ids) == len(ids[path]), f"{path}: duplicate element identifiers")
    fingerprints = {}
    titles = set()
    descriptions = set()
    graph = {}
    assets = set()
    for path, doc in docs.items():
        kind = types[path]
        title, description = verify_head(doc, path, indexable=path in sitemap)
        require(title not in titles, f"{path}: duplicate page title")
        require(description not in descriptions, f"{path}: duplicate page description")
        titles.add(title)
        descriptions.add(description)
        verify_byline(doc, path, intro)
        fingerprint = verify_readable(doc, path, kind)
        if fingerprint is not None:
            require(fingerprint not in fingerprints, f"{path}: content duplicates {fingerprints.get(fingerprint)}")
            fingerprints[fingerprint] = path
        visible_dates = {
            element.attrs.get("datetime") for element in doc.find("time", visible_only=True) if element.text()
        }
        schema = verify_schema(doc, path, kind, sitemap.get(path), visible_dates)
        if kind in ("research", "detail", "editorial"):
            layout = "public-research" if kind == "research" else "public-reader-detail"
            article_element = exactly_one(doc.find("article", css=layout), f"{path}: missing article details")
            original = original_source(article_element, path)
            require(original in schema["citation"] and original in schema["isBasedOn"],
                    f"{path}: structured and visible source links disagree")
            for citations in article_element.find("p", css="public-editorial-source", visible_only=True):
                for reference in citations.find("a", visible_only=True):
                    require(reference.attrs["href"] in schema["citation"], f"{path}: missing editorial source in structured data")
        graph[path] = verify_links(doc, path, docs, ids, output, source, assets)

    reached = set()
    pending = [BASE]
    while pending:
        path = pending.pop()
        if path not in reached:
            reached.add(path)
            pending.extend(graph[path] - reached)
    require(reached == docs.keys(), f"Pages unreachable through static anchors: {sorted(docs.keys() - reached)}")
    count = verify_feeds(output, sitemap)
    groups = Counter(types.values())
    summary = ", ".join(f"{kind}={number}" for kind, number in sorted(groups.items()))
    print(f"Verified {len(docs)} canonical HTML pages ({len(sitemap)} in sitemap; {summary}), "
          f"{len(assets)} shared/local resources, and {count} feed entries.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Release root containing daily/")
    parser.add_argument("--source", type=Path, default=SOURCE, help="Source checkout for assets served by /martini-daily/")
    args = parser.parse_args()
    try:
        check(args.output, args.source)
    except (OSError, ValueError, KeyError, ET.ParseError) as error:
        parser.exit(1, f"Public site validation failed: {error}\n")


if __name__ == "__main__":
    main()
