"""Tool-neutral PostToolUse hook for Edit|Write (Claude Code and Copilot CLI): reflow / format / lint the file that was just edited (CG-4).

Wired in by ``.claude/settings.json``. Reads the hook JSON on stdin (``tool_input.file_path``) and runs, with the project's ``.venv`` tools:

* ``*.md`` -- ``scripts/dev/reflow_md.py`` (in place), then ``scripts/dev/hooks/check_md_line_length.py``;
* ``*.py`` -- ``ruff format``, then ``ruff check --output-format concise``.

Prints one ``additionalContext`` JSON only when something noteworthy happened (file rewritten, findings remain, tool missing or timed out); otherwise prints nothing.
Only paths and tool summaries are emitted, never file contents. Always exits 0: a hook failure must not break the session. ``print`` is the hook output contract.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # run as a script by the hook: sys.path[0] is this directory
    from payload import HookPayload, PayloadError, find_project_dir, log_hook_call, parse_payload
    from venv_paths import venv_bin
else:
    from scripts.dev.hooks.payload import HookPayload, PayloadError, find_project_dir, log_hook_call, parse_payload
    from scripts.dev.hooks.venv_paths import venv_bin

TIMEOUT_SECONDS = 60
MAX_LINES = 20
MAX_CHARS = 2000


def commands_for(path: str, root: Path | None = None) -> list[list[str]]:
    """Return the argv lists to run for ``path`` (by suffix); the first one may rewrite the file in place."""
    root = root or Path.cwd()
    suffix = Path(path).suffix.lower()
    python = venv_bin(root, "python")
    ruff = venv_bin(root, "ruff")
    if suffix == ".md":
        return [
            [python, "scripts/dev/reflow_md.py", path],
            [python, "scripts/dev/hooks/check_md_line_length.py", path],
        ]
    if suffix == ".py":
        return [[ruff, "format", path], [ruff, "check", path, "--output-format", "concise"]]
    return []


def cap_output(text: str) -> str:
    """Trim tool output to ``MAX_LINES`` lines and ``MAX_CHARS`` characters."""
    lines = text.strip().splitlines()
    clipped = "\n".join(lines[:MAX_LINES])
    if len(lines) > MAX_LINES or len(clipped) > MAX_CHARS:
        return clipped[:MAX_CHARS] + "\n[output truncated]"
    return clipped


def resolve_target(file_path: str, root: Path) -> Path | None:
    """Return the absolute path if it is an existing file inside ``root``, else ``None``."""
    candidate = Path(file_path)
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    if not candidate.is_file() or not candidate.is_relative_to(root.resolve()):
        return None
    return candidate


def _run(argv: list[str], root: Path) -> tuple[int | None, str]:
    """Run ``argv`` (no shell); return ``(returncode, output)`` or ``(None, reason)`` for a missing tool / timeout."""
    try:
        proc = subprocess.run(  # nosec B603
            argv, cwd=root, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False
        )
    except FileNotFoundError:
        return None, f"{Path(argv[0]).name} not found"
    except subprocess.TimeoutExpired:
        return None, f"{Path(argv[0]).name} timed out after {TIMEOUT_SECONDS}s"
    except OSError as exc:
        return None, f"{Path(argv[0]).name} failed to start ({exc.strerror})"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def process(target: Path, root: Path) -> list[str]:
    """Run the commands for ``target``; return the context notes worth reporting (empty when nothing noteworthy)."""
    rel = target.relative_to(root.resolve()).as_posix()
    commands = commands_for(str(target), root)
    notes: list[str] = []
    for index, argv in enumerate(commands):
        before = target.read_bytes() if index == 0 else b""
        code, output = _run(argv, root)
        tool = Path(argv[0]).stem if Path(argv[0]).stem == "ruff" else Path(argv[1]).name
        if code is None:
            notes.append(f"post-edit hook: {output} ({rel})")
            continue
        if index == 0 and target.read_bytes() != before:
            notes.append(f"{'reflowed' if target.suffix.lower() == '.md' else 'ruff-formatted'} {rel}")
        if code != 0:
            notes.append(f"{tool} findings in {rel}:\n{cap_output(output)}")
    return notes


def _context_output(text: str, copilot_native: bool) -> dict[str, Any]:
    """Return the context JSON: top-level for a Copilot payload, ``hookSpecificOutput`` otherwise."""
    if copilot_native:
        return {"additionalContext": text}
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}


def main() -> int:
    """Read the hook JSON from stdin and print an ``additionalContext`` note if anything is noteworthy. Always exits 0."""
    try:
        raw = sys.stdin.read()
        cwd = Path.cwd()
    except (ValueError, OSError):
        return 0  # fail open: unreadable stdin or a missing cwd must not break the session
    try:
        payload: HookPayload | None = parse_payload(raw, os.environ, cwd)
    except PayloadError:
        payload = None  # fail open: a malformed hook payload must not break the session
    root = payload.project_dir if payload else find_project_dir(os.environ, cwd)
    log_hook_call("post_edit", raw, payload, os.environ, root)
    if payload is None or payload.file_path is None or payload.tool_name not in {"Edit", "Write"}:
        return 0
    try:
        target = resolve_target(payload.file_path, root)
        notes = process(target, root) if target else []
    except (ValueError, KeyError, TypeError, OSError):
        return 0
    if notes:
        print(json.dumps(_context_output("\n".join(notes), payload.copilot_native)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
