"""Dated supplements, outside the article count and the translation dictionaries."""
import json
import re

FIELDS = {"title", "author", "quote"}
UNSAFE = re.compile(r"@|://|www\.|<|>|[\x00-\x1f]|unsubscribe|mailto:|\b[\w.-]+\.(?:com|io|org|net)\b", re.I)


def quote_key(row):
    return " ".join(row["quote"].casefold().split())


def valid(row):
    return (isinstance(row, dict) and FIELDS <= row.keys() <= FIELDS | {"mark"}
            and all(isinstance(v, str) and v.strip() and not UNSAFE.search(v) for v in row.values())
            and row.get("mark", "") in row["quote"])


def select_highlights(batches, previous, start, stop):
    """Private preparation only. Input is (receipt time, extracted fields), never raw mail."""
    seen = {quote_key(row) for row in previous}
    selected = []
    for timestamp, rows in sorted(batches, key=lambda pair: pair[0]):
        if start <= timestamp < stop:
            for row in rows:
                if valid(row) and quote_key(row) not in seen:
                    seen.add(quote_key(row))
                    selected.append(row)
    return selected


def collect_highlights(directory, book_days):
    """Validate frozen material exactly. Never silently trim an approved selection."""
    result = {}
    seen = set()
    for day in sorted(book_days):
        edition = directory / f"{day}.json"
        if not edition.is_file():
            continue
        document = json.loads(edition.read_bytes())
        rows = document.get("montaneRead", [])
        # The inaugural supplement was approved separately after this issue closed.
        inaugural = directory / "highlights" / "2026-12-21.json"
        if day == inaugural.stem and inaugural.is_file():
            if "montaneRead" in document:
                raise ValueError(f"Two sets of highlights for {day}")
            rows = json.loads(inaugural.read_bytes())
        if not isinstance(rows, list) or document["issue"]["date"] != day:
            raise ValueError(f"Invalid highlights edition {day}")
        for i, row in enumerate(rows, 1):
            if not valid(row) or quote_key(row) in seen:
                raise ValueError(f"Invalid or repeated highlight {i} on {day}")
            seen.add(quote_key(row))
        if rows:
            result[day] = {"montaneRead": rows}
    return result
