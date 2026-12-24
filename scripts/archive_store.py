#!/usr/bin/env python3
"""Maintain the SQLite archive and build the static assets used by the site."""

import argparse
import json
import os
import re
import sqlite3
import sys
import unicodedata
from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo


PROJECT = Path(__file__).resolve().parents[1]
DATABASE = PROJECT / "storage" / "archive.sqlite3"
MAX_ISSUE_ARTICLES = 100
DAILY_BOOKS = {"id": "daily-books", "name": "每日书籍推荐", "short": "BOOKS"}
YOGA_CATEGORY = "yoga-science"
SOMAFLOW_FIRST_ISSUE = "2026-12-10"
SOMAFLOW_TOPICS = {"practice": "练习", "market": "商业"}
SOMAFLOW_FOCUSES = {
    "practice": ("呼吸", "动作衔接", "身体觉察", "注意", "练习编排"),
    "market": ("订阅课", "创作者会员", "体感交互", "设备"),
}
PRACTICE_REFLECTIONS = {
    "呼吸": "练完后，我在哪一刻注意到自己的自然呼吸？停下提示后，身体和呼吸各有什么感觉？",
    "动作衔接": "跟着音乐和自己决定时机时，我分别先注意到声音、重心，还是想赶上提示？",
    "身体觉察": "视线移开后，脚跟、前脚掌或其他接触感，哪一处最先进入我的注意？",
    "注意": "留意肩臂与留意指尖路径时，哪一轮更容易察觉动作开始？我用什么感觉判断的？",
    "练习编排": "拿掉提示后，我还记得哪个动作？身体先给了我什么线索？我最后选择继续、调整，还是停下？",
}
SCHEMA = """
CREATE TABLE site (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    payload TEXT NOT NULL
);
CREATE TABLE categories (
    id TEXT PRIMARY KEY NOT NULL,
    position INTEGER UNIQUE NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE issues (
    date TEXT PRIMARY KEY NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE articles (
    id TEXT PRIMARY KEY NOT NULL,
    issue_date TEXT NOT NULL REFERENCES issues(date) ON DELETE CASCADE,
    category TEXT NOT NULL REFERENCES categories(id),
    position INTEGER UNIQUE NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX articles_by_issue ON articles(issue_date, position);
CREATE INDEX articles_by_category ON articles(category);
"""


