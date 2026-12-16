import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import tokest


class HeuristicTests(unittest.TestCase):
    def test_counts_words_and_punctuation(self):
        self.assertEqual(tokest.heuristic_v1('Hello, world!'), 4)

    def test_counts_underscores_as_text(self):
        self.assertEqual(tokest.heuristic_v1('snake_case'), 1)

    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            tokest.estimate_text('text', 'missing')


class FileWalkTests(unittest.TestCase):
    def test_skips_hidden_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.txt').write_text('one two', encoding='utf-8')
            (root / '.hidden').write_text('skip', encoding='utf-8')
            nested = root / 'sub'
            nested.mkdir()
            (nested / 'b.txt').write_text('three', encoding='utf-8')
            names = [path.name for path in tokest.iter_files(root)]
        self.assertEqual(names, ['a.txt', 'b.txt'])

    def test_collect_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.txt').write_text('one two', encoding='utf-8')
            (root / 'b.txt').write_text('three, four!', encoding='utf-8')
            estimates = tokest.collect(root, 'heuristic-v1')
        self.assertEqual([item.tokens for item in estimates], [2, 4])

    def test_empty_file_has_zero_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'empty.txt').write_text('', encoding='utf-8')
            estimates = tokest.collect(root, 'heuristic-v1')
        self.assertEqual(estimates[0].tokens, 0)


class ReportTests(unittest.TestCase):
    def test_format_report_has_total(self):
        estimates = [tokest.FileEstimate('a.txt', 3), tokest.FileEstimate('b.txt', 5)]
        report = tokest.format_report('heuristic-v1', estimates)
        self.assertIn('total', report)
        self.assertIn('8', report)


class CliTests(unittest.TestCase):
    def test_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.txt').write_text('one two', encoding='utf-8')
            db_path = root / 'runs.sqlite3'
            output = StringIO()
            with redirect_stdout(output):
                code = tokest.main([str(root), '--db', str(db_path), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload['total'], 2)
        self.assertEqual(payload['files'][0]['tokens'], 2)
