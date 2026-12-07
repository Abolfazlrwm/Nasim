"""Stage and seal the distributable NASIM review kit. No network or store signing."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from html import escape
from pathlib import Path, PurePosixPath

TEMPLATES = Path(__file__).resolve().parents[1] / "presentation"
SPEC = TEMPLATES / "edition.json"
STATIC = ("showcase.css", "deck.css", "deck.js", "present.html", "horizon.svg", "ai-guide.html")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified(directory: Path, record: dict[str, str]) -> Path:
    name = record["file"]
    if not name or Path(name).name != name or "\\" in name or "/" in name:
        raise ValueError("Invalid edition filename")
    path = directory / name
    if not path.is_file() or digest(path) != record["sha256"]:
        raise ValueError(f"Missing or unverified edition input: {name}")
    return path


def unpack_demo(source: Path, target: Path) -> None:
    # Materialize regular files only, with bounds even for a verified input.
    with zipfile.ZipFile(source) as archive:
        if sum(item.file_size for item in archive.infolist()) > 16 * 1024 * 1024:
            raise ValueError("Unexpected web package size")
        for item in archive.infolist():
            name = PurePosixPath(item.filename)
            if name.is_absolute() or ".." in name.parts or any(c in item.filename for c in "\\:"):
                raise ValueError("Invalid web package member")
            if item.is_dir():
                continue
            dest = target.joinpath(*name.parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    if not (target / "companion/index.html").is_file():
        raise ValueError("Web package is missing its dashboard")


def card(record: dict[str, str], size: int) -> str:
    mb = f"{size / 1024**2:.1f}" if size >= 1024**2 else f"{size / 1024:.0f}"
    amount = mb.translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))
    unit = "مبی‌بایت" if size >= 1024**2 else "کیبی‌بایت"
    title = escape(record["title"])
    return (
        '<article class="tile"><span class="badge">' + escape(record["badge"]) + "</span>"
        f"<h3>{title}</h3><p>" + escape(record["guide"]) + "</p>"
        '<div class="get"><a download href="packages/'
        + escape(record["file"], quote=True)
        + f'" aria-label="دریافت نسخهٔ {title}">دریافت نسخه ←</a>'
        + f"<small>{amount} {unit}</small></div></article>"
    )


def stage(inputs: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Choose a new staging directory: {output}")
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    packages = [(item, verified(inputs, item)) for item in spec["packages"]]
    snapshot = verified(inputs, spec["screenshot"])
    output.parent.mkdir(parents=True, exist_ok=True)
    # Build beside the destination; a failed operation leaves no partial user kit.
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        kit = Path(scratch) / "kit"
        (kit / "packages").mkdir(parents=True)
        cards = []
        for item, source in packages:
            shutil.copyfile(source, kit / "packages" / source.name)
            cards.append(card(item, source.stat().st_size))
            if item["key"] == "web":
                unpack_demo(source, kit / "demo")
        for name in STATIC:
            shutil.copyfile(TEMPLATES / name, kit / name)
        # Use the exact source revision of the approved product, not mutable main.
        compose = (TEMPLATES.parent / "compose.local-ai.yml").read_text(encoding="utf-8")
        context = f"https://github.com/Abolfazlrwm/Nasim.git#{spec['buildRevision']}"
        compose = compose.replace("      context: .\n", f"      context: {context}\n", 1)
        (kit / "compose.local-ai.yml").write_text(compose, encoding="utf-8", newline="\n")
        shutil.copyfile(snapshot, kit / "preview.png")
        shutil.copyfile(SPEC, kit / "build.json")
        html = (TEMPLATES / "START.html").read_text(encoding="utf-8")
        html = html.replace("{{CARDS}}", "\n".join(cards))
        html = html.replace("{{REV_SHORT}}", escape(spec["buildRevision"][:7]))
        (kit / "START.html").write_text(html, encoding="utf-8", newline="\n")
        kit.rename(output)


def seal(kit: Path, output: Path) -> None:
    if output.exists() or output.resolve().is_relative_to(kit.resolve()):
        raise ValueError("Choose a new archive path outside the staged kit")
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    if json.loads((kit / "build.json").read_text(encoding="utf-8")) != spec:
        raise ValueError("Staged build manifest does not match the edition")
    for record in spec["packages"]:
        verified(kit / "packages", record)
    pdf = kit / "Nasim-Brief.pdf"
    with pdf.open("rb") as stream:
        if stream.read(5) != b"%PDF-":
            raise ValueError("Render the slide PDF before sealing the kit")
    checksum = kit / "CHECKSUMS.sha256"
    files = sorted(p for p in kit.rglob("*") if p.is_file() and p != checksum)
    checksum.write_text(
        "".join(f"{digest(p)}  {p.relative_to(kit).as_posix()}\n" for p in files),
        encoding="utf-8",
        newline="\n",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        temp = Path(scratch) / "kit.zip"
        with zipfile.ZipFile(temp, "x") as archive:
            for file in [*files, checksum]:
                method = (
                    zipfile.ZIP_STORED if file.suffix in {".zip", ".apk"} else zipfile.ZIP_DEFLATED
                )
                archive.write(file, file.relative_to(kit).as_posix(), compress_type=method)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:
                raise ValueError("Output archive failed CRC verification")
        temp.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name, input_arg in (("stage", "packages"), ("seal", "kit")):
        cmd = commands.add_parser(name)
        cmd.add_argument(input_arg, type=Path)
        cmd.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.packages, args.output)
    else:
        seal(args.kit, args.output)


if __name__ == "__main__":
    main()
