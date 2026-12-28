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
from unicodedata import normalize
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from build_public_site import is_link_only_embed, supplemental_videos
from archive_store import connect, SOMAFLOW_FIRST_ISSUE, SOMAFLOW_TOPICS, YOGA_CATEGORY
from opportunities import COLUMN_ID, COLUMN_NAME, load_opportunities
from public_seo import (
    ATOM_NS, BASE, HOME_DESCRIPTION, HOME_OG_DESCRIPTION, HOME_OG_TITLE, HOME_TITLE,
    ORIGIN, SITE_URL, SITEMAP_NS, canonical,
)
from seo_topics import BOOKS_TOPIC


SOURCE = Path(__file__).resolve().parents[1]
SHARED_PREFIX = "/martini-daily/"
ABOUT_PATH = BASE + "about/"
EN_PATH = BASE + "en/"
ARTICLE_PATH = BASE + "articles/"
TOPIC_PATH = BASE + "topics/"
BOOKS_PATH = TOPIC_PATH + BOOKS_TOPIC + "/"
CHINESE_ARTICLES = {"research", "detail", "editorial"}
BRAND_SEARCH_NAMES = {"马天尼DAILY", "马天尼 DAILY", "MontaneDaily", "Montane Daily", "马天尼日报", "马天尼日刊"}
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
    if path == EN_PATH:
        return "en-about"
    if path == BASE + "archive/":
        return "archive"
    if re.fullmatch(r"/daily/issues/\d{4}-\d{2}-\d{2}/", path):
        return "issue"
    for prefix, kind in ((ARTICLE_PATH, "article"), (TOPIC_PATH, "topic"),
                         (EN_PATH + "articles/", "en-article"), (EN_PATH + "topics/", "en-topic")):
        if path.startswith(prefix) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*/", path.removeprefix(prefix)):
            return kind
    if path == BASE + COLUMN_ID + "/":
        return "opportunities"
    if re.fullmatch(rf"/daily/{COLUMN_ID}/\d{{4}}-\d{{2}}-\d{{2}}/", path):
        return "opportunity-issue"
    reserved = {"all", "articles", "categories", "data", "en", "issues", "topics", COLUMN_ID}
    if re.fullmatch(r"/daily/[a-z0-9][a-z0-9_-]*/", path) and path.split("/")[2] not in reserved:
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


def require_manifest_blob(manifest, relative, body):
    blob = b"blob " + str(len(body)).encode("ascii") + b"\0" + body
    require(manifest.get(relative) == sha1(blob).hexdigest(), f"{relative}: missing or stale release manifest entry")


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
        require_manifest_blob(manifest, relative, body)
        aliases[relative] = path
    for file in sorted((output / BASE.strip("/")).rglob("index.html")):
        relative = file.relative_to(output).as_posix()
        if relative in aliases:
            continue
        path = "/" + file.parent.relative_to(output).as_posix() + "/"
        body = file.read_bytes()
        if path == BASE:
            require(len(body) < 1_500_000, f"{path}: homepage HTML is too large ({len(body)} bytes)")
        require_manifest_blob(manifest, relative, body)
        doc = Document(body.decode("utf-8")).root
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
    require("keywords" not in values, f"{path}: unexpected meta keywords")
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
    kind = page_type(path)
    if kind in ("category", "opportunities", "opportunity-issue"):
        column = COLUMN_ID if kind != "category" else path.strip("/").split("/")[-1]
        for suffix, mime in (("rss", "application/rss+xml"), ("atom", "application/atom+xml")):
            href = f"{ORIGIN}{BASE}{column}/{suffix}.xml"
            require(any(
                "alternate" in item.attrs.get("rel", "").split()
                and item.attrs.get("href") == href
                and item.attrs.get("type") == mime
                for item in links
            ), f"{path}: missing column {suffix} discovery link")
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
        require(all(normalized_copy(name) in normalized_copy(page_copy[1]) for name in BRAND_SEARCH_NAMES),
                f"{path}: missing brand variants in search metadata")
    if path in (ABOUT_PATH, EN_PATH):
        require(values["og:type"] == "website", f"{path}: About must use website metadata")
    open_graph_copy = (HOME_OG_TITLE, HOME_OG_DESCRIPTION) if path == BASE else page_copy
    require(
        (values["og:title"], values["og:description"]) == open_graph_copy,
        f"{path}: incorrect Open Graph text",
    )
    require((values["twitter:title"], values["twitter:description"]) == page_copy,
            f"{path}: Twitter and document text disagree")
    return title, values["description"]


def verify_hreflang(docs, types, sitemap):
    for path, doc in docs.items():
        kind = types[path]
        language = "en" if kind.startswith("en-") else "zh-CN"
        html = exactly_one(doc.find("html"), f"{path}: missing HTML language declaration")
        require(html.attrs.get("lang") == language, f"{path}: HTML language should be {language}")
        head = exactly_one(html.find("head"), f"{path}: expected one document head")
        links = list(doc.find("link"))
        localized = [link for link in links if "hreflang" in link.attrs]
        require(all(link in head.children for link in localized), f"{path}: hreflang must appear in the head")
        actual = {}
        for link in localized:
            code = link.attrs["hreflang"]
            require("alternate" in link.attrs.get("rel", "").split() and code not in actual,
                    f"{path}: malformed or repeated hreflang {code}")
            actual[code] = link.attrs.get("href")

        if language == "en":
            chinese_path = ABOUT_PATH if path == EN_PATH else BASE + path.removeprefix(EN_PATH)
            expected_kind = {"en-about": "about", "en-topic": "topic", "en-article": "research"}[kind]
            require(chinese_path in sitemap and types.get(chinese_path) == expected_kind,
                    f"{path}: missing indexable Chinese equivalent")
            expected = {"en": canonical(path), "zh-CN": canonical(chinese_path)}
        elif kind in {"about", "topic", "research"}:
            english_path = EN_PATH if path == ABOUT_PATH else EN_PATH + path.removeprefix(BASE)
            expected = {"en": canonical(english_path), "zh-CN": canonical(path)} if english_path in sitemap else {}
        else:
            expected = {}
        require(actual == expected, f"{path}: hreflang links do not match the translated page pair")


