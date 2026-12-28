"""Metadata and discovery files for the canonical public edition of Martini DAILY."""

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from html import escape
from pathlib import Path
from urllib.parse import urlsplit


ORIGIN = "https://montaneh.github.io"
BASE = "/daily/"
SITE_URL = f"{ORIGIN}{BASE}"
SITE_NAME = "马天尼DAILY"
SITE_DESCRIPTION = (
    "马天尼DAILY 是 Montane 策展的独立日刊。从 AI 硬件、音乐科技与人机交互，到脑认知科学、瑜伽和艺术，"
    "每期选读研究与作品，说明推荐理由和证据的局限，保留原文入口。"
)
HOME_TITLE = "马天尼DAILY（MontaneDAILY）｜前沿科技与人类潜能探索"
HOME_DESCRIPTION = (
    "马天尼DAILY（MontaneDAILY）是 Montane 策展的独立日刊，也称马天尼 DAILY、Montane Daily、马天尼日报或马天尼日刊。"
    "从 AI 硬件、脑机接口、音乐科技与人机交互，到脑认知科学、时尚艺术和瑜伽，探索人类潜能增强。"
)
HOME_OG_TITLE = "马天尼DAILY｜MontaneDAILY"
HOME_OG_DESCRIPTION = "科技、脑意识、声音与身体感知的每日切片。"
AUTHOR = "Montane"
LANGUAGE = "zh-CN"
BRAND_IMAGE = f"{ORIGIN}/martini-daily/images/wine-glass-oil.png"
WEBSITE_ID = f"{SITE_URL}#website"
PERSON_ID = f"{SITE_URL}#montane"
ATOM_NS = "http://www.w3.org/2005/Atom"
DC_NS = "http://purl.org/dc/elements/1.1/"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
EDITORIAL_TIMEZONE = timezone(timedelta(hours=8))


def canonical(path):
    """Return a canonical URL for a known site path, rejecting aliases and traversal."""
    if path != BASE and not re.fullmatch(r"/daily/(?:[A-Za-z0-9_-]+/)+", path):
        raise ValueError(f"Invalid canonical path: {path!r}")
    return f"{ORIGIN}{path}"


def _web_url(value):
    parsed = urlsplit(value)
    return parsed.scheme in ("http", "https") and bool(parsed.hostname) and parsed.username is None


def _timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=EDITORIAL_TIMEZONE)


@dataclass(frozen=True)
class FeedEntry:
    title: str
    description: str
    url: str
    published: str
    modified: str | None = None

    @property
    def lastmod(self):
        return self.modified or self.published


@dataclass(frozen=True)
class PageMeta:
    title: str
    description: str
    path: str
    kind: str = "website"
    published: str | None = None
    modified: str | None = None
    image: str | None = None
    image_alt: str | None = None
    topics: tuple = ()
    sources: tuple = ()
    og_title: str | None = None
    og_description: str | None = None
    language: str = LANGUAGE
    alternates: tuple = ()
    rss_href: str | None = None
    atom_href: str | None = None

    def __post_init__(self):
        canonical(self.path)
        for href in (self.rss_href, self.atom_href):
            if href is None:
                continue
            parsed = urlsplit(href)
            if parsed.scheme != "https" or parsed.netloc != urlsplit(ORIGIN).netloc or not parsed.path.startswith(BASE):
                raise ValueError(f"Invalid column feed URL: {href}")
        if self.language not in ("zh-CN", "en"):
            raise ValueError(f"Unsupported page language: {self.language}")
        if self.alternates:
            variants = dict(self.alternates)
            if set(variants) != {"zh-CN", "en"} or variants.get(self.language) != self.path:
                raise ValueError(f"Invalid language alternates: {self.path}")
            for path in variants.values():
                canonical(path)
        if not self.title.strip() or not self.description.strip():
            raise ValueError(f"Missing title or description: {self.path}")
        if self.kind not in ("website", "article"):
            raise ValueError(f"Unsupported page type: {self.kind!r}")
        if self.kind == "article" and self.published is None:
            raise ValueError(f"An article requires a publication date: {self.path}")
        for value in (self.published, self.modified):
            if value is not None:
                _timestamp(value)
        if self.published and self.modified and _timestamp(self.modified) < _timestamp(self.published):
            raise ValueError(f"Modification date precedes publication: {self.path}")

    @property
    def url(self):
        return canonical(self.path)

    @property
    def lastmod(self):
        return self.modified or self.published

    @property
    def social_image(self):
        return self.image if self.image and _web_url(self.image) else BRAND_IMAGE


