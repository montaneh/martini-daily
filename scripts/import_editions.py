#!/usr/bin/env python3
"""Merge reviewed edition submissions into the shared archive."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo

from archive_store import DATABASE, article_row, connect, is_somaflow_practice, iso_date, issue_date, json_text, read_articles, read_document, reading_reason, upsert_issue


def url_key(value):
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None:
        raise ValueError(f"Expected a public HTTPS URL, got {value!r}.")
    query = sorted((key, val) for key, val in parse_qsl(url.query) if not key.startswith("utm_"))
    return url.hostname.removeprefix("www."), url.path.rstrip("/"), tuple(query)


def validate_article(article, index, day):
    article_row(article, index)
    identifier = article["id"]
    if not re.fullmatch(r"(?:[a-z0-9]+(?:-[a-z0-9]+)*|yt-[A-Za-z0-9_-]{11})", identifier):
        raise ValueError(f"Invalid article ID: {identifier!r}.")
    if article["issueDate"] != day or (article.get("publishedAt") and iso_date(article["publishedAt"]) > iso_date(day)):
        raise ValueError(f"{identifier} has a date outside its edition.")
    origin = url_key(article["url"])
    if article.get("textOnly") is True:
        if "image" in article:
            raise ValueError(f"{identifier} cannot include media in text-only mode.")
        return origin
    visual = article.get("image")
    if not isinstance(visual, dict):
        raise ValueError(f"{identifier} requires licensed media or explicit textOnly=true.")
    if not isinstance(visual.get("alt"), str) or not visual["alt"].strip():
        raise ValueError(f"{identifier} has no image description.")
    if not isinstance(visual.get("credit"), str) or not visual["credit"].strip():
        raise ValueError(f"{identifier} has no image credit.")
    if visual.get("display") == "link":
        if visual.get("src") and visual.get("embed"):
            raise ValueError(f"{identifier} cannot combine image src and embed in link mode.")
        for key in ("license", "page"):
            url_key(visual[key])
        for opt in ("src", "embed"):
            if visual.get(opt):
                url_key(visual[opt])
    else:
        if bool(visual.get("src")) == bool(visual.get("embed")):
            raise ValueError(f"{identifier} needs one original image or one official embed.")
        for key in ("license", "page", "src" if visual.get("src") else "embed"):
            url_key(visual[key])
    return origin


def import_reviewed_media(database, submission, day, articles):
    """Apply separately reviewed visuals without replacing a published edition."""
    path = submission.parent / "media" / submission.name
    if not path.is_file():
        return
    images = read_document(path)
    originals = {article["id"]: article for article in articles}
    if not images or images.keys() - originals.keys():
        raise ValueError(f"Unknown or empty media selection for {day}.")
    with connect(database) as db, db:
        db.execute("BEGIN IMMEDIATE")
        archived = {a["id"]: a for a in read_articles(db, day)}
        for identifier, image in images.items():
            original = originals[identifier]
            old_visual = original.get("image") or {}
            editorial_diagram = (
                day == "2026-12-26"
                and old_visual.get("credit") == "马天尼 DAILY"
                and old_visual.get("src", "").startswith(
                    "https://montaneh.github.io/martini-daily/images/md-20261226-"
                )
            )
            link_poster = (
                old_visual.get("display") == "link"
                and bool(old_visual.get("embed"))
                and isinstance(image, dict)
                and image.get("display") == "link"
                and image.get("page") == old_visual.get("page")
                and image.get("credit") == old_visual.get("credit")
                and image.get("license") == old_visual.get("license")
                and bool(image.get("src"))
                and "embed" not in image
            )
            link_only_still = (
                day == "2026-12-28"
                and identifier == "speech-asr"
                and old_visual.get("display") == "link"
                and not (old_visual.get("src") or old_visual.get("embed"))
                and isinstance(image, dict)
                and image.get("display") == "contain"
                and bool(image.get("src"))
                and "embed" not in image
            )
            if (not editorial_diagram and not link_poster and not link_only_still
                    and (original.get("textOnly") is not True or "image" in original)):
                raise ValueError(f"{identifier} was not submitted as text only or scoped for a media correction.")
            updated = dict(original)
            if image is None and editorial_diagram:
                updated.pop("image")
                updated["textOnly"] = True
            else:
                if not isinstance(image, dict) or image.keys() - {"alt", "credit", "page", "license", "display", "src", "embed"}:
                    raise ValueError(f"Unexpected media fields for {identifier}.")
                updated["image"] = image
                updated.pop("textOnly", None)
            validate_article(updated, 0, day)
            current = archived.get(identifier)
            # Backdated imports can acquire a revision date during upsert.
            # Preserve it without allowing any editorial or media mismatch.
            if current and "modifiedAt" in current and "modifiedAt" not in original:
                original = dict(original, modifiedAt=current["modifiedAt"])
                updated["modifiedAt"] = current["modifiedAt"]
            if current == updated:
                continue
            if current != original:
                raise ValueError(f"Archive differs from the reviewed source for {identifier}.")
            db.execute("UPDATE articles SET payload = ? WHERE issue_date = ? AND id = ?",
                       (json_text(updated), day, identifier))


def import_edition(database, submission, today):
    document = read_document(submission)
    issue = document["issue"]
    day = issue_date(issue)
    if submission.stem != day or iso_date(day) > today:
        raise ValueError(f"Edition date does not match its filename or lies in the future: {submission.name}.")
    articles = document["articles"]
    if not isinstance(articles, list) or not articles:
        raise ValueError(f"{submission.name} needs at least one reviewed article.")

    with connect(database, "ro") as db:
        before = db.execute("SELECT payload FROM issues WHERE date = ?", (day,)).fetchone()
        old_articles = read_articles(db, day)
        archive = [json.loads(row[0]) for row in db.execute("SELECT payload FROM articles")]

    existing = {article["id"]: article for article in archive}
    used_urls = {url_key(article["url"]) for article in archive if not is_somaflow_practice(article)}
    submitted_ids = set()
    added = []
    for index, article in enumerate(articles):
        origin = validate_article(article, index, day)
        identifier = article["id"]
        if identifier in submitted_ids:
            raise ValueError(f"Repeated article ID in {submission.name}: {identifier}.")
        submitted_ids.add(identifier)
        if identifier in existing and existing[identifier]["issueDate"] == day:
            continue
        practice = is_somaflow_practice(article)
        if practice:
            if not article["somaFlow"].get("reflection"):
                raise ValueError(f"{identifier} needs a post-practice Reflection (somaFlow.reflection).")
        else:
            reason = reading_reason(article)
            if not isinstance(reason, str) or not reason.strip() or reason.strip() in (article["title"].strip(), article["summary"].strip()):
                raise ValueError(f"{identifier} needs a specific reason to read (whyRead).")
        # An original practice may cite a reference already used by another article.
        if identifier in existing or (not practice and origin in used_urls):
            raise ValueError(f"{identifier} duplicates an article already in the archive.")
        if not practice:
            used_urls.add(origin)
        added.append(article)

    if added:
        merged = {
            "issue": json.loads(before[0]) if before else issue,
            "articles": [*old_articles, *added],
        }
        with TemporaryDirectory() as temp:
            path = Path(temp) / submission.name
            path.write_text(json.dumps(merged, ensure_ascii=False, allow_nan=False), encoding="utf-8")
            upsert_issue(database, path)
    import_reviewed_media(database, submission, day, articles)
    return len(added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DATABASE)
    parser.add_argument("submissions", type=Path)
    args = parser.parse_args()
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    try:
        for submission in sorted(args.submissions.glob("*.json")):
            count = import_edition(args.database, submission, today)
            # A separately approved supplement leaves the original submission intact.
            supplement = submission.parent / "supplements" / submission.name
            if supplement.is_file():
                count += import_edition(args.database, supplement, today)
            print(f"{submission.stem}: {count} new articles")
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"Edition import failed: {error}\n")


if __name__ == "__main__":
    main()
