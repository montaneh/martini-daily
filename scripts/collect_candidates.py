#!/usr/bin/env python3
"""Collect, pre-deduplicate, and score daily candidates from SOURCES, Grok/X, and GPT briefs."""

import argparse
import email.utils
import json
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from archive_store import DATABASE, connect
from import_editions import url_key

PROJECT = Path(__file__).resolve().parents[1]
REGISTRY = PROJECT / "sources" / "registry.json"
SEO_KEYWORDS = PROJECT / "seo-keywords.json"
INBOX_DIR = PROJECT / "sources" / "inbox"

LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
NUMBERED_ITEM_RE = re.compile(r"^\s*(?:\d+\.|-|\*)\s+\*\*(.+?)\*\*[：:]\s*(.+)$")
SOCIAL_HOSTS = frozenset({"x.com", "twitter.com", "mobile.twitter.com", "t.co"})
CATEGORIES = (
    "emerging-tech",
    "brain-cognition",
    "music-tech",
    "fashion-art",
    "yoga-science",
    "ai-thinker-watch",
    "daily-books",
)

EXTRA_CATEGORY_TERMS = {
    "emerging-tech": ("openai", "deepmind", "meta", "机器人", "智能眼镜", "硬件", "芯片", "模型", "agent", "codex", "gemini", "robot"),
    "brain-cognition": ("fmri", "eeg", "大脑", "神经", "心理健康", "认知", "记忆", "脑电", "第三拇指", "neuro", "brain", "cognitive"),
    "music-tech": ("音乐", "乐理", "乐器", "合成器", "音效", "配乐", "音频", "器乐", "midi", "synth", "audio", "ableton", "fl studio"),
    "fashion-art": ("艺术", "展览", "时尚", "博物馆", "雕塑", "插画", "设计", "museum", "exhibition", "fashion", "art"),
    "yoga-science": ("瑜伽", "呼吸", "冥想", "调息", "身体觉察", "内感受", "yoga", "pranayama", "somatic", "breath"),
    "ai-thinker-watch": ("agi", "虚无主义", "自主权", "拒绝 ai", "ai 生成", "思想", "观点", "伦理", "bain", "survey", "governance"),
    "daily-books": ("书单", "新书", "出版", "isbn", "阅读", "book", "publisher"),
}


def load_archived_url_keys(database):
    if not database.is_file():
        return set()
    keys = set()
    with connect(database, "ro") as db:
        for row in db.execute("SELECT payload FROM articles"):
            article = json.loads(row[0])
            url = article.get("url")
            if isinstance(url, str) and url.startswith("https://"):
                try:
                    keys.add(url_key(url))
                except ValueError:
                    continue
    return keys


def load_keyword_rules(path):
    if not path.is_file():
        return {}, {}
    data = json.loads(path.read_text(encoding="utf-8"))
    cat_terms = {cat: set(EXTRA_CATEGORY_TERMS.get(cat, ())) for cat in CATEGORIES}
    topic_terms = {}
    for group in data.get("groups", []):
        cat = group.get("category")
        terms = []
        for field in ("primaryKeyword",):
            if group.get(field):
                terms.append(group[field])
        for field in ("synonyms", "keywordsZh", "keywordsEn", "matchTerms"):
            terms.extend(group.get(field, []))
        normalized = {term.strip().casefold() for term in terms if isinstance(term, str) and term.strip()}
        if cat in cat_terms:
            cat_terms[cat].update(normalized)
        if group.get("topic"):
            topic_terms[group["topic"]] = normalized
    return cat_terms, topic_terms


def classify_candidate(title, summary, hint_categories, cat_terms, topic_terms):
    haystack = f"{title} {summary}".casefold()
    scores = {cat: 0 for cat in CATEGORIES}
    for cat in hint_categories or ():
        if cat in scores:
            scores[cat] += 3
    for cat, terms in cat_terms.items():
        for term in terms:
            if len(term) >= 2 and term in haystack:
                scores[cat] += 2 if len(term) >= 4 else 1
    best_category = max(CATEGORIES, key=lambda cat: scores[cat])
    best_score = scores[best_category]
    if best_score == 0:
        best_category = "emerging-tech"
    matched_topics = [
        topic for topic, terms in topic_terms.items()
        if any(len(term) >= 2 and term in haystack for term in terms)
    ]
    return best_category, best_score, sorted(matched_topics)


def clean_url(url):
    if not url or not url.startswith(("https://", "http://")):
        return url
    parts = urlsplit(url)
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith("utm_")]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))


