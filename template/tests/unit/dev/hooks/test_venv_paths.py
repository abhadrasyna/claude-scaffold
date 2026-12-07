"""Tests for scripts/dev/hooks/venv_paths.py (no network)."""

from __future__ import annotations

from pathlib import Path

from scripts.dev.hooks.venv_paths import is_windows, venv_bin


def test_posix_tool_is_in_bin_without_suffix(tmp_path: Path) -> None:
    assert venv_bin(tmp_path, "ruff", windows=False) == str(tmp_path / ".venv" / "bin" / "ruff")


def test_windows_tool_is_in_scripts_with_exe_suffix(tmp_path: Path) -> None:
    assert venv_bin(tmp_path, "python", windows=True) == str(tmp_path / ".venv" / "Scripts" / "python.exe")


def test_default_follows_the_current_system(tmp_path: Path) -> None:
    assert venv_bin(tmp_path, "python") == venv_bin(tmp_path, "python", windows=is_windows())
