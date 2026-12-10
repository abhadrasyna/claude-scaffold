"""Tests for scaffold_lib/install.py and install_scaffold.py. Temporary folders only. No real venv, no network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import install_scaffold
from scaffold_lib.config import InstallConfig
from scaffold_lib.install import InstallError, git_bash_warning, install, setup_project
from scaffold_lib.paths import ConfigError

ROOT = Path(__file__).resolve().parents[1]


def make_cfg(tmp_path: Path, **changes: object) -> InstallConfig:
    claude = tmp_path / "claude"
    claude.mkdir(exist_ok=True)
    values: dict[str, object] = {
        "target_repo": tmp_path / "proj", "project_name": "Demo", "python": "python", "claude_dir": claude,
        "user_level_scope": "user", "machine_dir": None, "create_venv": False, "git_init": False,
    }
    values.update(changes)
    return InstallConfig(**values)  # type: ignore[arg-type]


def test_install_creates_the_project_and_fills_the_tokens(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path)
    install(cfg, ROOT, windows=False, dry_run=False, env={})
    proj = cfg.target_repo
    assert "# Demo" in (proj / "AGENTS.md").read_text(encoding="utf-8")
    settings = json.loads((proj / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert "hooks" in settings
    assert not list(proj.rglob("*.tmpl"))
    assert (proj / ".pre-commit-config.yaml").is_file()


def test_install_writes_the_user_level_files(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path)
    install(cfg, ROOT, windows=False, dry_run=False, env={})
    assert "SCAFFOLD-USER-RULES:START" in (cfg.claude_dir / "CLAUDE.md").read_text(encoding="utf-8")
    assert (cfg.claude_dir / "agents" / "code-reviewer.md").is_file()


def test_copilot_scope_user_writes_instructions_and_converted_agent(tmp_path: Path) -> None:
    copilot = tmp_path / "copilot"
    copilot.mkdir()
    cfg = make_cfg(tmp_path, copilot_dir=copilot)
    install(cfg, ROOT, windows=False, dry_run=False, env={})
    assert "SCAFFOLD-USER-RULES:START" in (copilot / "copilot-instructions.md").read_text(encoding="utf-8")
    agent = (copilot / "agents" / "code-reviewer.agent.md").read_text(encoding="utf-8")
    assert "tools: [read, search, shell]" in agent and "model:" not in agent


def test_copilot_only_install_skips_the_missing_claude_dir(tmp_path: Path) -> None:
    copilot = tmp_path / "copilot"
    copilot.mkdir()
    cfg = make_cfg(tmp_path, claude_dir=tmp_path / "nope", copilot_dir=copilot)
    report = install(cfg, ROOT, windows=False, dry_run=False, env={})
    assert (copilot / "copilot-instructions.md").is_file()
    assert not (tmp_path / "nope").exists()
    assert any("skipped" in line and "Claude" in line for line in report)


def test_scope_none_writes_no_copilot_files(tmp_path: Path) -> None:
    copilot = tmp_path / "copilot"
    copilot.mkdir()
    install(make_cfg(tmp_path, user_level_scope="none", copilot_dir=copilot), ROOT, windows=False, dry_run=False, env={})
    assert list(copilot.iterdir()) == []


def test_machine_scope_writes_the_rules_into_machine_dir_and_the_agent_into_claude_dir(tmp_path: Path) -> None:
    machine = tmp_path / "machine"
    machine.mkdir()
    cfg = make_cfg(tmp_path, user_level_scope="machine", machine_dir=machine)
    install(cfg, ROOT, windows=False, dry_run=False, env={})
    assert (machine / "CLAUDE.md").is_file()
    assert not (cfg.claude_dir / "CLAUDE.md").exists()
    assert (cfg.claude_dir / "agents" / "code-reviewer.md").is_file()


def test_scope_none_writes_nothing_outside_the_project(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path, user_level_scope="none")
    install(cfg, ROOT, windows=False, dry_run=False, env={})
    assert list(cfg.claude_dir.iterdir()) == []


def test_second_run_skips_existing_files_and_keeps_edits(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path)
    install(cfg, ROOT, windows=False, dry_run=False, env={})
    (cfg.target_repo / "CONTEXT.md").write_text("my edit", encoding="utf-8")
    report = install(cfg, ROOT, windows=False, dry_run=False, env={})
    assert (cfg.target_repo / "CONTEXT.md").read_text(encoding="utf-8") == "my edit"
    assert "skipped    CONTEXT.md (exists)" in report


def test_dry_run_changes_nothing(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path)
    report = install(cfg, ROOT, windows=False, dry_run=True, env={})
    assert not cfg.target_repo.exists()
    assert list(cfg.claude_dir.iterdir()) == []
    assert any(line.startswith("would create") for line in report)


def test_missing_claude_dir_raises(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path, claude_dir=tmp_path / "nope")
    with pytest.raises(ConfigError, match="claude_dir"):
        install(cfg, ROOT, windows=False, dry_run=False, env={})


def test_missing_parent_of_target_raises(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path, target_repo=tmp_path / "a" / "b")
    with pytest.raises(ConfigError, match="parent folder"):
        install(cfg, ROOT, windows=False, dry_run=False, env={})


def test_windows_install_uses_scripts_folder_in_the_settings(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path)
    install(cfg, ROOT, windows=True, dry_run=False, env={}, which=lambda name: "git.exe")
    text = (cfg.target_repo / ".claude" / "settings.json").read_text(encoding="utf-8")
    assert ".venv/Scripts/python.exe" in text and '"shell": "bash"' in text


def test_git_bash_warning_only_on_windows_without_git(tmp_path: Path) -> None:
    assert git_bash_warning(False, {}, lambda name: None) is None
    assert git_bash_warning(True, {}, lambda name: "git.exe") is None
    assert "Git for Windows" in (git_bash_warning(True, {}, lambda name: None) or "")
    bash = tmp_path / "bash.exe"
    bash.write_text("", encoding="utf-8")
    assert git_bash_warning(True, {"CLAUDE_CODE_GIT_BASH_PATH": str(bash)}, lambda name: None) is None


def test_setup_project_runs_the_steps_in_order_with_the_windows_python(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path, create_venv=True, git_init=True)
    cfg.target_repo.mkdir()
    calls: list[list[str]] = []

    def fake_run(argv: list[str], cwd: Path) -> tuple[int, str]:
        calls.append(argv)
        return 0, "{}"

    setup_project(cfg, windows=True, dry_run=False, run=fake_run)
    assert calls[0][:2] == ["git", "init"]
    assert calls[1] == ["python", "-m", "venv", ".venv"]
    assert calls[2][0] == ".venv/Scripts/python.exe"
    assert (cfg.target_repo / ".secrets.baseline").is_file()


def test_setup_project_failed_step_raises(tmp_path: Path) -> None:
    cfg = make_cfg(tmp_path, create_venv=True)
    cfg.target_repo.mkdir()
    with pytest.raises(InstallError, match="create .venv"):
        setup_project(cfg, windows=False, dry_run=False, run=lambda argv, cwd: (1, "boom"))


def test_cli_returns_one_and_prints_the_error_for_a_missing_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert install_scaffold.main(["--config", str(tmp_path / "none.ini")]) == 1
    assert "does not exist" in capsys.readouterr().err


def test_cli_dry_run_with_a_config_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    claude = tmp_path / "claude"
    claude.mkdir()
    ini = tmp_path / "scaffold.ini"
    ini.write_text(f"[install]\ntarget_repo = {tmp_path / 'p'}\nclaude_dir = {claude}\ncreate_venv = false\ngit_init = false\n", encoding="utf-8")
    assert install_scaffold.main(["--config", str(ini), "--dry-run"]) == 0
    assert "Dry run" in capsys.readouterr().out
    assert not (tmp_path / "p").exists()
