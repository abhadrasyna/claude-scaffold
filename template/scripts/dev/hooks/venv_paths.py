"""Locate the tools of the project virtual environment on Linux, macOS and Windows.

The folder of the tools is ``.venv/bin`` on Linux and macOS and ``.venv/Scripts`` on Windows. A tool on Windows has the suffix ``.exe``.
The functions take ``windows`` as an argument, so a test can check both systems on one machine.
"""

from __future__ import annotations

import sys
from pathlib import Path


def is_windows() -> bool:
    """Return True when the current system is Windows."""
    return sys.platform == "win32"


def venv_bin(root: Path, name: str, windows: bool | None = None) -> str:
    """Return the path of the tool ``name`` in the ``.venv`` of ``root``, with the ``.exe`` suffix on Windows."""
    on_windows = is_windows() if windows is None else windows
    if on_windows:
        return str(root / ".venv" / "Scripts" / f"{name}.exe")
    return str(root / ".venv" / "bin" / name)
