"""Install the scaffold into a project folder and, on request, into the user-level or machine-level Claude folder."""

from __future__ import annotations

import shutil
import subprocess  # nosec B404  # reason: runs fixed argv lists with no shell
from collections.abc import Callable, Mapping
from pathlib import Path

from scaffold_lib.config import InstallConfig
from scaffold_lib.paths import ConfigError, venv_bin_rel, venv_python_rel
from scaffold_lib.render import render_precommit, render_settings, render_tokens
from scaffold_lib.userlevel import copy_with_backup, read_parts, write_claude_md, write_copilot_agent

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
TOKEN_FILES = {"AGENTS.md", "CONTEXT.md"}
RENDERED = {".claude/settings.json.tmpl": ".claude/settings.json", ".pre-commit-config.yaml.tmpl": ".pre-commit-config.yaml"}
Runner = Callable[[list[str], Path], tuple[int, str]]


class InstallError(RuntimeError):
    """Raised when an installation step fails."""


def run_command(argv: list[str], cwd: Path) -> tuple[int, str]:
    """Run ``argv`` with no shell and return ``(exit code, stdout)``. A missing program gives code 127."""
    try:
        proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, check=False)  # nosec B603
    except FileNotFoundError:
        return 127, f"{argv[0]} not found"
    return proc.returncode, proc.stdout + proc.stderr


def list_template_files(template_root: Path) -> list[Path]:
    """Return the files of the template, relative to ``template_root``, in name order."""
    found = [p for p in template_root.rglob("*") if p.is_file() and not SKIP_DIRS & set(p.relative_to(template_root).parts)]
    return sorted(p.relative_to(template_root) for p in found)


def _content_for(source: Path, rel: Path, project_name: str, windows: bool) -> tuple[Path, bytes]:
    """Return the target path (relative) and the bytes to write for one template file."""
    key = rel.as_posix()
    if key in RENDERED:
        text = source.read_text(encoding="utf-8")
        render = render_settings if key.startswith(".claude/") else render_precommit
        return Path(RENDERED[key]), render(text, windows).encode("utf-8")
    if rel.name in TOKEN_FILES and rel.parent == Path("."):
        text = render_tokens(source.read_text(encoding="utf-8"), {"PROJECT_NAME": project_name})
        return rel, text.encode("utf-8")
    return rel, source.read_bytes()


def copy_template(template_root: Path, target: Path, project_name: str, windows: bool, dry_run: bool) -> list[str]:
    """Copy the template into ``target``. An existing file is never overwritten. Return one report line for each file."""
    report: list[str] = []
    for rel in list_template_files(template_root):
        dest_rel, data = _content_for(template_root / rel, rel, project_name, windows)
        dest = target / dest_rel
        if dest.exists():
            report.append(f"skipped    {dest_rel.as_posix()} (exists)")
            continue
        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        report.append(f"{'would create' if dry_run else 'created'}  {dest_rel.as_posix()}")
    return report


def install_user_level(user_root: Path, cfg: InstallConfig, dry_run: bool) -> list[str]:
    """Install the user-level files for ``cfg.user_level_scope`` and return the report lines."""
    if cfg.user_level_scope == "none":
        return ["user-level files: not installed (user_level_scope = none)"]
    copilot_ready = cfg.copilot_dir is not None and cfg.copilot_dir.is_dir()
    claude_ready = cfg.claude_dir.is_dir()
    if not claude_ready and not copilot_ready:
        raise ConfigError(
            f"neither claude_dir {cfg.claude_dir} nor copilot_dir {cfg.copilot_dir} exists. Start Claude Code or Copilot CLI once, or create the folder."
        )
    parts = read_parts(user_root / "claude-md")
    lines: list[str] = []
    if claude_ready:
        md_home = cfg.machine_dir if cfg.user_level_scope == "machine" and cfg.machine_dir else cfg.claude_dir
        try:
            lines.append(write_claude_md(md_home / "CLAUDE.md", parts, dry_run))
        except PermissionError as exc:
            raise InstallError(f"cannot write to {md_home}. A machine-level install needs administrator rights.") from exc
        for agent in sorted((user_root / "agents").glob("*.md")):
            lines.append(copy_with_backup(agent, cfg.claude_dir / "agents" / agent.name, dry_run))
    else:
        lines.append(f"skipped    Claude user-level files (claude_dir {cfg.claude_dir} does not exist)")
    if copilot_ready and cfg.copilot_dir is not None:
        lines.append(write_claude_md(cfg.copilot_dir / "copilot-instructions.md", parts, dry_run))
        for agent in sorted((user_root / "agents").glob("*.md")):
            lines.append(write_copilot_agent(agent, cfg.copilot_dir / "agents" / f"{agent.stem}.agent.md", dry_run))
    else:
        lines.append(f"skipped    Copilot user-level files (copilot_dir {cfg.copilot_dir} does not exist)")
    return lines


