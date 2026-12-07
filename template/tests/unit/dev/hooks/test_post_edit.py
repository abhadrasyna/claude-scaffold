"""Tests for scripts/dev/hooks/post_edit.py (subprocess is faked; no real tools run)."""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.dev.hooks import post_edit as hook


@pytest.fixture(autouse=True)
def _no_copilot_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start every test as a Claude hook process; a test sets the Copilot variables itself."""
    monkeypatch.delenv("COPILOT_PROJECT_DIR", raising=False)
    monkeypatch.delenv("COPILOT_HOOK_DIR", raising=False)


def _completed(argv: list[str], code: int = 0, out: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(argv, code, stdout=out, stderr="")


def _call_main(monkeypatch: pytest.MonkeyPatch, root: Path, file_path: str) -> int:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    payload = {"tool_name": "Write", "tool_input": {"file_path": file_path}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    return hook.main()


def test_commands_for_markdown(tmp_path: Path) -> None:
    cmds = hook.commands_for("a.md", tmp_path)
    assert [c[1:] for c in cmds] == [
        ["scripts/dev/reflow_md.py", "a.md"],
        ["scripts/dev/hooks/check_md_line_length.py", "a.md"],
    ]
    assert cmds[0][0] == hook.venv_bin(tmp_path, "python")


def test_commands_for_python(tmp_path: Path) -> None:
    ruff = hook.venv_bin(tmp_path, "ruff")
    assert hook.commands_for("a.py", tmp_path) == [
        [ruff, "format", "a.py"],
        [ruff, "check", "a.py", "--output-format", "concise"],
    ]


def test_commands_for_other_suffix_is_empty(tmp_path: Path) -> None:
    assert hook.commands_for("a.yaml", tmp_path) == []


def test_resolve_target_skips_outside_and_missing(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    outside = tmp_path / "other.md"
    outside.write_text("x")
    inside = root / "a.md"
    inside.write_text("x")
    assert hook.resolve_target(str(outside), root) is None
    assert hook.resolve_target(str(root / "missing.md"), root) is None
    assert hook.resolve_target("a.md", root) == inside.resolve()


def test_cap_output_limits_lines_and_chars() -> None:
    capped = hook.cap_output("\n".join(f"line {i}" for i in range(50)))
    assert capped.count("\n") <= hook.MAX_LINES
    assert "[output truncated]" in capped
    assert len(hook.cap_output("x" * 5000)) < hook.MAX_CHARS + 40


def test_main_reports_reflow_when_file_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "a.md"
    target.write_text("old\n")

    def fake_run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        if "reflow_md.py" in argv[1]:
            target.write_text("new\n")
        return _completed(argv)

    monkeypatch.setattr(hook.subprocess, "run", fake_run)
    assert _call_main(monkeypatch, tmp_path, str(target)) == 0
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert out["hookEventName"] == "PostToolUse"
    assert out["additionalContext"] == "reflowed a.md"


def test_main_includes_findings_capped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")

    def fake_run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        if "check" in argv:
            return _completed(argv, 1, "\n".join(f"a.py:{i}: E501" for i in range(60)))
        return _completed(argv)

    monkeypatch.setattr(hook.subprocess, "run", fake_run)
    _call_main(monkeypatch, tmp_path, str(target))
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert context.startswith("ruff findings in a.py")
    assert "a.py:0: E501" in context
    assert "a.py:40: E501" not in context


def test_main_is_silent_when_nothing_changed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")
    monkeypatch.setattr(hook.subprocess, "run", lambda argv, **_: _completed(argv))
    assert _call_main(monkeypatch, tmp_path, str(target)) == 0
    assert capsys.readouterr().out == ""


def test_main_skips_unsupported_outside_and_missing_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*_: Any, **__: Any) -> None:
        raise AssertionError("no tool should run")

    monkeypatch.setattr(hook.subprocess, "run", boom)
    (tmp_path / "a.yaml").write_text("x: 1\n")
    for name in (str(tmp_path / "a.yaml"), str(tmp_path / "missing.py"), "/etc/hosts"):
        assert _call_main(monkeypatch, tmp_path, name) == 0
    assert capsys.readouterr().out == ""


def test_main_never_raises_on_tool_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")

    def fake_run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        if "format" in argv:
            raise FileNotFoundError(argv[0])
        raise subprocess.TimeoutExpired(argv, 1)

    monkeypatch.setattr(hook.subprocess, "run", fake_run)
    assert _call_main(monkeypatch, tmp_path, str(target)) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "ruff not found" in context
    assert "timed out" in context


def test_main_malformed_stdin_exits_zero_silently(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert hook.main() == 0
    assert capsys.readouterr().out == ""
    assert "post_edit none invalid keys= " in (tmp_path / "logs" / "hook-calls.log").read_text()


def test_main_invalid_utf8_stdin_fails_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(b"\xff"), encoding="utf-8"))
    assert hook.main() == 0
    assert capsys.readouterr().out == ""


def test_main_missing_cwd_fails_open(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def gone() -> Path:
        raise FileNotFoundError("cwd removed")

    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(Path, "cwd", gone)
    monkeypatch.setattr("sys.stdin", io.StringIO("{}"))
    assert hook.main() == 0


def test_main_tool_output_decode_error_fails_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")

    def bad_output(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr(hook.subprocess, "run", bad_output)
    assert _call_main(monkeypatch, tmp_path, str(target)) == 0
    assert capsys.readouterr().out == ""


def test_main_view_tool_is_not_processed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*_: Any, **__: Any) -> None:
        raise AssertionError("no tool should run")

    target = tmp_path / "a.py"
    target.write_text("x = 1\n")
    monkeypatch.setattr(hook.subprocess, "run", boom)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    payload = {"toolName": "view", "toolArgs": {"path": str(target)}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    assert capsys.readouterr().out == ""


def test_main_copilot_payload_uses_copilot_project_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = tmp_path / "copilot_root"
    root.mkdir()
    target = root / "a.py"
    target.write_text("x = 1\n")
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setenv("COPILOT_PROJECT_DIR", str(root))
    monkeypatch.setattr(hook.subprocess, "run", lambda argv, **_: _completed(argv))
    payload = {"toolName": "edit", "toolArgs": {"path": str(target)}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    assert "post_edit Edit copilot" in (root / "logs" / "hook-calls.log").read_text()


def _findings_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> dict[str, Any]:
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(hook.subprocess, "run", lambda argv, **_: _completed(argv, 1, "a.py:1: E501"))
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    return json.loads(capsys.readouterr().out)


def test_main_copilot_env_prints_top_level_additional_context(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("COPILOT_PROJECT_DIR", str(tmp_path))
    out = _findings_output(monkeypatch, tmp_path, capsys)
    assert list(out) == ["additionalContext"]
    assert "ruff findings in a.py" in out["additionalContext"]


def test_main_claude_env_keeps_hook_specific_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = _findings_output(monkeypatch, tmp_path, capsys)
    assert list(out) == ["hookSpecificOutput"]
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUse"


def test_main_copilot_payload_runs_tools(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(hook.subprocess, "run", lambda argv, **_: _completed(argv, 1, "a.py:1: E501"))
    payload = {"toolName": "edit", "toolArgs": {"path": str(target)}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    assert "ruff findings in a.py" in capsys.readouterr().out
    assert "post_edit Edit copilot keys=toolName,toolArgs" in (tmp_path / "logs" / "hook-calls.log").read_text()
