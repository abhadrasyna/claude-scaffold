"""Install the user-level files: a marked block in a ``CLAUDE.md`` or ``copilot-instructions.md`` file and the agent files.

The text between the two marker lines is replaced at each run. Text outside the markers is never changed.
"""

from __future__ import annotations

import re
import shutil
import time
from pathlib import Path

START_MARKER = "<!-- SCAFFOLD-USER-RULES:START (written by install_scaffold.py, edit outside the markers only) -->"
END_MARKER = "<!-- SCAFFOLD-USER-RULES:END -->"


def build_block(parts: list[str]) -> str:
    """Return the marker block that holds the ``parts``, without a trailing newline."""
    body = "\n\n".join(part.strip("\n") for part in parts)
    return f"{START_MARKER}\n{body}\n{END_MARKER}"


def merge_block(existing: str, block: str) -> str:
    """Return ``existing`` with the marker block replaced, or appended when no markers exist.

    Raises:
        ValueError: when only one marker exists, a marker repeats, or the end marker comes first.
    """
    starts, ends = existing.count(START_MARKER), existing.count(END_MARKER)
    if starts == 0 and ends == 0:
        if not existing.strip():
            return block + "\n"
        return existing.rstrip("\n") + "\n\n" + block + "\n"
    if starts != 1 or ends != 1:
        raise ValueError("the file must hold exactly one start marker and one end marker, or none")
    if existing.index(END_MARKER) < existing.index(START_MARKER):
        raise ValueError("the end marker comes before the start marker")
    head, rest = existing.split(START_MARKER, 1)
    tail = rest.split(END_MARKER, 1)[1]
    return head.rstrip("\n") + ("\n\n" if head.strip() else "") + block + tail


def read_parts(folder: Path) -> list[str]:
    """Return the text of each ``*.md`` file of ``folder`` in name order. Raises ``FileNotFoundError`` when there is none."""
    files = sorted(folder.glob("*.md"))
    if not files:
        raise FileNotFoundError(f"no markdown files in {folder}")
    return [file.read_text(encoding="utf-8") for file in files]


def write_claude_md(target: Path, parts: list[str], dry_run: bool) -> str:
    """Create or update the marker block in ``target`` and return a one-line report."""
    existing = target.read_text(encoding="utf-8") if target.is_file() else ""
    merged = merge_block(existing, build_block(parts))
    if merged == existing:
        return f"unchanged  {target}"
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(merged, encoding="utf-8")
    return f"{'would write' if dry_run else 'wrote'}  {target}"


def copy_with_backup(source: Path, target: Path, dry_run: bool) -> str:
    """Copy ``source`` to ``target``. A different existing ``target`` first gets a ``.bak-<time>`` copy."""
    if target.is_file() and target.read_bytes() == source.read_bytes():
        return f"unchanged  {target}"
    action = "would write" if dry_run else "wrote"
    note = ""
    if target.is_file():
        backup = target.with_name(f"{target.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        note = f" (backup {backup.name})"
        if not dry_run:
            shutil.copy2(target, backup)
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return f"{action}  {target}{note}"


def to_copilot_agent(text: str) -> str:
    """Return the Copilot CLI form of a Claude Code agent file: the same body with Copilot frontmatter.

    Raises:
        ValueError: when ``text`` has no frontmatter, or the frontmatter has no ``name`` or ``description``.
    """
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    if not match:
        raise ValueError("the agent file has no frontmatter")
    fields = {key.strip(): value.strip() for key, _, value in (line.partition(":") for line in match.group(1).splitlines()) if value}
    if "name" not in fields or "description" not in fields:
        raise ValueError("the agent frontmatter needs a name and a description")
    head = f"---\nname: {fields['name']}\ndescription: {fields['description']}\ntools: [read, search, shell]\n---\n"
    return head + match.group(2)


def write_copilot_agent(source: Path, target: Path, dry_run: bool) -> str:
    """Write the Copilot form of the Claude agent ``source`` to ``target``. A different existing ``target`` first gets a ``.bak-<time>`` copy."""
    converted = to_copilot_agent(source.read_text(encoding="utf-8"))
    if target.is_file() and target.read_text(encoding="utf-8") == converted:
        return f"unchanged  {target}"
    note = ""
    if target.is_file():
        backup = target.with_name(f"{target.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        note = f" (backup {backup.name})"
        if not dry_run:
            shutil.copy2(target, backup)
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(converted, encoding="utf-8")
    return f"{'would write' if dry_run else 'wrote'}  {target}{note}"
