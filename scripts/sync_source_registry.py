#!/usr/bin/env python3
"""Sync structured source metadata from SOURCES.md into sources/registry.json."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

PROJECT = Path(__file__).resolve().parents[1]
SOURCES_MD = PROJECT / "SOURCES.md"
REGISTRY = PROJECT / "sources" / "registry.json"
PROPOSALS = PROJECT / "sources" / "registry-proposals.json"

CATEGORY_MAP = {
    "新兴科技": "emerging-tech",
    "脑认知科学": "brain-cognition",
    "音乐科技与乐器": "music-tech",
    "时尚与艺术品": "fashion-art",
    "时尚文化与艺术品": "fashion-art",
    "瑜伽": "yoga-science",
    "瑜伽 · 科学": "yoga-science",
    "瑜伽 · 商业": "yoga-science",
    "瑜伽 · 哲学": "yoga-science",
    "AI Thinker Watch": "ai-thinker-watch",
    "每日书籍推荐": "daily-books",
}

KNOWN_FEEDS = {
    "www.a16z.news": "https://www.a16z.news/feed",
    "blog.arduino.cc": "https://blog.arduino.cc/feed/",
    "www.thetransmitter.org": "https://www.thetransmitter.org/feed/",
    "cdm.link": "https://cdm.link/feed/",
    "neural.it": "https://neural.it/feed/",
    "musically.com": "https://musically.com/feed/",
    "www.designboom.com": "https://www.designboom.com/feed/",
    "www.synthtopia.com": "https://www.synthtopia.com/feed/",
    "www.nature.com": "https://www.nature.com/neuro.rss",
    "thecreativeindependent.com": "https://thecreativeindependent.com/feed.xml",
    "journals.plos.org": "https://journals.plos.org/ploscompbiol/feed/atom",
}

LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def slugify(value):
    text = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return text or "source"


def parse_categories(cell):
    categories = []
    for part in re.split(r"[、,，/]+", cell.strip()):
        part = part.strip()
        if part in CATEGORY_MAP:
            cat = CATEGORY_MAP[part]
            if cat not in categories:
                categories.append(cat)
    return categories


def infer_feed(url):
    parsed = urlsplit(url)
    host = parsed.netloc.lower()
    if parsed.path.endswith((".rss", ".xml", ".atom", "/feed", "/feed/")):
        return url, "rss"
    if host in ("www.youtube.com", "youtube.com"):
        return None, "youtube"
    if host in KNOWN_FEEDS:
        return KNOWN_FEEDS[host], "rss"
    return None, "web"


def parse_sources_markdown(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    entries = []
    seen_urls = set()
    section = ""

    def add_entry(name, url, categories, reason="", verified_at=None, origin="curated-table"):
        if url in seen_urls:
            return
        seen_urls.add(url)
        feed_url, fetch_mode = infer_feed(url)
        entries.append({
            "id": slugify(name),
            "name": name.strip(),
            "url": url,
            "categories": categories,
            "fetchMode": fetch_mode,
            "feedUrl": feed_url,
            "reason": reason.strip(),
            "verifiedAt": verified_at,
            "origin": origin,
            "status": "active",
        })

    for line in lines:
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if line.startswith("### "):
            section = line[4:].strip()
            continue

        # Curated sources table under "持续关注的来源"
        if section == "持续关注的来源" and line.startswith("|") and not line.startswith("| 栏目") and not line.startswith("| ---"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 5:
                categories = parse_categories(cells[0])
                links = LINK_RE.findall(cells[1])
                if links:
                    name, url = links[0]
                    date_match = DATE_RE.search(cells[4])
                    add_entry(
                        name=name,
                        url=url,
                        categories=categories,
                        reason=cells[2],
                        verified_at=date_match.group(0) if date_match else None,
                        origin="curated-table",
                    )

        # Explicit RSS/Atom examples under "首查原始发布"
        elif section == "首查原始发布":
            for label, url in LINK_RE.findall(line):
                if any(token in url for token in (".rss", ".atom", "/feed")):
                    add_entry(
                        name=label,
                        url=url,
                        categories=["emerging-tech", "brain-cognition", "music-tech"],
                        reason="SOURCES.md 首查原始发布显式列出的官方订阅源",
                        origin="explicit-feed",
                    )

        # Podcast bullet list under "播客选题"
        elif section == "播客选题" and line.startswith("- **"):
            cat_match = re.match(r"^- \*\*([^*]+)\*\*", line)
            categories = parse_categories(cat_match.group(1)) if cat_match else []
            for label, url in LINK_RE.findall(line):
                add_entry(
                    name=label,
                    url=url,
                    categories=categories,
                    reason="播客持续追踪来源",
                    origin="podcast-list",
                )

    # Deduplicate IDs deterministically
    used_ids = {}
    for entry in entries:
        base = entry["id"]
        count = used_ids.get(base, 0) + 1
        used_ids[base] = count
        if count > 1:
            entry["id"] = f"{base}-{count}"

    return {
        "schemaVersion": 1,
        "generatedFrom": "SOURCES.md",
        "sourceCount": len(entries),
        "rssEnabledCount": sum(1 for item in entries if item["feedUrl"]),
        "sources": entries,
    }


def propose_source(proposals_path, name, url, categories, reason, feed_url=None):
    if proposals_path.is_file():
        data = json.loads(proposals_path.read_text(encoding="utf-8"))
    else:
        data = {"schemaVersion": 1, "proposals": []}
    proposals = data.setdefault("proposals", [])
    if any(item["url"] == url for item in proposals):
        return False
    inferred_feed, mode = infer_feed(feed_url or url)
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    proposals.append({
        "id": slugify(name),
        "name": name.strip(),
        "url": url,
        "categories": categories,
        "fetchMode": mode,
        "feedUrl": feed_url or inferred_feed,
        "reason": reason.strip(),
        "proposedAt": today,
        "status": "pending-review",
    })
    proposals_path.parent.mkdir(parents=True, exist_ok=True)
    proposals_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")

    sync_cmd = sub.add_parser("sync", help="Parse SOURCES.md into sources/registry.json")
    sync_cmd.add_argument("--sources", type=Path, default=SOURCES_MD)
    sync_cmd.add_argument("--out", type=Path, default=REGISTRY)

    prop_cmd = sub.add_parser("propose", help="Record a newly discovered source for review")
    prop_cmd.add_argument("--name", required=True)
    prop_cmd.add_argument("--url", required=True)
    prop_cmd.add_argument("--category", action="append", required=True)
    prop_cmd.add_argument("--reason", required=True)
    prop_cmd.add_argument("--feed-url")
    prop_cmd.add_argument("--out", type=Path, default=PROPOSALS)

    args = parser.parse_args()
    if args.command == "propose":
        added = propose_source(args.out, args.name, args.url, args.category, args.reason, args.feed_url)
        print("Added source proposal." if added else "Source URL already in proposals.")
        return

    sources_path = getattr(args, "sources", SOURCES_MD)
    out_path = getattr(args, "out", REGISTRY)
    registry = parse_sources_markdown(sources_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Synced {registry['sourceCount']} sources ({registry['rssEnabledCount']} RSS-enabled) to {out_path}")


if __name__ == "__main__":
    main()