def is_social_url(url):
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    return host in SOCIAL_HOSTS


def safe_slug(text, fallback="item"):
    ascii_part = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(ascii_part) >= 4:
        return ascii_part[:40].strip("-")
    # Fall back to stable short hash-like slug for pure Chinese titles
    digits = sum((index + 1) * ord(ch) for index, ch in enumerate(text)) % 1000000
    return f"{fallback}-{digits:06d}"


def parse_markdown_brief(path, channel, day, *, include_ideas=False):
    if not path.is_file():
        return []
    candidates = []
    section = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        match = NUMBERED_ITEM_RE.match(line)
        if not match:
            continue
        title = match.group(1).strip()
        body = match.group(2).strip()
        links = LINK_RE.findall(body)
        if not links and not include_ideas and ("商机" in section or "机会" in section):
            continue
        clean_summary = LINK_RE.sub("", body).replace("｜", " ").strip(" .。|")
        primary_url = links[0][1] if links else ""
        extra_urls = [url for _, url in links[1:]]
        candidates.append({
            "title": title,
            "summary": clean_summary,
            "url": primary_url,
            "extraUrls": extra_urls,
            "channel": channel,
            "briefSection": section,
            "sourceName": f"{channel} ({section})" if section else channel,
            "hintCategories": [],
            "publishedAt": day,
            "discoveredFrom": str(path.relative_to(PROJECT)) if path.is_relative_to(PROJECT) else str(path),
        })
    return candidates


def parse_json_brief(path, channel, day):
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("items") or raw.get("candidates") or []
    candidates = []
    for item in items:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        hints = item.get("categories") or ([item["category"]] if item.get("category") else [])
        candidates.append({
            "title": str(item["title"]).strip(),
            "summary": str(item.get("summary") or item.get("whyRead") or "").strip(),
            "url": str(item.get("url") or "").strip(),
            "extraUrls": list(item.get("extraUrls") or []),
            "channel": channel,
            "briefSection": str(item.get("section") or ""),
            "sourceName": str(item.get("source") or channel),
            "hintCategories": [c for c in hints if c in CATEGORIES],
            "publishedAt": item.get("publishedAt") or day,
            "discoveredFrom": str(path.relative_to(PROJECT)) if path.is_relative_to(PROJECT) else str(path),
        })
    return candidates