def person():
    return {
        "@type": "Person",
        "@id": PERSON_ID,
        "name": AUTHOR,
        "url": f"{SITE_URL}about/#curator",
        "sameAs": [
            "https://github.com/montaneh",
            "https://www.linkedin.com/in/montane-m-huang-725163130/",
        ],
    }


def website(alternate_names=()):
    return {
        "@type": "WebSite",
        "@id": WEBSITE_ID,
        "url": SITE_URL,
        "name": SITE_NAME,
        "alternateName": list(alternate_names),
        "description": SITE_DESCRIPTION,
        "inLanguage": LANGUAGE,
        "publisher": person(),
    }


def article(meta):
    result = {
        "@type": "Article",
        "@id": f"{meta.url}#article",
        "url": meta.url,
        "mainEntityOfPage": meta.url,
        "headline": meta.title,
        "description": meta.description,
        "inLanguage": meta.language,
        "author": person(),
        "isPartOf": {"@id": WEBSITE_ID},
        "datePublished": meta.published,
    }
    if meta.modified:
        result["dateModified"] = meta.modified
    if meta.image and _web_url(meta.image):
        result["image"] = [meta.image]
    if meta.topics:
        result["keywords"] = list(dict.fromkeys(meta.topics))
        result["about"] = [{"@type": "Thing", "name": topic} for topic in result["keywords"]]
    sources = list(dict.fromkeys(url for url in meta.sources if _web_url(url)))
    if sources:
        result["citation"] = sources
        result["isBasedOn"] = sources
    return result


def collection(meta, links=()):
    result = {
        "@type": "CollectionPage",
        "@id": meta.url,
        "url": meta.url,
        "name": meta.title,
        "description": meta.description,
        "inLanguage": meta.language,
        "isPartOf": {"@id": WEBSITE_ID},
    }
    if meta.modified:
        result["dateModified"] = meta.modified
    if links:
        result["mainEntity"] = {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": position, "name": name, "url": canonical(path)}
                for position, (name, path) in enumerate(links, 1)
            ],
        }
    return result


def breadcrumbs(links):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "name": name, "item": canonical(path)}
            for position, (name, path) in enumerate(links, 1)
        ],
    }


def _meta(attribute, key, value):
    return f'<meta {attribute}="{key}" content="{escape(value, quote=True)}">'


def render_head(meta, *schemas):
    """Render metadata for insertion in the existing document head."""
    tags = [
        f"<title>{escape(meta.title)}</title>",
        _meta("name", "description", meta.description),
        f'<link rel="canonical" href="{meta.url}">',
        f'<link rel="alternate" type="application/rss+xml" title="RSS" href="{SITE_URL}rss.xml">',
        f'<link rel="alternate" type="application/atom+xml" title="Atom" href="{SITE_URL}atom.xml">',
    ]
    if meta.rss_href:
        tags.append(f'<link rel="alternate" type="application/rss+xml" title="RSS" href="{escape(meta.rss_href, quote=True)}">')
    if meta.atom_href:
        tags.append(f'<link rel="alternate" type="application/atom+xml" title="Atom" href="{escape(meta.atom_href, quote=True)}">')
    tags.extend(f'<link rel="alternate" hreflang="{locale}" href="{canonical(path)}">'
                for locale, path in meta.alternates)
    large_image = meta.social_image != BRAND_IMAGE
    image_alt = meta.image_alt if large_image and meta.image_alt else SITE_NAME
    tags.extend(
        _meta("property", key, value)
        for key, value in (
            ("og:site_name", "MontaneDAILY" if meta.language == "en" else SITE_NAME),
            ("og:type", meta.kind),
            ("og:locale", "en_US" if meta.language == "en" else "zh_CN"),
            ("og:title", meta.og_title or meta.title),
            ("og:description", meta.og_description or meta.description),
            ("og:url", meta.url),
            ("og:image", meta.social_image),
            ("og:image:alt", image_alt),
        )
    )
    tags.extend(
        _meta("name", key, value)
        for key, value in (
            ("twitter:card", "summary_large_image" if large_image else "summary"),
            ("twitter:title", meta.title),
            ("twitter:description", meta.description),
            ("twitter:image", meta.social_image),
            ("twitter:image:alt", image_alt),
        )
    )
    if meta.kind == "article":
        tags.append(_meta("property", "article:published_time", _timestamp(meta.published).isoformat()))
        if meta.modified:
            tags.append(_meta("property", "article:modified_time", _timestamp(meta.modified).isoformat()))
    if schemas:
        graph = json.dumps({"@context": "https://schema.org", "@graph": schemas}, ensure_ascii=False, separators=(",", ":"))
        graph = graph.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        tags.append(f'<script type="application/ld+json">{graph}</script>')
    return "\n    ".join(tags)


