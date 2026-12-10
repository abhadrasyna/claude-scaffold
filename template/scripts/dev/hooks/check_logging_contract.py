"""Block staged ``scripts/`` entry points that break the logging contract (AGENTS.md "Python conventions").

Enforced by the ``logging-contract`` pre-commit hook. Flags, in staged ``scripts/**/*.py``:

* a file with a module-level ``def main(`` / ``async def main(`` and an ``if __name__ == "__main__":`` guard that never calls ``init_logging()`` or ``setup_logging()``
  (both are in ``src/lib/logging/``; ``init_logging()`` also binds a flow-correlation-id);
* any ``logging.basicConfig(...)`` call (only ``src/lib/logging/setup.py`` may configure logging);
* a bare ``logging.getLogger(__name__)`` or ``getLogger(name=__name__)`` (it logs as ``__main__`` when run as a script, losing module context).

``import logging as lg`` and ``from logging import basicConfig, getLogger`` (with or without ``as``) are resolved, so aliases do not dodge the rules.

Unlike ``ih-trace-lab``'s version this blocks: any violation exits 1. ``scripts/dev/`` (pre-commit helpers; output contract is ``print``, same
carve-out as ``check_md_line_length.py``) is exempt from the "main without setup_logging()" rule ONLY; basicConfig and bare getLogger(__name__)
are still flagged there. Run directly; ``print`` is the pre-commit output contract, not a log line.
"""

from __future__ import annotations

import argparse
import ast

if __package__ in (None, ""):  # run as a script by pre-commit: sys.path[0] is this directory
    import staged_git
else:
    from scripts.dev.hooks import staged_git

SECTION = 'AGENTS.md "Python conventions"'
SETUP_EXEMPT_PREFIXES = ("scripts/dev/",)


def _logging_aliases(tree: ast.AST) -> tuple[set[str], dict[str, str]]:
    """Return (names bound to the ``logging`` module, ``{local name: logging attribute}`` from ``from logging import``)."""
    modules = {"logging"}
    members: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(a.asname or a.name for a in node.names if a.name == "logging")
        elif isinstance(node, ast.ImportFrom) and node.module == "logging" and node.level == 0:
            members.update({a.asname or a.name: a.name for a in node.names})
    return modules, members


def _call_name(node: ast.Call, modules: set[str], members: dict[str, str]) -> str:
    """Return the name of a call target, e.g. ``logging.basicConfig`` (aliases resolved) or ``setup_logging``."""
    func = node.func
    if isinstance(func, ast.Name):
        return f"logging.{members[func.id]}" if func.id in members else func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        base = "logging" if func.value.id in modules else func.value.id
        return f"{base}.{func.attr}"
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _passes_dunder_name(call: ast.Call) -> bool:
    """True when ``__name__`` is passed positionally or as ``name=__name__``."""
    args = list(call.args) + [k.value for k in call.keywords if k.arg == "name"]
    return any(isinstance(a, ast.Name) and a.id == "__name__" for a in args)


def _is_main_guard(node: ast.stmt) -> bool:
    """True for a module-level ``if __name__ == "__main__":``."""
    if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
        return False
    left = node.test.left
    return isinstance(left, ast.Name) and left.id == "__name__" and len(node.test.comparators) == 1


def check_source(path: str, content: str) -> list[str]:
    """Return the logging-contract violations of one file; ``[]`` when clean or out of scope."""
    if not path.startswith("scripts/") or not path.endswith(".py"):
        return []
    try:
        tree = ast.parse(content, filename=path)
    except SyntaxError as exc:
        return [
            f"{path}: cannot parse ({exc.msg}, line {exc.lineno}); fix the syntax error so the logging contract can be checked."
        ]
    violations: list[str] = []
    modules, members = _logging_aliases(tree)
    calls = [(c, _call_name(c, modules, members)) for c in ast.walk(tree) if isinstance(c, ast.Call)]
    names = {name for _, name in calls}
    has_main = any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "main" for n in tree.body)
    has_guard = any(_is_main_guard(n) for n in tree.body)
    setup_exempt = path.startswith(SETUP_EXEMPT_PREFIXES)
    if (
        has_main
        and has_guard
        and not setup_exempt
        and not names & {"init_logging", "setup_logging"}
    ):
        violations.append(
            f"{path}: entry point defines main() and a __main__ guard but never calls init_logging() or setup_logging(). Add "
            f"`from src.lib.logging.bootstrap import init_logging` and call init_logging(\"<slug>\") at the top of main() ({SECTION})."
        )
    for call, name in calls:
        if name == "logging.basicConfig":
            violations.append(
                f"{path}:{call.lineno}: logging.basicConfig() is only allowed in src/lib/logging/setup.py. "
                f"Remove it and call init_logging() instead ({SECTION})."
            )
        if name == "logging.getLogger" and _passes_dunder_name(call):
            violations.append(
                f"{path}:{call.lineno}: bare logging.getLogger(__name__) logs as '__main__' when run as a script. "
                f'Use a fixed name, e.g. logging.getLogger("scripts.<module>") ({SECTION}).'
            )
    return violations


def check_files(contents: dict[str, str]) -> list[str]:
    """Run :func:`check_source` over ``{path: content}`` and concatenate the violations."""
    violations: list[str] = []
    for path in sorted(contents):
        violations.extend(check_source(path, contents[path]))
    return violations


def main(argv: list[str] | None = None) -> int:
    """Read each path's staged content and exit 1 if any violation was found."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="repo-relative paths (pre-commit passes the staged ones)")
    parser.add_argument("--rev", default="", help="read content at this commit instead of the index (dry runs)")
    args = parser.parse_args(argv)
    contents = {p: staged_git.read_content(p, args.rev) for p in args.paths}
    violations = check_files(contents)
    for message in violations:
        print(message)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
