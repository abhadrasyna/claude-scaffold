"""Tests for scripts/dev/tasks.py (no network, no real subprocess)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.dev.tasks import build_commands, run_task


def test_lint_uses_the_posix_ruff(tmp_path: Path) -> None:
    cmds = build_commands("lint", tmp_path, windows=False)
    assert cmds == [[str(tmp_path / ".venv" / "bin" / "ruff"), "check", "src", "scripts", "tests"]]


def test_lint_uses_the_windows_ruff(tmp_path: Path) -> None:
    cmds = build_commands("lint", tmp_path, windows=True)
    assert cmds[0][0] == str(tmp_path / ".venv" / "Scripts" / "ruff.exe")


def test_test_task_adds_the_path_and_runs_the_ste_lint_suite(tmp_path: Path) -> None:
    cmds = build_commands("test", tmp_path, windows=False, test_path="tests/unit/x.py")
    assert cmds[0][-1] == "tests/unit/x.py"
    assert "tooling/ste-lint/pytest.ini" in cmds[1]


def test_all_joins_lint_typecheck_and_test(tmp_path: Path) -> None:
    assert len(build_commands("all", tmp_path, windows=False)) == 4


def test_unknown_task_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown task"):
        build_commands("deploy", tmp_path)


def test_run_task_returns_one_when_a_command_fails(tmp_path: Path) -> None:
    codes = iter([0, 3])
    assert run_task("test", tmp_path, runner=lambda argv, cwd: next(codes), windows=False) == 1


def test_run_task_returns_zero_when_all_pass(tmp_path: Path) -> None:
    assert run_task("lint", tmp_path, runner=lambda argv, cwd: 0, windows=False) == 0


def test_venv_task_skips_creation_of_an_existing_venv(tmp_path: Path) -> None:
    (tmp_path / ".venv").mkdir()
    seen: list[list[str]] = []
    run_task("venv", tmp_path, runner=lambda argv, cwd: seen.append(list(argv)) or 0, windows=False)
    assert len(seen) == 2
    assert "-m" in seen[0] and "pip" in seen[0]
