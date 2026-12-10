"""Report the token usage of Claude Code session transcripts.

Prints counts, sizes and tool names only. It never prints message text and never writes a file.
Only with ``--show-command`` it also prints the first 80 characters of each ``Bash`` command (TE-9).
Only with ``--show-path`` it also prints the repo-relative file path of each ``Read`` (TE-16).

Notes:
- ``--session-id`` looks in ``$CLAUDE_CONFIG_DIR/projects/*/``. When ``CLAUDE_CONFIG_DIR`` is not set, it uses ``~/.claude``.
- The id must match ``[A-Za-z0-9-]+``. More than one match across the projects is an error.
- A tool result that holds an image counts 0 characters, because only text parts have a size.
- A record with an unexpected shape stops the run with an error that names the line number.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _path in (REPO_ROOT, REPO_ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from scripts.transcripts.transcript_io import TranscriptInputError, iter_json_records  # noqa: E402
from src.lib.logging.setup import setup_logging  # noqa: E402 - needs the sys.path insert above

USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")

SESSION_ID_PATTERN = re.compile(r"[A-Za-z0-9-]+")

Record = tuple[int, Any]


def _shape_error(number: int) -> TranscriptInputError:
    return TranscriptInputError(f"transcript line {number} has an unexpected shape")


def _check_usage(number: int, message: dict[str, Any]) -> None:
    usage = message.get("usage")
    if usage is None:
        return
    if not isinstance(usage, dict):
        raise _shape_error(number)
    for key in USAGE_KEYS:
        value = usage.get(key)
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            raise _shape_error(number)


def _check_blocks(number: int, message: dict[str, Any]) -> None:
    content = message.get("content")
    for block in content if isinstance(content, list) else []:
        inner = block.get("content") if isinstance(block, dict) and block.get("type") == "tool_result" else None
        for part in inner if isinstance(inner, list) else []:
            if isinstance(part, dict) and "text" in part and not isinstance(part["text"], str):
                raise _shape_error(number)


def validate_records(records: Iterable[Record]) -> list[Record]:
    """Return the records as a list; raises ``TranscriptInputError`` naming the line of a wrongly shaped one."""
    checked = list(records)
    for number, record in checked:
        if not isinstance(record, dict) or "message" not in record:
            continue
        message = record["message"]
        if not isinstance(message, dict):
            raise _shape_error(number)
        if "id" in message and not isinstance(message["id"], str):
            raise _shape_error(number)
        _check_usage(number, message)
        _check_blocks(number, message)
    return checked


def _message(record: Any) -> dict[str, Any]:
    if not isinstance(record, dict) or record.get("type") != "assistant":
        return {}
    message = record.get("message")
    return message if isinstance(message, dict) else {}


def _usage_of(message: dict[str, Any]) -> dict[str, int]:
    usage = message.get("usage")
    usage = usage if isinstance(usage, dict) else {}
    return {key: int(usage.get(key) or 0) for key in USAGE_KEYS}


def _unique_messages(records: Iterable[Record]) -> list[dict[str, Any]]:
    """Assistant messages in first-seen order, one per ``message.id``, each the last record of its id."""
    order: list[Any] = []
    latest: dict[Any, dict[str, Any]] = {}
    for number, record in records:
        message = _message(record)
        if not message:
            continue
        key = message.get("id") or ("line", number)
        if key not in latest:
            order.append(key)
        latest[key] = message
    return [latest[key] for key in order]


def sum_usage(records: Iterable[Record]) -> dict[str, int]:
    """Add the four usage counts of the assistant messages, counting each ``message.id`` once."""
    total = dict.fromkeys(USAGE_KEYS, 0)
    for message in _unique_messages(records):
        for key, value in _usage_of(message).items():
            total[key] += value
    return total


def count_calls(records: Iterable[Record]) -> int:
    """Return the number of distinct ``message.id`` values of the assistant records (TE-12)."""
    return len(_unique_messages(records))


def first_turn_cost(records: Iterable[Record]) -> dict[str, int]:
    """Return the usage of the first assistant message (the fixed load of the session)."""
    messages = _unique_messages(records)
    return _usage_of(messages[0]) if messages else dict.fromkeys(USAGE_KEYS, 0)


def _result_size(block: dict[str, Any]) -> int:
    inner = block.get("content")
    if isinstance(inner, list):
        return sum(len(part.get("text", "")) for part in inner if isinstance(part, dict))
    return len(str(inner))


def largest_tool_results(records: Iterable[Record], n: int) -> list[tuple[str, int, int]]:
    """Return the ``n`` biggest ``tool_result`` blocks as (tool name, characters, line number)."""
    names: dict[str, str] = {}
    results: list[tuple[str, int, int]] = []
    for number, record in records:
        content = (record.get("message") or {}).get("content") if isinstance(record, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                names[str(block.get("id"))] = str(block.get("name", "unknown"))
            elif block.get("type") == "tool_result":
                name = names.get(str(block.get("tool_use_id")), "unknown")
                results.append((name, _result_size(block), number))
    return sorted(results, key=lambda item: item[1], reverse=True)[: max(n, 0)]


def command_heads(records: Iterable[Record], width: int = 80) -> dict[int, str]:
    """Map the line of each ``Bash`` tool result to the first ``width`` characters of its command (TE-9)."""
    commands: dict[str, str] = {}
    heads: dict[int, str] = {}
    for number, record in records:
        content = (record.get("message") or {}).get("content") if isinstance(record, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") == "Bash":
                command = (block.get("input") or {}).get("command", "")
                commands[str(block.get("id"))] = " ".join(str(command).split())[: max(width, 0)]
            elif block.get("type") == "tool_result" and str(block.get("tool_use_id")) in commands:
                heads[number] = commands[str(block.get("tool_use_id"))]
    return heads


def read_paths(records: Iterable[Record], root: Path | None = None) -> dict[int, str]:
    """Map the line of each ``Read`` tool result to the ``file_path`` of its call (TE-16).

    A path under ``root`` is shown relative to it. A ``Read`` with no ``file_path`` maps to ``?``.
    """
    paths: dict[str, str] = {}
    shown: dict[int, str] = {}
    for number, record in records:
        content = (record.get("message") or {}).get("content") if isinstance(record, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") == "Read":
                raw = (block.get("input") or {}).get("file_path")
                paths[str(block.get("id"))] = _relative(str(raw), root) if raw else "?"
            elif block.get("type") == "tool_result" and str(block.get("tool_use_id")) in paths:
                shown[number] = paths[str(block.get("tool_use_id"))]
    return shown


def _relative(raw: str, root: Path | None) -> str:
    if root is not None and Path(raw).is_relative_to(root):
        return str(Path(raw).relative_to(root))
    return raw


def resolve_session(session_id: str, config_dir: Path) -> Path:
    """Find ``<config_dir>/projects/*/<session_id>.jsonl``; raises ``TranscriptInputError`` when absent."""
    if not SESSION_ID_PATTERN.fullmatch(session_id):
        raise TranscriptInputError("session id is not valid")
    matches = sorted((config_dir / "projects").glob(f"*/{session_id}.jsonl"))
    if not matches:
        raise TranscriptInputError("no transcript found for the session id")
    if len(matches) > 1:
        raise TranscriptInputError("more than one transcript matches the session id")
    return matches[0]