def verify_schema(doc, path, kind, lastmod, visible_dates):
    script = exactly_one(
        (element for element in doc.find("script") if element.attrs.get("type") == "application/ld+json"),
        f"{path}: expected one JSON-LD graph",
    )
    graph = json.loads("".join(script.children))
    require(graph.get("@context") == "https://schema.org", f"{path}: invalid Schema.org context")
    nodes = graph.get("@graph", [])
    types = {entry.get("@type"): entry for entry in nodes}
    require(len(nodes) == len(types), f"{path}: repeated structured data types")
    primary = {
        "home": "WebSite", "about": "AboutPage", "en-about": "AboutPage", "issue": "Article",
        "archive": "CollectionPage", "category": "CollectionPage", "topic": "CollectionPage",
        "opportunities": "CollectionPage", "opportunity-issue": "CollectionPage",
        "en-topic": "CollectionPage", "research": "Article", "detail": "Article", "editorial": "Article",
        "en-article": "Article",
    }[kind]
    needed = {primary, "Person"} | ({"BreadcrumbList"} if kind != "home" else set())
    require(needed.issubset(types), f"{path}: missing Schema.org nodes {needed - types.keys()}")
    require(types["Person"].get("name") == "Montane", f"{path}: incorrect Schema.org author")
    identity = types["Person"]
    require(identity.get("@id") == SITE_URL + "#montane"
            and identity.get("url") == canonical(ABOUT_PATH) + "#curator"
            and {"https://github.com/montaneh", "https://www.linkedin.com/in/montane-m-huang-725163130/"}
            == set(identity.get("sameAs", [])) and not identity.get("alternateName"), f"{path}: inconsistent curator identity")
    data = types[primary]
    require(data.get("url") == canonical(path), f"{path}: structured data URL differs from sitemap")
    if kind == "home":
        names = data.get("alternateName", [])
        require(data.get("name") == "马天尼DAILY" and isinstance(names, list)
                and {normalized_copy(name) for name in BRAND_SEARCH_NAMES}.issubset(
                    normalized_copy(name) for name in [data["name"], *names]
                ),
                f"{path}: missing official brand and aliases in WebSite data")
    if kind in ("about", "en-about"):
        require(bool(data.get("name")) and bool(data.get("description")), f"{path}: incomplete AboutPage")
    if kind.startswith("en-") or kind == "topic":
        expected_language = "en" if kind.startswith("en-") else "zh-CN"
        require(data.get("inLanguage") == expected_language, f"{path}: wrong structured data language")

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
        allowed_roots = {SITE_URL, canonical(EN_PATH)} if kind in ("en-topic", "en-article") else {SITE_URL}
        require(crumbs[0].get("item") in allowed_roots, f"{path}: BreadcrumbList does not begin at home")
        require(crumbs[-1].get("item") == canonical(path), f"{path}: BreadcrumbList ends elsewhere")
        require(
            [item.get("position") for item in crumbs] == list(range(1, len(crumbs) + 1)),
            f"{path}: breadcrumbs not ordered",
        )
    return data


def verify_topic_schema(doc, path, schema, docs, *, english):
    section = exactly_one(doc.find(css="topic-featured", visible_only=True), f"{path}: missing featured reading")
    prefix = EN_PATH + "articles/" if english else ARTICLE_PATH
    featured = {
        canonical(href) for link in section.find("a", visible_only=True)
        if (href := link.attrs.get("href", "")).startswith(prefix) and href in docs
    }
    listing = schema.get("mainEntity", {})
    items = listing.get("itemListElement", [])
    urls = {item.get("url") for item in items}
    require(listing.get("@type") == "ItemList" and bool(featured) and urls == featured and len(urls) == len(items),
            f"{path}: structured topic items must match unique featured canonical article URLs")
    require([item.get("position") for item in items] == list(range(1, len(items) + 1)),
            f"{path}: structured topic items must have ordered positions")


def original_source(element, path, *, english=False):
    label = "查看书籍" if list(element.find("dl", css="book-reading-guide")) else "阅读原文"
    if element.attrs.get("data-somaflow") == "practice":
        label = "查看练习依据"
    anchor = exactly_one(
        (link for link in element.find("a", css="original-link", visible_only=True)
         if (bool(link.text()) if english else link.text() == label)),
        f"{path}: missing original source link",
    )
    href = anchor.attrs.get("href", "")
    url = urlsplit(href)
    require(url.scheme in ("https", "http") and bool(url.netloc), f"{path}: invalid original source URL")
    return href


def english_words(value):
    return len(re.findall(r"\b[A-Za-z][A-Za-z'-]*\b", value))


def readable_paragraphs(element):
    return tuple(paragraph.text() for paragraph in element.find("p", visible_only=True) if paragraph.text())


def normalized_copy(text):
    return " ".join(normalize("NFKC", text).casefold().split())


def verify_topic(main, path, kind):
    intro = exactly_one(main.find(css="topic-intro", visible_only=True), f"{path}: missing topic introduction")
    paragraphs = readable_paragraphs(intro)
    introduction = " ".join(paragraphs)
    native_length = english_words(introduction) if kind == "en-topic" else len(re.findall(r"[\u3400-\u9fff]", introduction))
    require(native_length >= 20, f"{path}: missing substantial topic introduction")
    sections = (
        ("topic-featured", True, (ARTICLE_PATH, EN_PATH + "articles/")),
        ("topic-research", False, (ARTICLE_PATH, EN_PATH + "articles/")),
        ("topic-history", path != BOOKS_PATH, (ARTICLE_PATH, EN_PATH + "articles/", BASE + "issues/")),
        ("topic-related", False, (TOPIC_PATH, EN_PATH + "topics/")),
    )
    if path in {TOPIC_PATH + slug + "/" for slug in ("ai-instruments", "ai-hardware", "body-awareness")}:
        note = exactly_one(main.find("section", css="curator-note", visible_only=True), f"{path}: curator note missing")
        require(len(readable_paragraphs(note)) >= 3 and len(list(note.find("time"))) == 1
                and any(a.attrs.get("href", "").startswith("https://") for a in note.find("a"))
                and any(a.attrs.get("href") == ABOUT_PATH + "#consulting" for a in main.find("a")),
                f"{path}: missing curator evidence, date or consulting link")
    for class_name, required, prefixes in sections:
        blocks = list(main.find(css=class_name, visible_only=True))
        if not blocks and not required:
            continue
        block = exactly_one(blocks, f"{path}: expected one visible {class_name} section")
        links = [link.attrs.get("href", "") for link in block.find("a", visible_only=True) if link.text()]
        if class_name == "topic-research":
            links = [href for href in links if href.startswith(prefixes) or
                     (urlsplit(href).scheme in ("https", "http") and urlsplit(href).hostname)]
        else:
            links = [href for href in links if href.startswith(prefixes)]
        require(bool(links), f"{path}: {class_name} section needs published content links")
    return paragraphs


