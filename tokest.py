'''Estimate token counts per file with a pluggable heuristic.'''
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    estimates = collect(args.root, args.model)
    print(format_report(args.model, estimates))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
