'''Token estimate reporter with pluggable heuristics and SQLite history.'''
from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

DEFAULT_DB = Path.home() / '.tokest' / 'runs.sqlite3'


@dataclass(frozen=True)
class FileEstimate:
    path: str
    tokens: int


def heuristic_v1(text: str) -> int:
    words = len([part for part in text.split() if part])
    punctuation = sum(
        1 for char in text if not char.isalnum() and not char.isspace() and char != '_'
    )
    return words + punctuation


HEURISTICS: dict[str, Callable[[str], int]] = {'heuristic-v1': heuristic_v1}


def estimate_text(text: str, model: str) -> int:
    try:
        estimator = HEURISTICS[model]
    except KeyError as exc:
        raise ValueError(f'unknown model: {model}') from exc
    return estimator(text)


def iter_files(root: Path) -> Iterable[Path]:
    if root.is_file():
        yield root
        return
    for path in sorted(root.rglob('*')):
        if not path.is_file():
            continue
        if any(part.startswith('.') for part in path.relative_to(root).parts):
            continue
        yield path


def collect(root: Path, model: str) -> list[FileEstimate]:
    estimates = []
    for path in iter_files(root):
        try:
            text = path.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        estimates.append(FileEstimate(str(path), estimate_text(text, model)))
    return estimates


class Store:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA foreign_keys = ON')
        return conn

    def init(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                '''
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY,
                    model TEXT NOT NULL,
                    root TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS file_estimates (
                    id INTEGER PRIMARY KEY,
                    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                    path TEXT NOT NULL,
                    tokens INTEGER NOT NULL CHECK (tokens >= 0)
                );
                '''
            )

    def save_run(self, model: str, root: str, estimates: list[FileEstimate]) -> int:
        self.init()
        with self.connect() as conn:
            cur = conn.execute(
                'INSERT INTO runs (model, root) VALUES (?, ?)',
                (model, root),
            )
            run_id = int(cur.lastrowid)
            conn.executemany(
                'INSERT INTO file_estimates (run_id, path, tokens) VALUES (?, ?, ?)',
                [(run_id, item.path, item.tokens) for item in estimates],
            )
        return run_id

    def last_run(self) -> tuple[int, str, str, list[FileEstimate]] | None:
        self.init()
        with self.connect() as conn:
            row = conn.execute(
                'SELECT id, model, root FROM runs ORDER BY id DESC LIMIT 1'
            ).fetchone()
            if row is None:
                return None
            run_id, model, root = row
            items = conn.execute(
                'SELECT path, tokens FROM file_estimates WHERE run_id = ? ORDER BY path',
                (run_id,),
            ).fetchall()
        return run_id, model, root, [FileEstimate(path, tokens) for path, tokens in items]


def format_report(model: str, estimates: list[FileEstimate]) -> str:
    width = max((len(item.path) for item in estimates), default=4)
    lines = [f'model: {model}']
    for item in estimates:
        lines.append(f'{item.path:<{width}}  {item.tokens:>7}')
    total = sum(item.tokens for item in estimates)
    label = 'total'
    lines.append(f'{label:<{width}}  {total:>7}')
    return chr(10).join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='tokest', description='Estimate tokens per file.')
    parser.add_argument('root', type=Path, help='file or directory to scan')
    parser.add_argument('--model', default='heuristic-v1', choices=sorted(HEURISTICS))
    parser.add_argument('--db', type=Path, default=DEFAULT_DB, help='SQLite history path')
    parser.add_argument('--json', action='store_true', help='print JSON instead of a table')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        estimates = collect(args.root, args.model)
    except OSError as exc:
        print(f'tokest: {exc}')
        return 2
    store = Store(args.db)
    run_id = store.save_run(args.model, str(args.root), estimates)
    if args.json:
        payload = {
            'run_id': run_id,
            'model': args.model,
            'root': str(args.root),
            'files': [{'path': item.path, 'tokens': item.tokens} for item in estimates],
            'total': sum(item.tokens for item in estimates),
        }
        print(json.dumps(payload, indent=2))
    else:
        print(format_report(args.model, estimates))
        print(f'saved run {run_id} to {args.db}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
