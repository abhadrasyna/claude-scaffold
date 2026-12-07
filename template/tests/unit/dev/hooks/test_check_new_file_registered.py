"""Tests for scripts/dev/hooks/check_new_file_registered.py (pure functions only; git output is injected)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from scripts.dev.hooks import staged_git
from scripts.dev.hooks.check_new_file_registered import find_unregistered, main, mentions

MAIN_SRC = 'def main() -> int:\n    return 0\n\n\nif __name__ == "__main__":\n    raise SystemExit(main())\n'
HELPER_SRC = "def helper() -> int:\n    return 1\n"


def _read(text: str) -> Callable[[str], str]:
    return lambda path: text


def test_new_knowledge_note_without_index_line_fails() -> None:
    violations = find_unregistered(["knowledge/x.md"], "- `y.md` — other\n", "", _read(""))
    assert len(violations) == 1
    assert "knowledge/README.md" in violations[0]


def test_new_knowledge_note_with_index_line_passes() -> None:
    assert find_unregistered(["knowledge/x.md"], "- [x](x.md) — a note\n", "", _read("")) == []


def test_knowledge_readme_itself_needs_no_entry() -> None:
    assert find_unregistered(["knowledge/README.md"], "", "", _read("")) == []


def test_new_cli_in_a_subfolder_needs_a_scripts_md_entry() -> None:
    violations = find_unregistered(["scripts/dev/tool.py"], "", "# SCRIPTS\n", _read(MAIN_SRC))
    assert len(violations) == 1
    assert "SCRIPTS.md" in violations[0]


def test_new_cli_with_scripts_md_entry_passes() -> None:
    assert find_unregistered(["scripts/dev/tool.py"], "", "## `scripts/dev/tool.py`", _read(MAIN_SRC)) == []


def test_helper_module_without_main_guard_needs_no_entry() -> None:
    assert find_unregistered(["scripts/tools/helper.py"], "", "", _read(HELPER_SRC)) == []


def test_init_file_needs_no_entry() -> None:
    assert find_unregistered(["scripts/dev/__init__.py"], "", "", _read(MAIN_SRC)) == []


def test_new_src_module_needs_no_entry() -> None:
    assert find_unregistered(["src/app/store/x.py"], "", "", _read(MAIN_SRC)) == []


def test_unwatched_paths_are_ignored() -> None:
    assert find_unregistered(["docs/new.md", "tests/unit/test_x.py", "README.md"], "", "", _read(MAIN_SRC)) == []


def test_substring_mention_of_a_longer_path_does_not_register() -> None:
    scripts_md = "## `tests/unit/scripts/fetch.py`"
    assert len(find_unregistered(["scripts/fetch.py"], "", scripts_md, _read(MAIN_SRC))) == 1


def test_mentions_respects_token_boundaries() -> None:
    assert mentions("scripts/fetch.py", "see `scripts/fetch.py`.")
    assert not mentions("scripts/fetch.py", "scripts/fetch.pyc")
    assert not mentions("scripts/fetch.py", "my-scripts/fetch.py")


def _patch_git(monkeypatch: pytest.MonkeyPatch, added: list[str], seen: dict[str, str]) -> None:
    def fake_added(diff_range: str = "") -> list[str]:
        seen["diff_range"] = diff_range
        return added

    def fake_read(path: str, rev: str = "") -> str:
        seen["rev"] = rev
        return MAIN_SRC if path.startswith("scripts/") else "`scripts/ok.py`"

    monkeypatch.setattr(staged_git, "added_files", fake_added)
    monkeypatch.setattr(staged_git, "read_content", fake_read)


def test_main_returns_1_on_violation(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    _patch_git(monkeypatch, ["scripts/dev/new.py"], {})
    assert main([]) == 1
    assert "SCRIPTS.md" in capsys.readouterr().out


def test_main_returns_0_when_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_git(monkeypatch, ["docs/new.md"], {})
    assert main([]) == 0


def test_main_propagates_git_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(diff_range: str = "") -> list[str]:
        raise RuntimeError("git diff failed")

    monkeypatch.setattr(staged_git, "added_files", boom)
    with pytest.raises(RuntimeError, match="git diff failed"):
        main([])


def test_main_passes_rev_and_diff_range_to_staged_git(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, str] = {}
    _patch_git(monkeypatch, [], seen)
    assert main(["--rev", "HEAD", "--diff-range", "HEAD~3..HEAD"]) == 0
    assert seen == {"diff_range": "HEAD~3..HEAD", "rev": "HEAD"}


def test_rev_without_diff_range_is_an_argparse_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_git(monkeypatch, [], {})
    with pytest.raises(SystemExit) as exc:
        main(["--rev", "HEAD"])
    assert exc.value.code == 2
