"""Tests for scaffold_lib/config.py (no real system access)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scaffold_lib.config import load_config, parse_config
from scaffold_lib.paths import ConfigError

HOME = Path("/home/ann")
ENV = {"USERPROFILE": "C:/Users/ann"}
MINIMAL = "[install]\ntarget_repo = ~/work/p\n"


def test_minimal_config_uses_defaults() -> None:
    cfg = parse_config(MINIMAL, {}, HOME)
    assert cfg.target_repo == HOME / "work" / "p"
    assert cfg.claude_dir == HOME / ".claude"
    assert cfg.copilot_dir == HOME / ".copilot"
    assert parse_config(MINIMAL, {"COPILOT_HOME": "/x/cop"}, HOME).copilot_dir == Path("/x/cop")
    assert (cfg.user_level_scope, cfg.create_venv, cfg.git_init, cfg.python) == ("user", True, True, "python")


def test_full_config_with_windows_paths_and_comments() -> None:
    text = (
        "[install]\n; a comment\ntarget_repo = C:\\work\\p ; trailing comment\n"
        "claude_dir = %USERPROFILE%/.claude\nuser_level_scope = machine\n"
        "machine_dir = C:/Program Files/ClaudeCode\ncreate_venv = no\n"
    )
    cfg = parse_config(text, ENV, HOME)
    assert cfg.claude_dir == Path("C:/Users/ann/.claude")
    assert cfg.machine_dir == Path("C:/Program Files/ClaudeCode")
    assert cfg.create_venv is False
    assert str(cfg.target_repo).replace("\\", "/").endswith("work/p") or "work" in str(cfg.target_repo)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[other]\nx = 1\n", "no \\[install\\] section"),
        ("[install]\nproject_name = a\n", "target_repo is required"),
        ("[install]\ntarget_repo = /x\nuser_level_scope = world\n", "user_level_scope"),
        ("[install]\ntarget_repo = /x\nuser_level_scope = machine\n", "machine_dir is required"),
        ("[install]\ntarget_repo = /x\ncreate_venv = maybe\n", "true or false"),
        ("[install]\ntarget_repo = /x\ncolour = red\n", "unknown keys"),
        ("not ini at all", "not valid INI"),
    ],
)
def test_bad_config_raises(text: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        parse_config(text, {}, HOME)


def test_load_config_reads_a_file(tmp_path: Path) -> None:
    path = tmp_path / "scaffold.ini"
    path.write_text(MINIMAL, encoding="utf-8")
    assert load_config(path, {}, HOME).project_name == "my-project"


def test_load_config_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="does not exist"):
        load_config(tmp_path / "none.ini", {}, HOME)