def render_report(
    label: str,
    records: list[Record],
    top: int,
    show_command: bool = False,
    show_path: bool = False,
    root: Path | None = None,
) -> str:
    """Render one transcript as markdown tables of counts, sizes and tool names.

    With ``show_command``, a ``Bash`` row also shows the first 80 characters of its command.
    With ``show_path``, a ``Read`` row also shows its file path, relative to ``root`` when possible.
    """
    first, total = first_turn_cost(records), sum_usage(records)
    lines = [f"## {label}", "", "| count | first turn | total |", "| --- | ---: | ---: |"]
    lines += [f"| {key} | {first[key]} | {total[key]} |" for key in USAGE_KEYS]
    columns: list[tuple[str, dict[int, str]]] = []
    if show_command:
        columns.append(("command", command_heads(records)))
    if show_path:
        columns.append(("path", read_paths(records, root)))
    lines += [
        "",
        "| tool | characters | line |" + "".join(f" {title} |" for title, _ in columns),
        "| --- | ---: | ---: |" + " --- |" * len(columns),
    ]
    for name, size, number in largest_tool_results(records, top):
        extra = "".join(f" {cells.get(number, '')} |" for _, cells in columns)
        lines.append(f"| {name} | {size} | {number} |{extra}")
    return "\n".join(lines) + "\n"


def _read(path: Path) -> list[Record]:
    try:
        with path.open(encoding="utf-8") as handle:
            return validate_records(iter_json_records(handle))
    except (OSError, UnicodeDecodeError) as exc:
        raise TranscriptInputError(f"cannot read a transcript: {type(exc).__name__}") from exc


def main(argv: list[str] | None = None) -> int:
    setup_logging(level="ERROR", to_file=False)
    parser = argparse.ArgumentParser(description="Report the token usage of Claude Code session transcripts.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--transcript", action="append", type=Path, default=[], help="transcript JSONL (repeatable)")
    source.add_argument("--session-id", help="session id under $CLAUDE_CONFIG_DIR/projects/*/")
    parser.add_argument("--top", type=int, default=10, help="how many tool results to list")
    parser.add_argument("--show-command", action="store_true", help="show the first 80 characters of each Bash command")
    parser.add_argument("--show-path", action="store_true", help="show the repo-relative file path of each Read")
    args = parser.parse_args(argv)
    try:
        paths = list(args.transcript)
        if args.session_id:
            config_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
            paths.append(resolve_session(args.session_id, config_dir))
        reports = [
            render_report(f"Transcript {i}", _read(p), args.top, args.show_command, args.show_path, REPO_ROOT)
            for i, p in enumerate(paths, start=1)
        ]
    except TranscriptInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print("\n".join(reports), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
