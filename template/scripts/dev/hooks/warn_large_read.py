"""Tool-neutral PreToolUse hook for Read and Bash: ask before a whole-file read of a large file (TE-7).

Wired in by ``.claude/settings.json``. A whole-file ``Read`` (no ``offset``, no ``limit``) or a Bash ``cat FILE`` (no pipe, no redirect) of a regular file over ``LIMIT_BYTES`` prints a
``permissionDecision: ask`` payload. The hook keeps each asked path with its modification time in ``logs/warn-large-read-SESSION_ID.txt``. A second whole-file read of a recorded path asks again
("already read in this session, unchanged") when the modification time is the same. When the file changed, the hook prints nothing and updates the record.

The hook never denies. A bad payload, a missing file or a file that is not a regular file prints nothing (exit 0). ``print`` is the hook output contract.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # run as a script by the hook: sys.path[0] is this directory
    from guard_bash import _ask_output
    from payload import HookPayload, PayloadError, find_project_dir, log_hook_call, parse_payload
else:
    from scripts.dev.hooks.guard_bash import _ask_output
    from scripts.dev.hooks.payload import HookPayload, PayloadError, find_project_dir, log_hook_call, parse_payload

LIMIT_BYTES = 30_000
_SHELL_SYNTAX = re.compile(r"[|<>&;$`()\n]")
_UNSAFE_ID = re.compile(r"[^A-Za-z0-9_.-]")
_SCOPE_KEYS = ("offset", "limit", "pages")
_NON_TEXT_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb"})


def cat_target(command: str) -> str | None:
    """Return FILE for a command of the form ``cat FILE`` without pipe or redirect, else None."""
    if _SHELL_SYNTAX.search(command):
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    if len(words) != 2 or words[0] != "cat" or words[1].startswith("-"):
        return None
    return words[1]


def record_path(log_dir: Path, session_id: str) -> Path:
    """Return the record file of a session. Unsafe characters in the id become ``_``."""
    safe = _UNSAFE_ID.sub("_", session_id) or "unknown"
    return log_dir / f"warn-large-read-{safe}.txt"


def load_record(record: Path) -> dict[str, int]:
    """Return ``{path: mtime_ns}`` from a record file. A missing or unreadable file gives an empty dict."""
    try:
        text = record.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return {}
    entries: dict[str, int] = {}
    for line in text.splitlines():
        stamp, _, path = line.partition("\t")
        if path and stamp.isdigit():
            entries[path] = int(stamp)
    return entries


def save_record(record: Path, entries: dict[str, int]) -> None:
    """Write the record file. Swallow ``OSError`` so a log problem never blocks a session."""
    lines = [f"{stamp}\t{path}" for path, stamp in entries.items()]
    try:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except (OSError, ValueError):
        return


def decide(path: Path, log_dir: Path, session_id: str) -> str | None:
    """Return the ask reason for a whole-file read of ``path``, or None to allow. Update the record."""
    try:
        info = path.stat()
    except (OSError, ValueError):
        return None
    if not path.is_file() or info.st_size <= LIMIT_BYTES:
        return None
    key = str(path.resolve())
    record = record_path(log_dir, session_id)
    entries = load_record(record)
    previous = entries.get(key)
    entries[key] = info.st_mtime_ns
    if previous is not None and previous != info.st_mtime_ns:
        save_record(record, entries)
        return None
    if previous is None:
        save_record(record, entries)
        return f"{path.name} is {info.st_size} bytes (limit {LIMIT_BYTES}): use grep, or Read with offset and limit"
    return f"{path.name} was already read in this session, unchanged ({info.st_size} bytes): use grep, or Read with offset and limit"


def _raw_fields(raw: str) -> tuple[bool, str, str | None]:
    """Return ``(is_scoped, session_id, cwd)`` from the raw payload. ``is_scoped`` is true for ``offset``, ``limit`` or ``pages``."""
    try:
        data: Any = json.loads(raw)
    except json.JSONDecodeError:
        return False, "unknown", None
    if not isinstance(data, dict):
        return False, "unknown", None
    args = data.get("tool_input", data.get("toolArgs"))
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {}
    scoped = isinstance(args, dict) and any(args.get(key) is not None for key in _SCOPE_KEYS)
    session = data.get("session_id", data.get("sessionId"))
    cwd = data.get("cwd")
    return (
        scoped,
        session if isinstance(session, str) and session else "unknown",
        cwd if isinstance(cwd, str) and cwd else None,
    )


def target_file(payload: HookPayload, scoped: bool, cwd: Path) -> Path | None:
    """Return the file a whole-file read targets, or None when the call is not a whole-file read."""
    if payload.tool_name == "Read":
        name = None if scoped else payload.file_path
    elif payload.tool_name == "Bash" and payload.command is not None:
        name = cat_target(payload.command)
    else:
        name = None
    if not name or Path(name).suffix.lower() in _NON_TEXT_SUFFIXES:
        return None
    return Path(name) if os.path.isabs(name) else cwd / name


def main() -> int:
    """Read the hook JSON from stdin; print an ``ask`` payload for a large whole-file read. Always exits 0."""
    try:
        raw = sys.stdin.read()
        cwd = Path.cwd()
    except (ValueError, OSError):
        return 0  # fail open
    try:
        payload: HookPayload | None = parse_payload(raw, os.environ, cwd)
    except PayloadError:
        payload = None  # fail open
    root = payload.project_dir if payload else find_project_dir(os.environ, cwd)
    log_hook_call("warn_large_read", raw, payload, os.environ, root)
    if payload is None:
        return 0
    scoped, session_id, payload_cwd = _raw_fields(raw)
    path = target_file(payload, scoped, Path(payload_cwd) if payload_cwd else cwd)
    if path is None:
        return 0
    reason = decide(path, root / "logs", session_id)
    if reason:
        print(json.dumps(_ask_output(reason, payload.copilot_native)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
