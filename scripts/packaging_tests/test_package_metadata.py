"""Distribution metadata contracts for the publishable workspace packages."""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ROOT / "packages"
PUBLISHED = ("core", "api", "mcp", "client", "tgbot")
REQUIRED_URLS = {"Homepage", "Documentation", "Repository", "Issues", "Changelog"}


def pyproject(package: str) -> dict[str, Any]:
    with (PACKAGES / package / "pyproject.toml").open("rb") as handle:
        data: dict[str, Any] = tomllib.load(handle)
    return data


def project(package: str) -> dict[str, Any]:
    table: dict[str, Any] = pyproject(package)["project"]
    return table


def requirement(package: str, name: str) -> str | None:
    for spec in project(package).get("dependencies", []):
        found = re.split(r"[\s\[<>=!~;]", spec, maxsplit=1)[0]
        if found.lower().replace("_", "-") == name:
            return str(spec)
    return None


def requirement_names(package: str) -> set[str]:
    names = set()
    for spec in project(package).get("dependencies", []):
        name = re.split(r"[\s\[<>=!~;]", spec, maxsplit=1)[0]
        names.add(name.lower().replace("_", "-"))
    return names


def uses_zoneinfo(package: str) -> bool:
    return any(
        "ZoneInfo(" in source.read_text(encoding="utf-8")
        for source in (PACKAGES / package / "src").rglob("*.py")
    )


def minor(version: str) -> tuple[int, int]:
    major, minor_part = version.split(".")[:2]
    return int(major), int(minor_part)


class TimezoneDatabaseTest(unittest.TestCase):
    """zoneinfo has no IANA data of its own on Windows or slim images.

    A clean ``pip install nasim-core`` on Windows used to fail at import
    time with ``ZoneInfoNotFoundError: Asia/Tehran`` because ``tzdata``
    only arrived through a development dependency.
    """

    def test_core_declares_tzdata(self) -> None:
        self.assertIn("tzdata", requirement_names("core"))

    def test_every_zoneinfo_user_gets_tzdata(self) -> None:
        for package in PUBLISHED:
            if not uses_zoneinfo(package):
                continue
            with self.subTest(package=package):
                names = requirement_names(package)
                self.assertTrue(
                    {"tzdata", "nasim-core"} & names,
                    f"{package} uses ZoneInfo without tzdata (directly or via nasim-core)",
                )


class LicenseTest(unittest.TestCase):
    def test_root_license_is_the_plain_mit_text(self) -> None:
        # Extra prose after the MIT text made GitHub report "Other".
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("MIT License\n"))
        self.assertTrue(text.endswith("SOFTWARE.\n"))
        self.assertNotIn("---", text)

    def test_every_distribution_ships_the_project_license(self) -> None:
        root = (ROOT / "LICENSE").read_bytes()
        for package in PUBLISHED:
            with self.subTest(package=package):
                self.assertEqual((PACKAGES / package / "LICENSE").read_bytes(), root)

    def test_license_metadata_is_an_spdx_expression_with_existing_files(self) -> None:
        for package in PUBLISHED:
            with self.subTest(package=package):
                metadata = project(package)
                self.assertIsInstance(metadata["license"], str)
                self.assertTrue(metadata["license"].startswith("MIT"))
                self.assertFalse(
                    [value for value in metadata["classifiers"] if value.startswith("License ::")],
                    "PEP 639 forbids License classifiers next to an SPDX expression",
                )
                files = metadata["license-files"]
                self.assertIn("LICENSE", files)
                for name in files:
                    self.assertTrue((PACKAGES / package / name).is_file(), name)

    def test_bundled_third_party_data_is_declared(self) -> None:
        expectations = {
            "core": ("CC-BY-4.0", "GPL-3.0-only"),
            "api": ("OFL-1.1", "CC-BY-4.0", "GPL-3.0-only"),
        }
        for package, identifiers in expectations.items():
            for identifier in identifiers:
                with self.subTest(package=package, identifier=identifier):
                    self.assertIn(identifier, project(package)["license"])


class ProjectMetadataTest(unittest.TestCase):
    def test_urls_are_complete_and_absolute(self) -> None:
        for package in PUBLISHED:
            with self.subTest(package=package):
                urls = project(package)["urls"]
                self.assertLessEqual(REQUIRED_URLS, set(urls))
                for url in urls.values():
                    self.assertTrue(url.startswith("https://"), url)

    def test_readme_links_survive_outside_the_repository(self) -> None:
        # PyPI renders the README without the repository around it.
        relative_link = re.compile(r"\]\((?!https?://|#|mailto:)[^)]+\)")
        for package in PUBLISHED:
            with self.subTest(package=package):
                readme = (PACKAGES / package / "README.md").read_text(encoding="utf-8")
                self.assertEqual(relative_link.findall(readme), [])

    def test_python_support_matches_the_classifiers(self) -> None:
        for package in PUBLISHED:
            with self.subTest(package=package):
                metadata = project(package)
                self.assertEqual(metadata["requires-python"], ">=3.11")
                versions = sorted(
                    minor(value.rsplit(" :: ", 1)[1])
                    for value in metadata["classifiers"]
                    if re.fullmatch(r"Programming Language :: Python :: 3\.\d+", value)
                )
                self.assertEqual(versions[0], (3, 11))
                self.assertEqual(versions, [(3, n) for n in range(11, versions[-1][1] + 1)])

    def test_every_package_builds_with_hatchling(self) -> None:
        for package in PUBLISHED:
            with self.subTest(package=package):
                build = pyproject(package)["build-system"]
                self.assertEqual(build["build-backend"], "hatchling.build")

    def test_internal_dependencies_require_the_current_core_series(self) -> None:
        core = minor(project("core")["version"])
        for package in ("api", "mcp", "tgbot"):
            with self.subTest(package=package):
                spec = requirement(package, "nasim-core")
                self.assertIsNotNone(spec, f"{package} must depend on nasim-core")
                assert spec is not None
                floor = re.search(r">=\s*([0-9.]+)", spec)
                self.assertIsNotNone(floor, f"{package}: nasim-core needs a lower bound")
                assert floor is not None
                self.assertEqual(minor(floor.group(1)), core)


class TestLayoutTest(unittest.TestCase):
    def test_test_modules_have_unique_basenames(self) -> None:
        # The test directories are not packages, so pytest imports each
        # module by its basename; a duplicate aborts collection of the
        # whole suite ("import file mismatch").
        seen: dict[str, Path] = {}
        for module in sorted(PACKAGES.glob("*/tests/test_*.py")):
            with self.subTest(module=module.name):
                self.assertNotIn(module.name, seen, f"also {seen.get(module.name)}")
                seen[module.name] = module


if __name__ == "__main__":
    unittest.main()