def git_bash_warning(windows: bool, env: Mapping[str, str], which: Callable[[str], str | None] = shutil.which) -> str | None:
    """Return a warning text when the hooks cannot run on Windows because Git Bash is missing, else ``None``."""
    if not windows:
        return None
    configured = env.get("CLAUDE_CODE_GIT_BASH_PATH", "")
    if configured and Path(configured).is_file():
        return None
    if which("git"):
        return None
    return "Git for Windows was not found. The hooks run in Git Bash on Windows. Install Git for Windows, or set CLAUDE_CODE_GIT_BASH_PATH."


def setup_project(cfg: InstallConfig, windows: bool, dry_run: bool, run: Runner = run_command) -> list[str]:
    """Create the git repo, the ``.venv``, the secrets baseline and the git hooks. Raise ``InstallError`` on a failed step."""
    if not cfg.create_venv and not cfg.git_init:
        return ["setup steps: skipped (create_venv = false, git_init = false)"]
    root = cfg.target_repo
    steps: list[tuple[str, list[str]]] = []
    if cfg.git_init and not (root / ".git").exists():
        steps.append(("git init", ["git", "init", "-q", "-b", "main"]))
    py = venv_python_rel(windows)
    if cfg.create_venv:
        if not (root / ".venv").exists():
            steps.append(("create .venv", [cfg.python, "-m", "venv", ".venv"]))
        steps.append(("install requirements-dev.txt", [py, "-m", "pip", "install", "-q", "-r", "requirements-dev.txt"]))
    report: list[str] = []
    for label, argv in steps:
        report.append(f"{'would run' if dry_run else 'ran'}  {label}")
        if dry_run:
            continue
        code, output = run(argv, root)
        if code != 0:
            raise InstallError(f"step '{label}' failed with exit code {code}:\n{output.strip()}")
    report += _finish_hooks(cfg, windows, dry_run, run)
    return report


def _finish_hooks(cfg: InstallConfig, windows: bool, dry_run: bool, run: Runner) -> list[str]:
    """Write the secrets baseline and install the pre-commit git hooks. Needs the ``.venv`` and a git repo."""
    root = cfg.target_repo
    if not cfg.create_venv:
        return []
    if dry_run:
        return ["would run  detect-secrets baseline and pre-commit install"]
    report: list[str] = []
    baseline = root / ".secrets.baseline"
    if not baseline.exists():
        code, output = run([f"{venv_bin_rel(windows)}/detect-secrets", "scan"], root)
        if code != 0:
            raise InstallError(f"step 'detect-secrets scan' failed with exit code {code}:\n{output.strip()}")
        baseline.write_text(output, encoding="utf-8")
        report.append("ran  detect-secrets scan")
    if (root / ".git").exists():
        code, output = run([f"{venv_bin_rel(windows)}/pre-commit", "install"], root)
        if code != 0:
            raise InstallError(f"step 'pre-commit install' failed with exit code {code}:\n{output.strip()}")
        report.append("ran  pre-commit install")
    return report


def install(
    cfg: InstallConfig,
    scaffold_root: Path,
    windows: bool,
    dry_run: bool,
    env: Mapping[str, str],
    run: Runner = run_command,
    which: Callable[[str], str | None] = shutil.which,
) -> list[str]:
    """Run the whole installation and return the report lines. Raises ``ConfigError`` or ``InstallError``."""
    if not cfg.target_repo.parent.is_dir():
        raise ConfigError(f"the parent folder of target_repo does not exist: {cfg.target_repo.parent}")
    report = [f"project folder: {cfg.target_repo}"]
    warning = git_bash_warning(windows, env, which)
    if warning:
        report.append(f"WARNING  {warning}")
    if not dry_run:
        cfg.target_repo.mkdir(exist_ok=True)
    report += copy_template(scaffold_root / "template", cfg.target_repo, cfg.project_name, windows, dry_run)
    report += install_user_level(scaffold_root / "user-level", cfg, dry_run)
    report += setup_project(cfg, windows, dry_run, run)
    return report
