"""Tests for scripts/dev/hooks/warn_long_session.py (stdin/stdout contract of ``main``)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from scripts.dev.hooks import warn_long_session
from scripts.dev.hooks.warn_long_session import build_output, main, marker_path

PAD = "x" * 4_000


@pytest.fixture(autouse=True)
def _project_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point the hook at tmp_path so the marker and the call log never land in the real repo."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.delenv("COPILOT_PROJECT_DIR", raising=False)
    monkeypatch.delenv("COPILOT_HOOK_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _transcript(tmp_path: Path, ids: int, pad: str = PAD) -> Path:
    lines = [
        json.dumps({"type": "assistant", "message": {"id": f"m{n}", "content": [{"type": "text", "text": pad}]}})
        for n in range(ids)
    ]
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], payload: dict[str, object]) -> str:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert main() == 0
    return capsys.readouterr().out


def _payload(path: Path) -> dict[str, object]:
    return {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "transcript_path": str(path)}


def test_hook_warns_at_the_threshold_and_writes_the_marker(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 100)
    assert transcript.stat().st_size >= 300_000
    out = _run(monkeypatch, capsys, _payload(transcript))
    data = json.loads(out)["hookSpecificOutput"]
    assert data["hookEventName"] == "UserPromptSubmit"
    assert data["additionalContext"].startswith("This session has 100 calls and every call re-reads")
    assert marker_path(tmp_path / "logs", "s1").exists()


def test_hook_warns_only_once(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 100)
    assert _run(monkeypatch, capsys, _payload(transcript)) != ""
    assert _run(monkeypatch, capsys, _payload(transcript)) == ""


def test_hook_is_silent_under_the_threshold(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 99, pad="x" * 4_100)
    assert transcript.stat().st_size >= 300_000
    assert _run(monkeypatch, capsys, _payload(transcript)) == ""
    assert not marker_path(tmp_path / "logs", "s1").exists()


def test_hook_does_not_parse_a_small_transcript(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 100, pad="x")
    assert transcript.stat().st_size < 300_000

    def _boom(_records: object) -> int:
        raise AssertionError("must not parse")

    monkeypatch.setattr(warn_long_session, "count_calls", _boom)
    assert _run(monkeypatch, capsys, _payload(transcript)) == ""


def test_hook_fails_open_without_a_transcript_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(monkeypatch, capsys, {"hook_event_name": "UserPromptSubmit", "session_id": "s1"}) == ""


def test_hook_fails_open_on_a_malformed_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 100)
    with transcript.open("a", encoding="utf-8") as handle:
        handle.write("{not json\n")
    assert _run(monkeypatch, capsys, _payload(transcript)) == ""


def test_hook_fails_open_on_bad_stdin(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert main() == 0
    assert capsys.readouterr().out == ""


def test_copilot_native_payload_uses_the_flat_format(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 100)
    out = _run(monkeypatch, capsys, {"sessionId": "c1", "transcriptPath": str(transcript)})
    assert json.loads(out)["additionalContext"].startswith("This session has 100 calls")


def test_hook_stays_silent_when_the_marker_cannot_be_written(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = _transcript(tmp_path, 100)
    (tmp_path / "logs").write_text("a file, so the marker folder cannot exist", encoding="utf-8")
    assert _run(monkeypatch, capsys, _payload(transcript)) == ""


def test_hook_fails_open_on_an_unhashable_message_id(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    transcript = tmp_path / "t.jsonl"
    record = {"type": "assistant", "message": {"id": ["a"], "content": [{"type": "text", "text": PAD * 100}]}}
    transcript.write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert transcript.stat().st_size >= 300_000
    assert _run(monkeypatch, capsys, _payload(transcript)) == ""


def test_build_output_formats() -> None:
    assert build_output("t", True) == {"additionalContext": "t"}
    assert build_output("t", False)["hookSpecificOutput"]["additionalContext"] == "t"


def test_marker_path_replaces_unsafe_characters(tmp_path: Path) -> None:
    assert marker_path(tmp_path, "a/../b").name == "warn-long-session-a_.._b.txt"
