"""Tests for scripts/dev/hooks/payload.py (no network, no real stdin)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.dev.hooks.payload import PayloadError, find_project_dir, log_hook_call, parse_payload


def test_claude_bash_payload(tmp_path: Path) -> None:
    raw = '{"tool_name":"Bash","tool_input":{"command":"ls"}}'
    result = parse_payload(raw, {"CLAUDE_PROJECT_DIR": str(tmp_path)}, tmp_path)
    assert result.tool_name == "Bash"
    assert result.command == "ls"
    assert result.file_path is None
    assert result.project_dir == tmp_path


def test_unmapped_tool_name_keeps_case(tmp_path: Path) -> None:
    raw = '{"tool_name":"mcp__example-server__run_query","tool_input":{}}'
    assert parse_payload(raw, {}, tmp_path).tool_name == "mcp__example-server__run_query"


def test_relative_cwd_finds_git_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / "a" / "b").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "a" / "b")
    assert find_project_dir({}, Path(".")) == tmp_path.resolve()


def test_copilot_toolargs_as_json_string(tmp_path: Path) -> None:
    raw = '{"toolName":"bash","toolArgs":"{\\"command\\":\\"ls\\"}"}'
    result = parse_payload(raw, {}, tmp_path)
    assert result.command == "ls"
    assert result.tool_name == "Bash"


def test_copilot_toolargs_as_dict(tmp_path: Path) -> None:
    raw = json.dumps({"toolName": "create", "toolArgs": {"path": "a.py"}})
    result = parse_payload(raw, {}, tmp_path)
    assert result.tool_name == "Write"
    assert result.file_path == "a.py"


def test_claude_edit_payload_file_path(tmp_path: Path) -> None:
    raw = '{"tool_name":"Edit","tool_input":{"file_path":"a.py"}}'
    result = parse_payload(raw, {}, tmp_path)
    assert result.file_path == "a.py"
    assert result.command is None


def test_project_dir_env_wins(tmp_path: Path) -> None:
    assert find_project_dir({"CLAUDE_PROJECT_DIR": "/x/y"}, tmp_path) == Path("/x/y")


def test_project_dir_copilot_env(tmp_path: Path) -> None:
    assert find_project_dir({"COPILOT_PROJECT_DIR": "/c"}, tmp_path) == Path("/c")
    both = {"CLAUDE_PROJECT_DIR": "/x", "COPILOT_PROJECT_DIR": "/c"}
    assert find_project_dir(both, tmp_path) == Path("/x")


def test_copilot_native_flag(tmp_path: Path) -> None:
    assert parse_payload('{"toolName":"bash","toolArgs":{}}', {}, tmp_path).copilot_native is True
    assert parse_payload('{"tool_name":"Bash","tool_input":{}}', {}, tmp_path).copilot_native is False


@pytest.mark.parametrize("name", ["COPILOT_PROJECT_DIR", "COPILOT_HOOK_DIR"])
def test_claude_shape_with_copilot_env_is_copilot(name: str, tmp_path: Path) -> None:
    raw = '{"hook_event_name":"preToolUse","tool_name":"Bash","tool_input":{"command":"ls"}}'
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path), name: str(tmp_path)}
    payload = parse_payload(raw, env, tmp_path)
    assert payload.copilot_native is True
    log_hook_call("guard_bash", raw, payload, env, tmp_path)
    assert " Bash copilot keys=" in (tmp_path / "logs" / "hook-calls.log").read_text()


def test_claude_shape_without_copilot_env_is_claude(tmp_path: Path) -> None:
    raw = '{"tool_name":"Bash","tool_input":{"command":"ls"}}'
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path), "COPILOT_PROJECT_DIR": "", "COPILOT_HOOK_DIR": ""}
    payload = parse_payload(raw, env, tmp_path)
    assert payload.copilot_native is False
    log_hook_call("guard_bash", raw, payload, env, tmp_path)
    assert " Bash claude keys=" in (tmp_path / "logs" / "hook-calls.log").read_text()


def test_log_hook_call_writes_names_only(tmp_path: Path) -> None:
    raw = '{"tool_name":"Bash","tool_input":{"command":"SECRET"}}'
    env = {"CLAUDE_PROJECT_DIR": "/secret/path"}
    log_hook_call("guard_bash", raw, parse_payload(raw, env, tmp_path), env, tmp_path)
    lines = (tmp_path / "logs" / "hook-calls.log").read_text().splitlines()
    assert len(lines) == 1
    stamp, hook, tool, shape, keys, names = lines[0].split(" ")
    assert (hook, tool, shape) == ("guard_bash", "Bash", "claude")
    assert (keys, names) == ("keys=tool_name,tool_input", "env=CLAUDE_PROJECT_DIR")
    assert stamp.endswith("+00:00")
    assert "SECRET" not in lines[0]
    assert "/secret/path" not in lines[0]


def test_log_hook_call_swallows_oserror(tmp_path: Path) -> None:
    (tmp_path / "logs").write_text("a file, not a directory")
    log_hook_call("post_edit", "{", None, {}, tmp_path)


def test_log_hook_call_survives_lone_surrogates(tmp_path: Path) -> None:
    raw = '{"tool_name":"Bash\\ud800","\\ud800key":1}'
    payload = parse_payload(raw, {}, tmp_path)
    log_hook_call("guard_bash", raw, payload, {}, tmp_path)
    lines = (tmp_path / "logs" / "hook-calls.log").read_text().splitlines()
    assert len(lines) == 1
    assert "Bash" in lines[0]


def test_log_hook_call_tool_name_with_newline_is_one_line(tmp_path: Path) -> None:
    raw = '{"tool_name":"Bash\\nINJECTED","tool_input":{}}'
    log_hook_call("guard_bash", raw, parse_payload(raw, {}, tmp_path), {}, tmp_path)
    lines = (tmp_path / "logs" / "hook-calls.log").read_text().splitlines()
    assert len(lines) == 1
    assert "BashINJECTED" in lines[0]


def test_project_dir_git_root_fallback(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    deep = tmp_path / "a" / "b"
    deep.mkdir(parents=True)
    assert find_project_dir({}, deep) == tmp_path


def test_project_dir_falls_back_to_cwd(tmp_path: Path) -> None:
    # tmp_path normally has no .git ancestor; skip if the machine puts one above it.
    if any((p / ".git").exists() for p in (tmp_path, *tmp_path.parents)):
        pytest.skip("a .git entry exists above the temp directory")
    assert find_project_dir({}, tmp_path) == tmp_path


@pytest.mark.parametrize(
    "raw",
    [
        "{",
        "[]",
        "{}",
        '{"tool_name":""}',
        '{"toolName":"bash","toolArgs":"{"}',
        '{"tool_name":"Bash","tool_input":[1]}',
        '{"toolName":"bash","toolArgs":"null"}',
        '{"toolName":"bash","toolArgs":"[1]"}',
        '{"tool_name":5}',
        '{"toolName":true}',
        '{"toolName":"bash","toolArgs":5}',
    ],
)
def test_malformed_json_raises(raw: str, tmp_path: Path) -> None:
    with pytest.raises(PayloadError):
        parse_payload(raw, {}, tmp_path)
