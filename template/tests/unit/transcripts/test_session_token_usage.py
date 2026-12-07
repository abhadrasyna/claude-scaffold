"""Tests for scripts/transcripts/session_token_usage.py (no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.transcripts.session_token_usage import (
    command_heads,
    count_calls,
    first_turn_cost,
    largest_tool_results,
    main,
    read_paths,
    resolve_session,
    sum_usage,
)
from scripts.transcripts.transcript_io import TranscriptInputError, iter_json_records


def _assistant(message_id: str, **usage: int) -> dict:
    return {"type": "assistant", "message": {"id": message_id, "usage": usage, "content": []}}


def test_count_calls_counts_a_repeated_message_id_once() -> None:
    assert count_calls([(n, _assistant("a")) for n in (1, 2, 3)]) == 1


def test_count_calls_ignores_user_records() -> None:
    user = {"type": "user", "message": {"id": "u", "content": []}}
    assert count_calls([(1, user), (2, user), (3, _assistant("a"))]) == 1


def test_sum_usage_counts_a_repeated_message_id_once() -> None:
    records = [(n, _assistant("a", cache_read_input_tokens=100)) for n in (1, 2, 3)]
    assert sum_usage(records)["cache_read_input_tokens"] == 100


def test_sum_usage_adds_two_messages() -> None:
    records = [(1, _assistant("a", output_tokens=10)), (2, _assistant("b", output_tokens=5))]
    assert sum_usage(records)["output_tokens"] == 15


def test_largest_tool_results_names_the_tool_by_use_id() -> None:
    def use(tool_id: str, name: str) -> dict:
        return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tool_id, "name": name}]}}

    def result(tool_id: str, size: int) -> dict:
        block = {"type": "tool_result", "tool_use_id": tool_id, "content": "x" * size}
        return {"type": "user", "message": {"content": [block]}}

    records = [
        (1, use("t1", "Bash")),
        (2, use("t2", "Read")),
        (3, result("t1", 200)),
        (4, result("t2", 5000)),
    ]
    assert largest_tool_results(records, 2) == [("Read", 5000, 4), ("Bash", 200, 3)]


def _bash_records(command: object) -> list[tuple[int, dict]]:
    use = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": command}}
    result = {"type": "tool_result", "tool_use_id": "t1", "content": "x" * 50}
    return [
        (1, {"type": "assistant", "message": {"content": [use]}}),
        (2, {"type": "user", "message": {"content": [result]}}),
    ]


def test_command_heads_cuts_and_flattens_the_command() -> None:
    assert command_heads(_bash_records("pre-commit\n  run   --all-files"), width=14) == {2: "pre-commit run"}


def test_command_heads_skips_other_tools_and_a_missing_command() -> None:
    assert command_heads(_bash_records(None)) == {2: "None"}
    assert command_heads([(1, {"type": "user", "message": {"content": "hi"}})]) == {}


def test_cli_shows_the_command_only_when_asked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(json.dumps(r) for _, r in _bash_records("pre-commit run")) + "\n", encoding="utf-8")
    assert main(["--transcript", str(path)]) == 0
    assert "pre-commit" not in capsys.readouterr().out
    assert main(["--transcript", str(path), "--show-command"]) == 0
    assert "| Bash | 50 | 2 | pre-commit run |" in capsys.readouterr().out


def _read_records(input_: dict) -> list[tuple[int, dict]]:
    use = {"type": "tool_use", "id": "r1", "name": "Read", "input": input_}
    result = {"type": "tool_result", "tool_use_id": "r1", "content": "x" * 70}
    return [
        (1, {"type": "assistant", "message": {"content": [use]}}),
        (2, {"type": "user", "message": {"content": [result]}}),
    ]


def test_read_paths_shows_a_path_under_the_root_relative() -> None:
    records = _read_records({"file_path": "/repo/CONTEXT.md"})
    assert read_paths(records, Path("/repo")) == {2: "CONTEXT.md"}
    assert read_paths(records) == {2: "/repo/CONTEXT.md"}
    assert read_paths(_read_records({"file_path": "/other/a.md"}), Path("/repo")) == {2: "/other/a.md"}


def test_read_paths_marks_a_read_with_no_file_path_and_skips_other_tools() -> None:
    assert read_paths(_read_records({})) == {2: "?"}
    assert read_paths(_bash_records("ls")) == {}


def test_cli_shows_the_path_only_when_asked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "t.jsonl"
    records = _read_records({"file_path": str(tmp_path / "a.md")})
    path.write_text("\n".join(json.dumps(r) for _, r in records) + "\n", encoding="utf-8")
    assert main(["--transcript", str(path)]) == 0
    assert "a.md" not in capsys.readouterr().out
    assert main(["--transcript", str(path), "--show-path"]) == 0
    assert f"| Read | 70 | 2 | {tmp_path / 'a.md'} |" in capsys.readouterr().out


def test_first_turn_cost_returns_the_first_message() -> None:
    records = [(1, _assistant("a", cache_creation_input_tokens=7)), (2, _assistant("b", cache_creation_input_tokens=9))]
    assert first_turn_cost(records)["cache_creation_input_tokens"] == 7


def test_malformed_line_raises_with_its_number() -> None:
    with pytest.raises(TranscriptInputError, match="line 2"):
        list(iter_json_records(['{"a":1}', "{bad"]))


def test_cli_exits_2_for_a_missing_transcript(tmp_path: Path) -> None:
    assert main(["--transcript", str(tmp_path / "nope.jsonl")]) == 2


def test_cli_prints_counts_without_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "secret-name.jsonl"
    path.write_text(json.dumps(_assistant("a", output_tokens=4)) + "\n", encoding="utf-8")
    assert main(["--transcript", str(path)]) == 0
    out = capsys.readouterr().out
    assert "output_tokens | 4 | 4" in out
    assert "secret-name" not in out


def test_resolve_session_finds_the_file_and_rejects_a_bad_id(tmp_path: Path) -> None:
    target = tmp_path / "projects" / "p1" / "abc.jsonl"
    target.parent.mkdir(parents=True)
    target.write_text("", encoding="utf-8")
    assert resolve_session("abc", tmp_path) == target
    with pytest.raises(TranscriptInputError):
        resolve_session("../abc", tmp_path)


def test_resolve_session_rejects_a_glob_and_two_matches(tmp_path: Path) -> None:
    for project in ("p1", "p2"):
        target = tmp_path / "projects" / project / "abc.jsonl"
        target.parent.mkdir(parents=True)
        target.write_text("", encoding="utf-8")
    with pytest.raises(TranscriptInputError, match="not valid"):
        resolve_session("*", tmp_path)
    with pytest.raises(TranscriptInputError, match="more than one"):
        resolve_session("abc", tmp_path)


def test_sum_usage_takes_the_last_record_of_a_repeated_id() -> None:
    records = [(n, _assistant("a", output_tokens=v)) for n, v in ((1, 1), (2, 2), (3, 7))]
    assert sum_usage(records)["output_tokens"] == 7
    assert first_turn_cost(records)["output_tokens"] == 7


def test_first_turn_cost_with_a_repeated_first_id() -> None:
    records = [
        (1, _assistant("a", output_tokens=1)),
        (2, _assistant("b", output_tokens=9)),
        (3, _assistant("a", output_tokens=4)),
    ]
    assert first_turn_cost(records)["output_tokens"] == 4


def test_empty_and_non_assistant_records_give_zeros() -> None:
    zeros = dict.fromkeys(
        ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"), 0
    )
    assert sum_usage([]) == zeros
    assert first_turn_cost([]) == zeros
    records = [(1, {"type": "user", "message": {"content": "hi"}}), (2, {"type": "summary"})]
    assert sum_usage(records) == zeros
    assert first_turn_cost(records) == zeros


def test_tool_result_with_list_parts_and_unknown_name() -> None:
    block = {
        "type": "tool_result",
        "tool_use_id": "missing",
        "content": [{"type": "text", "text": "abc"}, {"type": "image"}, {"type": "text", "text": "de"}],
    }
    records = [(4, {"type": "user", "message": {"content": [block]}})]
    assert largest_tool_results(records, 5) == [("unknown", 5, 4)]


def _write_lines(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_cli_bad_json_exits_2_without_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "secret-name.jsonl"
    _write_lines(path, ["{bad"])
    assert main(["--transcript", str(path)]) == 2
    captured = capsys.readouterr()
    assert str(path) not in captured.out + captured.err
    assert "secret-name" not in captured.out + captured.err


def test_cli_invalid_utf8_exits_2_without_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "secret-name.jsonl"
    path.write_bytes(b'{"a": "\xff\xfe"}\n')
    assert main(["--transcript", str(path)]) == 2
    captured = capsys.readouterr()
    assert "UnicodeDecodeError" in captured.err
    assert "secret-name" not in captured.out + captured.err


@pytest.mark.parametrize(
    "line",
    [
        '{"message":"x"}',
        '{"type":"assistant","message":{"id":5}}',
        '{"type":"assistant","message":{"id":"a","usage":{"output_tokens":"3"}}}',
        '{"type":"assistant","message":{"id":"a","usage":{"output_tokens":true}}}',
        '{"type":"assistant","message":{"id":"a","usage":[1]}}',
        '{"type":"user","message":{"content":[{"type":"tool_result","content":[{"text":7}]}]}}',
    ],
)
def test_cli_wrong_shape_names_the_line(tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str) -> None:
    path = tmp_path / "t.jsonl"
    _write_lines(path, ['{"type":"summary"}', line])
    assert main(["--transcript", str(path)]) == 2
    assert "line 2" in capsys.readouterr().err


def test_cli_never_prints_message_or_tool_result_text(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    marker = "UNIQUE-MARKER-9137"
    assistant = {
        "type": "assistant",
        "message": {
            "id": "a",
            "usage": {"output_tokens": 1},
            "content": [
                {"type": "text", "text": marker},
                {"type": "tool_use", "id": "t1", "name": "Bash"},
            ],
        },
    }
    result = {"type": "tool_result", "tool_use_id": "t1", "content": marker}
    user = {"type": "user", "message": {"content": [result]}}
    path = tmp_path / "t.jsonl"
    _write_lines(path, [json.dumps(assistant), json.dumps(user)])
    assert main(["--transcript", str(path)]) == 0
    captured = capsys.readouterr()
    assert marker not in captured.out + captured.err
    assert "| Bash |" in captured.out


def test_cli_rejects_both_sources_and_none(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as both:
        main(["--transcript", str(tmp_path / "a"), "--session-id", "abc"])
    assert both.value.code == 2
    with pytest.raises(SystemExit) as none:
        main([])
    assert none.value.code == 2
