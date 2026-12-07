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


def project(package: str) -> dict[str, Any]:
    with (PACKAGES / package / "pyproject.toml").open("rb") as handle:
        table: dict[str, Any] = tomllib.load(handle)["project"]
    return table


def requirement_names(package: str) -> set[str]:
    names = set()
    for requirement in project(package).get("dependencies", []):
        name = re.split(r"[\s\[<>=!~;]", requirement, maxsplit=1)[0]
        names.add(name.lower().replace("_", "-"))
    return names


def uses_zoneinfo(package: str) -> bool:
    return any(
        "ZoneInfo(" in source.read_text(encoding="utf-8")
        for source in (PACKAGES / package / "src").rglob("*.py")
    )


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


if __name__ == "__main__":
    unittest.main()
