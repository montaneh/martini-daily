"""Load Daily's editorial keyword map and derive auditable article metadata."""

import json
import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit


BASE = "/daily/"
BOOKS_TOPIC = "books"
SEARCH_INTENTS = {"informational", "research", "practical", "commercial", "navigational"}
LANGUAGES = {"zh-CN", "en"}
SLUG = re.compile(r"(?:[a-z0-9][a-z0-9_-]*|yt-[A-Za-z0-9_-]{11})")
TERM_FIELDS = ("synonyms", "keywordsZh", "keywordsEn", "longTail")
GENERIC_TAGS = {"ai", "播客", "书籍", "学术", "视频", "研究", "研究资讯", "预印本"}


def _text(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def _strings(value):
    return isinstance(value, list) and bool(value) and all(_text(term) for term in value)


def _slug(value):
    return isinstance(value, str) and bool(SLUG.fullmatch(value))


def load_keywords(source):
    """Return the checked catalog; approval for pending aliases is explicit."""
    path = Path(source) / "seo-keywords.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("schemaVersion") != 1:
        raise ValueError("Unsupported seo-keywords.json schema")
    brand = config.get("brand")
    if (
        not isinstance(brand, dict)
        or any(not _text(brand.get(key)) for key in ("chinese", "english"))
        or not _strings(brand.get("aliases"))
        or brand.get("targetPage") != BASE
    ):
        raise ValueError("Incomplete SEO brand configuration")
    aliases = brand.get("searchAliases")
    if not isinstance(aliases, dict) or any(
        lang not in {"en", "zh-CN"}
        or not isinstance(entries, list)
        or any(
            not isinstance(entry, dict)
            or not _text(entry.get("name"))
            or not isinstance(entry.get("enabled"), bool)
            for entry in entries
        )
        for lang, entries in aliases.items()
    ):
        raise ValueError("Invalid SEO brand alias approval settings")

    groups = config.get("groups")
    if not isinstance(groups, list) or not groups:
        raise ValueError("SEO keyword groups must be a nonempty list")
    ids, targets = set(), set()
    for group in groups:
        if not isinstance(group, dict) or not _slug(group.get("id")):
            raise ValueError("Every SEO keyword group needs a stable ID")
        group_id = group["id"]
        if (
            group_id in ids
            or not _text(group.get("primaryKeyword"))
            or not all(_strings(group.get(field)) for field in TERM_FIELDS)
            or group.get("searchIntent") not in SEARCH_INTENTS
            or not _slug(group.get("category"))
            or type(group.get("priority")) is not int
            or not 1 <= group["priority"] <= 100
        ):
            raise ValueError(f"Incomplete or duplicate SEO keyword group: {group_id}")
        topic = group.get("topic")
        if topic is not None:
            if not _slug(topic) or (topic != BOOKS_TOPIC and not _strings(group.get("matchTerms"))):
                raise ValueError(f"Invalid matching terms or topic in {group_id}")
            expected_page = f"{BASE}topics/{topic}/"
        else:
            expected_page = BASE if group["category"] == "brand" else f"{BASE}{group['category']}/"
        if group.get("targetPage") != expected_page or expected_page in targets:
            raise ValueError(f"Invalid or duplicate SEO target: {group_id}")
        ids.add(group_id)
        targets.add(expected_page)
    if BASE not in targets:
        raise ValueError("The keyword catalog must target the canonical homepage")
    return config


def _normalized(text):
    return _text(unicodedata.normalize("NFKC", text)).casefold()


@lru_cache(maxsize=1024)
def _term_pattern(term):
    term = _normalized(term)
    if term.isascii():
        # an ASCII abbreviation such as BCI cannot match within another English word
        return re.compile(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])")
    return re.compile(re.escape(term))


def _topic_score(group, fields):
    return sum(
        weight
        for weight, field in fields
        if any(_term_pattern(term).search(field) for term in group["matchTerms"])
    )


def _metadata_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Expected an ISO editorial date: {value!r}")
    return date.fromisoformat(value).isoformat()


