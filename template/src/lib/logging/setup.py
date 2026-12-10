"""Canonical logging entrypoint — call once, at process start, before any other logging call.

Every entrypoint script and every ``src/`` module gets its logger via ``logging.getLogger(name)``
after this has run once; never call ``logging.basicConfig`` again elsewhere. Log lines go to stderr,
so stdout stays free for the real output of a script. With ``to_file`` they also go to ``logs/app.log``
(appended across runs), or to the ``log_file`` that the caller passes.

Lives under ``src/lib/logging/`` (not ``logs/``) so code and its own generated runtime artifact
(``logs/app.log``) are not in the same folder.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from src.lib.logging.context import FcidLogFilter

_REPO_ROOT = Path(__file__).resolve().parents[3]
_LOGS_DIR = _REPO_ROOT / "logs"
_FCID_LOG_FILTER = FcidLogFilter()

_LEVEL_NAMES = {
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
    "NOTSET": logging.NOTSET,
}


def setup_logging(*, level: str = "INFO", to_file: bool = True, log_file: Path | None = None) -> None:
    """Configure the root logger with a consistent line format.

    Args:
        level: Standard library level name (``DEBUG``, ``INFO``, ``WARNING``, ...). Raises
            ``ValueError`` on an unrecognized name rather than silently falling back to ``INFO``.
        to_file: When ``True``, also write to ``logs/app.log`` alongside stderr.
        log_file: Opt-in file to append to instead of ``logs/app.log`` (its folder is created).
    """
    try:
        level_value = _LEVEL_NAMES[level.upper()]
    except KeyError:
        raise ValueError(f"unrecognized logging level {level!r}; expected one of {sorted(_LEVEL_NAMES)}") from None

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if to_file or log_file is not None:
        target = log_file or _LOGS_DIR / "app.log"
        target.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(target))
    for handler in handlers:
        handler.addFilter(_FCID_LOG_FILTER)

    logging.basicConfig(
        level=level_value,
        format="%(asctime)s [%(levelname)s] [%(name)s] [fcid=%(fcid)s] %(message)s",
        handlers=handlers,
        force=True,
    )
