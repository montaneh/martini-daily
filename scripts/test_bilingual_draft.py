"""Exercise private preparation, review and release with a disposable two-day site."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import bilingual_draft as draft


class DraftTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.daily, self.out = self.root / 'daily', self.root / 'private'
        self.en = self.daily / 'data/en'
        self.out.mkdir()
        self.en.mkdir(parents=True)
        self.day = '2026-12-19'
        self.html('about', '简介')
        self.html('topics/sample', '新专题')
        draft.write(self.en / 'common.json', {'旧导航': 'Old navigation'})
        draft.write(self.en / 'topics.json', {'简介': 'About'})
        draft.write(self.en / '2026-12-18.json', {'旧文': 'Older story'})
        for day, uid, title in [('2026-12-18', 'old', '旧文'), (self.day, 'test', '新文')]:
            issue = dict(issue=dict(date=day), articles=[dict(id=uid, title=title, issueDate=day)])
            self.html('issues/' + day, title)
            self.html('articles/' + uid, title if uid == 'old' else '比例 85%')
            if uid == 'test':
                issue['articles'][0]['book'] = dict(title='书名')
            path = self.daily / f'data/issues/{day}.js'
            path.parent.mkdir(exist_ok=True)
            path.write_text(f'window.MARTINI_DAILY_ISSUES["{day}"] = {json.dumps(issue)};')
        draft.write(self.out / f'edition-{self.day}.json', issue)
        draft.write(self.out / f'notes-{self.day}.json', {'test': {}})
        self.delta = {'新文': 'New story', '书名': 'Book title', '新专题': 'New topic', '比例 85%': 'Rate 85%'}
        self.translations = self.root / 'delta.json'

    def html(self, name, text):
        dest = self.daily / name / 'index.html'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(f'<body>{text}</body>')

    def prepare(self):
        draft.write(self.translations, self.delta)
        draft.pack(self.daily, self.day, self.translations, self.out)
        for key in [self.day, 'topics']:
            shutil.copyfile(self.out / f'en-{key}.json', self.en / f'{key}.json')

    def test_sealed_pair(self):
        self.assertEqual(draft.pending(self.daily, self.day)[2], set(self.delta))
        self.prepare()
        draft.attest(self.daily, self.day, self.out, draft.REVIEW)
        report = draft.read(self.out / 'en-review.json')
        self.assertEqual(report['ids'], ['test'])
        self.assertEqual(len(report['sha256']), 4)
        with self.assertRaises(FileExistsError):
            draft.attest(self.daily, self.day, self.out, draft.REVIEW)

    def test_missing_topic(self):
        del self.delta['新专题']
        with self.assertRaises(ValueError):
            self.prepare()

    def test_missing_pack_fails_without_generation(self):
        with self.assertRaises((FileNotFoundError, ValueError)):
            draft.check(self.daily)
        self.assertFalse((self.en / f'{self.day}.json').exists())

    def test_scope_and_quality(self):
        for invalid in ('', '比例 85%', 'Rate 8.5%'):
            self.delta['比例 85%'] = invalid
            with self.assertRaises(ValueError):
                self.prepare()

    def test_reject_added_text(self):
        self.delta['私稿'] = 'unrelated'
        with self.assertRaises(ValueError):
            self.prepare()

    def test_review_requires_both_languages(self):
        self.prepare()
        with self.assertRaises(ValueError):
            draft.attest(self.daily, self.day, self.out, ['pages'])
        (self.out / 'en-topics.json').write_text('{}')
        with self.assertRaises(ValueError):
            draft.attest(self.daily, self.day, self.out, draft.REVIEW)

    def test_conflicting_reuse(self):
        self.prepare()
        draft.write(self.en / 'topics.json', {'新文': 'Conflict', '新专题': 'New topic', '简介': 'About'})
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            draft.check(self.daily)


if __name__ == '__main__':
    unittest.main()
