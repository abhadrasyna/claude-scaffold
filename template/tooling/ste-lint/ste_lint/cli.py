"""Command line for ste-lint."""

from __future__ import annotations

import argparse
import sys
from fnmatch import fnmatch
from pathlib import Path

from ste_lint.checks import lint_text

IGNORE_FILE = ".ste-lint-ignore"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="ste-lint", description="Lint markdown files for STE rules.")
    parser.add_argument("files", nargs="+", metavar="FILE", help="markdown file to check")
    parser.add_argument("--warn-only", action="store_true", help="always exit 0")
    parser.add_argument(
        "--ignore", action="append", default=[], metavar="GLOB", help="skip files that match GLOB (repeatable)"
    )
    return parser.parse_args(argv)


def _read_ignore_file(path: Path) -> list[str]:
    """Return the globs in an ignore file, or an empty list when it does not exist."""
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def _is_ignored(path: str, globs: list[str]) -> bool:
    name = Path(path).name
    return any(fnmatch(path, g) or fnmatch(name, g) for g in globs)


def _lint_file(path: str) -> list[str]:
    """Return the output lines for one file. Raise OSError or UnicodeDecodeError on a bad file."""
    text = Path(path).read_text(encoding="utf-8")
    return [f"{path}:{f.line}: {f.code}: {f.message}" for f in lint_text(text)]


def main(argv: list[str] | None = None) -> int:
    """Run the linter. Return 0 for no findings, 1 for findings, 2 for a bad file."""
    args = _parse_args(argv)
    globs = list(args.ignore) + _read_ignore_file(Path(IGNORE_FILE))
    found = False
    failed = False
    for path in args.files:
        if _is_ignored(path, globs):
            continue
        if Path(path).suffix != ".md":
            print(f"note: {path}: skipped, only .md files are read", file=sys.stderr)
            continue
        try:
            lines = _lint_file(path)
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: {path}: {exc}", file=sys.stderr)
            failed = True
            continue
        found = found or bool(lines)
        for line in lines:
            print(line)
    if failed:
        return 2
    return 1 if found and not args.warn_only else 0
