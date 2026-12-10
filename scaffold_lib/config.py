"""Read and check the installer configuration file (INI format, standard library ``configparser``)."""

from __future__ import annotations

import configparser
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from scaffold_lib.paths import ConfigError, default_claude_dir, default_copilot_dir, expand_path

SCOPES = ("user", "machine", "none")
SECTION = "install"
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


@dataclass(frozen=True)
class InstallConfig:
    """The checked values of the ``[install]`` section."""

    target_repo: Path
    project_name: str
    python: str
    claude_dir: Path
    user_level_scope: str
    machine_dir: Path | None
    create_venv: bool
    git_init: bool
    copilot_dir: Path | None = None


def _read_bool(value: str, key: str) -> bool:
    lowered = value.strip().lower()
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    raise ConfigError(f"{key} must be true or false, not {value!r}")


def parse_config(text: str, env: Mapping[str, str], home: Path) -> InstallConfig:
    """Return the checked configuration from the INI ``text``. Raises ``ConfigError`` on any problem."""
    parser = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=(";",))
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise ConfigError(f"the configuration file is not valid INI: {exc}") from exc
    if not parser.has_section(SECTION):
        raise ConfigError(f"the configuration file has no [{SECTION}] section")
    section = parser[SECTION]
    unknown = set(section) - {
        "target_repo", "project_name", "python", "claude_dir", "user_level_scope", "machine_dir", "create_venv", "git_init", "copilot_dir",
    }
    if unknown:
        raise ConfigError(f"unknown keys in [{SECTION}]: {', '.join(sorted(unknown))}")
    if not section.get("target_repo", "").strip():
        raise ConfigError("target_repo is required")
    scope = section.get("user_level_scope", "user").strip().lower()
    if scope not in SCOPES:
        raise ConfigError(f"user_level_scope must be one of {', '.join(SCOPES)}, not {scope!r}")
    machine_raw = section.get("machine_dir", "").strip()
    if scope == "machine" and not machine_raw:
        raise ConfigError("machine_dir is required when user_level_scope is machine")
    claude_raw = section.get("claude_dir", "").strip()
    copilot_raw = section.get("copilot_dir", "").strip()
    return InstallConfig(
        target_repo=expand_path(section["target_repo"], env, home),
        project_name=section.get("project_name", "").strip() or "my-project",
        python=section.get("python", "").strip() or "python",
        claude_dir=expand_path(claude_raw, env, home) if claude_raw else default_claude_dir(env, home),
        user_level_scope=scope,
        machine_dir=expand_path(machine_raw, env, home) if machine_raw else None,
        create_venv=_read_bool(section.get("create_venv", "true"), "create_venv"),
        git_init=_read_bool(section.get("git_init", "true"), "git_init"),
        copilot_dir=expand_path(copilot_raw, env, home) if copilot_raw else default_copilot_dir(env, home),
    )


def load_config(path: Path, env: Mapping[str, str], home: Path) -> InstallConfig:
    """Read the file at ``path`` and return the checked configuration. Raises ``ConfigError`` when the file is missing."""
    if not path.is_file():
        raise ConfigError(f"the configuration file {path} does not exist. Copy scaffold.example.ini to scaffold.ini and edit it.")
    return parse_config(path.read_text(encoding="utf-8"), env, home)
