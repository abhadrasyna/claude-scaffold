"""Tests for scripts/dev/hooks/check_python_conventions.py (pure functions only; the tracked-file set is injected)."""

from __future__ import annotations

import pytest

from scripts.dev.hooks import staged_git
from scripts.dev.hooks.check_python_conventions import (
    check_files,
    main,
    missing_inits,
    orphaning_deletions,
    strenum_uses,
)

TRACKED = {"src/app/__init__.py", "scripts/__init__.py", "tests/__init__.py"}


def test_package_dir_without_init_is_flagged() -> None:
    contents = {"src/app/foo/bar.py": "x = 1\n"}
    violations = check_files(contents, TRACKED)
    assert len(violations) == 1
    assert "src/app/foo/" in violations[0]
    assert "__init__.py" in violations[0]


def test_package_dir_with_init_passes() -> None:
    tracked = TRACKED | {"src/app/foo/__init__.py"}
    assert check_files({"src/app/foo/bar.py": "x = 1\n"}, tracked) == []


def test_each_missing_directory_is_reported_once() -> None:
    contents = {"scripts/dev/hooks/a.py": "", "scripts/dev/hooks/b.py": ""}
    violations = check_files(contents, TRACKED)
    assert len(violations) == 2  # scripts/dev and scripts/dev/hooks, not four
    assert missing_inits("docs/x.py", TRACKED) == []


def test_strenum_is_flagged() -> None:
    violations = strenum_uses("src/app/m.py", "from enum import StrEnum\n")
    assert len(violations) == 1
    assert "(str, Enum)" in violations[0]


def test_str_enum_subclass_passes() -> None:
    src = "from enum import Enum\n\n\nclass Mode(str, Enum):\n    A = 'a'\n"
    assert strenum_uses("src/app/m.py", src) == []


def test_strenum_in_a_string_is_not_flagged() -> None:
    assert strenum_uses("src/app/m.py", 'MSG = "do not use StrEnum"\n') == []


def test_syntax_error_is_a_violation_not_a_pass() -> None:
    assert len(strenum_uses("src/app/m.py", "class (:\n")) == 1


def test_deleting_init_that_leaves_py_files_is_flagged() -> None:
    tracked = {"src/app/foo/bar.py"}
    violations = orphaning_deletions(["src/app/foo/__init__.py"], tracked)
    assert len(violations) == 1
    assert "src/app/foo/" in violations[0]


def test_deleting_init_of_an_emptied_package_passes() -> None:
    assert orphaning_deletions(["src/app/foo/__init__.py"], {"src/app/__init__.py"}) == []


def test_deleting_non_init_or_source_root_init_is_ignored() -> None:
    tracked = {"src/app/foo/bar.py", "src/x.py"}
    assert orphaning_deletions(["src/app/foo/bar.py", "src/__init__.py", "docs/__init__.py"], tracked) == []


def _patch_git(monkeypatch: pytest.MonkeyPatch, seen: dict[str, str]) -> None:
    def fake_read(path: str, rev: str = "") -> str:
        seen["rev"] = rev
        return CONTENT[path]

    def fake_list(rev: str = "") -> set[str]:
        seen["list_rev"] = rev
        return TRACKED | {"src/app/foo/bar.py"}

    def fake_deleted(diff_range: str = "") -> list[str]:
        seen["diff_range"] = diff_range
        return ["src/app/foo/__init__.py"]

    monkeypatch.setattr(staged_git, "read_content", fake_read)
    monkeypatch.setattr(staged_git, "list_files", fake_list)
    monkeypatch.setattr(staged_git, "deleted_files", fake_deleted)


CONTENT = {"src/app/foo/bar.py": "x = 1\n", "src/app/ok.py": "x = 1\n"}


def test_main_returns_1_on_violation(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    _patch_git(monkeypatch, {})
    assert main(["src/app/foo/bar.py"]) == 1
    assert "__init__.py" in capsys.readouterr().out


def test_main_returns_0_when_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_git(monkeypatch, {})
    assert main(["src/app/ok.py"]) == 0


def test_main_deletions_mode_flags_orphaning_delete(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_git(monkeypatch, {})
    assert main(["--deletions"]) == 1


def test_main_propagates_git_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(rev: str = "") -> set[str]:
        raise RuntimeError("git ls-files failed")

    monkeypatch.setattr(staged_git, "list_files", boom)
    with pytest.raises(RuntimeError, match="git ls-files failed"):
        main(["src/app/ok.py"])


def test_main_passes_rev_and_diff_range_to_staged_git(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, str] = {}
    _patch_git(monkeypatch, seen)
    main(["--deletions", "--rev", "HEAD", "--diff-range", "HEAD~1..HEAD"])
    assert seen == {"list_rev": "HEAD", "diff_range": "HEAD~1..HEAD"}
    main(["src/app/ok.py", "--rev", "HEAD"])
    assert seen["rev"] == "HEAD"
