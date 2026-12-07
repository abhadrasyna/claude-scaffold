"""Fail a commit when the staged ``CONTEXT.md`` is larger than 5,000 bytes.

Enforced by the ``context-size`` pre-commit hook. ``CONTEXT.md`` loads at the start of every session, so its size is a token cost. The hook reads
the staged (index) content, never the working tree. When ``CONTEXT.md`` is not staged, the hook exits 0.

Run directly; ``print`` is the pre-commit output contract, not a log line.
"""

from __future__ import annotations

if __package__ in (None, ""):  # run as a script by pre-commit: sys.path[0] is this directory
    import staged_git
else:
    from scripts.dev.hooks import staged_git

CONTEXT_PATH = "CONTEXT.md"
MAX_BYTES = 5_000
ARCHIVE_PATH = "docs/archive/context-history.md"


def check(text: str) -> list[str]:
    """Return one message when ``text`` is over ``MAX_BYTES`` in UTF-8, else an empty list."""
    size = len(text.encode("utf-8"))
    if size <= MAX_BYTES:
        return []
    return [
        f"{CONTEXT_PATH} is {size} bytes, over the limit of {MAX_BYTES} bytes. "
        f"Move old history to {ARCHIVE_PATH} and keep only the current state."
    ]


def _context_is_staged() -> bool:
    """True when ``CONTEXT.md`` is in the index diff (added, modified or renamed in)."""
    staged = staged_git.split_nul(staged_git.run_git(["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]))
    return CONTEXT_PATH in staged


def main() -> int:
    """Check the staged ``CONTEXT.md``; return 1 when it is too large, else 0."""
    if not _context_is_staged():
        return 0
    messages = check(staged_git.read_content(CONTEXT_PATH))
    for message in messages:
        print(message)
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(main())
