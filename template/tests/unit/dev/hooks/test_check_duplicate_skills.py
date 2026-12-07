"""Tests for scripts/dev/hooks/check_duplicate_skills.py (no network; directories are built in tmp_path)."""

from __future__ import annotations

from pathlib import Path

from scripts.dev.hooks.check_duplicate_skills import find_duplicates, list_skill_files, main


def test_duplicate_commit_skill_reported() -> None:
    result = find_duplicates([".claude/skills/commit/SKILL.md", ".github/skills/commit/SKILL.md"])
    assert len(result) == 1
    assert ".claude/skills/commit/SKILL.md" in result[0]
    assert ".github/skills/commit/SKILL.md" in result[0]


def test_distinct_skills_pass() -> None:
    paths = [".claude/skills/commit/SKILL.md", ".claude/skills/story-writer/SKILL.md"]
    assert find_duplicates(paths) == []


def test_non_skill_paths_ignored() -> None:
    assert find_duplicates(["docs/commit/SKILL.md", ".github/skills/commit/notes.md"]) == []


def test_agents_root_counts_as_a_root() -> None:
    result = find_duplicates([".agents/skills/next/SKILL.md", ".claude/skills/next/SKILL.md"])
    assert len(result) == 1


def test_main_exit_codes_follow_the_directory_tree(tmp_path: Path) -> None:
    for root in (".claude/skills/commit", ".github/skills/commit"):
        (tmp_path / root).mkdir(parents=True)
        (tmp_path / root / "SKILL.md").write_text("x")
    assert main(["--root", str(tmp_path)]) == 1
    (tmp_path / ".github/skills/commit/SKILL.md").unlink()
    assert list_skill_files(tmp_path) == [".claude/skills/commit/SKILL.md"]
    assert main(["--root", str(tmp_path)]) == 0
