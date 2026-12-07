"""Tests for scaffold_lib/paths.py (no real system access)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scaffold_lib.paths import ConfigError, default_claude_dir, expand_path, venv_bin_rel, venv_python_rel

HOME = Path("/home/ann")


def test_tilde_expands_to_home() -> None:
    assert expand_path("~/work", {}, HOME) == HOME / "work"


def test_windows_style_variable_expands_on_any_system() -> None:
    assert expand_path("%USERPROFILE%/.claude", {"USERPROFILE": "C:/Users/ann"}, HOME) == Path("C:/Users/ann/.claude")


def test_dollar_and_brace_variables_expand() -> None:
    env = {"A": "/x", "B": "y"}
    assert expand_path("$A/${B}", env, HOME) == Path("/x/y")


def test_quotes_around_the_value_are_removed() -> None:
    assert expand_path('"/tmp/a b"', {}, HOME) == Path("/tmp/a b")


def test_unknown_variable_raises() -> None:
    with pytest.raises(ConfigError, match="NOPE"):
        expand_path("%NOPE%/x", {}, HOME)


def test_empty_value_raises() -> None:
    with pytest.raises(ConfigError, match="empty"):
        expand_path("  ", {}, HOME)


def test_default_claude_dir_uses_the_environment_variable() -> None:
    assert default_claude_dir({"CLAUDE_CONFIG_DIR": "~/.claude-work"}, HOME) == HOME / ".claude-work"


def test_default_claude_dir_falls_back_to_dot_claude() -> None:
    assert default_claude_dir({}, HOME) == HOME / ".claude"


def test_venv_paths_per_system() -> None:
    assert venv_python_rel(False) == ".venv/bin/python"
    assert venv_python_rel(True) == ".venv/Scripts/python.exe"
    assert venv_bin_rel(True) == ".venv/Scripts"
