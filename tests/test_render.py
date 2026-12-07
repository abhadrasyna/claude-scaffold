"""Tests for scaffold_lib/render.py (no real system access)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scaffold_lib.paths import ConfigError
from scaffold_lib.render import render_precommit, render_settings, render_tokens

TEMPLATE = Path(__file__).resolve().parents[1] / "template"


def test_render_tokens_replaces_every_occurrence() -> None:
    assert render_tokens("{{A}} and {{A}} {{B}}", {"A": "1", "B": "2"}) == "1 and 1 2"


def test_render_tokens_unfilled_token_raises() -> None:
    with pytest.raises(ConfigError, match="MISSING"):
        render_tokens("x {{MISSING}}", {"A": "1"})


def test_settings_for_posix_have_no_shell_field() -> None:
    data = json.loads(render_settings((TEMPLATE / ".claude/settings.json.tmpl").read_text(encoding="utf-8"), windows=False))
    commands = [h for group in data["hooks"].values() for entry in group for h in entry["hooks"]]
    assert commands
    assert all("shell" not in h for h in commands)
    assert ".venv/bin/python" in commands[1]["command"]


def test_settings_for_windows_force_git_bash_and_use_scripts_folder() -> None:
    data = json.loads(render_settings((TEMPLATE / ".claude/settings.json.tmpl").read_text(encoding="utf-8"), windows=True))
    commands = [h for group in data["hooks"].values() for entry in group for h in entry["hooks"]]
    assert all(h["shell"] == "bash" for h in commands)
    assert ".venv/Scripts/python.exe" in commands[1]["command"]
    assert ".venv/bin" not in json.dumps(data)


def test_precommit_for_windows_uses_scripts_folder() -> None:
    text = render_precommit((TEMPLATE / ".pre-commit-config.yaml.tmpl").read_text(encoding="utf-8"), windows=True)
    assert ".venv/Scripts/ruff check" in text
    assert "{{" not in text and "entry: .venv/bin" not in text


def test_precommit_for_posix_uses_bin_folder() -> None:
    text = render_precommit((TEMPLATE / ".pre-commit-config.yaml.tmpl").read_text(encoding="utf-8"), windows=False)
    assert ".venv/bin/python -m pytest -q" in text
