"""Fill the tokens of the template files: ``{{PROJECT_NAME}}``, ``{{PYTHON}}``, ``{{VENV_PY}}`` and ``{{VENV_BIN}}``."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from scaffold_lib.paths import ConfigError, venv_bin_rel, venv_python_rel

_TOKEN = re.compile(r"\{\{[A-Z_]+\}\}")


def render_tokens(text: str, tokens: Mapping[str, str]) -> str:
    """Replace each ``{{NAME}}`` with ``tokens[NAME]``. Raises ``ConfigError`` when a token has no value."""
    for name, value in tokens.items():
        text = text.replace("{{" + name + "}}", value)
    left = _TOKEN.findall(text)
    if left:
        raise ConfigError(f"unfilled tokens in a template: {', '.join(sorted(set(left)))}")
    return text


def _walk(node: Any, tokens: Mapping[str, str]) -> Any:
    if isinstance(node, str):
        return render_tokens(node, tokens)
    if isinstance(node, list):
        return [_walk(item, tokens) for item in node]
    if isinstance(node, dict):
        return {key: _walk(value, tokens) for key, value in node.items()}
    return node


def _add_shell(node: Any) -> None:
    """Add ``"shell": "bash"`` to each command hook, so Git Bash runs it on Windows."""
    if isinstance(node, dict):
        if node.get("type") == "command":
            node["shell"] = "bash"
        for value in node.values():
            _add_shell(value)
    elif isinstance(node, list):
        for item in node:
            _add_shell(item)


def render_settings(template_text: str, windows: bool) -> str:
    """Return the text of ``.claude/settings.json``. On Windows each command hook runs in Git Bash."""
    data = _walk(json.loads(template_text), {"VENV_PY": venv_python_rel(windows)})
    if windows:
        _add_shell(data.get("hooks", {}))
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def render_precommit(template_text: str, windows: bool) -> str:
    """Return the text of ``.pre-commit-config.yaml``."""
    tokens = {"PYTHON": venv_python_rel(windows), "VENV_BIN": venv_bin_rel(windows)}
    return render_tokens(template_text, tokens)
