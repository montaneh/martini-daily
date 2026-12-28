"""Load and validate the 离钳近 / Money Grip opportunity column."""

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

COLUMN_ID = "opportunities"
COLUMN_NAME = "离钳近"
COLUMN_ENGLISH = "Money Grip"
COLUMN_DIR = Path("columns") / COLUMN_ID
DATE_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")
ITEM_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def _external(value):
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    return parsed.scheme in ("https", "http") and bool(parsed.hostname) and parsed.username is None


def _text(value, field, item_id):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{item_id}: {field} must be a nonempty string")
    return value


def _rich(value, field, item_id):
    if isinstance(value, str):
        return _text(value, field, item_id)
    if not isinstance(value, list) or not value:
        raise ValueError(f"{item_id}: {field} must be a string or a nonempty list of text and links")
    parts = []
    for part in value:
        if isinstance(part, str):
            if not part:
                raise ValueError(f"{item_id}: {field} contains an empty text part")
            parts.append(part)
            continue
        if not (isinstance(part, dict) and set(part) == {"text", "url"}
                and isinstance(part.get("text"), str) and part["text"].strip()
                and _external(part.get("url"))):
            raise ValueError(f"{item_id}: {field} link parts need text and an http(s) url")
        parts.append({"text": part["text"], "url": part["url"]})
    return parts


def rich_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return "".join(part if isinstance(part, str) else part["text"] for part in value)


def _links(value, item_id):
    if value is None:
        return []
    if not isinstance(value, list) or not value:
        raise ValueError(f"{item_id}: links must be a nonempty list")
    links = []
    seen = set()
    for row in value:
        if not (isinstance(row, dict) and isinstance(row.get("label"), str) and row["label"].strip()
                and _external(row.get("url"))):
            raise ValueError(f"{item_id}: each link needs a label and an http(s) url")
        if row["url"] in seen:
            raise ValueError(f"{item_id}: duplicate link {row['url']}")
        seen.add(row["url"])
        links.append({"label": row["label"], "url": row["url"]})
    return links


def _tags(value, item_id):
    if value is None:
        return []
    if not (isinstance(value, list) and value and all(isinstance(tag, str) and tag.strip() for tag in value)
            and len(set(value)) == len(value)):
        raise ValueError(f"{item_id}: tags must be unique nonempty strings")
    return list(value)


def validate_item(item, day):
    if not isinstance(item, dict):
        raise ValueError(f"{day}: each opportunity must be an object")
    item_id = item.get("id")
    if not isinstance(item_id, str) or not ITEM_ID.fullmatch(item_id):
        raise ValueError(f"{day}: invalid opportunity id {item_id!r}")
    record = {
        "id": item_id,
        "title": _text(item.get("title"), "title", item_id),
        "summary": _text(item.get("summary"), "summary", item_id),
        "issueDate": day,
    }
    if "whyClose" in item:
        record["whyClose"] = _rich(item["whyClose"], "whyClose", item_id)
    if "howToEnter" in item:
        record["howToEnter"] = _rich(item["howToEnter"], "howToEnter", item_id)
    if "source" in item:
        record["source"] = _text(item["source"], "source", item_id)
    if "url" in item:
        if not _external(item["url"]):
            raise ValueError(f"{item_id}: url must be an http(s) address")
        record["url"] = item["url"]
    if "source" in record and "url" not in record:
        raise ValueError(f"{item_id}: a named source needs a url")
    if "topic" in item:
        record["topic"] = _text(item["topic"], "topic", item_id)
    if "evidence" in item:
        record["evidence"] = _text(item["evidence"], "evidence", item_id)
    record["tags"] = _tags(item.get("tags"), item_id)
    record["links"] = _links(item.get("links"), item_id)
    extra = set(item) - {"id", "title", "summary", "whyClose", "howToEnter", "source", "url",
                         "topic", "evidence", "tags", "links"}
    if extra:
        raise ValueError(f"{item_id}: unexpected fields {sorted(extra)}")
    return record


def load_opportunities(source):
    folder = Path(source) / COLUMN_DIR
    if not folder.is_dir():
        return []
    issues = []
    seen_ids = set()
    for path in sorted(folder.iterdir()):
        if path.name.startswith("."):
            continue
        if not path.is_file() or not DATE_FILE.fullmatch(path.name):
            raise ValueError(f"Unexpected opportunities file {path.name}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or set(payload) - {"date", "note", "items"}:
            raise ValueError(f"{path.name}: opportunity issue must be an object with date and items")
        day = payload.get("date")
        if day != path.stem:
            raise ValueError(f"{path.name}: date must match the filename")
        items = payload.get("items")
        if not isinstance(items, list) or not items:
            raise ValueError(f"{path.name}: items must be a nonempty list")
        records = [validate_item(item, day) for item in items]
        for record in records:
            if record["id"] in seen_ids:
                raise ValueError(f"Duplicate opportunity id {record['id']}")
            seen_ids.add(record["id"])
        note = payload.get("note", "")
        if note and (not isinstance(note, str) or not note.strip()):
            raise ValueError(f"{path.name}: note must be a nonempty string")
        issues.append({"date": day, "note": note.strip() if isinstance(note, str) else "", "items": records})
    issues.sort(key=lambda issue: issue["date"], reverse=True)
    for index, issue in enumerate(issues):
        issue["number"] = f"{len(issues) - index:03d}"
        issue["count"] = len(issue["items"])
    return issues
