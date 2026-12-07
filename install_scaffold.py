#!/usr/bin/env python3
"""Install the project scaffold on Linux, macOS or Windows.

Usage: python install_scaffold.py --config scaffold.ini [--dry-run] [--scope user|machine|none]

The script reads the folders from the configuration file (see scaffold.example.ini). It never overwrites an existing file in the project.
It uses only the Python standard library, so it runs before any virtual environment exists.
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import sys
from collections.abc import Sequence
from pathlib import Path

SCAFFOLD_ROOT = Path(__file__).resolve().parent
if str(SCAFFOLD_ROOT) not in sys.path:
    sys.path.insert(0, str(SCAFFOLD_ROOT))

from scaffold_lib.config import SCOPES, load_config  # noqa: E402 - needs the sys.path insert above
from scaffold_lib.install import InstallError, install  # noqa: E402
from scaffold_lib.paths import ConfigError  # noqa: E402


def main(argv: Sequence[str] | None = None) -> int:
    """Parse the arguments, run the installation and print the report. Return 0 on success and 1 on an error."""
    parser = argparse.ArgumentParser(description="Install the project scaffold.")
    parser.add_argument("--config", type=Path, default=SCAFFOLD_ROOT / "scaffold.ini", help="configuration file (default: scaffold.ini next to this script)")
    parser.add_argument("--dry-run", action="store_true", help="print what would happen and change nothing")
    parser.add_argument("--scope", choices=SCOPES, help="override user_level_scope of the configuration file")
    args = parser.parse_args(argv)
    try:
        cfg = load_config(args.config, os.environ, Path.home())
        if args.scope:
            cfg = dataclasses.replace(cfg, user_level_scope=args.scope)
        report = install(cfg, SCAFFOLD_ROOT, sys.platform == "win32", args.dry_run, os.environ)
    except (ConfigError, InstallError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("\n".join(report))
    print("\nDry run: nothing was changed." if args.dry_run else "\nDone. Next steps are in README.md, section 'After the install'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