def _entry(parent, name, value, **attributes):
    ET.SubElement(parent, name, attributes).text = value


def _write_xml(path, root):
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def _unique_pages(pages):
    values = list(pages)
    if len({page.path for page in values}) != len(values):
        raise ValueError("Duplicate canonical URLs in discovery file")
    return values


def write_sitemap(output_dir, pages):
    pages = sorted(_unique_pages(pages), key=lambda item: item.path)
    if not pages or len(pages) > 50000:
        raise ValueError("A sitemap must contain between 1 and 50000 canonical URLs")
    root = ET.Element("urlset", xmlns=SITEMAP_NS)
    for page in pages:
        row = ET.SubElement(root, "url")
        _entry(row, "loc", page.url)
        if page.lastmod:
            _entry(row, "lastmod", page.lastmod)
    _write_xml(Path(output_dir) / "sitemap.xml", root)


def _utc_stamp(value):
    return _timestamp(value).astimezone(timezone.utc)


def _atom_stamp(value):
    return _utc_stamp(value).isoformat().replace("+00:00", "Z")


def write_feeds(output_dir, items, *, title=SITE_NAME, description=SITE_DESCRIPTION, link=SITE_URL,
                rss_name="rss.xml", atom_name="atom.xml", rss_href=None, atom_href=None):
    items = list(items)
    if items and hasattr(items[0], "path"):
        items = _unique_pages(items)
    elif len({item.url for item in items}) != len(items):
        raise ValueError("Duplicate URLs in discovery file")
    if not items or any(not item.published for item in items):
        raise ValueError("Feeds need at least one dated item")
    items = sorted(items, key=lambda item: (_timestamp(item.published), getattr(item, "path", item.url)), reverse=True)
    latest = max((item.lastmod for item in items), key=_timestamp)
    output = Path(output_dir)
    if link == SITE_URL and rss_name == "rss.xml" and atom_name == "atom.xml":
        rss_href, atom_href = f"{SITE_URL}rss.xml", f"{SITE_URL}atom.xml"
    else:
        rss_href = rss_href or f"{link.rstrip('/')}/{rss_name}"
        atom_href = atom_href or f"{link.rstrip('/')}/{atom_name}"

    rss = ET.Element("rss", version="2.0", attrib={"xmlns:atom": ATOM_NS, "xmlns:dc": DC_NS})
    channel = ET.SubElement(rss, "channel")
    _entry(channel, "title", title)
    _entry(channel, "description", description)
    _entry(channel, "link", link)
    _entry(channel, "language", LANGUAGE)
    _entry(channel, "lastBuildDate", format_datetime(_utc_stamp(latest), usegmt=True))
    ET.SubElement(channel, "atom:link", href=rss_href, rel="self", type="application/rss+xml")

    atom = ET.Element("feed", xmlns=ATOM_NS, attrib={"xml:lang": LANGUAGE})
    _entry(atom, "title", title)
    _entry(atom, "subtitle", description)
    _entry(atom, "id", link)
    _entry(atom, "updated", _atom_stamp(latest))
    ET.SubElement(atom, "link", href=link, rel="alternate", type="text/html")
    ET.SubElement(atom, "link", href=atom_href, rel="self", type="application/atom+xml")
    _entry(ET.SubElement(atom, "author"), "name", AUTHOR)

    for item in items:
        rss_item = ET.SubElement(channel, "item")
        _entry(rss_item, "title", item.title)
        _entry(rss_item, "link", item.url)
        _entry(rss_item, "guid", item.url, isPermaLink="true")
        _entry(rss_item, "description", item.description)
        _entry(rss_item, "pubDate", format_datetime(_utc_stamp(item.published), usegmt=True))
        _entry(rss_item, "dc:creator", AUTHOR)

        atom_item = ET.SubElement(atom, "entry")
        _entry(atom_item, "id", item.url)
        _entry(atom_item, "title", item.title, type="text")
        ET.SubElement(atom_item, "link", href=item.url, rel="alternate", type="text/html")
        _entry(atom_item, "published", _atom_stamp(item.published))
        _entry(atom_item, "updated", _atom_stamp(item.lastmod))
        _entry(atom_item, "summary", item.description, type="text")

    output.mkdir(parents=True, exist_ok=True)
    _write_xml(output / rss_name, rss)
    _write_xml(output / atom_name, atom)
