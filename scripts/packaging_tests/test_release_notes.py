"""The release job refuses tags without matching versions and notes."""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from scripts.release_notes import section

ROOT = Path(__file__).resolve().parents[2]

CHANGELOG = """# Changelog

## Unreleased

## [1.2.0] - 2026-01-02

### Fixed

- Something real.

## [1.1.0] - 2026-01-01

- Older.
"""


class ReleaseNotesTest(unittest.TestCase):
    def test_extracts_only_the_requested_section(self) -> None:
        notes = section("v1.2.0", CHANGELOG, "1.2.0")
        self.assertIn("Something real.", notes)
        self.assertNotIn("Older.", notes)

    def test_rejects_mismatched_missing_empty_or_malformed_tags(self) -> None:
        for tag, version, message in [
            ("v1.2.0", "1.3.0", "does not match"),
            ("v1.3.0", "1.3.0", "no section"),
            ("1.2.0", "1.2.0", "look like"),
        ]:
            with self.assertRaisesRegex(ValueError, message):
                section(tag, CHANGELOG, version)
        empty = CHANGELOG.replace("### Fixed\n\n- Something real.\n", "")
        with self.assertRaisesRegex(ValueError, "empty"):
            section("v1.2.0", empty, "1.2.0")

    def test_persian_notes_print_under_a_windows_code_page(self) -> None:
        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        tag = "v" + version["project"]["version"]
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "release_notes.py"), tag],
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertTrue(result.stdout.decode("utf-8").strip())
