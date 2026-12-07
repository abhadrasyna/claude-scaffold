"""Run ste-lint with `python -m ste_lint`."""

from __future__ import annotations

import sys

from ste_lint.cli import main

if __name__ == "__main__":
    sys.exit(main())
