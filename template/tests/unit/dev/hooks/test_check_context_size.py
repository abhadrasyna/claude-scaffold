"""Tests for scripts/dev/hooks/check_context_size.py (git output is injected)."""

from __future__ import annotations

import pytest

from scripts.dev.hooks import check_context_size, staged_git
from scripts.dev.hooks.check_context_size import check


def test_context_over_5000_bytes_fails() -> None:
    assert check("a" * 5_000) == []
    messages = check("a" * 5_001)
    assert len(messages) == 1
    assert "5001" in messages[0]
    assert "docs/archive/context-history.md" in messages[0]


def test_check_counts_bytes_not_characters() -> None:
    assert len(check("é" * 2_501)) == 1


def test_main_exits_0_when_context_is_not_staged(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run_git(args: list[str]) -> str:
        return ""

    def fail_read(path: str, rev: str = "") -> str:
        raise AssertionError("must not read content when CONTEXT.md is not staged")

    monkeypatch.setattr(staged_git, "run_git", fake_run_git)
    monkeypatch.setattr(staged_git, "read_content", fail_read)
    assert check_context_size.main() == 0