def verify_books_topic(docs):
    books = {}
    for path, doc in docs.items():
        if page_type(path) == "issue":
            day = path.rstrip("/").split("/")[-1]
            for card in doc.find("article", css="is-book", visible_only=True):
                books[ARTICLE_PATH + card.attrs["data-article-id"] + "/"] = day
    if not books:
        require(BOOKS_PATH not in docs, "The book topic needs at least one published book")
        return
    require(BOOKS_PATH in docs, "Missing public book topic")
    topic = exactly_one(docs[BOOKS_PATH].find("section", css="topic-featured", visible_only=True),
                        "The book topic needs a visible list of books")
    links = [anchor.attrs["href"] for anchor in topic.find("a", visible_only=True)
             if anchor.attrs.get("href", "").startswith(ARTICLE_PATH)]
    require(len(links) == len(books) and set(links) == books.keys(),
            "The book topic must link to every archived book once")
    dates = [books[link] for link in links]
    require(dates == sorted(dates, reverse=True), "The book topic must list newest editions first")
    for path in books:
        backlinks = [anchor for nav in docs[path].find("nav", css="public-topic-links", visible_only=True)
                     for anchor in nav.find("a", visible_only=True) if anchor.attrs.get("href") == BOOKS_PATH]
        exactly_one(backlinks, f"{path}: missing or repeated related book topic")
    daily = docs.get(BASE + "daily-books/")
    if daily:
        exactly_one((anchor for nav in daily.find("nav", css="topic-filter", visible_only=True)
                     for anchor in nav.find("a", visible_only=True) if anchor.attrs.get("href") == BOOKS_PATH),
                    "Missing visible book topic entry from daily book recommendations")


def verify_english_article(main, path):
    article = exactly_one(main.find("article", css="public-research", visible_only=True),
                          f"{path}: missing readable English research article")
    original_source(article, path, english=True)
    dates = [element.attrs.get("datetime") for element in main.find("time", visible_only=True) if element.text()]
    require(dates, f"{path}: missing visible publication date")
    for value in dates:
        parse_timestamp(value)
    body = exactly_one(article.find("section", css="public-research-notes", visible_only=True),
                       f"{path}: missing expanded English research notes")
    fields = list(body.find("section", css="public-research-field", visible_only=True))
    require(len(fields) >= 4, f"{path}: missing English research question, findings, limits or interpretation")
    headings = set()
    notes = []
    for field_block in fields:
        heading = exactly_one(field_block.find("h3", visible_only=True), f"{path}: missing research section heading").text()
        text = " ".join(readable_paragraphs(field_block))
        require(english_words(heading) and heading not in headings and english_words(text) >= 12 and text not in notes,
                f"{path}: empty or duplicate English research section {heading}")
        headings.add(heading)
        notes.append(text)
    return tuple(notes) + verify_editorial(article, path, english=True)


def verify_wordmarks(doc, path, kind):
    for tag in ("html", "body", "main"):
        for element in doc.find(tag):
            require(element.attrs.get("translate") != "no"
                    and "notranslate" not in element.attrs.get("class", "").split(),
                    f"{path}: {tag} blocks page translation")
    require(not any(meta.attrs.get("name") == "google" and meta.attrs.get("content") == "notranslate"
                    for meta in doc.find("meta")), f"{path}: translation-disabled meta tag")
    marks = list(doc.find(css="brand-wordmark"))
    require(marks, f"{path}: missing brand wordmark")
    for mark in marks:
        require(mark.attrs.get("translate") == "no", f"{path}: brand spelling can be changed by translation")
        english = exactly_one(mark.find(css="brand-wordmark-en"), f"{path}: missing English wordmark")
        require("".join(english.text().split()) == "MontaneDAILY" and english.attrs.get("lang") == "en",
                f"{path}: incorrect English wordmark")
        chinese = list(mark.find(css="brand-wordmark-cn"))
        expected_chinese = [] if kind.startswith("en-") else ["马天尼DAILY"]
        require(["".join(wordmark.text().split()) for wordmark in chinese] == expected_chinese,
                f"{path}: incorrect Chinese wordmark")


