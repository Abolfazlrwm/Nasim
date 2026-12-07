"""Verify built distributions the way a PyPI user will meet them.

Usage::

    uv build --all-packages --out-dir dist
    python scripts/verify_distributions.py dist

Checks, in order:

1. exactly one wheel and one sdist per published package, with the version
   declared in its ``pyproject.toml``;
2. wheel metadata: an SPDX ``License-Expression``, every ``License-File``
   present under ``.dist-info/licenses/``, the ``py.typed`` marker, and no
   stray files (editor backups, bytecode, rewritten project files);
3. sdist contents: metadata, README, LICENSE and sources, nothing stray;
4. trove classifiers against the official list when ``trove-classifiers``
   is importable;
5. a clean virtual environment with nothing but ``pip``: install every
   wheel (plus the API's ``[bot]`` extra), run ``pip check``, then import
   each package, compare runtime versions, exercise offline features and
   the console scripts.

Standard library only, so it runs before anything else is installed. Exit
code 0 means every check passed; failures are listed and exit with 1.
"""

from __future__ import annotations

import argparse
import email.parser
import importlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    "nasim-core": ("core", "nasim"),
    "nasim-api": ("api", "nasim_api"),
    "nasim-mcp": ("mcp", "nasim_mcp"),
    "nasim-client": ("client", "nasim_client"),
    "nasim-tgbot": ("tgbot", "nasim_tgbot"),
}
STRAY = re.compile(r"(\.orig|\.rej|\.pyc|~|\.swp)$|__pycache__/|(^|/)\.DS_Store$")

SMOKE = r"""
import json
import sys
from importlib.metadata import version

expected = json.loads(sys.argv[1])
for distribution, wanted in expected.items():
    found = version(distribution)
    assert found == wanted, f"{distribution}: installed {found}, expected {wanted}"

import nasim
import nasim_api
import nasim_client
import nasim_mcp
import nasim_tgbot

assert nasim.__version__ == expected["nasim-core"]
assert nasim_api.__version__ == expected["nasim-api"]
assert nasim_mcp.__version__ == expected["nasim-mcp"]
assert nasim_client.__version__ == expected["nasim-client"]
assert nasim_tgbot.__version__ == expected["nasim-tgbot"]

# Tehran-local features resolve the IANA database (tzdata on Windows).
from nasim.poetry.daily import poem_of_the_day
from nasim.poetry import PoetryRepository

poems = PoetryRepository.from_package_data()
assert poem_of_the_day(poems).poem.couplets

# Bundled data ships inside the wheel.
from nasim.cities import get_default_repository
from nasim.cities.directory import directory

assert get_default_repository().search("طهران")[0].name_en == "Tehran"
assert len(directory()) == 1481

# The API serves its bundled front end and mounts the optional bot.
from fastapi.testclient import TestClient
from nasim_api.config import Settings
from nasim_api.main import build_app

client = TestClient(build_app(Settings(_env_file=None, tg_bot_token="1:smoke")))
assert client.get("/healthz").json()["status"] == "ok"
assert client.get("/").headers["content-type"].startswith("text/html")
assert client.get("/assets/fonts/OFL.txt").status_code == 200
assert client.get("/bot/miniapp").status_code == 200

# The MCP server registers its tools.
import asyncio
from nasim_mcp.server import build_server

tools = asyncio.run(build_server().list_tools())
assert len(tools) >= 18, len(tools)
print("smoke: ok")
"""


def project_versions() -> dict[str, str]:
    versions = {}
    for distribution, (folder, _module) in PACKAGES.items():
        data = tomllib.loads((ROOT / "packages" / folder / "pyproject.toml").read_text("utf-8"))
        versions[distribution] = data["project"]["version"]
    return versions


def normalized(distribution: str) -> str:
    return distribution.replace("-", "_")


def check_artifacts(dist: Path, versions: dict[str, str]) -> tuple[list[str], list[Path]]:
    problems: list[str] = []
    wheels: list[Path] = []
    for distribution, wanted in versions.items():
        stem = f"{normalized(distribution)}-{wanted}"
        found_wheels = sorted(dist.glob(f"{normalized(distribution)}-*.whl"))
        found_sdists = sorted(dist.glob(f"{normalized(distribution)}-*.tar.gz"))
        expected_wheel = dist / f"{stem}-py3-none-any.whl"
        expected_sdist = dist / f"{stem}.tar.gz"
        if found_wheels != [expected_wheel]:
            problems.append(f"{distribution}: expected {expected_wheel.name}, found {found_wheels}")
        else:
            wheels.append(expected_wheel)
            problems += check_wheel(distribution, expected_wheel)
        if found_sdists != [expected_sdist]:
            problems.append(f"{distribution}: expected {expected_sdist.name}, found {found_sdists}")
        else:
            problems += check_sdist(distribution, expected_sdist)
    return problems, wheels


