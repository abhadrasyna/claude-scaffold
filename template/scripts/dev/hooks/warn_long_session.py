"""Tool-neutral UserPromptSubmit hook: warn once when a session passes a call threshold (TE-12).

Wired in by ``.claude/settings.json``. Each call re-reads the whole context, so a long session costs more for every call. The hook counts the calls of the transcript with ``count_calls``.
At ``THRESHOLD`` calls or more, it prints one warning and writes the marker ``logs/warn-long-session-SESSION_ID.txt``. When the marker exists, the hook exits before it reads the transcript.
A transcript under ``MIN_BYTES`` is not parsed, because such a session cannot have ``THRESHOLD`` calls.

The hook never denies. A bad payload, a missing file or a malformed line prints nothing (exit 0). ``print`` is the hook output contract.

Known gap: Copilot CLI sends no ``transcript_path`` for this event (``knowledge/copilot-cli-compat.md``) and its transcript has no ``assistant`` records, so the hook only works under Claude Code.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # run as a script by the hook: sys.path[0] is this directory
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from payload import HookPayload, find_project_dir, log_hook_call
else:
    from scripts.dev.hooks.payload import HookPayload, find_project_dir, log_hook_call

from scripts.transcripts.session_token_usage import count_calls  # noqa: E402 - needs the sys.path insert above
from scripts.transcripts.transcript_io import TranscriptInputError, iter_json_records  # noqa: E402

THRESHOLD = 100
MIN_BYTES = 300_000
_UNSAFE_ID = re.compile(r"[^A-Za-z0-9_.-]")


def marker_path(log_dir: Path, session_id: str) -> Path:
    """Return the marker file of a session. Unsafe characters in the id become ``_``."""
    safe = _UNSAFE_ID.sub("_", session_id) or "unknown"
    return log_dir / f"warn-long-session-{safe}.txt"


def warning_text(calls: int) -> str:
    """Return the warning text for a session with ``calls`` calls."""
    return f"This session has {calls} calls and every call re-reads the whole context. Finish the open task, commit it and start a new session."


def build_output(text: str, copilot_native: bool) -> dict[str, Any]:
    """Return the output payload in the format of the calling tool."""
    if copilot_native:
        return {"additionalContext": text}
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}


def _is_copilot(data: Mapping[str, Any], env: Mapping[str, str]) -> bool:
    native = "hook_event_name" not in data and "transcript_path" not in data
    return native or bool(env.get("COPILOT_PROJECT_DIR") or env.get("COPILOT_HOOK_DIR"))


def _text_field(data: Mapping[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def count_transcript(transcript: Path) -> int | None:
    """Return the call count of a transcript, or None when it is too small, unreadable or malformed."""
    try:
        if transcript.stat().st_size < MIN_BYTES:
            return None
        with transcript.open(encoding="utf-8") as handle:
            return count_calls(iter_json_records(handle))
    except (OSError, ValueError, TypeError, TranscriptInputError):
        return None


def write_marker(marker: Path, calls: int) -> bool:
    """Write the marker file and return True. Return False on ``OSError`` so the hook stays silent and never repeats the warning."""
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(f"{calls}\n", encoding="utf-8")
    except (OSError, ValueError):
        return False
    return True


def main() -> int:
    """Read the hook JSON from stdin; print one warning for a long session. Always exits 0."""
    try:
        raw = sys.stdin.read()
        cwd = Path.cwd()
        data = json.loads(raw)
    except (ValueError, OSError):
        return 0  # fail open
    root = find_project_dir(os.environ, cwd)
    if not isinstance(data, dict):
        log_hook_call("warn_long_session", raw, None, os.environ, root)
        return 0
    copilot = _is_copilot(data, os.environ)
    event = HookPayload("UserPromptSubmit", None, None, root, copilot)
    log_hook_call("warn_long_session", raw, event, os.environ, root)
    path = _text_field(data, "transcript_path", "transcriptPath")
    if path is None:
        return 0
    marker = marker_path(root / "logs", _text_field(data, "session_id", "sessionId") or "unknown")
    if marker.exists():
        return 0
    calls = count_transcript(Path(path))
    if calls is None or calls < THRESHOLD:
        return 0
    if write_marker(marker, calls):
        print(json.dumps(build_output(warning_text(calls), copilot)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