def _source_links(item, extra_links):
    links = [{"label": _text(item.get("source")) or "原始来源", "url": item["url"]}]
    if item.get("supportingSource"):
        links.append(item["supportingSource"])
    links.extend(extra_links)
    result, seen = [], set()
    for link in links:
        link = {"url": link} if isinstance(link, str) else link
        if not isinstance(link, dict):
            raise ValueError(f'{item["id"]}: invalid source link')
        url = _text(link.get("url"))
        parsed = urlsplit(url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username is not None:
            raise ValueError(f'{item["id"]}: source link must be a public web URL')
        if url not in seen:
            result.append({"label": _text(link.get("label")) or parsed.hostname, "url": url})
            seen.add(url)
    return result


def _description(summary):
    if len(summary) <= 200:
        return summary
    # Keep a complete sentence when one fits; never append keywords as padding.
    endings = list(re.finditer(r"[。！？]|[.!?](?=\s|$)", summary[:200]))
    if endings and endings[-1].end() >= 80:
        return summary[:endings[-1].end()]
    boundary = summary.rfind(" ", 120, 199)
    return summary[:boundary if boundary > 0 else 198].rstrip(" ，、；,;:") + "…"


def _intent(item, matched_groups, override):
    if override:
        if override not in SEARCH_INTENTS:
            raise ValueError(f'{item["id"]}: unsupported search intent')
        return override
    if item.get("peerReviewed") or item.get("paper") or _text(item.get("evidence")).startswith("预印本"):
        return "research"
    if item.get("topic") == "商业" or "公共采购" in item.get("tags", []):
        return "commercial"
    return matched_groups[0]["searchIntent"] if matched_groups else "informational"


def article_metadata(item, config, *, canonical_url, author, modified=None, curated_topics=(),
                     language="zh-CN", source_links=()):
    """Use rendered page content and verified dates, keeping existing article IDs."""
    slug, title, summary = item["id"], _text(item.get("title")), _text(item.get("summary"))
    if not _slug(slug) or not title or not summary or not _text(author) or language not in LANGUAGES:
        raise ValueError(f"Incomplete article metadata: {slug}")
    expected_path = f"{BASE}{'en/' if language == 'en' else ''}articles/{slug}/"
    parsed = urlsplit(canonical_url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.path != expected_path or parsed.query or parsed.fragment):
        raise ValueError(f"Invalid canonical URL for {slug}: {canonical_url}")

    seo = item.get("seo", {})
    if not isinstance(seo, dict):
        raise ValueError(f"{slug}: seo overrides must be an object")
    for field in ("primaryKeyword", "searchIntent", "seoTitle", "seoDescription"):
        if field in seo and not _text(seo[field]):
            raise ValueError(f"{slug}: invalid SEO override {field}")
    for field in ("topics", "secondaryKeywords"):
        if field in seo and seo[field] != [] and not _strings(seo[field]):
            raise ValueError(f"{slug}: invalid SEO override {field}")

    published = _metadata_date(item["issueDate"])
    revisions = [modified, *(item.get(key) for key in ("modifiedAt", "updatedAt", "dateModified"))]
    date_modified = max([published, *(_metadata_date(value) for value in revisions if value is not None)])

    tags = [_text(value) for value in item.get("tags", []) if _text(value)]
    fields = ((4, _normalized(title)), (3, _normalized("\n".join(tags))),
              (2, _normalized(_text(item.get("topic")))))
    topic_groups = {row["topic"]: row for row in config["groups"] if row.get("topic")}
    ranked = [(group, _topic_score(group, fields)) for key, group in topic_groups.items() if key != BOOKS_TOPIC]
    ranked.sort(key=lambda row: (-row[1], -row[0]["priority"], row[0]["id"]))
    matches = [group for group, score in ranked if score]
    manual = [*curated_topics, *seo.get("topics", [])]
    if any(topic not in topic_groups for topic in manual):
        raise ValueError(f"{slug}: unknown editorial topic")
    topics = list(dict.fromkeys([*(group["topic"] for group in matches),
                                 *sorted(topic for topic in manual if topic != BOOKS_TOPIC)]))
    if language == "zh-CN" and item.get("book") and BOOKS_TOPIC in topic_groups:
        topics.append(BOOKS_TOPIC)
    category = next((row for row in config["groups"] if not row.get("topic")
                     and row["category"] == item["category"]), None)
    useful_tags = [tag for tag in tags if _normalized(tag) not in GENERIC_TAGS]
    if matches:
        main_term = matches[0]["keywordsEn"][0] if language == "en" else matches[0]["primaryKeyword"]
    elif useful_tags:
        main_term = useful_tags[0]
    elif category:
        main_term = category["keywordsEn"][0] if language == "en" else category["primaryKeyword"]
    else:
        main_term = title
    primary = _text(seo.get("primaryKeyword")) or main_term
    secondary = list(dict.fromkeys(
        _text(term) for term in seo.get("secondaryKeywords", useful_tags)
        if _normalized(_text(term)) != _normalized(primary)
    ))[:5]
    brand = config["brand"]["english" if language == "en" else "chinese"]
    return {
        "slug": slug,
        "primaryKeyword": primary,
        "secondaryKeywords": secondary,
        "searchIntent": _intent(item, matches, _text(seo.get("searchIntent"))),
        "seoTitle": _text(seo.get("seoTitle")) or f"{title} | {brand}",
        "seoDescription": _text(seo.get("seoDescription")) or _description(summary),
        "topics": topics,
        "canonicalUrl": canonical_url,
        "author": author,
        "datePublished": published,
        "dateModified": date_modified,
        "sourceLinks": _source_links(item, source_links),
        "language": language,
    }
