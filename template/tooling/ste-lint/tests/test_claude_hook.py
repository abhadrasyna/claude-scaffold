"""Tests for the Claude Code post-edit hook."""

from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

import pytest
from ste_lint.checks import Finding
from ste_lint.claude_hook import build_message, edited_line_ranges, main


def _run(monkeypatch: pytest.MonkeyPatch, stdin: str, root: Path) -> int:
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    return main()


def _payload(path: Path) -> str:
    return json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(path)}})


def test_build_message_caps_at_10() -> None:
    findings = [Finding(i, "STE-X", f"msg {i}") for i in range(1, 13)]
    message = build_message(findings, "a.md")
    assert message is not None
    lines = message.splitlines()
    assert lines[0] == "ste-lint findings in a.md:"
    assert len(lines) == 12
    assert lines[1] == "1: STE-X: msg 1"
    assert lines[-1] == "(2 more)"


def _edit_payload(path: Path, new_string: str) -> str:
    return json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(path), "new_string": new_string}})


def test_edited_line_ranges_finds_all_occurrences() -> None:
    text = "x\n\nfoo\nbar\n\nx\n"
    assert edited_line_ranges(text, "x") == [(1, 1), (6, 6)]
    assert edited_line_ranges(text, "foo\nbar\n") == [(3, 4)]
    assert edited_line_ranges("a\nb\nc\n", "c") == [(1, 3)]
    assert edited_line_ranges(text, "missing") == []
    assert edited_line_ranges(text, "") == []


def test_main_edit_reports_only_edited_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a; b\n\nclean line\n", encoding="utf-8")
    assert _run(monkeypatch, _edit_payload(path, "clean line"), tmp_path) == 0
    assert capsys.readouterr().out == ""
    assert _run(monkeypatch, _edit_payload(path, "a; b"), tmp_path) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "1: STE003" in context


def test_edit_inside_long_sentence_keeps_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    first = " ".join(["word"] * 15)
    second = " ".join(["more"] * 15) + "."
    path = tmp_path / "a.md"
    path.write_text(f"{first}\n{second}\n", encoding="utf-8")
    assert _run(monkeypatch, _edit_payload(path, second), tmp_path) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "STE001" in context


def test_edited_line_ranges_uses_splitlines_numbering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    text = "a b\x0c\nc; d\n"
    assert edited_line_ranges(text, "c; d") == [(3, 3)]
    path = tmp_path / "a.md"
    path.write_text(text, encoding="utf-8")
    assert _run(monkeypatch, _edit_payload(path, "c; d"), tmp_path) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "3: STE003" in context


def test_edited_line_ranges_is_fast_on_big_file() -> None:
    text = "w; x\n" * 100_000
    start = time.perf_counter()
    ranges = edited_line_ranges(text, "w")
    assert len(ranges) == 100_000
    assert time.perf_counter() - start < 1


def test_main_edit_falls_back_when_new_string_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a; b\n\nclean line\n", encoding="utf-8")
    assert _run(monkeypatch, _edit_payload(path, "not in file"), tmp_path) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "STE003" in context


def test_build_message_none_when_clean() -> None:
    assert build_message([], "a.md") is None


def test_main_ignores_non_markdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.py"
    path.write_text("a; b\n", encoding="utf-8")
    assert _run(monkeypatch, _payload(path), tmp_path) == 0
    assert capsys.readouterr().out == ""


def test_main_bad_json_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(monkeypatch, "not json", tmp_path) == 0
    assert capsys.readouterr().out == ""


def test_main_prints_context_for_findings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a; b\n", encoding="utf-8")
    assert _run(monkeypatch, _payload(path), tmp_path) == 0
    output = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert output["hookEventName"] == "PostToolUse"
    assert output["additionalContext"].startswith("ste-lint findings in a.md:")
    assert "a; b" not in output["additionalContext"]


def test_main_skips_ignored_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".ste-lint-ignore").write_text("docs/design/**\n", encoding="utf-8")
    path = tmp_path / "docs" / "design" / "a.md"
    path.parent.mkdir(parents=True)
    path.write_text("a; b\n", encoding="utf-8")
    assert _run(monkeypatch, _payload(path), tmp_path) == 0
    assert capsys.readouterr().out == ""


def test_main_import_error_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a; b\n", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "ste_lint.checks", None)
    assert _run(monkeypatch, _payload(path), tmp_path) == 0
    assert capsys.readouterr().out == ""


def test_main_missing_file_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(monkeypatch, _payload(tmp_path / "gone.md"), tmp_path) == 0
    assert capsys.readouterr().out == ""
