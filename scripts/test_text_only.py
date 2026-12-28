"""Regression tests that never touch the production archive."""
import unittest
from import_editions import validate_article
from build_public_site import linked_media_action, render_card, story_figure

class TextOnlyTests(unittest.TestCase):
    def setUp(self):
        self.item = dict(id='reading-example', title='阅读标题', category='emerging-tech',
                         summary='原文摘要', whyRead='从另一种角度回答问题。', tags=['阅读'],
                         source='出版方', sourceType='文章', evidence='原文',
                         url='https://example.org/reading', issueDate='2026-12-17', textOnly=True)

    def test_text_only(self):
        x = self.item
        validate_article(x, 0, x['issueDate'])
        markup = render_card(x)
        for part in ('is-text-only', 'original-link', x['url'], x['whyRead']):
            self.assertIn(part, markup)
        self.assertNotIn('card-visual', markup)
        self.assertEqual(story_figure(x), '')

    def test_reject_mixed_or_invalid(self):
        for extra in ({'image': {}}, {'image': None}, {'textOnly': False},
                      {'textOnly': 'true'}, {'url': 'http://example.org'}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                validate_article({**self.item, **extra}, 0, self.item['issueDate'])

    def test_link_only_media_with_and_without_embed(self):
        base = {k: v for k, v in self.item.items() if k != 'textOnly'}
        base['issueDate'] = '2026-12-25'
        for image in (
            {
                'display': 'link',
                'page': 'https://example.org/music-track',
                'alt': '原站试听入口',
                'credit': 'Artist Official',
                'license': 'https://example.org/terms',
            },
            {
                'display': 'link',
                'embed': 'https://www.youtube.com/embed/dQw4w9WgXcQ',
                'page': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
                'alt': '官方音乐视频原站入口',
                'credit': 'Official Channel',
                'license': 'https://www.youtube.com/static?template=terms',
            },
        ):
            with self.subTest(has_embed='embed' in image):
                story = {**base, 'image': image}
                validate_article(story, 0, story['issueDate'])
                card_html = render_card(story)
                detail_html = story_figure(story)
                self.assertIn('original-link', card_html)
                self.assertIn(image['page'], card_html)
                self.assertNotIn('<iframe', card_html)
                self.assertIn('is-text-only', card_html)
                self.assertNotIn('card-visual', card_html)
                self.assertEqual(detail_html, '')
                self.assertIn(image['page'], linked_media_action(story))
                self.assertEqual(linked_media_action({**story, 'url': image['page']}), '')

        with self.assertRaises(ValueError):
            validate_article({
                **base,
                'image': {
                    'display': 'link',
                    'src': 'https://example.org/a.jpg',
                    'embed': 'https://www.youtube.com/embed/dQw4w9WgXcQ',
                    'page': 'https://example.org/music',
                    'alt': '冲突媒体',
                    'credit': 'Test',
                    'license': 'https://example.org/terms',
                },
            }, 0, '2026-12-25')


if __name__ == '__main__':
    unittest.main()
