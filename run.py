"""Convenience launcher for VS Code 'Run Python File' and direct CLI execution."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path


def _bootstrap_and_run() -> int:
    src_dir = str(Path(__file__).resolve().parent / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    cli_module = importlib.import_module("urban_ai_assistant.__main__")
    return int(cli_module.main())


if __name__ == "__main__":
    raise SystemExit(_bootstrap_and_run())
