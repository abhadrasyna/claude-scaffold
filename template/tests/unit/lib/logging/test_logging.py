"""Tests for src/lib/logging."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pytest

from src.lib.logging.bootstrap import init_logging
from src.lib.logging.context import current_fcid
from src.lib.logging.dated_logs import dated_log_path, prune_dated_logs
from src.lib.logging.redact import redact_params
from src.lib.logging.setup import setup_logging


@pytest.fixture(autouse=True)
def _restore_root_logger():
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    for handler in list(root.handlers):
        handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)


def test_setup_logging_rejects_an_unknown_level() -> None:
    with pytest.raises(ValueError, match="unrecognized logging level"):
        setup_logging(level="LOUD", to_file=False)


def test_init_logging_binds_an_fcid_with_the_slug(tmp_path: Path) -> None:
    fcid = init_logging("my-script", log_dir=tmp_path, file_prefix="run", date=date(2026, 1, 2))
    assert fcid.startswith("my-script-")
    assert current_fcid() == fcid
    logging.getLogger("x").warning("hello")
    assert fcid in (tmp_path / "run_2026-01-02.log").read_text(encoding="utf-8")


def test_init_logging_needs_all_three_dated_arguments(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="given together"):
        init_logging("s", log_dir=tmp_path)


def test_prune_dated_logs_keeps_current_and_foreign_files(tmp_path: Path) -> None:
    old, current = tmp_path / "run_2026-01-01.log", tmp_path / "run_2026-03-01.log"
    other = tmp_path / "other_2026-01-01.log"
    for path in (old, current, other):
        path.write_text("x", encoding="utf-8")
    removed = prune_dated_logs(tmp_path, "run", keep_days=7, today=date(2026, 3, 1), current=current)
    assert removed == [old]
    assert current.exists() and other.exists()
    assert dated_log_path(tmp_path, "run", date(2026, 3, 1)) == current


def test_redact_params_masks_values_outside_the_allow_list() -> None:
    assert redact_params({"a": 1, "token": "s"}, {"a"}) == {"a": 1, "token": "***"}


def test_redact_params_rejects_an_empty_allow_list() -> None:
    with pytest.raises(ValueError, match="allow_keys"):
        redact_params({"a": 1}, set())