def parse_feed_timestamp(text):
    if not text:
        return None
    text = text.strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def fetch_single_feed(source_entry, cutoff, timeout=10):
    feed_url = source_entry.get("feedUrl")
    if not feed_url:
        return [], None
    req = urllib.request.Request(feed_url, headers={"User-Agent": "MontaneDAILY-Collector/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read()
        root = ET.fromstring(payload)
    except (OSError, urllib.error.URLError, ET.ParseError, ValueError) as exc:
        return [], {"source": source_entry["name"], "feedUrl": feed_url, "error": str(exc)}

    results = []
    # Support RSS 2.0 (<item>) and Atom (<entry>)
    items = root.findall(".//item")
    is_atom = False
    if not items:
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        is_atom = True

    for node in items[:15]:
        if is_atom:
            ns = "{http://www.w3.org/2005/Atom}"
            title = (node.findtext(f"{ns}title") or "").strip()
            link_el = node.find(f"{ns}link[@rel='alternate']") or node.find(f"{ns}link")
            link = (link_el.get("href") if link_el is not None else "") or ""
            summary = (node.findtext(f"{ns}summary") or node.findtext(f"{ns}content") or "").strip()
            stamp = parse_feed_timestamp(node.findtext(f"{ns}published") or node.findtext(f"{ns}updated"))
        else:
            title = (node.findtext("title") or "").strip()
            link = (node.findtext("link") or "").strip()
            summary = (node.findtext("description") or "").strip()
            stamp = parse_feed_timestamp(node.findtext("pubDate"))

        if not title or not link.startswith("https://"):
            continue
        if stamp and stamp < cutoff:
            continue
        clean_summary = re.sub(r"<[^>]+>", " ", summary)
        clean_summary = re.sub(r"\s+", " ", clean_summary).strip()[:400]
        results.append({
            "title": title,
            "summary": clean_summary,
            "url": link,
            "extraUrls": [],
            "channel": "sources-rss",
            "briefSection": "",
            "sourceName": source_entry["name"],
            "hintCategories": source_entry.get("categories", []),
            "publishedAt": stamp.date().isoformat() if stamp else None,
            "discoveredFrom": feed_url,
        })
    return results, None


def resolve_x_oembed(status_url, timeout=8):
    """Fetch public tweet text & author via login-free X oEmbed endpoint when x.com returns 403."""
    if not is_social_url(status_url):
        return None
    endpoint = "https://publish.twitter.com/oembed?" + urlencode({"url": status_url, "omit_script": "true"})
    req = urllib.request.Request(endpoint, headers={"User-Agent": "MontaneDAILY-Collector/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError):
        return None
    raw_html = str(data.get("html") or "")
    external_links = [
        href for href in re.findall(r'href="(https?://[^"]+)"', raw_html)
        if not is_social_url(href) and "twitter.com" not in href and "pic.twitter.com" not in href
    ]
    plain_text = re.sub(r"<[^>]+>", " ", raw_html)
    plain_text = re.sub(r"\s+", " ", plain_text).strip()
    return {
        "authorName": str(data.get("author_name") or "").strip(),
        "authorUrl": str(data.get("author_url") or "").strip(),
        "text": plain_text[:600],
        "externalLinks": external_links,
    }


def collect_rss_candidates(registry_path, cutoff, max_workers=6):
    if not registry_path.is_file():
        return [], []
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    rss_sources = [s for s in registry.get("sources", []) if s.get("status") == "active" and s.get("feedUrl")]
    candidates = []
    errors = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        for items, error in pool.map(lambda src: fetch_single_feed(src, cutoff), rss_sources):
            candidates.extend(items)
            if error:
                errors.append(error)
    return candidates, errors


def build_candidate_pool(project, day, *, database=None, fetch_feeds=False, resolve_x=False, include_ideas=False, max_age_hours=72):
    database = database or (project / "storage" / "archive.sqlite3")
    archived_keys = load_archived_url_keys(database)
    cat_terms, topic_terms = load_keyword_rules(project / "seo-keywords.json")

    raw = []
    feed_errors = []

    # 1. Existing X / Grok brief pushed by Cursor Agent
    raw.extend(parse_markdown_brief(project / "sources" / "x-briefs" / f"{day}.md", "x-brief", day, include_ideas=include_ideas))

    # 2. Dedicated GrokBot drop-in (optional JSON or Markdown)
    raw.extend(parse_json_brief(project / "sources" / "grok-briefs" / f"{day}.json", "grok-bot", day))
    raw.extend(parse_markdown_brief(project / "sources" / "grok-briefs" / f"{day}.md", "grok-bot", day, include_ideas=include_ideas))

    # 3. Dedicated GPT daily recommendation drop-in (optional JSON or Markdown)
    raw.extend(parse_json_brief(project / "sources" / "gpt-briefs" / f"{day}.json", "gpt-daily", day))
    raw.extend(parse_markdown_brief(project / "sources" / "gpt-briefs" / f"{day}.md", "gpt-daily", day, include_ideas=include_ideas))

    # 4. Live RSS/Atom feeds from SOURCES registry (opt-in)
    if fetch_feeds:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        rss_items, feed_errors = collect_rss_candidates(project / "sources" / "registry.json", cutoff)
        raw.extend(rss_items)

    by_key = {}
    no_url_items = []
    skipped_archived = 0
    merged_duplicates = 0

    for item in raw:
        url = clean_url(item.get("url", ""))
        item = {**item, "url": url}
        key = None
        if url.startswith("https://"):
            try:
                key = url_key(url)
            except ValueError:
                key = None
        if key and key in archived_keys:
            skipped_archived += 1
            continue
        if key:
            if key in by_key:
                existing = by_key[key]
                if item["channel"] not in existing["channels"]:
                    existing["channels"].append(item["channel"])
                merged_duplicates += 1
                continue
            by_key[key] = {**item, "channels": [item["channel"]]}
        else:
            no_url_items.append({**item, "channels": [item["channel"]]})

    ordered_items = [*by_key.values(), *no_url_items]
    x_resolved = {}
    if resolve_x:
        social_urls = [item["url"] for item in ordered_items if item.get("url") and is_social_url(item["url"])]
        if social_urls:
            with ThreadPoolExecutor(max_workers=6) as pool:
                for u, info in zip(social_urls, pool.map(resolve_x_oembed, social_urls)):
                    if info:
                        x_resolved[u] = info

    enriched = []
    used_ids = set()
    for index, item in enumerate(ordered_items, start=1):
        category, score, topics = classify_candidate(
            item["title"], item["summary"], item.get("hintCategories"), cat_terms, topic_terms
        )
        # Boost candidates surfaced by multiple channels
        score += (len(item["channels"]) - 1) * 3
        oembed = x_resolved.get(item["url"])
        extra_urls = list(item.get("extraUrls", []))
        if oembed:
            for ext in oembed.get("externalLinks", []):
                if ext not in extra_urls:
                    extra_urls.append(ext)
        needs_primary = not item["url"] or (is_social_url(item["url"]) and not oembed)
        base_id = safe_slug(item["title"], fallback=f"cand-{day.replace('-', '')}-{index}")
        cand_id = base_id
        suffix = 2
        while cand_id in used_ids:
            cand_id = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(cand_id)

        source_label = (oembed.get("authorName") if oembed and oembed.get("authorName") else "") or item["sourceName"]
        row_out = {
            "id": cand_id,
            "title": item["title"],
            "summary": item["summary"],
            "url": item["url"],
            "extraUrls": extra_urls,
            "source": source_label,
            "channels": item["channels"],
            "briefSection": item.get("briefSection", ""),
            "suggestedCategory": category,
            "matchedTopics": topics,
            "relevanceScore": score,
            "publishedAt": item.get("publishedAt"),
            "needsPrimaryVerification": needs_primary,
            "discoveredFrom": item["discoveredFrom"],
            "editionSkeleton": {
                "id": cand_id,
                "issueDate": day,
                "category": category,
                "topic": "",
                "title": item["title"],
                "summary": item["summary"],
                "whyRead": "",
                "source": source_label,
                "sourceType": "官方社媒帖" if oembed else ("社媒线索（待核验原文）" if needs_primary else "官方发布"),
                "evidence": "官方社媒帖" if oembed else ("待核验" if needs_primary else "原始发布"),
                "url": item["url"],
                "tags": topics[:4],
                "image": {
                    "src": "",
                    "alt": "",
                    "credit": "",
                    "page": item["url"],
                    "license": "",
                },
            },
        }
        if oembed:
            row_out["xOembed"] = oembed
        enriched.append(row_out)

    enriched.sort(key=lambda row: (-row["relevanceScore"], row["needsPrimaryVerification"], row["title"]))

    by_channel = {}
    by_category = {}
    for row in enriched:
        for ch in row["channels"]:
            by_channel[ch] = by_channel.get(ch, 0) + 1
        cat = row["suggestedCategory"]
        by_category[cat] = by_category.get(cat, 0) + 1

    return {
        "schemaVersion": 1,
        "date": day,
        "generatedAt": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds"),
        "stats": {
            "rawTotal": len(raw),
            "kept": len(enriched),
            "skippedAlreadyArchived": skipped_archived,
            "mergedIntraDayDuplicates": merged_duplicates,
            "needsPrimaryVerification": sum(1 for row in enriched if row["needsPrimaryVerification"]),
            "byChannel": by_channel,
            "byCategory": by_category,
            "feedErrors": len(feed_errors),
        },
        "feedErrors": feed_errors,
        "candidates": enriched,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    parser.add_argument("--date", default=today, help="Target edition date (YYYY-MM-DD, Asia/Shanghai)")
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--database", type=Path, default=DATABASE)
    parser.add_argument("--fetch-feeds", action="store_true", help="Also fetch live RSS/Atom feeds from sources/registry.json")
    parser.add_argument("--resolve-x", action="store_true", help="Enrich X/Twitter URLs via login-free public oEmbed endpoint")
    parser.add_argument("--include-ideas", action="store_true", help="Include URL-less commentary/opportunity items from briefs")
    parser.add_argument("--max-age-hours", type=int, default=72, help="Lookback window for RSS/Atom items")
    parser.add_argument("--out", type=Path, help="Output JSON path (default: sources/inbox/<date>.json)")
    args = parser.parse_args()

    pool = build_candidate_pool(
        args.project,
        args.date,
        database=args.database,
        fetch_feeds=args.fetch_feeds,
        resolve_x=args.resolve_x,
        include_ideas=args.include_ideas,
        max_age_hours=args.max_age_hours,
    )
    out_path = args.out or (args.project / "sources" / "inbox" / f"{args.date}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(pool, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stats = pool["stats"]
    print(
        f"Collected {stats['kept']} candidates for {args.date} "
        f"(raw={stats['rawTotal']}, archived_skipped={stats['skippedAlreadyArchived']}, "
        f"merged={stats['mergedIntraDayDuplicates']}, needs_primary={stats['needsPrimaryVerification']}) -> {out_path}"
    )


if __name__ == "__main__":
    main()