def check_wheel(distribution: str, wheel: Path) -> list[str]:
    problems = []
    module = PACKAGES[distribution][1]
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        dist_info = next(name.split("/")[0] for name in names if ".dist-info/" in name)
        metadata = email.parser.Parser().parsestr(
            archive.read(f"{dist_info}/METADATA").decode("utf-8")
        )
    if not metadata.get("License-Expression"):
        problems.append(f"{wheel.name}: no License-Expression")
    for license_file in metadata.get_all("License-File") or []:
        if f"{dist_info}/licenses/{license_file}" not in names:
            problems.append(f"{wheel.name}: License-File {license_file} is missing")
    if "LICENSE" not in (metadata.get_all("License-File") or []):
        problems.append(f"{wheel.name}: the project LICENSE is not declared")
    if f"{module}/py.typed" not in names:
        problems.append(f"{wheel.name}: no py.typed marker")
    problems += [f"{wheel.name}: stray file {name}" for name in names if STRAY.search(name)]
    return problems


def check_sdist(distribution: str, sdist: Path) -> list[str]:
    problems = []
    module = PACKAGES[distribution][1]
    with tarfile.open(sdist) as archive:
        names = [
            member.name.split("/", 1)[1] for member in archive.getmembers() if "/" in member.name
        ]
    for required in (
        "PKG-INFO",
        "pyproject.toml",
        "README.md",
        "LICENSE",
        f"src/{module}/__init__.py",
    ):
        if required not in names:
            problems.append(f"{sdist.name}: {required} is missing")
    problems += [f"{sdist.name}: stray file {name}" for name in names if STRAY.search(name)]
    return problems


def check_classifiers(wheels: list[Path]) -> list[str]:
    try:
        trove = importlib.import_module("trove_classifiers")
    except ImportError:
        print("classifiers: skipped (trove-classifiers is not installed)")
        return []
    known: set[str] = set(trove.classifiers)
    deprecated: set[str] = set(trove.deprecated_classifiers)
    problems = []
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as archive:
            name = next(item for item in archive.namelist() if item.endswith(".dist-info/METADATA"))
            metadata = email.parser.Parser().parsestr(archive.read(name).decode("utf-8"))
        for value in metadata.get_all("Classifier") or []:
            if value not in known or value in deprecated:
                problems.append(f"{wheel.name}: invalid classifier {value!r}")
    return problems


def run(command: list[str], *, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    shown = ["<inline script>" if "\n" in part else part for part in command]
    print("$", " ".join(shown))
    return subprocess.run(command, text=True, check=False, cwd=cwd)


def clean_install(wheels: list[Path], versions: dict[str, str]) -> list[str]:
    problems = []
    with tempfile.TemporaryDirectory(prefix="nasim-dist-") as folder:
        environment = Path(folder) / "venv"
        venv.EnvBuilder(with_pip=True, clear=True).create(environment)
        scripts = environment / ("Scripts" if os.name == "nt" else "bin")
        python = str(scripts / ("python.exe" if os.name == "nt" else "python"))
        api_wheel = next(wheel for wheel in wheels if wheel.name.startswith("nasim_api-"))
        requirements = [str(wheel) for wheel in wheels if wheel != api_wheel]
        requirements.append(f"{api_wheel}[bot]")
        install = run(
            [python, "-m", "pip", "install", "--disable-pip-version-check", *requirements]
        )
        if install.returncode != 0:
            return ["pip could not install the wheels into a clean environment"]
        if run([python, "-m", "pip", "check"]).returncode != 0:
            problems.append("pip check reported broken requirements")
        # Run from a neutral directory so nothing resolves from the checkout.
        smoke = run([python, "-c", SMOKE, json.dumps(versions)], cwd=folder)
        if smoke.returncode != 0:
            problems.append("the installed packages failed the smoke test")
        suffix = ".exe" if os.name == "nt" else ""
        for script in ("nasim-api", "nasim-mcp", "nasim-tgbot"):
            if not (scripts / f"{script}{suffix}").exists():
                problems.append(f"console script {script} was not installed")
        if run([str(scripts / f"nasim-tgbot{suffix}"), "--help"], cwd=folder).returncode != 0:
            problems.append("nasim-tgbot --help failed")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dist", type=Path, help="directory with the built sdists and wheels")
    parser.add_argument(
        "--skip-install",
        action="store_true",
        help="only inspect the archives (no virtual environment, no network)",
    )
    arguments = parser.parse_args(argv)

    versions = project_versions()
    problems, wheels = check_artifacts(arguments.dist, versions)
    problems += check_classifiers(wheels)
    if not problems and not arguments.skip_install:
        problems += clean_install(wheels, versions)

    if problems:
        print("\n".join(["distribution checks failed:", *(f"  - {item}" for item in problems)]))
        return 1
    print(f"distribution checks passed for {len(versions)} packages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
