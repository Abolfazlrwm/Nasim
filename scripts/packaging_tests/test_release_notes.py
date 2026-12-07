"""The release job refuses tags without matching versions and notes."""

from __future__ import annotations

import unittest

from scripts.release_notes import section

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
