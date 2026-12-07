"""Shared git I/O for the repo-convention pre-commit checks.

The checks themselves are pure functions over (path, content); this module is the only place that talks to git. It reads the *staged* (index)
content with ``git show :path``, never the working tree, so an unstaged fix cannot hide a violation in what is about to be committed.

``rev`` lets a check be dry-run against a commit instead of the index (``rev="HEAD"`` reads ``git show HEAD:path``); the default empty string
means the index. Path listings use ``-z`` (NUL-separated) so git never quotes unusual names such as non-ASCII ones.
"""

from __future__ import annotations

import subprocess  # nosec B404  # reason: only runs git with a fixed argv list, no shell


def run_git(args: list[str]) -> str:
    """Run ``git <args>`` and return stdout; raise ``RuntimeError`` (never return partial output) when git fails."""
    # Reason for the suppressions below: argv is a fixed list (no shell) and git is expected on PATH.
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)  # nosec B603 B607
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({result.returncode}): {result.stderr.strip()}")
    return result.stdout


def split_nul(output: str) -> list[str]:
    """Split ``-z`` git output on NUL, dropping the empty trailing field."""
    return [p for p in output.split("\0") if p]


def read_content(path: str, rev: str = "") -> str:
    """Return the content of ``path`` as staged (``rev=""``) or at ``rev``."""
    return run_git(["show", f"{rev}:{path}"])


def list_files(rev: str = "") -> set[str]:
    """Return every tracked path in the index (``rev=""``) or at ``rev``."""
    if rev:
        return set(split_nul(run_git(["ls-tree", "-r", "--name-only", "-z", rev])))
    return set(split_nul(run_git(["ls-files", "-z"])))


def _changed_files(diff_filter: str, diff_range: str) -> list[str]:
    """Paths matching ``--diff-filter`` in the index (default) or in ``diff_range``; renames are not detected."""
    args = ["diff", "--no-renames", f"--diff-filter={diff_filter}", "--name-only", "-z"]
    args += [diff_range] if diff_range else ["--cached"]
    return split_nul(run_git(args))


def added_files(diff_range: str = "") -> list[str]:
    """Return newly added paths: staged additions by default, or additions within ``diff_range`` (e.g. ``HEAD~3..HEAD``).

    ``--no-renames`` makes a renamed file count as an addition of its new path instead of hiding it.
    """
    return _changed_files("A", diff_range)


def deleted_files(diff_range: str = "") -> list[str]:
    """Return deleted paths: staged deletions by default, or deletions within ``diff_range``."""
    return _changed_files("D", diff_range)
