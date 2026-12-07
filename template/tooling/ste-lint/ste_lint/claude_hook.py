"""Claude Code PostToolUse hook for Edit|Write: lint the markdown file that was just edited.

Reads the hook JSON on stdin (``tool_input.file_path``). Prints one ``additionalContext`` JSON only when the file has findings. Never prints file contents. Always exits 0.
"""

from __future__ import annotations

import bisect
import json
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ste_lint.checks import Finding

MAX_FINDINGS = 10


def build_message(findings: list[Finding], path: str) -> str | None:
    """Return the message for ``findings`` in ``path``, or ``None`` when there are none."""
    if not findings:
        return None
    lines = [f"ste-lint findings in {path}:"]
    lines += [f"{f.line}: {f.code}: {f.message}" for f in findings[:MAX_FINDINGS]]
    if len(findings) > MAX_FINDINGS:
        lines.append(f"({len(findings) - MAX_FINDINGS} more)")
    return "\n".join(lines)


def _relative(target: Path, root: Path) -> str | None:
    """Return the path relative to ``root`` in posix form, or ``None`` when it is outside ``root``."""
    try:
        return target.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None


def edited_line_ranges(text: str, new_string: str) -> list[tuple[int, int]]:
    """Return the 1-based (start, end) line range of every occurrence of ``new_string`` in ``text``."""
    if not new_string:
        return []
    lines = text.splitlines(keepends=True)
    starts = []
    offset = 0
    for line in lines:
        starts.append(offset)
        offset += len(line)
    paragraph_start = _paragraph_starts(lines)
    kept_length = max(len(new_string.rstrip("\n")), 1)
    ranges = []
    start = text.find(new_string)
    while start != -1:
        first = bisect.bisect_right(starts, start)
        last = max(first, bisect.bisect_right(starts, start + kept_length - 1))
        ranges.append((paragraph_start[first - 1] + 1 if first else 1, last))
        start = text.find(new_string, start + len(new_string))
    return ranges


def _paragraph_starts(lines: list[str]) -> list[int]:
    """Return, per 0-based line index, the 0-based index of the first line of its paragraph."""
    result = []
    current = 0
    for index in range(len(lines)):
        if index == 0 or not lines[index - 1].strip():
            current = index
        result.append(current)
    return result


def _message_for(file_path: str, root: Path, new_string: str = "") -> str | None:
    # Imported here so a broken checks.py or cli.py is caught by main() and still exits 0.
    from ste_lint.checks import lint_text
    from ste_lint.cli import IGNORE_FILE, _is_ignored, _read_ignore_file

    target = Path(file_path)
    if target.suffix != ".md" or not target.is_file():
        return None
    rel = _relative(target, root)
    if rel is not None and _is_ignored(rel, _read_ignore_file(root / IGNORE_FILE)):
        return None
    text = target.read_text(encoding="utf-8")
    findings = lint_text(text)
    ranges = edited_line_ranges(text, new_string)
    if ranges:
        wanted = {n for lo, hi in ranges for n in range(lo, hi + 1)}
        findings = [f for f in findings if f.line in wanted]
    return build_message(findings, rel or str(target))


def main() -> int:
    """Read the hook JSON from stdin and print a note if the file has findings. Always exits 0."""
    try:
        tool_input = json.loads(sys.stdin.read())["tool_input"]
        file_path = tool_input["file_path"]
        new_string = tool_input.get("new_string")
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
        message = (
            _message_for(file_path, root, new_string if isinstance(new_string, str) else "")
            if isinstance(file_path, str)
            else None
        )
    except Exception:  # noqa: BLE001 - a hook must never block an edit
        return 0
    if message:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