def json_text(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def read_document(path):
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("The input must be a JSON object.")
    return document


def string_field(record, field):
    value = record[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string.")
    return value


def iso_date(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f"Expected a date in YYYY-MM-DD format, got {value!r}.")
    return parsed


def issue_metadata(record):
    return {key: value for key, value in record.items() if key != "number"}


def issue_date(issue):
    if not isinstance(issue["note"], str):
        raise ValueError("An issue note must be a string.")
    return iso_date(string_field(issue, "date")).isoformat()


def reading_reason(article):
    book = article.get("book") or {}
    return book.get("whyRead") or article.get("whyRead")


def is_somaflow_practice(article):
    return (article.get("somaFlow") or {}).get("kind") == "practice"


def practice_reflection(article):
    if not is_somaflow_practice(article):
        return None
    practice = article["somaFlow"]
    return practice.get("reflection") or PRACTICE_REFLECTIONS[practice["focus"]]


def article_row(article, position):
    issue = iso_date(string_field(article, "issueDate")).isoformat()
    for field in ("title", "summary", "source", "sourceType", "url"):
        string_field(article, field)
    if "evidence" in article:
        string_field(article, "evidence")
    if "whyRead" in article:
        reason = string_field(article, "whyRead").strip()
        if reason in (article["title"].strip(), article["summary"].strip()):
            raise ValueError(f'{article["id"]}: whyRead must add a reason to read.')
    if article.get("publishedAt") is not None:
        iso_date(string_field(article, "publishedAt"))
    if not isinstance(article["tags"], list) or not all(isinstance(tag, str) for tag in article["tags"]):
        raise ValueError("Article tags must be an array of strings.")
    identifier = string_field(article, "id")
    category = string_field(article, "category")
    if category == DAILY_BOOKS["id"]:
        validate_daily_book(article.get("book"), identifier)
    if "somaFlow" in article:
        validate_somaflow(article)
    return (identifier, issue, category, position, json_text(article))


def validate_somaflow(article):
    identifier = article["id"]
    record = article["somaFlow"]
    if not isinstance(record, dict) or article["category"] != YOGA_CATEGORY:
        raise ValueError(f"{identifier}: SomaFlow must be an object on a yoga article.")
    kind = string_field(record, "kind")
    focus = string_field(record, "focus")
    if kind not in SOMAFLOW_TOPICS or focus not in SOMAFLOW_FOCUSES[kind]:
        raise ValueError(f"{identifier}: unknown SomaFlow kind or focus.")
    if article.get("topic") != SOMAFLOW_TOPICS[kind]:
        raise ValueError(f"{identifier}: SomaFlow {kind} belongs in the {SOMAFLOW_TOPICS[kind]} topic.")
    if kind == "practice" and "reflection" in record:
        reflection = string_field(record, "reflection").strip()
        if reflection in (article["title"].strip(), article["summary"].strip()):
            raise ValueError(f"{identifier}: Reflection must add a post-practice observation.")


def position_somaflow(day, articles):
    practices = []
    for index, article in enumerate(articles):
        if "somaFlow" in article:
            validate_somaflow(article)
            if article["somaFlow"]["kind"] == "practice":
                practices.append(index)
    if len(practices) > 1 or (articles and day >= SOMAFLOW_FIRST_ISSUE and not practices):
        raise ValueError(f"{day}: each new published issue needs exactly one SomaFlow practice.")
    if not practices:
        return articles
    start = next(index for index, article in enumerate(articles) if article["category"] == YOGA_CATEGORY)
    practice = practices[0]
    return [*articles[:start], articles[practice], *articles[start:practice], *articles[practice + 1:]]


def ensure_yoga_practice_topic(db):
    row = db.execute("SELECT payload FROM categories WHERE id = ?", (YOGA_CATEGORY,)).fetchone()
    yoga = json.loads(row["payload"])
    topics = yoga.setdefault("topics", [])
    if SOMAFLOW_TOPICS["practice"] not in topics:
        topics.insert(0, SOMAFLOW_TOPICS["practice"])
        db.execute("UPDATE categories SET payload = ? WHERE id = ?", (json_text(yoga), YOGA_CATEGORY))


def validate_daily_book(book, identifier):
    if not isinstance(book, dict):
        raise ValueError(f"{identifier} needs daily book metadata.")
    for field in ("workId", "title", "author", "edition", "publisher", "genre", "whyRead", "startHere"):
        string_field(book, field)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", book["workId"]):
        raise ValueError(f"{identifier} needs a stable, lowercase book workId.")
    for field in ("originalTitle", "isbn"):
        if field in book:
            string_field(book, field)
    if "preview" in book:
        preview = urlsplit(string_field(book, "preview"))
        if preview.scheme != "https" or not preview.hostname or preview.username is not None:
            raise ValueError(f"{identifier} needs a public HTTPS sample-reading URL.")


def book_work_keys(article):
    book = article["book"]
    if not isinstance(book, dict):
        return set()
    title = article["title"]
    quoted = re.match(r"^《([^》]+)》", title)
    if quoted:
        title = quoted[1]
    names = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", book.get("author", "")).casefold())
    author = "".join(name for name in names if len(name) > 1 or not name.isascii())
    keys = set()
    for text in (book.get("title") or title, book.get("originalTitle")):
        if text and author:
            base = unicodedata.normalize("NFKC", text).split(":", 1)[0].casefold()
            name = "".join(char for char in base if char.isalnum())
            if name:
                keys.add(("title", name, author))
    if book.get("workId"):
        keys.add(("work", book["workId"]))
    if book.get("isbn"):
        keys.add(("isbn", re.sub(r"[^0-9X]", "", book["isbn"].upper())))
    return keys


def check_daily_books(db):
    books = [json.loads(row[0]) for row in db.execute(
        "SELECT payload FROM articles WHERE category = ? OR json_type(payload, '$.book') = 'object'",
        (DAILY_BOOKS["id"],),
    )]
    occupied_days = set()
    works = {}
    for article in sorted(books, key=lambda item: item["category"] != DAILY_BOOKS["id"]):
        daily = article["category"] == DAILY_BOOKS["id"]
        if daily:
            validate_daily_book(article.get("book"), article["id"])
            if article["issueDate"] in occupied_days:
                raise ValueError(f'{article["issueDate"]} can contain only one daily book pick.')
            occupied_days.add(article["issueDate"])
        for key in book_work_keys(article):
            if key in works and works[key] != article["id"]:
                raise ValueError(f'{article["id"]} repeats the book already covered by {works[key]}.')
            if daily:
                works[key] = article["id"]


def ensure_daily_books_category(db):
    db.execute(
        """INSERT INTO categories (id, position, payload)
           SELECT ?, COALESCE(MAX(position), -1) + 1, ? FROM categories WHERE TRUE
           ON CONFLICT(id) DO NOTHING""",
        (DAILY_BOOKS["id"], json_text(DAILY_BOOKS)),
    )


@contextmanager
def connect(path, mode="rw"):
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
    finally:
        db.close()


def check_integrity(db):
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise ValueError("The archive failed the SQLite integrity check.")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("An article references an unknown issue or category.")
    over_limit = db.execute(
        "SELECT issue_date, COUNT(*) FROM articles GROUP BY issue_date HAVING COUNT(*) > ? LIMIT 1",
        (MAX_ISSUE_ARTICLES,),
    ).fetchone()
    if over_limit:
        day, count = over_limit
        raise ValueError(f"{day} contains {count} articles. The limit is {MAX_ISSUE_ARTICLES} per issue.")
    check_daily_books(db)


def migrate(source, destination):
    document = read_document(source)
    site = document["site"]
    string_field(site, "title")
    string_field(site, "timezone")
    categories = [
        (string_field(category, "id"), position, json_text(category))
        for position, category in enumerate(document["categories"])
    ]
    issues = [(issue_date(issue), json_text(issue_metadata(issue))) for issue in document["issues"]]
    articles = [article_row(article, position) for position, article in enumerate(document["articles"])]
    if not issues:
        raise ValueError("The legacy archive must contain at least one issue.")
    if destination.exists():
        raise ValueError(f"The database already exists: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / "archive.sqlite3"
        with connect(staged, "rwc") as db, db:
            db.executescript("PRAGMA page_size = 2048;\n" + SCHEMA)
            db.execute("INSERT INTO site VALUES (1, ?)", (json_text(site),))
            db.executemany("INSERT INTO categories VALUES (?, ?, ?)", categories)
            if any(row[2] == DAILY_BOOKS["id"] for row in articles):
                ensure_daily_books_category(db)
            db.executemany("INSERT INTO issues VALUES (?, ?)", issues)
            db.executemany("INSERT INTO articles VALUES (?, ?, ?, ?, ?)", articles)
            check_integrity(db)
        # Publish the complete database without replacing a pre-existing archive.
        os.link(staged, destination)


def editorial_content(record):
    return {key: value for key, value in record.items() if key != "modifiedAt"}


def with_revision(record, previous, day, changed_on):
    current = editorial_content(record)
    if previous is not None and current == editorial_content(previous):
        return previous
    previous_revision = previous.get("modifiedAt", day) if previous else day
    revision = max(iso_date(previous_revision).isoformat(), changed_on)
    if revision > day:
        current["modifiedAt"] = revision
    return current


def upsert_issue(database, source):
    document = read_document(source)
    issue = editorial_content(issue_metadata(document["issue"]))
    day = issue_date(issue)
    submitted_articles = document["articles"]
    if not isinstance(submitted_articles, list):
        raise ValueError("articles must be an array.")
    count = len(submitted_articles)
    if count > MAX_ISSUE_ARTICLES:
        raise ValueError(f"{day} contains {count} articles. The limit is {MAX_ISSUE_ARTICLES} per issue.")
    articles = position_somaflow(day, [editorial_content(article) for article in submitted_articles])

    with connect(database) as db, db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute("SELECT payload FROM issues WHERE date = ?", (day,)).fetchone()
        previous_issue = issue_metadata(json.loads(existing["payload"])) if existing else None
        previous_articles = read_articles(db, day)
        content_changed = [editorial_content(article) for article in previous_articles] != articles
        if previous_issue and not content_changed and editorial_content(previous_issue) == issue:
            return

        site = json.loads(db.execute("SELECT payload FROM site WHERE id = 1").fetchone()[0])
        changed_on = max(day, datetime.now(ZoneInfo(site["timezone"])).date().isoformat())
        revised_issue = with_revision(issue, previous_issue if not content_changed else None, day, changed_on)
        if previous_issue and previous_issue.get("modifiedAt", day) > revised_issue.get("modifiedAt", day):
            revised_issue["modifiedAt"] = previous_issue["modifiedAt"]
        previous_by_id = {article["id"]: article for article in previous_articles}
        rows = [
            article_row(with_revision(article, previous_by_id.get(article.get("id")), day, changed_on), position)
            for position, article in enumerate(articles)
        ]
        if any(row[1] != day for row in rows):
            raise ValueError(f"Each article's issueDate must match {day}.")
        if any(row[2] == DAILY_BOOKS["id"] for row in rows):
            ensure_daily_books_category(db)
        if any(article.get("somaFlow", {}).get("kind") == "practice" for article in articles):
            ensure_yoga_practice_topic(db)

        db.execute(
            """INSERT INTO issues(date, payload) VALUES (?, ?)
               ON CONFLICT(date) DO UPDATE SET payload = excluded.payload""",
            (day, json_text(revised_issue)),
        )
        db.execute("DELETE FROM articles WHERE issue_date = ?", (day,))
        offset = db.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM articles").fetchone()[0]
        db.executemany(
            "INSERT INTO articles VALUES (?, ?, ?, ?, ?)",
            [(article_id, day, category, offset + position, payload) for article_id, _, category, position, payload in rows],
        )
        check_daily_books(db)
        site["updatedAt"] = max(site.get("updatedAt", day), changed_on)
        db.execute("UPDATE site SET payload = ? WHERE id = 1", (json_text(site),))


def read_articles(db, day):
    return [
        json.loads(row["payload"])
        for row in db.execute("SELECT payload FROM articles WHERE issue_date = ? ORDER BY position", (day,))
    ]


def browser_articles(db, day):
    articles = read_articles(db, day)
    for article in articles:
        if reflection := practice_reflection(article):
            article["somaFlow"]["reflection"] = reflection
    return articles


def read_issue(database, day):
    day = iso_date(day).isoformat()
    with connect(database, "ro") as db:
        db.execute("BEGIN")
        row = db.execute("SELECT payload FROM issues WHERE date = ?", (day,)).fetchone()
        if row is None:
            raise ValueError(f"No published issue exists on {day}.")
        issue = issue_metadata(json.loads(row["payload"]))
        articles = read_articles(db, day)
        if articles:
            rank = db.execute("SELECT COUNT(DISTINCT issue_date) FROM articles WHERE issue_date <= ?", (day,)).fetchone()[0]
            issue["number"] = f"{rank:03d}"
        return {"issue": issue, "articles": articles}


def read_index(db):
    rows = list(db.execute("""
        SELECT issues.payload, COUNT(articles.id) AS article_count
        FROM issues JOIN articles ON articles.issue_date = issues.date
        GROUP BY issues.date
        ORDER BY issues.date DESC
    """))
    issues = [dict(json.loads(row["payload"]), count=row["article_count"]) for row in rows]
    for index, issue in enumerate(issues):
        issue["number"] = f"{len(issues) - index:03d}"
        issue["previousDate"] = issues[index + 1]["date"] if index + 1 < len(issues) else None
        issue["nextDate"] = issues[index - 1]["date"] if index else None
    return issues


def earlier_month(day, count):
    year, month = divmod(day.year * 12 + day.month - 1 - count, 12)
    return day.replace(year=year, month=month + 1, day=min(day.day, monthrange(year, month + 1)[1]))


def write_script(path, key, payload, preamble=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "// Generated from the archive SQLite database. Rebuild with scripts/archive_store.py export.\n"
        f"{preamble}window.{key} = {json_text(payload)};\n",
        encoding="utf-8",
    )


def export_archive(database, output, *, book_supplements=None):
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as temporary:
        stage = Path(temporary)
        with connect(database) as db, db:
            # Serialize exports with issue updates so an older snapshot cannot overwrite a newer one.
            db.execute("BEGIN IMMEDIATE")
            check_integrity(db)
            issues = read_index(db)
            if not issues:
                raise ValueError("Cannot publish an archive without an issue.")
            site = json.loads(db.execute("SELECT payload FROM site WHERE id = 1").fetchone()[0])
            categories = [
                json.loads(row["payload"])
                for row in db.execute("SELECT payload FROM categories ORDER BY position")
            ]
            counts = dict(db.execute("SELECT category, COUNT(*) FROM articles GROUP BY category"))
            latest = iso_date(issues[0]["date"])
            seven_days = (latest - timedelta(days=6)).isoformat()
            three_months = earlier_month(latest, 3).isoformat()

            latest_extra = {}
            editions = []
            for issue in issues:
                day = issue["date"]
                path = Path("data", "issues", f"{day}.js")
                articles = browser_articles(db, day)
                extra = (book_supplements or {}).get(day, {})
                if day == latest.isoformat():
                    latest_extra = extra
                write_script(
                    stage / path,
                    f"MARTINI_DAILY_ISSUES[{json_text(day)}]",
                    {"issue": issue, "articles": articles, **extra},
                    "window.MARTINI_DAILY_ISSUES = window.MARTINI_DAILY_ISSUES || Object.create(null);\n",
                )
                editions.append(path)

            recent = Path("data", "three-months.js")
            archive = Path("data", "archive.js")
            write_script(stage / recent, "MARTINI_ARCHIVE_RECENT", [issue for issue in issues if issue["date"] >= three_months])
            write_script(stage / archive, "MARTINI_ARCHIVE_ALL", issues)
            write_script(stage / "data.js", "MARTINI_DAILY_DATA", {
                "site": site,
                "categories": categories,
                "issues": [issue for issue in issues if issue["date"] >= seven_days],
                "articles": browser_articles(db, latest.isoformat()),
                **latest_extra,
                "categoryCounts": counts,
                "articleCount": sum(counts.values()),
            })

            # Write individual issues before exposing them in the indices.
            for path in [*editions, recent, archive, Path("data.js")]:
                destination = output / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                (stage / path).replace(destination)
            current_editions = {path.name for path in editions}
            for path in (output / "data" / "issues").glob("*.js"):
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.js", path.name) and path.name not in current_editions:
                    path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DATABASE, help="SQLite archive location")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="initialize a database from the original site data JSON").add_argument("source", type=Path)
    commands.add_parser("upsert-issue", help="insert or replace one issue and all of its articles").add_argument("source", type=Path)
    commands.add_parser("read-issue", help="print an existing issue and its articles as editable JSON").add_argument("date")
    commands.add_parser("export", help="regenerate the browser's issue and index files").add_argument("--output", type=Path, default=PROJECT)
    args = parser.parse_args()

    try:
        if args.command == "migrate":
            migrate(args.source, args.database)
        elif args.command == "upsert-issue":
            upsert_issue(args.database, args.source)
        elif args.command == "read-issue":
            print(json.dumps(read_issue(args.database, args.date), ensure_ascii=False, indent=2))
        elif args.command == "export":
            export_archive(args.database, args.output)
    except (OSError, KeyError, TypeError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Archive error: {error}\n")


if __name__ == "__main__":
    main()