def verify_readable(doc, path, kind):
    h1 = exactly_one(doc.find("h1", visible_only=True), f"{path}: expected a single visible primary heading")
    require(bool(h1.text()), f"{path}: empty primary heading")
    main = exactly_one(doc.find("main"), f"{path}: expected a single main element")
    readable_copy = main.text()
    require("Montane" in readable_copy, f"{path}: missing visible Montane byline or attribution")
    if kind in ("about", "en-about"):
        for target in ("curator", "consulting"):
            exactly_one((node for node in main.find(visible_only=True) if node.attrs.get("id") == target),
                        f"{path}: missing or repeated {target} target")
        destinations = {a.attrs.get("href", "") for a in main.find("a", visible_only=True)}
        require({BASE, "#consulting", ARTICLE_PATH + "calculator/", TOPIC_PATH + "body-awareness/"} <= destinations
                and any(href.startswith("mailto:") and len(href) > 7 for href in destinations),
                f"{path}: missing reading example, homepage or contact")
    if kind == "about":
        require(h1.text() == "关于马天尼DAILY", f"{path}: incorrect About heading")
        about = exactly_one(main.find(css="public-about", visible_only=True), f"{path}: missing About content")
        sections = list(about.find("section", visible_only=True))
        require([section.attrs.get("lang") for section in sections] == ["zh-CN", "en"],
                f"{path}: About must have visible Chinese and English sections")
        chinese, english = sections
        zh_paragraphs = tuple(p.text() for p in chinese.find("p", visible_only=True))
        require(zh_paragraphs[0] ==
                "马天尼DAILY（马天尼日报，亦称马天尼日刊）是一份关注人类潜能增强（Human Enhancement）的独立研究与科技日刊。",
                f"{path}: incorrect Chinese brand introduction")
        require(len(zh_paragraphs) >= 3 and "我是 Montane" in zh_paragraphs[1] and all(
            term in chinese.text() for term in ("策展人", "人类潜能增强", "人类能力增强", "Human Enhancement",
                                               "Human Augmentation", "AI Thinker Watch", "原文", "证据")
        ), f"{path}: missing editorial mission or curator")
        en_heading = exactly_one(english.find("h2", visible_only=True), f"{path}: missing English About heading")
        require(en_heading.text() == "About MontaneDAILY", f"{path}: incorrect English heading")
        en_paragraphs = tuple(p.text() for p in english.find("p", visible_only=True))
        require(len(en_paragraphs) >= 3 and all(en_paragraphs), f"{path}: missing English introduction")
        slogan = exactly_one(about.find("p", css="public-about-slogan", visible_only=True),
                             f"{path}: missing About slogan")
        require(slogan.attrs.get("lang") == "en" and slogan.text() == "Expand Our Possibilities.",
                f"{path}: incorrect About slogan")
        return zh_paragraphs + en_paragraphs
    if kind == "en-about":
        about = exactly_one(main.find(css="public-about", visible_only=True), f"{path}: missing English About content")
        paragraphs = readable_paragraphs(about)
        require(len(paragraphs) >= 2 and sum(english_words(copy) >= 15 for copy in paragraphs) >= 2,
                f"{path}: English About needs a substantive visible introduction")
        return paragraphs
    if kind in ("topic", "en-topic"):
        return verify_topic(main, path, kind)
    if kind == "en-article":
        return verify_english_article(main, path)
    if kind == "archive":
        links = [link for link in main.find("a") if link.attrs.get("href", "").startswith(BASE + "issues/")]
        require(bool(links), f"{path}: no archive entries available without JavaScript")
        return None
    if kind in ("opportunities", "opportunity-issue"):
        footer = exactly_one(main.find("footer", css="site-footer", visible_only=True), f"{path}: missing site footer")
        about_link = exactly_one(footer.find("a", css="footer-about", visible_only=True),
                                 f"{path}: missing footer About link")
        require(about_link.attrs.get("href") == ABOUT_PATH and any(about_link.find("img", visible_only=True)),
                f"{path}: footer About link must contain the brand logo and point to About")
        cards = list(main.find("article", css="article-card"))
        require(bool(cards), f"{path}: no opportunities available without JavaScript")
        subscribe = exactly_one(doc.find(css="column-subscribe", visible_only=True),
                                f"{path}: missing column subscribe button")
        button = exactly_one(subscribe.find("a", visible_only=True), f"{path}: subscribe control must be a link")
        require(button.attrs.get("href") == BASE + COLUMN_ID + "/rss.xml",
                f"{path}: subscribe button must open the column RSS feed")
        require(button.text() == f"订阅 马天尼DAILY · {COLUMN_NAME}", f"{path}: wrong subscribe label")
        require(h1.text() == COLUMN_NAME or kind == "opportunity-issue", f"{path}: wrong opportunities heading")
        summaries = []
        for card in cards:
            heading = exactly_one(card.find("h3"), f"{path}: missing opportunity heading")
            require(bool(heading.text()), f"{path}: empty opportunity title")
            summary = exactly_one(card.find("p", css="card-summary"), f"{path}: missing opportunity summary")
            require(bool(summary.text()), f"{path}: empty opportunity summary")
            summaries.append(summary.text())
            require(any(element.attrs.get("datetime") for element in card.find("time")),
                    f"{path}: missing opportunity date")
            badge = exactly_one(card.find("a", css="card-category"), f"{path}: missing opportunities badge")
            require(badge.attrs.get("href") == BASE + COLUMN_ID + "/", f"{path}: opportunity badge points elsewhere")
        return tuple(summaries)
    if kind == "category":
        subscribe = exactly_one(doc.find(css="column-subscribe", visible_only=True),
                                f"{path}: missing column subscribe button")
        button = exactly_one(subscribe.find("a", visible_only=True), f"{path}: subscribe control must be a link")
        column = path.strip("/").split("/")[-1]
        require(button.attrs.get("href") == BASE + column + "/rss.xml",
                f"{path}: subscribe button must open the column RSS feed")
        require(button.text().startswith("订阅 马天尼DAILY · "), f"{path}: wrong subscribe label")
    if kind in ("home", "issue", "category"):
        footer = exactly_one(main.find("footer", css="site-footer", visible_only=True), f"{path}: missing site footer")
        if kind == "home":
            names = exactly_one(footer.find("p", css="byline-brand-names", visible_only=True),
                                f"{path}: missing readable brand introduction")
            require(all(normalized_copy(name) in normalized_copy(names.text()) for name in BRAND_SEARCH_NAMES),
                    f"{path}: missing brand names in user-readable HTML")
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
            require(not list(card.find(css="image-credit")), f"{path}: image credit belongs in the story detail")
            actions = exactly_one(card.find("div", css="card-links"), f"{path}: missing card actions")
            require(all("original-link" in link.attrs.get("class", "").split() for link in actions.find("a")),
                    f"{path}: supplemental links belong in the story detail")
            original = original_source(card, path)
            if "has-image" in card.attrs.get("class", "").split():
                require(any(list(card.find(tag, visible_only=True)) for tag in ("img", "iframe", "video"))
                        or list(card.find(css="source-chart", visible_only=True)),
                        f"{path}: visual column without visible media")
            if "is-text-only" in card.attrs.get("class", "").split():
                require("has-image" not in card.attrs["class"].split()
                        and not any(list(card.find(tag)) for tag in ("img", "iframe", "figure"))
                        and not list(card.find(css="card-visual")), f"{path}: media in text-only card")
            if card.attrs.get("data-somaflow") == "practice":
                publisher = exactly_one(card.find("span", css="source-name", visible_only=True),
                                        f"{path}: missing original practice byline")
                require(bool(publisher.text()), f"{path}: missing original practice publisher")
            else:
                require(
                    any(link.attrs.get("href") == original and link.text() for link in card.find("a", css="source-name")),
                    f"{path}: original source and publisher link disagree",
                )
        return tuple(summaries) if kind == "category" else None
    if kind in ("detail", "editorial"):
        return verify_detail(main, path)
    research = exactly_one(main.find("article", css="public-research"), f"{path}: missing readable research article")
    summary = exactly_one(research.find("p", css="public-research-summary"), f"{path}: missing research summary")
    require(bool(summary.text()), f"{path}: empty research summary")
    original_source(research, path)
    research_notes = exactly_one(research.find("section", css="public-research-notes", visible_only=True),
                                 f"{path}: missing expanded research notes")
    label = exactly_one(research_notes.find("h2", visible_only=True), f"{path}: missing research notes heading")
    require(label.text() == "研究笔记" and research_notes.attrs.get("aria-labelledby") == label.attrs.get("id"),
            f"{path}: invalid research notes heading")
    require(not list(research_notes.find("details")), f"{path}: research notes must stay expanded")
    headings = set()
    notes = []
    for section in research_notes.find("section", css="public-research-field", visible_only=True):
        name = exactly_one(section.find("h3"), f"{path}: missing research section heading").text()
        paragraphs = " ".join(element.text() for element in section.find("p")).strip()
        require(bool(paragraphs), f"{path}: empty research section {name}")
        headings.add(name)
        notes.append(paragraphs)
    required_headings = {"核心研究问题", "证据局限", "编辑启发"}
    require(
        required_headings.issubset(headings) and bool(headings.intersection({"主要发现", "论文主要主张"})),
        f"{path}: research sections are incomplete",
    )
    return tuple(notes) + verify_editorial(research, path, required=False)


