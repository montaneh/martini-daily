"""Offline regression tests for video embeds on article pages."""
import json
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

from build_public_site import PROJECT, story_figure, supplemental_videos, render_card
from check_public_site import Document, verify_story_embed


def render(url):
    return story_figure({
        "title": "Blob Beats", "url": "https://example.org/article",
        "image": {"embed": url, "alt": "Blob Beats video", "credit": "Google Arts & Culture",
                  "page": "https://www.youtube.com/watch?v=VhXShq3wp70",
                  "license": "https://www.youtube.com/static?template=terms"},
    })


class VideoTests(TestCase):
    def test_static_issue_and_category_show_only_the_primary_video(self):
        url = "https://www.youtube-nocookie.com/embed/VhXShq3wp70"
        item = dict(id="demo", title="Test", url="https://example.org/story", issueDate="2026-12-21",
                    image={"embed": url, "alt": "Demo"}, source="Studio", evidence="Demo",
                    summary="Test", tags=[], _supplemental={"embed":url[:-1]+"1"})
        for category in [None, {"id":"music-tech", "name":"Music"}]:
            card = render_card(item, category=category)
            self.assertIn('class="card-visual media-embed"', card)
            self.assertEqual(card.count("<iframe "), 1)
            self.assertIn(url, card)
            self.assertIn('loading="lazy"', card)

    def test_official_youtube_hosts(self):
        for host in ("www.youtube.com", "www.youtube-nocookie.com"):
            with self.subTest(host=host):
                url = f"https://{host}/embed/VhXShq3wp70"
                doc = Document(render(url)).root
                verify_story_embed(doc, url, "/example/")
                player, = doc.find("iframe")
                self.assertEqual(player.attrs["title"], "Blob Beats video")
                self.assertEqual(player.attrs["referrerpolicy"], "strict-origin-when-cross-origin")
                self.assertIn("allowfullscreen", player.attrs)
                self.assertEqual([a.attrs["href"] for a in doc.find("a")], [
                    "https://www.youtube.com/watch?v=VhXShq3wp70",
                    "https://www.youtube.com/static?template=terms",
                ])

    def test_reject_non_player_urls(self):
        for url in ("http://www.youtube.com/embed/VhXShq3wp70", "https://www.youtube.com/watch?v=VhXShq3wp70",
                    "https://www.youtube.com@other.example/embed/VhXShq3wp70",
                    "https://www.youtube.com.other.example/embed/VhXShq3wp70",
                    "https://www.youtube.com/embed/too-short",
                    "https://www.youtube-nocookie.com/embed/not-allowed?autoplay=1",
                    "https://www.youtube-nocookie.com/embed/../../watch",
                    "https://www.youtube-nocookie.com/embed/VhXShq3wp70#other",
                    "https://www.youtube.com/embed/VhXShq3wp70?autoplay=1"):
            with self.subTest(url=url):
                self.assertEqual(render(url), "")

    def test_missing_hidden_wrong_and_duplicate_players_fail(self):
        url = "https://www.youtube.com/embed/VhXShq3wp70"
        markup = render(url)
        for html in ("", f"<div hidden>{markup}</div>", render(url[:-1] + "1"), markup * 2):
            with self.subTest(html=html), self.assertRaises(ValueError):
                verify_story_embed(Document(html).root, url, "/example/")
        verify_story_embed(Document('<iframe class="audio-player"></iframe>').root, None, "/example/")


class SupplementalTests(TestCase):
    def setUp(self):
        self.entry = {"id": "example", "source": "https://example.org/source",
                      "primary": "https://www.youtube-nocookie.com/embed/AAAAAAAAAAA",
                      "video": "BBBBBBBBBBB", "credit": 'Lab & "Company"', "alt": 'Dots"><script>'}
        self.item = self.article(self.entry)

    @staticmethod
    def article(record):
        return {"id": record["id"], "title": "Title", "url": record["source"],
                "image": {"embed": record["primary"], "alt": "Primary"}}

    def prepare(self, *entries):
        with patch.object(Path, "read_text", return_value=json.dumps(entries)):
            return supplemental_videos(PROJECT, [self.item])["example"]

    def test_bound_to_article_source_and_primary(self):
        for invalid in ({"id": "unknown"}, {"source": "https://example.org/other"},
                        {"primary": self.entry["primary"].replace("-nocookie", "")},
                        {"primary": "https://www.youtube.com/embed/CCCCCCCCCCC"},
                        {"embed": "https://example.org/video"}, {"credit": " "},
                        {"video": "AAAAAAAAAAA"}, {"video": "BBBBBBBBBBB?autoplay=1"},
                        {"video": '<iframe src="https://example.org">'}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.prepare({**self.entry, **invalid})
        with self.assertRaises(ValueError):
            self.prepare(self.entry, {**self.entry, "video": "CCCCCCCCCCC"})
        with self.assertRaises(ValueError):
            supplemental_videos(PROJECT, [])

    def test_both_reviewed_pairs(self):
        entries = json.loads((PROJECT / "data/supplemental-videos.json").read_text(encoding="utf-8"))
        items = [self.article(record) for record in entries]
        extras = supplemental_videos(PROJECT, items)
        for item in items:
            extra = extras[item["id"]]
            markup = story_figure({**item, "_supplemental": extra})
            verify_story_embed(Document(markup).root, item["image"]["embed"], "/example/", extra)
            self.assertNotIn("_supplemental", item)
        self.assertEqual({key: row["embed"].rsplit("/", 1)[1] for key, row in extras.items()},
                         {"c-56192e03bea07351c6": "zh1grdfftJs", "c-453e471514bd2c93ae": "ibLno6zqlMg"})

    def test_escaping_order_and_attribution(self):
        extra = self.prepare(self.entry)
        primary = self.entry["primary"]
        markup = story_figure({**self.item, "_supplemental": extra})
        doc = Document(markup).root
        verify_story_embed(doc, primary, "/example/", extra)
        self.assertFalse(list(doc.find("script")))
        self.assertEqual([p.attrs["title"] for p in doc.find("iframe")], ["Primary", self.entry["alt"]])
        first = story_figure(self.item)
        second = markup.removeprefix(first)
        for invalid in (first, second, second + first, markup + second, markup + f"<div hidden>{second}</div>",
                        markup.replace(extra["embed"], primary), markup.replace(extra["page"], "https://example.org"),
                        markup.replace("Company", "Copy"), markup.replace("Dots", "Circles"),
                        markup.replace(extra["license"], "https://example.org")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                verify_story_embed(Document(invalid).root, primary, "/example/", extra)


if __name__ == "__main__":
    main()
