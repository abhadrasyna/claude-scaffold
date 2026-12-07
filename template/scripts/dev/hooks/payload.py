"""Tool-neutral hook payload adapter (CP-3): read a Claude Code or Copilot hook payload.

The Claude shape is `{"tool_name": "Bash", "tool_input": {"command": "ls"}}`. The Copilot native shape
is `{"toolName": "bash", "toolArgs": {...}}`, where `toolArgs` is a dict or a JSON string. The Copilot
shape comes from the CP-3 spec and the Copilot docs, not from an observed payload.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Copilot tool names (lower case) mapped to the Claude names the hooks match on.
_TOOL_NAMES = {"bash": "Bash", "edit": "Edit", "create": "Write", "write": "Write"}


class PayloadError(ValueError):
    """The hook payload is malformed or has no tool name. Callers fail open."""


@dataclass(frozen=True)
class HookPayload:
    tool_name: str
    command: str | None
    file_path: str | None
    project_dir: Path
    copilot_native: bool = False


def _normalise_tool_name(name: str) -> str:
    return _TOOL_NAMES.get(name.lower(), name)


def _tool_args(data: dict[str, Any]) -> dict[str, Any]:
    args = data.get("tool_input", data.get("toolArgs"))
    if args is None:
        return {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError as exc:
            raise PayloadError(f"toolArgs is not valid JSON: {exc}") from exc
    if not isinstance(args, dict):
        raise PayloadError("tool arguments are not an object")
    return args


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def find_project_dir(env: Mapping[str, str], cwd: Path) -> Path:
    """Return CLAUDE_PROJECT_DIR, else COPILOT_PROJECT_DIR, else the nearest ancestor of cwd with .git, else cwd."""
    configured = env.get("CLAUDE_PROJECT_DIR") or env.get("COPILOT_PROJECT_DIR")
    if configured:
        return Path(configured)
    cwd = cwd.resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / ".git").exists():
            return candidate
    return cwd


def _is_copilot(data: dict[str, Any], env: Mapping[str, str]) -> bool:
    """Return True for a `toolName` payload or a hook process env that has COPILOT_PROJECT_DIR or COPILOT_HOOK_DIR."""
    return "tool_name" not in data or bool(env.get("COPILOT_PROJECT_DIR") or env.get("COPILOT_HOOK_DIR"))


def parse_payload(raw: str, env: Mapping[str, str], cwd: Path) -> HookPayload:
    """Parse raw hook JSON into a HookPayload. Raise PayloadError on bad input. No I/O."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PayloadError(f"payload is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise PayloadError("payload is not a JSON object")
    name = data.get("tool_name", data.get("toolName"))
    if not isinstance(name, str) or not name:
        raise PayloadError("payload has no tool name")
    args = _tool_args(data)
    file_path = _str_or_none(args.get("file_path", args.get("path")))
    return HookPayload(
        tool_name=_normalise_tool_name(name),
        command=_str_or_none(args.get("command")),
        file_path=file_path,
        project_dir=find_project_dir(env, cwd),
        copilot_native=_is_copilot(data, env),
    )


def _top_level_keys(raw: str) -> list[str]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, dict):
        return []
    return ["".join(str(key).split()) for key in data]


def _shape(payload: HookPayload | None) -> str:
    if payload is None:
        return "invalid"
    return "copilot" if payload.copilot_native else "claude"


def log_hook_call(hook: str, raw: str, payload: HookPayload | None, env: Mapping[str, str], root: Path) -> None:
    """Append one line to <root>/logs/hook-calls.log. Names only, never values. Swallow every OSError and ValueError."""
    shape = _shape(payload)
    keys = ",".join(_top_level_keys(raw)) if payload is not None else ""
    env_names = ",".join(n for n in ("CLAUDE_PROJECT_DIR", "COPILOT_PROJECT_DIR") if env.get(n))
    tool = "".join(payload.tool_name.split()) if payload is not None else "none"
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    line = f"{stamp} {hook} {tool} {shape} keys={keys} env={env_names}\n"
    try:
        log_dir = root / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "hook-calls.log").open("a", encoding="utf-8", errors="backslashreplace") as handle:
            handle.write(line)
    except (OSError, ValueError):
        return
