"""Tests for ground_check.py. Run: python3 test_ground_check.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ground_check  # noqa: E402


class GroundCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'src').mkdir()
        (self.root / 'src/a.ts').write_text('export function loadBooking() {\n  return db.find();\n}\n')

    def tearDown(self):
        self.tmp.cleanup()

    def finding(self, file, cause=''):
        return {'id': 'D1', 'file': file, 'cause': cause}

    def test_grounded_finding_passes(self):
        self.assertEqual(ground_check.check(self.finding('src/a.ts:2', '`loadBooking` calls `db.find()`'), self.root), [])

    def test_missing_file_fails(self):
        self.assertIn('does not exist', ground_check.check(self.finding('src/b.ts:1'), self.root)[0])

    def test_line_outside_file_fails(self):
        self.assertIn('outside', ground_check.check(self.finding('src/a.ts:9'), self.root)[0])

    def test_unknown_name_fails(self):
        self.assertIn('saveBooking', ground_check.check(self.finding('src/a.ts:1', '`saveBooking`'), self.root)[0])

    def test_paths_and_phrases_are_no_names(self):
        cause = '`src/a.ts` and `a missing await`'
        self.assertEqual(ground_check.check(self.finding('src/a.ts:1', cause), self.root), [])

    def test_location_without_line_fails(self):
        self.assertIn('no "<path>:<line>"', ground_check.check(self.finding('src/a.ts'), self.root)[0])

    def comment(self, start, text, end=None, path='src/b.ts'):
        (self.root / 'src/b.ts').write_text(
            'const day = start\n  .add(dayjs.duration(range))\n  .endOf("day");\nlog(day);\nreturn day;\n')
        c = {'path': path, 'startLine': start, 'text': [text, '']}
        if end:
            c['endLine'] = end
        return c

    def test_comment_on_its_quoted_line_passes(self):
        self.assertEqual(ground_check.check_comment(self.comment(3, 'Ends with `endOf("day")` here.'), self.root), [])

    def test_comment_one_line_off_fails(self):
        r = ground_check.check_comment(self.comment(2, 'Ends with `endOf("day")` in `b.ts:2`.'), self.root)
        self.assertIn('`endOf("day")` is on line 3', r[0])

    def test_range_holding_the_quote_passes(self):
        self.assertEqual(ground_check.check_comment(self.comment(2, '`endOf("day")`', end=3), self.root), [])

    def test_leading_name_counts_with_its_next_character(self):
        # `dayjs.duration(...)` is on line 2 by its leading `dayjs.duration(`; `dayjs(...).tz()` finds no `dayjs(`
        self.assertIn('is on line 2', ground_check.check_comment(self.comment(4, '`dayjs.duration(...)`'), self.root)[0])
        self.assertEqual(ground_check.check_comment(self.comment(1, '`dayjs(...).tz()`'), self.root), [])

    def test_quotes_far_away_refs_and_suggestions_pass(self):
        far = 'Spoken of as `range`, see `src/b.ts:5`.\n\n```suggestion\n  .endOf("day");\n```'
        self.assertEqual(ground_check.check_comment(self.comment(5, far), self.root), [])
        self.assertEqual(ground_check.check_comment(self.comment(1, 'No code quoted.'), self.root), [])

    def test_comments_cli_exit_code(self):
        data = [{'id': 'F1', 'gitlab': [self.comment(2, '`endOf("day")`')]},
                {'id': 'F2', 'gitlab': [{'anchor': 'mr', 'text': ['`x`', '']}]}]
        dj = self.root / 'data.json'
        dj.write_text(json.dumps(data))
        res = subprocess.run([sys.executable, str(HERE / 'ground_check.py'), '--comments', str(dj), str(self.root)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 1)
        self.assertIn('1 comment(s) with a place, 1 failed', res.stdout)

    def test_cli_exit_code(self):
        data = {'findings': [self.finding('src/a.ts:1'), self.finding('src/b.ts:1')]}
        fj = self.root / 'findings.json'
        fj.write_text(json.dumps(data))
        res = subprocess.run([sys.executable, str(HERE / 'ground_check.py'), str(fj), str(self.root)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 1)
        self.assertIn('2 finding(s), 1 failed', res.stdout)


if __name__ == '__main__':
    unittest.main()
