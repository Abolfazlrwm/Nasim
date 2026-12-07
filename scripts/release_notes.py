"""Print a tag's CHANGELOG section, or fail before a release can be created.

    python scripts/release_notes.py v1.11.0 > notes.md

The tag must match the root ``pyproject.toml`` version, and CHANGELOG.md
must contain a non-empty ``## [X.Y.Z]`` section for it.
"""

from __future__ import annotations

import io
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def section(tag: str, changelog: str, project_version: str) -> str:
    match = re.fullmatch(r"v(\d+\.\d+\.\d+)", tag)
    if not match:
        raise ValueError(f"Release tags look like v1.2.3, not {tag!r}")
    version = match.group(1)
    if version != project_version:
        raise ValueError(f"Tag {tag} does not match pyproject version {project_version}")
    heading = re.compile(rf"^## \[{re.escape(version)}\][^\n]*\n", re.M)
    found = heading.search(changelog)
    if not found:
        raise ValueError(f"CHANGELOG.md has no section for {version}")
    following = re.compile(r"^## ", re.M).search(changelog, found.end())
    body = changelog[found.end() : following.start() if following else None].strip()
    if not body:
        raise ValueError(f"CHANGELOG.md section for {version} is empty")
    return body + "\n"


def _utf8_stdio() -> None:
    """Write Persian output as UTF-8 whatever the console code page is.

    On Windows, a redirected or piped stdout defaults to the ANSI code
    page (cp1252 on most CI runners), which cannot encode Persian and
    crashes ``print`` with ``UnicodeEncodeError``.
    """
    for stream in (sys.stdout, sys.stderr):
        if (
            isinstance(stream, io.TextIOWrapper)
            and stream.encoding.replace("-", "").lower() != "utf8"
        ):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str]) -> int:
    _utf8_stdio()
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    try:
        notes = section(
            argv[1],
            (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
            project["project"]["version"],
        )
    except ValueError as error:
        print(f"release notes: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(notes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
