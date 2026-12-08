"""Refuse to release a changed package under a version PyPI already has.

    python scripts/check_published.py dist              # release gate
    python scripts/check_published.py --warn-only dist  # CI heads-up

Files on PyPI are immutable, and the release workflow skips files PyPI
already has so that unchanged packages can keep their version across
releases. That is only safe when the skipped file is identical to the one
being released: otherwise the GitHub release and PyPI carry different bytes
under the same file name, and checksums or provenance from one do not match
the other.

The builds are reproducible (hatchling writes fixed timestamps and sorted
entries), so an unchanged package rebuilds to the same SHA-256. A wheel
built on another operating system differs only in the zip "made by" field;
such a wheel is compared entry by entry instead. Any other difference means
the package changed and its version must be bumped before the release.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

PYPI = "https://pypi.org"
TIMEOUT_SECONDS = 30

SDIST = re.compile(r"^(?P<name>[A-Za-z0-9_.]+)-(?P<version>[^-]+)\.tar\.gz$")
WHEEL = re.compile(r"^(?P<name>[A-Za-z0-9_.]+)-(?P<version>[^-]+)-[^-]+-[^-]+-[^-]+\.whl$")

FetchJson = Callable[[str], "dict[str, object] | None"]
FetchBytes = Callable[[str], bytes]


@dataclass(frozen=True)
class Finding:
    filename: str
    status: str  # "new", "published" or "conflict"
    detail: str


def parse_filename(filename: str) -> tuple[str, str] | None:
    """Return (project, version) for an sdist or wheel file name."""
    match = SDIST.match(filename) or WHEEL.match(filename)
    if not match:
        return None
    project = re.sub(r"[-_.]+", "-", match.group("name")).lower()
    return project, match.group("version")


def fetch_json(url: str) -> dict[str, object] | None:
    """GET a PyPI JSON document; ``None`` when the release does not exist."""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            document: dict[str, object] = json.load(response)
            return document
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def fetch_bytes(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        data: bytes = response.read()
        return data


def wheel_entries(data: bytes) -> list[tuple[str, int, int, tuple[int, ...]]]:
    """Everything that matters in a wheel except the zip "made by" system."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return [
            (info.filename, info.CRC, info.external_attr >> 16, info.date_time)
            for info in archive.infolist()
        ]


def check_file(
    path: Path,
    fetch: FetchJson = fetch_json,
    download: FetchBytes = fetch_bytes,
) -> Finding | None:
    parsed = parse_filename(path.name)
    if parsed is None:
        return None
    project, version = parsed
    release = fetch(f"{PYPI}/pypi/{project}/{version}/json")
    if release is None:
        return Finding(path.name, "new", f"{project} {version} is not on PyPI yet")
    files = release.get("urls")
    published = {
        str(item["filename"]): item
        for item in (files if isinstance(files, list) else [])
        if isinstance(item, dict) and "filename" in item
    }
    remote = published.get(path.name)
    if remote is None:
        return Finding(path.name, "new", f"{project} {version} exists, this file does not")
    local = path.read_bytes()
    digests = remote.get("digests")
    remote_sha = digests.get("sha256") if isinstance(digests, dict) else None
    if hashlib.sha256(local).hexdigest() == remote_sha:
        return Finding(path.name, "published", "identical to the file on PyPI")
    if path.suffix == ".whl":
        remote_bytes = download(str(remote["url"]))
        if wheel_entries(local) == wheel_entries(remote_bytes):
            return Finding(
                path.name,
                "published",
                "same contents as PyPI (built on another operating system)",
            )
    return Finding(
        path.name,
        "conflict",
        f"PyPI already has {path.name} with different contents; "
        f"bump the {project} version (currently {version}) before releasing",
    )


def check(
    files: Iterable[Path],
    fetch: FetchJson = fetch_json,
    download: FetchBytes = fetch_bytes,
) -> list[Finding]:
    findings = []
    for path in sorted(files):
        finding = check_file(path, fetch, download)
        if finding is not None:
            findings.append(finding)
    return findings


def _annotate(level: str, message: str) -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return f"::{level}::{message}"
    return f"{level}: {message}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dist", type=Path, help="directory with the built sdists and wheels")
    parser.add_argument(
        "--warn-only",
        action="store_true",
        help="report conflicts as warnings and exit 0 (for pull requests)",
    )
    args = parser.parse_args(argv)
    level = "warning" if args.warn_only else "error"
    files = [path for path in args.dist.iterdir() if path.is_file()]
    try:
        findings = check(files)
    except (OSError, ValueError) as error:  # network failure or malformed reply
        print(_annotate(level, f"PyPI check failed: {error}"))
        return 0 if args.warn_only else 1
    if not findings:
        print(_annotate(level, f"no sdists or wheels in {args.dist}"))
        return 0 if args.warn_only else 1
    conflicts = [finding for finding in findings if finding.status == "conflict"]
    for finding in findings:
        if finding.status == "conflict":
            print(_annotate(level, finding.detail))
        else:
            print(f"{finding.status:>9}  {finding.filename}: {finding.detail}")
    if conflicts and not args.warn_only:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
