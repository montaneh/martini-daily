"""Tests for source registry sync and multi-channel candidate collection."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch

from collect_candidates import build_candidate_pool
from sync_source_registry import apply_pending_sources, parse_sources_markdown, propose_source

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
            self.assertNotIn("textOnly", music["editionSkeleton"])
            self.assertIn("image", music["editionSkeleton"])

    def test_skips_urlless_business_ideas_and_resolves_x_oembed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "sources" / "x-briefs").mkdir(parents=True)
            (root / "storage").mkdir(parents=True)
            (root / "seo-keywords.json").write_text(
                (PROJECT / "seo-keywords.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            social_url = "https://x.com/OpenAIDevs/status/2135893530501685493"
            (root / "sources" / "x-briefs" / "2026-12-25.md").write_text(
                "# X 热点与商机简报 · 2026-12-25\n\n"
                "## 今日热点\n\n"
                f"1. **OpenAI 升级声音生成**：支持分层立体声。[OpenAI Devs]({social_url})\n\n"
                "## 商机挖掘\n\n"
                "1. **可演奏音效硬件构想**：纯内部产品脑暴无外链。\n",
                encoding="utf-8",
            )
            fake_oembed = {
                "authorName": "OpenAI Developers",
                "authorUrl": "https://x.com/OpenAIDevs",
                "text": "Improved layered stereo audio generation in ChatGPT and Codex.",
                "externalLinks": ["https://developers.openai.com/api/docs/changelog"],
            }
            with patch("collect_candidates.resolve_x_oembed", return_value=fake_oembed):
                pool = build_candidate_pool(root, "2026-12-25", fetch_feeds=False, resolve_x=True)
            self.assertEqual(pool["stats"]["kept"], 1)
            item = pool["candidates"][0]
            self.assertFalse(item["needsPrimaryVerification"])
            self.assertEqual(item["source"], "OpenAI Developers")
            self.assertIn("https://developers.openai.com/api/docs/changelog", item["extraUrls"])

    def test_apply_pending_sources_merges_qualified_idempotently(self):
        with tempfile.TemporaryDirectory() as temp:
            tmp = Path(temp)
            md = tmp / "SOURCES.md"
            md.write_text((PROJECT / "SOURCES.md").read_text(encoding="utf-8"), encoding="utf-8")
            pending = tmp / "sources-pending.json"
            pending.write_text(
                json.dumps([
                    {
                        "name": "MIT Responsive Environments",
                        "category": "music-tech",
                        "entry": "https://www.media.mit.edu/groups/responsive-environments/overview/",
                        "decision": "qualified",
                        "reason": "可穿戴传感与实时协作即兴乐器一手实验室研究",
                        "verifiedAt": "2026-12-25",
                        "works": [
                            {
                                "title": "FiberCircuits",
                                "url": "https://www.media.mit.edu/projects/fibercircuits/overview/",
                                "publishedAt": "2026-12-24",
                            },
                            {
                                "title": "jam_bot",
                                "url": "https://www.media.mit.edu/projects/jordan-rudess-genai/overview/",
                            },
                        ],
                    },
                    {
                        "name": "Watch Only Lab",
                        "category": "emerging-tech",
                        "entry": "https://watch-only.example.org/",
                        "decision": "watch",
                        "reason": "暂留观察不应写入",
                    },
                ], ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertEqual(apply_pending_sources(pending, md, day="2026-12-25"), 1)
            # Second run must be a no-op (idempotent deduplication)
            self.assertEqual(apply_pending_sources(pending, md, day="2026-12-25"), 0)
            updated_text = md.read_text(encoding="utf-8")
            self.assertIn("[MIT Responsive Environments](https://www.media.mit.edu/groups/responsive-environments/overview/)", updated_text)
            self.assertNotIn("Watch Only Lab", updated_text)


if __name__ == "__main__":
    unittest.main()
