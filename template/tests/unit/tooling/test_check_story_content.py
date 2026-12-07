"""Tests for tooling/docs-plan/check_story_content.py (offline: tmp_path fixtures, injected SHA resolver)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tooling" / "docs-plan"))  # hyphenated dir: not a package
import check_story_content as csc  # noqa: E402

GOOD_SHA = "abc1234"
SPEC = (
    "## {id}\n\n**Files to change:**\n- `a.py` — thing\n\n**What to implement:**\n1. Do something different\n\n"
    "**Tests:**\n- `test_specific_name` — checks it\n\n**Verify:** `pytest -q` passes\n\n**Commit:** `feat: x`\n"
)


def always(_sha: str) -> bool:
    return True


def never(_sha: str) -> bool:
    return False


def task_line(task_id: str, title: str = "Build the widget", ticked: bool = False, sha: str = "—") -> str:
    box = "x" if ticked else " "
    return f"- [{box}] **{task_id}** — {title} | Owner: me | Model: n/a | Review: none | SHA: {sha}\n"


def make_story(
    root: Path,
    tasks: str | None = None,
    stories: str | None = None,
    name: str = "demo",
    extra: dict[str, str] | None = None,
) -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "prompt.md").write_text("# Demo\n\nWhy this exists.\n", encoding="utf-8")
    (folder / "tasks.md").write_text(
        tasks if tasks is not None else "# Demo — tasks\n\n" + task_line("D-1"), encoding="utf-8"
    )
    (folder / "stories.md").write_text(
        stories if stories is not None else "# Demo — stories\n\n" + SPEC.format(id="D-1"), encoding="utf-8"
    )
    for fname, text in (extra or {}).items():
        (folder / fname).write_text(text, encoding="utf-8")
    return folder


def messages(findings: list, level: str | None = None) -> str:
    return "\n".join(f.message for f in findings if level is None or f.level == level)


def test_clean_story_has_no_findings(tmp_path: Path) -> None:
    assert csc.check_story(make_story(tmp_path), always) == []


def test_template_placeholder_is_error(tmp_path: Path) -> None:
    tasks = "# Demo\n\n- [ ] **D-1** — Build | Owner: <who> | SHA: —\n\nTodo: <ID-1> remains.\n"
    findings = csc.check_story(make_story(tmp_path, tasks=tasks), always)
    assert any(f.level == "error" and "<ID-1>" in f.message for f in findings)


def test_task_without_spec_is_error(tmp_path: Path) -> None:
    tasks = "# Demo\n\n" + task_line("D-1") + task_line("D-2")
    findings = csc.check_story(make_story(tmp_path, tasks=tasks), always)
    assert any(f.level == "error" and "D-2" in f.message for f in findings)


def test_spec_without_commit_line_is_error(tmp_path: Path) -> None:
    stories = "# S\n\n" + SPEC.format(id="D-1").replace("**Commit:** `feat: x`\n", "")
    findings = csc.check_story(make_story(tmp_path, stories=stories), always)
    assert any(f.level == "error" and "Commit" in f.message for f in findings)


def test_not_designed_task_is_exempt_from_spec_headers(tmp_path: Path) -> None:
    tasks = "# Demo\n\n" + task_line("D-1") + task_line("D-2", title="Health signals (not designed; design first)")
    stories = "# S\n\n" + SPEC.format(id="D-1") + "\n## D-2 — Health signals\n\nNot designed. Design with the user.\n"
    assert csc.check_story(make_story(tmp_path, tasks=tasks, stories=stories), always) == []


def test_step_repeating_title_is_warned(tmp_path: Path) -> None:
    stories = "# S\n\n" + SPEC.format(id="D-1").replace("Do something different", "Build the widget.")
    findings = csc.check_story(make_story(tmp_path, stories=stories), always)
    assert any(f.level == "warn" and "repeats the task title" in f.message for f in findings)


def test_generic_test_names_are_warned(tmp_path: Path) -> None:
    stories = "# S\n\n" + SPEC.format(id="D-1").replace("test_specific_name", "test_happy_path")
    findings = csc.check_story(make_story(tmp_path, stories=stories), always)
    assert any(f.level == "warn" and "test_happy_path" in f.message for f in findings)


def test_unresolvable_sha_is_warned(tmp_path: Path) -> None:
    tasks = "# Demo\n\n" + task_line("D-1", ticked=True, sha=GOOD_SHA)
    findings = csc.check_story(make_story(tmp_path, tasks=tasks), never)
    assert any(f.level == "warn" and "does not resolve" in f.message for f in findings)
    assert csc.check_story(make_story(tmp_path, tasks=tasks, name="other"), always) == []


def test_oversized_stories_md_is_warned(tmp_path: Path) -> None:
    big = "\n".join(f"filler{i} " * 20 for i in range(110))
    stories = "# S\n\n" + SPEC.format(id="D-1") + "\n" + big
    findings = csc.check_story(make_story(tmp_path, stories=stories), always)
    assert any(f.level == "warn" and "words" in f.message for f in findings)


def test_verbatim_paragraph_across_files_is_warned(tmp_path: Path) -> None:
    para = " ".join(f"alpha{i}" for i in range(20))
    folder = make_story(tmp_path, extra={"extra.md": f"# Extra\n\n{para}\n"})
    (folder / "prompt.md").write_text(f"# Demo\n\n{para}\n", encoding="utf-8")
    findings = csc.check_story(folder, always)
    assert any(f.level == "warn" and "repeated in" in f.message for f in findings)


def test_letter_suffix_task_id_matches_heading(tmp_path: Path) -> None:
    tasks = "# Demo\n\n" + task_line("DM-12b")
    stories = "# S\n\n" + SPEC.format(id="DM-12b")
    assert csc.check_story(make_story(tmp_path, tasks=tasks, stories=stories), always) == []
    assert csc.parse_task_ids(tasks) == ["DM-12b"]


def test_backticked_placeholder_is_not_flagged(tmp_path: Path) -> None:
    fenced = "```\n<ID-1> and <path>\n```\n"
    stories = "# S\n\n" + SPEC.format(id="D-1") + "\nQuote `<Story title>` here.\n\n" + fenced
    assert csc.check_story(make_story(tmp_path, stories=stories), always) == []


def test_ticked_task_missing_verify_is_warn_not_error(tmp_path: Path) -> None:
    stories = "# S\n\n" + SPEC.format(id="D-1").replace("**Verify:**", "**Notes:**")
    tasks = "# Demo\n\n" + task_line("D-1", ticked=True, sha=GOOD_SHA)
    findings = csc.check_story(make_story(tmp_path, tasks=tasks, stories=stories), always)
    assert any("Verify" in f.message and f.level == "warn" for f in findings)
    assert not any(f.level == "error" for f in findings)


def test_open_task_with_tests_but_no_verify_is_error(tmp_path: Path) -> None:
    stories = "# S\n\n" + SPEC.format(id="D-1").replace("**Verify:** `pytest -q` passes\n\n", "")
    findings = csc.check_story(make_story(tmp_path, stories=stories), always)
    assert any(f.level == "error" and "Verify" in f.message for f in findings)


def test_all_skips_template_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setattr(csc.css, "PLAN_DIR", tmp_path)
    make_story(tmp_path, name="_TEMPLATE", tasks="# T\n\n" + task_line("<ID-1>"))
    make_story(tmp_path, name="demo")
    assert csc.main(["--all"], always) == 0
    out = capsys.readouterr().out
    assert "_TEMPLATE" not in out


def test_staged_ignores_top_level_file_and_missing_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("# Plan\n", encoding="utf-8")
    monkeypatch.setattr(csc.css, "_staged_folders", lambda: [readme, tmp_path / "deleted-story"])
    assert csc.main(["--staged"], always) == 0
    assert capsys.readouterr().out == ""


def test_staged_fails_on_error_but_not_on_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    warn_only = "# S\n\n" + SPEC.format(id="D-1").replace("test_specific_name", "test_edge_case")
    broken = "# S\n\n" + SPEC.format(id="D-1").replace("**Commit:** `feat: x`\n", "")
    warn_dir = make_story(tmp_path, stories=warn_only, name="warns")
    err_dir = make_story(tmp_path, stories=broken, name="errors")
    monkeypatch.setattr(csc.css, "_staged_folders", lambda: [warn_dir])
    assert csc.main(["--staged"], always) == 0
    monkeypatch.setattr(csc.css, "_staged_folders", lambda: [err_dir])
    assert csc.main(["--staged"], always) == 1


def test_unknown_flag_is_rejected(capsys: pytest.CaptureFixture) -> None:
    assert csc.main(["--stagged"], always) == 2
    assert "unknown option" in capsys.readouterr().out


def test_main_explicit_path_fails_on_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setattr(csc.css, "PLAN_DIR", tmp_path)
    stories = "# S\n\n" + SPEC.format(id="D-1").replace("test_specific_name", "test_edge_case")
    folder = make_story(tmp_path, stories=stories)
    assert csc.main([str(folder)], always) == 1
    assert "test_edge_case" in capsys.readouterr().out


def make_epic(root: Path, name: str) -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "prompt.md").write_text("# Epic\n\nRouter.\n", encoding="utf-8")
    (folder / "README.md").write_text("# Epic\n\nIndex.\n", encoding="utf-8")
    return folder


def test_story_folders_finds_the_stories_of_a_nested_epic(tmp_path: Path) -> None:
    outer = make_epic(tmp_path, "outer")
    flat = make_story(outer, name="flat")
    inner = make_epic(outer, "inner")
    deep_a = make_story(inner, name="a")
    deep_b = make_story(inner, name="b")
    assert csc.story_folders(outer) == [flat, deep_a, deep_b]


def test_main_reports_an_error_in_a_nested_epic_story(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setattr(csc.css, "PLAN_DIR", tmp_path)
    inner = make_epic(make_epic(tmp_path, "outer"), "inner")
    make_story(inner, stories="# S\n\n" + SPEC.format(id="D-1") + "\n<path>\n", name="deep")
    assert csc.main([str(tmp_path / "outer")], always) == 1
    assert "deep" in capsys.readouterr().out
