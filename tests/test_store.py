import tempfile
import unittest
from pathlib import Path

import tokest


class StoreTests(unittest.TestCase):
    def test_save_and_load_last_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = tokest.Store(Path(tmp) / 'runs.sqlite3')
            estimates = [
                tokest.FileEstimate('a.txt', 3),
                tokest.FileEstimate('b.txt', 5),
            ]
            run_id = store.save_run('heuristic-v1', 'docs', estimates)
            last = store.last_run()
        self.assertEqual(run_id, 1)
        self.assertIsNotNone(last)
        assert last is not None
        self.assertEqual(last[0], 1)
        self.assertEqual(last[1], 'heuristic-v1')
        self.assertEqual(last[2], 'docs')
        self.assertEqual(
            [(item.path, item.tokens) for item in last[3]],
            [('a.txt', 3), ('b.txt', 5)],
        )

    def test_last_run_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = tokest.Store(Path(tmp) / 'runs.sqlite3')
            self.assertIsNone(store.last_run())
