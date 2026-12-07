"""Fail if one skill name exists under two skill roots.

Enforced by the ``duplicate-skills`` pre-commit hook. A skill name is the parent
directory of a ``SKILL.md`` directly under ``.claude/skills/``, ``.github/skills/``
or ``.agents/skills/``. Two roots holding the same name means two tools may load
different copies (Copilot CLI loaded the weaker ``.github`` copy of ``commit``).

The check lists directories only. It never reads file contents and never uses
the network. Run directly; ``print`` is the pre-commit output contract.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKILL_ROOTS = (".claude/skills", ".github/skills", ".agents/skills")
_SKILL_PATH = re.compile(r"^(?:\.claude|\.github|\.agents)/skills/([^/]+)/SKILL\.md$")


def find_duplicates(paths: list[str]) -> list[str]:
    """Report skill names that appear under more than one skill root.

    Args:
        paths: Repo-relative paths with forward slashes. Paths that are not a
            ``SKILL.md`` directly inside a skill directory are ignored.

    Returns:
        One message per duplicated name, naming every path; empty if none.
    """
    by_name: dict[str, list[str]] = {}
    for path in paths:
        match = _SKILL_PATH.match(path)
        if match:
            by_name.setdefault(match.group(1), []).append(path)
    return [
        f"skill '{name}' exists under {len(found)} roots: {' and '.join(sorted(found))}"
        for name, found in sorted(by_name.items())
        if len(found) > 1
    ]


def list_skill_files(root: Path) -> list[str]:
    """List the ``SKILL.md`` paths under the skill roots of ``root``, repo-relative."""
    found: list[str] = []
    for skill_root in SKILL_ROOTS:
        base = root / skill_root
        if base.is_dir():
            found.extend(path.relative_to(root).as_posix() for path in base.glob("*/SKILL.md"))
    return sorted(found)


def main(argv: list[str]) -> int:
    """Scan the skill roots under ``--root``; return 1 if a name is duplicated."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repo root that holds the skill roots")
    args = parser.parse_args(argv)
    violations = find_duplicates(list_skill_files(Path(args.root)))
    for message in violations:
        print(message)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
