"""Regression tests that never touch the production archive."""
import unittest
from import_editions import validate_article
from build_public_site import render_card, story_figure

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
if __name__ == '__main__':
    unittest.main()
