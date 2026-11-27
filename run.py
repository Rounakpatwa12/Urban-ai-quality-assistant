"""Convenience launcher for VS Code 'Run Python File' and direct CLI execution."""

import sys
from pathlib import Path

SRC_DIR = str(Path(__file__).resolve().parent / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from urban_ai_assistant.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
