"""Shared reader for Claude Code session transcripts (JSONL)."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from typing import Any


class TranscriptInputError(ValueError):
    """Raised when a transcript file or line has an unexpected shape."""


_TURN_HEADING_LINE = re.compile(r"^(\\*)(### (?:User|Assistant))$", re.MULTILINE)
_TOOL_PREFIX_LINE = re.compile(r"^(\\*)- Tool: ", re.MULTILINE)
_ESCAPED_TOOL_PREFIX_LINE = re.compile(r"^\\(\\*)- Tool: ", re.MULTILINE)


def escape_turn_text(text: str) -> str:
    """Add one leading backslash to every ``### User`` / ``### Assistant`` line (already-backslashed ones too)."""
    return _TURN_HEADING_LINE.sub(lambda m: f"\\{m.group(1)}{m.group(2)}", text)


def unescape_turn_text(text: str) -> str:
    """Remove exactly one leading backslash from each escaped turn-heading line; the inverse of ``escape_turn_text``."""
    return _TURN_HEADING_LINE.sub(lambda m: f"{m.group(1)[1:]}{m.group(2)}", text)


def escape_tool_prefix(text: str) -> str:
    """Add one leading backslash to every ``- Tool: `` line (already-backslashed ones too)."""
    return _TOOL_PREFIX_LINE.sub(lambda m: f"\\{m.group(1)}- Tool: ", text)


def unescape_tool_prefix(text: str) -> str:
    """Remove exactly one leading backslash from each escaped ``- Tool: `` line; the inverse of ``escape_tool_prefix``."""
    return _ESCAPED_TOOL_PREFIX_LINE.sub(lambda m: f"{m.group(1)}- Tool: ", text)


def iter_json_records(lines: Iterable[str]) -> Iterator[tuple[int, Any]]:
    """Yield ``(line number, parsed JSON)`` for each non-blank line; raises on a malformed line naming its number."""
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            yield number, json.loads(line)
        except json.JSONDecodeError as exc:
            raise TranscriptInputError(f"transcript line {number} is not JSON: {exc}") from exc


def iter_tool_result_texts(lines: Iterable[str]) -> Iterator[str]:
    """Yield the text of every ``tool_result`` block in a transcript; raises on a malformed transcript line."""
    for _number, record in iter_json_records(lines):
        content = (record.get("message") or {}).get("content") if isinstance(record, dict) else None
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                inner = block.get("content")
                yield (
                    "".join(p.get("text", "") for p in inner if isinstance(p, dict))
                    if isinstance(inner, list)
                    else str(inner)
                )
