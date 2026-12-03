#!/usr/bin/env python3
"""Tests for claude_artifact_batches.py. Run: python3 test_claude_artifact_batches.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import claude_artifact_batches as cab  # noqa: E402


class ReadPartsTest(unittest.TestCase):
    def test_parts_cover_every_line_within_the_limit(self):
        text = '\n'.join(['x' * 30] * 50 + ['y' * 500] + ['z' * 10] * 20)
        parts = cab.read_parts(text, limit=400)
        self.assertEqual(parts[0][0], 1)
        self.assertEqual(parts[-1][1], 71)
        self.assertEqual([b[0] for b in parts[1:]], [a[1] + 1 for a in parts[:-1]])
        lines = text.split('\n')
        for a, b in parts:
            size = sum(len(l) + 1 for l in lines[a - 1:b])
            self.assertTrue(size <= 400 or a == b, (a, b, size))


class PublishBatchTest(unittest.TestCase):
    FILES = {'index.html': 'i' * 10, 'report.css': 'c' * 20, 'report.js': 'j' * 20, 'manual.js': 'm' * 5,
             'findings-1.js': 'f' * 40, 'findings-2.js': 'f' * 40, 'slots/good.js': 'g' * 30}

    def test_every_batch_sends_the_page_and_holds_the_limit(self):
        batches = cab.publish_batches(self.FILES, sorted(self.FILES), limit=70)
        self.assertEqual(sorted(n for b in batches for n in b[1:]), sorted(n for n in self.FILES if n != 'index.html'))
        for b in batches:
            self.assertEqual(b[0], 'index.html')
            self.assertLessEqual(sum(len(self.FILES[n]) for n in b), 70, b)

    def test_only_changed_files_are_batched(self):
        self.assertEqual(cab.publish_batches(self.FILES, ['index.html', 'slots/good.js']),
                         [['index.html', 'slots/good.js']])

    def test_page_alone_is_one_batch(self):
        self.assertEqual(cab.publish_batches(self.FILES, ['index.html']), [['index.html']])

    def test_file_over_the_limit_gets_a_batch_of_its_own(self):
        batches = cab.publish_batches(self.FILES, ['index.html', 'report.css', 'findings-1.js'], limit=35)
        self.assertEqual(batches, [['index.html', 'report.css'], ['index.html', 'findings-1.js']])

    def test_first_batch_starts_with_style_script_and_manual(self):
        batches = cab.publish_batches(self.FILES, sorted(self.FILES))
        self.assertEqual(batches[0][:4], ['index.html', 'report.css', 'report.js', 'manual.js'])


class ProblemsTest(unittest.TestCase):
    def test_page_and_largest_file_over_a_batch(self):
        found = cab.problems({'index.html': 'i' * 60, 'a.js': 'a' * 50}, limit=100)
        self.assertEqual(len(found), 1)
        self.assertIn('index.html (0 KB) and the largest other file', found[0])

    def test_line_over_a_read_part(self):
        found = cab.problems({'index.html': 'i', 'slots/q.js': 'ok\n' + 'q' * 50}, part=40)
        self.assertEqual(found, ['slots/q.js line 2 is 0 KB, over the 0 KB one Read part holds: break the line'])

    def test_fitting_folder_has_none(self):
        self.assertEqual(cab.problems(PublishBatchTest.FILES), [])


class MainTest(unittest.TestCase):
    def run_script(self, files, *names):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / name).write_text(text)
            return subprocess.run([sys.executable, str(HERE / 'claude_artifact_batches.py'), tmp] + list(names),
                                  capture_output=True, text=True)

    def test_prints_batches_with_read_ranges(self):
        run = self.run_script({'index.html': 'a\nb', 'slots/good.js': 'g', 'manifest.json': '{}'}, 'slots/good.js')
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual(run.stdout, 'publish batches: 1\nbatch 1: index.html 1-2; slots/good.js 1-1\n')

    def test_page_is_sent_when_not_listed(self):
        run = self.run_script({'index.html': 'a', 'report.css': 'c'})
        self.assertEqual(run.stdout, 'publish batches: 1\nbatch 1: index.html 1-1\n')

    def test_unknown_file_fails(self):
        run = self.run_script({'index.html': 'a'}, 'findings-9.js')
        self.assertEqual(run.returncode, 1)
        self.assertIn('not in the publish folder: findings-9.js', run.stdout)


if __name__ == '__main__':
    unittest.main()
