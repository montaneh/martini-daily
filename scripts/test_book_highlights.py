import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_highlights import collect_highlights, select_highlights


class HighlightsTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(title="Book", author="Author", quote="A line.", mark="line")
        self.b = dict(self.a, quote="Next line.")

    def test_window_and_retries(self):
        records = [(1, [self.a]), (1, [self.a]), (2, [self.b])]
        self.assertEqual(select_highlights(records, [], 1, 2), [self.a])
        self.assertEqual(select_highlights(records, [self.a], 1, 3), [self.b])
        self.assertEqual(select_highlights(records, [], 3, 4), [])

    def test_no_message_metadata_or_links(self):
        rows = [dict(self.a, **change) for change in (
            {"extra": "private"}, {"author": "name@example.org"}, {"mark": "absent"},
            {"quote": "<b>line</b>"}, {"quote": "https://example.org/line"}, {"title": ""})]
        self.assertEqual(select_highlights([(1, rows)], [], 0, 2), [])

    def test_dated_export(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            first, second = "2027-01-01", "2027-01-02"
            for day, rows in [(first, [self.a]), (second, [])]:
                (root / (day + ".json")).write_text(json.dumps(dict(issue=dict(date=day), montaneRead=rows)))
            self.assertEqual(collect_highlights(root, [second, first]), {first: {"montaneRead": [self.a]}})
            (root / (second + ".json")).write_text(json.dumps(dict(issue=dict(date=second), montaneRead=[self.a])))
            with self.assertRaises(ValueError):
                collect_highlights(root, [first, second])


if __name__ == "__main__":
    unittest.main()
