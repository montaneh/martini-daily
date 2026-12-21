"""Offline tests for the episode windows in the Daily."""
import copy
import json
from pathlib import Path
from unittest import TestCase, main

from audio_players import episode_player, prepare_audio, source_media_links
from build_public_site import render_card, story_figure

ROOT = Path(__file__).resolve().parents[1]


class AudioTests(TestCase):
    def setUp(self):
        self.item = dict(id="test", issueDate="2026-12-20", category="music-tech",
                         source="Studio", title='Test "A" & B', evidence="Episode",
                         url="https://studio.example/episodes/12", summary="Music", tags=[],
                         podcast=dict(duration="31:05", participants="Host", listenUrl="https://studio.example/12"),
                         textOnly=True)

    def test_direct_play_is_opt_in_and_escaped(self):
        self.item["podcast"]["audioUrl"] = "https://studio.example/12.mp3?ref=a&b=c"
        player = episode_player(self.item, {})
        self.assertIn('controls preload="none"', player)
        self.assertIn('12.mp3?ref=a&amp;b=c', player)
        self.assertIn('Test &quot;A&quot; &amp; B', player)
        self.assertNotIn("autoplay", player)
        self.assertNotIn("iframe", player)

    def test_original_audio_url_without_podcast_metadata(self):
        item = {"id": "recording", "url": "https://studio.example/12.mp3", "title": "Song"}
        self.assertIn('<audio controls preload="none"', episode_player(item, {}))
        self.assertEqual(episode_player(dict(item, url="https://studio.example/show"), {}), "")

    def test_page_or_video_stays_a_link(self):
        for value in ("https://studio.example/12", "https://www.youtube.com/watch?v=12345678901",
                      "https://open.spotify.com/show/example", "https://example.com/a.mp4"):
            self.item["podcast"]["listenUrl"] = value
            self.assertEqual(episode_player(self.item, {}), "")

    def test_single_episode_and_original_survive_together(self):
        self.item["podcast"]["audioEmbed"] = "https://share.transistor.fm/e/1234abcd"
        players = prepare_audio(ROOT, [self.item])
        markup = render_card(self.item)
        self.assertEqual(markup.count(players["test"]), 1)
        self.assertIn('loading="lazy"', markup)
        self.assertIn(self.item["url"], markup)
        self.assertIn(self.item["podcast"]["listenUrl"], markup)
        self.assertNotIn("is-text-only", markup)
        self.assertIn('height="180"', players["test"])
        self.assertNotIn("autoplay", markup)
        self.assertNotIn("image", self.item)

    def test_audio_does_not_replace_the_video(self):
        item = copy.deepcopy(self.item)
        item.pop("textOnly")
        item["image"] = {"embed":"https://www.youtube-nocookie.com/embed/12345678901"}
        item["podcast"]["audioEmbed"] = "https://playlist.megaphone.fm?e=ABC123"
        self.assertIn("megaphone", episode_player(item, {}))
        self.assertIn("youtube-nocookie", story_figure(item))

    def test_reject_unsafe_or_ambiguous_sources(self):
        for value in ("http://share.transistor.fm/e/1234abcd", "javascript:bad",
                      "https://share.transistor.fm@other.example/e/1234abcd",
                      "https://www.youtube.com/embed/abcdefghijk", "https://open.spotify.com/embed/show/1234",
                      "https://playlist.megaphone.fm?e=123&autoplay=1",
                      "https://open.spotify.com/embed/episode/1234567890123456789012?token=secret",
                      "https://w.soundcloud.com/player/?url=https://other.example/tracks/1"):
            self.item["podcast"]["audioEmbed"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                episode_player(self.item, {})
        self.item["podcast"]["audioUrl"] = "https://studio.example/12.mp3"
        with self.assertRaises(ValueError):
            episode_player(self.item, {})

    def test_segmented_audio_keeps_the_original_link_only(self):
        record = dict(source=self.item["url"], listen="03:03",
                      links=[dict(label="Chart & source", url="https://studio.example/12#chart")])
        output = source_media_links(self.item, record)
        self.assertIn("Chart &amp; source", output)
        self.assertIn("原站听全文", output)
        self.assertIn("03:03", output)
        self.assertIn(self.item["url"], output)
        self.assertNotIn("<audio", output)
        self.assertNotIn("iframe", output)
        for invalid in [dict(record, listen="03:75"), dict(record, source="https://wrong.example/"),
                        dict(record, links=record["links"] * 2)]:
            with self.assertRaises(ValueError):
                source_media_links(self.item, invalid)
        for url in ["javascript:alert(1)", "https://user@host.example/a", "https://example.com/a?sig=abcd"]:
            with self.assertRaises(ValueError):
                source_media_links(self.item, dict(record, links=[dict(label="Link", url=url)]))

    def test_public_episode_identifiers_only(self):
        url = "https://dl.type3.audio/episode/b7cc8906-1d0d-4da6-a41d-16ac8159b452"
        def render(address, kind="reading"):
            return episode_player(self.item, {"test": dict(source=self.item["url"], kind=kind,
                                                          duration="11:03", audioUrl=address)})
        self.assertIn("原文朗读", render(url))
        self.assertIn('preload="none"', render(url))
        for address in [url + "?ref=3", url[:-1], url.replace("dl.type3.audio", "example.com")]:
            with self.assertRaises(ValueError):
                render(address)
        with self.assertRaises(ValueError):
            render(url, "unsupported")

    def test_catalog_matches_verified_sources(self):
        sources = json.loads((ROOT/"data/audio-players.json").read_text())
        for uid, record in sources.items():
            item = dict(id=uid, url=record["source"], title="Test")
            markup = episode_player(item, sources)
            self.assertEqual(markup.count("<audio ") + markup.count("<iframe "), 1)
            with self.assertRaises(ValueError):
                episode_player(dict(item, url="https://wrong.example/"), sources)


if __name__ == "__main__":
    main()
