"""Block staged Python that breaks the package / enum conventions (AGENTS.md "Python conventions").

Enforced by the ``python-conventions`` pre-commit hook:

* every package directory under ``src/``, ``scripts/`` and ``tests/`` has an ``__init__.py`` (``src/`` itself is the source root, not a package);
* no ``StrEnum`` (3.11+ only; this repo targets 3.10+) -- use ``class X(str, Enum)``;
* a staged deletion of an ``__init__.py`` must not leave ``.py`` files behind in that directory (``--deletions`` mode; pre-commit does not pass
  deleted files as filenames, so it runs as a second hook with ``always_run``).

``StrEnum`` is found through the AST, so a mention in a string or comment is not a violation. Any violation exits 1.
Run directly; ``print`` is the pre-commit output contract, not a log line.
"""

from __future__ import annotations

import argparse
import ast
from pathlib import PurePosixPath

if __package__ in (None, ""):  # run as a script by pre-commit: sys.path[0] is this directory
    import staged_git
else:
    from scripts.dev.hooks import staged_git

SECTION = 'AGENTS.md "Python conventions"'
PACKAGE_ROOTS = ("src", "scripts", "tests")


def missing_inits(path: str, tracked: set[str]) -> list[str]:
    """Return the directories above ``path`` (inside a package root) that lack ``__init__.py`` in ``tracked``."""
    parts = PurePosixPath(path).parts
    if len(parts) < 2 or parts[0] not in PACKAGE_ROOTS or not path.endswith(".py"):
        return []
    first = 2 if parts[0] == "src" else 1  # src/ is the source root: its children are the top-level packages
    directories = ("/".join(parts[:depth]) for depth in range(first, len(parts)))
    return [d for d in directories if f"{d}/__init__.py" not in tracked]


def orphaning_deletions(deleted: list[str], tracked: set[str]) -> list[str]:
    """Return a violation per deleted package ``__init__.py`` whose directory still holds ``.py`` files in ``tracked``."""
    violations: list[str] = []
    for path in sorted(deleted):
        parts = PurePosixPath(path).parts
        if parts[-1:] != ("__init__.py",) or not parts or parts[0] not in PACKAGE_ROOTS:
            continue
        if len(parts) - 1 < (2 if parts[0] == "src" else 1):  # src/__init__.py: src/ is the source root, not a package
            continue
        directory = "/".join(parts[:-1])
        if any(t.startswith(f"{directory}/") and t.endswith(".py") for t in tracked):
            violations.append(
                f"{path}: deleted, but {directory}/ still holds .py files. Keep {path} (even a one-line comment) "
                f"or delete the whole package ({SECTION})."
            )
    return violations


def strenum_uses(path: str, content: str) -> list[str]:
    """Return a violation per ``StrEnum`` import, attribute access or base class in ``content``."""
    try:
        tree = ast.parse(content, filename=path)
    except SyntaxError as exc:
        return [
            f"{path}: cannot parse ({exc.msg}, line {exc.lineno}); fix the syntax error so the enum convention can be checked."
        ]
    violations: list[str] = []
    for node in ast.walk(tree):
        hit = (
            (isinstance(node, ast.ImportFrom) and any(a.name == "StrEnum" for a in node.names))
            or (isinstance(node, ast.Attribute) and node.attr == "StrEnum")
            or (isinstance(node, ast.Name) and node.id == "StrEnum")
        )
        if hit:
            violations.append(
                f"{path}:{node.lineno}: StrEnum is 3.11+ only (repo targets 3.10+). Use `class X(str, Enum)` instead ({SECTION})."
            )
    return violations


def check_files(contents: dict[str, str], tracked: set[str]) -> list[str]:
    """Run both rules over ``{path: content}`` given the set of tracked paths; one ``__init__`` violation per missing directory."""
    violations: list[str] = []
    seen: set[str] = set()
    for path in sorted(contents):
        if not path.endswith(".py"):
            continue
        for directory in missing_inits(path, tracked):
            if directory not in seen:
                seen.add(directory)
                violations.append(
                    f"{path}: package directory {directory}/ has no __init__.py. "
                    f"Add {directory}/__init__.py (even a one-line comment) ({SECTION})."
                )
        violations.extend(strenum_uses(path, contents[path]))
    return violations


def main(argv: list[str] | None = None) -> int:
    """Read each path's staged content and exit 1 if any violation was found."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="repo-relative paths (pre-commit passes the staged ones)")
    parser.add_argument(
        "--rev", default="", help="read content and the file list at this commit instead of the index (dry runs)"
    )
    parser.add_argument(
        "--deletions",
        action="store_true",
        help="instead of checking paths, flag staged deletions of an __init__.py whose package still has .py files",
    )
    parser.add_argument(
        "--diff-range", default="", help="with --deletions: take deleted files from this range, not the index"
    )
    args = parser.parse_args(argv)
    tracked = staged_git.list_files(args.rev)
    if args.deletions:
        violations = orphaning_deletions(staged_git.deleted_files(args.diff_range), tracked)
    else:
        contents = {p: staged_git.read_content(p, args.rev) for p in args.paths if p.endswith(".py")}
        violations = check_files(contents, tracked)
    for message in violations:
        print(message)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
