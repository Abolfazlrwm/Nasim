"""Integrity and non-overwrite contracts for the presentation kit."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import build_showcase as kit


class ShowcaseTest(unittest.TestCase):
    def test_pinned_artifact_rejects_changed_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            asset = folder / "preview.zip"
            asset.write_bytes(b"fixture")
            record = {"file": asset.name, "sha256": kit.digest(asset)}
            self.assertEqual(kit.verified(folder, record), asset)
            asset.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "unverified"):
                kit.verified(folder, record)

    def test_existing_output_is_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            sentinel = folder / "keep.txt"
            sentinel.write_text("prior work", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                kit.stage(folder / "inputs", folder)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "prior work")

    def test_demo_missing_entrypoint_is_not_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "demo.zip"
            with zipfile.ZipFile(source, "x") as archive:
                archive.writestr("readme.txt", "not an application")
            with self.assertRaisesRegex(ValueError, "dashboard"):
                kit.unpack_demo(source, folder / "demo")

    def test_cannot_seal_inside_the_staged_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaisesRegex(ValueError, "outside"):
                kit.seal(folder, folder / "self.zip")
