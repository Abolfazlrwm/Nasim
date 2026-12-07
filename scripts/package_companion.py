"""Generate licensed offline data, or stage one identical UI for the native hosts."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "packages/api/src/nasim_api/frontend"
DATA = ROOT / "packages/core/src/nasim/data"
BUNDLE = FRONT / "companion/catalog.js"


def catalog() -> str:
    cities = json.loads((DATA / "iran_directory.json").read_text(encoding="utf-8"))["cities"]
    poems = json.loads((DATA / "hafez.json").read_text(encoding="utf-8"))["poems"]
    readings = json.loads((DATA / "verse_readings.json").read_text(encoding="utf-8"))
    data = {"cities": cities, "poems": poems, "fal": readings}
    return "// Generated from nasim-core; see attribution.txt.\nwindow.NasimCatalog = " + (
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--generate", action="store_true")
    action.add_argument("--check", action="store_true")
    action.add_argument("--stage", type=Path)
    args = parser.parse_args()
    if args.generate:
        BUNDLE.parent.mkdir(parents=True, exist_ok=True)
        BUNDLE.write_text(catalog(), encoding="utf-8", newline="\n")
        return
    if BUNDLE.read_text(encoding="utf-8") != catalog():
        raise SystemExit("catalog.js differs from nasim-core; regenerate it first")
    if args.stage:
        target = args.stage.resolve()
        if target.exists() and any(target.iterdir()):
            raise SystemExit(f"Refusing to overwrite non-empty staging directory: {target}")
        shutil.copytree(FRONT / "companion", target / "companion")
        shutil.copytree(FRONT / "assets/fonts", target / "assets/fonts")
        shutil.copytree(FRONT / "assets/icons", target / "assets/icons")
        shutil.copy(ROOT / "LICENSE", target / "LICENSE.txt")
        (target / "index.html").write_text(
            '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">'
            '<meta http-equiv="refresh" content="0;url=companion/index.html">'
            '<title>نسیم همراه</title><a href="companion/index.html">ورود به نسیم همراه</a></html>',
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
