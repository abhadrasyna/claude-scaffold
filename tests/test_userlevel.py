"""Tests for scaffold_lib/userlevel.py (temporary folders only)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scaffold_lib.userlevel import (
    END_MARKER,
    START_MARKER,
    build_block,
    copy_with_backup,
    merge_block,
    read_parts,
    to_copilot_agent,
    write_claude_md,
)

BLOCK = build_block(["one", "two"])


def test_merge_into_empty_file_gives_the_block() -> None:
    assert merge_block("", BLOCK) == BLOCK + "\n"


def test_merge_appends_after_existing_text() -> None:
    merged = merge_block("my own rules\n", BLOCK)
    assert merged.startswith("my own rules\n\n" + START_MARKER)


def test_merge_replaces_an_old_block_and_keeps_the_text_around_it() -> None:
    old = "before\n\n" + build_block(["OLDTEXT"]) + "\nafter\n"
    merged = merge_block(old, BLOCK)
    assert "OLDTEXT" not in merged and "one" in merged
    assert merged.startswith("before\n\n") and merged.endswith("\nafter\n")


def test_merge_is_idempotent() -> None:
    once = merge_block("x\n", BLOCK)
    assert merge_block(once, BLOCK) == once


@pytest.mark.parametrize("text", [START_MARKER, END_MARKER, END_MARKER + START_MARKER, START_MARKER * 2 + END_MARKER])
def test_merge_with_broken_markers_raises(text: str) -> None:
    with pytest.raises(ValueError):
        merge_block(text, BLOCK)


def test_read_parts_in_name_order_and_missing_folder_raises(tmp_path: Path) -> None:
    (tmp_path / "20-b.md").write_text("B", encoding="utf-8")
    (tmp_path / "10-a.md").write_text("A", encoding="utf-8")
    assert read_parts(tmp_path) == ["A", "B"]
    with pytest.raises(FileNotFoundError):
        read_parts(tmp_path / "empty")


def test_write_claude_md_dry_run_changes_nothing(tmp_path: Path) -> None:
    target = tmp_path / "CLAUDE.md"
    assert write_claude_md(target, ["x"], dry_run=True).startswith("would write")
    assert not target.exists()


def test_write_claude_md_second_run_is_unchanged(tmp_path: Path) -> None:
    target = tmp_path / "sub" / "CLAUDE.md"
    write_claude_md(target, ["x"], dry_run=False)
    assert write_claude_md(target, ["x"], dry_run=False).startswith("unchanged")


def test_copy_with_backup_keeps_the_old_file(tmp_path: Path) -> None:
    source, target = tmp_path / "s.md", tmp_path / "agents" / "s.md"
    source.write_text("new", encoding="utf-8")
    target.parent.mkdir()
    target.write_text("old", encoding="utf-8")
    report = copy_with_backup(source, target, dry_run=False)
    assert "backup" in report and target.read_text(encoding="utf-8") == "new"
    assert any(p.read_text(encoding="utf-8") == "old" for p in target.parent.glob("s.md.bak-*"))
    assert copy_with_backup(source, target, dry_run=False).startswith("unchanged")


def test_to_copilot_agent_keeps_the_body_and_replaces_the_frontmatter() -> None:
    claude = "---\nname: rev\ndescription: Reviews: things\nmodel: opus\ntools: Read, Grep\n---\nBody line.\n"
    assert to_copilot_agent(claude) == "---\nname: rev\ndescription: Reviews: things\ntools: [read, search, shell]\n---\nBody line.\n"


@pytest.mark.parametrize("text", ["no frontmatter", "---\nname: rev\n---\nbody"])
def test_to_copilot_agent_rejects_a_bad_agent_file(text: str) -> None:
    with pytest.raises(ValueError):
        to_copilot_agent(text)
