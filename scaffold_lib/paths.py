"""Path helpers for Linux, macOS and Windows. Every function takes the environment and the home folder as arguments, so a test needs no real system."""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

_VAR = re.compile(r"%(?P<win>[A-Za-z_][A-Za-z0-9_]*)%|\$\{(?P<brace>[A-Za-z_][A-Za-z0-9_]*)\}|\$(?P<plain>[A-Za-z_][A-Za-z0-9_]*)")


class ConfigError(ValueError):
    """Raised when the configuration file or one of its values is not valid."""


def expand_path(raw: str, env: Mapping[str, str], home: Path) -> Path:
    """Expand ``~``, ``%VAR%``, ``$VAR`` and ``${VAR}`` in ``raw`` and return the path.

    Both ``/`` and ``\\`` are accepted. Raises ``ConfigError`` for an empty value or an unknown variable.
    """
    text = raw.strip().strip('"').strip("'")
    if not text:
        raise ConfigError("a path value is empty")

    def replace(match: re.Match[str]) -> str:
        name = match.group("win") or match.group("brace") or match.group("plain")
        if name not in env:
            raise ConfigError(f"the variable {name} is not set (in the value {raw!r})")
        return env[name]

    text = _VAR.sub(replace, text)
    if text == "~" or text.startswith(("~/", "~\\")):
        text = str(home) + text[1:]
    return Path(text)


def default_claude_dir(env: Mapping[str, str], home: Path) -> Path:
    """Return the Claude Code user folder: ``CLAUDE_CONFIG_DIR`` when it is set, otherwise ``~/.claude``."""
    configured = env.get("CLAUDE_CONFIG_DIR", "").strip()
    return expand_path(configured, env, home) if configured else home / ".claude"


def default_copilot_dir(env: Mapping[str, str], home: Path) -> Path:
    """Return the Copilot CLI user folder: ``COPILOT_HOME`` when it is set, otherwise ``~/.copilot``."""
    configured = env.get("COPILOT_HOME", "").strip()
    return expand_path(configured, env, home) if configured else home / ".copilot"


def venv_python_rel(windows: bool) -> str:
    """Return the path of the project Python, relative to the project folder, with forward slashes (they work in Git Bash)."""
    return ".venv/Scripts/python.exe" if windows else ".venv/bin/python"


def venv_bin_rel(windows: bool) -> str:
    """Return the tool folder of the project ``.venv``, relative to the project folder."""
    return ".venv/Scripts" if windows else ".venv/bin"
