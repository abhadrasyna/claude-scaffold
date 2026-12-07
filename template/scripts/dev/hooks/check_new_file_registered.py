"""Block newly added notes and CLIs that the two indexes do not name (AGENTS.md Step 5a).

Enforced by the ``new-file-registered`` pre-commit hook. A file added (``git diff --cached --diff-filter=A``) must follow two rules.
A new ``knowledge/<name>.md``, other than ``README.md``, must appear by file name in ``knowledge/README.md``. A new CLI under ``scripts/``,
at any depth, must appear by full path in ``SCRIPTS.md``. A CLI is a ``.py`` file, other than ``__init__.py``, that holds the
``if __name__ == "__main__"`` guard. A helper module without that guard needs no entry. A new file under ``src/`` needs no entry.
Both indexes are read from the index, so an entry added in the same commit counts. Any violation exits 1.
Run directly; ``print`` is the pre-commit output contract, not a log line.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable
from pathlib import PurePosixPath

if __package__ in (None, ""):  # run as a script by pre-commit: sys.path[0] is this directory
    import staged_git
else:
    from scripts.dev.hooks import staged_git

SECTION = "AGENTS.md Step 5a"
KNOWLEDGE_INDEX = "knowledge/README.md"
MAIN_GUARD = re.compile(r"""^if\s+__name__\s*==\s*["']__main__["']\s*:""", re.MULTILINE)


def mentions(path: str, text: str) -> bool:
    """True when ``path`` appears in ``text`` on token boundaries (``tests/unit/scripts/fetch.py`` does not mention ``scripts/fetch.py``)."""
    return re.search(rf"(?<![\w/.-]){re.escape(path)}(?![\w.-])", text) is not None


def _is_knowledge_note(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return len(parts) == 2 and parts[0] == "knowledge" and path.endswith(".md") and parts[1] != "README.md"


def _is_script_candidate(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return len(parts) >= 2 and parts[0] == "scripts" and path.endswith(".py") and parts[-1] != "__init__.py"


def find_unregistered(
    added: list[str], knowledge_index: str, scripts_md: str, read_source: Callable[[str], str]
) -> list[str]:
    """Return a violation per added note missing from ``knowledge_index`` or per added CLI missing from ``scripts_md``.

    ``read_source`` returns the content of an added ``scripts/`` file. It is called only for ``.py`` files under ``scripts/``.
    """
    violations: list[str] = []
    for path in sorted(added):
        if _is_knowledge_note(path) and not mentions(PurePosixPath(path).name, knowledge_index):
            violations.append(
                f"{path}: new note has no line in {KNOWLEDGE_INDEX}. Add a one-line entry that names the file ({SECTION})."
            )
        elif _is_script_candidate(path) and MAIN_GUARD.search(read_source(path)) and not mentions(path, scripts_md):
            violations.append(
                f"{path}: new script has no SCRIPTS.md entry. Add a `## `{path}`` section (purpose, inputs, output) to SCRIPTS.md ({SECTION})."
            )
    return violations


def main(argv: list[str] | None = None) -> int:
    """Read the staged indexes and the added-file list; exit 1 if any violation was found."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", default="", help="read the files at this commit instead of the index (dry runs)")
    parser.add_argument(
        "--diff-range", default="", help="take added files from this range (e.g. HEAD~3..HEAD) instead of the index"
    )
    args = parser.parse_args(argv)
    if args.rev and not args.diff_range:
        parser.error("--rev requires --diff-range (a dry run reads both the doc files and the added files at a commit)")
    added = staged_git.added_files(args.diff_range)
    knowledge_index = staged_git.read_content(KNOWLEDGE_INDEX, args.rev)
    scripts_md = staged_git.read_content("SCRIPTS.md", args.rev)
    violations = find_unregistered(added, knowledge_index, scripts_md, lambda p: staged_git.read_content(p, args.rev))
    for message in violations:
        print(message)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
