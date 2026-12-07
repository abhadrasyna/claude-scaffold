#!/usr/bin/env python3
"""Run the project tasks on Linux, macOS and Windows: venv, test, lint, lint-fix, typecheck and all.

The ``Makefile`` calls this script, so a person without ``make`` (for example on Windows) runs the same tasks with
``python scripts/dev/tasks.py <task>``. Every task runs its commands in order and the exit code is 0 only when all commands succeed.
"""

from __future__ import annotations

import argparse
import subprocess  # nosec B404  # reason: runs fixed argv lists with no shell
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.dev.hooks.venv_paths import venv_bin  # noqa: E402 - needs the sys.path insert above

TASK_NAMES = ("venv", "test", "lint", "lint-fix", "typecheck", "all")
Runner = Callable[[Sequence[str], Path], int]


def build_commands(
    task: str, root: Path, windows: bool | None = None, base_python: str = "python3", test_path: str = ""
) -> list[list[str]]:
    """Return the argv lists of ``task``. Raise ``ValueError`` for an unknown task."""
    python = venv_bin(root, "python", windows)
    ruff = venv_bin(root, "ruff", windows)
    if task == "venv":
        return [
            [base_python, "-m", "venv", str(root / ".venv")],
            [python, "-m", "pip", "install", "-r", "requirements-dev.txt"],
            [venv_bin(root, "pre-commit", windows), "install"],
        ]
    if task == "test":
        pytest = [python, "-m", "pytest"] + ([test_path] if test_path else [])
        return [pytest, [python, "-m", "pytest", "-c", "tooling/ste-lint/pytest.ini", "tooling/ste-lint/tests", "-q"]]
    if task == "lint":
        return [[ruff, "check", "src", "scripts", "tests"]]
    if task == "lint-fix":
        return [[ruff, "check", "--fix", "src", "scripts", "tests"]]
    if task == "typecheck":
        return [[venv_bin(root, "mypy", windows), "src"]]
    if task == "all":
        return [cmd for name in ("lint", "typecheck", "test") for cmd in build_commands(name, root, windows)]
    raise ValueError(f"unknown task: {task}")


def _run(argv: Sequence[str], cwd: Path) -> int:
    print("+ " + " ".join(argv))
    try:
        return subprocess.run(list(argv), cwd=cwd, check=False).returncode  # nosec B603
    except FileNotFoundError:
        print(f"error: {argv[0]} not found. Run the task 'venv' first.", file=sys.stderr)
        return 127


def run_task(task: str, root: Path, runner: Runner = _run, **kwargs: object) -> int:
    """Run all commands of ``task`` and return 0 when all pass. The task 'venv' skips the creation of an existing ``.venv``."""
    commands = build_commands(task, root, **kwargs)  # type: ignore[arg-type]
    if task == "venv" and (root / ".venv").is_dir():
        commands = commands[1:]
    codes = [runner(cmd, root) for cmd in commands]
    return 0 if all(code == 0 for code in codes) else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Parse the arguments and run the task."""
    parser = argparse.ArgumentParser(description="Run a project task.")
    parser.add_argument("task", choices=TASK_NAMES)
    parser.add_argument("--python", default=sys.executable, help="Python used to create .venv (task 'venv' only).")
    parser.add_argument("--path", default="", help="One test file or folder (task 'test' only).")
    args = parser.parse_args(argv)
    return run_task(args.task, REPO_ROOT, base_python=args.python, test_path=args.path)


if __name__ == "__main__":
    sys.exit(main())
