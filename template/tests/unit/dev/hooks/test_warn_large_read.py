"""Tests for scripts/dev/hooks/warn_large_read.py (``decide`` plus the stdin/stdout contract of ``main``)."""

from __future__ import annotations

import io
import json
import os
from collections.abc import Mapping
from pathlib import Path

import pytest

from scripts.dev.hooks.warn_large_read import cat_target, main


@pytest.fixture(autouse=True)
def _project_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point the hook at tmp_path so the record and the call log never land in the real repo."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.delenv("COPILOT_PROJECT_DIR", raising=False)
    monkeypatch.delenv("COPILOT_HOOK_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], payload: Mapping[str, object]) -> str:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"session_id": "s1", **payload})))
    assert main() == 0
    return capsys.readouterr().out


def _read(path: Path, **extra: object) -> dict[str, object]:
    return {"tool_name": "Read", "tool_input": {"file_path": str(path), **extra}}


def _reason(out: str) -> str:
    data = json.loads(out)["hookSpecificOutput"]
    assert data["permissionDecision"] == "ask"
    return str(data["permissionDecisionReason"])


def _big(tmp_path: Path, name: str = "big.md") -> Path:
    path = tmp_path / name
    path.write_bytes(b"x" * 40_000)
    return path


def test_read_of_a_40kb_file_without_limit_asks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    reason = _reason(_run(monkeypatch, capsys, _read(_big(tmp_path))))
    assert "40000" in reason
    assert "offset and limit" in reason


def test_read_with_limit_is_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(monkeypatch, capsys, _read(_big(tmp_path), limit=200)) == ""


def test_cat_of_a_large_file_asks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _big(tmp_path)
    assert "40000" in _reason(_run(monkeypatch, capsys, {"tool_name": "Bash", "tool_input": {"command": "cat big.md"}}))
    piped = {"tool_name": "Bash", "tool_input": {"command": "cat big.md | head -5"}}
    assert _run(monkeypatch, capsys, piped) == ""
    assert cat_target("cat big.md > out.md") is None


def test_missing_file_fails_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(monkeypatch, capsys, _read(tmp_path / "nope.md")) == ""
    assert _run(monkeypatch, capsys, _read(tmp_path)) == ""  # a directory is not a regular file
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert main() == 0
    assert capsys.readouterr().out == ""


def test_same_path_asks_again_when_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _big(tmp_path)
    first = _reason(_run(monkeypatch, capsys, _read(path)))
    second = _reason(_run(monkeypatch, capsys, _read(path)))
    assert "already read" in second
    assert "already read" not in first
    assert (tmp_path / "logs" / "warn-large-read-s1.txt").exists()


def test_pdf_pages_and_image_reads_are_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(monkeypatch, capsys, _read(_big(tmp_path, "scan.pdf"), pages="1-5")) == ""
    assert _run(monkeypatch, capsys, _read(_big(tmp_path, "shot.png"))) == ""


def test_relative_cat_uses_the_payload_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    _big(sub)
    payload = {"tool_name": "Bash", "cwd": str(sub), "tool_input": {"command": "cat big.md"}}
    assert "40000" in _reason(_run(monkeypatch, capsys, payload))


def test_changed_file_is_not_asked_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _big(tmp_path)
    _reason(_run(monkeypatch, capsys, _read(path)))
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))
    assert _run(monkeypatch, capsys, _read(path)) == ""
    assert "already read" in _reason(_run(monkeypatch, capsys, _read(path)))
