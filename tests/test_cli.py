"""Tests for CLI entry point commands and validation."""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urban_ai_assistant.__main__ import main


class TestCLI(unittest.TestCase):
    def test_cli_ask_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--station", "riverside-park", "--ask", "Safe to run?", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["station_id"], "riverside-park")

    def test_cli_compare_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--compare", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["stations"]), 4)

    def test_cli_invalid_port_returns_error_code(self) -> None:
        code = main(["--port", "70000"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
