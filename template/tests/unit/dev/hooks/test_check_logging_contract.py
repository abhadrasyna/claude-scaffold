"""Tests for scripts/dev/hooks/check_logging_contract.py (pure functions only; no git, no network)."""

from __future__ import annotations

import pytest

from scripts.dev.hooks import staged_git
from scripts.dev.hooks.check_logging_contract import check_files, check_source, main

GOOD = """
from src.lib.logging.setup import setup_logging


def main() -> int:
    setup_logging()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""

INIT = GOOD.replace("src.lib.logging.setup import setup_logging", "src.lib.logging.bootstrap import init_logging").replace(
    "setup_logging()", 'init_logging("x")'
)

NO_SETUP = """
def main() -> int:
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""


def test_main_script_calling_setup_logging_passes() -> None:
    assert check_source("scripts/x.py", GOOD) == []


def test_main_script_calling_init_logging_passes() -> None:
    assert check_source("scripts/x.py", INIT) == []


def test_main_script_without_setup_logging_is_flagged() -> None:
    violations = check_source("scripts/x.py", NO_SETUP)
    assert len(violations) == 1
    assert "setup_logging()" in violations[0]


def test_basicconfig_in_scripts_is_flagged() -> None:
    src = "import logging\n\nlogging.basicConfig(level='INFO')\n"
    violations = check_source("scripts/x.py", src)
    assert len(violations) == 1
    assert "basicConfig" in violations[0]


def test_bare_getlogger_dunder_name_in_scripts_is_flagged() -> None:
    src = "import logging\n\nlog = logging.getLogger(__name__)\n"
    violations = check_source("scripts/x.py", src)
    assert len(violations) == 1
    assert "getLogger(__name__)" in violations[0]


def test_out_of_scope_paths_are_ignored() -> None:
    assert check_source("src/app/x.py", NO_SETUP) == []
    assert check_source("scripts/dev/hooks/x.py", NO_SETUP) == []  # scripts/dev/ is exempt from the setup_logging rule
    assert check_source("scripts/dev/reflow_md.py", NO_SETUP) == []


def test_basicconfig_under_scripts_dev_is_still_flagged() -> None:
    src = "import logging\n\nlogging.basicConfig(level='INFO')\n"
    violations = check_source("scripts/dev/reflow_md.py", src)
    assert len(violations) == 1
    assert "basicConfig" in violations[0]


def test_bare_getlogger_under_scripts_dev_is_still_flagged() -> None:
    src = "import logging\n\nlog = logging.getLogger(__name__)\n"
    assert len(check_source("scripts/dev/hooks/x.py", src)) == 1


def test_async_main_without_setup_logging_is_flagged() -> None:
    src = 'async def main() -> int:\n    return 0\n\n\nif __name__ == "__main__":\n    pass\n'
    violations = check_source("scripts/x.py", src)
    assert len(violations) == 1
    assert "setup_logging()" in violations[0]


def test_getlogger_keyword_name_dunder_is_flagged() -> None:
    src = "import logging\n\nlog = logging.getLogger(name=__name__)\n"
    assert len(check_source("scripts/x.py", src)) == 1


def test_getlogger_fixed_name_passes() -> None:
    src = 'import logging\n\nlog = logging.getLogger("scripts.x")\n'
    assert check_source("scripts/x.py", src) == []


def test_from_logging_import_bare_names_are_flagged() -> None:
    src = "from logging import basicConfig, getLogger\n\nbasicConfig()\nlog = getLogger(__name__)\n"
    violations = check_source("scripts/x.py", src)
    assert len(violations) == 2


def test_from_logging_import_with_alias_is_flagged() -> None:
    src = "from logging import basicConfig as bc, getLogger as gl\n\nbc()\nlog = gl(__name__)\n"
    assert len(check_source("scripts/x.py", src)) == 2


def test_import_logging_as_alias_is_flagged() -> None:
    src = "import logging as lg\n\nlg.basicConfig()\nlog = lg.getLogger(__name__)\n"
    assert len(check_source("scripts/x.py", src)) == 2


def test_unrelated_getlogger_is_not_flagged() -> None:
    src = "from other import getLogger\n\nlog = getLogger(__name__)\n"
    assert check_source("scripts/x.py", src) == []


def _patch_read(monkeypatch: pytest.MonkeyPatch, contents: dict[str, str], seen: list[str] | None = None) -> None:
    def fake_read(path: str, rev: str = "") -> str:
        if seen is not None:
            seen.append(rev)
        return contents[path]

    monkeypatch.setattr(staged_git, "read_content", fake_read)


def test_main_returns_1_on_violation(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    _patch_read(monkeypatch, {"scripts/x.py": NO_SETUP})
    assert main(["scripts/x.py"]) == 1
    assert "setup_logging()" in capsys.readouterr().out


def test_main_returns_0_when_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_read(monkeypatch, {"scripts/x.py": GOOD})
    assert main(["scripts/x.py"]) == 0


def test_main_propagates_git_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(path: str, rev: str = "") -> str:
        raise RuntimeError("git show failed")

    monkeypatch.setattr(staged_git, "read_content", boom)
    with pytest.raises(RuntimeError, match="git show failed"):
        main(["scripts/x.py"])


def test_main_passes_rev_to_staged_git(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    _patch_read(monkeypatch, {"scripts/x.py": GOOD}, seen)
    assert main(["scripts/x.py", "--rev", "HEAD"]) == 0
    assert seen == ["HEAD"]


def test_syntax_error_is_a_violation_not_a_pass() -> None:
    assert len(check_source("scripts/x.py", "def (:\n")) == 1


def test_check_files_aggregates_in_path_order() -> None:
    result = check_files({"scripts/b.py": NO_SETUP, "scripts/a.py": NO_SETUP})
    assert [v.split(":")[0] for v in result] == ["scripts/a.py", "scripts/b.py"]