def verify_editorial(article, path, *, english=False, required=True):
    editorials = list(article.find("section", css="public-editorial", visible_only=True))
    if not editorials and not required:
        return ()
    editorial = exactly_one(editorials, f"{path}: missing readable editorial")
    heading = exactly_one(editorial.find("h2", visible_only=True), f"{path}: missing editorial heading")
    sections = list(editorial.find("section", css="public-editorial-section", visible_only=True))
    expected_heading = "Montane’s Analysis" if english else ("马天尼解读" if sections else "马天尼速读")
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


def verify_story_embed(article, expected, path, supplemental=None):
    players = list(article.find("iframe", css="public-detail-player", visible_only=True))
    sources = [expected] if expected else []
    if supplemental:
        sources.append(supplemental["embed"])
    require([node.attrs.get("src") for node in players] == sources
            and len(list(article.find("iframe", css="public-detail-player"))) == len(sources),
            f"{path}: detail player missing, duplicated or different from the archive")
    if supplemental:
        require(expected and len(set(sources)) == 2, f"{path}: supplemental video needs a distinct primary")
        figure = exactly_one((fig for fig in article.find("figure", css="public-detail-figure", visible_only=True)
                              if players[1] in list(fig.find("iframe", visible_only=True))),
                             f"{path}: supplemental player is missing its figure")
        credit = exactly_one(figure.find("a", css="image-credit", visible_only=True),
                             f"{path}: missing supplemental credit")
        license_link = exactly_one(figure.find("a", css="image-license", visible_only=True),
                                   f"{path}: missing supplemental license")
        require(players[1].attrs.get("title") == supplemental["alt"]
                and credit.text() == supplemental["credit"] and credit.attrs.get("href") == supplemental["page"]
                and license_link.attrs.get("href") == supplemental["license"],
                f"{path}: incorrect supplemental video attribution")


def verify_detail(main, path):
    article = exactly_one(main.find("article", css="public-reader-detail", visible_only=True),
                          f"{path}: missing readable article detail")
    require(article.attrs.get("data-article-id") == path.rstrip("/").split("/")[-1],
            f"{path}: detail content does not match its URL")
    summary = exactly_one(article.find("p", css="public-detail-summary", visible_only=True), f"{path}: missing detail summary")
    require(bool(summary.text()), f"{path}: empty detail summary")
    require("Montane" in article.text(), f"{path}: missing editorial byline")
    dates = [element.attrs.get("datetime") for element in article.find("time", visible_only=True) if element.text()]
    require(dates, f"{path}: missing issue date")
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
    expanded = "public-detail-editorial" in article.attrs.get("class", "").split()
    notes = verify_editorial(article, path, required=expanded)
    require(bool(notes) == expanded, f"{path}: editorial and indexing status disagree")
    require(summary.text() not in notes, f"{path}: editorial repeats the story summary")
    return notes or None


def verify_byline(doc, path, expected_intro):
    byline = exactly_one(doc.find("details", css="byline-disclosure"), f"{path}: missing footer disclosure")
    summary = next(iter(byline.find("summary")), None)
    require(summary is not None and "open" not in byline.attrs, f"{path}: footer disclosure must start closed")
    intros = list(byline.find("p", css="byline-intro"))
    kind = page_type(path)
    if kind == "archive":
        require(summary.text() == "站点导航" and not intros, f"{path}: archive footer must remain navigation-only")
    else:
        require(summary.text() == "By 梦婷Montane", f"{path}: incorrect footer byline")
        if kind.startswith("en-"):
            require(len(intros) == 1 and english_words(intros[0].text()) >= 15,
                    f"{path}: missing English By Montane introduction")
        else:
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
        if page_type(path) in ("opportunities", "opportunity-issue"):
            continue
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


def verify_home(docs, catalog):
    issues = [BASE + "issues/" + date + "/" for date in sorted(catalog, reverse=True)]
    require(bool(issues), "Homepage needs at least one dated edition")
    home = docs[BASE]
    latest = docs[issues[0]]
    main = exactly_one(home.find("main", visible_only=True), "Missing homepage content")
    intro = exactly_one(main.find("nav", css="home-intro", visible_only=True), "Missing homepage introduction")
    stack = exactly_one(main.find("div", css="section-stack", visible_only=True), "Missing homepage stories")
    require(intro in main.children and stack in main.children and main.children.index(intro) < main.children.index(stack),
            "Homepage introduction must precede the stories and survive interactive rendering")
    require("马天尼日报（MontaneDAILY）由 Montane 策展。" in intro.text(), "Missing homepage curator credit")
    links = {a.attrs.get("href") for a in intro.find("a", visible_only=True) if a.text()}
    require({ABOUT_PATH, BASE + "archive/", TOPIC_PATH + "human-enhancement/"}.issubset(links),
            "Missing homepage links to About, archive or human enhancement")
    heading = exactly_one(main.find("h1", visible_only=True), "Missing homepage heading")
    require(any(a.attrs.get("href") == issues[0] for a in heading.find("a", visible_only=True)),
            "Homepage must link to the latest dated issue")
    require(exactly_one(heading.find("time"), "Missing homepage date").attrs.get("datetime") == max(catalog),
            "Wrong homepage date")
    for key in ("issue-index", "issue-summary", "prev-issue", "next-issue"):
        def control(page):
            return exactly_one((node for node in page.find(visible_only=True) if node.attrs.get("id") == key),
                               f"Missing {key} on homepage or latest issue")
        require(control(main) == control(latest), f"Homepage {key} differs from the latest issue")
    expected = exactly_one(latest.find("div", css="section-stack", visible_only=True), "Missing latest issue stories")
    require(stack == expected and len(list(home.find("article", css="article-card"))) == len(catalog[max(catalog)]),
            "Homepage must show only the complete latest edition, in the same sections and order")
    recent = list(main.find("nav", css="home-editions", visible_only=True))
    if len(issues) > 1:
        past = exactly_one(recent, "Missing links to recent issues")
        require([a.attrs.get("href") for a in past.find("a", visible_only=True) if a.text()]
                == issues[1:7] + [BASE + "archive/"], "Missing or misordered recent issues on homepage")
    else:
        require(not recent, "Single-issue homepage has stale links to past issues")
    archive = exactly_one(docs[BASE + "archive/"].find("section", css="public-archive-list", visible_only=True),
                          "Missing public archive")
    require([a.attrs.get("href") for a in archive.find("a", visible_only=True) if a.text()] == issues,
            "The homepage archive must link to every issue in date order without JavaScript")


