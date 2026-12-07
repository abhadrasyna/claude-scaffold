"""Tests for scripts/dev/hooks/guard_bash.py (pure ``decide`` plus the stdin/stdout contract of ``main``)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from scripts.dev.hooks.guard_bash import decide, main, split_command


@pytest.fixture(autouse=True)
def _project_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point the hook at tmp_path so the hook-call log never lands in the real repo."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.delenv("COPILOT_PROJECT_DIR", raising=False)
    monkeypatch.delenv("COPILOT_HOOK_DIR", raising=False)
    return tmp_path


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "pytest -q",
        "sed -n '1,5p' CONTEXT.md",
        "ls /tmp",
        "cat /tmp/x",
        "pytest -q > /dev/null 2>&1",
        "cat <<'EOF'\nhello\nEOF",
        "python - <<'EOF'\nprint(1)\nEOF",
        "python3 -c 'print(1)'",
        "python - <<'EOF'\nimport sys\nsys.stdout.write('x')\nEOF",
        "git commit -F - > \"$R/logs/last_commit.log\" 2>&1 <<'EOF'\nfeat: x\nEOF",
        "sed -n -e 's/i/x/p' file.md",
        "echo 'unbalanced",
    ],
)
def test_read_only_commands_are_allowed(command: str) -> None:
    assert decide(command).action == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "sed -i '' 's/a/b/' CONTEXT.md",
        "sed -i 's/a/b/' CONTEXT.md",
        "sed --in-place=.bak 's/a/b/' CONTEXT.md",
        "sed -E -i.bak 's/a/b/' CONTEXT.md",
        "git status && sed -i '' 's/a/b/' CONTEXT.md",
    ],
)
def test_sed_in_place_is_guarded(command: str) -> None:
    decision = decide(command)
    assert decision.action == "ask"
    assert "sed -i" in decision.reason
    assert "Edit" in decision.reason


@pytest.mark.parametrize(
    "command",
    [
        "python -c \"open('CONTEXT.md', 'w').write('x')\"",
        "python3 -c \"from pathlib import Path; Path('a.md').write_text('x')\"",
        "python - <<'EOF'\nimport shutil\nshutil.copy('a', 'b')\nEOF",
        "python - <<'EOF'\nwith open('a.txt', 'a') as f:\n    f.write('x')\nEOF",
        ".venv/bin/python - <<'EOF'\nimport os\nos.replace('a', 'b')\nEOF",
    ],
)
def test_python_c_write_to_repo_path_is_guarded(command: str) -> None:
    decision = decide(command)
    assert decision.action == "ask"
    assert "python" in decision.reason


def test_cat_append_to_repo_file_is_guarded() -> None:
    assert decide("cat >> CONTEXT.md").action == "ask"
    assert decide("cat > notes.md <<'EOF'\nx\nEOF").action == "ask"


def test_tee_into_repo_file_is_guarded() -> None:
    assert decide("echo hi | tee notes.md").action == "ask"
    assert decide("echo hi | tee -a notes.md > /dev/null").action == "ask"


@pytest.mark.parametrize(
    "command",
    [
        "python run.py > /tmp/out.json",
        "python run.py >> /private/tmp/out.json",
        "python run.py 2>/tmp/err.txt",
        "curl -o /tmp/x.json https://example.invalid",
        "curl --output=/tmp/x.json https://example.invalid",
        "echo hi | tee /tmp/x",
    ],
)
def test_tmp_output_path_is_guarded(command: str) -> None:
    decision = decide(command)
    assert decision.action == "ask"
    assert "/tmp" in decision.reason


def test_tmp_message_points_to_data_not_investigations() -> None:
    decision = decide("echo x > /tmp/out.json")
    assert decision.action == "ask"
    assert "data/" in decision.reason
    assert "investigations/" not in decision.reason


def test_heredoc_that_writes_nothing_is_allowed() -> None:
    assert decide("python - <<'EOF'\nprint(1)\nEOF").action == "allow"


def test_tmp_mention_inside_heredoc_body_is_not_an_output_path() -> None:
    assert decide("cat <<'EOF'\nnever write > /tmp/x\nEOF").action == "allow"


def test_commit_skill_redirect_into_logs_stays_allowed() -> None:
    command = "R=$(git rev-parse --show-toplevel); git commit -F - > \"$R/logs/last_commit.log\" 2>&1 <<'EOF'\nmsg\nEOF"
    assert decide(command).action == "allow"
    assert decide("cat > logs/x.log").action == "allow"


def _run_main(monkeypatch: pytest.MonkeyPatch, stdin_text: str) -> int:
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin_text))
    return main()


def test_main_prints_ask_payload(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    payload = {"tool_name": "Bash", "tool_input": {"command": "sed -i '' 's/a/b/' CONTEXT.md"}}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    out = json.loads(capsys.readouterr().out)
    assert set(out) == {"hookSpecificOutput"}
    body = out["hookSpecificOutput"]
    assert body["hookEventName"] == "PreToolUse"
    assert body["permissionDecision"] == "ask"
    assert "Edit" in body["permissionDecisionReason"]


def test_main_is_silent_when_allowing(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    payload = {"tool_name": "Bash", "tool_input": {"command": "git status"}}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("stdin_text", ["", "not json", "[]", '{"tool_input": {}}', '{"tool_input": {"command": 3}}'])
def test_malformed_stdin_fails_open(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], stdin_text: str
) -> None:
    assert _run_main(monkeypatch, stdin_text) == 0
    assert capsys.readouterr().out == ""


def test_main_copilot_payload_sed_i_asks(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    payload = {"toolName": "bash", "toolArgs": json.dumps({"command": "sed -i '' x y"})}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    out = json.loads(capsys.readouterr().out)
    assert set(out) == {"permissionDecision", "permissionDecisionReason"}
    assert out["permissionDecision"] == "ask"
    assert "Edit" in out["permissionDecisionReason"]


def test_main_malformed_payload_prints_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run_main(monkeypatch, "{") == 0
    assert capsys.readouterr().out == ""


def test_main_claude_ask_keeps_hook_specific_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = {"tool_name": "Bash", "tool_input": {"command": "sed -i x y"}}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    assert list(json.loads(capsys.readouterr().out)) == ["hookSpecificOutput"]


def test_main_logs_one_line_without_command_text(monkeypatch: pytest.MonkeyPatch, _project_dir: Path) -> None:
    payload = {"tool_name": "Bash", "tool_input": {"command": "sed -i SECRETWORD y"}}
    _run_main(monkeypatch, json.dumps(payload))
    lines = (_project_dir / "logs" / "hook-calls.log").read_text().splitlines()
    assert len(lines) == 1
    assert "guard_bash Bash claude keys=tool_name,tool_input env=CLAUDE_PROJECT_DIR" in lines[0]
    assert "SECRETWORD" not in lines[0]


def test_main_non_string_command_fails_open(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run_main(monkeypatch, '{"tool_name":"Bash","tool_input":{"command":3}}') == 0
    assert capsys.readouterr().out == ""


def test_main_invalid_utf8_stdin_fails_open(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(b"\xff"), encoding="utf-8"))
    assert main() == 0
    assert capsys.readouterr().out == ""


def test_main_missing_cwd_fails_open(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def gone() -> Path:
        raise FileNotFoundError("cwd removed")

    monkeypatch.setattr(Path, "cwd", gone)
    assert _run_main(monkeypatch, "{}") == 0
    assert capsys.readouterr().out == ""


def test_main_copilot_payload_uses_copilot_project_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "copilot_root"
    monkeypatch.delenv("CLAUDE_PROJECT_DIR")
    monkeypatch.setenv("COPILOT_PROJECT_DIR", str(root))
    payload = {"toolName": "bash", "toolArgs": {"command": "git status"}}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    assert "guard_bash Bash copilot" in (root / "logs" / "hook-calls.log").read_text()


def test_main_ask_output_is_exact(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    payload = {"tool_name": "Bash", "tool_input": {"command": "sed -i x y"}}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    assert capsys.readouterr().out == (
        '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", '
        '"permissionDecisionReason": "sed -i rewrites files in place (and differs between macOS and GNU): '
        'use the Edit tool for the change"}}\n'
    )


def test_main_claude_shape_with_copilot_env_prints_top_level_ask(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("COPILOT_PROJECT_DIR", str(Path.cwd()))
    payload = {"tool_name": "Bash", "tool_input": {"command": "sed -i x y"}}
    assert _run_main(monkeypatch, json.dumps(payload)) == 0
    out = json.loads(capsys.readouterr().out)
    assert set(out) == {"permissionDecision", "permissionDecisionReason"}
    assert out["permissionDecision"] == "ask"


def test_main_logs_malformed_payload_as_invalid(monkeypatch: pytest.MonkeyPatch, _project_dir: Path) -> None:
    _run_main(monkeypatch, "{")
    line = (_project_dir / "logs" / "hook-calls.log").read_text()
    assert "guard_bash none invalid keys= " in line


def test_split_command_returns_words_per_segment() -> None:
    assert split_command("cd x && rm -rf build\ngit status") == [["cd", "x"], ["rm", "-rf", "build"], ["git", "status"]]


def test_split_command_raises_on_bad_quoting() -> None:
    with pytest.raises(ValueError):
        split_command("echo 'unbalanced")
