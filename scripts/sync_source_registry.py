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

CATEGORY_LABELS = {
    "emerging-tech": "新兴科技",
    "brain-cognition": "脑认知科学",
    "music-tech": "音乐科技与乐器",
    "fashion-art": "时尚与艺术品",
    "yoga-science": "瑜伽",
    "ai-thinker-watch": "AI Thinker Watch",
    "daily-books": "每日书籍推荐",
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
    "spectrum.ieee.org": "https://spectrum.ieee.org/feeds/feed.rss",
    "blogs.nvidia.com": "https://blogs.nvidia.com/feed/",
    "arxiv.org": "https://rss.arxiv.org/rss/cs.HC",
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


def clean_cell(value):
    return re.sub(r"\s+", " ", str(value or "").replace("|", "｜")).strip()


def format_category_label(raw_categories):
    if isinstance(raw_categories, str):
        parts = [p.strip() for p in re.split(r"[、,，/]+", raw_categories) if p.strip()]
    elif isinstance(raw_categories, list):
        parts = [str(p).strip() for p in raw_categories if str(p).strip()]
    else:
        parts = []
    labels = []
    for part in parts:
        label = CATEGORY_LABELS.get(part, part if part in CATEGORY_MAP else CATEGORY_LABELS.get(CATEGORY_MAP.get(part, ""), part))
        if label and label not in labels:
            labels.append(label)
    return "、".join(labels) or "新兴科技"


def normalize_source_url(url):
    parsed = urlsplit(str(url or "").strip())
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        return ""
    return f"{parsed.netloc.lower().removeprefix('www.')}{parsed.path.rstrip('/')}"


def apply_pending_sources(pending_path, sources_md_path=SOURCES_MD, day=None):
    """Append qualified pending sources or approved proposals into SOURCES.md idempotently."""
    if not pending_path.is_file():
        return 0
    payload = json.loads(pending_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        items = [p for p in payload.get("proposals", []) if p.get("status") in (None, "approved", "qualified", "pending-review")]
    elif isinstance(payload, list):
        items = payload
    else:
        return 0
    if not items:
        return 0

    doc = sources_md_path.read_text(encoding="utf-8")
    existing_keys = {normalize_source_url(u) for _, u in LINK_RE.findall(doc)} - {""}
    default_day = day or datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()

    new_rows = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("decision") and item["decision"] != "qualified":
            continue
        name = clean_cell(item.get("name"))
        entry = str(item.get("entry") or item.get("url") or "").strip()
        key = normalize_source_url(entry)
        if not name or not key or key in existing_keys:
            continue
        category_cell = format_category_label(item.get("categories") or item.get("category"))
        reason = clean_cell(item.get("reason"))
        if not reason:
            continue
        works = item.get("works") or item.get("representatives") or []
        work_cells = []
        for work in works[:2]:
            if not isinstance(work, dict):
                continue
            w_url = str(work.get("url") or "").strip()
            if not w_url.startswith(("https://", "http://")):
                continue
            w_title = clean_cell(work.get("title") or work.get("id") or "代表作")
            w_date = clean_cell(work.get("publishedAt") or work.get("date") or "")
            work_cells.append(f"[{w_title}]({w_url})" + (f"，{w_date}" if w_date else ""))
        work_text = "；".join(work_cells) if work_cells else f"[{name}]({entry})"
        verified_at = clean_cell(item.get("verifiedAt") or item.get("proposedAt") or default_day)[:10]
        new_rows.append(f"| {category_cell} | [{name}]({entry}) | {reason} | {work_text} | {verified_at} |")
        existing_keys.add(key)

    if not new_rows:
        return 0

    section_header = "## 持续关注的来源"
    if section_header not in doc:
        raise ValueError("Missing '## 持续关注的来源' section in SOURCES.md")
    head, sep, tail = doc.partition(section_header)
    next_sec = re.search(r"\n##\s+", tail)
    if next_sec:
        pos = next_sec.start()
        updated = head + sep + tail[:pos].rstrip() + "\n" + "\n".join(new_rows) + "\n" + tail[pos:]
    else:
        updated = doc.rstrip() + "\n" + "\n".join(new_rows) + "\n"
    sources_md_path.write_text(updated, encoding="utf-8")
    return len(new_rows)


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

    apply_cmd = sub.add_parser("apply", help="Merge qualified sources from sources-pending.json into SOURCES.md")
    apply_cmd.add_argument("--from", dest="pending_file", type=Path, required=True)
    apply_cmd.add_argument("--sources", type=Path, default=SOURCES_MD)
    apply_cmd.add_argument("--date", help="Verification date (YYYY-MM-DD)")
    apply_cmd.add_argument("--sync-registry", action="store_true", help="Also regenerate sources/registry.json")
    apply_cmd.add_argument("--registry-out", type=Path, default=REGISTRY)

    args = parser.parse_args()
    if args.command == "propose":
        added = propose_source(args.out, args.name, args.url, args.category, args.reason, args.feed_url)
        print("Added source proposal." if added else "Source URL already in proposals.")
        return

    if args.command == "apply":
        count = apply_pending_sources(args.pending_file, args.sources, day=args.date)
        print(f"Applied {count} new sources into {args.sources}")
        if args.sync_registry and count > 0:
            registry = parse_sources_markdown(args.sources)
            args.registry_out.parent.mkdir(parents=True, exist_ok=True)
            args.registry_out.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"Synced {registry['sourceCount']} sources to {args.registry_out}")
        return

    sources_path = getattr(args, "sources", SOURCES_MD)
    out_path = getattr(args, "out", REGISTRY)
    registry = parse_sources_markdown(sources_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Synced {registry['sourceCount']} sources ({registry['rssEnabledCount']} RSS-enabled) to {out_path}")


if __name__ == "__main__":
    main()
