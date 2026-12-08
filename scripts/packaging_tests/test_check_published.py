"""The release gate refuses to re-release changed files under a published version."""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from scripts.check_published import (
    FetchJson,
    _annotate,
    check,
    main,
    parse_filename,
    wheel_entries,
)


def make_wheel(contents: bytes, create_system: int = 3) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo("pkg/__init__.py", date_time=(2020, 2, 2, 0, 0, 0))
        info.external_attr = 0o644 << 16
        info.create_system = create_system
        archive.writestr(info, contents)
    return buffer.getvalue()


def pypi_release(filename: str, data: bytes) -> dict[str, object]:
    return {
        "urls": [
            {
                "filename": filename,
                "url": f"https://files.example/{filename}",
                "digests": {"sha256": hashlib.sha256(data).hexdigest()},
            }
        ]
    }


class ParseFilenameTest(unittest.TestCase):
    def test_sdist_and_wheel_names_normalise_the_project(self) -> None:
        self.assertEqual(parse_filename("nasim_core-0.10.1.tar.gz"), ("nasim-core", "0.10.1"))
        self.assertEqual(
            parse_filename("nasim_api-0.18.1-py3-none-any.whl"), ("nasim-api", "0.18.1")
        )

    def test_other_files_are_ignored(self) -> None:
        self.assertIsNone(parse_filename(".gitignore"))
        self.assertIsNone(parse_filename("nasim-v1.12.1.cdx.json"))


class CheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dist = Path(self.tmp.name)
        self.requested: list[str] = []

    def write(self, name: str, data: bytes) -> Path:
        path = self.dist / name
        path.write_bytes(data)
        return path

    def fetch_from(self, releases: dict[str, dict[str, object]]) -> FetchJson:
        def fetch(url: str) -> dict[str, object] | None:
            self.requested.append(url)
            return releases.get(url)

        return fetch

    def test_unpublished_version_is_new(self) -> None:
        path = self.write("nasim_core-9.9.9.tar.gz", b"sdist")
        [finding] = check([path], self.fetch_from({}))
        self.assertEqual(finding.status, "new")
        self.assertEqual(self.requested, ["https://pypi.org/pypi/nasim-core/9.9.9/json"])

    def test_identical_file_is_already_published(self) -> None:
        path = self.write("nasim_core-1.0.0.tar.gz", b"same bytes")
        url = "https://pypi.org/pypi/nasim-core/1.0.0/json"
        releases = {url: pypi_release(path.name, b"same bytes")}
        [finding] = check([path], self.fetch_from(releases))
        self.assertEqual(finding.status, "published")

    def test_changed_sdist_under_a_published_version_is_a_conflict(self) -> None:
        path = self.write("nasim_core-1.0.0.tar.gz", b"new readme")
        url = "https://pypi.org/pypi/nasim-core/1.0.0/json"
        releases = {url: pypi_release(path.name, b"old readme")}
        [finding] = check([path], self.fetch_from(releases))
        self.assertEqual(finding.status, "conflict")
        self.assertIn("bump the nasim-core version", finding.detail)

    def test_wheel_from_another_os_with_same_entries_is_published(self) -> None:
        local = make_wheel(b"code", create_system=0)  # built on Windows
        remote = make_wheel(b"code", create_system=3)  # built on Linux
        self.assertNotEqual(local, remote)
        self.assertEqual(wheel_entries(local), wheel_entries(remote))
        path = self.write("nasim_core-1.0.0-py3-none-any.whl", local)
        url = "https://pypi.org/pypi/nasim-core/1.0.0/json"
        releases = {url: pypi_release(path.name, remote)}
        [finding] = check([path], self.fetch_from(releases), lambda _url: remote)
        self.assertEqual(finding.status, "published")

    def test_wheel_with_changed_contents_is_a_conflict(self) -> None:
        remote = make_wheel(b"old code")
        path = self.write("nasim_core-1.0.0-py3-none-any.whl", make_wheel(b"new code"))
        url = "https://pypi.org/pypi/nasim-core/1.0.0/json"
        releases = {url: pypi_release(path.name, remote)}
        [finding] = check([path], self.fetch_from(releases), lambda _url: remote)
        self.assertEqual(finding.status, "conflict")

    def test_new_file_for_an_existing_version_is_new(self) -> None:
        path = self.write("nasim_core-1.0.0-py3-none-any.whl", make_wheel(b"code"))
        url = "https://pypi.org/pypi/nasim-core/1.0.0/json"
        releases = {url: pypi_release("nasim_core-1.0.0.tar.gz", b"sdist")}
        [finding] = check([path], self.fetch_from(releases))
        self.assertEqual(finding.status, "new")


class MainTest(unittest.TestCase):
    def test_an_empty_directory_fails_the_gate(self) -> None:
        with tempfile.TemporaryDirectory() as empty, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([empty]), 1)
            self.assertEqual(main(["--warn-only", empty]), 0)
        self.assertIn("no sdists or wheels", out.getvalue())

    def test_conflicts_become_github_annotations_on_actions(self) -> None:
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            self.assertEqual(_annotate("error", "bump it"), "::error::bump it")
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": ""}):
            self.assertEqual(_annotate("warning", "bump it"), "warning: bump it")


if __name__ == "__main__":
    unittest.main()
