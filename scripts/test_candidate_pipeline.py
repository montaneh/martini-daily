"""Tests for source registry sync and multi-channel candidate collection."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from collect_candidates import build_candidate_pool
from sync_source_registry import parse_sources_markdown, propose_source

PROJECT = Path(__file__).resolve().parents[1]


class CandidatePipelineTests(unittest.TestCase):
    def test_parse_sources_markdown_extracts_curated_and_rss_sources(self):
        registry = parse_sources_markdown(PROJECT / "SOURCES.md")
        self.assertGreaterEqual(registry["sourceCount"], 40)
        self.assertGreaterEqual(registry["rssEnabledCount"], 8)
        urls = {item["url"] for item in registry["sources"]}
        self.assertIn("https://cdm.link/", urls)
        self.assertIn("https://www.thetransmitter.org/", urls)

    def test_propose_source_deduplicates_urls(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "proposals.json"
            self.assertTrue(propose_source(out, "Demo Lab", "https://example.com", ["emerging-tech"], "Original hardware"))
            self.assertFalse(propose_source(out, "Demo Lab", "https://example.com", ["emerging-tech"], "Duplicate"))
            saved = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(saved["proposals"]), 1)

    def test_collect_merges_channels_and_skips_archived_urls(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "sources" / "x-briefs").mkdir(parents=True)
            (root / "sources" / "gpt-briefs").mkdir(parents=True)
            (root / "sources" / "grok-briefs").mkdir(parents=True)
            (root / "storage").mkdir(parents=True)
            (root / "seo-keywords.json").write_text(
                (PROJECT / "seo-keywords.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )

            archived_url = "https://cdm.link/"
            shared_url = "https://www.thetransmitter.org/"
            social_url = "https://x.com/OpenAIDevs/status/2135893530501685493"

            # Minimal archive containing one already-published URL
            db_path = root / "storage" / "archive.sqlite3"
            with sqlite3.connect(db_path) as db:
                db.execute("CREATE TABLE articles (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
                db.execute(
                    "INSERT INTO articles VALUES (?, ?)",
                    ("old-1", json.dumps({"id": "old-1", "url": archived_url})),
                )

            # X brief with 1 social item + 1 already archived URL
            (root / "sources" / "x-briefs" / "2026-12-25.md").write_text(
                "# X Brief\n\n## 今日热点\n\n"
                f"1. **新款 AI 乐器与 MIDI 控制器发布**：实时音色控制演示。[原帖]({social_url})\n"
                f"2. **重复旧闻**：应该被过滤。[链接]({archived_url}?utm_source=x)\n",
                encoding="utf-8",
            )
            # GPT brief recommends the same URL as GrokBot to test cross-channel merge
            (root / "sources" / "gpt-briefs" / "2026-12-25.json").write_text(
                json.dumps({
                    "items": [{
                        "title": "非侵入式脑机接口语言解码新论文",
                        "summary": "最新研究展示高准确率脑电解码。",
                        "url": shared_url,
                        "source": "The Transmitter",
                    }]
                }, ensure_ascii=False),
                encoding="utf-8",
            )
            (root / "sources" / "grok-briefs" / "2026-12-25.md").write_text(
                f"## GrokBot\n\n1. **脑机接口解码进展**：同样推荐了这篇论文。[原文]({shared_url}?utm_medium=social)\n",
                encoding="utf-8",
            )

            pool = build_candidate_pool(root, "2026-12-25", database=db_path, fetch_feeds=False)
            stats = pool["stats"]
            self.assertEqual(stats["skippedAlreadyArchived"], 1)
            self.assertEqual(stats["mergedIntraDayDuplicates"], 1)
            self.assertEqual(stats["kept"], 2)

            by_url = {row["url"]: row for row in pool["candidates"]}
            bci = by_url[shared_url]
            self.assertEqual(set(bci["channels"]), {"gpt-daily", "grok-bot"})
            self.assertFalse(bci["needsPrimaryVerification"])
            self.assertIn(bci["suggestedCategory"], ("emerging-tech", "brain-cognition"))

            music = by_url[social_url]
            self.assertTrue(music["needsPrimaryVerification"])
            self.assertEqual(music["suggestedCategory"], "music-tech")


if __name__ == "__main__":
    unittest.main()
