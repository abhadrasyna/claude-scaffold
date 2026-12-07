"""Tests for scripts/dev/hooks/staged_git.py (pure parsing; run_git is patched, so no git repo and no network)."""

from __future__ import annotations

import pytest

from scripts.dev.hooks import staged_git


def test_split_nul_keeps_non_ascii_names_unquoted() -> None:
    assert staged_git.split_nul("src/café.py\0docs/a b.md\0") == ["src/café.py", "docs/a b.md"]


def test_split_nul_empty_output_is_empty() -> None:
    assert staged_git.split_nul("") == []


def _capture(monkeypatch: pytest.MonkeyPatch, output: str) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run(args: list[str]) -> str:
        calls.append(args)
        return output

    monkeypatch.setattr(staged_git, "run_git", fake_run)
    return calls


def test_added_files_uses_no_renames_and_z_and_parses_non_ascii(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(monkeypatch, "src/café.py\0src/b.py\0")
    assert staged_git.added_files() == ["src/café.py", "src/b.py"]
    assert "--no-renames" in calls[0]
    assert "-z" in calls[0]
    assert "--diff-filter=A" in calls[0]
    assert calls[0][-1] == "--cached"


def test_added_files_with_range_does_not_use_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(monkeypatch, "")
    assert staged_git.added_files("HEAD~3..HEAD") == []
    assert calls[0][-1] == "HEAD~3..HEAD"
    assert "--cached" not in calls[0]


def test_deleted_files_filters_on_d(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(monkeypatch, "a/__init__.py\0")
    assert staged_git.deleted_files() == ["a/__init__.py"]
    assert "--diff-filter=D" in calls[0]


def test_list_files_index_and_rev_use_z(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(monkeypatch, "a.py\0café.py\0")
    assert staged_git.list_files() == {"a.py", "café.py"}
    assert staged_git.list_files("HEAD") == {"a.py", "café.py"}
    assert "-z" in calls[0]
    assert "-z" in calls[1]
    assert calls[1][-1] == "HEAD"


def test_run_git_raises_on_failure() -> None:
    with pytest.raises(RuntimeError, match="failed"):
        staged_git.run_git(["definitely-not-a-git-subcommand"])