def verify_aggregates(docs):
    catalog = {}
    for path, doc in docs.items():
        if page_type(path) != "issue":
            continue
        day = path.strip("/").split("/")[-1]
        sections = doc.find("section", css="content-section")
        cards = {}
        practice = None
        for section in sections:
            category = section.attrs.get("aria-labelledby", "").removeprefix("section-")
            entries = list(section.find("article", css="article-card"))
            for card in (entry for entry in entries if "data-somaflow" in entry.attrs):
                kind = card.attrs["data-somaflow"]
                require(category == YOGA_CATEGORY and kind in SOMAFLOW_TOPICS,
                        f"{path}: SomaFlow entries must be in the yoga section")
                detail = docs[ARTICLE_PATH + card.attrs["data-article-id"] + "/"]
                body = exactly_one(detail.find("article", css="public-reader-detail"),
                                   f"{path}: missing SomaFlow article")
                require(body.attrs.get("data-somaflow") == kind,
                        f"{path}: SomaFlow kind must match its detail page")
                if kind == "practice":
                    require(practice is None and card is entries[0],
                            f"{path}: the first yoga card must be its only SomaFlow practice")
                    reflections = []
                    for view in (card, body):
                        node = exactly_one(view.find("p", css="practice-reflection", visible_only=True),
                                           f"{path}: missing SomaFlow practice Reflection")
                        label = exactly_one(node.find("strong"), f"{path}: missing Reflection heading")
                        require(label.text() == "Reflection" and node.text().strip() != "Reflection",
                                f"{path}: empty or mislabeled SomaFlow practice Reflection")
                        require(not list(view.find("p", css="reading-reason")),
                                f"{path}: SomaFlow practice must show its Reflection only")
                        reflections.append(node.text())
                    require(reflections[0] == reflections[1], f"{path}: Reflection differs across views")
                    practice = card
            if category == "daily-books":
                book = exactly_one(entries, f"{path}: expected one daily book")
                detail = docs[BASE + "articles/" + book.attrs["data-article-id"] + "/"]
                for view in (book, detail):
                    guide = exactly_one(view.find("dl", css="book-reading-guide", visible_only=True),
                                        f"{path}: missing daily book reading guide")
                    require([entry.text() for entry in guide.find("dt")] == ["为什么值得读", "建议从哪里开始"],
                            f"{path}: invalid daily book guide headings")
                    require(len([entry for entry in guide.find("dd") if entry.text()]) == 2,
                            f"{path}: incomplete daily book guide")
            cards.update({card.attrs["id"]: BASE + category + "/" for card in entries})
        require(day < SOMAFLOW_FIRST_ISSUE or practice is not None,
                f"{path}: missing daily SomaFlow practice")
        catalog[day] = cards

    verify_home(docs, catalog)
    issue_counts = {day: Counter(path.removeprefix(BASE).strip("/") for path in cards.values())
                    for day, cards in catalog.items()}
    archive_counts = sum(issue_counts.values(), Counter())
    archive_total = sum(archive_counts.values())
    for path, doc in docs.items():
        kind = page_type(path)
        if kind in ("home", "category", "issue"):
            day = max(catalog) if kind == "home" else path.strip("/").split("/")[-1]
            expected_counts = archive_counts if kind == "category" else issue_counts[day]
            expected_sidebar = {category: f"{expected_counts[category]:02}" for category in archive_counts}
            expected_sidebar["all"] = f"{sum(expected_counts.values()):02}"
            counts = {}
            for anchor in doc.find("a", css="filter-item"):
                if "opportunities-entry" in anchor.attrs.get("class", "").split():
                    continue
                spans = list(anchor.find("span"))
                category = anchor.attrs.get("data-category")
                require(len(spans) == 2 and category not in counts, f"{path}: malformed category count")
                counts[category] = spans[1].text()
            require(counts == expected_sidebar, f"{path}: sidebar category counts differ from the selected date scope")

            date_control = exactly_one(
                (anchor for anchor in doc.find("a", css="archive-item") if anchor.attrs.get("id") == "archive-all-dates"),
                f"{path}: missing all-dates link",
            )
            expected_href = path if kind == "category" else BASE + "?view=all"
            require(date_control.attrs.get("href") == expected_href, f"{path}: wrong all-dates URL")
            require([span.text() for span in date_control.find("span")] == ["全部日期", str(archive_total)],
                    f"{path}: all-dates count differs from the full archive")
        if kind != "category":
            continue
        aggregate = list(doc.find("section", css="issue-date-group"))
        expected = {day: {key: category for key, category in cards.items() if category == path}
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
    require(rss_urls.issubset({canonical(path) for path in pages}), "A feed references a non-sitemap URL")
    require(all(page_type(urlsplit(url).path) == "issue" for url in rss_urls), "Feeds may only list published issues")
    return len(rss_urls)


def _feed_urls(output, rss_path, atom_path, *, channel_link, title):
    rss = ET.parse(output / rss_path).getroot()
    require(rss.tag == "rss" and rss.get("version") == "2.0", f"{rss_path}: unexpected RSS format")
    channel = rss.find("channel")
    require(channel is not None and channel.findtext("link") == channel_link, f"{rss_path}: wrong RSS channel URL")
    require(channel.findtext("title") == title, f"{rss_path}: wrong RSS title")
    rss_urls = []
    for item in channel.findall("item"):
        url = item.findtext("link")
        require(url and item.findtext("guid") == url, f"{rss_path}: RSS GUID differs from the URL")
        require(item.findtext("description") and item.findtext("title"), f"{rss_path}: incomplete RSS entry")
        require(parsedate_to_datetime(item.findtext("pubDate", "")) is not None, f"{rss_path}: invalid RSS date")
        rss_urls.append(url)
    atom = ET.parse(output / atom_path).getroot()
    ns = {"a": ATOM_NS}
    require(atom.tag == f"{{{ATOM_NS}}}feed", f"{atom_path}: unexpected Atom format")
    require(atom.findtext("a:title", namespaces=ns) == title, f"{atom_path}: wrong Atom title")
    atom_urls = []
    for item in atom.findall("a:entry", ns):
        url = item.findtext("a:id", namespaces=ns)
        link = item.find("a:link[@rel='alternate']", ns)
        require(url and link is not None and link.get("href") == url, f"{atom_path}: Atom entry has mismatched URL and ID")
        require(item.findtext("a:summary", namespaces=ns) and item.findtext("a:title", namespaces=ns),
                f"{atom_path}: incomplete Atom entry")
        atom_urls.append(url)
    require(rss_urls and rss_urls == atom_urls and len(rss_urls) == len(set(rss_urls)),
            f"{rss_path}: RSS and Atom entries differ or are missing")
    return rss_urls


def verify_column_feeds(output, docs, source):
    categories = []
    home = docs[BASE]
    for anchor in home.find("a", css="filter-item"):
        category = anchor.attrs.get("data-category")
        if category and category != "all":
            categories.append((category, next(anchor.find("span")).text()))
    require(categories, "Homepage is missing category links")
    entry = exactly_one(home.find("a", css="opportunities-entry"), "Homepage is missing the 离钳近 sidebar entry")
    require(entry.attrs.get("href") == BASE + COLUMN_ID + "/", "离钳近 must open /daily/opportunities/")
    for path, doc in docs.items():
        kind = page_type(path)
        if kind in ("home", "issue", "category", "opportunities", "opportunity-issue"):
            found = exactly_one(doc.find("a", css="opportunities-entry"), f"{path}: missing 离钳近 sidebar entry")
            require(found.attrs.get("href") == BASE + COLUMN_ID + "/", f"{path}: 离钳近 sidebar link is wrong")
            footer = exactly_one(doc.find("footer"), f"{path}: missing footer")
            footer_links = [anchor.attrs.get("href") for anchor in footer.find("a")]
            require(BASE + COLUMN_ID + "/" not in footer_links, f"{path}: 离钳近 must not appear in the footer")
        if kind == "home":
            subscribe = exactly_one(doc.find(css="column-subscribe"), f"{path}: missing subscribe placeholder")
            require("hidden" in subscribe.attrs, f"{path}: homepage subscribe button stays hidden until a column is selected")
    opportunities = load_opportunities(source)
    expected_count = str(sum(issue["count"] for issue in opportunities))
    require([span.text() for span in entry.find("span")] == [COLUMN_NAME, expected_count],
            "Homepage 离钳近 count differs from the opportunities files")
    for category, name in categories:
        title = f"马天尼DAILY · {name}"
        urls = _feed_urls(
            output, f"daily/{category}/rss.xml", f"daily/{category}/atom.xml",
            channel_link=canonical(BASE + category + "/"), title=title,
        )
        for url in urls:
            path = urlsplit(url).path
            require(path in docs and page_type(path) == "article",
                    f"{category} feed references a missing article {url}")
        page_ids = {
            card.attrs["data-article-id"]
            for card in docs[BASE + category + "/"].find("article", css="article-card")
        }
        feed_ids = {urlsplit(url).path.rstrip("/").split("/")[-1] for url in urls}
        require(feed_ids == page_ids, f"{category} feed does not match the column page")
        manifest_rss = output / "daily" / category / "rss.xml"
        require(manifest_rss.is_file(), f"Missing {category} RSS feed")
    if opportunities:
        title = f"马天尼DAILY · {COLUMN_NAME}"
        urls = _feed_urls(
            output, f"daily/{COLUMN_ID}/rss.xml", f"daily/{COLUMN_ID}/atom.xml",
            channel_link=canonical(BASE + COLUMN_ID + "/"), title=title,
        )
        expected = {
            canonical(BASE + COLUMN_ID + "/" + item["issueDate"] + "/") + "#" + item["id"]
            for issue in opportunities for item in issue["items"]
        }
        require(set(urls) == expected, "Opportunity feed does not match the published items")
        index_titles = [exactly_one(card.find("h3"), "Opportunity card needs a heading").text()
                        for card in docs[BASE + COLUMN_ID + "/"].find("article", css="article-card")]
        source_titles = [item["title"] for issue in opportunities for item in issue["items"]]
        require(index_titles == source_titles, "Opportunity index titles differ from the source files")
        for issue in opportunities:
            path = BASE + COLUMN_ID + "/" + issue["date"] + "/"
            require(path in docs, f"Missing opportunity issue page {path}")
            titles = [exactly_one(card.find("h3"), f"{path}: opportunity card needs a heading").text()
                      for card in docs[path].find("article", css="article-card")]
            require(titles == [item["title"] for item in issue["items"]], f"{path}: titles differ from the source file")
    manifest = json.loads((output / BASE.strip("/") / "build-manifest.json").read_text(encoding="utf-8"))["files"]
    for category, _name in [*categories, (COLUMN_ID, COLUMN_NAME)]:
        for suffix in ("rss.xml", "atom.xml"):
            relative = f"daily/{category}/{suffix}"
            require_manifest_blob(manifest, relative, (output / relative).read_bytes())



def verify_article_seo(output, article_pages, topic_paths, manifest):
    relative_path = "daily/data/article-seo.json"
    data = (output / relative_path).read_bytes()
    require_manifest_blob(manifest, relative_path, data)
    index = json.loads(data)
    articles = index["articles"]
    topics = index["topics"]
    require(isinstance(articles, dict) and articles.keys() == article_pages.keys(),
            "Article SEO index and Chinese article inventory differ")
    require(isinstance(topics, list) and len(topics) == len(topic_paths) and set(topics) == topic_paths,
            "Article SEO index and published topic inventory differ")
    for article_id, row in articles.items():
        path, title, description, schema, original = article_pages[article_id]
        require(row["slug"] == article_id and row["canonicalUrl"] == canonical(path),
                f"{path}: wrong slug or canonical in article SEO index")
        require((row["seoTitle"], row["seoDescription"]) == (title, description),
                f"{path}: article SEO index content differs from HTML head")
        require(row["author"] == "Montane" and row["language"] == "zh-CN",
                f"{path}: incorrect article SEO index author or language")
        for field_name in ("primaryKeyword", "searchIntent"):
            require(isinstance(row[field_name], str) and row[field_name].strip(),
                    f"{path}: missing article SEO index {field_name}")
        for field_name in ("secondaryKeywords", "topics"):
            values = row[field_name]
            require(isinstance(values, list) and all(isinstance(value, str) and value.strip() for value in values)
                    and len(set(values)) == len(values), f"{path}: invalid article SEO index {field_name}")
        require(set(row["topics"]).issubset(topic_paths), f"{path}: article SEO index references unpublished topics")
        published = row["datePublished"]
        modified = row["dateModified"]
        require(published == schema["datePublished"] and modified == schema.get("dateModified", published),
                f"{path}: article SEO index and structured dates differ")
        links = row["sourceLinks"]
        require(isinstance(links, list) and all(isinstance(link, dict) and isinstance(link.get("label"), str)
                    and link["label"].strip() and isinstance(link.get("url"), str) for link in links),
                f"{path}: incomplete article SEO index source links")
        urls = [link["url"] for link in links]
        require(original in urls and len(set(urls)) == len(urls) and set(urls).issubset(schema["citation"]),
                f"{path}: article SEO index and structured source links disagree")


def verify_source_date(container, css, expected, path, *, english=False):
    labels = list(container.find(css=css, visible_only=True))
    if not labels and english and not expected:
        return
    meta = exactly_one(labels, f"{path}: missing or duplicate metadata")
    label = "Original peer-reviewed study published" if english else "原始发布日期"
    dates = [(node.attrs.get("datetime"), node.text()) for node in meta.find("time", visible_only=True)]
    require((label in meta.text()) == bool(expected) and dates == ([(expected, expected)] if expected else []),
            f"{path}: original publication date differs from archive")


def check(output, source):
    with connect(source / "storage/archive.sqlite3", "ro") as db:
        source_dates, source_embeds, items = {}, {}, []
        for row in db.execute("SELECT id, payload FROM articles"):
            item = json.loads(row["payload"])
            items.append(item)
            source_dates[row["id"]] = item.get("publishedAt")
            source_embeds[row["id"]] = None if is_link_only_embed(item) else (item.get("image") or {}).get("embed")
    supplemental = supplemental_videos(source, items)
    sitemap = read_sitemap(output)
    manifest = json.loads((output / BASE.strip("/") / "build-manifest.json").read_text(encoding="utf-8"))["files"]
    for name in ("theme.js", "themes.css", "fonts/newspaper-serif.woff2",
                 "fonts/OFL-Newspaper-Serif.txt", "fonts/newsprint-fangsong.woff2",
                 "fonts/OFL-Zhuque-Fangsong.txt", "images/paper-surface.webp"):
        relative = BASE.strip("/") + "/" + name
        require_manifest_blob(manifest, relative, (output / relative).read_bytes())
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
    verify_hreflang(docs, types, sitemap)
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
    article_pages = {}
    for path, doc in docs.items():
        kind = types[path]
        title, description = verify_head(doc, path, indexable=path in sitemap)
        title_key, description_key = normalized_copy(title), normalized_copy(description)
        require(title_key not in titles, f"{path}: duplicate page title")
        require(description_key not in descriptions, f"{path}: duplicate page description")
        titles.add(title_key)
        descriptions.add(description_key)
        verify_byline(doc, path, intro)
        verify_wordmarks(doc, path, kind)
        footer = exactly_one(doc.find("footer"), f"{path}: missing footer")
        exactly_one((node for node in footer.find() if "data-theme-picker" in node.attrs),
                    f"{path}: missing footer theme control")
        head = exactly_one(doc.find("head"), f"{path}: missing head")
        theme_script = exactly_one(
            (node for node in head.find("script") if urlsplit(node.attrs.get("src", "")).path == BASE + "theme.js"),
            f"{path}: missing theme bootstrap",
        )
        require("async" not in theme_script.attrs and "defer" not in theme_script.attrs,
                f"{path}: theme preference must apply before rendering")
        exactly_one((node for node in head.find("link") if urlsplit(node.attrs.get("href", "")).path == BASE + "themes.css"),
                    f"{path}: missing theme stylesheet")
        if kind not in ("opportunities", "opportunity-issue"):
            for card in doc.find("article", css="article-card"):
                card_id = card.attrs["data-article-id"]
                verify_source_date(card, "card-meta", source_dates[card_id], path)
                expected = source_embeds[card_id]
                actual = list(card.find("iframe", css="public-card-player", visible_only=True))
                require([frame.attrs.get("src") for frame in actual] == ([expected] if expected else []),
                        f"{path}: missing, wrong or duplicate video on card {card_id}")
        fingerprint = verify_readable(doc, path, kind)
        if fingerprint is not None:
            fingerprint = tuple(normalized_copy(part) for part in fingerprint)
            require(fingerprint not in fingerprints, f"{path}: content duplicates {fingerprints.get(fingerprint)}")
            fingerprints[fingerprint] = path
        visible_dates = {
            element.attrs.get("datetime") for element in doc.find("time", visible_only=True) if element.text()
        }
        schema = verify_schema(doc, path, kind, sitemap.get(path), visible_dates)
        if kind in {"topic", "en-topic"}:
            verify_topic_schema(doc, path, schema, docs, english=kind == "en-topic")
        if kind in CHINESE_ARTICLES or kind == "en-article":
            layout = "public-research" if kind in {"research", "en-article"} else "public-reader-detail"
            article_element = exactly_one(doc.find("article", css=layout), f"{path}: missing article details")
            verify_source_date(article_element, "public-detail-meta", source_dates[path.rstrip("/").split("/")[-1]],
                               path, english=kind == "en-article")
            original = original_source(article_element, path, english=kind == "en-article")
            require(original in schema["citation"] and original in schema["isBasedOn"],
                    f"{path}: structured and visible source links disagree")
            if kind == "en-article":
                sources = exactly_one(article_element.find(css="public-source-links", visible_only=True),
                                      f"{path}: missing visible English source list")
                urls = {link.attrs.get("href", "") for link in sources.find("a", visible_only=True) if link.text()}
                require(set(schema["citation"]) == set(schema["isBasedOn"]) == urls,
                        f"{path}: English Article citations must match its visible source list")
            for citations in article_element.find("p", css="public-editorial-source", visible_only=True):
                for reference in citations.find("a", visible_only=True):
                    require(reference.attrs["href"] in schema["citation"], f"{path}: missing editorial source in structured data")
            if kind in CHINESE_ARTICLES:
                article_id = path.removeprefix(ARTICLE_PATH).rstrip("/")
                verify_story_embed(article_element, source_embeds[article_id], path, supplemental.get(article_id))
                article_pages[article_id] = (path, title, description, schema, original)
        graph[path] = verify_links(doc, path, docs, ids, output, source, assets)

    topics = {path.removeprefix(TOPIC_PATH).rstrip("/") for path, kind in types.items() if kind == "topic"}
    verify_article_seo(output, article_pages, topics, manifest)
    verify_books_topic(docs)

    reached = set()
    pending = [BASE]
    while pending:
        path = pending.pop()
        if path not in reached:
            reached.add(path)
            pending.extend(graph[path] - reached)
    require(reached == docs.keys(), f"Pages unreachable through static anchors: {sorted(docs.keys() - reached)}")
    count = verify_feeds(output, sitemap)
    verify_column_feeds(output, docs, source)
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
