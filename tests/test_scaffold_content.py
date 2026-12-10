"""Content checks of the whole scaffold: no domain words, no secret files, all hook scripts present."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r"lightstep|athena|tenant|white_rabbit|synamedia|pagerduty|ih-go|abhadra", re.IGNORECASE)
SECRET_NAMES = {".env", ".mcp.json", ".secrets.baseline", "session_audit.jsonl", "settings.local.json", "history.jsonl", ".credentials.json"}
SKIP = {".git", "__pycache__", ".pytest_cache", ".venv", "scaffold.ini"}  # scaffold.ini is the local, gitignored config of one person


def scaffold_files() -> list[Path]:
    return [p for p in ROOT.rglob("*") if p.is_file() and not SKIP & set(p.relative_to(ROOT).parts)]


def test_no_domain_words_in_the_scaffold() -> None:
    hits = []
    for path in scaffold_files():
        if path.relative_to(ROOT).parts[0] == "tests":
            continue  # this file names the banned words on purpose
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if BANNED.search(text):
            hits.append(path.relative_to(ROOT).as_posix())
    assert hits == []


def test_no_secret_or_personal_files_in_the_scaffold() -> None:
    assert [p.name for p in scaffold_files() if p.name in SECRET_NAMES] == []


def test_every_hook_script_named_in_the_settings_template_exists() -> None:
    text = (ROOT / "template" / ".claude" / "settings.json.tmpl").read_text(encoding="utf-8")
    scripts = re.findall(r"scripts/dev/hooks/[a-z_]+\.py", text)
    assert scripts
    assert [s for s in scripts if not (ROOT / "template" / s).is_file()] == []


def test_settings_template_is_valid_json() -> None:
    json.loads((ROOT / "template" / ".claude" / "settings.json.tmpl").read_text(encoding="utf-8"))


def test_every_cli_of_the_template_is_in_its_registry() -> None:
    template = ROOT / "template"
    registry = (template / "SCRIPTS.md").read_text(encoding="utf-8")
    clis = [
        p.relative_to(template).as_posix()
        for p in (template / "scripts").rglob("*.py")
        if p.name != "__init__.py" and 'if __name__ == "__main__"' in p.read_text(encoding="utf-8")
    ]
    assert [c for c in clis if f"`{c}`" not in registry] == []


def test_every_hook_and_script_is_named_in_the_index() -> None:
    index = (ROOT / "INDEX.md").read_text(encoding="utf-8")
    template = ROOT / "template"
    shipped = [
        p
        for folder in ("scripts", ".github/hooks", ".claude/skills", ".github/skills", "src/lib/logging")
        for p in (template / folder).rglob("*")
        if p.is_file() and (p.suffix in {".py", ".json"}) and p.name != "__init__.py" and "__pycache__" not in p.parts
    ]
    missing = [p.relative_to(template).as_posix() for p in shipped if p.relative_to(template).as_posix() not in index]
    skill_dirs_missing = [d.name for d in (template / ".github/skills").iterdir() if f"`{d.name}`" not in index]
    assert missing == []
    assert skill_dirs_missing == []
