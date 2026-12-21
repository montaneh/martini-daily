"""Offline regression tests for video embeds on article pages."""
from unittest import TestCase, main

from build_public_site import story_figure
from check_public_site import Document, verify_story_embed


def render(url):
    return story_figure({
        "title": "Blob Beats", "url": "https://example.org/article",
        "image": {"embed": url, "alt": "Blob Beats video", "credit": "Google Arts & Culture",
                  "page": "https://www.youtube.com/watch?v=VhXShq3wp70",
                  "license": "https://www.youtube.com/static?template=terms"},
    })


class VideoTests(TestCase):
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


if __name__ == "__main__":
    main()
