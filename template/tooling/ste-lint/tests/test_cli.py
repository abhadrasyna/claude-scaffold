"""Tests for the ste-lint command line."""

from __future__ import annotations

from pathlib import Path

import pytest
from ste_lint.cli import main


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Run in an empty directory so the repo's .ste-lint-ignore never applies."""
    monkeypatch.chdir(tmp_path)


def _sample(tmp_path: Path, name: str = "a.md") -> Path:
    path = tmp_path / name
    path.write_text("a; b\n", encoding="utf-8")
    return path


def test_main_reports_and_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _sample(tmp_path)
    assert main([str(path)]) == 1
    assert capsys.readouterr().out.startswith(f"{path}:1: STE003: ")


def test_warn_only_exits_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _sample(tmp_path)
    assert main(["--warn-only", str(path)]) == 0
    assert "STE003" in capsys.readouterr().out


def test_missing_file_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = tmp_path / "none.md"
    assert main([str(missing)]) == 2
    assert capsys.readouterr().err.startswith(f"error: {missing}: ")


def test_non_utf8_file_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "bad.md"
    path.write_bytes(b"\xff\xfe\x00bad")
    assert main([str(path)]) == 2
    assert "error:" in capsys.readouterr().err


def test_ignore_glob_skips_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _sample(tmp_path)
    assert main(["--ignore", "*.md", str(path)]) == 0
    assert capsys.readouterr().out == ""


def test_ignore_file_in_cwd_skips_file(tmp_path: Path) -> None:
    path = _sample(tmp_path)
    (tmp_path / ".ste-lint-ignore").write_text("# note\na.md\n", encoding="utf-8")
    assert main([str(path)]) == 0


def test_non_md_file_skipped_with_note(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "a.txt"
    path.write_text("a; b\n", encoding="utf-8")
    assert main([str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "skipped" in captured.err
