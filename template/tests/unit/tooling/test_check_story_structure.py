"""Tests for the nested-epic walk of tooling/docs-plan/check_story_structure.py (offline: tmp_path fixtures)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tooling" / "docs-plan"))  # hyphenated dir: not a package
import check_story_structure as css  # noqa: E402


def write(folder: Path, *names: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_text(f"# {name}\n\nText.\n", encoding="utf-8")
    return folder


def test_nested_epic_story_is_checked(tmp_path: Path) -> None:
    outer = write(tmp_path / "outer", "prompt.md", "README.md")
    inner = write(outer / "inner", "prompt.md", "README.md")
    write(inner / "deep", "prompt.md", "tasks.md")  # no stories.md
    messages = [f.message for f in css.check_folder(outer)]
    assert any("deep/: missing stories.md" in m for m in messages)


def test_nested_epic_root_without_readme_is_warned(tmp_path: Path) -> None:
    outer = write(tmp_path / "outer", "prompt.md", "README.md")
    inner = write(outer / "inner", "prompt.md")  # no README.md
    write(inner / "deep", "prompt.md", "tasks.md", "stories.md")
    messages = [f.message for f in css.check_folder(outer)]
    assert any("inner/: epic root missing README.md" in m for m in messages)


def test_clean_nested_epic_has_no_findings(tmp_path: Path) -> None:
    outer = write(tmp_path / "outer", "prompt.md", "README.md")
    inner = write(outer / "inner", "prompt.md", "README.md")
    write(inner / "deep", "prompt.md", "tasks.md", "stories.md")
    write(outer / "flat", "prompt.md", "tasks.md", "stories.md")
    assert css.check_folder(outer) == []
